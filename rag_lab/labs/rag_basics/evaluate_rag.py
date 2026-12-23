"""
Автоматический прогон тестовых вопросов через RAG.

Примеры запуска:
    python evaluate_rag.py --chunk-size 800 --overlap 200 --k 5
    python evaluate_rag.py --chunk-size 800 --overlap 200 --k 1 3 5 10

ВАЖНО: --chunk-size и --overlap здесь используются только для названий
файлов и записи в таблицу. Они должны совпадать с теми значениями,
с которыми ты проиндексировал документы (create_rag_lab.py).
"""

import argparse
import csv
import os
import statistics

from rag_answer_lab import rag_answer

# ---------------------------------------------------------------------
# ТЕСТЫ. Замени примеры на свои вопросы по своим документам.
# Нужно: минимум 15 обычных вопросов + минимум 5 вопросов без ответа.
# ---------------------------------------------------------------------
TESTS = [
    # ----- Вопросы, ответ на которые ЕСТЬ в документах -----
    # expected_keywords лучше писать как корни слов: "обуч", "градиент"
    {
        "question": "Что такое переобучение модели?",
        "expected_keywords": ["обуч", "обобщ"],
    },
    {
        "question": "Для чего данные разделяют на обучающую и тестовую выборки?",
        "expected_keywords": ["обуч", "тест"],
    },
    {
        "question": "Что такое градиентный спуск?",
        "expected_keywords": ["градиент"],
    },
    # ... добавь ещё минимум 12 своих вопросов ...

    # ----- Вопросы, ответа на которые В ДОКУМЕНТАХ НЕТ -----
    # Система должна ответить: "В предоставленном контексте ответа нет."
    {
        "question": "Кто выиграл чемпионат мира по футболу в 2018 году?",
        "no_answer": True,
    },
    {
        "question": "Какой рецепт борща считается классическим?",
        "no_answer": True,
    },
    # ... добавь ещё минимум 3 вопроса без ответа ...
]

# Фразы, по которым мы считаем, что модель отказалась отвечать
REFUSAL_MARKERS = [
    "ответа нет",
    "нет ответа",
    "нет информации",
    "информации нет",
    "не содержится",
]

RESULTS_DIR = "results"


def keyword_score(answer, keywords):
    """Доля ключевых слов (корней), найденных в ответе."""
    if not keywords:
        return 0.0
    answer = answer.lower()
    found = sum(1 for kw in keywords if kw.lower() in answer)
    return found / len(keywords)


def refusal_score(answer):
    """1.0 = корректный отказ, 0.0 = галлюцинация."""
    answer = answer.lower()
    return 1.0 if any(m in answer for m in REFUSAL_MARKERS) else 0.0


def evaluate(k):
    rows = []

    for number, test in enumerate(TESTS, start=1):
        is_no_answer = test.get("no_answer", False)

        try:
            result = rag_answer(question=test["question"], k=k)
            answer = result["answer"]
            elapsed = result["time"]
            sources = "; ".join(
                f"{title}#{chunk_number}"
                for title, chunk_number, _content, _dist in result["context"]
            )
        except Exception as e:  # чтобы один сбой не убил весь прогон
            answer = f"ERROR: {e}"
            elapsed = 0.0
            sources = ""

        if is_no_answer:
            score = refusal_score(answer)
        else:
            score = keyword_score(answer, test["expected_keywords"])

        rows.append(
            {
                "number": number,
                "type": "no_answer" if is_no_answer else "answer",
                "question": test["question"],
                "answer": answer,
                "score": score,
                "time": elapsed,
                "sources": sources,
            }
        )

        print("=" * 70)
        print(f"[{rows[-1]['type']}] Вопрос {number}: {test['question']}")
        print(f"Ответ: {answer}")
        print(f"Score: {score:.2f} | Time: {elapsed:.2f} sec")
        print(f"Источники: {sources}")

    return rows


def save_csv(rows, filename):
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "number", "type", "question", "answer",
                "score", "time", "sources",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def append_summary(summary_row, filename):
    exists = os.path.exists(filename)
    with open(filename, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_row.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow(summary_row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunk-size", type=int, required=True)
    parser.add_argument("--overlap", type=int, required=True)
    parser.add_argument("--k", type=int, nargs="+", default=[1, 3, 5, 10])
    args = parser.parse_args()

    os.makedirs(RESULTS_DIR, exist_ok=True)

    for k in args.k:
        print("\n" + "#" * 70)
        print(f"chunk_size={args.chunk_size}, overlap={args.overlap}, TOP-K={k}")
        print("#" * 70)

        rows = evaluate(k)

        answerable = [r for r in rows if r["type"] == "answer"]
        no_answer = [r for r in rows if r["type"] == "no_answer"]

        avg_score = (
            statistics.mean(r["score"] for r in answerable) if answerable else 0.0
        )
        avg_time = statistics.mean(r["time"] for r in rows)
        refusals = int(sum(r["score"] for r in no_answer))
        hallucinations = len(no_answer) - refusals

        name = f"rag_c{args.chunk_size}_o{args.overlap}_k{k}.csv"
        save_csv(rows, os.path.join(RESULTS_DIR, name))

        summary = {
            "chunk_size": args.chunk_size,
            "overlap": args.overlap,
            "top_k": k,
            "avg_score": round(avg_score, 3),
            "avg_time_sec": round(avg_time, 2),
            "no_answer_total": len(no_answer),
            "correct_refusals": refusals,
            "hallucinations": hallucinations,
        }
        append_summary(summary, os.path.join(RESULTS_DIR, "summary.csv"))

        print("\n=== ИТОГО ===")
        for key, value in summary.items():
            print(f"{key}: {value}")


if __name__ == "__main__":
    main()
