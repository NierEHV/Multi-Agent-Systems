from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from ..schemas import AgentDefinition
from ..settings_bridge import settings
from . import fs_sandbox, tool_retry


def normalized_builtin_capabilities(agent: AgentDefinition) -> set[str]:
    raw = {
        str(item).strip()
        for item in (getattr(agent, "builtin_capabilities", None) or [])
        if str(item).strip()
    }
    normalized: set[str] = set()
    if raw & {"filesystem", "fs_list", "fs_read", "fs_write"}:
        normalized.add("filesystem")
    return normalized


def get_builtin_tools(agent: AgentDefinition) -> list[dict[str, Any]]:
    return []


def builtin_filesystem_tools(agent: AgentDefinition) -> list[dict[str, Any]]:
    root = fs_sandbox.workspace_root()
    base = {
        "skill_id": "builtin_filesystem",
        "skill_name": "Builtin Filesystem",
        "local_path": str(root),
        "timeout_seconds": 15,
        "input_mode": "builtin",
        "default_output_dir": "",
        "execution_mode": "builtin_fs",
        "command": [],
    }
    capability_map = {
        "filesystem": {
            "fs_list_roots",
            "fs_search_paths",
            "fs_list_directory",
            "fs_read_file",
            "fs_write_file",
            "fs_append_file",
            "fs_make_directory",
            "fs_delete_path",
            "fs_move_path",
        },
    }
    enabled_capabilities = normalized_builtin_capabilities(agent)
    allowed_names = {
        tool_name
        for capability in enabled_capabilities
        for tool_name in capability_map.get(capability, set())
    }

    all_tools = [
        {
            **base,
            "name": "fs_list_roots",
            "description": "List all filesystem roots currently allowed for agent access.",
            "input_schema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            **base,
            "name": "fs_search_paths",
            "description": "Search files or directories by keyword under allowed roots.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Keyword to search."},
                    "path": {"type": "string", "description": "Optional base path under allowed roots."},
                    "path_type": {"type": "string", "enum": ["any", "file", "dir"]},
                    "recursive": {"type": "boolean"},
                    "include_hidden": {"type": "boolean"},
                    "max_results": {"type": "integer", "minimum": 1, "maximum": 200},
                    "max_depth": {"type": "integer", "minimum": 0, "maximum": 20},
                },
                "required": ["query"],
            },
        },
        {
            **base,
            "name": "fs_list_directory",
            "description": "List files and directories under allowed filesystem roots. Prefer an absolute path when the workflow or user has specified a delivery/work directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                    "recursive": {"type": "boolean"},
                    "include_hidden": {"type": "boolean"},
                    "max_entries": {"type": "integer", "minimum": 1, "maximum": 1000},
                },
            },
        },
        {
            **base,
            "name": "fs_read_file",
            "description": "Read a text file under allowed filesystem roots. Prefer an absolute path when the workflow or user has specified a delivery/work directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                    "start_line": {"type": "integer", "minimum": 1},
                    "end_line": {"type": "integer", "minimum": 1},
                    "max_chars": {"type": "integer", "minimum": 500, "maximum": 40000},
                },
                "required": ["path"],
            },
        },
        {
            **base,
            "name": "fs_write_file",
            "description": "Write text content to a file under allowed filesystem roots. Prefer an absolute path when the workflow or user has specified a delivery/work directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                    "content": {"type": "string"},
                    "overwrite": {"type": "boolean"},
                },
                "required": ["path", "content"],
            },
        },
        {
            **base,
            "name": "fs_append_file",
            "description": "Append text content to a file under allowed filesystem roots. Prefer an absolute path when the workflow or user has specified a delivery/work directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
        {
            **base,
            "name": "fs_make_directory",
            "description": "Create a directory under allowed filesystem roots. Prefer an absolute path when the workflow or user has specified a delivery/work directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                },
                "required": ["path"],
            },
        },
        {
            **base,
            "name": "fs_delete_path",
            "description": "Delete a file or directory under allowed filesystem roots. Prefer an absolute path when the workflow or user has specified a delivery/work directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Target path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                    "recursive": {"type": "boolean"},
                },
                "required": ["path"],
            },
        },
        {
            **base,
            "name": "fs_move_path",
            "description": "Move or rename a file or directory under allowed filesystem roots. Prefer absolute paths when the workflow or user has specified a delivery/work directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "source_path": {"type": "string", "description": "Source path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                    "destination_path": {"type": "string", "description": "Destination path. Prefer an absolute path under allowed roots when a delivery/work directory is known; use a relative path only for repository-local work."},
                    "overwrite": {"type": "boolean"},
                },
                "required": ["source_path", "destination_path"],
            },
        },
    ]
    return [tool for tool in all_tools if str(tool.get("name") or "") in allowed_names]


def execute_builtin_filesystem_tool(
    function_name: str,
    args: dict[str, Any],
    tool: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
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
    try:
        if function_name == "fs_list_roots":
            roots = fs_sandbox.allowed_filesystem_roots()
            lines = [f"- {str(root)}" for root in roots]
            tool_meta["ok"] = True
            return "Allowed filesystem roots:\n" + ("\n".join(lines) if lines else "(none)"), tool_meta

        if function_name == "fs_search_paths":
            query = str(args.get("query") or "").strip()
            if not query:
                raise ValueError("query is required.")
            hits = fs_sandbox.search_paths(
                query=query,
                base_path=args.get("path") or ".",
                recursive=fs_sandbox.coerce_bool(args.get("recursive"), default=True),
                include_hidden=fs_sandbox.coerce_bool(args.get("include_hidden"), default=False),
                max_results=fs_sandbox.coerce_int(args.get("max_results"), 40, minimum=1, maximum=200),
                path_type=str(args.get("path_type") or "any"),
                max_depth=fs_sandbox.coerce_int(args.get("max_depth"), 6, minimum=0, maximum=20),
            )
            lines = []
            for item in hits:
                marker = "D" if item.is_dir() else "F"
                lines.append(f"[{marker}] {fs_sandbox.workspace_relative(item)} | abs={str(item.resolve())}")
            body = "\n".join(lines) if lines else "(no matches)"
            tool_meta["ok"] = True
            return f"Search query: {query}\nMatches: {len(hits)}\n{body}", tool_meta

        if function_name == "fs_list_directory":
            raw_path = str(args.get("path") or ".").strip()
            try:
                target = fs_sandbox.resolve_workspace_target(raw_path)
            except ValueError:
                guessed = fs_sandbox.guess_existing_target(raw_path, expect_dir=True)
                if guessed is None:
                    raise
                target = guessed
            if not target.exists() or not target.is_dir():
                guessed = fs_sandbox.guess_existing_target(raw_path, expect_dir=True)
                if guessed is not None:
                    target = guessed
            if not target.exists():
                raise ValueError(f"Path not found: {fs_sandbox.workspace_relative(target)}")
            if not target.is_dir():
                raise ValueError(f"Not a directory: {fs_sandbox.workspace_relative(target)}")

            recursive = fs_sandbox.coerce_bool(args.get("recursive"), default=False)
            include_hidden = fs_sandbox.coerce_bool(args.get("include_hidden"), default=False)
            max_entries = fs_sandbox.coerce_int(args.get("max_entries"), 200, minimum=1, maximum=1000)

            entries: list[Path]
            if recursive:
                entries = sorted(target.rglob("*"), key=lambda item: item.as_posix().lower())
            else:
                entries = sorted(target.iterdir(), key=lambda item: item.as_posix().lower())

            lines: list[str] = []
            total_seen = 0
            for entry in entries:
                if not include_hidden and any(part.startswith(".") for part in entry.parts):
                    continue
                total_seen += 1
                if len(lines) >= max_entries:
                    continue
                label = "D" if entry.is_dir() else "F"
                rel = fs_sandbox.workspace_relative(entry)
                absolute = str(entry.resolve())
                if entry.is_file():
                    try:
                        size = entry.stat().st_size
                    except OSError:
                        size = 0
                    lines.append(f"[{label}] {rel} ({size} bytes) | abs={absolute}")
                else:
                    lines.append(f"[{label}] {rel} | abs={absolute}")

            truncated = total_seen > len(lines)
            root_display = fs_sandbox.workspace_relative(target)
            body = "\n".join(lines) if lines else "(empty)"
            message = (
                f"Directory: {root_display}\n"
                f"Entries shown: {len(lines)}"
                + (f" (truncated from {total_seen})" if truncated else "")
                + f"\n{body}"
            )
            tool_meta["ok"] = True
            return message[:20000], tool_meta

        if function_name == "fs_read_file":
            raw_path = args.get("path")
            target = fs_sandbox.resolve_workspace_target(raw_path)
            if not target.exists():
                guessed = fs_sandbox.guess_existing_target(raw_path, expect_dir=False)
                if guessed is not None:
                    target = guessed
            if not target.exists():
                raise ValueError(f"File not found: {fs_sandbox.workspace_relative(target)}")
            if not target.is_file():
                raise ValueError(f"Not a file: {fs_sandbox.workspace_relative(target)}")

            raw = target.read_bytes()
            if b"\x00" in raw[:4096]:
                raise ValueError("Binary file is not supported by fs_read_file.")
            text = raw.decode("utf-8", errors="replace")
            lines = text.splitlines()
            total_lines = len(lines)

            start_line = fs_sandbox.coerce_int(
                args.get("start_line"),
                1,
                minimum=1,
                maximum=max(total_lines, 1),
            )
            if args.get("end_line") is None:
                end_line = min(total_lines, start_line + 199) if total_lines > 0 else 0
            else:
                end_line = fs_sandbox.coerce_int(
                    args.get("end_line"),
                    start_line,
                    minimum=start_line,
                    maximum=max(total_lines, start_line),
                )

            if total_lines == 0:
                payload = "(empty file)"
                line_scope = "0-0/0"
            else:
                selected = lines[start_line - 1 : end_line]
                numbered = [
                    f"{index} | {value}"
                    for index, value in enumerate(selected, start=start_line)
                ]
                payload = "\n".join(numbered)
                line_scope = f"{start_line}-{end_line}/{total_lines}"

            max_chars = fs_sandbox.coerce_int(
                args.get("max_chars"),
                12000,
                minimum=500,
                maximum=40000,
            )
            truncated = False
            if len(payload) > max_chars:
                payload = payload[:max_chars]
                truncated = True

            message = (
                f"File: {fs_sandbox.workspace_relative(target)}\n"
                f"Lines: {line_scope}\n"
                f"{payload}"
                + ("\n... (truncated)" if truncated else "")
            )
            tool_meta["ok"] = True
            return message, tool_meta

        if function_name == "fs_write_file":
            target = fs_sandbox.resolve_workspace_target(args.get("path"))
            if target.exists() and target.is_dir():
                raise ValueError(f"Cannot write file because target is a directory: {fs_sandbox.workspace_relative(target)}")

            overwrite = fs_sandbox.coerce_bool(args.get("overwrite"), default=True)
            if target.exists() and not overwrite:
                raise ValueError(
                    f"File already exists and overwrite is false: {fs_sandbox.workspace_relative(target)}"
                )

            content = args.get("content", "")
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            rel = fs_sandbox.workspace_relative(target)
            tool_meta["generated_files"] = [rel]
            tool_meta["ok"] = True
            return f"Wrote file: {rel} ({len(content.encode('utf-8'))} bytes).", tool_meta

        if function_name == "fs_append_file":
            target = fs_sandbox.resolve_workspace_target(args.get("path"))
            if target.exists() and target.is_dir():
                raise ValueError(f"Cannot append file because target is a directory: {fs_sandbox.workspace_relative(target)}")

            content = args.get("content", "")
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("a", encoding="utf-8") as handle:
                handle.write(content)
            rel = fs_sandbox.workspace_relative(target)
            tool_meta["generated_files"] = [rel]
            tool_meta["ok"] = True
            return f"Appended file: {rel} ({len(content.encode('utf-8'))} bytes).", tool_meta

        if function_name == "fs_make_directory":
            target = fs_sandbox.resolve_workspace_target(args.get("path"))
            target.mkdir(parents=True, exist_ok=True)
            rel = fs_sandbox.workspace_relative(target)
            tool_meta["generated_files"] = [rel]
            tool_meta["ok"] = True
            return f"Directory ready: {rel}", tool_meta

        if function_name == "fs_delete_path":
            target = fs_sandbox.resolve_workspace_target(args.get("path"))
            if not target.exists():
                raise ValueError(f"Path not found: {fs_sandbox.workspace_relative(target)}")
            recursive = fs_sandbox.coerce_bool(args.get("recursive"), default=False)
            rel = fs_sandbox.workspace_relative(target)
            if target.is_dir():
                if recursive:
                    shutil.rmtree(target)
                else:
                    try:
                        target.rmdir()
                    except OSError as error:
                        raise ValueError(
                            "Directory is not empty. Set recursive=true to delete recursively."
                        ) from error
            else:
                target.unlink()
            tool_meta["ok"] = True
            return f"Deleted: {rel}", tool_meta

        if function_name == "fs_move_path":
            source = fs_sandbox.resolve_workspace_target(args.get("source_path"))
            destination = fs_sandbox.resolve_workspace_target(args.get("destination_path"))
            if not source.exists():
                raise ValueError(f"Source path not found: {fs_sandbox.workspace_relative(source)}")
            if source == destination:
                raise ValueError("Source and destination are the same path.")

            overwrite = fs_sandbox.coerce_bool(args.get("overwrite"), default=False)
            if destination.exists():
                if not overwrite:
                    raise ValueError(
                        f"Destination already exists and overwrite is false: {fs_sandbox.workspace_relative(destination)}"
                    )
                if destination.is_dir():
                    shutil.rmtree(destination)
                else:
                    destination.unlink()
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(destination))
            rel = fs_sandbox.workspace_relative(destination)
            tool_meta["generated_files"] = [rel]
            tool_meta["ok"] = True
            return f"Moved: {fs_sandbox.workspace_relative(source)} -> {rel}", tool_meta

        raise ValueError(f"Unsupported builtin tool: {function_name}")
    except Exception as error:  # noqa: BLE001
        message = str(error).strip() or f"Builtin tool '{function_name}' failed."
        tool_meta["error"] = message
        tool_meta["error_code"] = tool_retry.tool_error_code(message)
        tool_meta["recoverable"] = tool_retry.is_recoverable_tool_error(
            function_name=function_name,
            tool_meta=tool_meta,
        )
        return message[:1200], tool_meta


def execute_builtin_tool(
    function_name: str,
    args: dict[str, Any],
    tool: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    capability = str(tool.get("builtin_capability") or "").strip()
    tool_meta: dict[str, Any] = {
        "ok": False,
        "error": None,
        "generated_files": [],
        "output_dir": None,
        "skill_id": None,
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
        "builtin_capability": capability,
    }

    try:
        if capability == "fs_list":
            target_path = expand_builtin_path(
                str(args.get("path") or args.get("directory") or "").strip()
            )
            include_hidden = bool(args.get("include_hidden"))
            recursive = bool(args.get("recursive"))
            try:
                max_entries = int(args.get("max_entries") or 200)
            except (TypeError, ValueError):
                max_entries = 200
            max_entries = max(1, min(max_entries, 500))

            if not target_path.exists():
                raise FileNotFoundError(f"Path does not exist: {target_path}")
            if not target_path.is_dir():
                raise NotADirectoryError(f"Path is not a directory: {target_path}")

            if recursive:
                iterator = sorted(target_path.rglob("*"))
            else:
                iterator = sorted(target_path.iterdir())

            entries: list[dict[str, Any]] = []
            for item in iterator:
                name = item.name
                if not include_hidden and name.startswith("."):
                    continue
                try:
                    relative = item.relative_to(target_path).as_posix()
                except ValueError:
                    relative = name
                entries.append(
                    {
                        "name": name,
                        "relative_path": relative,
                        "type": "directory" if item.is_dir() else "file",
                        "size": None if item.is_dir() else item.stat().st_size,
                    }
                )
                if len(entries) >= max_entries:
                    break

            tool_meta["ok"] = True
            return json.dumps(
                {
                    "path": str(target_path),
                    "entry_count": len(entries),
                    "recursive": recursive,
                    "entries": entries,
                },
                ensure_ascii=False,
                indent=2,
            ), tool_meta

        if capability == "fs_read":
            target_path = expand_builtin_path(str(args.get("path") or "").strip())
            try:
                max_chars = int(args.get("max_chars") or 12000)
            except (TypeError, ValueError):
                max_chars = 12000
            max_chars = max(200, min(max_chars, 40000))

            if not target_path.exists():
                raise FileNotFoundError(f"File does not exist: {target_path}")
            if not target_path.is_file():
                raise IsADirectoryError(f"Path is not a file: {target_path}")

            content = target_path.read_text(encoding="utf-8", errors="replace")
            truncated = len(content) > max_chars
            tool_meta["ok"] = True
            return json.dumps(
                {
                    "path": str(target_path),
                    "truncated": truncated,
                    "content": content[:max_chars],
                },
                ensure_ascii=False,
                indent=2,
            ), tool_meta

        if capability == "fs_write":
            target_path = expand_builtin_path(str(args.get("path") or "").strip())
            content = str(args.get("content") or "")
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(content, encoding="utf-8")
            tool_meta["ok"] = True
            return json.dumps(
                {
                    "path": str(target_path),
                    "written_chars": len(content),
                },
                ensure_ascii=False,
                indent=2,
            ), tool_meta

        raise ValueError(f"Unsupported builtin capability: {capability}")
    except Exception as error:  # noqa: BLE001
        message = str(error).strip() or f"Builtin tool '{function_name}' failed."
        tool_meta["error"] = message[:1200]
        return f"Tool '{function_name}' failed: {message[:1200]}", tool_meta


def expand_builtin_path(raw_path: str) -> Path:
    value = str(raw_path or "").strip()
    if not value:
        return Path.home()

    lowered = value.lower()
    aliases = {
        "desktop": Path.home() / "Desktop",
        "桌面": Path.home() / "Desktop",
        "downloads": Path.home() / "Downloads",
        "download": Path.home() / "Downloads",
        "下载": Path.home() / "Downloads",
        "~": Path.home(),
    }
    if lowered in aliases:
        return aliases[lowered]

    expanded = Path(value).expanduser()
    if expanded.is_absolute():
        return expanded
    return (Path.cwd() / expanded).resolve()
