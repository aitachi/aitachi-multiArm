"""Merge completed seed shards and recompute paired task outcomes."""
import csv
from collections import Counter
from pathlib import Path

root = Path("results/cloud30k")
expected = {(t,c,m) for t in ("drawer","handoff","fold") for c in ("nominal","bias20")
            for m in ("firm","ppo","masked","pca_token","routed_token")}
groups = Counter()
wins = Counter()
disagreements = Counter()
temporary = root / "episodes.csv.tmp"
with temporary.open("w", newline="") as merged:
    writer = None
    for seed in range(30000,31000):
        with (root / "shards" / f"{seed}.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        by_key = {(r["task"],r["condition"],r["method"]):int(r["success"]) for r in rows}
        if (len(rows)!=30 or set(by_key)!=expected or
            any(int(r["seed"])!=seed or r["success"] not in ("0","1") for r in rows)):
            raise ValueError(f"Invalid seed shard {seed}")
        if writer is None:
            writer = csv.DictWriter(merged, fieldnames=list(rows[0]))
            writer.writeheader()
        writer.writerows(rows)
        for (task,condition,method),success in by_key.items():
            key = (task,condition,method)
            groups[key] += 1
            wins[key] += success
            disagreements[key] += success != by_key[task,condition,"firm"]
temporary.replace(root / "episodes.csv")
with (root / "summary.csv").open("w", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(("task","condition","method","successes","episodes","disagreements_with_firm"))
    for key,count in sorted(groups.items()):
        writer.writerow((*key,wins[key],count,disagreements[key]))
