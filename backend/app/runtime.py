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
from .core import fs_sandbox, prompts, tool_builtin, tool_mcp, tool_retry, tool_skill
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
        """Resolve a per-agent OpenAI client and model based on model_profile_id.

        If the agent has a model_profile_id referencing one of the global
        model_profiles, create a temporary client with that profile's
        credentials.  Otherwise fall back to the global client and model.
        Returns (client, model_string).
        """
        profile_id = getattr(agent, "model_profile_id", None)
        if profile_id:
            stored = self._store.get_app_settings_payload()
            profiles = stored.get("model_profiles", []) if isinstance(stored, dict) else []
            for profile in profiles:
                if isinstance(profile, dict) and profile.get("id") == profile_id:
                    api_key = str(profile.get("api_key") or "").strip() or settings.OPENAI_API_KEY
                    base_url = str(profile.get("base_url") or "").strip() or settings.OPENAI_BASE_URL
                    model = str(profile.get("model") or "").strip() or settings.OPENAI_MODEL
                    if api_key:
                        return OpenAI(api_key=api_key, base_url=base_url), model
                    break
        return self.client, agent.model or settings.OPENAI_MODEL

    def route(self, user_input: str, agents: Iterable[AgentDefinition]) -> tuple[str, str]:
        agent_list = list(agents)
        if not agent_list:
            raise ValueError("router_specialists workflow 至少需要一个 specialist agent。")

        if not self.api_configured or self.client is None:
            return self._fallback_route(user_input, agent_list)

        catalog = "\n".join(
            f"- id={agent.id}; name={agent.name}; description={agent.description}"
            for agent in agent_list
        )
        prompt = (
            "你是 workflow router。请从下面的 specialist agent 中选出最适合处理用户请求的一个。\n"
            "只返回一行，格式必须是：agent_id|reason\n"
            f"可选 agent:\n{catalog}\n"
            f"用户请求：{user_input}"
        )
        response = self.client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        content = (response.choices[0].message.content or "").strip()
        parts = content.split("|", 1)
        agent_id = parts[0].strip()
        reason = parts[1].strip() if len(parts) > 1 else "模型未返回解释，使用默认解释。"

        selected = next((agent for agent in agent_list if agent.id == agent_id), None)
        if selected is None:
            return self._fallback_route(user_input, agent_list)
        return selected.id, reason

    def plan_tasks(
        self,
        user_input: str,
        max_tasks: int = 4,
        force_multi: bool = False,
        agents: Iterable[AgentDefinition] | None = None,
    ) -> tuple[list[str], str]:
        if not self.api_configured or self.client is None:
            return self._fallback_plan_tasks(user_input, max_tasks=max_tasks), "rule"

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
            response = self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                temperature=0,
                messages=[{"role": "user", "content": prompt}],
            )
            content = (response.choices[0].message.content or "").strip()
            tasks = self._parse_task_list(content, max_tasks=max_tasks)
            if tasks:
                return tasks, "llm"
        except Exception:  # noqa: BLE001
            pass
        return self._fallback_plan_tasks(user_input, max_tasks=max_tasks), "rule"

    def supervisor_review_decision(
        self,
        *,
        user_input: str,
        reports: list[str],
        cycle: int,
        max_cycles: int,
    ) -> tuple[bool, str, str]:
        if cycle >= max_cycles:
            return False, "", "Reached max cycle limit."

        if not self.api_configured or self.client is None:
            return self._fallback_supervisor_review_decision(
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
            response = self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                temperature=0,
                messages=[{"role": "user", "content": prompt}],
            )
            content = (response.choices[0].message.content or "").strip()
            parsed = self._parse_supervisor_decision(content)
            if parsed is not None:
                should_continue, next_focus_task, reason = parsed
                if should_continue and not next_focus_task.strip():
                    next_focus_task = "Refine missing constraints, risks, and acceptance criteria."
                return should_continue, next_focus_task, reason or "Supervisor decision from model."
        except Exception as error:  # noqa: BLE001
            fallback_continue, fallback_focus, fallback_reason = self._fallback_supervisor_review_decision(
                user_input=user_input,
                reports=reports,
                cycle=cycle,
                max_cycles=max_cycles,
            )
            return fallback_continue, fallback_focus, f"{fallback_reason} (fallback due to: {error})"

        return self._fallback_supervisor_review_decision(
            user_input=user_input,
            reports=reports,
            cycle=cycle,
            max_cycles=max_cycles,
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
        system_prompt = self._compose_system_prompt(agent)
        enabled_skills = self._store.get_skills_by_ids(agent.skill_ids)
        executable_tools = self._get_executable_skills(enabled_skills)

        # Start MCP clients
        mcp_clients: list[MCPStdioClient] = []
        mcp_server_ids = list(agent.mcp_server_ids or [])
        if mcp_server_ids:
            mcp_servers = self._store.get_mcp_servers_by_ids(mcp_server_ids)
            for mcp_server in mcp_servers:
                try:
                    client = MCPStdioClient(
                        name=mcp_server.name,
                        command=mcp_server.config.command,
                        args=mcp_server.config.args,
                        env=mcp_server.config.env,
                    )
                    client.start()
                    mcp_clients.append(client)
                    for mcp_tool in client.tools:
                        mcp_tool_name = str(mcp_tool.get("name", "") or "").strip()
                        if not mcp_tool_name:
                            continue
                        safe_name = f"mcp_{mcp_server.id[:8]}_{mcp_tool_name}"[:48]
                        executable_tools.append({
                            "tool_kind": "mcp",
                            "mcp_server_id": mcp_server.id,
                            "mcp_server_name": mcp_server.name,
                            "mcp_client": client,
                            "mcp_tool_name": mcp_tool_name,
                            "name": safe_name,
                            "description": str(mcp_tool.get("description", "") or "").strip(),
                            "input_schema": mcp_tool.get("inputSchema", {"type": "object", "properties": {}}),
                        })
                except Exception as exc:
                    logger.warning("Failed to start MCP server '%s': %s", mcp_server.name, exc)

        agent_client, agent_model = self._resolve_agent_client(agent)
        if agent_client is None:
            return self._fallback_agent_response(agent, user_input, system_prompt)
        try:
            return self._run_agent_with_tools(
                agent=agent,
                user_input=user_input,
                system_prompt=system_prompt,
                executable_tools=executable_tools,
                history=history,
                trace_hook=trace_hook,
                final_response_instruction=final_response_instruction,
                response_contract=response_contract,
                _client=agent_client,
                _model=agent_model,
            )
        finally:
            for client in mcp_clients:
                try:
                    client.stop()
                except Exception as exc:
                    logger.warning("Error stopping MCP client '%s': %s", client.name, exc)

    def _normalized_builtin_capabilities(self, agent: AgentDefinition) -> set[str]:
        return tool_builtin.normalized_builtin_capabilities(agent)

    def finalize(self, user_input: str, agent: AgentDefinition, specialist_answer: str) -> str:
        if self._is_tool_blocked_response(specialist_answer):
            return self._format_tool_runtime_issue(specialist_answer, agent)
        if not self.api_configured or self.client is None:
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
        response = self.client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            temperature=0.2,
            messages=[{"role": "user", "content": prompt}],
        )
        return (response.choices[0].message.content or "").strip()

    def _is_tool_blocked_response(self, text: str) -> bool:
        normalized = str(text or "")
        return (
            self._TOOL_BLOCKED_MARKER in normalized
            or self._TOOL_NO_FINAL_MARKER in normalized
            or "response generation is blocked to avoid fabricated output" in normalized
        )

    def _format_tool_runtime_issue(self, text: str, agent: AgentDefinition) -> str:
        normalized = str(text or "").strip()
        if self._TOOL_NO_FINAL_MARKER in normalized or "did not produce a final answer" in normalized:
            return (
                f"{agent.name} 已完成工具调用，但执行器没有收敛出最终答案。"
                "这不是工具本身失败，而是工具后的总结阶段没有正常完成。"
                "本轮结果不应视为任务完成，应该继续调度、重试，或让其他节点接管。"
            )
        return normalized.replace(self._TOOL_BLOCKED_MARKER, "").strip()

    def _fallback_route(
        self,
        user_input: str,
        agents: list[AgentDefinition],
    ) -> tuple[str, str]:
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
        _client: OpenAI | None = None,
        _model: str | None = None,
    ) -> str:
        client = _client or self.client
        model = _model or agent.model or settings.OPENAI_MODEL
        if client is None:
            return self._fallback_agent_response(agent, user_input, system_prompt)

        builtin_tools = self._builtin_filesystem_tools(agent)
        available_tools = [*executable_tools, *builtin_tools]
        filtered_skills = available_tools
        successful_tool_records: list[dict[str, Any]] = []
        had_failed_tools = False

        if self._looks_like_filesystem_intent(user_input) and not filtered_skills:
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
                        self._answer_conflicts_with_tool_evidence(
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
                tool_result, tool_meta = self._execute_tool(function_name, args, tool_registry)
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
                    blocked_message = self._build_tool_blocked_message(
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
                    if not self._is_recoverable_tool_error(function_name=function_name, tool_meta=tool_meta):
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

        recovered_answer = self._force_final_tool_answer(
            agent=agent,
            messages=messages,
            tool_records=successful_tool_records,
            invalid_reason=(
                self._answer_conflicts_with_tool_evidence(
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
                self._answer_conflicts_with_tool_evidence(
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
            issue_message = self._build_tool_runtime_issue_message(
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
        issue_message = self._build_tool_runtime_issue_message(
            selected_names=selected_names,
            tool_records=successful_tool_records,
            had_failed_tools=had_failed_tools,
        )
        return issue_message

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
        return (
            f"[演示模式] {agent.name} 正在处理用户请求。\n"
            f"角色说明：{agent.description}\n"
            f"有效系统提示词（含 skills 注入）：\n{system_prompt}\n"
            f"用户请求：{user_input}\n"
            "这里是一个占位回复；配置 OPENAI_API_KEY 后会切换成真实模型输出。"
        )

    def _parse_task_list(self, content: str, max_tasks: int) -> list[str]:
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

    def _fallback_plan_tasks(self, user_input: str, max_tasks: int = 4) -> list[str]:
        normalized = user_input
        normalized = normalized.replace("\uff0c", ",").replace("\u3001", ",")
        normalized = normalized.replace("\uff1b", ";").replace("\u3002", ";")
        normalized = re.sub(
            r"(\u7136\u540e|\u63a5\u7740|\u6700\u540e|\u5e76\u4e14|\u540c\u65f6|\u53e6\u5916)",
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

    def _parse_supervisor_decision(self, content: str) -> tuple[bool, str, str] | None:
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

    def _fallback_supervisor_review_decision(
        self,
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


llm_gateway = LLMGateway()


# Simple LLM call function - used by workflows with self-contained prompts
def call_llm(
    prompt: str,
    temperature: float = 0,
    model: str | None = None,
) -> str:
    """Simple LLM call for workflows with self-contained prompts."""
    gateway = llm_gateway
    if not gateway.api_configured or gateway.client is None:
        raise RuntimeError("OpenAI API not configured")

    response = gateway.client.chat.completions.create(
        model=model or settings.OPENAI_MODEL,
        temperature=temperature,
        messages=[{"role": "user", "content": prompt}],
    )
    return (response.choices[0].message.content or "").strip()
