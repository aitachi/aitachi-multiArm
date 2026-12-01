import re
from .skills import SKILLS
from .retrieval import match

# Selected using the validation split; see scripts/evaluate_harness.py.
THRESHOLD = 0.16
MARGIN = 0.04


def clauses(instruction):
    return re.split(r"\s*(?:[;；]|[,，]?\s*(?:然后|接下来)|[,，]\s*再|\b(?:and then|then)\b)\s*",
                    instruction.strip().lower().rstrip("。.!！"))


def route(instruction, *, domain="tabletop"):
    if domain in ("parcel", "parcel-qwen"):
        from .parcel import identify
        return [identify(part.strip(), use_qwen=domain == "parcel-qwen") for part in clauses(instruction)]
    if domain != "tabletop":
        raise ValueError(f"Unknown task domain: {domain}")
    aliases = {phrase: skill.name for skill in SKILLS.values()
               for phrase in (skill.name, skill.policy_prompt, *skill.aliases)}
    if instruction.strip().lower().rstrip("。.!！") in (
        "左手把方块递给右手，再把它放进抽屉", "交接后入屉", "handoff_store",
        "hand off the block then put it in the drawer"):
        return ["handoff_store"]
    parts = clauses(instruction)
    if len(parts) == 2 and parts[1].strip() in ("把它放进抽屉", "放进抽屉", "put it in the drawer"):
        if route(parts[0]) == ["handoff"]:
            return ["handoff_store"]
        raise ValueError("Clarify which object is held after the first skill")
    if len(parts) == 1 and re.search(r"(?:把它|另一只手|put it|other hand)", parts[0], re.I):
        raise ValueError("Clarify the object or receiving hand")
    steps = []
    for part in clauses(instruction):
        phrase = re.sub(r"^(?:请先|请|先|first\s+|please\s+)", "", part).strip()
        steps.append(aliases.get(phrase) or match(phrase, THRESHOLD, MARGIN))
    return steps
