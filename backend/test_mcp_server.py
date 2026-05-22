#!/usr/bin/env python3
"""Minimal MCP test server for verifying MCP integration.

Run: python test_mcp_server.py

Implements JSON-RPC 2.0 over stdio with:
- initialize
- notifications/initialized
- tools/list  -> returns an "echo" tool
- tools/call  -> echoes back the input
- shutdown
"""

import json
import sys
import traceback


def main() -> None:
    server_info = {
        "name": "test-mcp-server",
        "version": "1.0.0",
    }

    initialized = False

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue

        if not isinstance(msg, dict):
            continue

        msg_id = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params", {})

        if method == "initialize":
            response = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "0.1.0",
                    "capabilities": {
                        "tools": {},
                    },
                    "serverInfo": server_info,
                },
            }
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()

        elif method == "notifications/initialized":
            initialized = True

        elif method == "tools/list":
            response = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "tools": [
                        {
                            "name": "echo",
                            "description": "Echo back the input text.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "text": {
                                        "type": "string",
                                        "description": "Text to echo back.",
                                    },
                                },
                                "required": ["text"],
                            },
                        },
                        {
                            "name": "hello",
                            "description": "Return a greeting for the given name.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "name": {
                                        "type": "string",
                                        "description": "Your name.",
                                    },
                                },
                                "required": ["name"],
                            },
                        },
                    ],
                },
            }
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()

        elif method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})

            if tool_name == "echo":
                text = arguments.get("text", "")
                result = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": f"Echo: {text}",
                            },
                        ],
                    },
                }
            elif tool_name == "hello":
                name = arguments.get("name", "World")
                result = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": f"Hello, {name}! Welcome to MCP.",
                            },
                        ],
                    },
                }
            else:
                result = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {
                        "code": -32601,
                        "message": f"Tool not found: {tool_name}",
                    },
                }

            sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
            sys.stdout.flush()

        elif method == "shutdown":
            response = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": None,
            }
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            break

        else:
            if msg_id:
                response = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {
                        "code": -32601,
                        "message": f"Method not found: {method}",
                    },
                }
                sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
