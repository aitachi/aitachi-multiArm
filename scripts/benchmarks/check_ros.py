"""Audit a three-task JSONL run. Only report timing metrics present in the source."""
import argparse
import json
import math
from pathlib import Path

EXPECTED = {"drawer":800,"handoff":1200,"fold":800}
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("log",type=Path)
args=parser.parse_args()
seen=set()
for line in args.log.read_text().splitlines():
    if not line.strip():
        continue
    r=json.loads(line)
    task=r["task"]
    if task in seen or task not in EXPECTED:
        raise ValueError(f"duplicate or unexpected task: {task}")
    seen.add(task)
    if not (r["joints"]==18 and r["commands"]==r["feedback"]==EXPECTED[task]):
        raise ValueError(f"{task}: incomplete transport")
    latency=[r.get(f"software_rtt_{p}_ms") for p in ("p50","p95","max")]
    if all(v is None for v in latency):
        timing="not logged"
    elif all(isinstance(v,(int,float)) and math.isfinite(v) and v>=0 for v in latency) and latency==sorted(latency):
        timing=f"{latency[1]:.3f} ms"
    else:
        raise ValueError(f"{task}: inconsistent RTT distribution")
    print(f"{task}: {r['feedback']}/{r['commands']}, software RTT p95 {timing}")
if seen!=set(EXPECTED):
    raise ValueError("incomplete task suite")
