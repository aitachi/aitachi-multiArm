import ctypes
import json
import os
from pathlib import Path
import signal
import sys
from contextlib import ExitStack


def emit(**message):
    print(json.dumps(message, ensure_ascii=False), flush=True)


def main():
    # Stop the simulation worker if its Linux supervisor exits.
    parent = os.getppid()
    if ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG")
    if parent == 1 or os.getppid() != parent:
        raise RuntimeError("supervisor disconnected")
    request = json.loads(sys.stdin.readline())
    from ..tabletop.v10_ros import ForwardPositionBridge, read_groups
    from .tools import SimulationTool
    import rclpy
    from rclpy.node import Node
    with ExitStack() as stack:
        groups = read_groups(Path(sys.argv[1]))
        rclpy.init()
        stack.callback(rclpy.shutdown)
        nodes = []
        for name in ("task_policy", "v10_mujoco_servo"):
            node = Node(name, namespace="jobs_tabletop_sim")
            stack.callback(node.destroy_node)
            nodes.append(node)
        bridge = ForwardPositionBridge(*nodes, groups)
        emit(progress="DDS ready")

        class Transport:
            @property
            def count(self):
                return bridge.count

            def __call__(self, *args):
                result = bridge(*args)
                if bridge.count % 50 == 0:
                    emit(progress=bridge.count)
                return result

        tool = SimulationTool(Transport(), "results/tabletop/cartesian_bc.npz")
        emit(result=tool(request))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        emit(error=f"{type(exc).__name__}: {exc}")
        sys.exit(1)
