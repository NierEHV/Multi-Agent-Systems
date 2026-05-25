from __future__ import annotations

import json
import os
from typing import Any

TOOL_BLOCKED_MARKER = "TOOL_EXECUTION_BLOCKED"
TOOL_NO_FINAL_MARKER = "TOOL_EXECUTION_NO_FINAL_ANSWER"


def extract_structured_tool_error(text: str) -> str | None:
    raw = str(text or "").strip()
    if not raw:
        return None

    lowered_raw = raw.lower()
    plain_error_markers = (
        "internal server error",
        "bad request",
        "unauthorized",
        "forbidden",
        "service unavailable",
        "missing mcp-session-id",
    )
    if any(marker in lowered_raw for marker in plain_error_markers):
        return raw[:300]
    if lowered_raw.startswith("error:"):
        return raw[6:].strip() or raw[:300]

    candidates = [raw]
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if lines:
        candidates.extend(lines[:3])

    for candidate in candidates:
        if not candidate.startswith("{"):
            continue
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, dict):
            continue
        error_obj = parsed.get("error")
        if isinstance(error_obj, dict):
            msg = str(error_obj.get("message") or "").strip()
            if msg:
                return msg
            return str(error_obj)[:300]
        if isinstance(error_obj, str) and error_obj.strip():
            return error_obj.strip()
        if str(parsed.get("status") or "").lower() == "error":
            message = str(parsed.get("message") or "").strip()
            if message:
                return message
    return None


def is_transient_tool_error(message: str) -> bool:
    lowered = str(message or "").lower()
    transient_markers = (
        "internal server error",
        "service unavailable",
        "bad gateway",
        "gateway timeout",
        "temporarily unavailable",
        "connection reset",
        "connection closed",
        "timed out",
        "timeout",
        "too many requests",
        "rate limit",
    )
    return any(marker in lowered for marker in transient_markers)


def tool_retry_limit(tool: dict[str, Any]) -> int:
    raw = tool.get("transient_retry_count")
    if raw is None:
        raw = os.getenv("SKILL_TOOL_TRANSIENT_RETRIES", "2")
    try:
        retries = int(raw)
    except (TypeError, ValueError):
        retries = 2
    return max(0, min(retries, 5))


def tool_retry_backoff_seconds() -> float:
    raw = os.getenv("SKILL_TOOL_RETRY_BACKOFF_SECONDS", "0.6")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = 0.6
    return max(0.1, min(value, 3.0))


def tool_error_code(message: str) -> str:
    normalized = str(message or "").strip().lower()
    if "file not found:" in normalized or "path not found:" in normalized:
        return "FILE_NOT_FOUND"
    if "not a directory:" in normalized:
        return "NOT_A_DIRECTORY"
    if "not a file:" in normalized:
        return "NOT_A_FILE"
    return "TOOL_ERROR"


def is_recoverable_tool_error(
    *,
    function_name: str,
    tool_meta: dict[str, Any],
) -> bool:
    error_code_val = str(tool_meta.get("error_code") or "").strip()
    return error_code_val == "FILE_NOT_FOUND" and function_name in {
        "fs_read_file",
        "fs_list_directory",
        "fs_search_paths",
    }


def tool_evidence_summary(tool_records: list[dict[str, Any]]) -> str:
    if not tool_records:
        return "- No successful tool evidence recorded."

    lines: list[str] = []
    for item in tool_records[-12:]:
        name = str(item.get("name") or "").strip() or "tool"
        summary = str(item.get("summary") or "").strip() or "(no summary)"
        lines.append(f"- {name}: {summary}")
    return "\n".join(lines)


def tool_evidence_flags(tool_records: list[dict[str, Any]]) -> dict[str, bool]:
    names = {str(item.get("name") or "").strip() for item in tool_records}
    return {
        "made_directory": "fs_make_directory" in names,
        "wrote_file": bool({"fs_write_file", "fs_append_file"} & names),
        "moved_path": "fs_move_path" in names,
        "deleted_path": "fs_delete_path" in names,
        "read_file": "fs_read_file" in names,
        "listed_directory": bool({"fs_list_directory", "fs_list_roots", "fs_search_paths"} & names),
    }


def answer_conflicts_with_tool_evidence(
    content: str,
    *,
    tool_records: list[dict[str, Any]],
    had_failed_tools: bool,
) -> str:
    text = str(content or "").strip()
    if not text:
        return ""

    normalized = text.lower()
    flags = tool_evidence_flags(tool_records)

    claims_tool_failure = any(
        phrase in text
        for phrase in (
            "工具执行失败",
            "无法执行工具",
            "未能得出最终结果",
            "tool execution failed",
            "failed to execute tool",
            "could not execute the tool",
        )
    )
    if claims_tool_failure and not had_failed_tools:
        return "The draft claims tool failure, but no tool failure was recorded."

    claims_dir_created = (
        ("创建" in text and ("文件夹" in text or "目录" in text))
        or ("created" in normalized and ("folder" in normalized or "directory" in normalized))
    )
    if claims_dir_created and not flags["made_directory"]:
        return "The draft claims a directory was created without a successful fs_make_directory call."

    claims_file_written = any(
        phrase in text
        for phrase in ("写入文件", "创建文件", "保存到文件", "已写入", "文件已创建")
    ) or any(
        phrase in normalized
        for phrase in ("wrote file", "created file", "saved file", "file was written")
    )
    if claims_file_written and not flags["wrote_file"]:
        return "The draft claims a file write/create without a successful fs_write_file/fs_append_file call."

    claims_delete = ("删除" in text or "deleted" in normalized or "removed" in normalized)
    if claims_delete and not flags["deleted_path"]:
        return "The draft claims deletion without a successful fs_delete_path call."

    claims_move = any(
        phrase in text
        for phrase in ("移动", "重命名")
    ) or any(
        phrase in normalized
        for phrase in ("moved", "renamed")
    )
    if claims_move and not flags["moved_path"]:
        return "The draft claims move/rename without a successful fs_move_path call."

    return ""


def force_final_tool_answer(
    client: Any,
    agent: Any,
    messages: list[dict[str, Any]],
    *,
    tool_records: list[dict[str, Any]] | None = None,
    invalid_reason: str = "",
    final_response_instruction: str | None = None,
    model: str,
) -> str:
    try:
        evidence = tool_evidence_summary(tool_records or [])
        response_contract = str(final_response_instruction or "").strip()
        if not response_contract:
            response_contract = (
                "Produce the final answer now. "
                "Do not call more tools. If the task is not complete, clearly state what remains."
            )
        recovery_messages = [
            *messages,
            {
                "role": "user",
                "content": (
                    "Using the tool results already collected above, respond now.\n"
                    f"{response_contract}\n\n"
                    "You must only claim filesystem changes that are explicitly verified by successful tool results.\n"
                    f"Verified tool evidence:\n{evidence}\n"
                    + (
                        f"\nPrevious draft was rejected because: {invalid_reason}\n"
                        if invalid_reason.strip()
                        else ""
                    )
                ),
            },
        ]
        response = client.chat.completions.create(
            model=model,
            temperature=0.1,
            messages=recovery_messages,
        )
    except Exception:  # noqa: BLE001
        return ""

    return (response.choices[0].message.content or "").strip()


def build_tool_runtime_issue_message(
    *,
    selected_names: str,
    tool_records: list[dict[str, Any]],
    had_failed_tools: bool,
) -> str:
    if had_failed_tools:
        return (
            f"{TOOL_NO_FINAL_MARKER}\n"
            "Tool execution encountered recoverable issues and did not converge to a final answer. "
            f"Selected tools: {selected_names}. "
            "This result should not be treated as task completion."
        )
    evidence = tool_evidence_summary(tool_records)
    return (
        f"{TOOL_NO_FINAL_MARKER}\n"
        "Tool-enabled execution completed, but the model did not produce a trustworthy final answer. "
        f"Selected tools: {selected_names}. "
        f"Verified evidence:\n{evidence}\n"
        "This result should be retried, continued by the planner, or handed to another step."
    )


def build_tool_blocked_message(
    *,
    function_name: str,
    tool_result: str,
    tool_meta: dict[str, Any],
) -> str:
    reason = str(tool_meta.get("error") or tool_result or "Unknown tool error").strip()
    skill_name = str(tool_meta.get("skill_name") or "").strip()
    missing_env = tool_meta.get("missing_env_vars") or []
    missing_deps = tool_meta.get("missing_shell_dependencies") or []
    missing_launchers = tool_meta.get("missing_launchers") or []
    auto_provisioned = tool_meta.get("auto_provisioned_shell_dependencies") or []
    auto_provision_errors = tool_meta.get("auto_provision_errors") or []
    attempt_count = int(tool_meta.get("attempt_count") or 1)
    max_attempts = int(tool_meta.get("max_attempts") or 1)
    error_code_val = str(tool_meta.get("error_code") or "").strip() or tool_error_code(reason)
    recoverable = bool(tool_meta.get("recoverable"))

    lines = [
        (
            "TOOL_UNAVAILABLE: This tool call failed and is temporarily unavailable for this run. "
            "Continue without this tool when possible, clearly note the limitation, and do not claim "
            "tool-derived facts you could not verify."
        ),
        f"Tool: {function_name}",
    ]
    if skill_name:
        lines.append(f"Skill: {skill_name}")
    if max_attempts > 1:
        lines.append(f"Attempts: {attempt_count}/{max_attempts}")
    lines.append(f"Reason: {reason}")
    lines.append(f"Error code: {error_code_val}")
    if recoverable:
        lines.append("Recoverable: yes")
        if error_code_val == "FILE_NOT_FOUND":
            lines.append(
                "Suggested next action: if the missing path is an expected deliverable, create it with "
                "fs_make_directory or fs_write_file instead of stopping."
            )
    if missing_launchers:
        lines.append(f"Missing launchers: {', '.join(str(item) for item in missing_launchers)}")
    if missing_deps:
        lines.append(f"Missing shell dependencies: {', '.join(str(item) for item in missing_deps)}")
    if missing_env:
        lines.append(f"Missing environment variables: {', '.join(str(item) for item in missing_env)}")
    if auto_provisioned:
        lines.append(f"Auto-provisioned shell dependencies: {', '.join(str(item) for item in auto_provisioned)}")
    if auto_provision_errors:
        lines.append(f"Auto-provision errors: {'; '.join(str(item) for item in auto_provision_errors)}")
    return "\n".join(lines)
