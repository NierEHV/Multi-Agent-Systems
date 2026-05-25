# Router Specialists workflow prompts — re-exports from shared base module

from ..base import (
    ROUTER_PROMPT,
    build_router_prompt,
    FALLBACK_ROUTE_KEYWORDS,
    fallback_route_keyword,
    FINALIZE_PROMPT,
    build_finalize_prompt,
    FALLBACK_FINALIZE_RESPONSE,
    build_fallback_response,
)

__all__ = [
    "ROUTER_PROMPT",
    "build_router_prompt",
    "FALLBACK_ROUTE_KEYWORDS",
    "fallback_route_keyword",
    "FINALIZE_PROMPT",
    "build_finalize_prompt",
    "FALLBACK_FINALIZE_RESPONSE",
    "build_fallback_response",
]
