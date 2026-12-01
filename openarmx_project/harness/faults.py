"""Classify worker failures before selecting a recovery action."""


def classify(detail):
    text = detail.casefold()
    for kind, cues in (
        ("configuration", ("filenotfounderror", "modulenotfounderror", "pinned v10", "unexpected tool", "recipe length")),
        ("deadline", ("total execution deadline",)),
        ("stalled", ("no inference or dds progress",)),
        ("transport", ("dds", "joint state feedback", "position command")),
        ("tracking_deviation", ("sustained arm tracking deviation",)),
        ("grasp_lost", ("lost payload", "simultaneous contacts", "controlled payload")),
        ("drawer_blocked", ("drawer opening",)),
        ("task_failed", ("task acceptance failed",)),
        ("model_output", ("nonfinite", "invalid action")),
        ("crashed", ("worker exited", "broken pipe")),
    ):
        if any(cue in text for cue in cues):
            return kind
    return "worker_error"
