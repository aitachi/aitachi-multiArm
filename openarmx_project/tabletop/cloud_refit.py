"""Retrain the archived two-stage policies and check parameter-level reproducibility."""
import json
from pathlib import Path

import numpy as np
from .training_audit import learn, digest, language


if __name__ == "__main__":
    output = Path("results/cloud30k/refit")
    output.mkdir(exist_ok=True,parents=True)
    archive = Path("results/audit_v2/tabletop")
    cache = Path("results/tabletop/grasp_rl/physics.csv")
    language.train(output/"vla-32.npz")
    learn(output,cache)
    deltas = {}
    for path in sorted(output.glob("*.npz")):
        with np.load(path) as new, np.load(archive/path.name) as old:
            deltas[path.name] = {k:float(np.max(np.abs(new[k]-old[k]))) for k in new.files}
    (output/"comparison.json").write_text(json.dumps(dict(physics_sha256=digest(cache),
            max_parameter_differences=deltas),indent=2)+"\n")
