from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.tool_builtin import (
    builtin_filesystem_tools,
    expand_builtin_path,
    execute_builtin_filesystem_tool,
    execute_builtin_tool,
    get_builtin_tools,
    normalized_builtin_capabilities,
)
from app.schemas import AgentDefinition


def _agent(**kwargs) -> AgentDefinition:
    defaults = dict(
        id="test",
        name="Test",
        description="A test agent.",
        system_prompt="You are a test agent.",
        model="gpt-4o",
        model_profile_id=None,
        skill_ids=[],
        builtin_capabilities=[],
        mcp_server_ids=[],
    )
    defaults.update(kwargs)
    return AgentDefinition(**defaults)


# --- normalized_builtin_capabilities --------------------------------------

def test_normalized_empty():
    assert normalized_builtin_capabilities(_agent()) == set()


def test_normalized_filesystem_maps_to_filesystem():
    agent = _agent(builtin_capabilities=["filesystem"])
    assert normalized_builtin_capabilities(agent) == {"filesystem"}


def test_normalized_fs_list_maps_to_filesystem():
    agent = _agent(builtin_capabilities=["fs_list"])
    assert normalized_builtin_capabilities(agent) == {"filesystem"}


def test_normalized_fs_read_maps_to_filesystem():
    agent = _agent(builtin_capabilities=["fs_read"])
    assert normalized_builtin_capabilities(agent) == {"filesystem"}


def test_normalized_fs_write_maps_to_filesystem():
    agent = _agent(builtin_capabilities=["fs_write"])
    assert normalized_builtin_capabilities(agent) == {"filesystem"}


def test_normalized_multiple_fs_map_to_single():
    agent = _agent(builtin_capabilities=["fs_list", "fs_read", "fs_write"])
    assert normalized_builtin_capabilities(agent) == {"filesystem"}


def test_normalized_trims_items():
    agent = _agent(builtin_capabilities=["filesystem", "fs_list"])
    assert normalized_builtin_capabilities(agent) == {"filesystem"}


# --- get_builtin_tools ----------------------------------------------------

def test_get_builtin_tools_returns_empty():
    assert get_builtin_tools(_agent()) == []


# --- expand_builtin_path --------------------------------------------------

def test_expand_builtin_path_desktop():
    result = expand_builtin_path("desktop")
    assert result == Path.home() / "Desktop"


def test_expand_builtin_path_chinese_desktop():
    result = expand_builtin_path("桌面")
    assert result == Path.home() / "Desktop"


def test_expand_builtin_path_downloads():
    result = expand_builtin_path("downloads")
    assert result == Path.home() / "Downloads"


def test_expand_builtin_path_download():
    result = expand_builtin_path("download")
    assert result == Path.home() / "Downloads"


def test_expand_builtin_path_chinese_downloads():
    result = expand_builtin_path("下载")
    assert result == Path.home() / "Downloads"


def test_expand_builtin_path_tilde():
    result = expand_builtin_path("~")
    assert result == Path.home()


def test_expand_builtin_path_absolute():
    path = str(Path.home() / "absolute-test")
    result = expand_builtin_path(path)
    assert result == Path(path)


def test_expand_builtin_path_relative():
    result = expand_builtin_path("relative/path")
    assert result == (Path.cwd() / "relative/path").resolve()


def test_expand_builtin_path_empty():
    result = expand_builtin_path("")
    assert result == Path.home()


# --- builtin_filesystem_tools ---------------------------------------------

def test_builtin_filesystem_tools_empty_agent():
    agent = _agent()
    tools = builtin_filesystem_tools(agent)
    assert tools == []


def test_builtin_filesystem_tools_with_filesystem_capability():
    agent = _agent(builtin_capabilities=["filesystem"])
    tools = builtin_filesystem_tools(agent)
    assert len(tools) == 9
    names = {t["name"] for t in tools}
    assert "fs_list_roots" in names
    assert "fs_search_paths" in names
    assert "fs_list_directory" in names
    assert "fs_read_file" in names
    assert "fs_write_file" in names
    assert "fs_append_file" in names
    assert "fs_make_directory" in names
    assert "fs_delete_path" in names
    assert "fs_move_path" in names


def test_builtin_filesystem_tools_common_fields():
    agent = _agent(builtin_capabilities=["filesystem"])
    tools = builtin_filesystem_tools(agent)
    for tool in tools:
        assert tool["skill_id"] == "builtin_filesystem"
        assert tool["input_mode"] == "builtin"
        assert tool["execution_mode"] == "builtin_fs"
        assert isinstance(tool["input_schema"], dict)


# --- execute_builtin_filesystem_tool: fs_list_roots -----------------------

def test_execute_fs_list_roots():
    result, meta = execute_builtin_filesystem_tool(
        "fs_list_roots",
        {},
        {"skill_id": "builtin_filesystem", "skill_name": "FS"},
    )
    assert meta["ok"] is True
    assert "Allowed filesystem roots" in result


# --- execute_builtin_filesystem_tool: error cases ------------------------

def test_execute_fs_search_paths_missing_query():
    result, meta = execute_builtin_filesystem_tool(
        "fs_search_paths",
        {},
        {"skill_id": "builtin_filesystem", "skill_name": "FS"},
    )
    assert meta["ok"] is False


def test_execute_unsupported_builtin_tool():
    result, meta = execute_builtin_filesystem_tool(
        "nonexistent_tool",
        {},
        {"skill_id": "builtin_filesystem", "skill_name": "FS"},
    )
    assert meta["ok"] is False


# --- execute_builtin_tool: fs_list with valid dir -------------------------

def test_execute_builtin_tool_fs_list_home():
    result, meta = execute_builtin_tool(
        "fs_list",
        {"path": str(Path.home())},
        {"builtin_capability": "fs_list"},
    )
    assert meta["ok"] is True


def test_execute_builtin_tool_fs_list_not_found():
    result, meta = execute_builtin_tool(
        "fs_list",
        {"path": "/nonexistent_path_xyz"},
        {"builtin_capability": "fs_list"},
    )
    assert meta["ok"] is False


def test_execute_builtin_tool_fs_list_file_not_dir():
    result, meta = execute_builtin_tool(
        "fs_list",
        {"path": __file__},
        {"builtin_capability": "fs_list"},
    )
    assert meta["ok"] is False


# --- execute_builtin_tool: fs_read ----------------------------------------

def test_execute_builtin_tool_fs_read_this_file():
    result, meta = execute_builtin_tool(
        "fs_read",
        {"path": __file__},
        {"builtin_capability": "fs_read"},
    )
    assert meta["ok"] is True


def test_execute_builtin_tool_fs_read_not_found():
    result, meta = execute_builtin_tool(
        "fs_read",
        {"path": "/nonexistent_file_xyz"},
        {"builtin_capability": "fs_read"},
    )
    assert meta["ok"] is False


def test_execute_builtin_tool_unsupported_capability():
    result, meta = execute_builtin_tool(
        "fs_unknown",
        {},
        {"builtin_capability": "unknown_cap"},
    )
    assert meta["ok"] is False
