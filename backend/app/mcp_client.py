from __future__ import annotations

import json
import logging
import subprocess
import threading
from typing import Any

logger = logging.getLogger(__name__)


class MCPStdioClient:
    """MCP client over stdio transport using JSON-RPC 2.0 (NDJSON)."""

    def __init__(self, name: str, command: str, args: list[str], env: dict[str, str] | None = None) -> None:
        self.name = name
        self.command = command
        self.args = list(args or [])
        self.env = dict(env or {})
        self._process: subprocess.Popen | None = None
        self._tools: list[dict[str, Any]] = []
        self._ready = False
        self._lock = threading.Lock()
        self._request_id = 0
        self._pending: dict[int, threading.Event] = {}
        self._responses: dict[int, dict[str, Any]] = {}
        self._reader_thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def _next_id(self) -> int:
        with self._lock:
            self._request_id += 1
            return self._request_id

    def start(self) -> None:
        full_env = dict(subprocess.os.environ)
        full_env.update(self.env)

        self._process = subprocess.Popen(
            [self.command, *self.args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=full_env,
            text=True,
        )

        self._stop_event.clear()
        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._reader_thread.start()

        # Initialize
        init_id = self._next_id()
        init_request = {
            "jsonrpc": "2.0",
            "id": init_id,
            "method": "initialize",
            "params": {
                "protocolVersion": "0.1.0",
                "capabilities": {},
                "clientInfo": {"name": "agent-playground", "version": "1.0.0"},
            },
        }
        init_response = self._send_request(init_request, timeout=10.0)
        if init_response is None:
            raise RuntimeError(f"MCP server '{self.name}' initialize timed out or failed.")

        # Send initialized notification
        self._send_notification("notifications/initialized", {})

        # List tools
        list_id = self._next_id()
        list_request = {
            "jsonrpc": "2.0",
            "id": list_id,
            "method": "tools/list",
            "params": {},
        }
        list_response = self._send_request(list_request, timeout=10.0)
        if list_response is not None:
            result = list_response.get("result") or {}
            self._tools = result.get("tools", []) if isinstance(result.get("tools"), list) else []

        self._ready = True

    def _reader_loop(self) -> None:
        process = self._process
        if process is None or process.stdout is None:
            return
        try:
            for line in process.stdout:
                if self._stop_event.is_set():
                    break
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
                if msg_id is not None and isinstance(msg_id, int):
                    with self._lock:
                        self._responses[msg_id] = msg
                        event = self._pending.get(msg_id)
                    if event is not None:
                        event.set()
        except (OSError, ValueError):
            pass

    def _send_request(self, request: dict[str, Any], timeout: float = 30.0) -> dict[str, Any] | None:
        req_id = request.get("id")
        if not isinstance(req_id, int):
            return None

        event = threading.Event()
        with self._lock:
            self._pending[req_id] = event

        try:
            self._write_line(request)
            event.wait(timeout=timeout)
        finally:
            with self._lock:
                self._pending.pop(req_id, None)

        with self._lock:
            response = self._responses.pop(req_id, None)

        if response is None:
            return None

        error = response.get("error")
        if error is not None:
            logger.warning("MCP request %s error: %s", request.get("method"), error)

        return response

    def _send_notification(self, method: str, params: dict[str, Any]) -> None:
        self._write_line({
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
        })

    def _write_line(self, obj: dict[str, Any]) -> None:
        if self._process is None or self._process.stdin is None:
            return
        line = json.dumps(obj, ensure_ascii=False)
        self._process.stdin.write(line + "\n")
        self._process.stdin.flush()

    @property
    def tools(self) -> list[dict[str, Any]]:
        return list(self._tools)

    @property
    def ready(self) -> bool:
        return self._ready

    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        if not self._ready or self._process is None:
            return json.dumps({"error": f"MCP server '{self.name}' is not ready."})

        call_id = self._next_id()
        request = {
            "jsonrpc": "2.0",
            "id": call_id,
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments,
            },
        }
        response = self._send_request(request, timeout=30.0)
        if response is None:
            return json.dumps({"error": f"MCP tool '{name}' call timed out or failed."})

        result = response.get("result") or {}
        content = result.get("content") or []
        texts = [
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") == "text"
        ]
        return "\n".join(texts) if texts else json.dumps(result)

    def stop(self) -> None:
        self._ready = False
        self._stop_event.set()

        if self._process:
            try:
                self._send_notification("shutdown", {})
            except Exception:
                pass
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except Exception:
                try:
                    self._process.kill()
                    self._process.wait(timeout=3)
                except Exception:
                    pass
            self._process = None
