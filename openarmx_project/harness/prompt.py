from .skills import SKILLS, RECIPES
from .retrieval import retrieve
from .router import clauses


def next_prompt(context):
    index = len(context["completed"])
    if index == len(context["plan"]):
        return None
    if context["plan"][index] == "handoff_store":
        return dict(instruction=context["instruction"], step=index+1, skill="handoff_store",
                    object="payload", source="left", receiver="right", destination="drawer",
                    seed=context["seed"])
    skill = SKILLS[context["plan"][index]]
    example = retrieve(clauses(context["instruction"])[index], skill.name)[0][2]
    return dict(instruction=context["instruction"], step=index + 1,
                completed=[row["task"] for row in context["completed"]],
                memory_id=example["id"], matched_example=example["text"],
                tools=RECIPES[skill.name], skill=skill.name, policy_prompt=skill.policy_prompt, seed=context["seed"])
