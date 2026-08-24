from __future__ import annotations

from mcp_host_multiserver.protocol import InProcessSession
from mcp_host_multiserver.rpc import (
    METHOD_INITIALIZE,
    METHOD_TOOLS_CALL,
    METHOD_TOOLS_LIST,
    McpProtocolError,
    request,
)
from mcp_host_multiserver.stubs import CrmHandler, DeadHandler


def test_initialize_and_list_use_mcp_method_names() -> None:
    seen: list[str] = []
    inner = CrmHandler()

    class Recording:
        def handle(self, message):
            seen.append(str(message["method"]))
            return inner.handle(message)

    session = InProcessSession("crm", Recording())
    session.initialize()
    session.list_tools()
    session.call_tool("find_account", {"query": "acme"})
    assert seen == [METHOD_INITIALIZE, METHOD_TOOLS_LIST, METHOD_TOOLS_CALL]


def test_jsonrpc_error_becomes_protocol_error() -> None:
    session = InProcessSession("crm", CrmHandler())
    try:
        session._exchange("tools/unknown", {})  # noqa: SLF001 — protocol seam
    except McpProtocolError as exc:
        assert "method not found" in str(exc)
    else:
        raise AssertionError("unknown method must fail")


def test_dead_handler_raises_on_any_request() -> None:
    handler = DeadHandler("wiki")
    try:
        handler.handle(request(1, METHOD_TOOLS_LIST, {}))
    except ConnectionError as exc:
        assert "wiki" in str(exc)
    else:
        raise AssertionError("dead handler must raise")
