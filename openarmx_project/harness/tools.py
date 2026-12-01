from functools import partial

import numpy as np
from ..tabletop.language import features
from ..tabletop.run import episode
from .skills import RECIPES
from .tracking import TrackingGuard


def stage_target(name, request, index, x, weights):
    if RECIPES[request["skill"]][index] != name:
        raise ValueError(f"Unexpected tool {name} at stage {index}")
    prediction = features(request["policy_prompt"], index, x) @ weights
    if not np.isfinite(prediction).all():
        raise ValueError("nonfinite policy prediction")
    return prediction[:8].reshape(2, 4), prediction[-1] > 0.5


STAGE_TOOLS = {name: partial(stage_target, name)
               for stages in RECIPES.values() for name in stages}


class SimulationTool:
    def __init__(self, bridge, weights_path):
        self.bridge = bridge
        with np.load(weights_path) as saved:
            self.weights = saved["weights"]

    def __call__(self, request):
        called = []

        def trajectory(x):
            poses = []
            for i, name in enumerate(request["tools"]):
                pair, stop = STAGE_TOOLS[name](request, i, x, self.weights)
                if stop != (i == len(request["tools"]) - 1):
                    raise ValueError("Recipe length differs from learned stop signal")
                poses.append(pair)
                called.append(name)
            return poses

        guard = TrackingGuard()
        arm_mask = None

        def checked_transport(model, data, targets):
            nonlocal arm_mask
            ids = model.actuator_trnid[:, 0]
            if arm_mask is None:
                arm_mask = np.array(["finger" not in model.joint(i).name for i in ids])
            actual = data.qpos[model.jnt_qposadr[ids[arm_mask]]]
            guard.observe(data.time, actual, targets[arm_mask])
            return self.bridge(model, data, targets)

        start = self.bridge.count
        row = episode(request["skill"], request["seed"], camera=True,
                      planner=trajectory, transport=checked_transport)
        exchanges = self.bridge.count - start
        return dict(**row, tools=called, peak_arm_tracking_error_rad=guard.peak, memory_id=request["memory_id"],
                    paired_commands=exchanges, feedback=exchanges)
