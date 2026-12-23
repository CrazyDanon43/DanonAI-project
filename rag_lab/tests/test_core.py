"""Быстрые проверки без Docker: чанки, поиск, нейросеть, звук.

    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import math
import unittest

import numpy as np

from app.rag import corpus, tiny_net
from app.rag.text import BM25, tokens
from app.cinema import audio as audio_tools


class CorpusTest(unittest.TestCase):
    def test_chunks_are_sane(self) -> None:
        chunks = corpus.build_chunks()
        self.assertGreater(len(chunks), 50)
        self.assertTrue(any(chunk["kind"] == "qa" for chunk in chunks))
        for chunk in chunks:
            self.assertGreaterEqual(len(chunk["content"]), 80)
            self.assertNotIn("БАЗА ЗНАНИЙ", chunk["content"])
            self.assertNotIn("=====", chunk["content"])

    def test_ids_are_unique(self) -> None:
        chunks = corpus.build_chunks()
        ids = [chunk["id"] for chunk in chunks]
        self.assertEqual(len(ids), len(set(ids)))


class TextTest(unittest.TestCase):
    def test_synonyms(self) -> None:
        self.assertIn("столов", tokens("Где поесть?"))
        self.assertIn("книт", tokens("Расскажи про универ"))
        self.assertIn("компьютер", tokens("Где комп?"))
        self.assertIn("общежит", tokens("Есть общага?"))

    def test_bm25_ranks_relevant(self) -> None:
        documents = [
            "В столовой КНИТУ продают пряник.",
            "В корпусе Б находится магазин Трафик.",
            "Корпус Д стоит на Сибирском тракте.",
        ]
        scores = BM25(documents).scores("Что продают в столовой?")
        self.assertEqual(int(np.argmax(scores)), 0)


class TinyNetTest(unittest.TestCase):
    def test_accuracy_on_probes(self) -> None:
        net = tiny_net.load()
        report = tiny_net.evaluate(net)
        self.assertGreaterEqual(report["accuracy"], 0.75, report)


class AudioTest(unittest.TestCase):
    def test_envelope_of_sine(self) -> None:
        rate = 16000
        time = np.arange(rate, dtype=np.float32) / rate
        sine = 0.5 * np.sin(2 * math.pi * 220 * time)
        env = audio_tools.envelope(sine, rate, 20)
        self.assertGreater(float(env.max()), 0.8)
        silence = np.zeros(rate, dtype=np.float32)
        self.assertLess(float(audio_tools.envelope(silence, rate, 20).max()), 0.01)

    def test_mouth_curve(self) -> None:
        rate = 16000
        time = np.arange(rate * 2, dtype=np.float32) / rate
        sine = 0.5 * np.sin(2 * math.pi * 220 * time)
        jaw, wide, energy = audio_tools.mouth_curve(sine, rate, 24)
        self.assertGreater(float(jaw.max()), 0.5)
        self.assertLess(float(wide.max()), 0.2)
        silence = np.zeros(rate, dtype=np.float32)
        jaw, wide, energy = audio_tools.mouth_curve(silence, rate, 24)
        self.assertLess(float(jaw.max()), 0.01)

    def test_pitch_of_sine(self) -> None:
        rate = 16000
        time = np.arange(rate, dtype=np.float32) / rate
        sine = 0.4 * np.sin(2 * math.pi * 180 * time)
        pitch = audio_tools.median_pitch(sine, rate)
        self.assertIsNotNone(pitch)
        self.assertAlmostEqual(pitch, 180, delta=12)


if __name__ == "__main__":
    unittest.main()
