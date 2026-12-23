"""Озвучка текста.

В Docker работает Piper (офлайн, русские голоса), локально на Mac есть
запасной путь через say. «Свой голос» — это не клонирование, а подгонка
тона под записанный образец: студенческий, зато честно и быстро.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np

from app import config
from app.cinema import audio as audio_tools

_VOICES: dict[str, object] = {}
_LOCK = threading.Lock()

IRINA = "ru_RU-irina-medium"
RUSLAN = "ru_RU-ruslan-medium"
DENIS = "ru_RU-denis-medium"
DMITRI = "ru_RU-dmitri-medium"
BASE_F0 = {IRINA: 195.0, RUSLAN: 118.0, DENIS: 106.0, DMITRI: 112.0}

BUILTINS = [
    {"id": "irina", "name": "Ирина", "voice": IRINA, "f0": 195.0, "type": "builtin", "note": "женский, мягкий"},
    {"id": "ruslan", "name": "Руслан", "voice": RUSLAN, "f0": 118.0, "type": "builtin", "note": "мужской, спокойный"},
    {"id": "denis", "name": "Денис", "voice": DENIS, "f0": 106.0, "type": "builtin", "note": "мужской, низкий"},
    {"id": "dmitri", "name": "Дмитрий", "voice": DMITRI, "f0": 112.0, "type": "builtin", "note": "мужской, ровный"},
]


def _model_path(name: str) -> Path:
    return config.PIPER_DIR / f"{name}.onnx"


def piper_available() -> bool:
    return _model_path(IRINA).exists() and _model_path(RUSLAN).exists()


def _piper_voice(name: str):
    path = _model_path(name)
    if not path.exists():
        raise RuntimeError(f"Нет голосовой модели {path.name}")
    with _LOCK:
        if name not in _VOICES:
            from piper import PiperVoice

            _VOICES[name] = PiperVoice.load(str(path))
        return _VOICES[name]


def _write_piper(text: str, out_wav: Path, name: str, length_scale: float = 1.02) -> None:
    from piper import SynthesisConfig

    voice = _piper_voice(name)
    chunks = list(voice.synthesize(text, syn_config=SynthesisConfig(length_scale=length_scale)))
    if not chunks:
        raise RuntimeError("Piper не выдал звук")
    rate = chunks[0].sample_rate
    pcm = np.concatenate([chunk.audio_float_array for chunk in chunks])
    with wave.open(str(out_wav), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())


def _write_espeak(text: str, out_wav: Path) -> None:
    binary = shutil.which("espeak-ng") or shutil.which("espeak")
    if not binary:
        raise RuntimeError("Нет ни Piper, ни espeak-ng")
    done = subprocess.run(
        [binary, "-v", "ru", "-s", "150", "-w", str(out_wav), text],
        capture_output=True,
        timeout=120,
    )
    if done.returncode != 0:
        raise RuntimeError("espeak-ng не смог озвучить текст")


def _write_macos_say(text: str, out_wav: Path) -> None:
    if not shutil.which("say"):
        raise RuntimeError("Нет say")
    aiff = out_wav.with_suffix(".aiff")
    subprocess.run(["say", "-v", "Milena", "-r", "170", "-o", str(aiff), text], check=True, capture_output=True, timeout=120)
    subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", "LEI16@22050", str(aiff), str(out_wav)],
        check=True,
        capture_output=True,
        timeout=60,
    )
    aiff.unlink(missing_ok=True)


def _library_path() -> Path:
    return config.VOICE_DIR / "library.json"


def _available_builtins() -> list[dict]:
    return [dict(item) for item in BUILTINS if _model_path(item["voice"]).exists()]


def _read_library() -> dict:
    config.ensure_dirs()
    path = _library_path()
    if not path.exists():
        return {"selected": "", "custom": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        data = {}
    custom = [item for item in data.get("custom", []) if isinstance(item, dict) and item.get("id")]
    return {"selected": str(data.get("selected", "")), "custom": custom}


def _write_library(data: dict) -> None:
    config.ensure_dirs()
    _library_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _all_voices(data: dict) -> list[dict]:
    return _available_builtins() + [dict(item, type="custom") for item in data.get("custom", [])]


def _resolve_selected(data: dict) -> dict:
    voices = _all_voices(data)
    for item in voices:
        if item["id"] == data.get("selected"):
            return item
    for preferred in ("ruslan", "irina"):
        for item in voices:
            if item["id"] == preferred:
                return item
    return voices[0] if voices else {}


def voice_library() -> dict:
    data = _read_library()
    selected = _resolve_selected(data)
    voices = _all_voices(data)
    public = []
    for item in voices:
        public.append(
            {
                "id": item["id"],
                "name": item["name"],
                "type": item.get("type", "builtin"),
                "f0": round(float(item.get("f0", 0)), 1),
                "duration": item.get("duration"),
                "created": item.get("created"),
                "note": item.get("note", ""),
            }
        )
    return {"voices": public, "selected": selected.get("id", "")}


def select_voice(voice_id: str) -> dict:
    data = _read_library()
    voices = {item["id"]: item for item in _all_voices(data)}
    if voice_id not in voices:
        raise RuntimeError("Такого голоса нет в библиотеке")
    data["selected"] = voice_id
    _write_library(data)
    return voice_library()


def add_custom_voice(sample_wav: str | Path, name: str | None = None) -> dict:
    audio, rate = audio_tools.read_wav(sample_wav)
    duration = len(audio) / max(rate, 1)
    if duration < 1.0:
        raise RuntimeError("Слишком коротко: нужно хотя бы 1–3 секунды речи")
    f0 = audio_tools.median_pitch(audio, rate)
    if f0 is None:
        f0 = 180.0

    data = _read_library()
    custom = data.get("custom", [])
    number = len(custom) + 1
    digest = __import__("hashlib").sha1(Path(sample_wav).read_bytes()).hexdigest()[:8]
    voice_id = f"custom-{digest}"
    target_dir = config.VOICE_DIR / "custom"
    target_dir.mkdir(parents=True, exist_ok=True)
    sample_path = target_dir / f"{voice_id}.wav"
    shutil.copyfile(sample_wav, sample_path)

    # Подбираем ближайший базовый голос по высоте тона. Это профиль-адаптация:
    # Piper остаётся базой, меняются высота и темп под образец.
    candidates = [item for item in BUILTINS if _model_path(item["voice"]).exists()]
    base = min(candidates, key=lambda item: abs(float(item["f0"]) - float(f0))) if candidates else BUILTINS[0]
    entry = {
        "id": voice_id,
        "name": (name or f"Мой голос {number}").strip()[:40],
        "type": "custom",
        "voice": base["voice"],
        "f0": round(float(f0), 1),
        "duration": round(duration, 2),
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "sample": str(sample_path),
        "note": "профиль под образец: высота тона, без полного клонирования",
    }
    custom = [item for item in custom if item.get("id") != voice_id]
    custom.append(entry)
    data["custom"] = custom
    data["selected"] = voice_id
    _write_library(data)
    return {key: entry[key] for key in ("id", "name", "type", "f0", "duration", "created", "note")}


def delete_custom_voice(voice_id: str) -> dict:
    data = _read_library()
    kept = []
    for item in data.get("custom", []):
        if item.get("id") == voice_id:
            try:
                Path(item.get("sample", "")).unlink(missing_ok=True)
            except OSError:
                pass
        else:
            kept.append(item)
    data["custom"] = kept
    if data.get("selected") == voice_id:
        data["selected"] = ""
    _write_library(data)
    return voice_library()


def load_profile() -> dict | None:
    return _resolve_selected(_read_library()) or None


def profile_public() -> dict | None:
    profile = load_profile()
    if not profile:
        return None
    return {
        "id": profile.get("id"),
        "name": profile.get("name"),
        "f0": profile.get("f0"),
        "voice": profile.get("voice"),
        "type": profile.get("type"),
        "created": profile.get("created"),
        "duration": profile.get("duration"),
    }


def save_profile(sample_wav: str | Path) -> dict:
    return add_custom_voice(sample_wav)


def reset_profile() -> None:
    data = _read_library()
    for item in data.get("custom", []):
        try:
            Path(item.get("sample", "")).unlink(missing_ok=True)
        except OSError:
            pass
    data["custom"] = []
    data["selected"] = ""
    _write_library(data)
    config.VOICE_PROFILE_PATH.unlink(missing_ok=True)
    config.VOICE_SAMPLE_PATH.unlink(missing_ok=True)
    _VOICES.clear()


def synthesize(text: str, out_wav: str | Path, profile: dict | None = None, voice_override: str | None = None) -> Path:
    text = " ".join(text.split())
    if not text:
        raise ValueError("Пустой текст для озвучки")
    if len(text) > config.CINEMA_MAX_TEXT:
        text = text[: config.CINEMA_MAX_TEXT].rsplit(" ", 1)[0] + "…"
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    profile = profile if profile is not None else load_profile()
    voice_name = (profile or {}).get("voice") or voice_override or IRINA
    if not _model_path(voice_name).exists():
        voice_name = IRINA

    with tempfile.TemporaryDirectory(prefix="danon_tts_") as work:
        raw = Path(work) / "raw.wav"
        try:
            _write_piper(text, raw, voice_name)
        except Exception as exc:  # noqa: BLE001
            try:
                _write_espeak(text, raw)
            except Exception:
                try:
                    _write_macos_say(text, raw)
                except Exception:
                    raise RuntimeError(f"Озвучка не удалась: {exc}") from exc

        target_f0 = (profile or {}).get("f0")
        if target_f0:
            source_f0 = BASE_F0.get(voice_name, 180.0)
            ratio = float(target_f0) / source_f0
            if abs(ratio - 1.0) > 0.035:
                try:
                    _, rate = audio_tools.read_wav(raw)
                    pitched = Path(work) / "pitched.wav"
                    audio_tools.pitch_filter(raw, pitched, ratio, sample_rate=rate)
                    shutil.copyfile(pitched, out_wav)
                    return out_wav
                except Exception:  # noqa: BLE001
                    pass
        shutil.copyfile(raw, out_wav)
    return out_wav
