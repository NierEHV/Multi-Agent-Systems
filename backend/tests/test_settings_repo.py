from __future__ import annotations

import json


def test_get_app_settings_empty(settings_repo):
    payload = settings_repo.get_app_settings_payload()
    assert isinstance(payload, dict)


def test_save_and_get_app_settings(settings_repo):
    settings = {
        "model_profiles": [{"id": "p1", "name": "Default"}],
        "active_model_profile_id": "p1",
        "env_vars": [{"key": "OPENAI_API_KEY", "value": "sk-test"}],
    }
    settings_repo.save_app_settings_payload(settings)
    result = settings_repo.get_app_settings_payload()
    assert result["model_profiles"] == settings["model_profiles"]
    assert result["active_model_profile_id"] == "p1"


def test_save_overwrites_previous(settings_repo):
    settings_repo.save_app_settings_payload({"model_profiles": [], "active_model_profile_id": None, "env_vars": []})
    settings_repo.save_app_settings_payload({"model_profiles": [{"id": "p2"}], "active_model_profile_id": "p2", "env_vars": []})
    result = settings_repo.get_app_settings_payload()
    assert len(result["model_profiles"]) == 1
    assert result["model_profiles"][0]["id"] == "p2"
