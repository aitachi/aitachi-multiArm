"""Registered skills and the phrases accepted by the tabletop policy."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    policy_prompt: str
    aliases: tuple


SKILLS = {s.name: s for s in (
    Skill("drawer", "拉开抽屉并把方块收好", ("抽屉收纳", "把方块放进抽屉", "store the block in the drawer")),
    Skill("handoff", "左手把物块递给右手", ("双臂交接", "把方块递给右手", "hand off the block")),
    Skill("fold", "双手把毛巾对折一次", ("折毛巾", "对折毛巾", "fold the towel")),
)}

# Each stage tool predicts the next pair of Cartesian/gripper targets for this skill.
RECIPES = {
    "drawer": "approach pinch pull_lift over_tray lower release clear retreat release_handle".split(),
    "handoff": ("approach pinch lift exchange receiver_approach receiver_pinch giver_release "
                "giver_clear giver_retreat transport place release clear retreat").split(),
    "fold": "approach pinch peel arch turn lay release clear retreat".split(),
}
