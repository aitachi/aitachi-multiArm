"""Parcel tool contracts for single, stationary, preclassified cartons."""
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..retrieval import grams, normalize

ROOT = Path(__file__).parent


@dataclass(frozen=True)
class Task:
    key: str
    title: str
    source: str
    target: str
    station: str
    confirmation: str
    placement: str

    @property
    def prompt(self):
        return f"Pick up the single carton and place it on or in the marked {self.station}. {self.placement}"


TASKS = {task.key: task for task in (
    Task(*row) for row in json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
)}
# Intermediate stations available in a continuous, single-carton inspection run.
INSPECTION_INPUTS = {
    "singulate": ("上料位",),
    "present_label": ("单件格",),
    "weigh": ("面单相机区",),
    "measure": ("秤台",),
}


def pickup_stations(task):
    if task.source == "分拣台":
        return (task.source, "测量框", "面单相机区")
    return (task.source, *INSPECTION_INPUTS.get(task.key, ()))


SCENARIOS = ("正常放置", "取件前定位偏移", "夹取未稳", "落点被占", "放置后复核")


@lru_cache(maxsize=1)
def index():
    entries = []
    for key in TASKS:
        lines = (ROOT / "memory" / f"{key}.jsonl").read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if i % 5 == 4:  # Fixed, stratified holdout; see generate_memory.py.
                continue
            row = json.loads(line)
            phrase = normalize(row["instruction"])
            entries.append((key, phrase, grams(phrase), row))
    return entries


def ranked(text, key=None, scenario=None):
    phrase = normalize(text)
    query = grams(phrase)
    matches = []
    for task, example, tokens, row in index():
        if key and task != key or scenario and row["scenario"] != scenario:
            continue
        score = 1 if phrase == example else len(query & tokens) / max(1, len(query | tokens))
        matches.append((score, task, row))
    return sorted(matches, key=lambda item: -item[0])


def identify(text, use_qwen=False):
    if re.search(r"不要|(?<!识)别(?:把|送|放|上|动)|禁止|不许|不准|取消|跳过|无需|不用|暂缓|\b(?:not|never|skip)\b", text, re.I):
        raise ValueError("Parcel instruction cancelled or negated")
    if re.search(r"拆(?:开|箱|封|出)|开箱|割开|剪开|打开.{0,5}(?:箱|盒|包装)|任选|二选一|或者|还是|或|随便选|随便挑|择一|任意一个", text):
        raise ValueError("Clarify the destination or use a supported placement operation")
    if not text.strip():
        raise ValueError("Missing parcel instruction")
    if text in TASKS:
        return text
    # Mentioning a pickup station is common even when the destination is implicit.
    explicit_target = re.search(r"(?:放到|放进|移至|送去|送到|放在|移到|搬到|转到|送往|放入)(.+)", text)
    destination = explicit_target.group(1) if explicit_target else text
    exact = {t.key for t in TASKS.values()
             if any(x.casefold() in destination.casefold() for x in (t.title, t.target, t.station))}
    if len(exact) > 1:
        candidates = {key for key in exact if not any(
            TASKS[key].target == TASKS[other].source for other in exact if other != key)}
        if (len(candidates) == 1 and not re.search(r"或|还是|以及|或者|同时|和", destination)):
            return candidates.pop()
        raise ValueError("Clarify the parcel destination")
    if exact:
        key = exact.pop()
        # 上料位 is shared by induction outputs and inspection inputs.
        if key != "induct" or explicit_target or destination in ("上料位", "入站上料"):
            return key
    matches = ranked(text)
    score, best, _ = matches[0]
    rival = next(s for s, task, _ in matches if task != best)
    if score < .19 or score - rival < .045:
        if use_qwen:
            from .qwen import classify
            return classify(text)
        raise ValueError("Clarify the parcel operation or destination")
    return best


FIELDS = {"location": "string", "pose_valid": "boolean", "target_clear": "boolean",
          "grip_confirmed": "boolean", "released": "boolean", "observed_at": "string"}


def tool_schemas():
    return [{"type": "function", "function": {
        "name": t.key, "description": f"{t.title}：{', '.join(pickup_stations(t))} → {t.target}",
        "parameters": {"type": "object", "additionalProperties": False,
                       "properties": {k: {"type": v} for k, v in (FIELDS | {t.confirmation: 'boolean'}).items()},
                       "required": [*FIELDS, t.confirmation]}}} for t in TASKS.values()]


def invoke(key, observation, instruction=""):
    """Evaluate ordered sensor evidence for one placement, without issuing motion."""
    task = TASKS[key]
    fields = FIELDS | {task.confirmation: "boolean"}
    if (set(observation) != set(fields) or
        any(type(observation[k]) is not (bool if v == "boolean" else str)
            for k, v in fields.items())):
        raise ValueError("Invalid parcel observation")
    checks = (
        (observation["location"] in pickup_stations(task), "source", "clarify_source", "取件前定位偏移"),
        (observation["pose_valid"], "localize", "relocalize", "取件前定位偏移"),
        (observation["target_clear"], "destination", "wait_for_clearance", "落点被占"),
        (observation["grip_confirmed"], "grasp", "reacquire", "夹取未稳"),
        (observation["released"] and observation["observed_at"] == task.target,
         "verify", "inspect_placement", "放置后复核"),
        (observation[task.confirmation], task.confirmation, "inspect_station", "放置后复核"))
    trace = []
    action, scenario = "complete", "正常放置"
    for passed, stage, repair, situation in checks:
        trace.append({"stage": stage, "passed": passed})
        if not passed:
            action, scenario = repair, situation
            break
    memory = ranked(instruction or task.title, key, scenario)[0][2]
    return dict(tool=key, success=action == "complete", action=action, trace=trace,
                policy_prompt=task.prompt, memory=memory, backend="observation_contract")


def infer_actions(key, observation, policy):
    """Call an injected openpi policy with its embodiment-specific camera/state dict."""
    prediction = policy.infer({**observation, "prompt": TASKS[key].prompt})
    return prediction["actions"]
