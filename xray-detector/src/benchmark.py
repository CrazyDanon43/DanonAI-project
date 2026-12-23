"""Сравнение скорости инференса на CPU: PyTorch (.pt) vs ONNX Runtime (.onnx).

Замер включает пре- и постобработку ultralytics, поэтому цифры "end-to-end".
"""
import argparse
import statistics
import time
from pathlib import Path

from ultralytics import YOLO

EXT = {".jpg", ".jpeg", ".png", ".bmp"}


def bench(path, img, imgsz, n, warmup):
    m = YOLO(path)
    for _ in range(warmup):
        m.predict(img, imgsz=imgsz, device="cpu", verbose=False)
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        m.predict(img, imgsz=imgsz, device="cpu", verbose=False)
        ts.append((time.perf_counter() - t) * 1000)
    return statistics.median(ts), 1000 / statistics.mean(ts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True, help="пути к .pt / .onnx")
    ap.add_argument("--image", required=True, help="файл или папка (возьмётся первый снимок)")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("-n", type=int, default=50)
    ap.add_argument("--warmup", type=int, default=5)
    a = ap.parse_args()

    img = Path(a.image)
    if img.is_dir():
        img = next(p for p in sorted(img.rglob("*")) if p.suffix.lower() in EXT)

    print("| Модель | медиана, мс | FPS |\n|---|---|---|")
    for mp in a.models:
        med, fps = bench(mp, str(img), a.imgsz, a.n, a.warmup)
        print(f"| {mp} | {med:.1f} | {fps:.1f} |")


if __name__ == "__main__":
    main()
