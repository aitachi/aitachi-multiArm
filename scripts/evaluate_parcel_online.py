"""Evaluate the optional network fallback on the separate phrasing set."""
import concurrent.futures
import json
from collections import Counter
from pathlib import Path

from openarmx_project.harness.router import route


def predict(row):
    try:
        result = route(row["instruction"], domain="parcel-qwen")
    except ValueError:
        result = []
    return dict(instruction=row["instruction"], expected=row["expected"], predicted=result)


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1]/"tests"/"parcel_blind.jsonl"
    samples = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(predict, samples))
    counts = Counter("correct" if r["predicted"] == [r["expected"]] else
                     "wrong" if r["predicted"] else "abstain" for r in results)
    print(json.dumps(dict(counts=counts, predictions=results), ensure_ascii=False, indent=2))
