from __future__ import annotations

from .runtime import LLMGateway
from .store import SQLitePlaygroundStore, store as _store_singleton

_llm_gateway_singleton: LLMGateway | None = None


def get_store() -> SQLitePlaygroundStore:
    return _store_singleton


def get_llm_gateway() -> LLMGateway:
    global _llm_gateway_singleton
    if _llm_gateway_singleton is None:
        _llm_gateway_singleton = LLMGateway(store=_store_singleton)
    return _llm_gateway_singleton
