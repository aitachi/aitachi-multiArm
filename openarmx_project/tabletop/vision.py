"""Fixed overhead RGB camera. A color centroid and plane homography recover object x."""

import numpy as np
import mujoco as mj


def estimate_x(model, data, task):
    with mj.Renderer(model, height=192, width=256) as renderer:
        renderer.update_scene(data, camera="top")
        img = renderer.render().astype(float)
    r, g, b = img.transpose(2, 0, 1)
    if task == "fold":
        mask = (r > 1.30 * g) & (g > 1.10 * b) & (r > 60)
        h = 0.2245
    else:
        mask = (r > 1.5 * g) & (r > 1.42 * b) & (b > 1.04 * g) & (r > 60)
        h = 0.244
    cols = np.where(mask)[1]
    if len(cols) < 15:
        raise ValueError(f"target lost: {len(cols)} pixels")
    focal = 96 / np.tan(np.deg2rad(19))
    return float(0.22 + (cols.mean() - 127.5) * (0.85 - h) / focal)
