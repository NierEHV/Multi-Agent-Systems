# Architecture Refactor Design

**Date**: 2026-05-25
**Scope**: Backend + Frontend, in-place maintainability refactor, no SDK extraction

## Goals

1. Split `runtime.py` (3,736 lines) into focused modules
2. Split `store.py` (2,114 lines) into per-entity repositories  
3. Introduce workflow registry pattern — eliminate if/elif dispatch chains
4. Introduce Vue Router + Pinia on the frontend
5. Introduce FastAPI `Depends()`-based dependency injection
6. Add test coverage for core modules

## Non-Goals

- No SDK extraction (stays an application)
- No technology stack changes (FastAPI, Vue 3, Vite, SQLite, LangGraph unchanged)
- No API endpoint signature changes
- No UI layout changes
- No workflow type changes (5 types remain)

---

## Phase 1: Split Data Layer **[COMPLETED 2026-05-25]**

**Target:** `store.py` → per-entity repositories + shared base

### New structure

```
backend/app/
├── domain/
│   ├── __init__.py
│   ├── base.py              # BaseRepo: _connect(), _new_id(), _ensure_column()
│   ├── agent_repo.py        # CRUD agents + usage checks
│   ├── workflow_repo.py     # CRUD workflows + graph building
│   ├── skill_repo.py        # CRUD skills + file I/O + skillhub upsert
│   ├── mcp_repo.py          # CRUD mcp_servers
│   ├── conversation_repo.py # CRUD conversations + messages
│   └── settings_repo.py     # app_settings key-value
└── store.py                 # Facade: delegates to repos, keeps backward-compat API
```

### Result
- 7 new files in `domain/` (1,817 lines extracted)
- `store.py` reduced from 2,114 → ~350 lines
- All callers (`routes.py`, `runtime.py`, workflows) unchanged
- 8 commits on branch `refactor/split-store`

---

## Phase 2: Dependency Injection

**Target:** Replace module-level singletons with FastAPI `Depends()`

### Before
```python
# store.py
store = SQLitePlaygroundStore()  # module singleton

# runtime.py  
llm_gateway = LLMGateway()       # module singleton

# routes.py
from .store import store
from .runtime import llm_gateway
```

### After
```python
# app/dependencies.py
def get_store() -> SQLitePlaygroundStore:
    return _store_singleton

def get_llm_gateway(store = Depends(get_store)) -> LLMGateway:
    return LLMGateway(store)

# routes.py
@router.get("/agents")
def list_agents(store = Depends(get_store)):
    return store.list_agents()
```

- One `dependencies.py` module with all `get_*` factory functions
- `LLMGateway` receives `store` via constructor instead of importing it
- All workflows receive `store` and `llm_gateway` via constructor
- Backward-compat: routes signatures unchanged (FastAPI ignores Depends params)

---

## Phase 3: Split Runtime Engine

**Target:** `runtime.py` (3,736 lines) → 8 focused modules

```
backend/app/core/
├── gateway.py           # LLMGateway: client mgmt, refresh_client, resolve_agent_client
├── llm_ops.py           # route(), plan_tasks(), supervisor_review(), finalize(), run_agent()
├── tool_registry.py     # Tool discovery, formatting for OpenAI, dispatch table
├── tool_builtin.py      # 9 filesystem tools + sandbox + path validation
├── tool_mcp.py          # MCP tool execution (delegates to mcp_client.py)
├── tool_skill.py        # Skill tool execution + env auto-setup
├── tool_retry.py        # Retry logic, tool blocking, answer validation, forced tool answers
└── prompts.py           # System prompt composition
```

Dispatch pattern replaces if/elif chains:
```python
TOOL_EXECUTORS: dict[str, Callable] = {
    "builtin": execute_builtin_tool,
    "mcp": execute_mcp_tool,
    "skill": execute_skill_tool,
}
```

---

## Phase 4: Workflow Registry

**Target:** Eliminate if/elif dispatch chains, merge prompt files

```
backend/app/workflows/
├── base.py              # BaseWorkflow: abstract class with build_graph() + run()
├── registry.py          # WorkflowRegistry: dict[str, BaseWorkflow subclass]
├── router_specialists.py    # Single file (was 2 files)
├── planner_executor.py
├── supervisor_dynamic.py
├── single_agent_chat.py
└── peer_handoff.py          # Refactored: extract repair layer, hop tracking
```

```python
# routes.py — Before
if workflow.type == "router_specialists":
    return run_router_specialists(...)
elif workflow.type == "planner_executor":
    ...

# routes.py — After
wf_cls = WorkflowRegistry.get(workflow.type)
return wf_cls().run(store, workflow, user_input, history, on_event)
```

---

## Phase 5: Frontend Modernization

**Target:** Vue Router + Pinia, eliminate prop drilling

```
frontend/src/
├── router/index.js          # 7 routes
├── stores/
│   ├── agents.js, workflows.js, skills.js, mcpServers.js
│   ├── chat.js, settings.js, ui.js
├── App.vue                   # Shrinks from 791 → ~50 lines
└── pages/                    # Same templates, useStore() instead of props
```

---

## Phase 6: Tests

**Target:** pytest for backend core modules

```
backend/tests/
├── conftest.py                # Fixtures: in-memory SQLite, seeded store, mock LLM
├── test_agent_repo.py through test_routes.py (15 files)
```

---

## Files NOT Modified

- `backend/app/schemas.py` — Pydantic models unchanged
- `backend/app/mcp_client.py` — MCP stdio client unchanged (209 lines)
- `backend/app/skillhub_client.py` — SkillHub client unchanged (358 lines)
- `backend/settings.json` — Config file unchanged (now gitignored)
- `frontend/vite.config.js` — Build config unchanged
- All `.vue` page/component templates — UI unchanged
