"""ONNX-детектор для моделей YOLO (ultralytics export, без встроенного NMS)."""
import ast

import cv2
import numpy as np
import onnxruntime as ort


class Detector:
    def __init__(self, model_path: str):
        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        meta = self.session.get_modelmeta().custom_metadata_map
        self.names = ast.literal_eval(meta["names"]) if "names" in meta else {}
        self.imgsz = ast.literal_eval(meta["imgsz"])[0] if "imgsz" in meta else 640
        self.input_name = self.session.get_inputs()[0].name

    def _letterbox(self, img):
        h, w = img.shape[:2]
        r = min(self.imgsz / h, self.imgsz / w)
        nh, nw = round(h * r), round(w * r)
        resized = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        left, top = (self.imgsz - nw) // 2, (self.imgsz - nh) // 2
        canvas = np.full((self.imgsz, self.imgsz, 3), 114, np.uint8)
        canvas[top:top + nh, left:left + nw] = resized
        x = canvas[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        return np.ascontiguousarray(x), r, left, top

    def predict(self, img_bgr, conf=0.25, iou=0.45):
        h, w = img_bgr.shape[:2]
        x, r, left, top = self._letterbox(img_bgr)
        out = self.session.run(None, {self.input_name: x})[0][0].T  # (N, 4 + nc)
        scores = out[:, 4:]
        cls, confs = scores.argmax(1), scores.max(1)
        keep = confs >= conf
        out, cls, confs = out[keep], cls[keep], confs[keep]
        if len(out) == 0:
            return []

        x1 = ((out[:, 0] - out[:, 2] / 2) - left) / r
        y1 = ((out[:, 1] - out[:, 3] / 2) - top) / r
        x2 = ((out[:, 0] + out[:, 2] / 2) - left) / r
        y2 = ((out[:, 1] + out[:, 3] / 2) - top) / r
        x1, x2 = x1.clip(0, w), x2.clip(0, w)
        y1, y2 = y1.clip(0, h), y2.clip(0, h)

        # NMS по классам: смещаем боксы разных классов, чтобы они не пересекались
        off = cls * 10000.0
        nms_boxes = np.stack([x1 + off, y1, x2 - x1, y2 - y1], 1)
        idx = cv2.dnn.NMSBoxes(nms_boxes.tolist(), confs.tolist(), conf, iou)
        idx = np.array(idx).flatten().astype(int)

        return [{
            "class_id": int(cls[i]),
            "class": self.names.get(int(cls[i]), str(int(cls[i]))),
            "confidence": round(float(confs[i]), 4),
            "bbox": [round(float(v), 1) for v in (x1[i], y1[i], x2[i], y2[i])],
        } for i in idx]


def draw(img_bgr, detections):
    out = img_bgr.copy()
    for d in detections:
        x1, y1, x2, y2 = (int(v) for v in d["bbox"])
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 0, 255), 2)
        label = f'{d["class"]} {d["confidence"]:.2f}'
        cv2.putText(out, label, (x1, max(15, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1, cv2.LINE_AA)
    return out
