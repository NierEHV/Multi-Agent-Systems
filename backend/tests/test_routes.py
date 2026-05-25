from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_store, get_llm_gateway
from app.main import app as _app
from app.store import SQLitePlaygroundStore


@pytest.fixture(scope="module")
def test_app():
    """Create a FastAPI TestClient with a temp SQLite store."""
    tmpdir = TemporaryDirectory(ignore_cleanup_errors=True)
    root = Path(tmpdir.name)
    db_path = root / "data" / "test.db"

    # Patch settings needed by SQLitePlaygroundStore.__init__
    with patch("app.store.settings") as mock_settings:
        mock_settings.APP_HOME = str(root)
        mock_settings.BUNDLED_SKILLS_ROOT = str(root / "bundled")

        store = SQLitePlaygroundStore(db_path)

    # Override dependencies
    _app.dependency_overrides[get_store] = lambda: store
    mock_gateway = MagicMock()
    _app.dependency_overrides[get_llm_gateway] = lambda: mock_gateway

    client = TestClient(_app)
    yield client, store, mock_gateway
    _app.dependency_overrides.clear()
    tmpdir.cleanup()


@pytest.fixture
def client(test_app):
    return test_app[0]


@pytest.fixture
def store(test_app):
    return test_app[1]


# --- Health ---------------------------------------------------------------

def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


# --- Agents CRUD ----------------------------------------------------------

def test_list_agents_empty(client):
    r = client.get("/api/agents")
    assert r.status_code == 200
    assert r.json() == []


@pytest.fixture
def seeded_agent_id(client):
    """Create an agent and return its ID. Fixture so dependent tests are clean."""
    r = client.post(
        "/api/agents",
        json={
            "name": "Test Agent",
            "description": "A test agent.",
            "system_prompt": "You are a test agent.",
            "model": "gpt-4o",
            "model_profile_id": None,
            "skill_ids": [],
            "builtin_capabilities": [],
            "mcp_server_ids": [],
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Test Agent"
    assert data["id"].startswith("agent_")
    return data["id"]


def test_create_agent(client):
    r = client.post(
        "/api/agents",
        json={
            "name": "Test Agent",
            "description": "A test agent.",
            "system_prompt": "You are a test agent.",
            "model": "gpt-4o",
            "model_profile_id": None,
            "skill_ids": [],
            "builtin_capabilities": [],
            "mcp_server_ids": [],
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Test Agent"
    assert data["id"].startswith("agent_")


def test_list_agents_after_create(client):
    r = client.get("/api/agents")
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_update_agent(client, seeded_agent_id):
    created_id = seeded_agent_id
    r = client.put(
        f"/api/agents/{created_id}",
        json={
            "name": "Updated Agent",
            "description": "Updated description.",
            "system_prompt": "Updated prompt.",
            "model": "gpt-4o",
            "model_profile_id": None,
            "skill_ids": [],
            "builtin_capabilities": [],
            "mcp_server_ids": [],
        },
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Updated Agent"


def test_update_agent_not_found(client):
    r = client.put(
        "/api/agents/agent_nonexistent",
        json={
            "name": "Nope",
            "description": "Nope",
            "system_prompt": "Nope",
            "model": "gpt-4o",
            "model_profile_id": None,
            "skill_ids": [],
            "builtin_capabilities": [],
            "mcp_server_ids": [],
        },
    )
    assert r.status_code == 404


def test_delete_agent(client, seeded_agent_id):
    r = client.delete(f"/api/agents/{seeded_agent_id}")
    assert r.status_code == 200
    assert r.json() == {"deleted": True}


def test_delete_agent_not_found(client):
    r = client.delete("/api/agents/agent_nonexistent")
    assert r.status_code == 404


# --- Skills ----------------------------------------------------------------

def test_list_skills(client):
    r = client.get("/api/skills")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# --- Workflows -------------------------------------------------------------

def test_list_workflows_empty(client):
    r = client.get("/api/workflows")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# --- MCP Servers -----------------------------------------------------------

def test_list_mcp_servers_empty(client):
    r = client.get("/api/mcp-servers")
    assert r.status_code == 200
    assert r.json() == []


@pytest.fixture
def seeded_mcp_id(client):
    """Create an MCP server and return its ID."""
    r = client.post(
        "/api/mcp-servers",
        json={
            "name": "Test MCP",
            "description": "A test MCP server.",
            "config": {"command": "echo", "args": ["hello"]},
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Test MCP"
    return data["id"]


def test_create_mcp_server(client):
    r = client.post(
        "/api/mcp-servers",
        json={
            "name": "Test MCP",
            "description": "A test MCP server.",
            "config": {"command": "echo", "args": ["hello"]},
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Test MCP"


def test_list_mcp_servers_after_create(client):
    r = client.get("/api/mcp-servers")
    assert r.status_code == 200
    # DB starts with some seeded data; we're testing endpoint works
    assert isinstance(r.json(), list)


def test_update_mcp_server(client, seeded_mcp_id):
    r = client.put(
        f"/api/mcp-servers/{seeded_mcp_id}",
        json={
            "name": "Updated MCP",
            "config": {"command": "echo", "args": ["updated"]},
        },
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Updated MCP"


def test_delete_mcp_server(client, seeded_mcp_id):
    r = client.delete(f"/api/mcp-servers/{seeded_mcp_id}")
    assert r.status_code == 200
    # Verify deleted
    r2 = client.get("/api/mcp-servers")
    ids = [s["id"] for s in r2.json()]
    assert seeded_mcp_id not in ids


# --- Conversations ---------------------------------------------------------

def test_list_conversations_empty(client):
    r = client.get("/api/conversations")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# --- Settings --------------------------------------------------------------

def test_get_settings(client):
    r = client.get("/api/settings")
    assert r.status_code == 200
    data = r.json()
    assert "model_profiles" in data
    assert "env_vars" in data


# --- Workflow Templates ----------------------------------------------------

def test_list_workflow_templates(client):
    r = client.get("/api/workflow-templates")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
