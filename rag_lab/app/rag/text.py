"""Токенизация, лёгкий стемминг и BM25 для русских текстов.

Без внешних NLP-библиотек: для корпуса в пару сотен абзацев этого хватает,
а Docker-образ остаётся маленьким.
"""

from __future__ import annotations

import math
import re
from collections import Counter

WORD_RE = re.compile(r"[a-zа-яё0-9]+", re.IGNORECASE)

STOP = {
    "а", "без", "более", "бы", "был", "была", "были", "было", "быть", "в",
    "вам", "вас", "весь", "во", "вот", "все", "всего", "вы", "где", "да",
    "даже", "для", "до", "его", "ее", "если", "есть", "еще", "же", "за",
    "здесь", "и", "из", "или", "им", "их", "к", "как", "какая", "какие",
    "какой", "когда", "кто", "куда", "ли", "мне", "может", "можно", "мы",
    "на", "над", "нам", "нас", "не", "него", "нее", "нет", "ни", "но",
    "ну", "о", "об", "он", "она", "они", "оно", "от", "по", "под", "при",
    "про", "с", "сам", "сво", "себе", "так", "также", "там", "те", "тем",
    "то", "того", "тоже", "той", "только", "том", "ты", "у", "уже", "чего",
    "чей", "чем", "что", "чтобы", "чуть", "эта", "эти", "это", "этот", "я",
}

# Слова, которые студенты пишут в запросах, а в тексте они выглядят иначе.
SYNONYMS = {
    "универ": "книту",
    "университет": "книту",
    "вуз": "книту",
    "институт": "книту",
    "кгту": "книту",
    "кхти": "книту",
    "kstu": "книту",
    "комп": "компьютер",
    "компик": "компьютер",
    "компьютерный": "компьютер",
    "компьютерная": "компьютер",
    "компьютеры": "компьютер",
    "класс": "компьютер",
    "аудитория": "компьютер",
    "комната": "компьютер",
    "кабинет": "компьютер",
    "еда": "столовая",
    "поесть": "столовая",
    "пообедать": "столовая",
    "перекусить": "столовая",
    "общага": "общежитие",
    "общагу": "общежитие",
    "стипендия": "стипенд",
    "обед": "столовая",
    "буфет": "столовая",
    "столовая": "столовая",
    "пряники": "пряник",
    "печенье": "пряник",
    "магазин": "трафик",
    "магаз": "трафик",
    "канцелярия": "трафик",
    "корпус": "корпус",
    "здание": "корпус",
    "адрес": "адрес",
    "находится": "адрес",
    "расположен": "адрес",
    "сайт": "сайт",
    "ректор": "ректор",
    "телефон": "телефон",
    "стоимость": "стоимость",
    "обучение": "обучение",
}

SUFFIXES = (
    "иями", "ями", "ами", "ов", "ев", "ий", "ый", "ая", "ое", "ые", "ие",
    "ому", "ему", "ого", "его", "ой", "ей", "ую", "юю", "ых", "их", "ым",
    "им", "ом", "ем", "ах", "ях", "ам", "ям", "ы", "и", "а", "я", "о", "е",
    "у", "ю", "ь",
)


def normalize(text: str) -> str:
    return " ".join(text.lower().replace("ё", "е").split())


def stem(word: str) -> str:
    if len(word) <= 4:
        return word
    for suffix in SUFFIXES:
        if len(word) - len(suffix) >= 4 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def tokens(text: str) -> list[str]:
    result = []
    for raw in WORD_RE.findall(normalize(text)):
        if raw in STOP:
            continue
        word = SYNONYMS.get(raw, raw)
        if word in STOP:
            continue
        result.append(stem(word))
    return result


def token_set(text: str) -> set[str]:
    return set(tokens(text))


class BM25:
    """Классический BM25 по заранее известным документам."""

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs = [tokens(text) for text in documents]
        self.lengths = [len(doc) for doc in self.docs]
        self.avg = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        self.tf = [Counter(doc) for doc in self.docs]
        self.df: Counter[str] = Counter()
        for doc in self.docs:
            self.df.update(set(doc))
        self.n = len(self.docs)

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1.0 + (self.n - df + 0.5) / (df + 0.5))

    def scores(self, query: str) -> list[float]:
        q_terms = tokens(query)
        if not q_terms or not self.docs:
            return [0.0] * self.n
        result = []
        for index, tf in enumerate(self.tf):
            length = self.lengths[index] or 1
            score = 0.0
            for term in set(q_terms):
                freq = tf.get(term, 0)
                if not freq:
                    continue
                score += self.idf(term) * freq * (self.k1 + 1) / (
                    freq + self.k1 * (1 - self.b + self.b * length / (self.avg or 1))
                )
            result.append(score)
        return result


def cosine(a: list[float] | "object", b: list[float] | "object") -> float:
    import numpy as np

    left = np.asarray(a, dtype=np.float32)
    right = np.asarray(b, dtype=np.float32)
    if left.size == 0 or right.size == 0 or left.size != right.size:
        return 0.0
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator == 0.0:
        return 0.0
    return float(np.dot(left, right) / denominator)
