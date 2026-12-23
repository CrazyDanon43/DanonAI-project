# Модели не включены в репозиторий

Из-за размера веса не загружены в Git. Для полного запуска положи сюда:

- `wav2lip/wav2lip_96.onnx` — Wav2Lip 96 ONNX;
- `wav2lip/realesrgan.onnx` — Real-ESRGAN;
- `piper/ru_RU-*.onnx` и `*.json` — голоса Piper;
- `yolov8n.onnx` — детектор для режима «Фото»;
- `face_detection_yunet_2023mar.onnx`, `face_landmarker.task` — лицо/аватар;
- `xray_best.onnx` — детектор X-ray.

Минимально для вкладки «Курсовая» нужен только `xray_best.onnx`, его можно получить из `xray-detector/models/best.onnx` после экспорта.
