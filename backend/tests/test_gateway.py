from __future__ import annotations

from app.core.gateway import create_openai_client


def test_create_openai_client():
    client = create_openai_client(api_key="sk-test", base_url="https://api.openai.com/v1")
    assert client is not None
    assert client.api_key == "sk-test"
    assert str(client.base_url).rstrip("/") == "https://api.openai.com/v1"


def test_create_openai_client_none():
    client = create_openai_client(api_key="", base_url="")
    assert client is None


def test_create_openai_client_empty_key():
    client = create_openai_client(api_key="  ", base_url="https://api.openai.com/v1")
    assert client is None
