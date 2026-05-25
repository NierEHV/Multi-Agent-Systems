# Plan: Architecture Refactor — Phase 2 (Dependency Injection)

**Design doc**: `docs/superpowers/specs/2026-05-25-architecture-refactor-design.md`
**Status**: COMPLETED (2026-05-25)

## Result Summary

| Metric | Before | After |
|--------|--------|-------|
| Module-level singletons | 2 (`store`, `llm_gateway`) | 0 in routes |
| Routes using globals | All 20+ handlers | 0 (all via `Depends()`) |
| Circular import risk | High (cross-module imports) | Low (lazy singleton pattern) |
| Backward compat | — | 100% (all API signatures unchanged) |

## File Structure

| Action | File |
|--------|------|
| NEW | `backend/app/dependencies.py` |
| MODIFY | `backend/app/runtime.py` |
| MODIFY | `backend/app/routes.py` |
| MODIFY | `backend/app/main.py` |

## Architecture

Replace module-level singletons with FastAPI `Depends()`-based injection:

```
dependencies.py
├── get_store() → SQLitePlaygroundStore (lazy singleton)
└── get_llm_gateway(store = Depends(get_store)) → LLMGateway

routes.py
├── list_agents(store = Depends(get_store))  — was: uses global `store`
├── ...all other handlers receive store/llm_gateway via Depends
└── helper functions receive store as explicit parameter

runtime.py
└── LLMGateway.__init__(self, store=None)  — was: imports global `store`
```

Backward compat: module-level `store` and `llm_gateway` singletons retained. All API signatures unchanged.

## Tasks

### Task 1: Create `dependencies.py`

```python
# backend/app/dependencies.py
from __future__ import annotations

from .runtime import LLMGateway
from .store import SQLitePlaygroundStore, store as _store_singleton

_llm_gateway_singleton: LLMGateway | None = None

def get_store() -> SQLitePlaygroundStore:
    return _store_singleton

def get_llm_gateway(store: SQLitePlaygroundStore | None = None) -> LLMGateway:
    global _llm_gateway_singleton
    if _llm_gateway_singleton is None:
        from .store import store as _store
        _llm_gateway_singleton = LLMGateway(store=store or _store)
    return _llm_gateway_singleton
```

### Task 2: Modify `LLMGateway.__init__` to accept optional `store`

In `runtime.py`, change:
```python
class LLMGateway:
    def __init__(self) -> None:
        ...
```
To:
```python
class LLMGateway:
    def __init__(self, store=None) -> None:
        if store is not None:
            self._store = store
        else:
            from .store import store as _store
            self._store = _store
```

Then replace all 4 internal `store.xxx(...)` calls with `self._store.xxx(...)`.

### Task 3: Update `routes.py` to use `Depends()`

- Add import: `from fastapi import APIRouter, Depends, HTTPException`
- Add import: `from .dependencies import get_store, get_llm_gateway`
- Remove: `from .store import store` and `from .runtime import llm_gateway`
- Every route handler that uses `store` or `llm_gateway` receives them via `= Depends(get_store)` / `= Depends(get_llm_gateway)`
- Helper functions (`_validate_skill_ids`, `_validate_mcp_server_ids`, `_resolve_agents`, `_dispatch_run`) receive store as explicit parameter

### Task 4: Update `main.py`

Replace direct `store` and `llm_gateway` usage with dependency calls.

### Task 5: Smoke Test ✓

- Verify imports work (no circular deps)
- Verify CRUD operations through routes
- Verify `seed_defaults()` still works

## Branch

`master` — merged directly.

## Completion Notes

- All 5 tasks completed in a single commit.
- 29 occurrences of `Depends(get_store)` / `Depends(get_llm_gateway)` across `routes.py`.
- `LLMGateway.__init__` now accepts optional `store` parameter with backward-compatible fallback.
- `dependencies.py` uses lazy singleton pattern to avoid circular imports.
- `main.py` migrated to use `get_store()` / `get_llm_gateway()` calls.
