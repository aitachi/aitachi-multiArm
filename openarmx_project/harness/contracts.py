"""Contact predicates for passing a payload between V10 grippers."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ContactContract:
    stage: str
    required_holders: tuple[str, ...]

    def check(self, observation):
        if observation.get("object") != "payload":
            raise ValueError(f"Unexpected object at {self.stage}")
        if not all(observation.get(hand) is True for hand in self.required_holders):
            raise RuntimeError(f"{self.stage}: lost payload or missing simultaneous contacts")


TRANSFER = ContactContract("giver_release precondition", ("left", "right"))
RECEIVER_HOLDS = ContactContract("giver_release postcondition", ("right",))
