import argparse
import json
from contextlib import ExitStack
from pathlib import Path

from .loop import execute
from .memory import Memory


def main():
    parser = argparse.ArgumentParser(description="Run or resume an OpenArmX MuJoCo skill sequence")
    parser.add_argument("instruction", nargs="?")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--memory", type=Path, required=True)
    parser.add_argument("--controller-yaml", type=Path, required=True)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--max-steps", type=int)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--stall", type=float, default=45)
    args = parser.parse_args()
    from .supervisor import Supervisor
    with ExitStack() as stack:
        memory = Memory(args.memory)
        stack.callback(memory.db.close)
        supervisor = Supervisor(args.memory, args.run_id, args.controller_yaml,
                                args.attempts, args.timeout, args.stall)
        stack.callback(supervisor.db.close)
        def invoke(request):
            print(json.dumps(request, ensure_ascii=False), flush=True)
            return supervisor(request)
        context = execute(memory, args.run_id, args.instruction, args.seed, invoke, args.max_steps)
        print(json.dumps(context, ensure_ascii=False))


if __name__ == "__main__":
    main()
