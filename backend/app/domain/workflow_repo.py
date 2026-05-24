from __future__ import annotations

import json
import sqlite3

from .base import BaseRepo, _new_id
from ..schemas import (
    WorkflowDefinition,
    WorkflowDefinitionCreate,
    WorkflowDefinitionUpdate,
    WorkflowTemplate,
)


class WorkflowRepo(BaseRepo):
    def _row_to_workflow(self, row: sqlite3.Row) -> WorkflowDefinition:
        try:
            specialist_agent_ids = json.loads(row["specialist_agent_ids"])
        except (TypeError, json.JSONDecodeError):
            specialist_agent_ids = []

        if not isinstance(specialist_agent_ids, list):
            specialist_agent_ids = []

        return WorkflowDefinition(
            id=row["id"],
            name=row["name"],
            type=row["type"],
            specialist_agent_ids=specialist_agent_ids,
            router_prompt=row["router_prompt"],
            finalizer_enabled=bool(row["finalizer_enabled"]),
        )

    def list_workflows(self) -> list[WorkflowDefinition]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, name, type, specialist_agent_ids, router_prompt, finalizer_enabled
                FROM workflows
                ORDER BY created_at ASC, id ASC
                """
            ).fetchall()
        return [self._row_to_workflow(row) for row in rows]

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, name, type, specialist_agent_ids, router_prompt, finalizer_enabled
                FROM workflows
                WHERE id = ?
                """,
                (workflow_id,),
            ).fetchone()
        return self._row_to_workflow(row) if row else None

    def create_workflow(self, payload: WorkflowDefinitionCreate) -> WorkflowDefinition:
        workflow = WorkflowDefinition(id=_new_id("workflow"), **payload.model_dump())
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO workflows (
                    id,
                    name,
                    type,
                    specialist_agent_ids,
                    router_prompt,
                    finalizer_enabled
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    workflow.id,
                    workflow.name,
                    workflow.type,
                    json.dumps(workflow.specialist_agent_ids),
                    workflow.router_prompt,
                    1 if workflow.finalizer_enabled else 0,
                ),
            )
        return workflow

    def update_workflow(
        self,
        workflow_id: str,
        payload: WorkflowDefinitionUpdate,
    ) -> WorkflowDefinition | None:
        if self.get_workflow(workflow_id) is None:
            return None
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE workflows
                SET name = ?, type = ?, specialist_agent_ids = ?, router_prompt = ?, finalizer_enabled = ?
                WHERE id = ?
                """,
                (
                    payload.name,
                    payload.type,
                    json.dumps(payload.specialist_agent_ids),
                    payload.router_prompt,
                    1 if payload.finalizer_enabled else 0,
                    workflow_id,
                ),
            )
        return self.get_workflow(workflow_id)

    def delete_workflow(self, workflow_id: str) -> bool:
        with self._connect() as connection:
            conversation_rows = connection.execute(
                """
                SELECT id
                FROM conversations
                WHERE workflow_id = ?
                """,
                (workflow_id,),
            ).fetchall()
            conversation_ids = [str(row["id"]) for row in conversation_rows if str(row["id"] or "").strip()]
            for conversation_id in conversation_ids:
                connection.execute(
                    """
                    DELETE FROM messages
                    WHERE conversation_id = ?
                    """,
                    (conversation_id,),
                )
            if conversation_ids:
                connection.execute(
                    f"""
                    DELETE FROM conversations
                    WHERE id IN ({",".join("?" for _ in conversation_ids)})
                    """,
                    conversation_ids,
                )
            cursor = connection.execute(
                """
                DELETE FROM workflows
                WHERE id = ?
                """,
                (workflow_id,),
            )
            return cursor.rowcount > 0

    def get_templates(self) -> list[WorkflowTemplate]:
        return [
            WorkflowTemplate(
                type="router_specialists",
                label="Router Specialists",
                description=(
                    "Router first selects the best specialist for the user intent, "
                    "then optionally passes through a finalizer."
                ),
                required_agent_count=2,
            ),
            WorkflowTemplate(
                type="planner_executor",
                label="Planner Executor",
                description=(
                    "Planner decomposes the request into sub-tasks, delegates each task "
                    "to workers, then synthesizes a final answer."
                ),
                required_agent_count=2,
            ),
            WorkflowTemplate(
                type="supervisor_dynamic",
                label="Supervisor Dynamic",
                description=(
                    "Supervisor decides delegation at runtime, loops through workers as needed, "
                    "and composes the final answer."
                ),
                required_agent_count=2,
            ),
            WorkflowTemplate(
                type="single_agent_chat",
                label="Single Agent Chat",
                description=(
                    "Direct chat with one selected agent. Graph is start -> agent -> end "
                    "(optional finalizer if enabled)."
                ),
                required_agent_count=1,
            ),
            WorkflowTemplate(
                type="peer_handoff",
                label="Peer Handoff",
                description=(
                    "Router chooses the first owner, then specialists can hand work to each other "
                    "through structured peer actions until the workflow converges."
                ),
                required_agent_count=2,
            ),
        ]
