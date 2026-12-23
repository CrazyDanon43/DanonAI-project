.PHONY: setup debug train-n train-s eval export bench up down

W ?= runs/train/n_base/weights/best.pt

setup:
	python3 -m venv .venv && . .venv/bin/activate && pip install -U pip && pip install -r requirements.txt

debug:      ## 2 эпохи для проверки пайплайна
	python src/train.py --epochs 2 --name debug --batch 8

train-n:
	python src/train.py --model yolo11n.pt --epochs 60 --name n_base

train-s:
	python src/train.py --model yolo11s.pt --epochs 60 --name s_base

eval:
	python src/evaluate.py --weights $(W) --split test

export:
	python src/export.py --weights $(W)

bench:
	python src/benchmark.py --models $(W) models/best.onnx --image data/opixray_yolo/images/test

up:
	docker compose up --build -d

down:
	docker compose down
