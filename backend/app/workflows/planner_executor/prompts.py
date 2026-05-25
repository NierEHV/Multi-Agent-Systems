# Planner Executor workflow prompts

from ...schemas import AgentDefinition
from ..base import (
    ROUTER_PROMPT,
    build_router_prompt,
    FALLBACK_ROUTE_KEYWORDS,
    fallback_route_keyword,
    FINALIZE_PROMPT,
    build_finalize_prompt,
    FALLBACK_FINALIZE_RESPONSE,
    build_fallback_response,
)


# Planner prompt - decomposes user request into tasks
PLAN_TASKS_PROMPT = """You are a planning module.
Decompose the user request into at most {max_tasks} executable tasks.
{multi_hint}
{agent_catalog}
Return ONLY a JSON array of strings.
User request: {user_input}"""


def build_plan_tasks_prompt(
    user_input: str,
    max_tasks: int = 4,
    force_multi: bool = False,
    agents: list[AgentDefinition] | None = None,
) -> str:
    """Build the planner prompt."""
    multi_hint = (
        "Prefer at least 2 tasks when the request includes multiple intents."
        if force_multi
        else "Use the minimum number of tasks needed."
    )
    
    agent_catalog = ""
    if agents:
        catalog_lines = "\n".join(
            f"- name={agent.name}; description={agent.description}"
            for agent in agents
        )
        agent_catalog = (
            "Available specialists:\n"
            f"{catalog_lines}\n"
            "Plan tasks so they map clearly onto the available specialists.\n"
            "When the request reasonably spans product/design/engineering, reflect that in the task split.\n"
            "Prefer task wording that makes the best specialist obvious.\n"
        )
    
    return PLAN_TASKS_PROMPT.format(
        user_input=user_input,
        max_tasks=max_tasks,
        multi_hint=multi_hint,
        agent_catalog=agent_catalog,
    )


# Keywords that indicate multi-task requests
MULTI_HINT_KEYWORDS = (
    " and ",
    " also ",
    " then ",
    "同时",
    "另外",
    "并且",
    "然后",
    "接着",
    "最后",
)


def should_force_multi(user_input: str) -> bool:
    """Check if the user input suggests multiple tasks."""
    return any(kw in user_input for kw in MULTI_HINT_KEYWORDS)


# Fallback planner - simple task splitting by punctuation
def fallback_plan_tasks(user_input: str, max_tasks: int = 4) -> list[str]:
    """Fallback task planning by simple splitting."""
    # Split by common separators
    separators = ["，", "。", ";", "\n"]
    tasks = [user_input]
    
    for sep in separators:
        new_tasks = []
        for task in tasks:
            new_tasks.extend(task.split(sep))
        if len(new_tasks) > len(tasks):
            tasks = new_tasks
            break
    
    # Clean up and limit
    tasks = [t.strip() for t in tasks if t.strip()]
    return tasks[:max_tasks]


# Re-export shared router / finalizer / fallback utilities from base.py
__all__ = [
    "PLAN_TASKS_PROMPT",
    "build_plan_tasks_prompt",
    "MULTI_HINT_KEYWORDS",
    "should_force_multi",
    "fallback_plan_tasks",
    "ROUTER_PROMPT",
    "build_router_prompt",
    "FALLBACK_ROUTE_KEYWORDS",
    "fallback_route_keyword",
    "FINALIZE_PROMPT",
    "build_finalize_prompt",
    "FALLBACK_FINALIZE_RESPONSE",
    "build_fallback_response",
]
