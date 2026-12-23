"""Гибридный RAG: pgvector/локальные векторы + BM25 + строгий промпт."""

from __future__ import annotations

import re
import threading
import time

import numpy as np
import requests

from app import config
from app.rag import corpus
from app.rag.embedder import Embedder, EmbeddingError
from app.rag.store import LocalStore, PostgresStore, StoreError, build_store
from app.rag.text import BM25, normalize, tokens

SYSTEM = f"""Ты — ассистент Казанского национального исследовательского технологического университета (КНИТУ).
Отвечай ТОЛЬКО по блоку КОНТЕКСТ ниже.

Правила:
1. Если ответа в контексте нет или его недостаточно — верни ровно одну фразу: «{config.REFUSAL}»
2. Не придумывай ФИО, телефоны, цены, адреса, номера кабинетов и названия, которых нет в контексте.
3. Не упоминай «контекст», «блок», «источник» и не пересказывай задание.
4. Отвечай по-русски, коротко: 1–3 предложения. Если просят список — перечисли пункты.
5. На вопрос не по теме КНИТУ (погода, футбол, рецепты, другие вузы) тоже верни фразу из пункта 1."""

KEY_PHRASES = (
    "пряник",
    "трафик",
    "компьютер",
    "красный корпус",
    "корпус б",
    "корпус д",
    "сибирский тракт",
    "карла маркса",
    "иуаит",
    "институт",
    "стипенд",
    "общежит",
    "сайт",
    "1890",
)

REFUSAL_MARKERS = (
    "не владею",
    "не знаю",
    "нет информации",
    "недостаточно",
    "в контексте нет",
    "контекст не содержит",
    "не указан",
    "не сказано",
    "не располагаю",
)


class RAGService:
    def __init__(self) -> None:
        self.embedder = Embedder()
        self.store: LocalStore | PostgresStore | None = None
        self.store_status = "не инициализировано"
        self.chunks: list[dict] = []
        self.bm25: BM25 | None = None
        self.vectors: np.ndarray | None = None
        self.signature = ""
        self.status = "не инициализировано"
        self.engine = "hybrid"
        self.indexed_at = 0.0
        self.last_error = ""
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ index
    def ensure_index(self, force: bool = False) -> None:
        with self._lock:
            if not force and self.chunks and self.signature == config.index_signature():
                return
            if self.store is None:
                self.store, self.store_status = build_store()
            self.chunks = corpus.build_chunks()
            self.signature = config.index_signature()
            self.bm25 = BM25([self._search_text(chunk) for chunk in self.chunks])
            self.vectors = None

            if not force and self.store is not None and self.store.signature == self.signature:
                self.chunks = self.store.chunks or self.chunks
                self.bm25 = BM25([self._search_text(chunk) for chunk in self.chunks])
                self.status = "ok (кэш)"
                self.indexed_at = time.time()
                return

            vectors: np.ndarray | None = None
            try:
                vectors = self._embed_chunks(self.chunks)
                self.status = "ok"
            except EmbeddingError as exc:
                self.last_error = str(exc)
                self.status = "лексический режим (эмбеддинги недоступны)"
            try:
                assert self.store is not None
                self.store.sync(self.chunks, vectors, self.signature, config.EMBED_MODEL)
                self.vectors = getattr(self.store, "vectors", None)
            except StoreError as exc:
                self.last_error = str(exc)
                self.status = f"ошибка хранилища: {exc}"
            self.indexed_at = time.time()

    def _embed_chunks(self, chunks: list[dict]) -> np.ndarray:
        vectors: list[list[float]] = []
        batch = 12
        for start in range(0, len(chunks), batch):
            part = chunks[start : start + batch]
            vectors.extend(self.embedder.embed([self._embed_text(chunk) for chunk in part]))
        array = np.asarray(vectors, dtype=np.float32)
        if array.ndim != 2 or array.shape[0] != len(chunks):
            raise EmbeddingError("Размерность эмбеддингов не совпала с числом чанков")
        return array

    @staticmethod
    def _embed_text(chunk: dict) -> str:
        if chunk["kind"] == "qa":
            return chunk["content"]
        return f"{chunk['section']}. {chunk['content']}"

    @staticmethod
    def _search_text(chunk: dict) -> str:
        if chunk["kind"] == "qa":
            # В В/О лексика вопроса важнее длинного ответа: иначе BM25
            # топит точный вопрос под длинным списком институтов.
            match = re.search(r"Вопрос:\s*(.+?)\nОтвет:\s*(.+)", chunk["content"], re.S)
            if match:
                return f"{match.group(1)} {match.group(2)[:140]}"
            return chunk["content"]
        return f"{chunk['section']} {chunk['content']}"

    # ----------------------------------------------------------------- search
    def search(self, question: str, top_k: int = 5) -> list[dict]:
        self.ensure_index()
        if not self.chunks:
            return []
        query_vector: list[float] | None = None
        try:
            query_vector = self.embedder.embed_one(question)
        except EmbeddingError as exc:
            self.last_error = str(exc)

        vector_scores: dict[str, float] = {}
        if query_vector is not None and self.store is not None:
            try:
                vector_scores = self.store.vector_scores(query_vector)
            except StoreError as exc:
                self.last_error = str(exc)
        if query_vector is not None and not vector_scores and self.vectors is not None:
            query = np.asarray(query_vector, dtype=np.float32)
            norm = float(np.linalg.norm(query)) or 1.0
            if self.vectors.shape[1] == query.shape[0]:
                cosine = self.vectors @ (query / norm)
                order = np.argsort(cosine)[::-1][:50]
                vector_scores = {self.chunks[int(i)]["id"]: float(cosine[int(i)]) for i in order}

        bm25_scores = self.bm25.scores(question) if self.bm25 else [0.0] * len(self.chunks)
        max_bm25 = max(bm25_scores) if bm25_scores else 0.0
        query_norm = normalize(question)
        query_tokens = set(tokens(question))

        ranked: list[dict] = []
        for index, chunk in enumerate(self.chunks):
            lexical = bm25_scores[index] / max_bm25 if max_bm25 > 0 else 0.0
            semantic = max(0.0, vector_scores.get(chunk["id"], 0.0))
            if vector_scores:
                score = 0.62 * semantic + 0.38 * lexical
            else:
                score = lexical
            low = chunk["content"].lower().replace("ё", "е")
            if any(phrase in query_norm and phrase in low for phrase in KEY_PHRASES):
                score += 0.06
            if chunk["kind"] == "qa":
                score += 0.02
            ranked.append(
                {
                    "id": chunk["id"],
                    "source": chunk["source"],
                    "section": chunk["section"],
                    "kind": chunk["kind"],
                    "content": chunk["content"],
                    "score": round(float(score), 4),
                    "semantic": round(float(semantic), 4),
                    "lexical": round(float(lexical), 4),
                }
            )
        ranked.sort(key=lambda item: item["score"], reverse=True)

        selected: list[dict] = []
        seen: set[str] = set()
        for item in ranked:
            fingerprint = re.sub(r"\W+", " ", item["content"].lower())[:120]
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            selected.append(item)
            if len(selected) >= top_k:
                break
        return selected

    # ----------------------------------------------------------------- answer
    def answer(self, question: str) -> dict:
        question = " ".join(question.split())
        if not question:
            return self._refuse("Пустой вопрос")
        if len(question) > config.MAX_TEXT:
            return self._refuse("Слишком длинный вопрос")

        chunks = self.search(question, top_k=5)
        if not chunks:
            return self._refuse("Ничего не найдено")
        best = chunks[0]
        if best["score"] < 0.18 and best["lexical"] < 0.08:
            return self._refuse("Нет подходящего контекста", best["score"])

        try:
            text = self._ask_llm(question, chunks)
            if not text or self._looks_like_refusal(text):
                return self._refuse("Модель не нашла ответ в контексте", best["score"])
            return {
                "answer": text,
                "confidence": best["score"],
                "sources": self._sources(chunks),
                "engine": "ollama+rag",
                "refused": False,
            }
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"LLM: {exc}"
            try:
                from app.rag import tiny_net

                net_result = tiny_net.load().answer(question)
                if not net_result["refused"]:
                    net_result["sources"] = self._sources(chunks)
                    net_result["confidence"] = best["score"]
                    return net_result
            except Exception:  # noqa: BLE001
                pass
            fallback = self._extractive(best)
            if fallback:
                return {
                    "answer": fallback,
                    "confidence": best["score"],
                    "sources": self._sources(chunks),
                    "engine": "extractive",
                    "refused": False,
                }
            return self._refuse("LLM недоступна", best["score"])

    def _ask_llm(self, question: str, chunks: list[dict]) -> str:
        context = "\n\n".join(
            f"[{index + 1}] {chunk['section']}\n{chunk['content']}"
            for index, chunk in enumerate(chunks)
        )
        prompt = f"КОНТЕКСТ:\n{context}\n\nВОПРОС:\n{question}\n\nОТВЕТ:"
        response = requests.post(
            f"{config.OLLAMA_URL}/api/chat",
            json={
                "model": config.CHAT_MODEL,
                "stream": False,
                "options": {"temperature": 0, "num_predict": 260},
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=180,
        )
        response.raise_for_status()
        return " ".join(((response.json().get("message") or {}).get("content") or "").split())

    @staticmethod
    def _looks_like_refusal(text: str) -> bool:
        low = text.lower()
        return any(marker in low for marker in REFUSAL_MARKERS)

    @staticmethod
    def _extractive(chunk: dict) -> str:
        content = chunk["content"]
        if chunk["kind"] == "qa":
            match = re.search(r"Ответ:\s*(.+)", content, re.S)
            if match:
                return " ".join(match.group(1).split())
        sentences = re.split(r"(?<=[.!?])\s+", content)
        return " ".join(sentences[:2]).strip()

    @staticmethod
    def _sources(chunks: list[dict]) -> list[dict]:
        result = []
        for chunk in chunks[:3]:
            snippet = " ".join(chunk["content"].split())
            if len(snippet) > 220:
                snippet = snippet[:217].rsplit(" ", 1)[0] + "…"
            result.append(
                {
                    "section": chunk["section"],
                    "source": chunk["source"],
                    "score": chunk["score"],
                    "snippet": snippet,
                }
            )
        return result

    @staticmethod
    def _refuse(reason: str, confidence: float = 0.0) -> dict:
        return {
            "answer": config.REFUSAL,
            "confidence": round(float(confidence), 4),
            "sources": [],
            "engine": "refusal",
            "refused": True,
            "reason": reason,
        }

    # ----------------------------------------------------------------- status
    def health(self) -> dict:
        ollama_ok, ollama_message = self.embedder.health()
        return {
            "index": self.status,
            "store": self.store_status,
            "chunks": len(self.chunks),
            "signature": self.signature[:12],
            "model": config.EMBED_MODEL,
            "ollama": ollama_ok,
            "ollama_message": ollama_message,
            "indexed_at": self.indexed_at,
            "last_error": self.last_error,
        }


RAG = RAGService()
