from __future__ import annotations

from typing import Any, Mapping

JSONRPC = "2.0"
PROTOCOL_VERSION = "2025-03-26"
HOST_NAME = "mcp-host-multiserver"
HOST_VERSION = "0.1.0"

METHOD_INITIALIZE = "initialize"
METHOD_TOOLS_LIST = "tools/list"
METHOD_TOOLS_CALL = "tools/call"


def request(id_: int, method: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {
        "jsonrpc": JSONRPC,
        "id": id_,
        "method": method,
        "params": dict(params) if params else {},
    }


def success(id_: int, result: object) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC, "id": id_, "result": result}


def failure(id_: int, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC, "id": id_, "error": {"code": code, "message": message}}


def initialize_params() -> dict[str, Any]:
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {},
        "clientInfo": {"name": HOST_NAME, "version": HOST_VERSION},
    }


def initialize_result(server_name: str, server_version: str = "0.1.0") -> dict[str, Any]:
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {"tools": {}},
        "serverInfo": {"name": server_name, "version": server_version},
    }


def tool_descriptor(
    name: str,
    description: str,
    input_schema: Mapping[str, object] | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": dict(input_schema) if input_schema else {"type": "object"},
    }


def call_result(text: str, *, is_error: bool = False) -> dict[str, Any]:
    payload: dict[str, Any] = {"content": [{"type": "text", "text": text}]}
    if is_error:
        payload["isError"] = True
    return payload


class McpProtocolError(RuntimeError):
    """JSON-RPC or MCP shape the host cannot use."""
