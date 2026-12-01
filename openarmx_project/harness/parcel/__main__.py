"""Plan parcel tools or replay observed attempts on one carton."""
import argparse
import json
from pathlib import Path

from ..router import clauses, route
from . import TASKS, invoke, pickup_stations, tool_schemas


def plan_carton(instruction, *, use_qwen=False):
    plan = route(instruction, domain="parcel-qwen" if use_qwen else "parcel")
    for previous, following in zip(plan, plan[1:]):
        if TASKS[previous].target not in pickup_stations(TASKS[following]):
            raise ValueError("Discontinuous parcel locations between steps")
    return plan


def replay(instruction, observations, *, use_qwen=False):
    plan = plan_carton(instruction, use_qwen=use_qwen)
    if len(observations) != len(plan):
        raise ValueError("Supply one list of observed attempts per planned step")
    events = []
    previous = None
    for key, phrase, attempts in zip(plan, clauses(instruction), observations):
        if not isinstance(attempts, list) or not 1 <= len(attempts) <= 3:
            raise ValueError("Supply one to three attempts per step")
        for i, observation in enumerate(attempts):
            if previous is not None and observation.get("location") != previous:
                raise ValueError("Observation disagrees with the previous placement")
            result = invoke(key, observation, phrase)
            events.append(result)
            if result["success"]:
                if i + 1 != len(attempts):
                    raise ValueError("Unexpected attempts after confirmed placement")
                break
        else:
            return dict(success=False, events=events)
        previous = TASKS[key].target
    return dict(success=True, events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("tools")
    for name in ("plan", "replay"):
        command = sub.add_parser(name)
        command.add_argument("instruction")
        command.add_argument("--qwen", action="store_true", help="Send low-confidence clauses to DashScope")
        if name == "replay":
            command.add_argument("observations", type=Path)
    args = parser.parse_args()
    if args.command == "tools":
        result = tool_schemas()
    elif args.command == "plan":
        result = [{"tool": key, "prompt": TASKS[key].prompt}
                  for key in plan_carton(args.instruction, use_qwen=args.qwen)]
    else:
        result = replay(args.instruction, json.loads(args.observations.read_text(encoding="utf-8")), use_qwen=args.qwen)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.command == "replay" and not result["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
