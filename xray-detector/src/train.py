"""Обучение YOLO на датасете в YOLO-формате.

Примеры:
    python src/train.py --model yolo11n.pt --epochs 3 --name debug
    python src/train.py --model yolo11s.pt --epochs 80 --name yolo11s_base
    python src/train.py --name no_mosaic --mosaic 0
    python src/train.py --name with_color --color-aug
    python src/train.py --data data/opixray_yolo/data_tip.yaml --name tip
"""
import argparse
import os

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

from ultralytics import YOLO  # noqa: E402

from common import pick_device, resolve_data  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/opixray_yolo/data.yaml")
    ap.add_argument("--model", default="yolo11n.pt")
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--patience", type=int, default=20)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--name", default="exp")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--mosaic", type=float, default=1.0)
    ap.add_argument("--scale", type=float, default=0.5)
    ap.add_argument("--fliplr", type=float, default=0.5)
    ap.add_argument("--color-aug", action="store_true",
                    help="включить HSV-аугментации (по умолчанию выключены: цвет = материал)")
    a = ap.parse_args()

    device = pick_device(a.device)
    print(f"Устройство: {device}")
    hsv = dict(hsv_h=0.015, hsv_s=0.7, hsv_v=0.4) if a.color_aug else dict(hsv_h=0.0, hsv_s=0.0, hsv_v=0.0)

    model = YOLO(a.model)
    model.train(
        data=resolve_data(a.data), epochs=a.epochs, imgsz=a.imgsz, batch=a.batch,
        workers=a.workers, patience=a.patience, device=device, seed=a.seed,
        mosaic=a.mosaic, scale=a.scale, fliplr=a.fliplr,
        project="runs/train", name=a.name, exist_ok=True, plots=True, **hsv,
    )


if __name__ == "__main__":
    main()
