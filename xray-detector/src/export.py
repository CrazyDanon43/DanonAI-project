"""Экспорт весов в ONNX и копирование в models/best.onnx (его подхватывает API)."""
import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--out", default="models/best.onnx")
    a = ap.parse_args()

    onnx_path = YOLO(a.weights).export(format="onnx", imgsz=a.imgsz, simplify=True, dynamic=False, opset=12)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(onnx_path, a.out)
    print(f"ONNX: {onnx_path}\nСкопировано в: {a.out}")


if __name__ == "__main__":
    main()
