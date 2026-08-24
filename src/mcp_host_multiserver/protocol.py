from __future__ import annotations

from typing import Any, Mapping, Protocol, runtime_checkable

from mcp_host_multiserver.rpc import (
    METHOD_INITIALIZE,
    METHOD_TOOLS_CALL,
    METHOD_TOOLS_LIST,
    McpProtocolError,
    initialize_params,
    request,
)
from mcp_host_multiserver.types import InitializeResult, ToolSpec


@runtime_checkable
class McpHandler(Protocol):
    """In-process MCP server: one JSON-RPC request in, one response out."""

    def handle(self, message: Mapping[str, Any]) -> Mapping[str, Any]: ...


@runtime_checkable
class ServerSession(Protocol):
    """What the host talks to. One session, one server name."""

    @property
    def name(self) -> str: ...

    def initialize(self) -> InitializeResult: ...

    def list_tools(self) -> tuple[ToolSpec, ...]: ...

    def call_tool(self, name: str, arguments: Mapping[str, object]) -> str: ...


class InProcessSession:
    """Client side of an in-process MCP server. Speaks JSON-RPC, no socket."""

    def __init__(self, name: str, handler: McpHandler) -> None:
        self._name = name
        self._handler = handler
        self._next_id = 1

    @property
    def name(self) -> str:
        return self._name

    def initialize(self) -> InitializeResult:
        result = self._exchange(METHOD_INITIALIZE, initialize_params())
        info = result.get("serverInfo") if isinstance(result, dict) else None
        if not isinstance(info, dict):
            raise McpProtocolError("initialize result missing serverInfo")
        server_name = str(info.get("name") or self._name)
        server_version = str(info.get("version") or "0.0.0")
        protocol = str(result.get("protocolVersion") or "")
        return InitializeResult(
            protocol_version=protocol,
            server_name=server_name,
            server_version=server_version,
        )

    def list_tools(self) -> tuple[ToolSpec, ...]:
        result = self._exchange(METHOD_TOOLS_LIST, {})
        if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
            raise McpProtocolError("tools/list result missing tools[]")
        tools: list[ToolSpec] = []
        for raw in result["tools"]:
            if not isinstance(raw, dict) or not raw.get("name"):
                raise McpProtocolError("tools/list entry missing name")
            schema = raw.get("inputSchema") or {}
            if not isinstance(schema, dict):
                schema = {}
            tools.append(
                ToolSpec(
                    name=str(raw["name"]),
                    description=str(raw.get("description") or ""),
                    input_schema=schema,
                )
            )
        return tuple(tools)

    def call_tool(self, name: str, arguments: Mapping[str, object]) -> str:
        result = self._exchange(
            METHOD_TOOLS_CALL,
            {"name": name, "arguments": dict(arguments)},
        )
        if not isinstance(result, dict):
            raise McpProtocolError("tools/call result is not an object")
        if result.get("isError"):
            raise McpProtocolError(_text_from_content(result) or "tool returned isError")
        text = _text_from_content(result)
        if text is None:
            raise McpProtocolError("tools/call result missing text content")
        return text

    def _exchange(self, method: str, params: Mapping[str, Any]) -> Any:
        message_id = self._next_id
        self._next_id += 1
        response = self._handler.handle(request(message_id, method, params))
        if not isinstance(response, Mapping):
            raise McpProtocolError("handler returned a non-object")
        if response.get("jsonrpc") != "2.0":
            raise McpProtocolError("response is not JSON-RPC 2.0")
        if "error" in response:
            error = response["error"]
            detail = error.get("message") if isinstance(error, dict) else error
            raise McpProtocolError(f"{method} failed: {detail}")
        if "result" not in response:
            raise McpProtocolError(f"{method} response missing result")
        return response["result"]


def _text_from_content(result: Mapping[str, Any]) -> str | None:
    content = result.get("content")
    if not isinstance(content, list) or not content:
        return None
    first = content[0]
    if not isinstance(first, dict):
        return None
    text = first.get("text")
    return text if isinstance(text, str) else None
