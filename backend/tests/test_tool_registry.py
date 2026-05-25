from __future__ import annotations

from app.core.tool_registry import build_tools_payload, dispatch_tool


class FakeToolRegistry:
    def __init__(self, tools=None):
        self._tools = tools or {}

    def get(self, name):
        return self._tools.get(name)

    def values(self):
        return self._tools.values()


def test_build_tools_payload_empty():
    registry = FakeToolRegistry({})
    result = build_tools_payload(registry)
    assert result == []


def test_build_tools_payload_with_skill_tool():
    registry = FakeToolRegistry({
        "code_executor": {
            "tool_kind": "skill",
            "name": "code_executor",
            "description": "Execute Python code.",
            "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}},
        }
    })
    result = build_tools_payload(registry)
    assert len(result) == 1
    assert result[0]["function"]["name"] == "code_executor"


def test_build_tools_payload_excludes_builtin():
    registry = FakeToolRegistry({
        "fs_list": {
            "tool_kind": "builtin",
            "name": "fs_list",
            "description": "List files.",
            "input_schema": {"type": "object", "properties": {}},
        }
    })
    result = build_tools_payload(registry)
    assert len(result) == 1
    assert result[0]["function"]["name"] == "fs_list"


def test_dispatch_tool_skill():
    called = []

    def execute_skill(name, args, tool):
        called.append(("skill", name))
        return ("result", {"ok": True, "tool_name": name})

    result, meta = dispatch_tool(
        "my_tool",
        {"x": 1},
        FakeToolRegistry({"my_tool": {"tool_kind": "skill", "tool_name": "my_tool"}}),
        execute_builtin=lambda *a: ("", {}),
        execute_mcp=lambda *a: ("", {}),
        execute_skill=execute_skill,
    )
    assert called == [("skill", "my_tool")]
    assert meta.get("ok") is True


def test_dispatch_tool_builtin():
    def execute_builtin(name, args, tool):
        return ("builtin result", {"ok": True, "tool_name": name})

    result, meta = dispatch_tool(
        "fs_read",
        {"path": "/tmp"},
        FakeToolRegistry({"fs_read": {"tool_kind": "builtin", "tool_name": "fs_read"}}),
        execute_builtin=execute_builtin,
        execute_mcp=lambda *a: ("", {}),
        execute_skill=lambda *a: ("", {}),
    )
    assert meta.get("ok") is True
    assert result == "builtin result"


def test_dispatch_tool_mcp():
    def execute_mcp(name, args, tool):
        return ("mcp result", {"ok": True, "tool_name": name})

    result, meta = dispatch_tool(
        "mcp_search",
        {"q": "test"},
        FakeToolRegistry({"mcp_search": {"tool_kind": "mcp", "tool_name": "mcp_search"}}),
        execute_builtin=lambda *a: ("", {}),
        execute_mcp=execute_mcp,
        execute_skill=lambda *a: ("", {}),
    )
    assert meta.get("ok") is True
    assert result == "mcp result"


def test_dispatch_tool_not_found():
    result, meta = dispatch_tool(
        "nonexistent",
        {},
        FakeToolRegistry({}),
        execute_builtin=lambda *a: ("", {}),
        execute_mcp=lambda *a: ("", {}),
        execute_skill=lambda *a: ("", {}),
    )
    assert meta.get("ok") is False
    assert "not registered" in result.lower()
