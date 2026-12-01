"""Small local example index. Holdout and validation data never enter the index."""
import json
import re
from functools import lru_cache
from pathlib import Path


def normalize(text):
    return re.sub(r"[\s，,。！!？?、；;：:]", "", text.casefold())


def grams(text):
    return set(zip(text, text[1:]))


@lru_cache(maxsize=1)
def examples():
    path = Path(__file__).with_name("memory.jsonl")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    return [(r, normalize(r["text"]), grams(normalize(r["text"]))) for r in rows
            if r["split"] == "index"]


def retrieve(text, skill=None):
    key = normalize(text)
    query = grams(key)
    scores = []
    for row, phrase, tokens in examples():
        if skill and row["skill"] != skill:
            continue
        similarity = len(query & tokens) / max(1, len(query | tokens))
        scores.append((1.0 if key == phrase else similarity, row["id"], row))
    return sorted(scores, key=lambda item: (-item[0], item[1]))


def match(text, threshold, margin):
    if re.search(r"不|别|禁止|取消|跳过|无需|不要|\b(?:not|never|skip)\b", text, re.I):
        raise ValueError(f"Unsupported clause: {text}")
    anchors = (r"抽屉|drawer", r"交接|递给|hand.?off", r"毛巾|对折|towel")
    if sum(bool(re.search(pattern, text, re.I)) for pattern in anchors) > 1:
        raise ValueError("Separate distinct tasks with an explicit sequence marker")
    if re.search(r"右手.{0,12}(?:递给|交给|传给)左手|(?:两|二|三|多)次|twice", text, re.I):
        raise ValueError("Unsupported direction or repetition count")
    ranked = retrieve(text)
    score, _, row = ranked[0]
    other = next(s for s, _, r in ranked if r["skill"] != row["skill"])
    if score < threshold or score - other < margin:
        raise ValueError(f"No confident memory match for {text!r}")
    return row["skill"]
