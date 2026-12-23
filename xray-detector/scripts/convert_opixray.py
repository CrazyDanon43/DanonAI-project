#!/usr/bin/env python3
"""Конвертер OPIXray -> формат YOLO (images/ + labels/ + data.yaml).

Ожидаемый формат аннотаций OPIXray: txt-файлы, в каждой строке
    <имя_изображения> <класс> <xmin> <ymin> <xmax> <ymax>
Скрипт группирует строки по имени изображения, поэтому ему всё равно,
лежит ли по одному txt на снимок или всё в одном файле.

Пример:
    python scripts/convert_opixray.py \
        --train-images raw/train/train_image --train-ann raw/train/train_annotation \
        --test-images  raw/test/test_image   --test-ann  raw/test/test_annotation \
        --out data/opixray_yolo
"""
import argparse
import os
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import yaml
from PIL import Image

CLASSES = ["Folding_Knife", "Straight_Knife", "Scissor", "Utility_Knife", "Multi-tool_Knife"]
CLS2ID = {c.lower(): i for i, c in enumerate(CLASSES)}
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}


def parse_annotations(ann_dir):
    boxes, unknown, bad = defaultdict(list), set(), 0
    for f in sorted(Path(ann_dir).rglob("*.txt")):
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            t = line.split()
            if not t:
                continue
            if len(t) < 6:
                bad += 1
                continue
            name, cls = t[0], t[1]
            try:
                x1, y1, x2, y2 = (float(v) for v in t[2:6])
            except ValueError:
                bad += 1
                continue
            if cls.lower() not in CLS2ID:
                unknown.add(cls)
                continue
            boxes[Path(name).stem].append((CLS2ID[cls.lower()], x1, y1, x2, y2))
    return boxes, unknown, bad


def index_images(images_dir):
    return {p.stem: p for p in Path(images_dir).rglob("*") if p.suffix.lower() in IMG_EXT}


def write_split(stems, split, images, boxes, out, link):
    img_out = out / "images" / split
    lab_out = out / "labels" / split
    img_out.mkdir(parents=True, exist_ok=True)
    lab_out.mkdir(parents=True, exist_ok=True)
    n_imgs = n_boxes = skipped = 0
    for s in stems:
        src = images[s]
        with Image.open(src) as im:
            w, h = im.size
        lines = []
        for c, x1, y1, x2, y2 in boxes[s]:
            x1, x2 = max(0, min(x1, x2)), min(w, max(x1, x2))
            y1, y2 = max(0, min(y1, y2)), min(h, max(y1, y2))
            if x2 - x1 < 2 or y2 - y1 < 2:
                skipped += 1
                continue
            lines.append(f"{c} {(x1 + x2) / 2 / w:.6f} {(y1 + y2) / 2 / h:.6f} "
                         f"{(x2 - x1) / w:.6f} {(y2 - y1) / h:.6f}")
        if not lines:
            continue
        dst = img_out / src.name
        if not dst.exists():
            if link:
                os.symlink(src.resolve(), dst)
            else:
                shutil.copy2(src, dst)
        (lab_out / f"{s}.txt").write_text("\n".join(lines) + "\n")
        n_imgs += 1
        n_boxes += len(lines)
    print(f"[{split}] изображений: {n_imgs}, боксов: {n_boxes}, пропущено вырожденных: {skipped}")


def prepare(images_dir, ann_dir):
    boxes, unknown, bad = parse_annotations(ann_dir)
    if unknown:
        sys.exit(f"Неизвестные классы в аннотациях: {sorted(unknown)}\n"
                 f"Поправь список CLASSES в скрипте. Сейчас: {CLASSES}")
    if bad:
        print(f"Предупреждение: {bad} строк не удалось разобрать (формат отличается?)")
    images = index_images(images_dir)
    stems = sorted(s for s in boxes if s in images)
    missing = len(boxes) - len(stems)
    if missing:
        print(f"Предупреждение: {missing} аннотированных снимков не найдено в {images_dir}")
    if not stems:
        sys.exit(f"Ничего не сопоставилось между {images_dir} и {ann_dir}. Проверь пути/формат.")
    return stems, images, boxes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-images", required=True)
    ap.add_argument("--train-ann", required=True)
    ap.add_argument("--test-images", required=True)
    ap.add_argument("--test-ann", required=True)
    ap.add_argument("--out", default="data/opixray_yolo")
    ap.add_argument("--val-frac", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--link", action="store_true", help="симлинки вместо копирования")
    a = ap.parse_args()
    out = Path(a.out)

    stems, images, boxes = prepare(a.train_images, a.train_ann)
    random.Random(a.seed).shuffle(stems)
    n_val = int(len(stems) * a.val_frac)
    write_split(stems[n_val:], "train", images, boxes, out, a.link)
    write_split(stems[:n_val], "val", images, boxes, out, a.link)

    stems_t, images_t, boxes_t = prepare(a.test_images, a.test_ann)
    write_split(stems_t, "test", images_t, boxes_t, out, a.link)

    cfg = {"path": str(out.resolve()), "train": "images/train", "val": "images/val",
           "test": "images/test", "names": dict(enumerate(CLASSES))}
    (out / "data.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True))
    print(f"Готово. Конфиг: {out / 'data.yaml'}")


if __name__ == "__main__":
    main()
