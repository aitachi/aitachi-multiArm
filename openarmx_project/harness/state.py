"""Atomic stage snapshots for the continuous workcell, scoped to one request."""

from pathlib import Path
import os
import numpy as np
import mujoco as mj


class StageStore:
    def __init__(self, directory, model, data, controller):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.model, self.data, self.controller = model, data, controller
        self.spec = mj.mjtState.mjSTATE_INTEGRATION

    def restore(self, index, name):
        path = self.directory / f"{index}-{name}.npz"
        if not path.exists():
            return None
        with np.load(path, allow_pickle=False) as saved:
            mj.mj_setState(self.model, self.data, saved["state"], self.spec)
            mj.mj_forward(self.model, self.data)
            self.controller.kin.qpos[:] = saved["ik"]
            return saved["target"]

    def save(self, index, name, target):
        path = self.directory / f"{index}-{name}.npz"
        state = np.empty(mj.mj_stateSize(self.model, self.spec))
        mj.mj_getState(self.model, self.data, state, self.spec)
        tmp = path.with_suffix(".tmp")
        with tmp.open("wb") as f:
            np.savez(f, state=state, ik=self.controller.kin.qpos, target=target)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
