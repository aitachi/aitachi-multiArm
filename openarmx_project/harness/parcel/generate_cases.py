"""Generate task-specific synthetic fault descriptions and refusal examples."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import requests

from . import TASKS
from .generate_memory import MODEL, URL

FAULTS = ("source", "localize", "destination", "grasp", "release", "placement", "station")


def cases(task):
    system = (f"为{task.title}从{task.source}到{task.target}生成合成回放案例。"
              f"工位专属验收信号是{task.confirmation}。七类故障依次为取件工位错误、定位失效、"
              "目的地被占、夹持失败、未松爪、落在错误工位、专属验收信号缺失。"
              "每个故障写两句不同的具体可观察描述，匹配对应故障。另写三条应该拒绝或澄清的短指令："
              "明确取消该操作、要求在两个不同目的地之间任选但未指定、明确要求不支持的拆箱动作。"
              '只输出JSON对象 {"faults":{"source":["...","..."],...},"reject":["...","...","..."]}，'
              f"faults 键为 {','.join(FAULTS)}。")
    response = requests.post(URL, headers={"Authorization":"Bearer "+os.environ["DASHSCOPE_API_KEY"]},
                             json={"model":MODEL,"messages":[{"role":"user","content":system}],
                                   "thinking_budget":512,"max_tokens":4096}, timeout=120)
    response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    body = json.loads(content[content.index("{"):content.rindex("}")+1])
    if (set(body["faults"]) != set(FAULTS) or any(len(v) != 2 for v in body["faults"].values())
            or len(body["reject"]) != 3):
        raise ValueError(f"Malformed cases for {task.key}")
    return dict(task=task.key, model=MODEL, request_id=data["id"], synthetic=True, **body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        records = list(pool.map(cases, TASKS.values()))
    with args.output.open("x", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record,ensure_ascii=False)+"\n")
