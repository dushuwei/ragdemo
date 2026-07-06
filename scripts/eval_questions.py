from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import SessionLocal, configure_session
from app.rag.embeddings import HashEmbeddingProvider
from app.rag.retriever import PgRetriever

TITLE_RE = re.compile(r"[《']([^》']+)[》']")
ID_RE = re.compile(r"^#(\d+)$")


def parse_questions(path: Path) -> list[dict]:
    records = []
    lines = path.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        match = ID_RE.match(lines[index].strip())
        if not match:
            index += 1
            continue
        question_id = int(match.group(1))
        chinese = lines[index + 1].strip() if index + 1 < len(lines) else ""
        english = lines[index + 2].strip() if index + 2 < len(lines) else ""
        category = lines[index + 3].strip() if index + 3 < len(lines) else ""
        title_match = TITLE_RE.search(chinese)
        records.append(
            {
                "id": question_id,
                "question": chinese,
                "english_question": english,
                "category": category,
                "expected_title": title_match.group(1) if title_match else None,
            }
        )
        index += 1
    return records


def hit_rank(expected_title: str | None, results) -> int | None:
    if not expected_title:
        return None
    for rank, result in enumerate(results, start=1):
        if title_matches(expected_title, result.title):
            return rank
    return None


def title_matches(expected_title: str, actual_title: str) -> bool:
    expected = expected_title.strip().rstrip(".…")
    actual = actual_title.strip()
    if expected_title in actual:
        return True
    return len(expected) >= 10 and actual.startswith(expected)


def compute_metrics(questions: list[dict], result_sets: list[list]) -> dict:
    ranks = [
        rank
        for question, results in zip(questions, result_sets, strict=True)
        if question.get("expected_title")
        for rank in [hit_rank(question["expected_title"], results)]
        if rank is not None
    ]
    evaluated = sum(1 for question in questions if question.get("expected_title"))
    if evaluated == 0:
        return {"evaluated": 0, "recall_at_1": 0.0, "recall_at_3": 0.0, "recall_at_5": 0.0, "mrr": 0.0}
    return {
        "evaluated": evaluated,
        "recall_at_1": round(sum(1 for rank in ranks if rank <= 1) / evaluated, 4),
        "recall_at_3": round(sum(1 for rank in ranks if rank <= 3) / evaluated, 4),
        "recall_at_5": round(sum(1 for rank in ranks if rank <= 5) / evaluated, 4),
        "mrr": round(sum(1 / rank for rank in ranks) / evaluated, 4),
    }


def result_payload(item: dict, results) -> dict:
    rank = hit_rank(item.get("expected_title"), results)
    return {
        "id": item["id"],
        "category": item["category"],
        "question": item["question"],
        "expected_title": item["expected_title"],
        "hit_rank": rank,
        "top_results": [
            {
                "title": result.title,
                "url": result.url,
                "category": result.category,
                "published_date": result.published_date,
                "score": round(float(result.score), 6),
            }
            for result in results
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("questions", type=Path)
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("reports/eval-sample.jsonl"))
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    questions = parse_questions(args.questions)
    configure_session()
    hits = 0
    evaluated = 0
    with SessionLocal() as session, args.out.open("w", encoding="utf-8") as output:
        retriever = PgRetriever(session, HashEmbeddingProvider())
        result_sets = []
        for item in questions:
            results = retriever.search(item["question"], limit=args.top_k)
            result_sets.append(results)
            rank = hit_rank(item["expected_title"], results)
            if item["expected_title"]:
                evaluated += 1
                if rank is not None and rank <= args.top_k:
                    hits += 1
            output.write(json.dumps(result_payload(item, results), ensure_ascii=False) + "\n")
    metrics = compute_metrics(questions, result_sets)
    metrics.update({"questions": len(questions), "title_hits": hits, "top_k": args.top_k})
    print(metrics)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
