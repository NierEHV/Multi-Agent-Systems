from __future__ import annotations

import json
import sqlite3

from .base import BaseRepo, _new_id
from ..schemas import AgentDefinition, AgentDefinitionCreate, AgentDefinitionUpdate


class AgentRepo(BaseRepo):
    def __init__(self, db_path, workflow_repo=None):
        super().__init__(db_path)
        self._workflow_repo = workflow_repo

    def _row_to_agent(self, row: sqlite3.Row) -> AgentDefinition:
        try:
            skill_ids = json.loads(row["skill_ids"])
        except (TypeError, json.JSONDecodeError, KeyError):
            skill_ids = []
        if not isinstance(skill_ids, list):
            skill_ids = []

        try:
            builtin_capabilities = json.loads(row["builtin_capabilities"])
        except (TypeError, json.JSONDecodeError, KeyError):
            builtin_capabilities = []
        if not isinstance(builtin_capabilities, list):
            builtin_capabilities = []

        try:
            mcp_server_ids = json.loads(row["mcp_server_ids"])
        except (TypeError, json.JSONDecodeError, KeyError):
            mcp_server_ids = []
        if not isinstance(mcp_server_ids, list):
            mcp_server_ids = []

        normalized_capabilities: list[str] = []
        filesystem_aliases = {"filesystem", "fs_list", "fs_read", "fs_write"}
        has_filesystem = any(str(item).strip() in filesystem_aliases for item in builtin_capabilities)
        if has_filesystem:
            normalized_capabilities.append("filesystem")

        return AgentDefinition(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            system_prompt=row["system_prompt"],
            model=row["model"],
            model_profile_id=row["model_profile_id"],
            skill_ids=skill_ids,
            builtin_capabilities=normalized_capabilities,
            mcp_server_ids=mcp_server_ids,
        )

    def list_agents(self) -> list[AgentDefinition]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, name, description, system_prompt, model, model_profile_id, skill_ids, builtin_capabilities, mcp_server_ids
                FROM agents
                ORDER BY created_at DESC, id DESC
                """
            ).fetchall()
        return [self._row_to_agent(row) for row in rows]

    def get_agent(self, agent_id: str) -> AgentDefinition | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, name, description, system_prompt, model, model_profile_id, skill_ids, builtin_capabilities, mcp_server_ids
                FROM agents
                WHERE id = ?
                """,
                (agent_id,),
            ).fetchone()
        return self._row_to_agent(row) if row else None

    def create_agent(self, payload: AgentDefinitionCreate) -> AgentDefinition:
        agent = AgentDefinition(id=_new_id("agent"), **payload.model_dump())
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO agents (
                    id, name, description, system_prompt, model, model_profile_id, skill_ids, builtin_capabilities, mcp_server_ids
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    agent.id,
                    agent.name,
                    agent.description,
                    agent.system_prompt,
                    agent.model,
                    agent.model_profile_id,
                    json.dumps(agent.skill_ids),
                    json.dumps(agent.builtin_capabilities),
                    json.dumps(agent.mcp_server_ids),
                ),
            )
        return agent

    def update_agent(self, agent_id: str, payload: AgentDefinitionUpdate) -> AgentDefinition | None:
        if self.get_agent(agent_id) is None:
            return None
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE agents
                SET name = ?, description = ?, system_prompt = ?, model = ?, model_profile_id = ?, skill_ids = ?, builtin_capabilities = ?, mcp_server_ids = ?
                WHERE id = ?
                """,
                (
                    payload.name,
                    payload.description,
                    payload.system_prompt,
                    payload.model,
                    payload.model_profile_id,
                    json.dumps(payload.skill_ids),
                    json.dumps(payload.builtin_capabilities),
                    json.dumps(payload.mcp_server_ids),
                    agent_id,
                ),
            )
        return self.get_agent(agent_id)

    def agent_usage_workflows(self, agent_id: str):
        workflows = self._workflow_repo.list_workflows() if self._workflow_repo else []
        return [w for w in workflows if agent_id in (w.specialist_agent_ids or [])]

    def delete_agent(self, agent_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                DELETE FROM agents
                WHERE id = ?
                """,
                (agent_id,),
            )
            return cursor.rowcount > 0

    def set_agent_skill_ids(self, agent_id: str, skill_ids: list[str]) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE agents
                SET skill_ids = ?
                WHERE id = ?
                """,
                (json.dumps(skill_ids), agent_id),
            )

    def set_agent_mcp_server_ids(self, agent_id: str, mcp_server_ids: list[str]) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE agents
                SET mcp_server_ids = ?
                WHERE id = ?
                """,
                (json.dumps(mcp_server_ids), agent_id),
            )
