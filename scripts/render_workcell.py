"""Render four frames from the stage snapshots of a receiver-miss run."""

import argparse
from pathlib import Path
import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from openarmx_project.tabletop.scene import build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_directory", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    offset = np.random.default_rng(args.seed).uniform(-0.013, 0.013)
    m = build("handoff_store", offset)
    d = mj.MjData(m)
    cam = mj.MjvCamera()
    cam.lookat[:] = [0.22, 0, 0.245]
    cam.distance, cam.azimuth, cam.elevation = 0.66, 110, -58
    out = Image.new("RGB", (960, 690), "#172b37")
    titles = [
        ("receiver_probe", "1   Receiver misses"),
        ("receiver_realign_pinch", "2   Both hands grip"),
        ("pull", "3   Drawer opens"),
        ("clear", "4   Payload rests in tray"),
    ]
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    with mj.Renderer(m, height=306, width=480) as renderer:
        for i, (stage, title) in enumerate(titles):
            (path,) = args.snapshot_directory.glob(f"*-{stage}.npz")
            with np.load(path) as saved:
                mj.mj_setState(m, d, saved["state"], mj.mjtState.mjSTATE_INTEGRATION)
            mj.mj_forward(m, d)
            renderer.update_scene(d, camera=cam)
            x, y = (i % 2) * 480, (i // 2) * 345
            out.paste(Image.fromarray(renderer.render()), (x, y))
            ImageDraw.Draw(out).text((x + 12, y + 313), title, font=font, fill="white")
    out.save(args.output)


if __name__ == "__main__":
    main()
