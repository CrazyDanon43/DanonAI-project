"""ДанонАИ 2.0 — Flask-приложение.

Запускается одной командой в Docker. Приложение, PostgreSQL, Wav2Lip,
Piper и X-ray-детектор живут в контейнерах; Ollama — нативно на Mac.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import shutil
import tempfile
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import requests
from flask import Flask, Response, jsonify, request, send_file, send_from_directory

from app import config
from app.cinema import avatar, tts
from app import xray
from app.rag.service import RAG

ROOT = config.BASE_DIR
STATIC = ROOT / "app" / "static"
config.ensure_dirs()

app = Flask(__name__, static_folder=str(STATIC), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024

_INDEX_THREAD: threading.Thread | None = None


def _start_index() -> None:
    global _INDEX_THREAD
    if _INDEX_THREAD is not None and _INDEX_THREAD.is_alive():
        return
    _INDEX_THREAD = threading.Thread(target=_safe_index, name="rag-index", daemon=True)
    _INDEX_THREAD.start()


def _safe_index() -> None:
    try:
        RAG.ensure_index()
    except Exception as exc:  # noqa: BLE001
        RAG.last_error = str(exc)
        RAG.status = f"ошибка индексации: {exc}"


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.after_request
def no_stale_ui(response):
    if request.path == "/" or request.path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-store, max-age=0"
    return response


@app.get("/api/health")
def health():
    ollama = {"available": False, "models": [], "error": ""}
    try:
        response = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=3)
        response.raise_for_status()
        models = [item.get("name", "") for item in response.json().get("models", [])]
        ollama = {
            "available": True,
            "models": models,
            "chat_model": config.CHAT_MODEL,
            "chat_model_ready": any(
                name == config.CHAT_MODEL or name.startswith(f"{config.CHAT_MODEL}:") for name in models
            ),
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        ollama["error"] = str(exc)

    return jsonify(
        {
            "name": "ДанонАИ",
            "version": "2.0",
            "ollama": ollama,
            "rag": RAG.health(),
            "cinema": {
                "ffmpeg": _ffmpeg_ok(),
                "piper": tts.piper_available(),
                "yunet": config.YUNET_PATH.exists(),
                "wav2lip": avatar.available(),
                "avatar_idle": config.AVATAR_IDLE.exists(),
                "yolo": config.YOLO_PATH.exists(),
                "xray": xray.health(),
            },
            "voice_profile": tts.profile_public(),
        }
    )


def _ffmpeg_ok() -> bool:
    from app.cinema import audio

    return audio.ffmpeg_available()


def _save_upload(field: str = "file") -> tuple[str, str, str]:
    upload = request.files.get(field)
    if upload is None or not upload.filename:
        raise ValueError("Файл не приложен")
    suffix = Path(upload.filename).suffix.lower()
    if not suffix:
        suffix = {"image/jpeg": ".jpg", "image/png": ".png", "audio/webm": ".webm", "video/mp4": ".mp4"}.get(
            upload.mimetype, ".bin"
        )
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    upload.save(handle.name)
    handle.close()
    if suffix in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
        kind = "image"
    elif suffix in {".mp4", ".mov", ".webm", ".mkv", ".avi"}:
        kind = "video"
    else:
        kind = "audio"
    return handle.name, kind, suffix


def _jpeg_b64(image_bgr) -> str:
    import cv2

    ok, buffer = cv2.imencode(".jpg", image_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    if not ok:
        raise RuntimeError("Кадр не сохранился")
    return base64.b64encode(buffer.tobytes()).decode("ascii")


def _shrink(image_bgr, max_side: int = 900):
    import cv2

    height, width = image_bgr.shape[:2]
    scale = min(1.0, max_side / max(height, width))
    if scale < 1:
        image_bgr = cv2.resize(image_bgr, (int(width * scale), int(height * scale)))
    return image_bgr


def _ask_ollama(messages: list[dict], images: list[str] | None = None) -> str:
    prepared = [
        {
            "role": "system",
            "content": "Ты ДанонАИ — дружелюбный ассистент. Отвечай по-русски, коротко и по делу.",
        }
    ]
    for index, message in enumerate(messages):
        item = {"role": message.get("role", "user"), "content": message.get("content", "")}
        if images and index == len(messages) - 1 and item["role"] == "user":
            item["images"] = images
        prepared.append(item)
    response = requests.post(
        f"{config.OLLAMA_URL}/api/chat",
        json={
            "model": config.CHAT_MODEL,
            "stream": False,
            "options": {"temperature": 0.3, "num_predict": 400},
            "messages": prepared,
        },
        timeout=180,
    )
    response.raise_for_status()
    return ((response.json().get("message") or {}).get("content") or "").strip()


@app.post("/api/ask")
def ask():
    payload = request.get_json(silent=True) or {}
    question = " ".join(str(payload.get("question", "")).split())
    mode = str(payload.get("mode", "chat"))
    if not question:
        return jsonify({"error": "Пустой вопрос"}), 400
    try:
        rag = RAG.answer(question)
        if not rag.get("refused") or mode == "knitu":
            return jsonify(rag)
        answer = _ask_ollama([{"role": "user", "content": question}])
        return jsonify({"answer": answer, "engine": "chat", "refused": False})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.post("/api/knitu")
def knitu():
    payload = request.get_json(silent=True) or {}
    question = str(payload.get("question", "")).strip()
    if not question:
        return jsonify({"error": "Напиши вопрос"}), 400
    if payload.get("engine") == "net":
        try:
            from app.rag import tiny_net

            net = tiny_net.load()
            result = net.answer(question)
            result["sources"] = []
            return jsonify(result)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": f"Нейросеть недоступна: {exc}"}), 500
    try:
        return jsonify(RAG.answer(question))
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.post("/api/chat")
def chat():
    path = None
    try:
        if request.is_json:
            payload = request.get_json(silent=True) or {}
            messages = payload.get("messages") or []
            mode = str(payload.get("mode") or "chat")
            kind = ""
        else:
            messages = json.loads(request.form.get("messages") or "[]")
            mode = str(request.form.get("mode") or "chat")
            if request.files.get("file"):
                path, kind, _ = _save_upload()
            else:
                kind = ""

        if not messages or messages[-1].get("role") != "user":
            return jsonify({"error": "Пустое сообщение"}), 400
        text = str(messages[-1].get("content") or "").strip()

        if path and kind == "image" and mode == "photo":
            from app.vision import highlight_image, wants_boxes

            if wants_boxes(text):
                seen = highlight_image(path, text)
                return jsonify(
                    {
                        "answer": seen["summary"],
                        "image": seen.get("image"),
                        "images": seen.get("images") or [],
                        "mode": "detect",
                    }
                )

        images = []
        if path and kind == "image":
            import cv2

            frame = cv2.imread(path)
            if frame is None:
                raise RuntimeError("Фото не открылось")
            images = [_jpeg_b64(_shrink(frame))]
        elif path and kind == "video":
            import cv2

            capture = cv2.VideoCapture(path)
            ok, frame = capture.read()
            capture.release()
            if ok and frame is not None:
                images = [_jpeg_b64(_shrink(frame))]

        answer = _ask_ollama(messages, images)
        return jsonify({"answer": answer})
    except requests.exceptions.RequestException as exc:
        return jsonify({"error": f"Ollama не отвечает: {exc}"}), 503
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 400
    finally:
        if path and os.path.exists(path):
            os.remove(path)


@app.post("/api/cinema")
def cinema():
    image_path = None
    audio_path = None
    work_dirs: list[Path] = []
    try:
        image_path, image_kind, _ = _save_upload("image")
        if image_kind != "image":
            return jsonify({"error": "Нужно фото (jpg/png)"}), 400
        text = str(request.form.get("text") or "").strip()
        audio_file = request.files.get("audio")
        if audio_file is not None and audio_file.filename:
            audio_path, _, _ = _save_upload("audio")

        work_audio = None
        engine = "voice"
        if audio_path:
            from app.cinema import audio as audio_tools

            work_dir = Path(tempfile.mkdtemp(prefix="danon_audio_"))
            work_dirs.append(work_dir)
            work_audio = work_dir / "voice.wav"
            try:
                audio_tools.to_wav(audio_path, work_audio, sample_rate=22050, max_seconds=config.CINEMA_MAX_SECONDS)
                audio_tools.read_wav(work_audio)
            except Exception as exc:  # noqa: BLE001
                if not text:
                    raise RuntimeError(f"Запись не читается: {exc}") from exc
                work_audio = None
        if work_audio is None:
            if not text:
                return jsonify({"error": "Запиши голос или напиши текст"}), 400
            work_dir = Path(tempfile.mkdtemp(prefix="danon_tts_"))
            work_dirs.append(work_dir)
            work_audio = work_dir / "tts.wav"
            tts.synthesize(text, work_audio)
            engine = "tts"

        name = f"cinema_{secrets.token_hex(5)}.mp4"
        out_path = config.MEDIA_DIR / name
        renderer = "facemesh"
        from app.cinema.animate import make_cinema

        result = make_cinema(image_path, work_audio, out_path)

        if engine == "voice":
            answer = "Готово. Face Mesh: это твой голос, голова живёт своей жизнью."
        elif tts.profile_public():
            answer = "Готово. Сказал голосом, подогнанным под твой образец. Не идеально — зато честно."
        else:
            answer = "Готово. Озвучил стандартным голосом: запиши образец, и станет чуть больше похоже на тебя."
        return jsonify(
            {
                "answer": answer,
                "video": f"/api/media/{name}",
                "duration": result["duration"],
                "engine": engine,
                "renderer": renderer,
                "meta": result,
            }
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 400
    finally:
        for item in (image_path, audio_path):
            if item and os.path.exists(item):
                os.remove(item)
        for directory in work_dirs:
            shutil.rmtree(directory, ignore_errors=True)


@app.get("/api/voice/library")
def voice_library():
    return jsonify(tts.voice_library())


@app.post("/api/voice/select")
def voice_select():
    payload = request.get_json(silent=True) or {}
    try:
        return jsonify({"ok": True, "library": tts.select_voice(str(payload.get("id", "")))})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 400


@app.post("/api/voice/upload")
def voice_upload():
    path = None
    work_dir = None
    try:
        path, kind, _ = _save_upload("file")
        if kind not in {"audio", "video"}:
            return jsonify({"error": "Нужен аудиофайл или видео с голосом"}), 400
        from app.cinema import audio as audio_tools

        work_dir = Path(tempfile.mkdtemp(prefix="danon_voice_"))
        wav = work_dir / "sample.wav"
        audio_tools.to_wav(path, wav, sample_rate=22050, max_seconds=30)
        audio, rate = audio_tools.read_wav(wav)
        if len(audio) / max(rate, 1) < 1.0:
            raise RuntimeError("Слишком короткий образец: нужно хотя бы 1–3 секунды речи")
        name = " ".join(str(request.form.get("name", "")).split())[:40]
        entry = tts.add_custom_voice(wav, name=name or None)
        return jsonify({"ok": True, "voice": entry, "library": tts.voice_library()})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 400
    finally:
        if path and os.path.exists(path):
            os.remove(path)
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)


@app.delete("/api/voice/custom/<voice_id>")
def voice_delete(voice_id: str):
    try:
        return jsonify({"ok": True, "library": tts.delete_custom_voice(voice_id)})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 400


@app.post("/api/voice/sample")
def voice_sample():
    path = None
    try:
        path, kind, _ = _save_upload("audio")
        if kind not in {"audio", "video"}:
            return jsonify({"error": "Нужна запись голоса"}), 400
        from app.cinema import audio as audio_tools

        work_dir = Path(tempfile.mkdtemp(prefix="danon_profile_"))
        wav = work_dir / "sample.wav"
        audio_tools.to_wav(path, wav, sample_rate=22050, max_seconds=20)
        audio, rate = audio_tools.read_wav(wav)
        if len(audio) / max(rate, 1) < 1.0:
            raise RuntimeError("Слишком коротко: скажи фразу на 3–5 секунд")
        profile = tts.save_profile(wav)
        return jsonify({"ok": True, "profile": profile})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 400
    finally:
        if path and os.path.exists(path):
            os.remove(path)
        if "work_dir" in locals():
            shutil.rmtree(work_dir, ignore_errors=True)


@app.get("/api/voice/profile")
def voice_profile():
    return jsonify({"profile": tts.profile_public()})


@app.delete("/api/voice/profile")
def voice_profile_delete():
    tts.reset_profile()
    return jsonify({"ok": True})


@app.post("/api/reindex")
def reindex():
    try:
        RAG.ensure_index(force=True)
        return jsonify({"ok": True, "rag": RAG.health()})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.get("/xray")
def xray_page():
    return send_from_directory(STATIC, "index.html")


@app.get("/avatar")
def avatar_page():
    return send_from_directory(STATIC, "index.html")


@app.get("/settings")
def settings_page():
    return send_from_directory(STATIC, "index.html")


@app.get("/newyear")
def newyear_page():
    return send_from_directory(STATIC, "index.html")


@app.get("/api/avatar/idle")
def avatar_idle():
    try:
        source = avatar.image_path()
        if not config.AVATAR_IDLE.exists() or config.AVATAR_IDLE.stat().st_mtime < source.stat().st_mtime:
            avatar.make_idle()
        return send_file(config.AVATAR_IDLE, mimetype="video/mp4", max_age=0)
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.get("/api/avatar/stream")
def avatar_stream():
    text = " ".join(str(request.args.get("text", "")).split())[:300]
    if not text:
        return jsonify({"error": "Пустой текст"}), 400
    if not avatar.available():
        return jsonify({"error": "Нет Wav2Lip"}), 503
    work = Path(tempfile.mkdtemp(prefix="danon_avatar_tts_stream_"))
    wav = work / "speech.wav"
    try:
        tts.synthesize(text, wav)
    except Exception as exc:  # noqa: BLE001
        shutil.rmtree(work, ignore_errors=True)
        return jsonify({"error": str(exc)}), 500

    def generate():
        try:
            yield from avatar.stream_webm(wav, fps=12)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    return Response(
        generate(),
        mimetype="video/webm",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.post("/api/xray")
def xray_predict():
    upload = request.files.get("file")
    if upload is None:
        return jsonify({"error": "Нет файла"}), 400
    data = upload.read()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        return jsonify({"error": "Не удалось прочитать изображение"}), 400
    try:
        conf = float(request.args.get("conf", "0.25"))
        started = time.perf_counter()
        detections = xray.detector().predict(image, max(0.01, min(conf, 0.99)), 0.45)
        inference_ms = (time.perf_counter() - started) * 1000
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500
    return jsonify(
        {
            "threat_detected": bool(detections),
            "num_detections": len(detections),
            "inference_ms": round(inference_ms, 1),
            "image_size": [image.shape[1], image.shape[0]],
            "detections": detections,
        }
    )


@app.post("/api/avatar/speak")
def avatar_speak():
    payload = request.get_json(silent=True) or {}
    text = " ".join(str(payload.get("text", "")).split())
    if not text:
        return jsonify({"error": "Пустой текст"}), 400
    text = text[:300]
    if not avatar.available():
        return jsonify({"error": "Нет Wav2Lip"}), 503
    try:
        source = avatar.image_path()
        profile = config.VOICE_PROFILE_PATH
        selected = tts.voice_library().get("selected", "")
        salt = f"v4-voice|{text}|{source.stat().st_mtime}|{selected}".encode()
        key = hashlib.sha1(salt).hexdigest()[:16]
        out = config.AVATAR_CACHE / f"{key}.mp4"
        if not out.exists():
            work = Path(tempfile.mkdtemp(prefix="danon_avatar_tts_"))
            try:
                wav = work / "speech.wav"
                tts.synthesize(text, wav)
                avatar.make_speech_wav(wav, out, fps=20)
            finally:
                shutil.rmtree(work, ignore_errors=True)
        return jsonify({"video": f"/api/avatar/video/{out.name}"})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.get("/api/avatar/video/<path:name>")
def avatar_video(name: str):
    path = config.AVATAR_CACHE / Path(name).name
    if not path.exists():
        return jsonify({"error": "Нет видео"}), 404
    return send_file(path, mimetype="video/mp4", max_age=0)


@app.get("/api/media/<path:name>")
def media(name: str):
    path = config.MEDIA_DIR / Path(name).name
    if not path.exists() or not path.is_file():
        return jsonify({"error": "Файл не найден"}), 404
    suffix = path.suffix.lower()
    mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".wav": "audio/wav",
    }.get(suffix)
    return send_file(path, mimetype=mime)


def _cleanup() -> None:
    cutoff = time.time() - 7200
    for old in config.MEDIA_DIR.glob("*"):
        try:
            if old.is_file() and old.stat().st_mtime < cutoff:
                old.unlink(missing_ok=True)
        except OSError:
            pass


def _warm_assets() -> None:
    avatar.warmup()
    try:
        probe = Path(tempfile.mkdtemp(prefix="danon_warm_")) / "voice.wav"
        tts.synthesize("а", probe)
        shutil.rmtree(probe.parent, ignore_errors=True)
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    _cleanup()
    _start_index()
    threading.Thread(target=_warm_assets, daemon=True).start()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", str(config.PORT)))
    print(f"ДанонАИ: http://{host}:{port}")
    app.run(host=host, port=port, debug=False, threaded=True)
