from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from openai import OpenAI

from ..mcp_client import MCPStdioClient
from ..schemas import AgentDefinition
from ..settings_bridge import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pure utility functions (no gateway dependency)
# ---------------------------------------------------------------------------

def _parse_task_list(content: str, max_tasks: int) -> list[str]:
    text = content.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()

    parsed: object
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        bracket = re.search(r"\[.*\]", text, flags=re.DOTALL)
        if not bracket:
            return []
        try:
            parsed = json.loads(bracket.group(0))
        except json.JSONDecodeError:
            return []

    items: list[str] = []
    if isinstance(parsed, list):
        items = [str(item).strip() for item in parsed if str(item).strip()]
    elif isinstance(parsed, dict) and isinstance(parsed.get("tasks"), list):
        items = [str(item).strip() for item in parsed["tasks"] if str(item).strip()]

    return items[:max_tasks]


def _parse_supervisor_decision(content: str) -> tuple[bool, str, str] | None:
    text = str(content or "").strip()
    if not text:
        return None

    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()

    parsed: object
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        brace = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not brace:
            return None
        try:
            parsed = json.loads(brace.group(0))
        except json.JSONDecodeError:
            return None

    if not isinstance(parsed, dict):
        return None

    raw_continue = parsed.get("continue")
    if isinstance(raw_continue, bool):
        should_continue = raw_continue
    elif isinstance(raw_continue, str):
        normalized = raw_continue.strip().lower()
        should_continue = normalized in {"true", "yes", "y", "1", "continue"}
    else:
        should_continue = bool(raw_continue)

    next_focus_task = str(parsed.get("next_focus_task") or parsed.get("next_focus") or "").strip()
    reason = str(parsed.get("reason") or parsed.get("decision_reason") or "").strip()
    return should_continue, next_focus_task, reason


def _fallback_plan_tasks(user_input: str, max_tasks: int = 4) -> list[str]:
    normalized = user_input
    normalized = normalized.replace("，", ",").replace("、", ",")
    normalized = normalized.replace("；", ";").replace("。", ";")
    normalized = re.sub(
        r"(然后|接着|最后|并且|同时|另外)",
        ";",
        normalized,
    )
    chunks = re.split(r"[\n;,]+", normalized)
    tasks: list[str] = []
    for chunk in chunks:
        segment = chunk.strip()
        if not segment:
            continue
        numbered_parts = re.split(r"(?:^|\s)(?:\d+[.)]\s+|[-*]\s+)", segment)
        extracted = [part.strip() for part in numbered_parts if part.strip()]
        if extracted:
            tasks.extend(extracted)
        else:
            tasks.append(segment)
    if not tasks:
        return [user_input.strip()]
    return tasks[:max_tasks]


def _fallback_supervisor_review_decision(
    *,
    user_input: str,
    reports: list[str],
    cycle: int,
    max_cycles: int,
) -> tuple[bool, str, str]:
    if cycle >= max_cycles:
        return False, "", "Reached max cycle limit."

    request = str(user_input or "").strip()
    latest = str(reports[-1] if reports else "").lower()
    complete_markers = ("final", "complete", "done", "conclusion", "最终", "结论", "已完成")
    unresolved_markers = ("todo", "unknown", "risk", "assumption", "待补充", "未知", "风险", "假设")

    if cycle < 2 and len(request) >= 24:
        return True, "补充约束条件、边界场景与验收标准。", "Fallback: run at least two cycles for non-trivial requests."
    if any(token in latest for token in unresolved_markers):
        return True, "针对未解决项继续补充可执行细节。", "Fallback: latest report indicates unresolved items."
    if any(token in latest for token in complete_markers):
        return False, "", "Fallback: latest report appears complete."
    return False, "", "Fallback: no strong signal to continue."


def _is_tool_blocked_response(text: str, blocked_marker: str, no_final_marker: str) -> bool:
    normalized = str(text or "")
    return (
        blocked_marker in normalized
        or no_final_marker in normalized
        or "response generation is blocked to avoid fabricated output" in normalized
    )


def _format_tool_runtime_issue(
    text: str,
    agent_name: str,
    no_final_marker: str,
    blocked_marker: str,
) -> str:
    normalized = str(text or "").strip()
    if no_final_marker in normalized or "did not produce a final answer" in normalized:
        return (
            f"{agent_name} 已完成工具调用，但执行器没有收敛出最终答案。"
            "这不是工具本身失败，而是工具后的总结阶段没有正常完成。"
            "本轮结果不应视为任务完成，应该继续调度、重试，或让其他节点接管。"
        )
    return normalized.replace(blocked_marker, "").strip()


def _fallback_agent_response(
    agent: AgentDefinition,
    user_input: str,
    system_prompt: str,
) -> str:
    return (
        f"[演示模式] {agent.name} 正在处理用户请求。\n"
        f"角色说明：{agent.description}\n"
        f"有效系统提示词（含 skills 注入）：\n{system_prompt}\n"
        f"用户请求：{user_input}\n"
        "这里是一个占位回复；配置 OPENAI_API_KEY 后会切换成真实模型输出。"
    )


def _fallback_route(user_input: str, agents: list[AgentDefinition]) -> tuple[str, str]:
    text = user_input.lower()
    ranked = []
    for agent in agents:
        score = 0
        haystack = f"{agent.name} {agent.description} {agent.system_prompt}".lower()
        for keyword in ("架构", "architecture", "design", "边界", "模块"):
            if keyword in text and keyword in haystack:
                score += 3
        for keyword in ("写", "总结", "文档", "改写", "说明"):
            if keyword in text and keyword in haystack:
                score += 3
        for keyword in ("学习", "路径", "怎么学", "建议", "步骤"):
            if keyword in text and keyword in haystack:
                score += 3
        ranked.append((score, agent))

    ranked.sort(key=lambda item: item[0], reverse=True)
    selected = ranked[0][1]
    return selected.id, "当前处于无 API Key 的演示模式，使用关键词路由。"


# ---------------------------------------------------------------------------
# Orchestration functions (gateway state passed as parameters)
# ---------------------------------------------------------------------------

def route(
    user_input: str,
    agents: list[AgentDefinition],
    *,
    client: OpenAI | None,
    api_configured: bool,
    model: str,
    _fallback_route: Any,
) -> tuple[str, str]:
    if not agents:
        raise ValueError("router_specialists workflow 至少需要一个 specialist agent。")

    if not api_configured or client is None:
        return _fallback_route(user_input, agents)

    catalog = "\n".join(
        f"- id={agent.id}; name={agent.name}; description={agent.description}"
        for agent in agents
    )
    prompt = (
        "你是 workflow router。请从下面的 specialist agent 中选出最适合处理用户请求的一个。\n"
        "只返回一行，格式必须是：agent_id|reason\n"
        f"可选 agent:\n{catalog}\n"
        f"用户请求：{user_input}"
    )
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    content = (response.choices[0].message.content or "").strip()
    parts = content.split("|", 1)
    agent_id = parts[0].strip()
    reason = parts[1].strip() if len(parts) > 1 else "模型未返回解释，使用默认解释。"

    selected = next((agent for agent in agents if agent.id == agent_id), None)
    if selected is None:
        return _fallback_route(user_input, agents)
    return selected.id, reason


def plan_tasks(
    user_input: str,
    max_tasks: int,
    force_multi: bool,
    agents: list[AgentDefinition] | None,
    *,
    client: OpenAI | None,
    api_configured: bool,
    model: str,
    _fallback_plan_tasks: Any,
    _parse_task_list: Any,
) -> tuple[list[str], str]:
    if not api_configured or client is None:
        return _fallback_plan_tasks(user_input, max_tasks=max_tasks), "rule"

    agent_list = list(agents or [])
    multi_hint = (
        "Prefer at least 2 tasks when the request includes multiple intents."
        if force_multi
        else "Use the minimum number of tasks needed."
    )
    agent_catalog = ""
    if agent_list:
        catalog_lines = "\n".join(
            f"- name={agent.name}; description={agent.description}"
            for agent in agent_list
        )
        agent_catalog = (
            "Available specialists:\n"
            f"{catalog_lines}\n"
            "Plan tasks so they map clearly onto the available specialists.\n"
            "When the request reasonably spans product/design/engineering, reflect that in the task split.\n"
            "Prefer task wording that makes the best specialist obvious.\n"
        )
    prompt = (
        "You are a planning module.\n"
        f"Decompose the user request into at most {max_tasks} executable tasks.\n"
        f"{multi_hint}\n"
        f"{agent_catalog}"
        "Return ONLY a JSON array of strings.\n"
        f"User request: {user_input}"
    )
    try:
        response = client.chat.completions.create(
            model=model,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        content = (response.choices[0].message.content or "").strip()
        tasks = _parse_task_list(content, max_tasks=max_tasks)
        if tasks:
            return tasks, "llm"
    except Exception:  # noqa: BLE001
        pass
    return _fallback_plan_tasks(user_input, max_tasks=max_tasks), "rule"


def supervisor_review_decision(
    *,
    user_input: str,
    reports: list[str],
    cycle: int,
    max_cycles: int,
    client: OpenAI | None,
    api_configured: bool,
    model: str,
    _fallback_supervisor_review_decision: Any,
    _parse_supervisor_decision: Any,
) -> tuple[bool, str, str]:
    if cycle >= max_cycles:
        return False, "", "Reached max cycle limit."

    if not api_configured or client is None:
        return _fallback_supervisor_review_decision(
            user_input=user_input,
            reports=reports,
            cycle=cycle,
            max_cycles=max_cycles,
        )

    recent_reports = reports[-3:] if reports else []
    report_block = "\n\n".join(recent_reports) if recent_reports else "(no reports yet)"
    prompt = (
        "You are a supervisor loop controller.\n"
        "Given the original user request and worker reports, decide whether to continue delegation.\n"
        "Respond with JSON only in this shape:\n"
        '{"continue": true/false, "next_focus_task": "<string>", "reason": "<string>"}\n'
        "Rules:\n"
        "- If current output is sufficient and coherent, set continue=false.\n"
        "- If key requirements are missing, set continue=true and provide the next focus task.\n"
        f"- Current cycle: {cycle}, max cycles: {max_cycles}.\n\n"
        f"User request:\n{user_input}\n\n"
        f"Recent reports:\n{report_block}\n"
    )
    try:
        response = client.chat.completions.create(
            model=model,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        content = (response.choices[0].message.content or "").strip()
        parsed = _parse_supervisor_decision(content)
        if parsed is not None:
            should_continue, next_focus_task, reason = parsed
            if should_continue and not next_focus_task.strip():
                next_focus_task = "Refine missing constraints, risks, and acceptance criteria."
            return should_continue, next_focus_task, reason or "Supervisor decision from model."
    except Exception as error:  # noqa: BLE001
        fallback_continue, fallback_focus, fallback_reason = _fallback_supervisor_review_decision(
            user_input=user_input,
            reports=reports,
            cycle=cycle,
            max_cycles=max_cycles,
        )
        return fallback_continue, fallback_focus, f"{fallback_reason} (fallback due to: {error})"

    return _fallback_supervisor_review_decision(
        user_input=user_input,
        reports=reports,
        cycle=cycle,
        max_cycles=max_cycles,
    )


def finalize(
    user_input: str,
    agent: AgentDefinition,
    specialist_answer: str,
    *,
    client: OpenAI | None,
    api_configured: bool,
    model: str,
    _is_tool_blocked_response: Any,
    _format_tool_runtime_issue: Any,
    no_final_marker: str,
    blocked_marker: str,
) -> str:
    if _is_tool_blocked_response(specialist_answer, blocked_marker, no_final_marker):
        return _format_tool_runtime_issue(specialist_answer, agent.name, no_final_marker, blocked_marker)
    if not api_configured or client is None:
        return (
            f"系统已将请求路由给 {agent.name}。\n"
            f"{agent.name} 的回答如下：\n{specialist_answer}"
        )

    prompt = (
        "你是 workflow finalizer。请根据用户原始请求和 specialist 的回答，"
        "输出最终对用户可见的答案，控制在 6 句话以内。\n"
        f"用户请求：{user_input}\n"
        f"specialist: {agent.name}\n"
        f"specialist 回复：{specialist_answer}"
    )
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        messages=[{"role": "user", "content": prompt}],
    )
    return (response.choices[0].message.content or "").strip()


def _resolve_agent_client(
    agent: AgentDefinition,
    *,
    store: Any,
    client: OpenAI | None,
    model: str,
) -> tuple[OpenAI | None, str | None]:
    """Resolve a per-agent OpenAI client and model based on model_profile_id.

    If the agent has a model_profile_id referencing one of the global
    model_profiles, create a temporary client with that profile's
    credentials.  Otherwise fall back to the global client and model.
    Returns (client, model_string).
    """
    profile_id = getattr(agent, "model_profile_id", None)
    if profile_id:
        stored = store.get_app_settings_payload()
        profiles = stored.get("model_profiles", []) if isinstance(stored, dict) else []
        for profile in profiles:
            if isinstance(profile, dict) and profile.get("id") == profile_id:
                api_key = str(profile.get("api_key") or "").strip() or settings.OPENAI_API_KEY
                base_url = str(profile.get("base_url") or "").strip() or settings.OPENAI_BASE_URL
                profile_model = str(profile.get("model") or "").strip() or model
                if api_key:
                    return OpenAI(api_key=api_key, base_url=base_url), profile_model
                break
    return client, agent.model or model


def run_agent(
    agent: AgentDefinition,
    user_input: str,
    *,
    store: Any,
    client: OpenAI | None,
    api_configured: bool,
    model: str,
    _resolve_agent_client: Any,
    _compose_system_prompt: Any,
    _get_executable_skills: Any,
    _run_agent_with_tools: Any,
    _fallback_agent_response: Any,
    history: list[dict[str, str]] | None = None,
    trace_hook: Any = None,
    final_response_instruction: str | None = None,
    response_contract: str = "freeform",
) -> str:
    system_prompt = _compose_system_prompt(agent)
    enabled_skills = store.get_skills_by_ids(agent.skill_ids)
    executable_tools = _get_executable_skills(enabled_skills)

    # Start MCP clients
    mcp_clients: list[MCPStdioClient] = []
    mcp_server_ids = list(agent.mcp_server_ids or [])
    if mcp_server_ids:
        mcp_servers = store.get_mcp_servers_by_ids(mcp_server_ids)
        for mcp_server in mcp_servers:
            try:
                mcp_client = MCPStdioClient(
                    name=mcp_server.name,
                    command=mcp_server.config.command,
                    args=mcp_server.config.args,
                    env=mcp_server.config.env,
                )
                mcp_client.start()
                mcp_clients.append(mcp_client)
                for mcp_tool in mcp_client.tools:
                    mcp_tool_name = str(mcp_tool.get("name", "") or "").strip()
                    if not mcp_tool_name:
                        continue
                    safe_name = f"mcp_{mcp_server.id[:8]}_{mcp_tool_name}"[:48]
                    executable_tools.append({
                        "tool_kind": "mcp",
                        "mcp_server_id": mcp_server.id,
                        "mcp_server_name": mcp_server.name,
                        "mcp_client": mcp_client,
                        "mcp_tool_name": mcp_tool_name,
                        "name": safe_name,
                        "description": str(mcp_tool.get("description", "") or "").strip(),
                        "input_schema": mcp_tool.get("inputSchema", {"type": "object", "properties": {}}),
                    })
            except Exception as exc:
                logger.warning("Failed to start MCP server '%s': %s", mcp_server.name, exc)

    agent_client, agent_model = _resolve_agent_client(
        agent, store=store, client=client, model=model
    )
    if agent_client is None:
        return _fallback_agent_response(agent, user_input, system_prompt)
    try:
        return _run_agent_with_tools(
            agent=agent,
            user_input=user_input,
            system_prompt=system_prompt,
            executable_tools=executable_tools,
            history=history,
            trace_hook=trace_hook,
            final_response_instruction=final_response_instruction,
            response_contract=response_contract,
            client=agent_client,
            model=agent_model,
        )
    finally:
        for mcp_client in mcp_clients:
            try:
                mcp_client.stop()
            except Exception as exc:
                logger.warning("Error stopping MCP client '%s': %s", mcp_client.name, exc)


def _run_agent_with_tools(
    agent: AgentDefinition,
    user_input: str,
    system_prompt: str,
    executable_tools: list[dict[str, Any]],
    *,
    client: OpenAI | None,
    model: str | None,
    _builtin_filesystem_tools: Any,
    _looks_like_filesystem_intent: Any,
    _execute_tool: Any,
    _build_tool_blocked_message: Any,
    _is_recoverable_tool_error: Any,
    _force_final_tool_answer: Any,
    _build_tool_runtime_issue_message: Any,
    _answer_conflicts_with_tool_evidence: Any,
    _is_tool_blocked_response: Any,
    no_final_marker: str,
    blocked_marker: str,
    history: list[dict[str, str]] | None = None,
    trace_hook: Any = None,
    final_response_instruction: str | None = None,
    response_contract: str = "freeform",
) -> str:
    if client is None:
        return _fallback_agent_response(agent, user_input, system_prompt)

    builtin_tools = _builtin_filesystem_tools(agent)
    available_tools = [*executable_tools, *builtin_tools]
    filtered_skills = available_tools
    successful_tool_records: list[dict[str, Any]] = []
    had_failed_tools = False

    if _looks_like_filesystem_intent(user_input) and not filtered_skills:
        return (
            f"{agent.name} 未启用可用的文件系统工具，无法直接读取、搜索或修改本地文件/目录。"
            "请为该 agent 绑定 `filesystem` capability，"
            "或切换到具备这些能力的 agent。"
        )

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    if history:
        for msg in history:
            messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": user_input})

    if not filtered_skills:
        response = client.chat.completions.create(
            model=model,
            temperature=0.2,
            messages=messages,
        )
        return (response.choices[0].message.content or "").strip()

    tool_registry = {item["name"]: item for item in filtered_skills}

    def build_tools_payload() -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": item["name"],
                    "description": item["description"] or f"Execute skill {item['skill_name']}",
                    "parameters": item["input_schema"],
                },
            }
            for item in tool_registry.values()
        ]

    tools_payload = build_tools_payload()

    for _ in range(4):
        request_args: dict[str, Any] = {
            "model": model,
            "temperature": 0.2,
            "messages": messages,
        }
        if tools_payload:
            request_args["tools"] = tools_payload
            request_args["tool_choice"] = "auto"

        response = client.chat.completions.create(
            **request_args,
        )
        message = response.choices[0].message
        tool_calls = list(message.tool_calls or [])

        if not tool_calls:
            content = (message.content or "").strip()
            if content:
                invalid_reason = (
                    _answer_conflicts_with_tool_evidence(
                        content,
                        tool_records=successful_tool_records,
                        had_failed_tools=had_failed_tools,
                    )
                    if response_contract == "action_json"
                    else ""
                )
                if not invalid_reason:
                    return content
                messages.append({"role": "assistant", "content": content})
                break
            break

        messages.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in tool_calls
                ],
            }
        )

        for call in tool_calls:
            function_name = call.function.name
            tool_info = tool_registry.get(function_name, {})
            args_text = call.function.arguments or "{}"
            try:
                args = json.loads(args_text) if args_text else {}
                if not isinstance(args, dict):
                    args = {"input": args}
            except json.JSONDecodeError:
                args = {"raw": args_text}

            if trace_hook is not None:
                trace_hook(
                    {
                        "stage": "tool_started",
                        "agent_id": agent.id,
                        "agent_name": agent.name,
                        "tool_call_id": call.id,
                        "tool_name": function_name,
                        "input_keys": sorted(str(key) for key in args.keys()),
                        "skill_id": tool_info.get("skill_id"),
                        "skill_name": tool_info.get("skill_name"),
                    }
                )

            started_at = time.perf_counter()
            tool_result, tool_meta = _execute_tool(function_name, args, tool_registry)
            duration_ms = int((time.perf_counter() - started_at) * 1000)

            retry_events = tool_meta.get("retry_events", [])
            if trace_hook is not None and isinstance(retry_events, list):
                for retry_event in retry_events:
                    if not isinstance(retry_event, dict):
                        continue
                    trace_hook(
                        {
                            "stage": "tool_retry",
                            "agent_id": agent.id,
                            "agent_name": agent.name,
                            "tool_call_id": call.id,
                            "tool_name": function_name,
                            "attempt": retry_event.get("attempt"),
                            "max_attempts": retry_event.get("max_attempts"),
                            "delay_ms": retry_event.get("delay_ms"),
                            "reason": retry_event.get("reason"),
                            "skill_id": tool_meta.get("skill_id"),
                            "skill_name": tool_meta.get("skill_name"),
                        }
                    )

            if trace_hook is not None:
                trace_hook(
                    {
                        "stage": "tool_finished",
                        "agent_id": agent.id,
                        "agent_name": agent.name,
                        "tool_call_id": call.id,
                        "tool_name": function_name,
                        "ok": bool(tool_meta.get("ok")),
                        "error": tool_meta.get("error"),
                        "output_dir": tool_meta.get("output_dir"),
                        "generated_files": tool_meta.get("generated_files", []),
                        "duration_ms": duration_ms,
                        "attempt_count": tool_meta.get("attempt_count"),
                        "max_attempts": tool_meta.get("max_attempts"),
                        "result_preview": tool_result[:300],
                        "skill_id": tool_meta.get("skill_id"),
                        "skill_name": tool_meta.get("skill_name"),
                        "auto_provisioned_shell_dependencies": tool_meta.get(
                            "auto_provisioned_shell_dependencies",
                            [],
                        ),
                        "auto_provision_errors": tool_meta.get("auto_provision_errors", []),
                    }
                )
            if not bool(tool_meta.get("ok")):
                had_failed_tools = True
                blocked_message = _build_tool_blocked_message(
                    function_name=function_name,
                    tool_result=tool_result,
                    tool_meta=tool_meta,
                )
                if trace_hook is not None:
                    trace_hook(
                        {
                            "stage": "tool_blocked",
                            "agent_id": agent.id,
                            "agent_name": agent.name,
                            "tool_call_id": call.id,
                            "tool_name": function_name,
                            "reason": tool_meta.get("error") or tool_result,
                            "error_code": tool_meta.get("error_code"),
                            "recoverable": tool_meta.get("recoverable"),
                            "skill_id": tool_meta.get("skill_id"),
                            "skill_name": tool_meta.get("skill_name"),
                            "attempt_count": tool_meta.get("attempt_count"),
                            "max_attempts": tool_meta.get("max_attempts"),
                            "missing_env_vars": tool_meta.get("missing_env_vars", []),
                            "missing_shell_dependencies": tool_meta.get("missing_shell_dependencies", []),
                            "missing_launchers": tool_meta.get("missing_launchers", []),
                            "auto_provisioned_shell_dependencies": tool_meta.get(
                                "auto_provisioned_shell_dependencies",
                                [],
                            ),
                            "auto_provision_errors": tool_meta.get("auto_provision_errors", []),
                        }
                    )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": blocked_message,
                    }
                )
                if not _is_recoverable_tool_error(function_name=function_name, tool_meta=tool_meta):
                    tool_registry.pop(function_name, None)
                    tools_payload = build_tools_payload()
                continue
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": tool_result,
                }
            )
            successful_tool_records.append(
                {
                    "name": function_name,
                    "summary": tool_result[:240],
                    "generated_files": list(tool_meta.get("generated_files") or []),
                }
            )

    recovered_answer = _force_final_tool_answer(
        agent=agent,
        messages=messages,
        tool_records=successful_tool_records,
        invalid_reason=(
            _answer_conflicts_with_tool_evidence(
                str(messages[-1].get("content") or "") if messages else "",
                tool_records=successful_tool_records,
                had_failed_tools=had_failed_tools,
            )
            if messages and isinstance(messages[-1], dict) and messages[-1].get("role") == "assistant"
            else ""
        ),
        final_response_instruction=final_response_instruction,
    )
    if recovered_answer:
        invalid_reason = (
            _answer_conflicts_with_tool_evidence(
                recovered_answer,
                tool_records=successful_tool_records,
                had_failed_tools=had_failed_tools,
            )
            if response_contract == "action_json"
            else ""
        )
        if not invalid_reason:
            return recovered_answer
        messages.append({"role": "assistant", "content": recovered_answer})

    selected_names = ", ".join(
        str(item.get("name") or "")
        for item in filtered_skills
        if str(item.get("name") or "").strip()
    ) or "(none)"
    if response_contract == "action_json":
        issue_message = _build_tool_runtime_issue_message(
            selected_names=selected_names,
            tool_records=successful_tool_records,
            had_failed_tools=had_failed_tools,
        )
        return json.dumps(
            {
                "action": "block",
                "message": issue_message,
            },
            ensure_ascii=False,
        )
    issue_message = _build_tool_runtime_issue_message(
        selected_names=selected_names,
        tool_records=successful_tool_records,
        had_failed_tools=had_failed_tools,
    )
    return issue_message


def call_llm(
    prompt: str,
    temperature: float = 0,
    model: str | None = None,
    *,
    client: OpenAI | None,
    api_configured: bool,
) -> str:
    """Simple LLM call for workflows with self-contained prompts."""
    if not api_configured or client is None:
        raise RuntimeError("OpenAI API not configured")

    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=[{"role": "user", "content": prompt}],
    )
    return (response.choices[0].message.content or "").strip()
