# Plan: Architecture Refactor — Phase 4 (Workflow Registry)

**Design doc**: `docs/superpowers/specs/2026-05-25-architecture-refactor-design.md`
**Status**: COMPLETED (2026-05-25)

## Goal

Eliminate if/elif dispatch chains in `routes.py` and deduplicate shared utilities across 5 workflow types.

## Result Summary

| Metric | Before | After |
|--------|--------|-------|
| Workflow dispatch in routes.py | 2 if/elif chains (6+7 lines) | 0 (registry pattern) |
| Duplicated `event()` definitions | 5 (one per workflow) | 1 in `base.py` |
| Duplicated prompt builders | 8 items × 5 workflows | 0 (all in `base.py`) |
| Lines of deduplicated code | — | ~380 lines removed |
| New workflow onboarding | Edit 5 files | Add 1 module + register |

## Architecture

```
backend/app/workflows/
├── base.py                  # Shared: event(), push(), make_tool_trace_hook(), prompts
├── registry.py              # WorkflowRegistry: register(), build_graph(), run(), get_types()
├── router_specialists/      # (existing, updated to import from base)
├── planner_executor/        # (existing, updated to import from base)
├── supervisor_dynamic/      # (existing, updated to import from base)
├── single_agent_chat/       # (existing, updated to import from base)
└── peer_handoff/            # (existing, updated to import from base)
```

```python
# routes.py — Before
if workflow.type == "router_specialists":
    return run_router_specialists(...)
elif workflow.type == "planner_executor":
    ...

# routes.py — After
return WorkflowRegistry.run(workflow.type, store, workflow, user_input, history=history, on_event=on_event)
```

## File Structure

| Action | File |
|--------|------|
| NEW | `backend/app/workflows/base.py` |
| NEW | `backend/app/workflows/registry.py` |
| MODIFY | `backend/app/routes.py` |
| MODIFY | `backend/app/workflows/router_specialists/prompts.py` |
| MODIFY | `backend/app/workflows/router_specialists/workflow.py` |
| MODIFY | `backend/app/workflows/planner_executor/prompts.py` |
| MODIFY | `backend/app/workflows/planner_executor/workflow.py` |
| MODIFY | `backend/app/workflows/supervisor_dynamic/prompts.py` |
| MODIFY | `backend/app/workflows/supervisor_dynamic/workflow.py` |
| MODIFY | `backend/app/workflows/single_agent_chat/prompts.py` |
| MODIFY | `backend/app/workflows/single_agent_chat/workflow.py` |
| MODIFY | `backend/app/workflows/peer_handoff/prompts.py` |
| MODIFY | `backend/app/workflows/peer_handoff/workflow.py` |

## Sub-Phases

### Phase 4a: WorkflowRegistry + base.py

**Tasks:**

1. Create `backend/app/workflows/base.py` (220 lines)
   - `event(event_type, title, detail, **payload) → TraceEvent`
   - `push(trace, item, on_event=None)` — append to trace list, fire callback
   - `make_tool_trace_hook(agent, trace, node_id, ...)` — factory for tool trace callbacks
   - Shared prompts: `ROUTER_PROMPT`, `FINALIZE_PROMPT`, `FALLBACK_FINALIZE_RESPONSE`
   - Shared functions: `build_router_prompt()`, `fallback_route_keyword()`, `build_finalize_prompt()`, `build_fallback_response()`

2. Create `backend/app/workflows/registry.py` (65 lines)
   - `WorkflowRegistry` class with `_graph_builders` and `_runners` dicts
   - `register(workflow_type, *, graph_builder, runner)` classmethod
   - `build_graph(workflow_type, workflow, agents)` classmethod
   - `run(workflow_type, store, workflow, user_input, history, on_event)` classmethod
   - `get_types() → list[str]` classmethod
   - Auto-registers all 5 workflows on import via `_register_all()`

3. Update `backend/app/routes.py`
   - Replace 5 workflow imports with `from .workflows.registry import WorkflowRegistry`
   - `get_workflow_graph()`: replace 6-line if/elif with `WorkflowRegistry.build_graph()`
   - `_dispatch_run()`: replace 7-line if/elif with `WorkflowRegistry.run()`

### Phase 4b: Deduplicate workflow code

**Tasks (5 workflows, each handled by a sub-agent):**

For each workflow pair (`{type}/` directory):

1. `prompts.py` — re-export 8 shared items from `..base`; remove local definitions
2. `workflow.py` — import `event` from `..base`; remove local `event()` definition
3. `router_specialists/workflow.py` — use `functools.partial` to bind `on_event` to `push()`, avoiding changes to 20+ call sites
4. `peer_handoff/workflow.py` — remove duplicated `_build_peer_execution_prompt()` (~55 lines), `_build_peer_decision_prompt()` (~65 lines), and related constants; import from `.prompts`

## Branch

`master` — 3 commits (4a, 4b main, 4b peer_handoff fixup).

## Verification

```python
from app.workflows.registry import WorkflowRegistry
print(WorkflowRegistry.get_types())
# ['router_specialists', 'planner_executor', 'supervisor_dynamic', 'single_agent_chat', 'peer_handoff']
```

## Known Issues (Pre-existing)
- Peer_handoff's `push()` function kept its local implementation rather than using `functools.partial` like router_specialists — functionally identical, minor inconsistency
