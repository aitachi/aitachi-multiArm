"""Tune on validation only, then report end-to-end holdout route accuracy."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from openarmx_project.harness import router
from openarmx_project.harness.retrieval import match

path = Path(router.__file__).with_name("memory.jsonl")
data = [json.loads(line) for line in path.read_text().splitlines()]
negative_validation = ["关闭电灯", "将箱子码放起来", "拆开包装袋", "移动空货架", "不要对折毛巾"]
negative_test = ["给设备充电", "倒一杯茶", "打开窗户", "取消交接", "跳过抽屉收纳"]


def score(rows, predict):
    correct = rejected = wrong = 0
    for text, expected in rows:
        try:
            result = predict(text)
        except ValueError:
            result = None
        if result == expected:
            correct += 1
        elif result is None:
            rejected += 1
        else:
            wrong += 1
    return dict(total=len(rows), correct=correct, rejected=rejected, wrong=wrong)


def rows(split, negative):
    return [(r["text"], r["skill"]) for r in data if r["split"] == split] + [(x, None) for x in negative]


def predict(text):
    skills = router.route(text)
    return skills[0] if len(skills) == 1 else "multiple"


def evaluate():
    # Break ties in favor of stronger abstention boundaries.
    scores = []
    for threshold in (0.16, 0.20, 0.24, 0.28, 0.32):
        for margin in (0.04, 0.08, 0.12):
            r = score(rows("validation", negative_validation), lambda t: match(t, threshold, margin))
            scores.append((r["correct"] - 2*r["wrong"], threshold, margin, r))
    _, threshold, margin, validation = max(scores)
    print(json.dumps(dict(threshold=threshold, margin=margin, validation=validation,
                          configured=[router.THRESHOLD, router.MARGIN],
                          holdout=score(rows("test", negative_test), predict))))


if __name__ == "__main__":
    evaluate()
