#!/usr/bin/env python3
"""OPIXray из Hugging Face (FrenchCastle/xray-baggages-customs, формат COCO) -> YOLO.

Что ждёт скрипт внутри --root (папка xray_baggage):
    annotations/opixray_coco.json
    images_opixray.zip   (или уже распакованные images/opixray/...)

По умолчанию восстанавливает 5 исходных классов OPIXray из attributes.original_label
(Folding_Knife, Straight_Knife, Scissor, Utility_Knife, Multi-tool_Knife).
С флагом --unified оставляет 2 объединённых класса датасета (knife_cutter, scissors).

Пример:
    python scripts/convert_opixray_hf.py --root xray_baggage --out data/opixray_yolo
"""
import argparse
import json
import os
import random
import shutil
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import yaml

CLASS_ORDER = ["Folding_Knife", "Straight_Knife", "Scissor", "Utility_Knife", "Multi-tool_Knife"]


def get_label(ann, cats, unified):
    if not unified:
        orig = (ann.get("attributes") or {}).get("original_label")
        if orig:
            return orig
    return cats[ann["category_id"]]


def ensure_images(root, first_name):
    if (root / first_name).exists():
        return
    zips = sorted(root.glob("images_opixray*.zip"))
    if not zips:
        sys.exit(f"Нет картинок: ни {root / first_name}, ни {root}/images_opixray.zip")
    print(f"Распаковываю {zips[0].name} (пара минут, ~2.6 ГБ)...")
    with zipfile.ZipFile(zips[0]) as z:
        z.extractall(root)
    if not (root / first_name).exists():
        sys.exit(f"После распаковки не нашёл {root / first_name}. Покажи `ls -R {root} | head -30`")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="xray_baggage")
    ap.add_argument("--out", default="data/opixray_yolo")
    ap.add_argument("--val-frac", type=float, default=0.1, help="если в датасете нет val")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--unified", action="store_true", help="2 класса вместо 5")
    ap.add_argument("--link", action="store_true", help="симлинки вместо копирования")
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)

    coco_path = root / "annotations" / "opixray_coco.json"
    if not coco_path.exists():
        sys.exit(f"Не найден {coco_path}")
    coco = json.loads(coco_path.read_text())
    cats = {c["id"]: c["name"] for c in coco["categories"]}
    images = {im["id"]: im for im in coco["images"]}

    per_img, labels = defaultdict(list), set()
    for an in coco["annotations"]:
        lab = get_label(an, cats, a.unified)
        labels.add(lab)
        per_img[an["image_id"]].append((lab, an["bbox"]))

    classes = [c for c in CLASS_ORDER if c in labels] + sorted(labels - set(CLASS_ORDER))
    if a.unified:
        classes = sorted(labels)
    cid = {c: i for i, c in enumerate(classes)}
    print(f"Классы: {classes}")

    ids = sorted(i for i in images if i in per_img)
    ensure_images(root, images[ids[0]]["file_name"])

    splits = defaultdict(list)
    for i in ids:
        splits[images[i].get("split", "train")].append(i)
    if "val" not in splits:
        random.Random(a.seed).shuffle(splits["train"])
        n_val = int(len(splits["train"]) * a.val_frac)
        splits["val"], splits["train"] = splits["train"][:n_val], splits["train"][n_val:]

    counts = defaultdict(Counter)
    for split, sid in splits.items():
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)
        n_img = 0
        for i in sid:
            im = images[i]
            W, H = im["width"], im["height"]
            lines = []
            for lab, (x, y, w, h) in per_img[i]:
                x1, y1, x2, y2 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
                if x2 - x1 < 2 or y2 - y1 < 2:
                    continue
                lines.append(f"{cid[lab]} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} "
                             f"{(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
                counts[split][lab] += 1
            if not lines:
                continue
            src = root / im["file_name"]
            dst = out / "images" / split / src.name
            if not dst.exists():
                if a.link:
                    os.symlink(src.resolve(), dst)
                else:
                    shutil.copy2(src, dst)
            (out / "labels" / split / f"{src.stem}.txt").write_text("\n".join(lines) + "\n")
            n_img += 1
        print(f"[{split}] изображений: {n_img}, боксов по классам: {dict(counts[split])}")

    cfg = {"path": str(out.resolve()), "train": "images/train", "val": "images/val",
           "test": "images/test", "names": dict(enumerate(classes))}
    (out / "data.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True))
    print(f"Готово. Конфиг: {out / 'data.yaml'}")


if __name__ == "__main__":
    main()
