# Plan: Architecture Refactor — Phase 1 (Split Data Layer)

**Design doc**: `docs/superpowers/specs/2026-05-25-architecture-refactor-design.md`
**Status**: COMPLETED (2026-05-25)

## Result Summary

| Metric | Before | After |
|--------|--------|-------|
| `store.py` lines | 2,114 | ~350 |
| Files in data layer | 1 | 8 (7 repos + 1 facade) |
| Backward compat | — | 100% (all callers unchanged) |
| Commits | — | 8 |

## Tasks

### Task 1: BaseRepo ✓
- **File**: `backend/app/domain/base.py` (NEW, 34 lines)
- **Commit**: `94aca68`

### Task 2: AgentRepo ✓
- **File**: `backend/app/domain/agent_repo.py` (NEW, 161 lines)
- **Methods**: _row_to_agent, list_agents, get_agent, create_agent, update_agent, delete_agent, agent_usage_workflows, set_agent_skill_ids, set_agent_mcp_server_ids
- **Commit**: `2abddd3`

### Task 3: WorkflowRepo ✓
- **File**: `backend/app/domain/workflow_repo.py` (NEW, 191 lines)
- **Methods**: _row_to_workflow, list_workflows, get_workflow, create_workflow, update_workflow, delete_workflow, get_templates
- **Commit**: `d438a47`

### Task 4: SkillRepo ✓
- **File**: `backend/app/domain/skill_repo.py` (NEW, 1,049 lines)
- **Methods**: 34 methods — file I/O, marketplace sync, frontmatter parsing, tool inference, CRUD
- **Commit**: `570e5b4`

### Task 5: McpRepo ✓
- **File**: `backend/app/domain/mcp_repo.py` (NEW, 147 lines)
- **Methods**: _row_to_mcp_server, list_mcp_servers, get_mcp_server, get_mcp_servers_by_ids, create_mcp_server, update_mcp_server, delete_mcp_server, seed_mcp_templates
- **Commit**: `91ada4d`

### Task 6: ConversationRepo ✓
- **File**: `backend/app/domain/conversation_repo.py` (NEW, 199 lines)
- **Methods**: 11 — conversations + messages CRUD
- **Commit**: `f7e46b8`

### Task 7: SettingsRepo ✓
- **File**: `backend/app/domain/settings_repo.py` (NEW, 36 lines)
- **Methods**: get_app_settings_payload, save_app_settings_payload
- **Commit**: `f21ce08`

### Task 8: Facade ✓
- **File**: `backend/app/store.py` (MODIFIED, -1,733 lines)
- **Commit**: `1aeb90c`

### Task 9: Smoke Test ✓
- Imports: PASS
- CRUD through facade: PASS (3 agents, 5 skills, 3 MCP)
- seed_defaults: PASS
- InMemoryPlaygroundStore alias: PASS
- routes.py import: pre-existing Python 3.8 env limitation (unrelated)

## Branch

`refactor/split-store` — 8 commits ahead of master, ready to merge.

## Known Issues (Pre-existing, Not Introduced)
- `_row_to_agent` builtin_capabilities normalization drops non-filesystem capabilities
- `_safe_relpath` allows Windows drive-relative paths (colon bypass)
- `_migrate_and_clear_db_skills` irreversible mass delete without transaction
- Python 3.8 incompatibility: `str | None`, `dataclass(slots=True)`, `langgraph` require ≥3.9

## Phases 2-6 (Pending)

See design doc for full specifications.
