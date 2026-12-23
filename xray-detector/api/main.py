"""FastAPI-сервис: загрузил рентген-снимок, получил боксы и классы."""
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response

from api.detector import Detector, draw

MODEL_PATH = os.getenv("MODEL_PATH", "models/best.onnx")
CONF = float(os.getenv("CONF_THRESHOLD", "0.25"))
IOU = float(os.getenv("IOU_THRESHOLD", "0.45"))
STATIC = Path(__file__).parent / "static"
state = {"detector": None}


@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.path.exists(MODEL_PATH):
        state["detector"] = Detector(MODEL_PATH)
    yield


app = FastAPI(title="X-ray baggage threat detector", lifespan=lifespan)


def _detector():
    if state["detector"] is None:
        raise HTTPException(503, f"Модель не загружена: нет файла {MODEL_PATH}")
    return state["detector"]


async def _read_image(file: UploadFile):
    data = await file.read()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Не удалось прочитать изображение")
    return img


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    d = state["detector"]
    return {"status": "ok", "model_loaded": d is not None,
            "classes": list(d.names.values()) if d else []}


@app.post("/predict")
async def predict(file: UploadFile = File(...),
                  conf: float = Query(CONF, ge=0.01, le=1.0),
                  iou: float = Query(IOU, ge=0.1, le=1.0)):
    det, img = _detector(), await _read_image(file)
    t = time.perf_counter()
    dets = det.predict(img, conf, iou)
    ms = (time.perf_counter() - t) * 1000
    return {"threat_detected": bool(dets), "num_detections": len(dets),
            "inference_ms": round(ms, 1), "image_size": [img.shape[1], img.shape[0]],
            "detections": dets}


@app.post("/predict/image")
async def predict_image(file: UploadFile = File(...),
                        conf: float = Query(CONF, ge=0.01, le=1.0),
                        iou: float = Query(IOU, ge=0.1, le=1.0)):
    det, img = _detector(), await _read_image(file)
    ok, png = cv2.imencode(".png", draw(img, det.predict(img, conf, iou)))
    return Response(content=png.tobytes(), media_type="image/png")