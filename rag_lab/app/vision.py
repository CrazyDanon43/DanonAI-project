"""Детекция и обводка объектов YOLOv8n."""

from __future__ import annotations

import base64
import re
from collections import Counter
from pathlib import Path

import numpy as np

from app import config

_MODEL = None

RU = {
    "person": "человек",
    "bicycle": "велосипед",
    "car": "машина",
    "motorcycle": "мотоцикл",
    "airplane": "самолёт",
    "bus": "автобус",
    "train": "поезд",
    "truck": "грузовик",
    "boat": "лодка",
    "traffic light": "светофор",
    "fire hydrant": "гидрант",
    "stop sign": "знак стоп",
    "parking meter": "паркомат",
    "bench": "скамейка",
    "bird": "птица",
    "cat": "кот",
    "dog": "собака",
    "horse": "лошадь",
    "sheep": "овца",
    "cow": "корова",
    "elephant": "слон",
    "bear": "медведь",
    "zebra": "зебра",
    "giraffe": "жираф",
    "backpack": "рюкзак",
    "umbrella": "зонт",
    "handbag": "сумка",
    "tie": "галстук",
    "suitcase": "чемодан",
    "frisbee": "фрисби",
    "skis": "лыжи",
    "snowboard": "сноуборд",
    "sports ball": "мяч",
    "kite": "воздушный змей",
    "baseball bat": "бита",
    "baseball glove": "перчатка",
    "skateboard": "скейт",
    "surfboard": "серф",
    "tennis racket": "ракетка",
    "bottle": "бутылка",
    "wine glass": "бокал",
    "cup": "чашка",
    "fork": "вилка",
    "knife": "нож",
    "spoon": "ложка",
    "bowl": "миска",
    "banana": "банан",
    "apple": "яблоко",
    "sandwich": "сэндвич",
    "orange": "апельсин",
    "broccoli": "брокколи",
    "carrot": "морковь",
    "hot dog": "хот-дог",
    "pizza": "пицца",
    "donut": "пончик",
    "cake": "торт",
    "chair": "стул",
    "couch": "диван",
    "potted plant": "растение",
    "bed": "кровать",
    "dining table": "стол",
    "toilet": "туалет",
    "tv": "телевизор",
    "laptop": "ноутбук",
    "mouse": "мышь",
    "remote": "пульт",
    "keyboard": "клавиатура",
    "cell phone": "телефон",
    "microwave": "микроволновка",
    "oven": "духовка",
    "toaster": "тостер",
    "sink": "раковина",
    "refrigerator": "холодильник",
    "book": "книга",
    "clock": "часы",
    "vase": "ваза",
    "scissors": "ножницы",
    "teddy bear": "мишка",
    "hair drier": "фен",
    "toothbrush": "зубная щётка",
}

# русские / короткие запросы → coco class
ALIASES = {
    "человек": "person",
    "человека": "person",
    "человеку": "person",
    "люди": "person",
    "людей": "person",
    "человекаа": "person",
    "парень": "person",
    "девушка": "person",
    "мужчина": "person",
    "женщина": "person",
    "person": "person",
    "машина": "car",
    "машины": "car",
    "машину": "car",
    "авто": "car",
    "автомобиль": "car",
    "автомобиля": "car",
    "тачка": "car",
    "car": "car",
    "автобус": "bus",
    "автобуса": "bus",
    "автобусы": "bus",
    "bus": "bus",
    "грузовик": "truck",
    "фура": "truck",
    "truck": "truck",
    "мотоцикл": "motorcycle",
    "байк": "motorcycle",
    "велосипед": "bicycle",
    "велик": "bicycle",
    "кот": "cat",
    "кота": "cat",
    "кошка": "cat",
    "кошку": "cat",
    "cat": "cat",
    "собака": "dog",
    "собаку": "dog",
    "пёс": "dog",
    "пес": "dog",
    "dog": "dog",
    "птица": "bird",
    "птицу": "bird",
    "бутылка": "bottle",
    "бутылку": "bottle",
    "чашка": "cup",
    "чашку": "cup",
    "кружка": "cup",
    "телефон": "cell phone",
    "телефонa": "cell phone",
    "смартфон": "cell phone",
    "phone": "cell phone",
    "ноутбук": "laptop",
    "ноут": "laptop",
    "laptop": "laptop",
    "книга": "book",
    "книгу": "book",
    "стул": "chair",
    "стол": "dining table",
    "рюкзак": "backpack",
    "сумка": "handbag",
    "сумку": "handbag",
    "мяч": "sports ball",
    "телевизор": "tv",
    "тв": "tv",
    "поезд": "train",
    "самолёт": "airplane",
    "самолет": "airplane",
}


def get_model():
    """YOLOv8n в ONNX — без torch/ultralytics в Docker."""
    global _MODEL
    if _MODEL is None:
        import cv2

        if not config.YOLO_PATH.exists():
            raise RuntimeError("Нет модели yolov8n.onnx")
        _MODEL = cv2.dnn.readNetFromONNX(str(config.YOLO_PATH))
        _MODEL.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        _MODEL.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
    return _MODEL


def _infer(frame) -> list[dict]:
    import cv2

    model = get_model()
    height, width = frame.shape[:2]
    size = 640
    scale = min(size / width, size / height)
    new_w, new_h = int(round(width * scale)), int(round(height * scale))
    canvas = np.full((size, size, 3), 114, dtype=np.uint8)
    resized = cv2.resize(frame, (new_w, new_h))
    pad_x, pad_y = (size - new_w) // 2, (size - new_h) // 2
    canvas[pad_y : pad_y + new_h, pad_x : pad_x + new_w] = resized

    blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, (size, size), swapRB=True, crop=False)
    model.setInput(blob)
    output = model.forward()
    prediction = output[0]
    if prediction.shape[0] != 84:
        prediction = prediction.T

    boxes_xywh, confidences, class_ids = [], [], []
    for column in prediction.T:
        scores = column[4:]
        class_id = int(np.argmax(scores))
        confidence = float(scores[class_id])
        if confidence < 0.35:
            continue
        cx, cy, bw, bh = [float(value) for value in column[:4]]
        boxes_xywh.append([cx - bw / 2, cy - bh / 2, bw, bh])
        confidences.append(confidence)
        class_ids.append(class_id)

    if not boxes_xywh:
        return []
    indexes = cv2.dnn.NMSBoxes(boxes_xywh, confidences, 0.35, 0.45)
    names = _coco_names()
    boxes = []
    for index in np.array(indexes).flatten():
        x, y, w, h = boxes_xywh[int(index)]
        x1 = (x - pad_x) / scale
        y1 = (y - pad_y) / scale
        x2 = (x + w - pad_x) / scale
        y2 = (y + h - pad_y) / scale
        name = names[class_ids[int(index)]]
        boxes.append(
            {
                "label": _label(name),
                "raw": name,
                "confidence": round(confidences[int(index)], 3),
                "box": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
            }
        )
    return boxes


def _coco_names() -> list[str]:
    return [
        "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
        "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
        "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack",
        "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball",
        "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket",
        "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
        "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair",
        "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
        "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
        "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier",
        "toothbrush",
    ]


def _label(name: str) -> str:
    return RU.get(name, name)


def _jpeg(image_bgr) -> str:
    import cv2

    ok, buf = cv2.imencode(".jpg", image_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 86])
    if not ok:
        raise RuntimeError("Не удалось закодировать кадр")
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def parse_targets(text: str) -> set[str]:
    """Какие coco-классы просят обвести."""
    if not text:
        return set()
    low = text.lower().replace("ё", "е")
    words = set(re.findall(r"[a-zа-я0-9]+", low))
    found: set[str] = set()
    # длинные ключи сначала, чтобы «cell phone» / составные не терять
    for alias, coco in sorted(ALIASES.items(), key=lambda item: -len(item[0])):
        if " " in alias:
            if alias in low:
                found.add(coco)
        elif alias in words:
            found.add(coco)
    # прямые coco-имена из RU values reverse
    for coco, ru in RU.items():
        if ru in words or coco.replace(" ", "") in words or coco in low:
            found.add(coco)
    return found


def wants_boxes(text: str) -> bool:
    if not text:
        return False
    low = text.lower()
    verbs = ("обвед", "выдел", "рамк", "найд", "покаж", "где", "отметь", "обвод", "детект", "распозн")
    return any(verb in low for verb in verbs) or bool(parse_targets(text))


def _draw(frame, boxes: list[dict]):
    import cv2

    color = (143, 72, 106)  # purple-ish BGR
    drawn = frame.copy()
    for item in boxes:
        x1, y1, x2, y2 = [int(v) for v in item["box"]]
        cv2.rectangle(drawn, (x1, y1), (x2, y2), color, 3)
        title = f"{item['raw']} {item['confidence']:.2f}"
        tw = max(12 * len(title), 40)
        top = max(0, y1 - 24)
        cv2.rectangle(drawn, (x1, top), (x1 + tw, y1), color, -1)
        cv2.putText(
            drawn,
            title,
            (x1 + 4, y1 - 7),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
    return drawn


def _filter(boxes: list[dict], targets: set[str]) -> list[dict]:
    if not targets:
        return boxes
    return [item for item in boxes if item["raw"] in targets]


def _reply(targets: set[str], boxes: list[dict]) -> str:
    if targets and not boxes:
        names = ", ".join(_label(name) for name in sorted(targets))
        return f"Не нашёл на фото: {names}."
    if not boxes:
        return "На фото ничего не нашёл."
    counts = Counter(item["label"] for item in boxes)
    parts = [f"{name} × {count}" if count > 1 else name for name, count in counts.most_common()]
    return "Обвёл: " + ", ".join(parts) + "."


def highlight_image(path: str, query: str = "") -> dict:
    import cv2

    frame = cv2.imread(path)
    if frame is None:
        raise RuntimeError("Фото не открылось.")
    boxes = _infer(frame)
    targets = parse_targets(query)
    chosen = _filter(boxes, targets)
    if frame is None:
        raise RuntimeError("Фото не открылось.")
    if not targets:
        return {
            "summary": "Напиши, какой объект обвести — например: человек, машина, автобус.",
            "detections": boxes,
            "image": None,
            "images": [],
            "targets": [],
        }
    annotated = _draw(frame, chosen)
    image = _jpeg(annotated)
    return {
        "summary": _reply(targets, chosen),
        "detections": chosen,
        "image": image,
        "images": [image],
        "targets": sorted(targets),
    }


def highlight_video(path: str, query: str = "", frames: int = 4) -> dict:
    import cv2
    import numpy as np

    targets = parse_targets(query)
    if not targets:
        return {
            "summary": "Напиши, какой объект обвести — например: человек, машина, автобус.",
            "detections": [],
            "image": None,
            "images": [],
            "targets": [],
        }

    capture = cv2.VideoCapture(path)
    if not capture.isOpened():
        raise RuntimeError("Видео не открылось.")
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    if total <= 0:
        total = frames
    indexes = np.linspace(0, max(total - 1, 0), num=min(frames, max(total, 1)), dtype=int)
    images = []
    all_boxes: list[dict] = []
    best = None
    best_count = -1
    for index in indexes:
        capture.set(cv2.CAP_PROP_POS_FRAMES, int(index))
        ok, frame = capture.read()
        if not ok:
            continue
        boxes = _filter(_infer(frame), targets)
        annotated = _draw(frame, boxes)
        image = _jpeg(annotated)
        images.append(image)
        all_boxes.extend(boxes)
        if len(boxes) > best_count:
            best_count = len(boxes)
            best = image
    capture.release()
    return {
        "summary": _reply(targets, all_boxes),
        "detections": all_boxes[:40],
        "image": best,
        "images": images,
        "targets": sorted(targets),
        "frames": len(images),
    }
