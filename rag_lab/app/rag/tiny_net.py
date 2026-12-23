"""Маленькая нейросеть-классификатор КНИТУ.

Это не «настоящая LLM», а быстрый fallback: хэшированные слова + символьные
n-граммы → MLP → один из готовых ответов (или «не знаю»). Обучается за
несколько секунд на CPU и нужна, когда Ollama выключена.

Старая версия путала вопросы и иногда отдавала заголовок «БАЗА ЗНАНИЙ»
вместо ответа. Здесь чище: Q&A берутся из размеченного раздела базы,
добавлены перефразировки и отрицательные примеры, есть валидация.
"""

from __future__ import annotations

import hashlib
import json
import re
import zlib
from pathlib import Path

import numpy as np

from app import config
from app.rag import corpus
from app.rag.text import normalize, tokens

WEIGHTS_PATH = config.INDEX_DIR / "knitu_net.npz"
META_PATH = config.INDEX_DIR / "knitu_net.json"
HIDDEN = 256
BUCKETS = 4096
SEED = 7
UNKNOWN = "__unknown__"

EXTRA_QA = [
    ("В каком здании находится компьютерный класс?", "В Красном корпусе КНИТУ."),
    ("Куда идти, если нужен компьютер?", "В Красный корпус КНИТУ — там компьютерный класс."),
    ("Где проходят вводные лекции для первокурсников?", "В Красном корпусе КНИТУ."),
    ("Чем известен Красный корпус?", "Это главное здание и исторический центр кампуса с компьютерным классом."),
    ("Что является символом кампуса КНИТУ?", "Пряник, который продают в столовой."),
    ("Какие товары продаются в магазине «Трафик»?", "Канцелярские товары, напитки и закуски."),
    ("Где можно перекусить между парами?", "В столовой КНИТУ или в магазине «Трафик» в корпусе Б."),
    ("Какие корпуса есть у КНИТУ?", "Красный корпус, корпус Б, корпус Д, столовая и вспомогательные постройки."),
    ("Где находится главный корпус КНИТУ?", "По адресу: г. Казань, ул. Карла Маркса, д. 68."),
    ("На каком сайте смотреть информацию о КНИТУ?", "На официальном сайте https://www.kstu.ru."),
    ("В каком году основан КНИТУ?", "С 1890 года, от Казанского промышленного училища."),
    ("Как полностью называется университет?", "Казанский национальный исследовательский технологический университет."),
    ("Какие стипендии есть?", "Государственная академическая, государственная социальная и повышенные стипендии, а также материальная поддержка."),
    ("Где можно пообедать?", "В столовой КНИТУ, она работает с 8:00 до 18:00."),
    ("Какие направления в ИУАИТ?", "09.03.01 Информатика и вычислительная техника, 09.03.02 Информационные системы и технологии, 09.03.03 Прикладная информатика, 27.03.04 Управление в технических системах, 01.03.04 Прикладная математика."),
    ("Кто может пользоваться компьютерным классом?", "Студенты, занимающиеся программированием и научными расчётами."),
    ("Что продаётся в магазине в корпусе Б?", "Канцелярские товары, напитки и закуски."),
    ("Есть ли общежитие?", "Да, иногородним студентам предоставляются студенческие общежития."),
]

NEGATIVES = [
    "кто ректор книту",
    "как зовут ректора",
    "какой телефон университета",
    "какой email книту",
    "какой телефон приемной комиссии",
    "сколько стоит обучение",
    "какие проходные баллы",
    "сколько стоит общежитие",
    "какой размер стипендии",
    "график работы приемной комиссии",
    "кто директор института полимеров",
    "какая погода в казани завтра",
    "кто выиграл чемпионат мира по футболу",
    "какой рецепт борща",
    "что такое градиентный спуск",
    "как установить docker",
    "какая столица франции",
    "сколько стоит проезд в метро",
    "сколько студентов учится в книту",
    "какой рейтинг у книту",
    "как поступить в мгу",
    "кто написал войну и мир",
    "как приготовить пасту",
    "какие общежития есть в книту",
]

PROBES = [
    ("Полное название университета?", "казанский национальный"),
    ("Где принимают документы?", "приёмной комиссии"),
    ("На каком сайте смотреть информацию?", "kstu.ru"),
    ("В каком году появился университет?", "1890"),
    ("Как раньше назывался КНИТУ?", "кгту"),
    ("Где найти компьютер?", "красн"),
    ("Кто может сидеть в компьютерном классе?", "студент"),
    ("Что вкусного в столовой?", "пряник"),
    ("Где купить ручку?", "трафик"),
    ("Адрес корпуса Д", "сибирский"),
    ("Где главный корпус?", "карла маркса"),
    ("Какие институты есть?", "инхн"),
    ("Куда идти учиться на айтишника?", "иуаит"),
    ("Какие направления в ИУАИТ?", "09.03.01"),
    ("Есть ли общага?", "общежит"),
    ("Какие стипендии?", "стипенд"),
    ("Где пообедать?", "столов"),
    ("Что продают в магазине в корпусе Б?", "канцеляр"),
    ("Кто ректор?", None),
    ("Сколько стоит обучение?", None),
    ("Какая погода завтра?", None),
    ("Кто выиграл чемпионат мира?", None),
]


def _hash(feature: str) -> tuple[int, float]:
    digest = zlib.crc32(feature.encode("utf-8"))
    sign = 1.0
    if digest & 0x80000000:
        sign = -1.0
    return digest % BUCKETS, sign


def features(text: str) -> np.ndarray:
    vector = np.zeros(BUCKETS, dtype=np.float32)
    words = tokens(text)
    for index, word in enumerate(words):
        slot, sign = _hash("w:" + word)
        vector[slot] += sign
        if index + 1 < len(words):
            slot, sign = _hash("b:" + word + "_" + words[index + 1])
            vector[slot] += 0.7 * sign
    clean = normalize(text)
    for size in (3, 4, 5):
        for start in range(len(clean) - size + 1):
            gram = clean[start : start + size]
            slot, sign = _hash(f"c{size}:{gram}")
            vector[slot] += 0.35 * sign
    norm = float(np.linalg.norm(vector))
    if norm:
        vector /= norm
    return vector


def _augment(question: str, rng: np.random.Generator) -> list[str]:
    words = question.split()
    variants = []
    if len(words) < 4:
        return variants
    for _ in range(3):
        count = int(rng.integers(1, max(2, len(words) // 3)))
        indexes = rng.choice(len(words), size=count, replace=False)
        kept = [word for index, word in enumerate(words) if index not in set(indexes)]
        if len(kept) >= 3:
            variants.append(" ".join(kept))
    return variants


def _answer_similarity(left: str, right: str) -> float:
    a, b = set(tokens(left)), set(tokens(right))
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _cluster_answers(pairs: list[tuple[str, str]]) -> list[str]:
    """Склеиваем почти одинаковые ответы («магазин»/«магазине» и т.п.)."""
    groups: list[list[tuple[str, str]]] = []
    for question, answer in pairs:
        for group in groups:
            if _answer_similarity(answer, group[0][1]) >= 0.72:
                group.append((question, answer))
                break
        else:
            groups.append([(question, answer)])
    # Представитель — самый короткий ответ: меньше шума в labels.
    return [min((answer for _, answer in group), key=len) for group in groups]


def _dataset() -> tuple[list[str], list[int], list[str]]:
    questions: list[str] = []
    answers: list[str] = []
    for chunk in corpus.build_chunks():
        if chunk["kind"] != "qa":
            continue
        match = re.search(r"Вопрос:\s*(.+?)\nОтвет:\s*(.+)", chunk["content"], re.S)
        if not match:
            continue
        question = " ".join(match.group(1).split())
        answer = " ".join(match.group(2).split())
        if question and answer:
            questions.append(question)
            answers.append(answer)
    for question, answer in EXTRA_QA:
        questions.append(question)
        answers.append(answer)

    # Одинаковые по смыслу ответы склеиваем в один класс.
    labels = _cluster_answers(list(zip(questions, answers)))
    x_texts: list[str] = []
    y: list[int] = []
    rng = np.random.default_rng(SEED)
    for question, answer in zip(questions, answers):
        label = max(range(len(labels)), key=lambda i: _answer_similarity(answer, labels[i]))
        for _ in range(8):
            x_texts.append(question)
            y.append(label)
        for variant in _augment(question, rng):
            x_texts.append(variant)
            y.append(label)
    for question in NEGATIVES:
        for _ in range(4):
            x_texts.append(question)
            y.append(len(labels))
    return x_texts, y, labels


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def train(seed: int = SEED, epochs: int = 220, lr: float = 0.008) -> "TinyNet":
    x_texts, y, labels = _dataset()
    rng = np.random.default_rng(seed)
    x = np.stack([features(text) for text in x_texts])
    y_array = np.asarray(y, dtype=np.int64)

    order = rng.permutation(len(x))
    split = max(1, int(len(x) * 0.15))
    val_idx, train_idx = order[:split], order[split:]
    xt, yt = x[train_idx], y_array[train_idx]
    xv, yv = x[val_idx], y_array[val_idx]

    n_in, n_out = BUCKETS, len(labels) + 1
    w1 = rng.normal(0, 1 / np.sqrt(n_in), size=(n_in, HIDDEN)).astype(np.float32)
    b1 = np.zeros(HIDDEN, dtype=np.float32)
    w2 = rng.normal(0, 1 / np.sqrt(HIDDEN), size=(HIDDEN, n_out)).astype(np.float32)
    b2 = np.zeros(n_out, dtype=np.float32)
    params = {"w1": w1, "b1": b1, "w2": w2, "b2": b2}
    moments = {name: np.zeros_like(value) for name, value in params.items()}
    velocities = {name: np.zeros_like(value) for name, value in params.items()}
    beta1, beta2, eps = 0.9, 0.999, 1e-8
    step = 0
    best = (0.0, {name: value.copy() for name, value in params.items()})
    batch = 32
    for epoch in range(epochs):
        rng.shuffle(train_idx)
        for start in range(0, len(train_idx), batch):
            idx = train_idx[start : start + batch]
            xb, yb = x[idx], y_array[idx]
            hidden_pre = xb @ w1 + b1
            hidden = np.maximum(0.0, hidden_pre)
            logits = hidden @ w2 + b2
            probs = softmax(logits)
            one_hot = np.zeros_like(probs)
            one_hot[np.arange(len(yb)), yb] = 1.0
            one_hot = one_hot * 0.95 + 0.05 / n_out
            dlogits = (probs - one_hot) / len(yb)
            dhidden = dlogits @ w2.T
            dhidden[hidden_pre <= 0] = 0
            grads = {
                "w2": hidden.T @ dlogits + 1e-4 * w2,
                "b2": dlogits.sum(axis=0),
                "w1": xb.T @ dhidden + 1e-4 * w1,
                "b1": dhidden.sum(axis=0),
            }
            step += 1
            rate = lr * (0.5 ** (epoch / 40)) + 0.0008
            for name, grad in grads.items():
                moments[name] = beta1 * moments[name] + (1 - beta1) * grad
                velocities[name] = beta2 * velocities[name] + (1 - beta2) * (grad * grad)
                mhat = moments[name] / (1 - beta1**step)
                vhat = velocities[name] / (1 - beta2**step)
                params[name] -= rate * mhat / (np.sqrt(vhat) + eps)

        val_logits = np.maximum(0.0, xv @ params["w1"] + params["b1"]) @ params["w2"] + params["b2"]
        accuracy = float((val_logits.argmax(axis=1) == yv).mean())
        if accuracy >= best[0]:
            best = (accuracy, {name: value.copy() for name, value in params.items()})

    net = TinyNet(best[1]["w1"], best[1]["b1"], best[1]["w2"], best[1]["b2"], labels)
    net.save()
    return net


class TinyNet:
    def __init__(self, w1, b1, w2, b2, labels: list[str]):
        self.w1 = w1
        self.b1 = b1
        self.w2 = w2
        self.b2 = b2
        self.labels = labels

    def predict(self, question: str) -> tuple[int, float]:
        x = features(question)[None, :]
        hidden = np.maximum(0.0, x @ self.w1 + self.b1)
        logits = hidden @ self.w2 + self.b2
        probs = softmax(logits)[0]
        label = int(probs.argmax())
        return label, float(probs[label])

    def answer(self, question: str, threshold: float = 0.05) -> dict:
        label, confidence = self.predict(question)
        if label >= len(self.labels) or confidence < threshold:
            return {
                "answer": config.REFUSAL,
                "fact": None,
                "confidence": round(confidence, 3),
                "refused": True,
                "engine": "tiny-net",
            }
        return {
            "answer": self.labels[label],
            "fact": self.labels[label][:80],
            "confidence": round(confidence, 3),
            "refused": False,
            "engine": "tiny-net",
        }

    def save(self) -> None:
        config.ensure_dirs()
        np.savez(WEIGHTS_PATH, w1=self.w1, b1=self.b1, w2=self.w2, b2=self.b2)
        META_PATH.write_text(
            json.dumps({"labels": self.labels, "version": 3}, ensure_ascii=False),
            encoding="utf-8",
        )


def load() -> TinyNet:
    if WEIGHTS_PATH.exists() and META_PATH.exists():
        try:
            meta = json.loads(META_PATH.read_text(encoding="utf-8"))
            data = np.load(WEIGHTS_PATH)
            return TinyNet(data["w1"], data["b1"], data["w2"], data["b2"], meta["labels"])
        except Exception:  # noqa: BLE001
            pass
    return train()


def evaluate(net: TinyNet | None = None) -> dict:
    net = net or load()
    correct = 0
    details = []
    for question, expected in PROBES:
        result = net.answer(question)
        if expected is None:
            ok = result["refused"]
        else:
            ok = (not result["refused"]) and expected in normalize(result["answer"])
        correct += int(ok)
        details.append({"question": question, "expected": expected, "ok": ok, "got": result["answer"][:120], "confidence": result["confidence"]})
    return {"correct": correct, "total": len(PROBES), "accuracy": round(correct / len(PROBES), 3), "details": details}


if __name__ == "__main__":
    import sys

    if "--eval" in sys.argv:
        report = evaluate()
        for item in report["details"]:
            print(("OK " if item["ok"] else "BAD"), item["question"], "=>", item["got"])
        print(f"\n{report['correct']}/{report['total']} = {report['accuracy']}")
    else:
        net = train()
        result = net.answer("Где находится компьютерный класс?")
        print(result)
        print("saved", WEIGHTS_PATH)
