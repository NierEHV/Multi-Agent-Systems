from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from app.core.tool_skill import (
    can_auto_provision_shell_dependency,
    extract_env_vars_from_text,
    extract_shell_dependencies,
    first_non_empty_env_value,
    is_node_launcher,
    is_python_launcher,
    missing_command_launchers,
    missing_launcher_message,
    python_exec_for_venv,
    resolve_runtime_command,
    set_env_if_missing,
    skill_runtime_slug,
)


# --- is_python_launcher ---------------------------------------------------

def test_is_python_launcher_python():
    assert is_python_launcher("python") is True


def test_is_python_launcher_python3():
    assert is_python_launcher("python3") is True


def test_is_python_launcher_py():
    assert is_python_launcher("py") is True


def test_is_python_launcher_windows_exe():
    assert is_python_launcher("python.exe") is True


def test_is_python_launcher_absolute_path():
    assert is_python_launcher("/usr/bin/python3") is True


def test_is_python_launcher_not_python():
    assert is_python_launcher("node") is False
    assert is_python_launcher("bash") is False
    assert is_python_launcher("") is False


# --- is_node_launcher -----------------------------------------------------

def test_is_node_launcher_node():
    assert is_node_launcher("node") is True


def test_is_node_launcher_windows_exe():
    assert is_node_launcher("node.exe") is True


def test_is_node_launcher_absolute_path():
    assert is_node_launcher("/usr/local/bin/node") is True


def test_is_node_launcher_not_node():
    assert is_node_launcher("python") is False
    assert is_node_launcher("npm") is False


# --- first_non_empty_env_value --------------------------------------------

def test_first_non_empty_env_value_first_match():
    env = {"A": "1", "B": "2"}
    assert first_non_empty_env_value(env, ("A", "B")) == "1"


def test_first_non_empty_env_value_second_match():
    env = {"A": "", "B": "2"}
    assert first_non_empty_env_value(env, ("A", "B")) == "2"


def test_first_non_empty_env_value_no_match():
    env = {"A": "", "B": ""}
    assert first_non_empty_env_value(env, ("A", "B")) == ""


def test_first_non_empty_env_value_missing_key():
    env = {}
    assert first_non_empty_env_value(env, ("X", "Y")) == ""


# --- set_env_if_missing ---------------------------------------------------

def test_set_env_if_missing_sets_when_missing():
    env = {}
    set_env_if_missing(env, "KEY", "val")
    assert env["KEY"] == "val"


def test_set_env_if_missing_skips_when_present():
    env = {"KEY": "existing"}
    set_env_if_missing(env, "KEY", "new")
    assert env["KEY"] == "existing"


def test_set_env_if_missing_skips_empty_value():
    env = {}
    set_env_if_missing(env, "KEY", "")
    assert "KEY" not in env


# --- extract_env_vars_from_text -------------------------------------------

def test_extract_env_vars_finds_process_env():
    text = "process.env.OPENAI_API_KEY"
    result = extract_env_vars_from_text(text)
    assert "OPENAI_API_KEY" in result


def test_extract_env_vars_finds_os_getenv():
    text = 'os.getenv("ANTHROPIC_API_KEY")'
    result = extract_env_vars_from_text(text)
    assert "ANTHROPIC_API_KEY" in result


def test_extract_env_vars_finds_dollar_brace():
    text = "${GITHUB_TOKEN}"
    result = extract_env_vars_from_text(text)
    assert "GITHUB_TOKEN" in result


def test_extract_env_vars_finds_dollar_bare():
    text = "echo $SECRET_KEY"
    result = extract_env_vars_from_text(text)
    assert "SECRET_KEY" in result


def test_extract_env_vars_ignores_common_env():
    text = "process.env.PATH process.env.HOME process.env.USER"
    result = extract_env_vars_from_text(text)
    assert "PATH" not in result
    assert "HOME" not in result
    assert "USER" not in result


def test_extract_env_vars_extracts_all_token_like():
    text = "process.env.OPENAI_API_KEY\nexport LLM_MODEL=gpt-4o\n$SOME_VAR"
    result = extract_env_vars_from_text(text)
    # extract_env_vars_from_text returns ALL env vars (filtering to
    # KEY/TOKEN/SECRET/PASSWORD happens in detect_required_env_vars)
    assert "OPENAI_API_KEY" in result
    assert "LLM_MODEL" in result
    assert "SOME_VAR" in result


def test_extract_env_vars_empty():
    assert extract_env_vars_from_text("") == set()


# --- extract_shell_dependencies -------------------------------------------

def test_extract_shell_dependencies_finds_jq():
    deps = extract_shell_dependencies("#!/bin/bash\njq '.name' input.json")
    assert "jq" in deps


def test_extract_shell_dependencies_finds_curl():
    deps = extract_shell_dependencies("curl -s https://api.example.com")
    assert "curl" in deps


def test_extract_shell_dependencies_finds_multiple():
    deps = extract_shell_dependencies("jq .data | curl -X POST ... | base64")
    assert "jq" in deps
    assert "curl" in deps
    assert "base64" in deps


def test_extract_shell_dependencies_no_match():
    deps = extract_shell_dependencies("echo hello world")
    assert deps == []


# --- can_auto_provision_shell_dependency ----------------------------------

def test_can_auto_provision_jq():
    assert can_auto_provision_shell_dependency("jq") is True


def test_can_auto_provision_base64():
    assert can_auto_provision_shell_dependency("base64") is True


def test_can_auto_provision_unsupported():
    assert can_auto_provision_shell_dependency("curl") is False
    assert can_auto_provision_shell_dependency("git") is False


# --- skill_runtime_slug ---------------------------------------------------

def test_skill_runtime_slug_is_hex():
    slug = skill_runtime_slug(Path("/tmp/test-skill"))
    assert len(slug) == 12
    assert all(c in "0123456789abcdef" for c in slug)


def test_skill_runtime_slug_deterministic():
    a = skill_runtime_slug(Path("/tmp/test-skill"))
    b = skill_runtime_slug(Path("/tmp/test-skill"))
    assert a == b


# --- python_exec_for_venv -------------------------------------------------

def test_python_exec_for_venv_windows():
    if os.name == "nt":
        result = python_exec_for_venv(Path("/tmp/venv"))
        assert result.endswith("python.exe")
        assert "Scripts" in result


def test_python_exec_for_venv_unix():
    if os.name != "nt":
        result = python_exec_for_venv(Path("/tmp/venv"))
        assert result.endswith("python")
        assert "bin" in result


# --- missing_launcher_message ---------------------------------------------

def test_missing_launcher_message_node():
    msg = missing_launcher_message(["node"])
    assert "Node.js" in msg


def test_missing_launcher_message_generic():
    msg = missing_launcher_message(["git"])
    assert "unavailable" in msg


def test_missing_launcher_message_case_insensitive():
    msg = missing_launcher_message(["Node.exe"])
    assert "Node.js" in msg


# --- resolve_runtime_command ----------------------------------------------

def test_resolve_runtime_command_passthrough():
    cmd = ["python", "script.py", "--flag"]
    assert resolve_runtime_command(cmd) == cmd


def test_resolve_runtime_command_empty():
    assert resolve_runtime_command([]) == []


def test_resolve_runtime_command_python_unchanged():
    cmd = ["python3", "-m", "http.server"]
    result = resolve_runtime_command(cmd)
    assert result[0] == "python3"


# --- missing_command_launchers --------------------------------------------

def test_missing_command_launchers_empty():
    assert missing_command_launchers([]) == []


def test_missing_command_launchers_python_ok():
    assert missing_command_launchers(["python", "script.py"]) == []


def test_missing_command_launchers_absolute_existing():
    assert missing_command_launchers([sys.executable]) == []
