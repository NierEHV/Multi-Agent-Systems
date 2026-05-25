# Plan: Architecture Refactor — Phase 3 (Split Runtime Engine)

**Design doc**: `docs/superpowers/specs/2026-05-25-architecture-refactor-design.md`
**Status**: COMPLETED (2026-05-25)
**Target**: `runtime.py` (3,743 lines, 78 methods, 1 class) → 8 focused modules

## Result Summary

| Metric | Before | After |
|--------|--------|-------|
| `runtime.py` lines | 3,743 | 647 (82.7% reduction) |
| `core/` modules | 0 | 10 |
| `core/` total lines | — | 4,093 |
| Dispatch pattern | if/elif chains | dict dispatch (`TOOL_EXECUTORS`) |
| Backward compat | — | 100% (`from app.runtime import llm_gateway` unchanged) |

## Architecture

```
backend/app/core/          (NEW directory)
├── __init__.py
├── prompts.py             # System prompt composition + intent detection
├── fs_sandbox.py          # Path resolution, sandbox, search, type coercion
├── tool_builtin.py        # 9 filesystem tools + legacy tool execution
├── tool_mcp.py            # MCP tool execution
├── tool_retry.py          # Error classification, retry, answer validation
├── tool_skill.py          # Skill execution, env setup, node/python prep
├── llm_ops.py             # LLM orchestration: route, plan, supervise, run agent loop
└── gateway.py             # Client management, module constants

runtime.py                 # LLMGateway class → thin facade delegating to core/*
```

LLMGateway keeps all public API methods but delegates to core/* functions.
Backward compat: `from app.runtime import llm_gateway` unchanged.

## Sub-Phases (each independently testable)

### Phase 3a: Extract `core/prompts.py`
- `_INTENT_KEYWORDS`, `_EN_STOPWORDS`, `_ZH_STOPWORDS`, `_ENV_IGNORE` → module constants
- `_compose_system_prompt` → `compose_system_prompt(gateway, agent)`
- `_extract_query_tokens` → `extract_query_tokens(text)`
- `_looks_like_filesystem_intent` → `looks_like_filesystem_intent(text)`

### Phase 3b: Extract `core/fs_sandbox.py`
- Path resolution, sandbox, search, type coercion (~370 lines)
- `_workspace_root`, `_allowed_filesystem_roots`, `_resolve_workspace_target`, `_search_paths`, etc.
- `_coerce_bool`, `_coerce_int`

### Phase 3c: Extract `core/tool_retry.py`
- Error classification, retry logic, answer validation (~280 lines)

### Phase 3d: Extract `core/tool_builtin.py`
- `_builtin_filesystem_tools`, `_execute_builtin_filesystem_tool` (dispatch chain → dict dispatch)
- Legacy `_execute_builtin_tool`, `_expand_builtin_path`

### Phase 3e: Extract `core/tool_mcp.py`
- `_execute_mcp_tool` (simplest, ~25 lines)

### Phase 3f: Extract `core/tool_skill.py`
- `_execute_local_skill_tool` + all subprocess infrastructure (~1,500 lines)
- Command construction, env setup, node/python prep, shell deps

### Phase 3g: Extract `core/llm_ops.py`
- `route`, `plan_tasks`, `supervisor_review_decision`, `finalize`, `run_agent`
- `_run_agent_with_tools` (core tool loop with dispatch dict)

### Phase 3h: Extract `core/gateway.py` + introduce dispatch registry
- `refresh_client`, `_resolve_agent_client`
- Module constants
- `TOOL_EXECUTORS` dict replacing if/elif in `_execute_tool`

## File Structure

| Action | File |
|--------|------|
| NEW | `backend/app/core/__init__.py` |
| NEW | `backend/app/core/prompts.py` |
| NEW | `backend/app/core/fs_sandbox.py` |
| NEW | `backend/app/core/tool_retry.py` |
| NEW | `backend/app/core/tool_builtin.py` |
| NEW | `backend/app/core/tool_mcp.py` |
| NEW | `backend/app/core/tool_skill.py` |
| NEW | `backend/app/core/llm_ops.py` |
| NEW | `backend/app/core/gateway.py` |
| MODIFY | `backend/app/runtime.py` |

## Branch

`master` — all sub-phases committed individually.

## Completion Notes

### Sub-phases delivered (all via sub-agents)

| Phase | Module | Lines | Key Functions |
|-------|--------|-------|------|
| 3a | `core/prompts.py` | 121 | `compose_system_prompt`, `looks_like_filesystem_intent` |
| 3b | `core/fs_sandbox.py` | 437 | `_resolve_workspace_target`, `_search_paths`, `_coerce_bool` |
| 3c | `core/tool_retry.py` | 324 | Error classification, retry logic, answer validation |
| 3d | `core/tool_builtin.py` | 618 | 9 filesystem tools + legacy builtin dispatch |
| 3e | `core/tool_mcp.py` | 47 | `_execute_mcp_tool` |
| 3f | `core/tool_skill.py` | 1,655 | Skill execution, env setup, node/python prep |
| 3g | `core/llm_ops.py` | 801 | `route`, `plan_tasks`, `supervisor_review_decision`, `finalize`, `run_agent` |
| 3h | `core/gateway.py` | 43 | `create_openai_client`, `resolve_agent_client` |
| 3h | `core/tool_registry.py` | 47 | `build_tools_payload`, `dispatch_tool` (dict dispatch) |

### Notable fixes
- `_execute_tool` was accidentally deleted during extraction (3d+e); restored in a follow-up commit
- `skill.json` local_path tampered by sub-agent; reverted with `git restore`
- `__pycache__/` accidentally committed; removed from tracking with `git rm --cached`
