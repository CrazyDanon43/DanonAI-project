# DanonAI-project

Учебный проект по дисциплине «Машинное обучение»: локальный ИИ-стенд **ДанонАИ** и курсовой проект по обнаружению запрещённых предметов на рентгеновских снимках багажа.

## Состав репозитория

- **`rag_lab/`** — рабочее веб-приложение:
  - чат и RAG по базе знаний КНИТУ;
  - простая нейросеть-классификатор;
  - распознавание речи и озвучивание ответов;
  - генеративный аватар (Piper + Wav2Lip);
  - вкладка **«Курсовая»** — X-ray-детектор YOLO11n.
- **`xray-detector/`** — отдельный проект обучения, оценки и экспорта X-ray-модели: OPIXray → YOLO11n → ONNX.

## Запуск

Нужны Docker Desktop и установленная Ollama (для RAG/аватара). Для вкладки «Курсовая» достаточно Docker и файла X-ray-модели.

```bash
cd rag_lab
./start.sh
```

Приложение: http://127.0.0.1:3010  
Вкладка «Курсовая»: http://127.0.0.1:3010/xray  
Остановка:

```bash
cd rag_lab
./stop.sh
```

## Модели и данные

Крупные веса и датасет **не включены** в Git из-за размера:

- `rag_lab/models/` — Piper, Wav2Lip, YOLO, X-ray и вспомогательные модели; перечень ожидаемых файлов — в `rag_lab/models/README.md`;
- `xray-detector/data/` — датасет OPIXray;
- `xray-detector/models/` — веса YOLO11n; после обучения они экспортируются в `best.onnx`.

Связь между проектами односторонняя: `xray-detector/models/best.onnx` копируется в `rag_lab/models/xray_best.onnx`; в runtime общего HTTP-вызова между ними нет.

## Технологии

YOLO11n, PyTorch/MPS (только обучение), ONNX Runtime, OpenCV, Flask, HTML/CSS/JS, Docker; RAG — bge-m3 + gemma3:4b через Ollama; TTS — Piper; липсинк — Wav2Lip 96; голосовой ввод — Web Speech API.
