"""Хранилище чанков и эмбеддингов.

В Docker используется PostgreSQL + pgvector, локально — маленький
numpy-индекс в data/index. Интерфейс одинаковый, поэтому приложение
не зависит от того, поднята ли база.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np

from app import config

LOCAL_JSON = config.INDEX_DIR / "rag_chunks.json"
LOCAL_VECTORS = config.INDEX_DIR / "rag_vectors.npy"


def normalize(vectors: np.ndarray) -> np.ndarray:
    if vectors.size == 0:
        return vectors
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (vectors / norms).astype(np.float32)


class StoreError(RuntimeError):
    pass


class LocalStore:
    backend = "local"

    def __init__(self) -> None:
        self.chunks: list[dict] = []
        self.vectors: np.ndarray | None = None
        self.signature: str = ""
        self._load()

    def _load(self) -> None:
        if not LOCAL_JSON.exists() or not LOCAL_VECTORS.exists():
            return
        try:
            meta = json.loads(LOCAL_JSON.read_text(encoding="utf-8"))
            self.chunks = meta.get("chunks", [])
            self.signature = meta.get("signature", "")
            self.vectors = np.load(LOCAL_VECTORS)
        except Exception:  # noqa: BLE001 - битый кэш просто пересоберём
            self.chunks = []
            self.vectors = None
            self.signature = ""

    def sync(self, chunks: list[dict], vectors: np.ndarray | None, signature: str, model: str) -> None:
        config.ensure_dirs()
        self.chunks = chunks
        self.signature = signature
        self.vectors = normalize(vectors) if vectors is not None and len(vectors) else None
        payload = {
            "signature": signature,
            "model": model,
            "dim": int(self.vectors.shape[1]) if self.vectors is not None else 0,
            "chunks": chunks,
        }
        tmp = LOCAL_JSON.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, LOCAL_JSON)
        if self.vectors is not None:
            tmp_vec = LOCAL_VECTORS.with_name("rag_vectors.tmp.npy")
            np.save(tmp_vec, self.vectors)
            os.replace(tmp_vec, LOCAL_VECTORS)
        elif LOCAL_VECTORS.exists():
            LOCAL_VECTORS.unlink(missing_ok=True)

    def vector_scores(self, query_vector: list[float], limit: int = 50) -> dict[str, float]:
        if self.vectors is None or not len(self.vectors) or not self.chunks:
            return {}
        query = np.asarray(query_vector, dtype=np.float32)
        norm = float(np.linalg.norm(query)) or 1.0
        query = query / norm
        if query.shape[0] != self.vectors.shape[1]:
            return {}
        scores = self.vectors @ query
        order = np.argsort(scores)[::-1][:limit]
        return {self.chunks[int(index)]["id"]: float(scores[int(index)]) for index in order}


class PostgresStore:
    backend = "postgres"

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        self.chunks: list[dict] = []
        self.signature: str = ""
        # Проверяем доступность сразу, но соединение не держим.
        self._connect().close()
        try:
            self.signature = self._meta("signature") or ""
        except Exception:  # noqa: BLE001
            self.signature = ""

    def _connect(self):
        import psycopg2

        last_error: Exception | None = None
        for attempt in range(8):
            try:
                return psycopg2.connect(self.dsn, connect_timeout=5)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                time.sleep(min(1.5 * (attempt + 1), 6))
        raise StoreError(f"PostgreSQL недоступен: {last_error}")

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS rag_chunks (
                        id TEXT PRIMARY KEY,
                        source TEXT NOT NULL,
                        section TEXT NOT NULL,
                        kind TEXT NOT NULL,
                        content TEXT NOT NULL,
                        ord INTEGER NOT NULL,
                        embedding vector
                    )
                    """
                )
                cur.execute(
                    "CREATE TABLE IF NOT EXISTS rag_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
                )
                cur.execute(
                    "CREATE INDEX IF NOT EXISTS rag_chunks_ord_idx ON rag_chunks (ord)"
                )

    def _meta(self, key: str) -> str | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT value FROM rag_meta WHERE key = %s", (key,))
                row = cur.fetchone()
                return row[0] if row else None

    def _set_meta(self, values: dict[str, str]) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                for key, value in values.items():
                    cur.execute(
                        """
                        INSERT INTO rag_meta (key, value) VALUES (%s, %s)
                        ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                        """,
                        (key, value),
                    )

    def _load_chunks(self) -> list[dict]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, source, section, kind, content, ord FROM rag_chunks ORDER BY ord"
                )
                rows = cur.fetchall()
        return [
            {
                "id": row[0],
                "source": row[1],
                "section": row[2],
                "kind": row[3],
                "content": row[4],
                "ord": row[5],
            }
            for row in rows
        ]

    def sync(self, chunks: list[dict], vectors: np.ndarray | None, signature: str, model: str) -> None:
        self._ensure_schema()
        stored = self._meta("signature")
        if stored == signature:
            existing = self._load_chunks()
            if len(existing) == len(chunks):
                self.chunks = existing
                self.signature = signature
                return

        normalized = normalize(vectors) if vectors is not None and len(vectors) else None
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE rag_chunks")
                for index, chunk in enumerate(chunks):
                    vector = None
                    if normalized is not None and index < len(normalized):
                        vector = "[" + ",".join(f"{value:.7f}" for value in normalized[index]) + "]"
                    cur.execute(
                        """
                        INSERT INTO rag_chunks
                            (id, source, section, kind, content, ord, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                        """,
                        (
                            chunk["id"],
                            chunk["source"],
                            chunk["section"],
                            chunk["kind"],
                            chunk["content"],
                            chunk["ord"],
                            vector,
                        ),
                    )
        self._set_meta(
            {
                "signature": signature,
                "model": model,
                "dim": str(normalized.shape[1]) if normalized is not None else "0",
                "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        self.chunks = chunks
        self.signature = signature

    def vector_scores(self, query_vector: list[float], limit: int = 50) -> dict[str, float]:
        if not self.chunks:
            return {}
        vector = "[" + ",".join(f"{float(value):.7f}" for value in query_vector) + "]"
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT id, embedding <=> %s::vector AS distance
                        FROM rag_chunks
                        WHERE embedding IS NOT NULL
                        ORDER BY distance
                        LIMIT %s
                        """,
                        (vector, limit),
                    )
                    rows = cur.fetchall()
        except Exception as exc:  # noqa: BLE001
            raise StoreError(f"Ошибка векторного поиска: {exc}") from exc
        return {row[0]: 1.0 - float(row[1]) for row in rows}


def build_store(dsn: str | None = None) -> tuple[LocalStore | PostgresStore, str]:
    """Возвращает хранилище и человекочитаемый статус."""
    dsn = (dsn if dsn is not None else config.DATABASE_URL).strip()
    if dsn:
        try:
            store = PostgresStore(dsn)
            store._ensure_schema()
            return store, "postgres"
        except Exception as exc:  # noqa: BLE001
            return LocalStore(), f"postgres недоступен ({exc}); локальный индекс"
    return LocalStore(), "local"
