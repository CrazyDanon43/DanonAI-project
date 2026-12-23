# Автоматическое распознавание запрещённых предметов в багаже (X-ray)

Детекция объектов (YOLO11) на рентген-снимках багажа. Датасет: **OPIXray** (5 классов режущих предметов).
Обучение: нативно на Mac (MPS) или на Kaggle/Colab (CUDA). Инференс: FastAPI + ONNX Runtime в Docker.

```
xray-detector/
├── api/                 # FastAPI + ONNX-детектор (без PyTorch)
├── src/                 # train / evaluate / export / benchmark / tip_augment
├── scripts/             # конвертер OPIXray -> YOLO
├── configs/experiments.sh   # серия экспериментов для курсовой
├── docker/              # Dockerfile.api, Dockerfile.train (только Linux+NVIDIA)
├── docker-compose.yml
└── Makefile
```

## 1. Установка (Mac)
```bash
make setup && source .venv/bin/activate
```

## 2. Датасет
OPIXray берётся из репозитория авторов (GitHub: `OPIXray-author/OPIXray`, ссылки на скачивание там же;
датасет для академического использования, проверь условия). После распаковки:
```bash
python scripts/convert_opixray.py \
  --train-images raw/train/train_image --train-ann raw/train/train_annotation \
  --test-images  raw/test/test_image   --test-ann  raw/test/test_annotation \
  --out data/opixray_yolo
```
Скрипт ждёт строки вида `<img> <класс> xmin ymin xmax ymax`. Если у тебя другая структура папок
или формат строк, скрипт скажет об этом (нет совпадений / неизвестные классы / не разобранные строки).
Из train выделяется 10% на val, test остаётся как есть.

## 3. Обучение
```bash
make debug                       # 2 эпохи, проверка что всё живо (mps/cuda/cpu выбирается сам)
make train-n                     # YOLO11n, 60 эпох
make train-s                     # YOLO11s
python src/evaluate.py --weights runs/train/n_base/weights/best.pt --split test
```
На OOM снижай `--batch` (8 или 4). Если MPS падает на какой-то операции, уже включён
`PYTORCH_ENABLE_MPS_FALLBACK=1`.

**Kaggle** (бесплатный T4): залей датасет как Kaggle Dataset, склонируй проект и запусти:
```
!pip install -q ultralytics onnx
!python scripts/convert_opixray.py ...  --out /kaggle/working/opixray_yolo
!python src/train.py --data /kaggle/working/opixray_yolo/data.yaml --epochs 80 --batch 32 --name n_base
```
(`data.yaml` сам подхватит новый путь, см. `src/common.py`.)

## 4. Серия экспериментов для текста работы
`bash configs/experiments.sh` (или по строчкам) даёт сравнение:

| Эксперимент | Что проверяем |
|---|---|
| `n_base` vs `s_base` | размер модели |
| `n_no_mosaic` | вклад mosaic |
| `n_color_aug` | вредят ли HSV-аугментации (цвет = материал) |
| `n_tip` | TIP-подобная вставка объектов (`src/tip_augment.py`) |

Метрики лежат в `runs/eval/*.json` (mAP@50, mAP@50-95, precision, recall, по классам).
Для главы про перекрытие: в OPIXray тестовая выборка разбита по степени перекрытия. Разложи файлы
каждого уровня в `images/test_occ{1,2,3}` + `labels/test_occ{1,2,3}`, добавь эти сплиты в data.yaml
и прогони `evaluate.py` по каждому.

## 5. Экспорт и скорость
```bash
make export W=runs/train/n_base/weights/best.pt    # -> models/best.onnx
make bench  W=runs/train/n_base/weights/best.pt    # PyTorch vs ONNX на CPU
```

## 6. Docker + API
```bash
docker compose up --build -d          # модель берётся из ./models/best.onnx
curl -F "file=@data/opixray_yolo/images/test/<файл>.jpg" localhost:8000/predict
curl -F "file=@<файл>.jpg" localhost:8000/predict/image -o result.png
```
Swagger: http://localhost:8000/docs. Без модели `/health` отвечает `model_loaded: false`, `/predict` вернёт 503.
Порог: `?conf=0.4` в запросе или `CONF_THRESHOLD` в compose.

Docker на Mac не видит GPU, поэтому в контейнере только инференс. `docker compose --profile train up train`
работает только на Linux с NVIDIA.

## Лицензии
Ultralytics YOLO распространяется под AGPL-3.0: для курсовой нормально, для коммерции нужна отдельная лицензия
или другая модель (например, из MMDetection).
