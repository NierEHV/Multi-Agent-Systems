# Supervisor Dynamic workflow prompts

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

# Supervisor review prompt - decides whether to continue delegation
SUPERVISOR_REVIEW_PROMPT = """You are a supervisor loop controller.
Given the original user request and worker reports, decide whether to continue delegation.
Respond with JSON only in this shape:
{{"continue": true/false, "next_focus_task": "<string>", "reason": "<string>"}}
Rules:
- If current output is sufficient and coherent, set continue=false.
- If key requirements are missing, set continue=true and provide the next focus task.
- Current cycle: {cycle}, max cycles: {max_cycles}.

User request:
{user_input}

Recent reports:
{report_block}"""


def build_supervisor_review_prompt(
    user_input: str,
    reports: list[str],
    cycle: int,
    max_cycles: int,
) -> str:
    """Build the supervisor review prompt."""
    recent_reports = reports[-3:] if reports else []
    report_block = "\n\n".join(recent_reports) if recent_reports else "(no reports yet)"
    return SUPERVISOR_REVIEW_PROMPT.format(
        user_input=user_input,
        report_block=report_block,
        cycle=cycle,
        max_cycles=max_cycles,
    )


# Fallback keywords for supervisor
SUPERVISOR_FALLBACK_KEYWORDS_UNRESOLVED = (
    "todo",
    "unknown",
    "risk",
    "assumption",
    "待补充",
    "未知",
    "风险",
    "假设",
)

SUPERVISOR_FALLBACK_KEYWORDS_COMPLETE = (
    "final",
    "complete",
    "done",
    "conclusion",
    "最终",
    "结论",
    "已完成",
)


def fallback_supervisor_review_decision(
    user_input: str,
    reports: list[str],
    cycle: int,
    max_cycles: int,
) -> tuple[bool, str, str]:
    """Fallback supervisor decision based on keywords."""
    if cycle >= max_cycles:
        return False, "", "Reached max cycle limit."

    if not reports:
        return True, "Start with the first task.", "No reports yet."

    latest = reports[-1].lower()
    unresolved_markers = SUPERVISOR_FALLBACK_KEYWORDS_UNRESOLVED
    complete_markers = SUPERVISOR_FALLBACK_KEYWORDS_COMPLETE

    if any(token in latest for token in unresolved_markers):
        return True, "针对未解决项继续补充可执行细节。", "Fallback: latest report indicates unresolved items."
    if any(token in latest for token in complete_markers):
        return False, "", "Fallback: latest report appears complete."
    return False, "", "Fallback: no strong signal to continue."
