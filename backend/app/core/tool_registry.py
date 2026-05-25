from __future__ import annotations

from typing import Any


def build_tools_payload(tool_registry: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Build OpenAI-format tools payload from tool registry."""
    return [
        {
            "type": "function",
            "function": {
                "name": item["name"],
                "description": item.get("description") or f"Execute skill {item.get('skill_name', '')}",
                "parameters": item.get("input_schema", {"type": "object", "properties": {}}),
            },
        }
        for item in tool_registry.values()
    ]


def dispatch_tool(
    function_name: str,
    args: dict[str, Any],
    tool_registry: dict[str, dict[str, Any]],
    *,
    execute_builtin: Any,
    execute_mcp: Any,
    execute_skill: Any,
) -> tuple[str, dict[str, Any]]:
    """Dispatch tool execution to the correct executor based on tool_kind."""
    tool = tool_registry.get(function_name)
    if not tool:
        message = f"Tool '{function_name}' is not registered."
        return message, {
            "ok": False,
            "error": message,
            "generated_files": [],
            "output_dir": None,
            "skill_id": None,
            "skill_name": None,
        }
    kind = str(tool.get("tool_kind") or "skill")
    if kind == "builtin":
        return execute_builtin(function_name, args, tool)
    if kind == "mcp":
        return execute_mcp(function_name, args, tool)
    return execute_skill(function_name, args, tool_registry)
