"""Detect sustained V10 arm tracking errors at control ticks."""
import numpy as np


class TrackingGuard:
    def __init__(self, limit_rad=0.75, duration_s=0.25):
        self.limit = limit_rad
        self.duration = duration_s
        self.since = None
        self.peak = 0.0

    def observe(self, sim_time, actual, reference):
        if not np.isfinite(actual).all() or not np.isfinite(reference).all():
            raise ValueError("nonfinite joint measurement or reference")
        error = float(np.max(np.abs(actual - reference)))
        self.peak = max(self.peak, error)
        if error <= self.limit:
            self.since = None
        elif self.since is None:
            self.since = sim_time
        elif sim_time - self.since >= self.duration:
            raise RuntimeError("sustained arm tracking deviation")
