"""Generate synthetic routing memories on DashScope. Resume completed task files."""
import argparse
import concurrent.futures
import json
import os
import time
from pathlib import Path

import requests

MODEL = "qwen3.8-2.4t-a95b"
URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
ROOT = Path(__file__).resolve().parent
SCENARIOS = ("正常放置", "取件前定位偏移", "夹取未稳", "落点被占", "放置后复核")


def generate(task, destination, model):
    key, title, source, target, *_ = task
    path = destination / f"{key}.jsonl"
    rows = []
    if path.exists():
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    seen = {r["instruction"] for r in rows}
    if any(r["model"] != model or r["task"] != key for r in rows):
        raise ValueError(f"Conflicting provenance in {path}")
    for scenario in SCENARIOS:
        count = sum(r["scenario"] == scenario for r in rows)
        for attempt in range(5):
            if count >= 20:
                break
            prompt = (f"为桌面双臂分拣系统生成中文合成经验。单项技能：{title}，从{source}到{target}。"
                      f"情境：{scenario}。生成{22-count}条不同自然指令及该情境的可观察检查/恢复建议。"
                      "指令语义明确指向本任务，可提及目的地或业务类型。限静止、可抓、已分类的单个轻型纸盒。"
                      "仅移动，秤和相机是外设。不得虚构测量结果。短句，口吻多样。"
                      '只输出JSON对象 {"rows":[["指令","检查或恢复建议"],...]}。')
            try:
                resp = requests.post(URL, headers={"Authorization": "Bearer " + os.environ["DASHSCOPE_API_KEY"]},
                                     json={"model": model, "messages": [{"role": "user", "content": prompt}],
                                           "thinking_budget": 512, "max_tokens": 8192}, timeout=(15, 180))
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"].strip()
                values = json.loads(content[content.index("{"):content.rindex("}")+1])["rows"]
                for pair in values:
                    if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(v,str) and v.strip() for v in pair):
                        continue
                    instruction, check = (v.strip() for v in pair)
                    if instruction in seen:
                        continue
                    seen.add(instruction)
                    rows.append(dict(task=key, scenario=scenario, instruction=instruction, check=check,
                                     model=model, request_id=data["id"], synthetic=True))
                    count += 1
                    if count == 20:
                        break
                tmp = path.with_suffix(".tmp")
                tmp.write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
                tmp.replace(path)
            except (ValueError, KeyError, requests.RequestException) as exc:
                print(key, type(exc).__name__, getattr(getattr(exc, "response", None), "status_code", ""), flush=True)
                if getattr(getattr(exc, "response", None), "status_code", None) in (400,401,403,404):
                    raise
                time.sleep(2**attempt)
        if count != 20:
            raise RuntimeError(f"{key}: incomplete {scenario}")
    print(key, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--output", type=Path, default=ROOT/"memory")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    tasks = json.loads((ROOT/"catalog.json").read_text(encoding="utf-8"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(lambda t: generate(t, args.output, args.model), tasks))
