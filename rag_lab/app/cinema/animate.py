"""Мини-синематик из одного фото.

Честно студенческий подход, но с характером:
  * MediaPipe Face Landmarker находит 478 точек, включая контуры губ;
  * YuNet остаётся fallback'ом, если Face Landmarker недоступен;
  * голова реально поворачивается и кивает — локальный 2.5D-remap;
  * рот двигается настоящими пикселями губ: челюсть вниз, верхняя губа вверх;
  * сверху — плёночное зерно, виньетка, тёплый грейд и полосы.

Никакого Wav2Lip и тяжёлых чекпоинтов: 16 ГБ Mac тянет это на CPU.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from app import config
from app.cinema import audio as audio_tools
from app.cinema import mesh
from app.cinema.face import detect_face, face_mask


def _even(value: int) -> int:
    return value if value % 2 == 0 else value - 1


def _load_image(path: str | Path) -> np.ndarray:
    image = cv2.imread(str(path))
    if image is None:
        raise RuntimeError("Фото не открылось")
    height, width = image.shape[:2]
    scale = min(1.0, config.CINEMA_WIDTH / max(width, 1))
    if scale < 1.0:
        image = cv2.resize(image, (_even(int(width * scale)), _even(int(height * scale))), interpolation=cv2.INTER_AREA)
    height, width = image.shape[:2]
    if width < 320 or height < 320:
        raise RuntimeError("Слишком маленькое фото: нужно хотя бы 320×320")
    return image


def _vignette(width: int, height: int) -> np.ndarray:
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (xx - width / 2) / (width / 2)
    ny = (yy - height / 2) / (height / 2)
    radius = np.sqrt(nx * nx + ny * ny) / math.sqrt(2)
    mask = 1.0 - 0.38 * np.clip(radius, 0.0, 1.0) ** 2
    return mask[..., None].astype(np.float32)


def _smoothstep(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def _rotation(yaw: float, pitch: float, roll: float) -> np.ndarray:
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    # yaw (вокруг Y), затем pitch (вокруг X), затем roll (вокруг Z)
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float32)
    rz = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    return rz @ rx @ ry


def _mouth_overlay(frame: np.ndarray, face: dict, open_px: float, strength: float) -> np.ndarray:
    """Тёмная полость + верхние зубы. Рисуем до warp'а, чтобы челюсть утащила её вниз."""
    if strength < 0.10 or open_px < 1.5:
        return frame
    mx, my = face["mouth_center"]
    mw = max(8.0, face["mouth_width"])
    mh = max(4.0, mw * 0.30)
    height, width = frame.shape[:2]
    x1 = max(0, int(mx - mw * 0.26))
    x2 = min(width, int(mx + mw * 0.26))
    y1 = max(0, int(my - mh * 0.24))
    y2 = min(height, int(my + mh * 0.12))
    patch = frame[y1:y2, x1:x2]
    if patch.size:
        gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
        has_teeth = float(gray.mean()) > 145.0 and float((gray > 185).mean()) > 0.12
    else:
        has_teeth = False

    center = (int(round(mx)), int(round(my + open_px * 0.24)))
    half_w = max(3, int(mw * 0.36))
    half_h = max(2, int(mh * 0.14 + open_px * 0.42))
    overlay = frame.copy()
    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.ellipse(mask, center, (half_w, half_h), 0, 0, 360, 255, -1, cv2.LINE_AA)
    # мягкие края: иначе на закрытом рту получается чёрная полоса
    blur = max(1.5, half_h * 0.22)
    mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=blur)

    # тёмная полость
    cv2.ellipse(overlay, center, (half_w, half_h), 0, 0, 360, (30, 22, 56), -1, cv2.LINE_AA)
    # язык
    if strength > 0.35:
        tongue_h = max(2, int(half_h * 0.45))
        cv2.ellipse(
            overlay,
            (center[0], center[1] + int(half_h * 0.55)),
            (max(2, int(half_w * 0.55)), tongue_h),
            0, 0, 360, (38, 30, 118), -1, cv2.LINE_AA,
        )
    # верхние зубы
    if has_teeth and strength > 0.18:
        teeth_h = max(1, int(half_h * 0.26))
        teeth_y = center[1] - int(half_h * 0.64)
        cv2.ellipse(
            overlay,
            (center[0], teeth_y),
            (max(2, int(half_w * 0.76)), teeth_h),
            0, 0, 360, (242, 244, 246), -1, cv2.LINE_AA,
        )
    # тень верхней губы
    cv2.ellipse(
        overlay,
        (center[0], center[1] - int(half_h * 0.95)),
        (max(2, int(half_w * 0.95)), max(1, int(half_h * 0.16))),
        0, 0, 360, (22, 10, 16), -1, cv2.LINE_AA,
    )
    # нижняя губа: дуга, цвет с фото
    lip_y = center[1] + int(half_h * 0.98)
    lip_h = max(1, int(half_h * 0.16))
    lip_patch = frame[
        min(height - 1, int(my + mh * 0.42)) : min(height, int(my + mh * 0.95)),
        max(0, int(mx - mw * 0.30)) : min(width, int(mx + mw * 0.30)),
    ]
    if lip_patch.size:
        color = np.median(lip_patch.reshape(-1, 3), axis=0)
        lip_color = tuple(int(min(245, max(35, value * 1.08 + 12))) for value in color)
    else:
        lip_color = (125, 125, 175)
    cv2.ellipse(
        overlay,
        (center[0], lip_y),
        (max(2, int(half_w * 0.85)), lip_h),
        0, 0, 360, lip_color, -1, cv2.LINE_AA,
    )

    alpha_map = (mask.astype(np.float32) / 255.0) * float(np.clip(0.35 + strength * 0.75, 0.0, 1.0))
    if not has_teeth:
        alpha_map *= 0.82
    alpha = alpha_map[..., None]
    return np.clip(frame.astype(np.float32) * (1.0 - alpha) + overlay.astype(np.float32) * alpha, 0, 255).astype(np.uint8)


def _warp_head(frame: np.ndarray, face: dict, mask: np.ndarray, jaw: float, wide: float, energy: float, time_s: float, head_only: bool = False) -> np.ndarray:
    height, width = frame.shape[:2]
    x, y, w, h = face["box"]
    pad = 0.62
    x1 = max(0, int(x - w * pad))
    y1 = max(0, int(y - h * pad))
    x2 = min(width, int(x + w * (1 + pad)))
    y2 = min(height, int(y + h * (1 + pad)))
    if x2 <= x1 or y2 <= y1:
        return frame

    mw = max(8.0, face["mouth_width"])
    mx, my = face["mouth_center"]
    mesh_mode = "upper_mask" in face
    face_h = float(face.get("face_h", h))
    open_px = 0.0 if head_only else min(mw * 0.25, face_h * 0.080) * max(0.0, jaw)
    if head_only:
        pass
    elif not mesh_mode:
        frame = _mouth_overlay(frame, face, open_px, jaw)
    elif jaw > 0.15:
        inner = face["inner_mouth"]
        if inner.any():
            pixels = frame[inner > 0.05]
            if pixels.size:
                gray = cv2.cvtColor(pixels.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2GRAY).ravel()
                bright_ratio = float((gray > 170).mean())
                if bright_ratio < 0.15:
                    overlay = frame.copy()
                    overlay[inner > 0.02] = (30, 22, 56)
                    alpha = np.clip(inner * jaw * 0.6, 0.0, 0.65)[..., None]
                    frame = np.clip(frame.astype(np.float32) * (1 - alpha) + overlay.astype(np.float32) * alpha, 0, 255).astype(np.uint8)

    yy, xx = np.mgrid[y1:y2, x1:x2].astype(np.float32)
    local_mask = np.clip(mask[y1:y2, x1:x2], 0.0, 1.0) ** 0.85
    # Гасим смещение к границам ROI, иначе виден шов прямоугольника.
    rx = (xx - (x1 + x2) / 2) / max(1.0, (x2 - x1) / 2)
    ry = (yy - (y1 + y2) / 2) / max(1.0, (y2 - y1) / 2)
    window = _smoothstep(1.25 - np.maximum(np.abs(rx), np.abs(ry)))
    local_mask *= window

    # 2.5D: голова как полусфера. Чем сильнее поворот, тем заметнее край.
    cx = x + w * 0.5
    cy = y + h * 0.44
    nx = (xx - cx) / max(1.0, w * 0.62)
    ny = (yy - cy) / max(1.0, h * 0.62)
    rr = nx * nx + ny * ny
    z = np.sqrt(np.clip(1.0 - rr, 0.0, 1.0)) * 0.85 + 0.15

    beat = float(np.clip(energy, 0.0, 1.0))
    yaw = math.radians(10.5 * math.sin(2 * math.pi * 0.135 * time_s) + 3.0 * math.sin(2 * math.pi * 0.36 * time_s + 1.1) + 2.8 * (beat - 0.35))
    pitch = math.radians(5.2 * math.sin(2 * math.pi * 0.17 * time_s + 0.7) + 1.6 * math.sin(2 * math.pi * 0.49 * time_s) + 3.8 * (beat - 0.30))
    roll = math.radians(2.8 * math.sin(2 * math.pi * 0.10 * time_s + 1.4) + 0.9 * math.sin(2 * math.pi * 0.45 * time_s))
    tx = 10.0 * math.sin(2 * math.pi * 0.18 * time_s + 0.2) + 3.0 * math.sin(2 * math.pi * 0.41 * time_s)
    ty = 4.5 * math.sin(2 * math.pi * 0.13 * time_s + 1.3) - 9.0 * max(0.0, beat - 0.25)

    rotation = _rotation(yaw, pitch, roll)
    px = rotation[0, 0] * nx + rotation[0, 1] * ny + rotation[0, 2] * z
    py = rotation[1, 0] * nx + rotation[1, 1] * ny + rotation[1, 2] * z
    pz = rotation[2, 0] * nx + rotation[2, 1] * ny + rotation[2, 2] * z
    persp = 1.0 / (1.0 + pz * 0.24)
    head_dx = (px * persp - nx) * w * 0.62
    head_dy = (py * persp - ny) * h * 0.62
    head_dx = (head_dx + tx) * local_mask
    head_dy = (head_dy + ty) * local_mask

    rel_x = (xx - mx) / (mw * 0.95)
    rel_y = (yy - my) / (mw * 0.60)
    mouth_mask = np.exp(-0.5 * (rel_x * rel_x + rel_y * rel_y)) * local_mask

    if head_only:
        jaw_dy = np.zeros_like(yy)
        lip_dy = np.zeros_like(yy)
        corner_dx = np.zeros_like(yy)
    elif mesh_mode:
        upper_lip = face["upper_mask"][y1:y2, x1:x2]
        lower_lip = face["lower_mask"][y1:y2, x1:x2]
        jaw_mask = face["jaw_mask"][y1:y2, x1:x2]
        jaw_dy = open_px * (0.55 * lower_lip + 0.70 * jaw_mask)
        lip_dy = -open_px * 0.32 * upper_lip
        corner_dx = wide * 0.055 * mw * rel_x * mouth_mask
    else:
        chin_y = y + h
        jaw_center = my + (chin_y - my) * 0.42
        jaw_sigma = max(8.0, (chin_y - my) * 0.48)
        jaw_mask = np.exp(-0.5 * ((rel_x / 0.82) ** 2 + ((yy - jaw_center) / jaw_sigma) ** 2)) * local_mask
        lower_lip = np.exp(-0.5 * ((rel_x / 0.62) ** 2 + ((yy - my) / max(3.0, mw * 0.16)) ** 2)) * local_mask
        upper_lip = np.exp(-0.5 * ((rel_x / 0.58) ** 2 + ((my - yy) / max(3.0, mw * 0.13)) ** 2)) * local_mask
        jaw_dy = open_px * 1.05 * jaw_mask + open_px * 0.55 * lower_lip
        lip_dy = -open_px * 0.35 * upper_lip
        # на широких звуках уголки чуть расходятся
        corner_dx = (wide * 0.05 * mw - open_px * 0.05) * rel_x * mouth_mask

    map_x = np.clip(xx + head_dx + corner_dx, 0, width - 1.001)
    map_y = np.clip(yy + head_dy + jaw_dy + lip_dy, 0, height - 1.001)
    warped = cv2.remap(frame, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    result = frame.copy()
    result[y1:y2, x1:x2] = warped
    return result



def _camera(frame: np.ndarray, face: dict, progress: float, time_s: float) -> np.ndarray:
    height, width = frame.shape[:2]
    x, y, w, h = face["box"]
    zoom = 1.025 + 0.055 * progress
    cx = x + w / 2
    cy = y + h * 0.45
    pan_x = width * 0.009 * math.sin(time_s * 2 * math.pi * 0.19)
    pan_y = height * 0.006 * math.sin(time_s * 2 * math.pi * 0.15 + 0.7)
    matrix = np.array(
        [
            [zoom, 0.0, cx * (1 - zoom) + pan_x],
            [0.0, zoom, cy * (1 - zoom) + pan_y],
        ],
        dtype=np.float32,
    )
    return cv2.warpAffine(frame, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def _grade(frame: np.ndarray, vignette: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    image = frame.astype(np.float32)
    image = (image - 128.0) * 1.07 + 128.0
    image[..., 0] *= 0.98  # B
    image[..., 1] *= 1.01  # G
    image[..., 2] *= 1.06  # R
    image += np.array([0.0, 1.5, 3.5], dtype=np.float32)
    gray = image.mean(axis=2, keepdims=True)
    image = gray + (image - gray) * 1.10
    image *= vignette
    grain = rng.integers(-4, 5, size=(frame.shape[0], frame.shape[1], 1), dtype=np.int16)
    image += grain.astype(np.float32)
    return np.clip(image, 0.0, 255.0).astype(np.uint8)


def _bars_and_text(frame: np.ndarray, title_alpha: float, width: int, height: int) -> np.ndarray:
    image = frame.copy()
    ratio = width / max(1, height)
    if ratio >= 1.6:
        target = int(width / 2.35)
        bar = max(14, (height - target) // 2)
    elif ratio >= 1.2:
        target = int(width / 1.85)
        bar = max(14, (height - target) // 2)
    else:
        bar = max(22, int(height * 0.045))

    image[:bar, :] = (8, 8, 8)
    image[height - bar :, :] = (8, 8, 8)

    if title_alpha > 0:
        overlay = image.copy()
        cv2.putText(
            overlay,
            "DANON CINEMA",
            (max(16, width // 2 - 105), bar + max(26, bar // 2 + 14)),
            cv2.FONT_HERSHEY_DUPLEX,
            0.85,
            (245, 245, 245),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            overlay,
            "a student production",
            (max(16, width // 2 - 78), bar + max(46, bar // 2 + 36)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (175, 175, 175),
            1,
            cv2.LINE_AA,
        )
        image = cv2.addWeighted(overlay, title_alpha, image, 1.0 - title_alpha, 0.0)

    cv2.putText(
        image,
        "DANON / TAKE 1",
        (width - 128, height - max(6, bar // 3)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.35,
        (140, 140, 140),
        1,
        cv2.LINE_AA,
    )
    return image


def make_cinema(
    image_path: str | Path,
    audio_path: str | Path,
    out_path: str | Path,
    fps: int | None = None,
) -> dict:
    if not audio_tools.ffmpeg_available():
        raise RuntimeError("ffmpeg не найден")
    fps = int(fps or config.CINEMA_FPS)
    image = _load_image(image_path)
    height, width = image.shape[:2]
    face = None
    if mesh.available():
        try:
            face = mesh.analyze(image)
        except Exception:  # noqa: BLE001
            face = None
    if face is None:
        face = detect_face(image)
        mask = face_mask((height, width), face)
    else:
        mask = face["head_mask"]
    vignette = _vignette(width, height)

    work = Path(tempfile.mkdtemp(prefix="danon_cinema_"))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        speech = audio_tools.to_wav(audio_path, work / "speech.wav", sample_rate=22050, max_seconds=config.CINEMA_MAX_SECONDS)
        with_silence = audio_tools.add_silence(speech, work / "speech_silence.wav", seconds=0.65)
        audio, rate = audio_tools.read_wav(with_silence)
        duration = len(audio) / max(rate, 1)
        if duration < 0.25:
            raise RuntimeError("Слишком короткая запись — скажи хотя бы пару слов")
        jaw_curve, wide_curve, energy_curve = audio_tools.mouth_curve(audio, rate, fps)
        frame_count = max(1, int(round(duration * fps)))
        rng = np.random.default_rng(4)
        ffmpeg_log = work / "ffmpeg.log"

        command = [
            audio_tools.FFMPEG,
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{width}x{height}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-i",
            str(with_silence),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
        with open(ffmpeg_log, "wb") as log:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
            previous_jaw = 0.0
            try:
                for index in range(frame_count):
                    target_jaw = float(jaw_curve[index]) if index < len(jaw_curve) else 0.0
                    jaw = previous_jaw * 0.35 + target_jaw * 0.65
                    jaw = float(np.clip(jaw + 0.03 * math.sin(index * 1.7) * target_jaw, 0.0, 1.0))
                    previous_jaw = jaw
                    wide = float(wide_curve[index]) if index < len(wide_curve) else 0.0
                    energy = float(energy_curve[index]) if index < len(energy_curve) else 0.0
                    time_s = index / fps
                    progress = index / max(1, frame_count - 1)
                    frame = _warp_head(image, face, mask, jaw, wide, energy, time_s)
                    frame = _camera(frame, face, progress, time_s)
                    frame = _grade(frame, vignette, rng)
                    title_alpha = float(np.clip(1.35 - time_s * 1.8, 0.0, 1.0))
                    frame = _bars_and_text(frame, title_alpha, width, height)
                    assert process.stdin is not None
                    process.stdin.write(frame.tobytes())
            finally:
                if process.stdin is not None:
                    process.stdin.close()
                code = process.wait(timeout=300)
        if code != 0:
            error = ffmpeg_log.read_text(encoding="utf-8", errors="ignore")[-600:]
            raise RuntimeError(f"ffmpeg не собрал видео: {error}")

        return {
            "video": str(out_path),
            "duration": round(duration, 2),
            "fps": fps,
            "width": width,
            "height": height,
            "frames": frame_count,
            "face_score": round(face["score"], 3),
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)
