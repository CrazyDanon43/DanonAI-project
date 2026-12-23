"""Face Mesh (MediaPipe Face Landmarker) — настоящие губы и голова.

YuNet даёт только 5 точек. Для рта этого мало: получается «нарисованная
дырка». MediaPipe Face Landmarker даёт 478 точек, включая внешний и
внутренний контур губ, поэтому можно двигать реальные пиксели губ и
подбородка, а не рисовать чёрный овал.
"""

from __future__ import annotations

import threading

import cv2
import numpy as np

from app import config

OUTER_LIPS = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
INNER_LIPS = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
UPPER_OUTER = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291]
LOWER_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291]
UPPER_INNER = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
LOWER_INNER = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
RIGHT_EYE = [33, 133, 159, 145]
LEFT_EYE = [362, 263, 386, 374]

_LANDMARKER = None
_LOCK = threading.Lock()
_DETECT_LOCK = threading.Lock()


def available() -> bool:
    try:
        import mediapipe  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return config.FACE_LANDMARKER.exists()


def _landmarker():
    global _LANDMARKER
    with _LOCK:
        if _LANDMARKER is None:
            from mediapipe.tasks.python import BaseOptions
            from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

            options = FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(config.FACE_LANDMARKER)),
                running_mode=RunningMode.IMAGE,
                num_faces=1,
            )
            _LANDMARKER = FaceLandmarker.create_from_options(options)
        return _LANDMARKER


def _poly(shape: tuple[int, int], points: np.ndarray, blur: float) -> np.ndarray:
    mask = np.zeros(shape[:2], dtype=np.uint8)
    cv2.fillPoly(mask, [points.astype(np.int32)], 255, cv2.LINE_AA)
    if blur > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=blur)
    return mask.astype(np.float32) / 255.0


def analyze(image: np.ndarray) -> dict | None:
    import mediapipe as mp

    height, width = image.shape[:2]
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    with _DETECT_LOCK:
        result = _landmarker().detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not result.face_landmarks:
        return None
    landmarks = result.face_landmarks[0]
    points = np.asarray([[point.x * width, point.y * height] for point in landmarks], dtype=np.float32)

    outer = points[OUTER_LIPS]
    inner = points[INNER_LIPS]
    oval = points[FACE_OVAL]
    upper_outer = points[UPPER_OUTER]
    lower_outer = points[LOWER_OUTER]
    upper_inner = points[UPPER_INNER]
    lower_inner = points[LOWER_INNER]

    mouth_center = np.array(
        [
            (outer[:, 0].min() + outer[:, 0].max()) / 2,
            (upper_inner[:, 1].mean() + lower_inner[:, 1].mean()) / 2,
        ],
        dtype=np.float32,
    )
    mouth_width = max(8.0, float(outer[:, 0].max() - outer[:, 0].min()))
    mouth_height = max(3.0, float(lower_inner[:, 1].max() - upper_inner[:, 1].min()))
    face_w = max(8.0, float(oval[:, 0].max() - oval[:, 0].min()))
    face_h = max(8.0, float(oval[:, 1].max() - oval[:, 1].min()))
    face_center = np.array([(oval[:, 0].min() + oval[:, 0].max()) / 2, (oval[:, 1].min() + oval[:, 1].max()) / 2], dtype=np.float32)
    box = np.array([oval[:, 0].min(), oval[:, 1].min(), face_w, face_h], dtype=np.float32)

    # Маски губ: кольцо между внешним и внутренним контуром.
    upper_mask = _poly((height, width), np.vstack([upper_outer, upper_inner[::-1]]), max(1.0, mouth_width * 0.025))
    lower_mask = _poly((height, width), np.vstack([lower_outer, lower_inner[::-1]]), max(1.0, mouth_width * 0.025))
    inner_mouth = _poly((height, width), inner, max(1.0, mouth_width * 0.025))

    # Голова: овал чуть шире, чтобы двигались щёки/волосы у лица.
    expanded = face_center + (oval - face_center) * 1.10
    head_mask = _poly((height, width), expanded, max(4.0, face_w * 0.055))

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    horizontal = np.exp(-0.5 * ((xx - mouth_center[0]) / (mouth_width * 0.82)) ** 2)
    lower = np.clip((yy - mouth_center[1]) / (face_h * 0.28), 0.0, 1.0)
    lower = lower * lower * (3.0 - 2.0 * lower)
    fade = 1.0 - np.clip((yy - (mouth_center[1] + face_h * 0.34)) / (face_h * 0.10), 0.0, 1.0)
    jaw_mask = horizontal * lower * fade * head_mask

    return {
        "points": points,
        "landmarks": landmarks,
        "box": tuple(float(value) for value in box),
        "face_center": face_center,
        "face_w": face_w,
        "face_h": face_h,
        "mouth_center": mouth_center,
        "mouth_width": mouth_width,
        "mouth_height": mouth_height,
        "outer": outer,
        "inner": inner,
        "upper_mask": upper_mask.astype(np.float32),
        "lower_mask": lower_mask.astype(np.float32),
        "inner_mouth": inner_mouth.astype(np.float32),
        "head_mask": head_mask.astype(np.float32),
        "jaw_mask": jaw_mask.astype(np.float32),
        "eyes": (points[RIGHT_EYE].mean(axis=0), points[LEFT_EYE].mean(axis=0)),
        "score": 1.0,
    }
