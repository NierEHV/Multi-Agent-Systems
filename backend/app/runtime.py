from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import shlex
import hashlib
import platform
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.request import urlopen

from dotenv import dotenv_values
from openai import OpenAI

from .mcp_client import MCPStdioClient
from .schemas import AgentDefinition
from .core import fs_sandbox, llm_ops, prompts, tool_builtin, tool_mcp, tool_retry, tool_skill
from .settings_bridge import settings


ToolTraceHook = Callable[[dict[str, Any]], None]


class LLMGateway:
    _TOOL_BLOCKED_MARKER = "TOOL_EXECUTION_BLOCKED"
    _TOOL_NO_FINAL_MARKER = "TOOL_EXECUTION_NO_FINAL_ANSWER"
    _INTENT_KEYWORDS = prompts.INTENT_KEYWORDS
    _ENV_IGNORE = prompts.ENV_IGNORE
    _EN_STOPWORDS = prompts.EN_STOPWORDS
    _ZH_STOPWORDS = prompts.ZH_STOPWORDS
    def __init__(self, store=None) -> None:
        if store is not None:
            self._store = store
        else:
            from .store import store as _store

            self._store = _store
        self._prepared_node_dirs: set[str] = set()
        self._prepared_python_dirs: set[str] = set()
        self._tool_env_cache: dict[str, list[str]] = {}
        self._shell_deps_cache: dict[str, list[str]] = {}
        self._runtime_root = Path(settings.APP_HOME).resolve() / ".runtime"
        self._runtime_root.mkdir(parents=True, exist_ok=True)
        bundled_runtime_root = str(getattr(settings, "BUNDLED_RUNTIME_ROOT", "") or "").strip()
        self._bundled_runtime_root = Path(bundled_runtime_root).resolve() if bundled_runtime_root else None
        tool_skill.set_bundled_runtime_root(self._bundled_runtime_root)
        self.client = None
        self.api_configured = False
        self.refresh_client()

    def refresh_client(self) -> None:
        self.api_configured = bool(settings.OPENAI_API_KEY)
        self.client = (
            OpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
            )
            if self.api_configured
            else None
        )

    def _resolve_agent_client(self, agent: AgentDefinition) -> tuple[OpenAI | None, str | None]:
        return llm_ops._resolve_agent_client(
            agent, store=self._store, client=self.client, model=settings.OPENAI_MODEL
        )

    def route(self, user_input: str, agents: Iterable[AgentDefinition]) -> tuple[str, str]:
        return llm_ops.route(
            user_input, list(agents),
            client=self.client,
            api_configured=self.api_configured,
            model=settings.OPENAI_MODEL,
            _fallback_route=self._fallback_route,
        )

    def plan_tasks(
        self,
        user_input: str,
        max_tasks: int = 4,
        force_multi: bool = False,
        agents: Iterable[AgentDefinition] | None = None,
    ) -> tuple[list[str], str]:
        return llm_ops.plan_tasks(
            user_input, max_tasks, force_multi, list(agents) if agents else None,
            client=self.client,
            api_configured=self.api_configured,
            model=settings.OPENAI_MODEL,
            _fallback_plan_tasks=self._fallback_plan_tasks,
            _parse_task_list=self._parse_task_list,
        )

    def supervisor_review_decision(
        self,
        *,
        user_input: str,
        reports: list[str],
        cycle: int,
        max_cycles: int,
    ) -> tuple[bool, str, str]:
        return llm_ops.supervisor_review_decision(
            user_input=user_input,
            reports=reports,
            cycle=cycle,
            max_cycles=max_cycles,
            client=self.client,
            api_configured=self.api_configured,
            model=settings.OPENAI_MODEL,
            _fallback_supervisor_review_decision=self._fallback_supervisor_review_decision,
            _parse_supervisor_decision=self._parse_supervisor_decision,
        )

    def run_agent(
        self,
        agent: AgentDefinition,
        user_input: str,
        history: list[dict[str, str]] | None = None,
        trace_hook: ToolTraceHook | None = None,
        final_response_instruction: str | None = None,
        response_contract: str = "freeform",
    ) -> str:
        return llm_ops.run_agent(
            agent, user_input,
            store=self._store,
            client=self.client,
            api_configured=self.api_configured,
            model=settings.OPENAI_MODEL,
            _resolve_agent_client=self._resolve_agent_client,
            _compose_system_prompt=self._compose_system_prompt,
            _get_executable_skills=self._get_executable_skills,
            _run_agent_with_tools=self._run_agent_with_tools,
            _fallback_agent_response=self._fallback_agent_response,
            history=history,
            trace_hook=trace_hook,
            final_response_instruction=final_response_instruction,
            response_contract=response_contract,
        )

    def _normalized_builtin_capabilities(self, agent: AgentDefinition) -> set[str]:
        return tool_builtin.normalized_builtin_capabilities(agent)

    def finalize(self, user_input: str, agent: AgentDefinition, specialist_answer: str) -> str:
        return llm_ops.finalize(
            user_input, agent, specialist_answer,
            client=self.client,
            api_configured=self.api_configured,
            model=settings.OPENAI_MODEL,
            _is_tool_blocked_response=self._is_tool_blocked_response,
            _format_tool_runtime_issue=self._format_tool_runtime_issue,
            no_final_marker=self._TOOL_NO_FINAL_MARKER,
            blocked_marker=self._TOOL_BLOCKED_MARKER,
        )

    def _is_tool_blocked_response(self, text: str) -> bool:
        return llm_ops._is_tool_blocked_response(
            text, self._TOOL_BLOCKED_MARKER, self._TOOL_NO_FINAL_MARKER
        )

    def _format_tool_runtime_issue(self, text: str, agent: AgentDefinition) -> str:
        return llm_ops._format_tool_runtime_issue(
            text, agent.name, self._TOOL_NO_FINAL_MARKER, self._TOOL_BLOCKED_MARKER
        )

    def _fallback_route(
        self,
        user_input: str,
        agents: list[AgentDefinition],
    ) -> tuple[str, str]:
        return llm_ops._fallback_route(user_input, agents)

    def _compose_system_prompt(self, agent: AgentDefinition) -> str:
        return prompts.compose_system_prompt(self, agent)

    def _get_executable_skills(self, skills: list[Any]) -> list[dict[str, Any]]:
        return tool_skill.get_executable_skills(skills)

    def _workspace_root(self) -> Path:
        return fs_sandbox.workspace_root()

    def _desktop_candidates(self) -> list[Path]:
        return fs_sandbox.desktop_candidates()
    def _known_folder_candidates(self, canonical: str) -> list[Path]:
        return fs_sandbox.known_folder_candidates(canonical)
    def _allowed_filesystem_roots(self) -> list[Path]:
        return fs_sandbox.allowed_filesystem_roots()
    def _is_in_allowed_roots(self, target: Path) -> bool:
        return fs_sandbox.is_in_allowed_roots(target)
    def _resolve_special_path_alias(self, raw_path: str) -> Path | None:
        return fs_sandbox.resolve_special_path_alias(raw_path)
    def _root_label_aliases(self, root: Path) -> set[str]:
        return fs_sandbox.root_label_aliases(root)
    def _resolve_root_label_target(self, raw_path: str) -> Path | None:
        return fs_sandbox.resolve_root_label_target(raw_path)
    def _workspace_relative(self, target: Path) -> str:
        return fs_sandbox.workspace_relative(target)
    def _resolve_workspace_target(self, raw_path: Any) -> Path:
        return fs_sandbox.resolve_workspace_target(raw_path)
    def _known_folder_query_aliases(self, text: str) -> list[str]:
        return fs_sandbox.known_folder_query_aliases(text)
    def _extract_path_query_terms(self, text: str) -> list[str]:
        return fs_sandbox.extract_path_query_terms(text)
    def _search_paths(
        self,
        *,
        query: str,
        base_path: Any = ".",
        recursive: bool = True,
        include_hidden: bool = False,
        max_results: int = 40,
        path_type: str = "any",
        max_depth: int = 6,
    ) -> list[Path]:
        return fs_sandbox.search_paths(
            query=query,
            base_path=base_path,
            recursive=recursive,
            include_hidden=include_hidden,
            max_results=max_results,
            path_type=path_type,
            max_depth=max_depth,
        )
    def _guess_existing_target(self, raw_path: Any, *, expect_dir: bool | None = None) -> Path | None:
        return fs_sandbox.guess_existing_target(raw_path, expect_dir=expect_dir)
    def _coerce_bool(self, value: Any, default: bool = False) -> bool:
        return fs_sandbox.coerce_bool(value, default)
    def _coerce_int(
        self,
        value: Any,
        default: int,
        *,
        minimum: int | None = None,
        maximum: int | None = None,
    ) -> int:
        return fs_sandbox.coerce_int(value, default, minimum=minimum, maximum=maximum)
    def _builtin_filesystem_tools(self, agent: AgentDefinition) -> list[dict[str, Any]]:
        return tool_builtin.builtin_filesystem_tools(agent)

    def _execute_builtin_filesystem_tool(
        self,
        function_name: str,
        args: dict[str, Any],
        tool: dict[str, Any],
    ) -> tuple[str, dict[str, Any]]:
        return tool_builtin.execute_builtin_filesystem_tool(function_name, args, tool)

    def _get_builtin_tools(self, agent: AgentDefinition) -> list[dict[str, Any]]:
        return tool_builtin.get_builtin_tools(agent)

    def build_skill_preflight(self, skill: Any) -> dict[str, Any]:
        return tool_skill.build_skill_preflight(
            skill,
            runtime_root=self._runtime_root,
            bundled_runtime_root=self._bundled_runtime_root,
            tool_env_cache=self._tool_env_cache,
            shell_deps_cache=self._shell_deps_cache,
        )

    def _skill_runtime_slug(self, tool_dir: Path) -> str:
        return tool_skill.skill_runtime_slug(tool_dir)

    def _first_non_empty_env_value(self, env_map: dict[str, str], keys: tuple[str, ...]) -> str:
        return tool_skill.first_non_empty_env_value(env_map, keys)

    def _set_env_if_missing(self, env_map: dict[str, str], key: str, value: str) -> None:
        return tool_skill.set_env_if_missing(env_map, key, value)

    def _apply_llm_env_aliases(self, env_map: dict[str, str]) -> dict[str, str]:
        return tool_skill.apply_llm_env_aliases(env_map)

    def _default_runtime_env(self) -> dict[str, str]:
        return tool_skill.default_runtime_env()

    def _python_exec_for_venv(self, venv_dir: Path) -> str:
        return tool_skill.python_exec_for_venv(venv_dir)

    def _prepare_python_runtime(
        self,
        *,
        tool_dir: Path,
        runtime_env: dict[str, str],
    ) -> tuple[str | None, str | None]:
        prepared_python, error, updated_dirs = tool_skill.prepare_python_runtime(
            tool_dir=tool_dir,
            runtime_env=runtime_env,
            prepared_python_dirs=self._prepared_python_dirs,
            runtime_root=self._runtime_root,
        )
        self._prepared_python_dirs = updated_dirs
        return prepared_python, error

    def _build_runtime_env(
        self,
        *,
        tool_dir: Path,
    ) -> dict[str, str]:
        return tool_skill.build_runtime_env(tool_dir=tool_dir, runtime_root=self._runtime_root)

    def _can_auto_provision_shell_dependency(self, dep: str) -> bool:
        return tool_skill.can_auto_provision_shell_dependency(dep)

    def _download_file(self, url: str, target: Path) -> str | None:
        return tool_skill.download_file(url, target)

    def _ensure_jq_binary(self, runtime_env: dict[str, str]) -> tuple[bool, str | None]:
        return tool_skill.ensure_jq_binary(runtime_env, self._runtime_root)

    def _ensure_base64_utility(self, runtime_env: dict[str, str]) -> tuple[bool, str | None]:
        return tool_skill.ensure_base64_utility(runtime_env, self._runtime_root)

    def _auto_provision_shell_dependencies(
        self,
        missing_deps: list[str],
        *,
        runtime_env: dict[str, str],
    ) -> tuple[list[str], list[str], list[str]]:
        return tool_skill.auto_provision_shell_dependencies(
            missing_deps,
            runtime_env=runtime_env,
            runtime_root=self._runtime_root,
        )

    def _is_python_launcher(self, token: str) -> bool:
        return tool_skill.is_python_launcher(token)

    def _is_node_launcher(self, token: str) -> bool:
        return tool_skill.is_node_launcher(token)

    def _bundled_node_root(self) -> Path | None:
        return tool_skill.bundled_node_root()

    def _bundled_node_bin_dir(self) -> Path | None:
        return tool_skill.bundled_node_bin_dir()

    def _bundled_node_binary(self) -> str | None:
        return tool_skill.bundled_node_binary()

    def _bundled_npm_cli(self) -> str | None:
        return tool_skill.bundled_npm_cli()

    def _missing_launcher_message(self, launchers: list[str]) -> str:
        return tool_skill.missing_launcher_message(launchers)

    def _resolve_shell_launcher(self) -> str | None:
        return tool_skill.resolve_shell_launcher()

    def _resolve_runtime_command(self, command: list[str]) -> list[str]:
        return tool_skill.resolve_runtime_command(command)

    def _missing_command_launchers(self, command: list[str]) -> list[str]:
        return tool_skill.missing_command_launchers(command)

    def _is_command_runnable(self, local_dir: Path, command: list[str]) -> bool:
        return tool_skill.is_command_runnable(local_dir, command)

    def _inline_shell_script(
        self,
        local_dir: Path,
        command: list[str],
    ) -> tuple[list[str], str | None]:
        return tool_skill.inline_shell_script(local_dir, command)

    def _resolve_tool_script_path(self, tool_dir: Path, command: list[str]) -> Path | None:
        return tool_skill.resolve_tool_script_path(tool_dir, command)

    def _extract_env_vars_from_text(self, text: str) -> set[str]:
        return tool_skill.extract_env_vars_from_text(text)

    def _detect_required_env_vars(self, tool: dict[str, Any], command: list[str]) -> list[str]:
        return tool_skill.detect_required_env_vars(tool, command, tool_env_cache=self._tool_env_cache)

    def _missing_required_env_vars(
        self,
        tool: dict[str, Any],
        command: list[str],
        *,
        env_map: dict[str, str] | None = None,
    ) -> list[str]:
        return tool_skill.missing_required_env_vars(tool, command, env_map=env_map)

    def _extract_shell_dependencies(self, script_text: str) -> list[str]:
        return tool_skill.extract_shell_dependencies(script_text)

    def _detect_shell_dependencies(self, tool: dict[str, Any], command: list[str]) -> list[str]:
        return tool_skill.detect_shell_dependencies(tool, command, shell_deps_cache=self._shell_deps_cache)

    def _missing_shell_dependencies(
        self,
        tool: dict[str, Any],
        command: list[str],
        *,
        env_map: dict[str, str] | None = None,
    ) -> list[str]:
        return tool_skill.missing_shell_dependencies(tool, command, env_map=env_map)

    def _extract_query_tokens(self, text: str) -> set[str]:
        return prompts.extract_query_tokens(text)

    def _looks_like_filesystem_intent(self, text: str) -> bool:
        return prompts.looks_like_filesystem_intent(text)

    def _build_argv_command(
        self,
        *,
        command: list[str],
        args: dict[str, Any],
        tool: dict[str, Any],
    ) -> list[str]:
        return tool_skill.build_argv_command(command=command, args=args, tool=tool)

    def _build_argv_json_command(
        self,
        *,
        command: list[str],
        args: dict[str, Any],
    ) -> list[str]:
        return tool_skill.build_argv_json_command(command=command, args=args)

    def _extract_structured_tool_error(self, text: str) -> str | None:
        return tool_retry.extract_structured_tool_error(text=text)
    def _is_transient_tool_error(self, message: str) -> bool:
        return tool_retry.is_transient_tool_error(message=message)
    def _tool_retry_limit(self, tool: dict[str, Any]) -> int:
        return tool_retry.tool_retry_limit(tool=tool)
    def _tool_retry_backoff_seconds(self) -> float:
        return tool_retry.tool_retry_backoff_seconds()
    def _resolve_npm_command(self) -> list[str] | None:
        return tool_skill.resolve_npm_command()

    def _prepare_node_runtime(self, tool_dir: Path, *, runtime_env: dict[str, str] | None = None) -> str | None:
        cache_key = str(tool_dir.resolve())
        if cache_key in self._prepared_node_dirs:
            return None

        error = tool_skill.prepare_node_runtime(tool_dir, runtime_env=runtime_env)
        if error:
            return error

        self._prepared_node_dirs.add(cache_key)
        return None

    def _run_agent_with_tools(
        self,
        agent: AgentDefinition,
        user_input: str,
        system_prompt: str,
        executable_tools: list[dict[str, Any]],
        history: list[dict[str, str]] | None = None,
        trace_hook: ToolTraceHook | None = None,
        final_response_instruction: str | None = None,
        response_contract: str = "freeform",
        client: OpenAI | None = None,
        model: str | None = None,
    ) -> str:
        return llm_ops._run_agent_with_tools(
            agent=agent,
            user_input=user_input,
            system_prompt=system_prompt,
            executable_tools=executable_tools,
            client=client,
            model=model,
            _builtin_filesystem_tools=self._builtin_filesystem_tools,
            _looks_like_filesystem_intent=self._looks_like_filesystem_intent,
            _execute_tool=self._execute_tool,
            _build_tool_blocked_message=self._build_tool_blocked_message,
            _is_recoverable_tool_error=self._is_recoverable_tool_error,
            _force_final_tool_answer=self._force_final_tool_answer,
            _build_tool_runtime_issue_message=self._build_tool_runtime_issue_message,
            _answer_conflicts_with_tool_evidence=self._answer_conflicts_with_tool_evidence,
            _is_tool_blocked_response=self._is_tool_blocked_response,
            no_final_marker=self._TOOL_NO_FINAL_MARKER,
            blocked_marker=self._TOOL_BLOCKED_MARKER,
            history=history,
            trace_hook=trace_hook,
            final_response_instruction=final_response_instruction,
            response_contract=response_contract,
        )

    def _force_final_tool_answer(
        self,
        *,
        agent: AgentDefinition,
        messages: list[dict[str, Any]],
        tool_records: list[dict[str, Any]] | None = None,
        invalid_reason: str = "",
        final_response_instruction: str | None = None,
    ) -> str:
        return tool_retry.force_final_tool_answer(
            self.client,
            agent,
            messages,
            tool_records=tool_records,
            invalid_reason=invalid_reason,
            final_response_instruction=final_response_instruction,
            model=settings.OPENAI_MODEL,
        )

    def _build_tool_runtime_issue_message(
        self,
        *,
        selected_names: str,
        tool_records: list[dict[str, Any]],
        had_failed_tools: bool,
    ) -> str:
        return tool_retry.build_tool_runtime_issue_message(
            selected_names=selected_names,
            tool_records=tool_records,
            had_failed_tools=had_failed_tools,
        )
    def _tool_evidence_summary(self, tool_records: list[dict[str, Any]]) -> str:
        return tool_retry.tool_evidence_summary(tool_records=tool_records)
    def _tool_evidence_flags(self, tool_records: list[dict[str, Any]]) -> dict[str, bool]:
        return tool_retry.tool_evidence_flags(tool_records=tool_records)
    def _answer_conflicts_with_tool_evidence(
        self,
        content: str,
        *,
        tool_records: list[dict[str, Any]],
        had_failed_tools: bool,
    ) -> str:
        return tool_retry.answer_conflicts_with_tool_evidence(
            content,
            tool_records=tool_records,
            had_failed_tools=had_failed_tools,
        )

    def _tool_error_code(self, message: str) -> str:
        return tool_retry.tool_error_code(message=message)

    def _is_recoverable_tool_error(
        self,
        *,
        function_name: str,
        tool_meta: dict[str, Any],
    ) -> bool:
        return tool_retry.is_recoverable_tool_error(function_name=function_name, tool_meta=tool_meta)
    def _expand_builtin_path(self, raw_path: str) -> Path:
        return tool_builtin.expand_builtin_path(raw_path)

    def _execute_builtin_tool(
        self,
        function_name: str,
        args: dict[str, Any],
        tool: dict[str, Any],
    ) -> tuple[str, dict[str, Any]]:
        return tool_builtin.execute_builtin_tool(function_name, args, tool)

    def _execute_mcp_tool(
        self,
        function_name: str,
        args: dict[str, Any],
        tool: dict[str, Any],
    ) -> tuple[str, dict[str, Any]]:
        return tool_mcp.execute_mcp_tool(function_name, args, tool)

    def _build_tool_blocked_message(
        self,
        *,
        function_name: str,
        tool_result: str,
        tool_meta: dict[str, Any],
    ) -> str:
        return tool_retry.build_tool_blocked_message(
            function_name=function_name,
            tool_result=tool_result,
            tool_meta=tool_meta,
        )

    def _execute_local_skill_tool(
        self,
        function_name: str,
        args: dict[str, Any],
        tool_registry: dict[str, dict[str, Any]],
    ) -> tuple[str, dict[str, Any]]:
        result, tool_meta, updated_node_dirs, updated_python_dirs = tool_skill.execute_local_skill_tool(
            function_name,
            args,
            tool_registry,
            prepared_node_dirs=self._prepared_node_dirs,
            prepared_python_dirs=self._prepared_python_dirs,
            runtime_root=self._runtime_root,
            _execute_mcp_tool=self._execute_mcp_tool,
        )
        self._prepared_node_dirs = updated_node_dirs
        self._prepared_python_dirs = updated_python_dirs
        return result, tool_meta

    def _execute_tool(
        self,
        function_name: str,
        args: dict[str, Any],
        tool_registry: dict[str, dict[str, Any]],
    ) -> tuple[str, dict[str, Any]]:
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
        if str(tool.get("tool_kind") or "skill") == "builtin":
            return self._execute_builtin_tool(function_name, args, tool)
        if str(tool.get("tool_kind") or "") == "mcp":
            return self._execute_mcp_tool(function_name, args, tool)
        return self._execute_local_skill_tool(function_name, args, tool_registry)

    def _fallback_agent_response(
        self,
        agent: AgentDefinition,
        user_input: str,
        system_prompt: str,
    ) -> str:
        return llm_ops._fallback_agent_response(agent, user_input, system_prompt)

    def _parse_task_list(self, content: str, max_tasks: int) -> list[str]:
        return llm_ops._parse_task_list(content, max_tasks)

    def _fallback_plan_tasks(self, user_input: str, max_tasks: int = 4) -> list[str]:
        return llm_ops._fallback_plan_tasks(user_input, max_tasks=max_tasks)

    def _parse_supervisor_decision(self, content: str) -> tuple[bool, str, str] | None:
        return llm_ops._parse_supervisor_decision(content)

    def _fallback_supervisor_review_decision(
        self,
        *,
        user_input: str,
        reports: list[str],
        cycle: int,
        max_cycles: int,
    ) -> tuple[bool, str, str]:
        return llm_ops._fallback_supervisor_review_decision(
            user_input=user_input,
            reports=reports,
            cycle=cycle,
            max_cycles=max_cycles,
        )


llm_gateway = LLMGateway()


# Simple LLM call function - used by workflows with self-contained prompts
def call_llm(
    prompt: str,
    temperature: float = 0,
    model: str | None = None,
) -> str:
    """Simple LLM call for workflows with self-contained prompts."""
    return llm_ops.call_llm(
        prompt, temperature=temperature,
        model=model or settings.OPENAI_MODEL,
        client=llm_gateway.client,
        api_configured=llm_gateway.api_configured,
    )
