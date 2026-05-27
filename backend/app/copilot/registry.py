"""Unified tool registry — merges omics tools with system tools."""
from typing import Any, Callable


class CopilotToolRegistry:
    """Single registry of all tools available to the omics copilot."""

    def __init__(self):
        self._tools: dict = {}
        self._handlers: dict = {}

    def register_omics_tools(self, handler: Any):
        """Register all omics-platform tools from OmicsAgentHandler."""
        try:
            from omics.agent.tools import create_omics_tools_schema
            schemas = create_omics_tools_schema()
            for schema in schemas:
                name = schema["name"]
                self._tools[name] = schema
        except ImportError:
            pass

    def register_system_tools(self):
        """Register filesystem and system tools."""
        system_tools = [
            {
                "name": "fs_read",
                "description": "Read file contents.",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                },
            },
            {
                "name": "fs_write",
                "description": "Write content to a file.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["path", "content"],
                },
            },
            {
                "name": "fs_list",
                "description": "List directory contents.",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                },
            },
        ]
        for schema in system_tools:
            self._tools[schema["name"]] = schema

    def register_handler(self, name: str, handler: Callable):
        """Register an execution handler for a tool."""
        self._handlers[name] = handler

    def get_all_schemas(self) -> list:
        return list(self._tools.values())

    def get_tool(self, name: str) -> dict:
        if name not in self._tools:
            raise ValueError(f"Unknown tool: {name}")
        return self._tools[name]

    def execute(self, tool_name: str, **kwargs) -> Any:
        if tool_name not in self._handlers:
            raise ValueError(f"No handler for tool: {tool_name}")
        return self._handlers[tool_name](**kwargs)
