"""Generate a fresh, separately prompted intent evaluation set on DashScope."""
import concurrent.futures
import json
import os
from pathlib import Path

import requests

from . import TASKS
from .generate_memory import MODEL, URL


def sample(task):
    prompt = (f"你是快递分拣员。独立写10种自然的、简短的中文操作请求，意图均为{task.title}。"
              f"工位从{task.source}到{task.target}。口语化，可以用站点俗称、目的或省略已知信息。"
              '一次仅要求一个动作，不要编号。只返回 {"instructions":["...",...]}。')
    response = requests.post(URL, headers={"Authorization":"Bearer "+os.environ["DASHSCOPE_API_KEY"]},
                             json={"model":MODEL,"messages":[{"role":"user","content":prompt}],
                                   "thinking_budget":512,"max_tokens":4096}, timeout=120)
    response.raise_for_status()
    data = response.json()
    text = data["choices"][0]["message"]["content"]
    phrases = json.loads(text[text.index("{"):text.rindex("}")+1])["instructions"]
    if len(set(phrases)) != 10 or len(phrases) != 10:
        raise ValueError(f"Invalid batch for {task.key}")
    return [dict(expected=task.key, instruction=p, model=MODEL, request_id=data["id"]) for p in phrases]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        rows = [row for batch in pool.map(sample, TASKS.values()) for row in batch]
    with args.output.open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False)+"\n")
