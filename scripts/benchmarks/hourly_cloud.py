"""Record hourly health and durable episode counts until the benchmark suite ends."""
import csv
import json
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

root = Path("results/cloud30k")
while True:
    stamp = time.monotonic()
    keys = set()
    invalid = []
    for path in sorted((root / "shards").glob("*.csv")):
        with path.open() as stream:
            rows = list(csv.DictReader(stream))
        shard = {(r["seed"], r["task"], r["condition"], r["method"]) for r in rows}
        if len(shard) != 30 or len(rows) != 30 or any(r["seed"] != path.stem for r in rows):
            invalid.append(path.name)
        keys.update(shard)
    external = {}
    for label in ("twin-actuated", "dojo-actuated", "dojo-home"):
        path = Path("results/heldout") / (label + ".csv")
        if path.exists():
            with path.open() as stream:
                rows = list(csv.DictReader(stream))
            external[label] = {"scored": len(rows), "successes": sum(int(r["success"]) for r in rows)}
    active = {}
    for name in ("mujoco", "twin", "dojo"):
        path = root / (name + ".pid")
        if path.exists():
            active[name] = Path("/proc", path.read_text().strip()).exists()
    record = dict(utc=datetime.now(timezone.utc).isoformat(), completed_unique=len(keys),
                  invalid_shards=invalid, external=external, processes=active,
                  disk_free_bytes=shutil.disk_usage(root).free)
    with (root / "hourly-health.jsonl").open("a") as stream:
        print(json.dumps(record), file=stream, flush=True)
        os.fsync(stream.fileno())
    if len(keys) == 30000 and not invalid and all(external.get(k, {}).get("scored") == n for k,n in
            (("twin-actuated",32), ("dojo-actuated",16), ("dojo-home",16))):
        break
    time.sleep(max(0, 3600 - (time.monotonic() - stamp)))
