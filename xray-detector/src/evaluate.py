"""Оценка весов на val/test, метрики сохраняются в runs/eval/<name>_<split>.json."""
import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

from ultralytics import YOLO  # noqa: E402

from common import pick_device, resolve_data  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--data", default="data/opixray_yolo/data.yaml")
    ap.add_argument("--split", default="test", choices=["val", "test"])
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--name", default=None)
    a = ap.parse_args()

    name = a.name or Path(a.weights).parent.parent.name
    model = YOLO(a.weights)
    m = model.val(data=resolve_data(a.data), split=a.split, imgsz=a.imgsz, batch=a.batch,
                  device=pick_device(a.device), conf=0.001, iou=0.6, plots=True,
                  project="runs/eval", name=f"{name}_{a.split}", exist_ok=True)

    per_class = {}
    for j, c in enumerate(m.box.ap_class_index):
        p, r, ap50, ap5095 = m.box.class_result(j)
        per_class[model.names[int(c)]] = dict(precision=float(p), recall=float(r),
                                              map50=float(ap50), map50_95=float(ap5095))
    res = dict(name=name, split=a.split, precision=float(m.box.mp), recall=float(m.box.mr),
               map50=float(m.box.map50), map50_95=float(m.box.map), per_class=per_class)
    out = Path("runs/eval") / f"{name}_{a.split}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))
    print(f"Сохранено: {out}")


if __name__ == "__main__":
    main()
