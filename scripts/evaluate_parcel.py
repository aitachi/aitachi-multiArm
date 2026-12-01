"""Evaluate reserved parcel utterances via the public routing entry point."""
import json
from collections import Counter
from pathlib import Path
from openarmx_project.harness.retrieval import normalize
from openarmx_project.harness.parcel import ROOT, TASKS
from openarmx_project.harness.router import route


def evaluate():
    summary = {}
    errors = []
    requests = set()
    for key in TASKS:
        rows = [json.loads(line) for line in (ROOT / "memory" / f"{key}.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        counts = Counter()
        for i, row in enumerate(rows):
            requests.add(row["request_id"])
            if i % 5 != 4:
                continue
            try:
                prediction = route(row["instruction"], domain="parcel")
            except ValueError:
                prediction = []
            if prediction == [key]:
                counts["correct"] += 1
                continue
            counts["wrong" if prediction else "abstain"] += 1
            errors.append(dict(expected=key, predicted=prediction, instruction=row["instruction"]))
        summary[key] = dict(records=len(rows), holdout=len(rows)//5, **counts)
    blind = Counter()
    blind_errors = []
    corpus = {normalize(json.loads(line)["instruction"]) for path in (ROOT/"memory").glob("*.jsonl")
              for line in path.read_text(encoding="utf-8").splitlines()}
    for line in (Path(__file__).resolve().parents[1]/"tests"/"parcel_blind.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if normalize(row["instruction"]) in corpus:
            blind["excluded_duplicate"] += 1
            continue
        try:
            result = route(row["instruction"], domain="parcel")
        except ValueError:
            result = []
        if result == [row["expected"]]:
            blind["correct"] += 1
        else:
            blind["wrong" if result else "abstain"] += 1
            blind_errors.append(dict(**row, predicted=result))
    return dict(blind=dict(blind), blind_errors=blind_errors, model=rows[0]["model"], generation_requests=len(requests),
                backend="text routing", per_task=summary, errors=errors)


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
