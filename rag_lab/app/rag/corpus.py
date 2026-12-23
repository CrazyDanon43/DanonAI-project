"""Нарезка исходных текстов про КНИТУ на чанки.

Два источника:
  * data/raw/about-knitu.txt          — исходный текст про кампус;
  * data/raw/knitu_knowledge_base.txt — структурированная база с разделами и В/О.

Задача парсера — не «скормить всё целиком», а сделать аккуратные куски
по 300–800 символов с заголовком раздела, чтобы RAG находил нужный абзац,
а не половину документа.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from app import config

SECTION_RE = re.compile(r"\n={5,}\n")
QA_RE = re.compile(r"(?:^|\n)В:\s*(.+?)\nО:\s*(.+?)(?=\nВ:|\Z)", re.S)
NUMBERED_RE = re.compile(r"(?m)^(\d+\.\d+\.?\s+[^\n]{3,80})$")
STYLE_RE = re.compile(r"^-{5,}$|^ТЕКСТ\s+\d+.*$", re.I)

DROP_PREFIXES = (
    "важно",
    "примечание",
    "шаблон",
    "список корпусов",
    "конец файла",
    "эта база",
    "файл ",
    "дата ",
    "версия ",
    "источник:",
    "вот несколько новых текстов",
    "полезно для обучения",
)

MIN_CHUNK = 80
MAX_CHUNK = 950
TARGET_CHUNK = 620


def _clean(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [part.strip() for part in parts if part.strip()]


def _split_long(text: str, limit: int = MAX_CHUNK) -> list[str]:
    if len(text) <= limit:
        return [text]
    result: list[str] = []
    current = ""
    for sentence in _sentences(text):
        if len(current) + len(sentence) + 1 <= limit:
            current = f"{current} {sentence}".strip()
            continue
        if current:
            result.append(current)
        current = sentence
    if current:
        result.append(current)
    return result


def _merge_paragraphs(paragraphs: list[str], target: int = TARGET_CHUNK) -> list[str]:
    merged: list[str] = []
    current = ""
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) > MAX_CHUNK:
            if current:
                merged.append(current)
                current = ""
            merged.extend(_split_long(paragraph))
            continue
        if not current:
            current = paragraph
        elif len(current) + len(paragraph) + 1 <= target:
            current = f"{current} {paragraph}"
        else:
            merged.append(current)
            current = paragraph
    if current:
        merged.append(current)
    return [item for item in merged if len(item) >= MIN_CHUNK]


def _is_meta(line: str) -> bool:
    low = line.strip().lower()
    if not low:
        return True
    if set(low) <= {"=", "-"}:
        return True
    return any(low.startswith(prefix) for prefix in DROP_PREFIXES)


def _chunk(source: str, section: str, kind: str, content: str, order: int) -> dict:
    content = _clean(content)
    ident = hashlib.sha1(f"{source}|{section}|{content}".encode()).hexdigest()[:16]
    return {
        "id": ident,
        "source": source,
        "section": section,
        "kind": kind,
        "content": content,
        "ord": order,
    }


def _parse_kb(path: Path) -> list[dict]:
    raw = _clean(path.read_text(encoding="utf-8"))
    parts = [part.strip() for part in SECTION_RE.split(raw) if part.strip()]
    chunks: list[dict] = []
    order = 0

    index = 1
    while index + 1 < len(parts):
        title = " ".join(parts[index].split())
        body = parts[index + 1]
        index += 2
        if not title or title.lower().startswith("база знаний"):
            continue
        if "вопросы и ответы" in title.lower():
            for match in QA_RE.finditer(body):
                question = " ".join(match.group(1).split())
                answer = " ".join(match.group(2).split())
                if not question or not answer:
                    continue
                if set(answer) <= {"=", "-"} or answer.upper().startswith("БАЗА ЗНАНИЙ"):
                    continue
                chunks.append(
                    _chunk(
                        path.name,
                        title,
                        "qa",
                        f"Вопрос: {question}\nОтвет: {answer}",
                        order,
                    )
                )
                order += 1
            continue

        # Разбиваем тело по подзаголовкам 3.1., 3.2. и по горизонтальным линиям.
        body = re.sub(r"\n-{5,}\n", "\n", body)
        pieces = NUMBERED_RE.split(body)
        # pieces = [до, заголовок1, текст1, заголовок2, текст2, ...]
        groups: list[tuple[str, str]] = []
        if len(pieces) > 1:
            if pieces[0].strip():
                groups.append((title, pieces[0]))
            for i in range(1, len(pieces), 2):
                heading = " ".join(pieces[i].split())
                text = pieces[i + 1] if i + 1 < len(pieces) else ""
                groups.append((f"{title} · {heading}", text))
        else:
            groups.append((title, body))

        for group_title, text in groups:
            text = "\n".join(line for line in text.splitlines() if not _is_meta(line))
            paragraphs = [p for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
            paragraphs = [" ".join(p.split()) for p in paragraphs]
            for piece in _merge_paragraphs(paragraphs):
                chunks.append(_chunk(path.name, group_title, "section", piece, order))
                order += 1
    return chunks


def _parse_about(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8")
    paragraphs: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        nonlocal buffer
        text = " ".join(" ".join(buffer).split())
        buffer = []
        if text:
            paragraphs.append(text)

    for line in raw.splitlines():
        clean = line.strip()
        if not clean or set(clean) <= {"-"} or STYLE_RE.match(clean):
            flush()
            continue
        low = clean.lower()
        if low.startswith("вот несколько новых текстов") or low.startswith("полезно для обучения"):
            continue
        if low.startswith("текст ") and ":" in low and len(clean) < 90:
            flush()
            continue
        buffer.append(clean)
    flush()

    chunks: list[dict] = []
    order = 0
    for piece in _merge_paragraphs(paragraphs):
        chunks.append(_chunk(path.name, "Исходный текст про кампус", "source", piece, order))
        order += 1
    return chunks


NUMBERED_HEADING_RE = re.compile(r"(?m)^(\d+(?:\.\d+)*\.?\s+[А-ЯЁ][^\n]{2,90})$")


def _parse_numbered(path: Path) -> list[dict]:
    """Файлы-справки с разделами «1. ...», «5.1. ...» без =====."""
    raw = _clean(path.read_text(encoding="utf-8"))
    lines = raw.splitlines()
    groups: list[tuple[str, list[str]]] = []
    current_title = "Общее"
    current: list[str] = []
    for line in lines:
        match = NUMBERED_HEADING_RE.match(line.strip())
        if match:
            if current:
                groups.append((current_title, current))
            current_title = " ".join(match.group(1).split())
            current = []
        elif _is_meta(line):
            continue
        else:
            current.append(line)
    if current:
        groups.append((current_title, current))

    chunks: list[dict] = []
    order = 0
    for title, body_lines in groups:
        text = "\n".join(body_lines)
        paragraphs = [" ".join(part.split()) for part in re.split(r"\n\s*\n|\n", text) if part.strip()]
        for piece in _merge_paragraphs(paragraphs):
            chunks.append(_chunk(path.name, title, "section", piece, order))
            order += 1
    return chunks


def _shingles(text: str, size: int = 4) -> set[str]:
    words = re.findall(r"[a-zа-яё0-9]+", text.lower().replace("ё", "е"))
    if len(words) < size:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i : i + size]) for i in range(len(words) - size + 1)}


def _is_duplicate(text: str, seen: list[set[str]], threshold: float = 0.82) -> bool:
    current = _shingles(text)
    if not current:
        return True
    for other in seen:
        if not other:
            continue
        union = len(current | other)
        if union and len(current & other) / union >= threshold:
            return True
    return False


def build_chunks() -> list[dict]:
    config.ensure_dirs()
    chunks: list[dict] = []
    for path in sorted(config.RAW_DIR.glob("*.txt")):
        if path.name.startswith("about-"):
            parsed = _parse_about(path)
        else:
            raw = _clean(path.read_text(encoding="utf-8"))
            parts = [part for part in SECTION_RE.split(raw) if part.strip()]
            parsed = _parse_kb(path) if len(parts) >= 3 else _parse_numbered(path)
        chunks.extend(parsed)

    # Убираем почти-дубли: в about-knitu.txt одни и те же факты повторяются
    # в трёх стилях, а в knowledge_base они ещё раз пересказаны.
    unique: list[dict] = []
    seen: list[set[str]] = []
    for chunk in sorted(chunks, key=lambda item: (item["source"], item["ord"])):
        content = chunk["content"]
        if len(content) < MIN_CHUNK:
            continue
        if _is_duplicate(content, seen):
            continue
        seen.append(_shingles(content))
        unique.append(chunk)

    # Пересчитываем ord после фильтрации.
    for order, chunk in enumerate(unique):
        chunk["ord"] = order
    return unique


def corpus_text() -> str:
    return "\n\n".join(chunk["content"] for chunk in build_chunks())


if __name__ == "__main__":
    items = build_chunks()
    print(f"chunks: {len(items)}")
    for item in items:
        print(f"\n[{item['id']}] {item['source']} :: {item['section']} :: {item['kind']}")
        print(item["content"][:180].replace("\n", " "))
