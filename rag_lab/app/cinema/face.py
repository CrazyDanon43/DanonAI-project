"""Детекция лица через YuNet (OpenCV)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from app import config

_DETECTOR = None


def _detector(width: int, height: int):
    global _DETECTOR
    if not config.YUNET_PATH.exists():
        raise RuntimeError("Нет модели лица face_detection_yunet_2023mar.onnx")
    if _DETECTOR is None:
        _DETECTOR = cv2.FaceDetectorYN.create(
            str(config.YUNET_PATH),
            "",
            (width, height),
            score_threshold=0.55,
            nms_threshold=0.3,
            top_k=5000,
        )
    _DETECTOR.setInputSize((width, height))
    return _DETECTOR


def detect_face(image: np.ndarray) -> dict:
    height, width = image.shape[:2]
    detector = _detector(width, height)
    _, faces = detector.detect(image)
    if faces is None or not len(faces):
        raise RuntimeError("Лицо не найдено. Нужно фото человека анфас, крупно.")

    # Берём самое крупное лицо.
    face = max(faces, key=lambda item: float(item[2] * item[3]))
    x, y, w, h = [float(value) for value in face[:4]]
    landmarks = np.asarray(face[4:14], dtype=np.float32).reshape(5, 2)
    right_eye, left_eye, nose, right_mouth, left_mouth = landmarks
    mouth_center = (right_mouth + left_mouth) / 2.0
    mouth_width = float(np.linalg.norm(left_mouth - right_mouth))
    mouth_width = max(mouth_width, w * 0.18)
    return {
        "box": (x, y, w, h),
        "landmarks": landmarks,
        "eyes": (right_eye, left_eye),
        "nose": nose,
        "mouth_center": mouth_center,
        "mouth_width": mouth_width,
        "score": float(face[14]),
    }


def face_mask(shape: tuple[int, int], face: dict, expand: float = 0.35) -> np.ndarray:
    """Мягкая эллиптическая маска вокруг головы — для покачивания."""
    height, width = shape[:2]
    x, y, w, h = face["box"]
    cx, cy = x + w / 2, y + h / 2
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    sigma_x = max(8.0, w * (0.55 + expand))
    sigma_y = max(8.0, h * (0.62 + expand))
    mask = np.exp(-0.5 * (((xx - cx) / sigma_x) ** 2 + ((yy - cy) / sigma_y) ** 2))
    # Нижнюю часть (шея/плечи) почти не трогаем.
    neck = np.clip((yy - (y + h * 0.92)) / max(8.0, h * 0.3), 0.0, 1.0)
    mask *= 1.0 - 0.75 * neck
    return mask.astype(np.float32)
