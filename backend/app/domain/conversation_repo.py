from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .base import BaseRepo, _new_id
from ..schemas import Conversation, ConversationCreate, ConversationDetail, Message


class ConversationRepo(BaseRepo):

    def _row_to_conversation(self, row: sqlite3.Row) -> Conversation:
        return Conversation(
            id=row["id"],
            workflow_id=row["workflow_id"],
            title=row["title"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_message(self, row: sqlite3.Row) -> Message:
        return Message(
            id=row["id"],
            conversation_id=row["conversation_id"],
            role=row["role"],
            content=row["content"],
            agent_name=row["agent_name"],
            created_at=row["created_at"],
        )

    def list_conversations(self, workflow_id: str | None = None) -> list[Conversation]:
        with self._connect() as connection:
            if workflow_id:
                rows = connection.execute(
                    """
                    SELECT id, workflow_id, title, created_at, updated_at
                    FROM conversations
                    WHERE workflow_id = ?
                    ORDER BY updated_at DESC
                    """,
                    (workflow_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT id, workflow_id, title, created_at, updated_at
                    FROM conversations
                    ORDER BY updated_at DESC
                    """
                ).fetchall()
        return [self._row_to_conversation(row) for row in rows]

    def get_conversation(self, conversation_id: str) -> Conversation | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, workflow_id, title, created_at, updated_at
                FROM conversations
                WHERE id = ?
                """,
                (conversation_id,),
            ).fetchone()
        return self._row_to_conversation(row) if row else None

    def get_conversation_with_messages(self, conversation_id: str) -> ConversationDetail | None:
        conversation = self.get_conversation(conversation_id)
        if conversation is None:
            return None
        messages = self.list_messages(conversation_id)
        return ConversationDetail(
            id=conversation.id,
            workflow_id=conversation.workflow_id,
            title=conversation.title,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            messages=messages,
        )

    def create_conversation(self, payload: ConversationCreate) -> Conversation:
        conversation_id = _new_id("conv")
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO conversations (id, workflow_id, title, created_at, updated_at)
                VALUES (?, ?, NULL, ?, ?)
                """,
                (conversation_id, payload.workflow_id, now, now),
            )
        return Conversation(
            id=conversation_id,
            workflow_id=payload.workflow_id,
            title=None,
            created_at=now,
            updated_at=now,
        )

    def update_conversation_title(self, conversation_id: str, title: str) -> Conversation | None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE conversations
                SET title = ?, updated_at = ?
                WHERE id = ?
                """,
                (title, now, conversation_id),
            )
        return self.get_conversation(conversation_id)

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._connect() as connection:
            connection.execute(
                """
                DELETE FROM messages WHERE conversation_id = ?
                """,
                (conversation_id,),
            )
            cursor = connection.execute(
                """
                DELETE FROM conversations WHERE id = ?
                """,
                (conversation_id,),
            )
            return cursor.rowcount > 0

    def list_messages(self, conversation_id: str, limit: int | None = None) -> list[Message]:
        with self._connect() as connection:
            if limit:
                rows = connection.execute(
                    """
                    SELECT id, conversation_id, role, content, agent_name, created_at
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY created_at ASC
                    LIMIT ?
                    """,
                    (conversation_id, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT id, conversation_id, role, content, agent_name, created_at
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY created_at ASC
                    """,
                    (conversation_id,),
                ).fetchall()
        return [self._row_to_message(row) for row in rows]

    def create_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        agent_name: str | None = None,
    ) -> Message:
        message_id = _new_id("msg")
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO messages (id, conversation_id, role, content, agent_name, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (message_id, conversation_id, role, content, agent_name, now),
            )
            connection.execute(
                """
                UPDATE conversations SET updated_at = ? WHERE id = ?
                """,
                (now, conversation_id),
            )
        return Message(
            id=message_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            agent_name=agent_name,
            created_at=now,
        )

    def get_recent_messages(self, conversation_id: str, limit: int = 2) -> list[Message]:
        """获取最近N条消息（用于上下文）"""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, conversation_id, role, content, agent_name, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (conversation_id, limit),
            ).fetchall()
        messages = [self._row_to_message(row) for row in rows]
        messages.reverse()  # 按时间正序返回
        return messages
