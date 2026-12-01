import re
from .skills import SKILLS
from .retrieval import match

# Selected using the validation split; see scripts/evaluate_harness.py.
THRESHOLD = 0.16
MARGIN = 0.04


def clauses(instruction):
    return re.split(r"\s*(?:[;；]|[,，]?\s*(?:然后|接下来)|[,，]\s*再|\b(?:and then|then)\b)\s*",
                    instruction.strip().lower().rstrip("。.!！"))


def route(instruction):
    aliases = {phrase: skill.name for skill in SKILLS.values()
               for phrase in (skill.name, skill.policy_prompt, *skill.aliases)}
    steps = []
    for part in clauses(instruction):
        phrase = re.sub(r"^(?:请先|请|先|first\s+|please\s+)", "", part).strip()
        steps.append(aliases.get(phrase) or match(phrase, THRESHOLD, MARGIN))
    return steps
