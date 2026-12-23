"""Аватар в чате: Wav2Lip (настоящий рот), моргание и камера с руки.

Wav2Lip 96 ONNX даёт рот по звуку. YuNet — лицо и глаза. Лицо не варпается
и не поворачивается: двигается только камера (микро-подергивания) и глаза
моргают. Никаких подписей и кинополос — это просто аватар в чате.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import cv2
import numpy as np

from app import config
from app.cinema import audio as audio_tools
from app.cinema.face import detect_face

_SIZE = 96
_SESSION = None
_SR_SESSION = None
_SESSION_LOCK = threading.Lock()
_SR_PATH = config.MODEL_DIR / "wav2lip" / "realesrgan.onnx"


def available() -> bool:
    return config.WAV2LIP_PATH.exists()


def _session():
    global _SESSION
    with _SESSION_LOCK:
        if _SESSION is None:
            import onnxruntime

            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = int(__import__("os").environ.get("AVATAR_THREADS", "4"))
            options.inter_op_num_threads = 1
            options.execution_mode = onnxruntime.ExecutionMode.ORT_SEQUENTIAL
            _SESSION = onnxruntime.InferenceSession(
                str(config.WAV2LIP_PATH),
                sess_options=options,
                providers=["CPUExecutionProvider"],
            )
        return _SESSION


def image_path() -> Path:
    if config.AVATAR_IMAGE.exists():
        return config.AVATAR_IMAGE
    return Path(__file__).resolve().parent.parent / "static" / "avatar.jpg"


def _load_avatar() -> np.ndarray:
    image = cv2.imread(str(image_path()))
    if image is None:
        raise RuntimeError("Нет аватара")
    height, width = image.shape[:2]
    scale = min(1.0, 640 / max(width, height))
    if scale < 1:
        image = cv2.resize(image, (int(width * scale), int(height * scale)))
    return image


def _mel(wav: np.ndarray, rate: int) -> np.ndarray:
    if rate != 16000:
        target = max(1, int(len(wav) * 16000 / rate))
        wav = np.interp(np.linspace(0, len(wav) - 1, target), np.arange(len(wav)), wav).astype(np.float32)
    wav = np.asarray(wav, dtype=np.float32)
    if len(wav) < 800:
        wav = np.pad(wav, (0, 800 - len(wav)))
    wav = np.append(wav[0], wav[1:] - 0.97 * wav[:-1])
    padded = np.pad(wav, (400, 400), mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded, 800)[::200]
    window = np.hanning(801)[:-1].astype(np.float32)
    spectrum = np.fft.rfft(frames * window, n=800, axis=1).T

    # mel-банк, как в Wav2Lip (librosa.filters.mel, slaney)
    def hz_to_mel(f):
        f_sp = 200.0 / 3.0
        return f / f_sp if f < 1000 else 15.0 + math.log(max(f, 1e-9) / 1000.0) / (math.log(6.4) / 27.0)

    def mel_to_hz(m):
        return 200.0 / 3.0 * m if m < 15.0 else 1000.0 * math.exp((m - 15.0) * (math.log(6.4) / 27.0))

    points = np.linspace(hz_to_mel(55), hz_to_mel(7600), 82)
    hz = np.array([mel_to_hz(p) for p in points])
    bins = np.floor(401 * hz / 16000).astype(int)
    basis = np.zeros((80, 401), dtype=np.float32)
    for i in range(80):
        left, center, right = bins[i], max(bins[i + 1], bins[i] + 1), max(bins[i + 2], bins[i + 1] + 1)
        for j in range(left, min(center, 401)):
            basis[i, j] = (j - left) / (center - left)
        for j in range(center, min(right, 401)):
            basis[i, j] = (right - j) / (right - center)
        basis[i] *= 2.0 / max(1e-9, hz[i + 2] - hz[i])
    mel = basis @ np.abs(spectrum).astype(np.float32)
    db = 20 * np.log10(np.maximum(math.exp(-100 / 20 * math.log(10)), mel)) - 20
    return np.clip(8 * ((db + 100) / 100) - 4, -4, 4).astype(np.float32)


def _chunks(mel: np.ndarray, fps: int) -> list[np.ndarray]:
    result = []
    multiplier = 80.0 / fps
    index = 0
    while True:
        start = int(index * multiplier)
        if start + 16 > mel.shape[1]:
            tail = mel[:, max(0, mel.shape[1] - 16) :]
            if tail.shape[1] < 16:
                tail = np.pad(tail, ((0, 0), (0, 16 - tail.shape[1])))
            result.append(tail)
            break
        result.append(mel[:, start : start + 16])
        index += 1
    return result


def _crop(image: np.ndarray, face: dict) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    height, width = image.shape[:2]
    x, y, w, h = face["box"]
    side = int(round(min(max(w, h) * 1.02, min(width, height))))
    cx, cy = x + w / 2, y + h * 0.54
    x1 = max(0, min(int(round(cx - side / 2)), width - side))
    y1 = max(0, min(int(round(cy - side / 2)), height - side))
    crop = cv2.resize(image[y1 : y1 + side, x1 : x1 + side], (_SIZE, _SIZE), interpolation=cv2.INTER_LANCZOS4)
    return crop, (x1, y1, x1 + side, y1 + side)


def _predict(crop: np.ndarray, mel: np.ndarray) -> np.ndarray:
    image = crop.astype(np.float32) / 255.0
    masked = image.copy()
    masked[_SIZE // 2 :] = 0.0
    batch = np.concatenate([masked, image], axis=2)[None].transpose(0, 3, 1, 2).astype(np.float32)
    if mel.shape[1] < 16:
        mel = np.pad(mel, ((0, 0), (0, 16 - mel.shape[1])))
    mel = mel[:, :16][None, None, ...].astype(np.float32)
    session = _session()
    inputs = {item.name: item for item in session.get_inputs()}
    feeds = {}
    for name, item in inputs.items():
        if "mel" in name.lower():
            feeds[name] = mel
        else:
            feeds[name] = batch
    prediction = session.run(None, feeds)[0][0]
    return (prediction.transpose(1, 2, 0) * 255).clip(0, 255).astype(np.uint8)



def _superres(pred: np.ndarray) -> np.ndarray:
    """Поднимаем 96px предикт Wav2Lip до 384px, иначе рот мыльный."""
    global _SR_SESSION
    if not _SR_PATH.exists():
        return pred
    try:
        with _SESSION_LOCK:
            if _SR_SESSION is None:
                import onnxruntime

                options = onnxruntime.SessionOptions()
                options.intra_op_num_threads = int(__import__("os").environ.get("AVATAR_THREADS", "4"))
                options.inter_op_num_threads = 1
                _SR_SESSION = onnxruntime.InferenceSession(
                    str(_SR_PATH), sess_options=options, providers=["CPUExecutionProvider"]
                )
            session = _SR_SESSION
        image = pred.astype(np.float32) / 255.0
        tensor = np.transpose(image, (2, 0, 1))[None].astype(np.float16)
        strength = np.asarray([0.35], dtype=np.float16)
        output = session.run(None, {"input": tensor, "denoise_strength": strength})[0][0]
        output = np.clip(np.transpose(output, (1, 2, 0)).astype(np.float32), 0, 1)
        return (output * 255).astype(np.uint8)
    except Exception:  # noqa: BLE001
        return pred


def _blend_mask(size: int) -> np.ndarray:
    # Только рот и нижняя губа. Чем меньше площадь, тем меньше заметен
    # апскейл 96px Wav2Lip на фоне нормального лица.
    mask = np.zeros((size, size), dtype=np.float32)
    cv2.ellipse(mask, (size // 2, int(size * 0.71)), (int(size * 0.25), int(size * 0.17)), 0, 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=size * 0.035)
    return mask


_BLEND = _blend_mask(_SIZE)


def _closed_eyes(image: np.ndarray, face: dict) -> tuple[np.ndarray, np.ndarray]:
    height, width = image.shape[:2]
    mask = np.zeros((height, width), dtype=np.uint8)
    x, y, w, h = face["box"]
    ew = max(8.0, w * 0.115)
    eh = max(4.0, h * 0.034)
    for ex, ey in face["eyes"]:
        cv2.ellipse(mask, (int(ex), int(ey)), (int(ew * 0.98), int(eh * 0.95)), 0, 0, 360, 255, -1)
    closed = cv2.inpaint(image, mask, 5, cv2.INPAINT_TELEA)
    return closed, mask


def _blink(frame: np.ndarray, closed: np.ndarray, mask: np.ndarray, face: dict, amount: float) -> np.ndarray:
    if amount <= 0.03:
        return frame
    result = frame.astype(np.float32) * (1 - amount * (mask.astype(np.float32) / 255)[..., None]) + closed.astype(np.float32) * (amount * (mask.astype(np.float32) / 255)[..., None])
    result = result.astype(np.uint8)
    x, y, w, h = face["box"]
    ew = max(8.0, w * 0.115)
    eh = max(4.0, h * 0.034)
    line = result.copy()
    for ex, ey in face["eyes"]:
        cv2.line(
            line,
            (int(ex - ew * 0.55), int(ey + eh * 0.05)),
            (int(ex + ew * 0.55), int(ey + eh * 0.05)),
            (45, 36, 48),
            1,
            cv2.LINE_AA,
        )
    return cv2.addWeighted(line, float(np.clip(amount, 0, 1)), result, 1 - float(np.clip(amount, 0, 1)), 0)



def _handheld(frame: np.ndarray, t: float) -> np.ndarray:
    """Микро-подергивания камеры: лицо не деформируем, двигаем весь кадр."""
    height, width = frame.shape[:2]
    dx = width * (0.006 * math.sin(2 * math.pi * 0.9 * t + 0.3) + 0.0028 * math.sin(2 * math.pi * 2.3 * t + 1.1))
    dy = height * (0.004 * math.sin(2 * math.pi * 0.7 * t + 1.7) + 0.002 * math.sin(2 * math.pi * 1.9 * t + 0.2))
    angle = 0.25 * math.sin(2 * math.pi * 0.5 * t + 0.4) + 0.07 * math.sin(2 * math.pi * 1.7 * t)
    zoom = 1.016 + 0.004 * math.sin(2 * math.pi * 0.33 * t)
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, zoom)
    matrix[0, 2] += dx
    matrix[1, 2] += dy
    return cv2.warpAffine(frame, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def _blink_at(t: float) -> float:
    cycle = t % 4.4
    if 0.85 <= cycle <= 1.08:
        return math.sin(math.pi * (cycle - 0.85) / 0.23) ** 1.3
    return 0.0


def _encode(frames, out_path: Path, fps: int, audio: Path | None) -> None:
    height, width = frames[0].shape[:2]
    work = Path(tempfile.mkdtemp(prefix="danon_avatar_enc_"))
    try:
        log = work / "ffmpeg.log"
        cmd = [
            audio_tools.FFMPEG,
            "-y",
            "-f", "rawvideo",
            "-pix_fmt", "bgr24",
            "-s", f"{width}x{height}",
            "-r", str(fps),
            "-i", "-",
        ]
        if audio is not None:
            cmd += ["-i", str(audio)]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
        if audio is not None:
            cmd += ["-c:a", "aac", "-b:a", "128k", "-shortest"]
        else:
            cmd += ["-an"]
        cmd += ["-movflags", "+faststart", str(out_path)]
        with open(log, "wb") as handle:
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=handle)
            try:
                for frame in frames:
                    process.stdin.write(frame.tobytes())
            finally:
                process.stdin.close()
                code = process.wait(timeout=300)
        if code != 0:
            raise RuntimeError(log.read_text(encoding="utf-8", errors="ignore")[-400:])
    finally:
        shutil.rmtree(work, ignore_errors=True)



def warmup() -> None:
    """Заранее грузим ONNX/лицо, чтобы первый ответ не ждал инициализацию."""
    if not available():
        return
    try:
        _session()
        if _SR_PATH.exists():
            _superres(np.zeros((_SIZE, _SIZE, 3), dtype=np.uint8))
        image = _load_avatar()
        face = detect_face(image)
        _closed_eyes(image, face)
    except Exception:  # noqa: BLE001
        pass


def make_idle(out_path: str | Path | None = None, seconds: float = 8.0, fps: int = 20) -> Path:
    out_path = Path(out_path) if out_path else config.AVATAR_IDLE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image = _load_avatar()
    face = detect_face(image)
    closed, eye_mask = _closed_eyes(image, face)
    count = max(2, int(seconds * fps))
    frames = []
    for index in range(count):
        t = index / fps
        frame = _blink(image, closed, eye_mask, face, _blink_at(t))
        frame = _handheld(frame, t)
        frames.append(frame)
    _encode(frames, out_path, fps, None)
    return out_path


def speech_frames(audio_path: str | Path, wav16: Path, fps: int = 20, use_sr: bool = True, prepared: bool = False):
    """Кадры рта по wav. use_sr=False — быстрый режим для стрима."""
    if not available():
        raise RuntimeError("Нет Wav2Lip ONNX")
    image = _load_avatar()
    face = detect_face(image)
    closed, eye_mask = _closed_eyes(image, face)
    crop, (x1, y1, x2, y2) = _crop(image, face)
    if not prepared:
        audio_tools.to_wav(audio_path, wav16, sample_rate=16000, max_seconds=12)
    audio, rate = audio_tools.read_wav(wav16)
    chunks = _chunks(_mel(audio, rate), fps)
    if not chunks:
        raise RuntimeError("Пустой звук")
    blend = cv2.resize(_BLEND, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LINEAR)[..., None]
    for index, mel in enumerate(chunks):
        pred = _predict(crop, mel)
        if use_sr:
            pred = _superres(pred)
        pred = cv2.resize(pred, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LANCZOS4)
        pred = cv2.addWeighted(pred, 1.55, cv2.GaussianBlur(pred, (0, 0), 1.0), -0.55, 0)
        frame = image.copy()
        region = frame[y1:y2, x1:x2].astype(np.float32)
        for channel in range(3):
            source_channel = region[..., channel]
            pred_channel = pred[..., channel].astype(np.float32)
            source_mean = float(source_channel.mean())
            source_std = float(source_channel.std()) + 1e-3
            pred_mean = float(pred_channel.mean())
            pred_std = float(pred_channel.std()) + 1e-3
            pred[..., channel] = np.clip((pred_channel - pred_mean) / pred_std * source_std + source_mean, 0, 255)
        frame[y1:y2, x1:x2] = np.clip(region * (1 - blend) + pred.astype(np.float32) * blend, 0, 255).astype(np.uint8)
        t = index / fps
        frame = _blink(frame, closed, eye_mask, face, _blink_at(t))
        frame = _handheld(frame, t)
        yield frame


def make_speech_wav(audio_path: str | Path, out_path: str | Path, fps: int = 20) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="danon_avatar_wav_"))
    try:
        wav16 = work / "speech.wav"
        frames = list(speech_frames(audio_path, wav16, fps=fps, use_sr=True))
        _encode(frames, out_path, fps, wav16)
        return out_path
    finally:
        shutil.rmtree(work, ignore_errors=True)


def stream_webm(audio_path: str | Path, fps: int = 12):
    """Отдаём WebM по мере генерации: браузер начинает играть почти сразу."""
    image = _load_avatar()
    height, width = image.shape[:2]
    work = Path(tempfile.mkdtemp(prefix="danon_avatar_stream_"))
    wav16 = work / "speech.wav"
    audio_tools.to_wav(audio_path, wav16, sample_rate=16000, max_seconds=12)
    cmd = [
        audio_tools.FFMPEG,
        "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
        "-i", str(wav16),
        "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8", "-b:v", "2M",
        "-g", "10", "-cluster_time_limit", "500", "-flush_packets", "1",
        "-c:a", "libopus", "-b:a", "96k",
        "-f", "webm", "pipe:1",
    ]
    process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    errors: list[BaseException] = []

    def writer():
        try:
            for frame in speech_frames(audio_path, wav16, fps=fps, use_sr=False, prepared=True):
                if process.stdin is None:
                    break
                process.stdin.write(frame.tobytes())
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)
        finally:
            try:
                process.stdin.close()  # type: ignore[union-attr]
            except Exception:  # noqa: BLE001
                pass

    thread = threading.Thread(target=writer, daemon=True)
    thread.start()
    try:
        while True:
            chunk = process.stdout.read(4096)  # type: ignore[union-attr]
            if not chunk:
                break
            yield chunk
    finally:
        try:
            process.kill()
        except Exception:  # noqa: BLE001
            pass
        thread.join(timeout=5)
        shutil.rmtree(work, ignore_errors=True)
        if errors:
            raise RuntimeError(str(errors[0]))
