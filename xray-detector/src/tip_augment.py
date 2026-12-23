"""TIP-подобная аугментация (Threat Image Projection) для рентгена.

Вырезает объекты по боксам из train и вставляет в другие train-снимки.
Рентген = просвечивание, поэтому вставка делается умножением пропускания
(как наложение двух плёнок), а не заменой пикселей: фон вырезки
нормируется к белому, и остаётся только "тень" предмета.

Результат: images/train_tip + labels/train_tip и data_tip.yaml,
где train = [images/train, images/train_tip].
"""
import argparse
import random
from pathlib import Path

import cv2
import numpy as np
import yaml


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def read_labels(p, w, h):
    out = []
    if p.exists():
        for line in p.read_text().split("\n"):
            if line.strip():
                c, cx, cy, bw, bh = line.split()
                cx, cy, bw, bh = float(cx) * w, float(cy) * h, float(bw) * w, float(bh) * h
                out.append((int(c), cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="data/opixray_yolo")
    ap.add_argument("--n", type=int, default=2000, help="сколько синтетических снимков")
    ap.add_argument("--max-objects", type=int, default=2)
    ap.add_argument("--max-iou", type=float, default=0.3)
    ap.add_argument("--bank-images", type=int, default=1500, help="из скольких снимков резать объекты")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    root = Path(a.root)
    imgs = sorted((root / "images/train").glob("*"))
    lab_dir = root / "labels/train"
    out_img, out_lab = root / "images/train_tip", root / "labels/train_tip"
    out_img.mkdir(parents=True, exist_ok=True)
    out_lab.mkdir(parents=True, exist_ok=True)

    bank = []
    for ip in rng.sample(imgs, min(a.bank_images, len(imgs))):
        im = cv2.imread(str(ip))
        if im is None:
            continue
        h, w = im.shape[:2]
        for c, x1, y1, x2, y2 in read_labels(lab_dir / f"{ip.stem}.txt", w, h):
            crop = im[int(y1):int(y2), int(x1):int(x2)]
            if crop.shape[0] >= 16 and crop.shape[1] >= 16:
                bank.append((c, crop.astype(np.float32)))
    print(f"Банк вырезок: {len(bank)}")
    if not bank:
        raise SystemExit("Банк пуст: проверь, что images/train и labels/train не пустые")

    made = 0
    for k in range(a.n):
        bg_path = rng.choice(imgs)
        bg = cv2.imread(str(bg_path))
        if bg is None:
            continue
        H, W = bg.shape[:2]
        out = bg.astype(np.float32) / 255.0
        boxes = read_labels(lab_dir / f"{bg_path.stem}.txt", W, H)
        added = 0
        for _ in range(rng.randint(1, a.max_objects)):
            c, crop = rng.choice(bank)
            s = rng.uniform(0.7, 1.3)
            crop = cv2.resize(crop, None, fx=s, fy=s)
            if rng.random() < 0.5:
                crop = np.ascontiguousarray(crop[:, ::-1])
            ch, cw = crop.shape[:2]
            if ch >= H or cw >= W:
                continue
            p95 = np.percentile(crop, 95, axis=(0, 1)).clip(min=1.0)
            trans = (crop / p95).clip(0, 1)
            for _try in range(10):
                x1, y1 = rng.randint(0, W - cw), rng.randint(0, H - ch)
                box = (x1, y1, x1 + cw, y1 + ch)
                if all(iou(box, b[1:]) < a.max_iou for b in boxes):
                    break
            else:
                continue
            out[y1:y1 + ch, x1:x1 + cw] *= trans
            boxes.append((c, *box))
            added += 1
        if not added:
            continue
        name = f"tip_{k:06d}"
        cv2.imwrite(str(out_img / f"{name}.jpg"), (out * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
        (out_lab / f"{name}.txt").write_text("\n".join(
            f"{c} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}"
            for c, x1, y1, x2, y2 in boxes) + "\n")
        made += 1

    cfg = yaml.safe_load((root / "data.yaml").read_text())
    cfg["train"] = ["images/train", "images/train_tip"]
    (root / "data_tip.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True))
    print(f"Синтетических снимков: {made}. Конфиг: {root / 'data_tip.yaml'}")


if __name__ == "__main__":
    main()
