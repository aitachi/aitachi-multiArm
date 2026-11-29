"""Sensitivity to terminal tolerance on the archived language-policy episodes."""
import csv
from pathlib import Path
from collections import defaultdict

folder = Path(__file__).resolve().parent
groups = defaultdict(list)
with (folder.parent / "tabletop/language.csv").open() as source:
    for row in csv.DictReader(source):
        # final_error_mm is payload-to-goal distance or mean cloth edge distance.
        # Keep every original requirement, including contacts and support.
        original_limit = 32 if row["task"] == "fold" else 35
        for limit in (original_limit, 20, 10, 5):
            passed = int(row["success"]) and float(row["final_error_mm"]) < limit
            groups[row["task"],row["instruction"],limit].append((row["seed"],passed))
with (folder / "summary.csv").open("w", newline="") as out:
    writer = csv.writer(out)
    writer.writerow(["task","instruction","terminal_limit_mm","initial_states","passed","episodes"])
    for key,rows in sorted(groups.items()):
        writer.writerow([*key,len({r[0] for r in rows}),sum(r[1] for r in rows),len(rows)])
