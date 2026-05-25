from __future__ import annotations

import pytest

from app.core.llm_ops import (
    _fallback_agent_response,
    _fallback_plan_tasks,
    _fallback_route,
    _fallback_supervisor_review_decision,
    _format_tool_runtime_issue,
    _is_tool_blocked_response,
    _parse_supervisor_decision,
    _parse_task_list,
)
from app.schemas import AgentDefinition


# --- _parse_task_list -----------------------------------------------------

def test_parse_task_list_json_array():
    content = '["task a", "task b", "task c"]'
    result = _parse_task_list(content, 10)
    assert result == ["task a", "task b", "task c"]


def test_parse_task_list_json_with_fence():
    content = '```json\n["step 1", "step 2"]\n```'
    result = _parse_task_list(content, 10)
    assert result == ["step 1", "step 2"]


def test_parse_task_list_dict_with_tasks_key():
    content = '{"tasks": ["do x", "do y", "do z"]}'
    result = _parse_task_list(content, 10)
    assert result == ["do x", "do y", "do z"]


def test_parse_task_list_max_tasks():
    content = '["a", "b", "c", "d", "e"]'
    result = _parse_task_list(content, 3)
    assert len(result) == 3
    assert result == ["a", "b", "c"]


def test_parse_task_list_invalid_json_with_bracket():
    content = 'here is a list ["item1", "item2"] more text'
    result = _parse_task_list(content, 10)
    assert result == ["item1", "item2"]


def test_parse_task_list_empty():
    assert _parse_task_list("", 10) == []
    assert _parse_task_list("not json at all", 10) == []


def test_parse_task_list_filter_empty_strings():
    content = '["", "valid task", ""]'
    result = _parse_task_list(content, 10)
    assert result == ["valid task"]


# --- _parse_supervisor_decision -------------------------------------------

def test_parse_supervisor_decision_continue_true():
    content = '{"continue": true, "next_focus_task": "review code", "reason": "needs more work"}'
    result = _parse_supervisor_decision(content)
    assert result is not None
    should_continue, next_task, reason = result
    assert should_continue is True
    assert next_task == "review code"
    assert reason == "needs more work"


def test_parse_supervisor_decision_continue_false():
    content = '{"continue": false, "reason": "all done"}'
    result = _parse_supervisor_decision(content)
    assert result is not None
    should_continue, _, reason = result
    assert should_continue is False
    assert reason == "all done"


def test_parse_supervisor_decision_string_continue():
    content = '{"continue": "yes", "next_focus": "task 1"}'
    result = _parse_supervisor_decision(content)
    assert result is not None
    should_continue, next_task, _ = result
    assert should_continue is True
    assert next_task == "task 1"


def test_parse_supervisor_decision_fenced():
    content = '```json\n{"continue": false, "decision_reason": "complete"}\n```'
    result = _parse_supervisor_decision(content)
    assert result is not None
    should_continue, _, reason = result
    assert should_continue is False
    assert reason == "complete"


def test_parse_supervisor_decision_continue_1():
    content = '{"continue": 1}'
    result = _parse_supervisor_decision(content)
    assert result is not None
    should_continue, _, _ = result
    assert should_continue is True


def test_parse_supervisor_decision_empty():
    assert _parse_supervisor_decision("") is None
    assert _parse_supervisor_decision("   ") is None


def test_parse_supervisor_decision_invalid():
    content = 'not json at all'
    result = _parse_supervisor_decision(content)
    assert result is None


def test_parse_supervisor_decision_with_brace_in_text():
    content = 'some text {"continue": true, "reason": "nested extraction"} trailing'
    result = _parse_supervisor_decision(content)
    assert result is not None
    should_continue, _, reason = result
    assert should_continue is True
    assert reason == "nested extraction"


# --- _fallback_plan_tasks -------------------------------------------------

def test_fallback_plan_tasks_comma_separated():
    tasks = _fallback_plan_tasks("第一步，第二步，第三步")
    assert len(tasks) >= 1


def test_fallback_plan_tasks_numbered():
    tasks = _fallback_plan_tasks("1. install dependencies\n2. configure database\n3. deploy")
    assert len(tasks) == 3


def test_fallback_plan_tasks_max_limit():
    tasks = _fallback_plan_tasks("a, b, c, d, e, f, g", max_tasks=3)
    assert len(tasks) == 3


def test_fallback_plan_tasks_single():
    tasks = _fallback_plan_tasks("just one task")
    assert len(tasks) == 1


def test_fallback_plan_tasks_empty():
    tasks = _fallback_plan_tasks("")
    assert len(tasks) == 1  # returns input as single task


# --- _fallback_supervisor_review_decision ---------------------------------

def test_fallback_supervisor_review_max_cycles():
    should_continue, _, reason = _fallback_supervisor_review_decision(
        user_input="do something",
        reports=["in progress..."],
        cycle=5,
        max_cycles=5,
    )
    assert should_continue is False
    assert "max cycle" in reason.lower()


def test_fallback_supervisor_review_early_cycle():
    should_continue, next_task, _ = _fallback_supervisor_review_decision(
        user_input="this is a fairly long request that needs analysis and careful consideration",
        reports=["started"],
        cycle=1,
        max_cycles=5,
    )
    assert should_continue is True
    assert next_task


def test_fallback_supervisor_review_complete_markers():
    should_continue, _, reason = _fallback_supervisor_review_decision(
        user_input="anything",
        reports=["task is complete and done, here is the 最终 conclusion"],
        cycle=3,
        max_cycles=5,
    )
    assert should_continue is False
    assert "complete" in reason.lower()


def test_fallback_supervisor_review_unresolved():
    should_continue, next_task, reason = _fallback_supervisor_review_decision(
        user_input="anything",
        reports=["there are still 待补充 items and some 未知 variables"],
        cycle=2,
        max_cycles=5,
    )
    assert should_continue is True
    assert "unresolved" in reason.lower()


# --- _is_tool_blocked_response --------------------------------------------

def test_is_tool_blocked_response_detects_blocked():
    assert _is_tool_blocked_response("TOOL_BLOCKED: sandbox error", "TOOL_BLOCKED", "NO_FINAL")
    assert _is_tool_blocked_response("NO_FINAL response", "TOOL_BLOCKED", "NO_FINAL")


def test_is_tool_blocked_response_normal():
    assert not _is_tool_blocked_response("everything is fine", "TOOL_BLOCKED", "NO_FINAL")
    assert not _is_tool_blocked_response("", "TOOL_BLOCKED", "NO_FINAL")


# --- _format_tool_runtime_issue -------------------------------------------

def test_format_tool_runtime_issue_no_final():
    result = _format_tool_runtime_issue(
        "The agent did not produce a final answer.",
        "Coder",
        "NO_FINAL",
        "TOOL_BLOCKED",
    )
    assert "没有收敛出最终答案" in result


def test_format_tool_runtime_issue_strips_blocked():
    result = _format_tool_runtime_issue(
        "some output TOOL_BLOCKED more",
        "Agent",
        "NO_FINAL",
        "TOOL_BLOCKED",
    )
    assert "TOOL_BLOCKED" not in result


# --- _fallback_agent_response ---------------------------------------------

def test_fallback_agent_response_includes_agent_name():
    agent = AgentDefinition(
        id="agent_test",
        name="TestBot",
        description="Does testing",
        system_prompt="You are a tester.",
        model="gpt-4o",
        model_profile_id=None,
        skill_ids=[],
        builtin_capabilities=[],
        mcp_server_ids=[],
    )
    response = _fallback_agent_response(agent, "do something", "custom system prompt")
    assert "TestBot" in response
    assert "[演示模式]" in response
    assert "do something" in response


# --- _fallback_route ------------------------------------------------------

def test_fallback_route_architecture_keyword():
    arch_agent = AgentDefinition(
        id="agent_arch",
        name="Architect",
        description="System architecture and design 架构 设计 模块",
        system_prompt="I design system architectures. 架构设计",
        model="gpt-4o",
        model_profile_id=None,
        skill_ids=[],
        builtin_capabilities=[],
        mcp_server_ids=[],
    )
    write_agent = AgentDefinition(
        id="agent_write",
        name="Writer",
        description="Documentation and writing 写 文档 总结",
        system_prompt="I write documents. 写文档",
        model="gpt-4o",
        model_profile_id=None,
        skill_ids=[],
        builtin_capabilities=[],
        mcp_server_ids=[],
    )
    agent_id, reason = _fallback_route("我需要设计系统架构", [arch_agent, write_agent])
    assert agent_id == "agent_arch"


def test_fallback_route_writing_keyword():
    arch_agent = AgentDefinition(
        id="agent_arch",
        name="Architect",
        description="System architecture 架构 设计 模块",
        system_prompt="I design systems. 架构设计",
        model="gpt-4o",
        model_profile_id=None,
        skill_ids=[],
        builtin_capabilities=[],
        mcp_server_ids=[],
    )
    write_agent = AgentDefinition(
        id="agent_write",
        name="Writer",
        description="Writing and documentation 写 文档 总结",
        system_prompt="I write documents and summaries. 写 总结 文档 改写",
        model="gpt-4o",
        model_profile_id=None,
        skill_ids=[],
        builtin_capabilities=[],
        mcp_server_ids=[],
    )
    agent_id, reason = _fallback_route("帮我总结一下这篇文章", [arch_agent, write_agent])
    assert agent_id == "agent_write"


def test_fallback_route_returns_first_on_no_match():
    a1 = AgentDefinition(
        id="a1", name="A1", description="alpha",
        system_prompt="alpha", model="gpt-4o", model_profile_id=None,
        skill_ids=[], builtin_capabilities=[], mcp_server_ids=[],
    )
    a2 = AgentDefinition(
        id="a2", name="A2", description="beta",
        system_prompt="beta", model="gpt-4o", model_profile_id=None,
        skill_ids=[], builtin_capabilities=[], mcp_server_ids=[],
    )
    agent_id, _ = _fallback_route("xyzzy no match", [a1, a2])
    assert agent_id in ("a1", "a2")
