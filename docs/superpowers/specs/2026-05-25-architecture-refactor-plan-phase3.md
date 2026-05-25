# Plan: Architecture Refactor — Phase 3 (Split Runtime Engine)

**Design doc**: `docs/superpowers/specs/2026-05-25-architecture-refactor-design.md`
**Target**: `runtime.py` (3,743 lines, 78 methods, 1 class) → 8 focused modules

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
