from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock

import pytest

# Ensure the backend package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.domain.agent_repo import AgentRepo
from app.domain.workflow_repo import WorkflowRepo
from app.domain.skill_repo import SkillRepo
from app.domain.mcp_repo import McpRepo
from app.domain.conversation_repo import ConversationRepo
from app.domain.settings_repo import SettingsRepo
from app.schemas import (
    AgentDefinitionCreate,
    WorkflowDefinitionCreate,
    SkillDefinitionCreate,
    MCPServerCreate,
    ConversationCreate,
)


def _init_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            system_prompt TEXT NOT NULL,
            model TEXT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            model_profile_id TEXT NULL,
            skill_ids TEXT NOT NULL DEFAULT '[]',
            builtin_capabilities TEXT NOT NULL DEFAULT '[]',
            mcp_server_ids TEXT NOT NULL DEFAULT '[]'
        );

        CREATE TABLE IF NOT EXISTS workflows (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            specialist_agent_ids TEXT NOT NULL,
            router_prompt TEXT NOT NULL,
            finalizer_enabled INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS skills (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            instruction TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            source_provider TEXT NULL,
            source_skill_id TEXT NULL,
            local_path TEXT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_skills_source_unique
            ON skills(source_provider, source_skill_id);

        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            workflow_id TEXT NOT NULL,
            title TEXT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            agent_name TEXT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_messages_conversation_id
            ON messages(conversation_id);

        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS mcp_servers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            config TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """
    )


def _connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# In-memory SQLite fixture (new — per the design spec)
# ---------------------------------------------------------------------------

@pytest.fixture
def memory_db():
    """In-memory SQLite database with full schema — no disk I/O."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _init_schema(conn)
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# On-disk SQLite fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def db_path():
    """Provide a path to a temporary on-disk SQLite database with full schema."""
    tmpdir = TemporaryDirectory(ignore_cleanup_errors=True)
    path = str(Path(tmpdir.name) / "test.db")
    conn = _connect(path)
    _init_schema(conn)
    conn.close()

    skills_root = Path(tmpdir.name) / "skills"
    skills_root.mkdir(exist_ok=True)

    yield path
    tmpdir.cleanup()


# ---------------------------------------------------------------------------
# Mock LLM fixtures (new — per the design spec)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_openai_client():
    """Return a MagicMock that mimics an OpenAI client."""
    client = MagicMock()
    mock_completion = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "This is a mock response from the LLM."
    mock_choice.message = mock_message
    mock_completion.choices = [mock_choice]
    client.chat.completions.create.return_value = mock_completion
    return client


@pytest.fixture
def mock_llm_response():
    """Factory fixture that returns a function to create custom mock responses."""

    def _make(content: str):
        client = MagicMock()
        mock_completion = MagicMock()
        mock_choice = MagicMock()
        mock_message = MagicMock()
        mock_message.content = content
        mock_choice.message = mock_message
        mock_completion.choices = [mock_choice]
        client.chat.completions.create.return_value = mock_completion
        return client

    return _make


# ---------------------------------------------------------------------------
# Repo fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def agent_repo(db_path):
    workflow_repo = WorkflowRepo(Path(db_path))
    return AgentRepo(Path(db_path), workflow_repo=workflow_repo)


@pytest.fixture
def workflow_repo(db_path):
    return WorkflowRepo(Path(db_path))


@pytest.fixture
def skill_repo(db_path):
    from pathlib import Path as P

    tmpdir = P(db_path).parent
    skills_root = tmpdir / "skills"
    bundled = tmpdir / "bundled"
    bundled.mkdir(exist_ok=True)
    return SkillRepo(P(db_path), skills_root, bundled, tmpdir)


@pytest.fixture
def mcp_repo(db_path):
    return McpRepo(Path(db_path))


@pytest.fixture
def conversation_repo(db_path):
    return ConversationRepo(Path(db_path))


@pytest.fixture
def settings_repo(db_path):
    return SettingsRepo(Path(db_path))


# ---------------------------------------------------------------------------
# Seeded data fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def seeded_agent(agent_repo):
    return agent_repo.create_agent(
        AgentDefinitionCreate(
            name="Test Agent",
            description="A test agent",
            system_prompt="You are a test assistant.",
            model="gpt-4o-mini",
            model_profile_id=None,
            skill_ids=[],
            builtin_capabilities=[],
            mcp_server_ids=[],
        )
    )


@pytest.fixture
def seeded_workflow(workflow_repo, seeded_agent):
    return workflow_repo.create_workflow(
        WorkflowDefinitionCreate(
            name="Test Workflow",
            type="router_specialists",
            specialist_agent_ids=[seeded_agent.id],
            router_prompt="Route to the best agent.",
            finalizer_enabled=True,
        )
    )
