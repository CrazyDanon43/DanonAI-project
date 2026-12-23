"""Работа со звуком для «Кино»: ffmpeg, WAV, огибающая, тон голоса."""

from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

def _ffmpeg_path() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


FFMPEG = _ffmpeg_path()


def ffmpeg_available() -> bool:
    return Path(FFMPEG).exists()


def to_wav(source: str | Path, target: str | Path, sample_rate: int = 16000, max_seconds: float | None = None) -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG,
        "-y",
        "-i",
        str(source),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-sample_fmt",
        "s16",
    ]
    if max_seconds:
        cmd += ["-t", f"{max_seconds:.2f}"]
    cmd.append(str(target))
    done = subprocess.run(cmd, capture_output=True, timeout=180)
    if done.returncode != 0:
        error = (done.stderr or b"").decode("utf-8", "ignore")[-500:]
        raise RuntimeError(f"ffmpeg не смог прочитать аудио: {error}")
    return target


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        frames = handle.readframes(handle.getnframes())
    if width != 2:
        raise RuntimeError("Нужен 16-bit WAV")
    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    return audio, rate


def write_wav(path: str | Path, audio: np.ndarray, rate: int) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    samples = np.clip(audio, -1.0, 1.0)
    pcm = (samples * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(pcm.tobytes())
    return path


def duration(path: str | Path) -> float:
    audio, rate = read_wav(path)
    return len(audio) / max(rate, 1)


def envelope(audio: np.ndarray, rate: int, fps: int) -> np.ndarray:
    """Энергия речи по кадрам: громкость + немного «шипящих»."""
    if len(audio) == 0:
        return np.zeros(1, dtype=np.float32)
    hop = max(1, int(rate / fps))
    values = []
    for start in range(0, len(audio), hop):
        chunk = audio[start : start + hop]
        if not len(chunk):
            values.append(0.0)
            continue
        rms = float(np.sqrt(np.mean(chunk * chunk)))
        diff = np.diff(chunk, prepend=chunk[0])
        hiss = float(np.sqrt(np.mean(diff * diff)))
        values.append(rms + 0.3 * hiss)
    env = np.asarray(values, dtype=np.float32)
    if len(env) >= 5:
        kernel = np.asarray([0.1, 0.2, 0.4, 0.2, 0.1], dtype=np.float32)
        env = np.convolve(env, kernel, mode="same")
    peak = float(env.max()) if len(env) else 0.0
    if peak < 1e-7:
        return np.zeros_like(env)
    env = np.clip(env / peak, 0.0, 1.0)
    env = np.where(env < 0.08, env * 0.25, np.power(env, 0.55))
    return env.astype(np.float32)



def mouth_curve(audio: np.ndarray, rate: int, fps: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Три сигнала для рта и головы: открытие челюсти, ширина, энергия.

    Низкие частоты (гласные) открывают рот, высокие (согласные) немного
    растягивают губы. Это не фонемы, но живее, чем один RMS.
    """
    if len(audio) == 0:
        zero = np.zeros(1, dtype=np.float32)
        return zero, zero, zero
    hop = max(1, int(rate / fps))
    frame_size = max(256, int(rate * 0.04))
    window = np.hanning(frame_size).astype(np.float32)
    freqs = np.fft.rfftfreq(frame_size, 1.0 / rate)
    low_band = (freqs >= 80) & (freqs <= 1000)
    high_band = (freqs >= 2000) & (freqs <= 7000)

    jaw, wide, energy = [], [], []
    for start in range(0, len(audio), hop):
        chunk = audio[start : start + frame_size]
        if len(chunk) < frame_size:
            chunk = np.pad(chunk, (0, frame_size - len(chunk)))
        rms = float(np.sqrt(np.mean(chunk * chunk)))
        spectrum = np.abs(np.fft.rfft(chunk * window))
        low = float(np.mean(spectrum[low_band])) if np.any(low_band) else 0.0
        high = float(np.mean(spectrum[high_band])) if np.any(high_band) else 0.0
        jaw.append(0.75 * low + 0.35 * rms)
        wide.append(high / (low + 0.05 * rms + 1e-6))
        energy.append(rms)

    def norm(values: list[float], floor: float = 0.04) -> np.ndarray:
        array = np.asarray(values, dtype=np.float32)
        peak = float(np.percentile(array, 96)) if len(array) else 0.0
        if peak < 1e-7:
            return np.zeros_like(array)
        array = np.clip(array / peak, 0.0, 1.0)
        array = np.where(array < floor, 0.0, array)
        if len(array) >= 5:
            kernel = np.asarray([0.08, 0.17, 0.5, 0.17, 0.08], dtype=np.float32)
            array = np.convolve(array, kernel, mode="same")
        return np.clip(array, 0.0, 1.0).astype(np.float32)

    wide_values = np.asarray(wide, dtype=np.float32)
    wide_values = np.clip((wide_values - 0.07) * 2.4, 0.0, 1.0)
    if len(wide_values) >= 5:
        kernel = np.asarray([0.08, 0.17, 0.5, 0.17, 0.08], dtype=np.float32)
        wide_values = np.convolve(wide_values, kernel, mode="same")
    return norm(jaw), np.clip(wide_values, 0.0, 1.0), norm(energy)


def median_pitch(audio: np.ndarray, rate: int) -> float | None:
    """Медианный F0 по автокорреляции. Грубо, но для «своего голоса» хватает."""
    if len(audio) < rate // 4:
        return None
    frame = max(256, int(rate * 0.04))
    hop = max(128, int(rate * 0.02))
    low_lag = max(2, int(rate / 350))
    high_lag = min(frame - 1, int(rate / 70))
    values: list[float] = []
    for start in range(0, len(audio) - frame, hop):
        chunk = audio[start : start + frame]
        if float(np.sqrt(np.mean(chunk * chunk))) < 0.012:
            continue
        chunk = chunk - chunk.mean()
        window = np.hanning(frame).astype(np.float32)
        corr = np.correlate(chunk * window, chunk * window, mode="full")[frame - 1 :]
        if corr[0] <= 1e-9:
            continue
        segment = corr[low_lag:high_lag]
        if not len(segment):
            continue
        peak = int(np.argmax(segment)) + low_lag
        if corr[peak] / corr[0] < 0.3:
            continue
        values.append(rate / peak)
    if not values:
        return None
    return float(np.median(values))


def pitch_filter(source: str | Path, target: str | Path, ratio: float, sample_rate: int = 22050) -> Path:
    """Сдвиг тона через asetrate+atempo. Форманты тоже едут — это честный костыль."""
    ratio = float(np.clip(ratio, 0.8, 1.25))
    cmd = [
        FFMPEG,
        "-y",
        "-i",
        str(source),
        "-af",
        f"asetrate={sample_rate}*{ratio:.4f},atempo={1 / ratio:.4f},aresample={sample_rate}",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-sample_fmt",
        "s16",
        str(target),
    ]
    done = subprocess.run(cmd, capture_output=True, timeout=120)
    if done.returncode != 0:
        error = (done.stderr or b"").decode("utf-8", "ignore")[-300:]
        raise RuntimeError(f"ffmpeg не смог сдвинуть тон: {error}")
    return Path(target)


def add_silence(source: str | Path, target: str | Path, seconds: float = 0.45, sample_rate: int = 22050) -> Path:
    delay = int(seconds * 1000)
    cmd = [
        FFMPEG,
        "-y",
        "-i",
        str(source),
        "-af",
        f"adelay={delay}|{delay}",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-sample_fmt",
        "s16",
        str(target),
    ]
    done = subprocess.run(cmd, capture_output=True, timeout=120)
    if done.returncode != 0:
        return Path(source)
    return Path(target)
