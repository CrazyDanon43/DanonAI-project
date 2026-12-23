"""Единая конфигурация ДанонАИ.

Всё, что зависит от окружения, читается здесь. В Docker переменные
приходят из docker-compose.yml, локально достаточно значений по умолчанию.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))
RAW_DIR = DATA_DIR / "raw"
INDEX_DIR = DATA_DIR / "index"
MEDIA_DIR = DATA_DIR / "media"
VOICE_DIR = DATA_DIR / "voice"
AVATAR_DIR = DATA_DIR / "avatar"
MODEL_DIR = Path(os.environ.get("MODEL_DIR", BASE_DIR / "models"))

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
CHAT_MODEL = os.environ.get("CHAT_MODEL", "gemma3:4b")
VISION_MODEL = os.environ.get("VISION_MODEL", CHAT_MODEL)
EMBED_MODEL = os.environ.get("EMBED_MODEL", "bge-m3")

# Пусто = локальный индекс в data/index (удобно для разработки).
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

PORT = int(os.environ.get("PORT", "3010"))
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "32"))
MAX_TEXT = int(os.environ.get("MAX_TEXT", "600"))

REFUSAL = "Я пока что не владею данной информацией, но вскоре меня научат."

# Кино
CINEMA_FPS = int(os.environ.get("CINEMA_FPS", "24"))
CINEMA_MAX_SECONDS = float(os.environ.get("CINEMA_MAX_SECONDS", "25"))
CINEMA_WIDTH = int(os.environ.get("CINEMA_WIDTH", "640"))
CINEMA_MAX_TEXT = int(os.environ.get("CINEMA_MAX_TEXT", "320"))

PIPER_DIR = MODEL_DIR / "piper"
YUNET_PATH = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
YOLO_PATH = MODEL_DIR / "yolov8n.onnx"
WAV2LIP_PATH = MODEL_DIR / "wav2lip" / "wav2lip_96.onnx"
XRAY_MODEL_PATH = MODEL_DIR / "xray_best.onnx"
FACE_LANDMARKER = MODEL_DIR / "face_landmarker.task"

VOICE_PROFILE_PATH = VOICE_DIR / "profile.json"
VOICE_SAMPLE_PATH = VOICE_DIR / "sample.wav"
AVATAR_IMAGE = AVATAR_DIR / "avatar.jpg"
AVATAR_IDLE = AVATAR_DIR / "idle.mp4"
AVATAR_CACHE = AVATAR_DIR / "cache"

_CHUNK_VERSION = "v3"


def ensure_dirs() -> None:
    for path in (RAW_DIR, INDEX_DIR, MEDIA_DIR, VOICE_DIR, AVATAR_DIR, AVATAR_CACHE, MODEL_DIR, PIPER_DIR):
        path.mkdir(parents=True, exist_ok=True)


def index_signature(extra: str = "") -> str:
    """Подпись корпуса: меняется — значит индекс надо пересобрать."""
    import hashlib

    digest = hashlib.sha256()
    digest.update(_CHUNK_VERSION.encode())
    digest.update(EMBED_MODEL.encode())
    digest.update(extra.encode())
    for path in sorted(RAW_DIR.glob("*.txt")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:24]
