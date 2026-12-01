from .experience import remember, recall
from .prompt import next_prompt
from .router import route


def accepted(request, result):
    return (result.get("task") == request["skill"] and result.get("seed") == request["seed"]
            and result.get("success") == 1 and (result.get("paired_commands", 0) > 0 or
                (request["skill"] == "handoff_store" and result.get("restored_complete") is True))
            and result.get("feedback") == result["paired_commands"])


def _execute(memory, run_id, instruction, seed, tool, max_steps=None):
    if max_steps is not None and max_steps < 1:
        raise ValueError("max_steps must be positive")
    with memory.checkpoint(run_id) as context:
        if not context:
            if not instruction:
                raise ValueError("A new run requires an instruction")
            context.update(instruction=instruction, plan=route(instruction),
                           seed=910 if seed is None else seed, completed=[])
        elif ((instruction is not None and instruction != context["instruction"])
              or (seed is not None and seed != context["seed"])):
            raise ValueError("Run ID already belongs to another instruction or seed")
    count = 0
    while max_steps is None or count < max_steps:
        with memory.checkpoint(run_id) as context:
            request = next_prompt(context)
            if request is None:
                return context
            if request["skill"] == "handoff_store":
                request["repair_memory"] = recall(memory.db, request["skill"])
        result = tool(request)
        with memory.checkpoint(run_id) as context:
            if not accepted(request, result):
                raise RuntimeError(f"Simulation acceptance failed at step {request['step']}: {result}")
            remember(memory.db, result)
            context["completed"].append(result)
        count += 1
    return context


def execute(memory, run_id, instruction, seed, tool, max_steps=None):
    with memory.run_lock(run_id):
        return _execute(memory, run_id, instruction, seed, tool, max_steps)
