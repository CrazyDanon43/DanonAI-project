"""Эмбеддинги через Ollama.

Ollama — единственный внешний сервис, который остаётся на хосте.
Если он выключен или модель не скачана, RAG не падает: поиск переходит
на лексический BM25, а чат честно сообщает об ошибке.
"""

from __future__ import annotations

from typing import Iterable

import requests

from app import config


class EmbeddingError(RuntimeError):
    pass


class Embedder:
    def __init__(self, url: str | None = None, model: str | None = None, timeout: int = 180):
        self.url = (url or config.OLLAMA_URL).rstrip("/")
        self.model = model or config.EMBED_MODEL
        self.timeout = timeout
        self.session = requests.Session()

    def health(self) -> tuple[bool, str]:
        try:
            response = self.session.get(f"{self.url}/api/tags", timeout=2)
            response.raise_for_status()
            names = {item.get("name", "") for item in response.json().get("models", [])}
        except Exception as exc:  # noqa: BLE001 - health не должен падать
            return False, f"Ollama недоступна: {exc}"
        if not any(name == self.model or name.startswith(f"{self.model}:") for name in names):
            return False, f"Модель {self.model} не скачана"
        return True, "ok"

    def embed(self, texts: Iterable[str]) -> list[list[float]]:
        items = [text for text in texts if text and text.strip()]
        if not items:
            return []
        try:
            response = self.session.post(
                f"{self.url}/api/embed",
                json={"model": self.model, "input": items},
                timeout=self.timeout,
            )
            if response.status_code == 404:
                return [self._embed_one(text) for text in items]
            response.raise_for_status()
            payload = response.json()
            vectors = payload.get("embeddings")
            if vectors is None and "embedding" in payload:
                vectors = [payload["embedding"]]
            if not vectors or len(vectors) != len(items):
                raise EmbeddingError("Ollama вернула неожиданный формат эмбеддингов")
            return [[float(value) for value in vector] for vector in vectors]
        except EmbeddingError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError(f"Не удалось получить эмбеддинги: {exc}") from exc

    def embed_one(self, text: str) -> list[float]:
        vectors = self.embed([text])
        if not vectors:
            raise EmbeddingError("Пустой текст")
        return vectors[0]

    def _embed_one(self, text: str) -> list[float]:
        response = self.session.post(
            f"{self.url}/api/embeddings",
            json={"model": self.model, "prompt": text},
            timeout=self.timeout,
        )
        response.raise_for_status()
        vector = response.json().get("embedding")
        if not vector:
            raise EmbeddingError("Ollama не вернула эмбеддинг")
        return [float(value) for value in vector]
