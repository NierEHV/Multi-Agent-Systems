from __future__ import annotations

from typing import Any

from openai import OpenAI

from ..settings_bridge import settings


def create_openai_client(api_key: str, base_url: str) -> OpenAI | None:
    """Create an OpenAI client if api_key is configured."""
    if not api_key.strip():
        return None
    return OpenAI(api_key=api_key, base_url=base_url)


def resolve_agent_client(
    agent: Any,
    *,
    store: Any,
    default_client: OpenAI | None,
    default_model: str,
) -> tuple[OpenAI | None, str | None]:
    """Resolve a per-agent OpenAI client and model based on model_profile_id.

    If the agent has a model_profile_id referencing one of the global
    model_profiles, create a temporary client with that profile's
    credentials. Otherwise fall back to the default client and model.
    Returns (client, model_string).
    """
    profile_id = getattr(agent, "model_profile_id", None)
    if profile_id:
        stored = store.get_app_settings_payload()
        profiles = stored.get("model_profiles", []) if isinstance(stored, dict) else []
        for profile in profiles:
            if isinstance(profile, dict) and profile.get("id") == profile_id:
                api_key = str(profile.get("api_key") or "").strip() or settings.OPENAI_API_KEY
                base_url = str(profile.get("base_url") or "").strip() or settings.OPENAI_BASE_URL
                profile_model = str(profile.get("model") or "").strip() or default_model
                if api_key:
                    return OpenAI(api_key=api_key, base_url=base_url), profile_model
                break
    return default_client, getattr(agent, "model", None) or default_model
