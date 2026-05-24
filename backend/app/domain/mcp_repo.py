from __future__ import annotations

import json
import sqlite3

from .base import BaseRepo, _new_id
from ..schemas import MCPServerConfig, MCPServerCreate, MCPServerDefinition, MCPServerUpdate


class McpRepo(BaseRepo):
    def __init__(self, db_path):
        super().__init__(db_path)

    def _row_to_mcp_server(self, row: sqlite3.Row) -> MCPServerDefinition:
        columns = set(row.keys())
        config_raw = row["config"] if "config" in columns else "{}"
        try:
            config_dict = json.loads(config_raw)
        except (TypeError, json.JSONDecodeError):
            config_dict = {}
        config = MCPServerConfig(**config_dict) if isinstance(config_dict, dict) else MCPServerConfig(command="")
        return MCPServerDefinition(
            id=row["id"],
            name=row["name"],
            description=row["description"] if "description" in columns else "",
            config=config,
        )

    def list_mcp_servers(self) -> list[MCPServerDefinition]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, name, description, config
                FROM mcp_servers
                ORDER BY created_at DESC, id DESC
                """
            ).fetchall()
        return [self._row_to_mcp_server(row) for row in rows]

    def get_mcp_server(self, server_id: str) -> MCPServerDefinition | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, name, description, config
                FROM mcp_servers
                WHERE id = ?
                """,
                (server_id,),
            ).fetchone()
        return self._row_to_mcp_server(row) if row else None

    def get_mcp_servers_by_ids(self, server_ids: list[str]) -> list[MCPServerDefinition]:
        if not server_ids:
            return []
        with self._connect() as connection:
            placeholders = ",".join("?" for _ in server_ids)
            rows = connection.execute(
                f"""
                SELECT id, name, description, config
                FROM mcp_servers
                WHERE id IN ({placeholders})
                """,
                server_ids,
            ).fetchall()
        return [self._row_to_mcp_server(row) for row in rows]

    def create_mcp_server(self, payload: MCPServerCreate) -> MCPServerDefinition:
        server_id = _new_id("mcp")
        config_json = json.dumps(payload.config.model_dump(), ensure_ascii=False)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO mcp_servers (id, name, description, config)
                VALUES (?, ?, ?, ?)
                """,
                (server_id, payload.name, payload.description, config_json),
            )
        return MCPServerDefinition(
            id=server_id,
            name=payload.name,
            description=payload.description,
            config=payload.config,
        )

    def update_mcp_server(self, server_id: str, payload: MCPServerUpdate) -> MCPServerDefinition | None:
        if self.get_mcp_server(server_id) is None:
            return None
        config_json = json.dumps(payload.config.model_dump(), ensure_ascii=False)
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE mcp_servers
                SET name = ?, description = ?, config = ?
                WHERE id = ?
                """,
                (payload.name, payload.description, config_json, server_id),
            )
        return self.get_mcp_server(server_id)

    def delete_mcp_server(self, server_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                DELETE FROM mcp_servers
                WHERE id = ?
                """,
                (server_id,),
            )
            return cursor.rowcount > 0

    def seed_mcp_templates(self) -> None:
        with self._connect() as connection:
            rows = connection.execute("SELECT COUNT(*) AS cnt FROM mcp_servers").fetchone()
            if rows and rows["cnt"] > 0:
                return

        templates = [
            MCPServerCreate(
                name="Test Echo MCP",
                description="A test MCP server with echo/hello tools (python backend/test_mcp_server.py).",
                config=MCPServerConfig(
                    command="python",
                    args=["test_mcp_server.py"],
                    env={},
                ),
            ),
            MCPServerCreate(
                name="Filesystem MCP",
                description="Official MCP filesystem server for file operations (requires npx).",
                config=MCPServerConfig(
                    command="npx",
                    args=["-y", "@modelcontextprotocol/server-filesystem", "."],
                    env={},
                ),
            ),
            MCPServerCreate(
                name="Fetch MCP",
                description="Official MCP server for fetching web content via HTTP requests (requires npx).",
                config=MCPServerConfig(
                    command="npx",
                    args=["-y", "@modelcontextprotocol/server-fetch"],
                    env={},
                ),
            ),
        ]
        for template in templates:
            self.create_mcp_server(template)
