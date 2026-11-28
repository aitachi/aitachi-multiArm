"""Synchronized full-arm and work-surface views of the very same physics integration step."""

import subprocess
import numpy as np
import mujoco as mj
from PIL import Image, ImageDraw, ImageFont


class Recorder:
    def __init__(self, model, path, task):
        self.renderer = mj.Renderer(model, height=480, width=640)
        self.task = {
            "drawer": "抽屉收纳",
            "handoff": "悬空交接",
            "fold": "柔性方巾对折",
        }[task]
        self.font = ImageFont.truetype(
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 18
        )
        self.cams = []
        for point, dist, az, el in (
            ([0.10, 0, 0.45], 1.24, 177, -15),
            ([0.22, 0, 0.24], 0.53, 94, -75),
        ):
            cam = mj.MjvCamera()
            cam.lookat[:] = point
            cam.distance = dist
            cam.azimuth = az
            cam.elevation = el
            self.cams.append(cam)
        model.vis.headlight.ambient[:] = 0.62
        self.proc = subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                "1280x528",
                "-r",
                "25",
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(path),
            ],
            stdin=subprocess.PIPE,
        )

    def frame(self, data, stage):
        frames = []
        for cam in self.cams:
            self.renderer.update_scene(data, camera=cam)
            frames.append(self.renderer.render().copy())
        out = Image.new("RGB", (1280, 528), (19, 33, 46))
        out.paste(Image.fromarray(np.hstack(frames)), (0, 48))
        draw = ImageDraw.Draw(out)
        draw.text(
            (16, 9),
            f"OpenArmX  /  {self.task}     ·     双臂全景",
            font=self.font,
            fill="white",
        )
        draw.text(
            (655, 9),
            f"工作面近景     ·     {stage}     ·     {data.time:.2f} s",
            font=self.font,
            fill="white",
        )
        self.proc.stdin.write(out.tobytes())

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise RuntimeError("video encoder failed")
        self.renderer.close()
