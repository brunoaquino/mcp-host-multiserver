from __future__ import annotations

import pytest

from mcp_host_multiserver.isolation import Isolated, IsolatedSession
from mcp_host_multiserver.stubs import crm_session, dead_session, hung_session


def test_exception_becomes_isolated_not_raise() -> None:
    probe = IsolatedSession(dead_session("wiki"), timeout_seconds=0.5).list_tools()
    assert isinstance(probe, Isolated)
    assert probe.server == "wiki"
    assert "ConnectionError" in probe.error
    assert "unreachable" in probe.error


def test_timeout_returns_isolated() -> None:
    probe = IsolatedSession(hung_session("wiki", seconds=2.0), timeout_seconds=0.05).list_tools()
    assert isinstance(probe, Isolated)
    assert probe.error.startswith("timeout")


def test_live_session_is_healthy() -> None:
    probe = IsolatedSession(crm_session(), timeout_seconds=0.5).list_tools()
    assert probe.kind == "healthy"
    names = {spec.name for spec in probe.value}
    assert names == {"find_account", "get_account"}


def test_keyboard_interrupt_is_not_swallowed() -> None:
    class Exploding:
        name = "crm"

        def initialize(self):
            raise KeyboardInterrupt

        def list_tools(self):
            raise KeyboardInterrupt

        def call_tool(self, name: str, arguments: dict[str, object]) -> str:
            raise KeyboardInterrupt

    session = IsolatedSession(Exploding(), timeout_seconds=0.5)
    with pytest.raises(KeyboardInterrupt):
        session.list_tools()
