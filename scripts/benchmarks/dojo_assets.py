"""Fetch pinned official X5, target USDZ files and layouts; keep the asset cache external."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    repo = "RoboDojo-Benchmark/RoboDojo"
    revision = "1127bda94f172d757386945af3eb3a6754d1a4e6"
    base = f"https://huggingface.co/datasets/{repo}/resolve/{revision}/Assets/"
    def fetch(name):
        dest = args.cache / name
        if not dest.is_file():
            dest.parent.mkdir(parents=True, exist_ok=True)
            temporary = dest.with_suffix(dest.suffix + ".part")
            subprocess.run(["curl","-fLsS","--retry","3","--max-time","180","-o",str(temporary),
                            base + name + "?download=1"],check=True)
            temporary.replace(dest)
        return dest
    paths = [f"Eval_Layout/RoboDojo/arx_x5/0/general_pickup_{i}.json" for i in range(16)]
    with ThreadPoolExecutor(5) as pool:
        layouts = list(pool.map(fetch, paths))
        assets = {"Robots/x5/ARX.usd"}
        for layout in layouts:
            rigid = json.loads(layout.read_text())["Rigid"]
            target = next(obj for group in rigid.values() for obj in group if obj.get("label")=="target")
            root = f"Object/RoboDojo/Rigid/{target['category']}/{target['category_idx']:05d}"
            assets.update([root + "/object.usdz", root + "/metadata.json"])
        list(pool.map(fetch, sorted(assets)))


if __name__ == "__main__":
    main()
