from __future__ import annotations

from typing import Any

from ..mcp_client import MCPStdioClient


def execute_mcp_tool(
    function_name: str,
    args: dict[str, Any],
    tool: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    client: MCPStdioClient | None = tool.get("mcp_client")
    mcp_tool_name: str = str(tool.get("mcp_tool_name") or "").strip()

    tool_meta: dict[str, Any] = {
        "ok": False,
        "error": None,
        "generated_files": [],
        "output_dir": None,
        "skill_id": tool.get("skill_id"),
        "skill_name": tool.get("skill_name"),
        "required_env_vars": [],
        "missing_env_vars": [],
        "required_shell_dependencies": [],
        "missing_shell_dependencies": [],
        "auto_provisioned_shell_dependencies": [],
        "auto_provision_errors": [],
        "missing_launchers": [],
        "attempt_count": 1,
        "max_attempts": 1,
        "retry_events": [],
    }

    if client is None:
        message = f"MCP client not found for tool '{function_name}'."
        tool_meta["error"] = message
        return message, tool_meta

    try:
        result_text = client.call_tool(mcp_tool_name, args)
        tool_meta["ok"] = True
        return result_text, tool_meta
    except Exception as error:  # noqa: BLE001
        message = str(error).strip() or f"MCP tool '{function_name}' failed."
        tool_meta["error"] = message[:1200]
        return f"MCP tool '{function_name}' failed: {message[:1200]}", tool_meta
