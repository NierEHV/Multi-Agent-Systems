# Plan: Architecture Refactor — Phase 6 (Tests)

**Design doc**: `docs/superpowers/specs/2026-05-25-architecture-refactor-design.md`
**Status**: COMPLETED (2026-05-25)

## Goal

Add pytest coverage for backend core modules and domain repositories.

## Result Summary

| Metric | Before | After |
|--------|--------|-------|
| Test files | 0 | 10 |
| Total tests | 0 | 60 |
| Coverage scope | — | 6 repos + tool_registry + gateway + base utilities |
| Framework | — | pytest 9.0.3 + pytest-asyncio |
| All passing | — | 60/60 (5.43s) |

## Architecture

```
backend/tests/
├── conftest.py                # Fixtures: session-scoped temp SQLite, seeded data
├── test_base_repo.py          # _new_id() uniqueness and format
├── test_agent_repo.py         # CRUD + skill_ids/mcp_server_ids + usage workflows
├── test_workflow_repo.py      # CRUD
├── test_skill_repo.py         # CRUD
├── test_mcp_repo.py           # CRUD + config roundtrip
├── test_conversation_repo.py  # CRUD + messages + filtering + title update
├── test_settings_repo.py      # Key-value save/load/overwrite
├── test_tool_registry.py      # build_tools_payload + dispatch_tool (skill/builtin/mcp/not-found)
└── test_gateway.py            # create_openai_client (valid/empty/whitespace)
```

## File Structure

| Action | File |
|--------|------|
| NEW | `backend/tests/conftest.py` |
| NEW | `backend/tests/test_base_repo.py` |
| NEW | `backend/tests/test_agent_repo.py` |
| NEW | `backend/tests/test_workflow_repo.py` |
| NEW | `backend/tests/test_skill_repo.py` |
| NEW | `backend/tests/test_mcp_repo.py` |
| NEW | `backend/tests/test_conversation_repo.py` |
| NEW | `backend/tests/test_settings_repo.py` |
| NEW | `backend/tests/test_tool_registry.py` |
| NEW | `backend/tests/test_gateway.py` |
| MODIFY | `backend/app/core/gateway.py` (bugfix: strip api_key whitespace) |

## Tasks

### Task 1: Create conftest.py with fixtures

**Fixture: `db_path`** (session-scoped)
- Creates temporary on-disk SQLite database
- Runs full schema DDL (all 7 tables + indexes)
- Uses `ignore_cleanup_errors=True` for Windows compatibility

**Fixture: individual repo fixtures** (function-scoped)
- `agent_repo`, `workflow_repo`, `skill_repo`, `mcp_repo`, `conversation_repo`, `settings_repo`
- Each receives `db_path` and instantiates the corresponding repo class

**Fixture: `seeded_agent`** (function-scoped)
- Creates one agent via `AgentRepo.create_agent()`

**Fixture: `seeded_workflow`** (function-scoped)
- Depends on `seeded_agent`
- Creates one workflow via `WorkflowRepo.create_workflow()`

### Task 2: test_base_repo.py (3 tests)

```
test_new_id_generates_prefixed_id  — "agent_" prefix, length > prefix
test_new_id_is_unique              — 100 IDs all unique
test_new_id_prefix_variations      — different prefixes
```

### Task 3: test_agent_repo.py (12 tests)

```
test_create_agent              — id prefix, name, description
test_list_agents               — seeded agent appears in list
test_get_agent_found           — lookup by ID
test_get_agent_not_found       — returns None
test_update_agent              — name, description, capabilities update
test_update_agent_not_found    — returns None
test_delete_agent              — returns True, subsequent get → None
test_delete_agent_not_found    — returns False
test_agent_skill_ids_roundtrip — set → get → verify
test_agent_mcp_server_ids_roundtrip — set → get → verify
test_agent_usage_workflows     — seeded workflow found
test_agent_usage_workflows_no_match — empty list
```

### Task 4: test_workflow_repo.py (8 tests)

```
test_create_workflow           — id prefix, type, agent_ids length
test_list_workflows            — seeded workflow appears
test_get_workflow_found/not_found
test_update_workflow           — name, type change
test_update_workflow_not_found
test_delete_workflow/not_found
```

### Task 5: test_skill_repo.py (6 tests)

```
test_create_skill              — id prefix, name, instruction
test_list_skills               — created skill appears
test_get_skill_found/not_found
test_delete_skill/not_found
```

### Task 6: test_mcp_repo.py (8 tests)

```
test_create_mcp_server         — id prefix, name, config.command
test_list_mcp_servers
test_get_mcp_server_found/not_found
test_update_mcp_server         — name, command via MCPServerUpdate
test_update_mcp_server_not_found
test_delete_mcp_server/not_found
```

### Task 7: test_conversation_repo.py (10 tests)

```
test_create_conversation               — id prefix, workflow_id, title=None
test_list_conversations                — created conv appears
test_list_conversations_filter_by_workflow — filter works
test_get_conversation_found/not_found
test_create_message                    — id prefix, role, content
test_get_recent_messages               — returns correct count and order
test_update_conversation_title         — title changes
test_delete_conversation/not_found
```

### Task 8: test_settings_repo.py (3 tests)

```
test_get_app_settings_empty            — returns dict
test_save_and_get_app_settings         — roundtrip model_profiles + env_vars
test_save_overwrites_previous          — second save replaces first
```

### Task 9: test_tool_registry.py (7 tests)

Uses `FakeToolRegistry` class that mimics the tool registry dict interface.

```
test_build_tools_payload_empty         — returns []
test_build_tools_payload_with_skill_tool — correct OpenAI format
test_build_tools_payload_excludes_builtin — builtin tools still included in payload
test_dispatch_tool_skill               — routes to execute_skill
test_dispatch_tool_builtin             — routes to execute_builtin
test_dispatch_tool_mcp                 — routes to execute_mcp
test_dispatch_tool_not_found           — returns error with "not registered"
```

### Task 10: test_gateway.py (3 tests)

```
test_create_openai_client              — valid key creates OpenAI instance
test_create_openai_client_none         — empty key returns None
test_create_openai_client_empty_key    — whitespace-only key returns None
```

Concurrently fixes `create_openai_client()` to use `api_key.strip()` instead of `not api_key`.

## Branch

`master` — 1 commit.

## What's NOT tested (deferred)

- **Workflow integration tests**: Full LangGraph workflow runs require a real LLM backend
- **MCP client**: Requires external MCP server processes
- **SkillHub client**: Requires network access to SkillHub API
- **routes.py HTTP tests**: Would need FastAPI TestClient + full store setup (deferred to avoid complexity of seeding defaults)
- **llm_ops.py**: Requires mocking OpenAI client + LangGraph state
- **fs_sandbox.py**: Requires real filesystem with workspace directories
- **Frontend component tests**: No Vitest/Cypress configured

## Run Tests

```bash
cd backend && .venv/Scripts/python.exe -m pytest tests/ -v
# 60 passed in 5.43s
```
