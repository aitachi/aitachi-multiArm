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
    parser.add_argument("--inject-receiver-miss", action="store_true")
    args = parser.parse_args()
    from .health import notify
    notify("READY=1")
    from .supervisor import Supervisor
    with ExitStack() as stack:
        memory = Memory(args.memory)
        stack.callback(memory.db.close)
        supervisor = Supervisor(args.memory, args.run_id, args.controller_yaml,
                                args.attempts, args.timeout, args.stall)
        stack.callback(supervisor.db.close)
        def invoke(request):
            if request["skill"] == "handoff_store":
                import hashlib
                weights = Path("results/tabletop/cartesian_bc.npz").read_bytes()
                import importlib.metadata
                module = Path(__file__).parent
                dependencies = [module / "workcell.py", module / "state.py",
                                module.parent / "tabletop" / "scene.py",
                                module.parent / "tabletop" / "v10_skeleton.xml"]
                digest = hashlib.sha256(weights + args.controller_yaml.read_bytes())
                digest.update(importlib.metadata.version("mujoco").encode())
                for dependency in dependencies:
                    digest.update(dependency.read_bytes())
                fingerprint = digest.hexdigest()
                key = json.dumps([args.run_id, request["step"], request["skill"], request["seed"], args.inject_receiver_miss, fingerprint, "workcell-v1"], sort_keys=True)
                request.update(receiver_miss=args.inject_receiver_miss, model_config_digest=fingerprint,
                               stage_directory=str(args.memory.resolve())+".stages/"+hashlib.sha256(key.encode()).hexdigest())
            print(json.dumps(request, ensure_ascii=False), flush=True)
            return supervisor(request)
        context = execute(memory, args.run_id, args.instruction, args.seed, invoke, args.max_steps)
        print(json.dumps(context, ensure_ascii=False))


if __name__ == "__main__":
    main()
