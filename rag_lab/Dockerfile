FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10 \
    HOST=0.0.0.0 \
    PORT=3010

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgomp1 \
        libegl1 \
        libgl1 \
        libgles2 \
        libglib2.0-0 \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

# MediaPipe Face Landmarker: 478 точек лица для настоящих губ.
# --no-deps обязателен: иначе pip притащит jax и второй OpenCV.
# matplotlib нужен внутренним drawing_styles MediaPipe, ставим отдельно.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-deps mediapipe==1.2.0 \
    && pip install matplotlib absl-py attrs "protobuf==4.25.8" "numpy==1.26.4"

COPY app ./app
COPY models ./models
COPY data/raw ./data/raw
COPY scripts ./scripts
COPY README.md ./

EXPOSE 3010

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://127.0.0.1:3010/api/health || exit 1

CMD ["python", "-m", "app.main"]
