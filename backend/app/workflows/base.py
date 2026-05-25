from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..schemas import AgentDefinition, TraceEvent

# ---------------------------------------------------------------------------
# Shared event helper — identical across all 5 workflows
# ---------------------------------------------------------------------------


def event(
    event_type: str,
    title: str,
    detail: str,
    **payload: object,
) -> TraceEvent:
    return TraceEvent(type=event_type, title=title, detail=detail, payload=payload)


def push(trace: list[TraceEvent], item: TraceEvent, on_event: Callable[[TraceEvent], None] | None = None) -> None:
    trace.append(item)
    if on_event is not None:
        on_event(item)


# ---------------------------------------------------------------------------
# Shared prompts — router, finalizer, fallback
# ---------------------------------------------------------------------------

ROUTER_PROMPT = (
    "你是 workflow router。请从下面的 specialist agent 中选出最适合处理用户请求的一个。\n"
    "只返回一行，格式必须是：agent_id|reason\n"
    "可选 agent:\n"
    "{agent_catalog}\n"
    "用户请求：{user_input}"
)


def build_router_prompt(user_input: str, agents: list[AgentDefinition]) -> str:
    catalog = "\n".join(
        f"- id={agent.id}; name={agent.name}; description={agent.description}"
        for agent in agents
    )
    return ROUTER_PROMPT.format(user_input=user_input, agent_catalog=catalog)


FALLBACK_ROUTE_KEYWORDS: dict[str, list[str]] = {
    "architecture": ["架构", "architecture", "design", "边界", "模块"],
    "writing": ["写", "总结", "文档", "改写", "说明"],
    "learning": ["学习", "路径", "怎么学", "建议", "步骤"],
}


def fallback_route_keyword(user_input: str, agents: list[AgentDefinition]) -> tuple[str, str] | None:
    input_lower = user_input.lower()
    for agent_id, keywords in FALLBACK_ROUTE_KEYWORDS.items():
        if any(kw.lower() in input_lower for kw in keywords):
            for agent in agents:
                if agent.id == agent_id or agent_id in agent.name.lower():
                    return agent.id, f"keyword match: {keywords}"
    return None


FINALIZE_PROMPT = (
    "你是 workflow finalizer。请根据用户原始请求和 specialist 的回答，"
    "输出最终对用户可见的答案，控制在 6 句话以内。\n"
    "用户请求：{user_input}\n"
    "specialist: {agent_name}\n"
    "specialist 回复：{specialist_answer}"
)


def build_finalize_prompt(
    user_input: str,
    agent: AgentDefinition,
    specialist_answer: str,
) -> str:
    return FINALIZE_PROMPT.format(
        user_input=user_input,
        agent_name=agent.name,
        specialist_answer=specialist_answer,
    )


FALLBACK_FINALIZE_RESPONSE = (
    "系统已将请求路由给 {agent_name}。\n"
    "{agent_name} 的回答如下：\n{answer}"
)


def build_fallback_response(agent_name: str, answer: str) -> str:
    return FALLBACK_FINALIZE_RESPONSE.format(agent_name=agent_name, answer=answer)


# ---------------------------------------------------------------------------
# Shared tool trace hook factory
# ---------------------------------------------------------------------------


def make_tool_trace_hook(
    agent: AgentDefinition,
    trace: list[TraceEvent],
    node_id: str,
    *,
    on_event: Callable[[TraceEvent], None] | None = None,
    extra_blocked_handler: Callable[[dict[str, Any]], None] | None = None,
    extra_finished_handler: Callable[[dict[str, Any]], None] | None = None,
) -> Callable[[dict[str, Any]], None]:
    def on_tool_trace(meta: dict[str, Any]) -> None:
        stage = str(meta.get("stage") or "")
        tool_name = str(meta.get("tool_name") or "tool")

        if stage == "tool_started":
            push(
                trace,
                event(
                    "state_updated",
                    "Tool Started",
                    f"{agent.name} is running {tool_name}.",
                    node_id=node_id,
                    agent_id=agent.id,
                    tool_name=tool_name,
                    tool_call_id=meta.get("tool_call_id"),
                    input_keys=meta.get("input_keys", []),
                    skill_id=meta.get("skill_id"),
                    skill_name=meta.get("skill_name"),
                ),
                on_event=on_event,
            )
            return

        if stage == "tool_retry":
            attempt = int(meta.get("attempt") or 1)
            max_attempts = int(meta.get("max_attempts") or attempt)
            reason = str(meta.get("reason") or "Transient failure, retrying.")
            push(
                trace,
                event(
                    "state_updated",
                    "Tool Retry",
                    f"{tool_name} attempt {attempt}/{max_attempts} failed: {reason[:120]}",
                    node_id=node_id,
                    agent_id=agent.id,
                    tool_name=tool_name,
                    tool_call_id=meta.get("tool_call_id"),
                    attempt=attempt,
                    max_attempts=max_attempts,
                    delay_ms=meta.get("delay_ms"),
                    skill_id=meta.get("skill_id"),
                    skill_name=meta.get("skill_name"),
                ),
                on_event=on_event,
            )
            return

        if stage == "tool_blocked":
            reason = str(meta.get("reason") or "Tool execution failed; continuing without this tool.")
            push(
                trace,
                event(
                    "state_updated",
                    "Tool Unavailable",
                    reason[:220],
                    node_id=node_id,
                    agent_id=agent.id,
                    tool_name=tool_name,
                    tool_call_id=meta.get("tool_call_id"),
                    skill_id=meta.get("skill_id"),
                    skill_name=meta.get("skill_name"),
                    missing_env_vars=meta.get("missing_env_vars", []),
                    missing_shell_dependencies=meta.get("missing_shell_dependencies", []),
                    missing_launchers=meta.get("missing_launchers", []),
                ),
                on_event=on_event,
            )
            if extra_blocked_handler is not None:
                extra_blocked_handler(meta)
            return

        if stage != "tool_finished":
            return

        ok = bool(meta.get("ok"))
        generated_files = meta.get("generated_files")
        files = generated_files if isinstance(generated_files, list) else []
        detail = f"{agent.name} finished {tool_name} ({'success' if ok else 'failed'})."
        attempt_count = int(meta.get("attempt_count") or 1)
        max_attempts = int(meta.get("max_attempts") or 1)
        if max_attempts > 1:
            detail += f" Attempts {attempt_count}/{max_attempts}."
        if ok and files:
            detail += f" Generated {len(files)} file(s)."
        if (not ok) and meta.get("error"):
            detail += f" Error: {str(meta.get('error'))[:140]}"
        push(
            trace,
            event(
                "state_updated",
                "Tool Finished" if ok else "Tool Failed",
                detail,
                node_id=node_id,
                agent_id=agent.id,
                tool_name=tool_name,
                tool_call_id=meta.get("tool_call_id"),
                ok=ok,
                duration_ms=meta.get("duration_ms"),
                attempt_count=attempt_count,
                max_attempts=max_attempts,
                output_dir=meta.get("output_dir"),
                generated_files=files,
            ),
            on_event=on_event,
        )

        if extra_finished_handler is not None:
            extra_finished_handler(meta)

        result_preview = str(meta.get("result_preview") or "").strip()
        if result_preview:
            push(
                trace,
                event(
                    "message_generated",
                    "Tool Output",
                    f"{tool_name} produced output.",
                    node_id=node_id,
                    agent_id=agent.id,
                    tool_name=tool_name,
                    preview=result_preview[:180],
                ),
                on_event=on_event,
            )

    return on_tool_trace
