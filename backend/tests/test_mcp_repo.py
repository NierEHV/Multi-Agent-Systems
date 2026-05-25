from __future__ import annotations

from app.schemas import MCPServerConfig, MCPServerCreate, MCPServerUpdate


def test_create_mcp_server(mcp_repo):
    server = mcp_repo.create_mcp_server(
        MCPServerCreate(
            name="Test MCP",
            description="MCP test server",
            config=MCPServerConfig(command="echo", args=["hello"]),
        )
    )
    assert server.id.startswith("mcp_")
    assert server.name == "Test MCP"
    assert server.config.command == "echo"


def test_list_mcp_servers(mcp_repo):
    server = mcp_repo.create_mcp_server(
        MCPServerCreate(
            name="List Test",
            description="",
            config=MCPServerConfig(command="python", args=["--version"]),
        )
    )
    servers = mcp_repo.list_mcp_servers()
    ids = [s.id for s in servers]
    assert server.id in ids


def test_get_mcp_server_found(mcp_repo):
    server = mcp_repo.create_mcp_server(
        MCPServerCreate(
            name="Get Test",
            description="",
            config=MCPServerConfig(command="cmd"),
        )
    )
    found = mcp_repo.get_mcp_server(server.id)
    assert found is not None
    assert found.id == server.id


def test_get_mcp_server_not_found(mcp_repo):
    assert mcp_repo.get_mcp_server("nonexistent") is None


def test_update_mcp_server(mcp_repo):
    server = mcp_repo.create_mcp_server(
        MCPServerCreate(
            name="Old Name",
            description="",
            config=MCPServerConfig(command="old"),
        )
    )
    updated = mcp_repo.update_mcp_server(
        server.id,
        MCPServerUpdate(
            name="New Name",
            description="Updated",
            config=MCPServerConfig(command="new"),
        ),
    )
    assert updated is not None
    assert updated.name == "New Name"
    assert updated.config.command == "new"


def test_update_mcp_server_not_found(mcp_repo):
    result = mcp_repo.update_mcp_server(
        "nonexistent",
        MCPServerUpdate(
            name="X",
            description="",
            config=MCPServerConfig(command="x"),
        ),
    )
    assert result is None


def test_delete_mcp_server(mcp_repo):
    server = mcp_repo.create_mcp_server(
        MCPServerCreate(
            name="To Delete",
            description="",
            config=MCPServerConfig(command="rm"),
        )
    )
    assert mcp_repo.delete_mcp_server(server.id) is True
    assert mcp_repo.get_mcp_server(server.id) is None


def test_delete_mcp_server_not_found(mcp_repo):
    assert mcp_repo.delete_mcp_server("nonexistent") is False
