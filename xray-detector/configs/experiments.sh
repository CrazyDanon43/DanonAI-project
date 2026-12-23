#!/usr/bin/env bash
# Серия экспериментов для курсовой. Запускать из корня проекта; для полных прогонов лучше Kaggle.
set -e
E=${EPOCHS:-60}
python src/train.py --model yolo11n.pt --epochs $E --name n_base
python src/train.py --model yolo11s.pt --epochs $E --name s_base
python src/train.py --model yolo11n.pt --epochs $E --name n_no_mosaic --mosaic 0
python src/train.py --model yolo11n.pt --epochs $E --name n_color_aug --color-aug
python src/tip_augment.py --n 2000
python src/train.py --model yolo11n.pt --epochs $E --name n_tip --data data/opixray_yolo/data_tip.yaml
for n in n_base s_base n_no_mosaic n_color_aug n_tip; do
  python src/evaluate.py --weights runs/train/$n/weights/best.pt --split test
done
