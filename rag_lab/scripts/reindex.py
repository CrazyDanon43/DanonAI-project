#!/usr/bin/env python
"""Пересобрать индекс и переобучить маленькую нейросеть.

Запуск внутри контейнера:
    docker compose exec app python scripts/reindex.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.service import RAG


def main() -> int:
    print("Собираю чанки и эмбеддинги…")
    RAG.ensure_index(force=True)
    health = RAG.health()
    print(f"Чанков: {health['chunks']}, хранилище: {health['store']}, статус: {health['index']}")
    if health["last_error"]:
        print(f"Ошибка: {health['last_error']}")

    if "--no-net" not in sys.argv:
        print("Переобучаю маленькую нейросеть…")
        from app.rag import tiny_net

        tiny_net.train()
        report = tiny_net.evaluate()
        print(f"Нейросеть: {report['correct']}/{report['total']} ({report['accuracy']:.0%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
