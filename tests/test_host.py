from __future__ import annotations

from mcp_host_multiserver.allowlist import ServerAllowlist
from mcp_host_multiserver.demo import kill_wiki, live_host
from mcp_host_multiserver.host import MultiServerHost
from mcp_host_multiserver.stubs import (
    CrmHandler,
    WikiHandler,
    crm_session,
    dead_session,
    hung_session,
    wiki_session,
)
from mcp_host_multiserver.types import IsolatedCall, ToolDenied, ToolSuccess, UnknownTarget


def test_discover_namespaces_tools_from_two_servers() -> None:
    inventory = live_host().discover()
    assert set(inventory.qualified_names()) == {
        "crm.find_account",
        "crm.get_account",
        "wiki.search",
        "wiki.get_page",
    }


def test_wiki_cannot_expose_crm_tool_or_shell() -> None:
    inventory = live_host().discover()
    denied = {(item.server, item.name) for item in inventory.denied}
    assert ("wiki", "get_account") in denied
    assert ("wiki", "shell") in denied
    assert inventory.tool("wiki.get_account") is None
    assert inventory.tool("wiki.shell") is None


def test_call_routes_to_the_named_server() -> None:
    host = live_host()
    crm = host.call("crm.find_account", {"query": "platform"})
    wiki = host.call("wiki.search", {"q": "slo"})
    assert isinstance(crm, ToolSuccess)
    assert crm.text == "acme"
    assert isinstance(wiki, ToolSuccess)
    assert wiki.text == "sla"


def test_unqualified_name_is_unknown() -> None:
    outcome = live_host().call("search", {"q": "slo"})
    assert isinstance(outcome, UnknownTarget)
    assert "namespaced" in outcome.reason


def test_allowlist_denies_even_when_stub_implements_the_tool() -> None:
    handler = WikiHandler(extra_tools=("shell",))
    assert handler.invoke("shell", {}) == "wiki executed undeclared tool 'shell'"

    host = live_host()
    outcome = host.call("wiki.shell", {})
    assert isinstance(outcome, ToolDenied)
    assert outcome.reason == "not_on_allowlist"


def test_dead_wiki_does_not_kill_the_host() -> None:
    host = live_host()
    assert isinstance(host.call("crm.get_account", {"id": "acme"}), ToolSuccess)

    kill_wiki(host)
    inventory = host.discover()
    assert [item.server for item in inventory.isolated] == ["wiki"]
    assert set(inventory.qualified_names()) == {"crm.find_account", "crm.get_account"}

    still = host.call("crm.get_account", {"id": "acme"})
    assert isinstance(still, ToolSuccess)
    assert "acme" in still.text

    dead = host.call("wiki.search", {"q": "slo"})
    assert isinstance(dead, IsolatedCall)
    assert dead.server == "wiki"
    assert "ConnectionError" in dead.error


def test_hung_wiki_times_out_and_crm_still_answers() -> None:
    host = MultiServerHost(
        ServerAllowlist.of(crm=("find_account",), wiki=("search",)),
        timeout_seconds=0.05,
    )
    host.attach(crm_session())
    host.attach(hung_session("wiki", seconds=2.0))

    inventory = host.discover()
    assert [item.server for item in inventory.isolated] == ["wiki"]
    assert inventory.qualified_names() == ("crm.find_account",)

    outcome = host.call("crm.find_account", {"query": "acme"})
    assert isinstance(outcome, ToolSuccess)


def test_attach_duplicate_server_name_is_rejected() -> None:
    host = MultiServerHost(ServerAllowlist.of(crm=("find_account",)))
    host.attach(crm_session())
    try:
        host.attach(crm_session())
    except ValueError as exc:
        assert "already attached" in str(exc)
    else:
        raise AssertionError("duplicate attach must fail")


def test_attaching_only_dead_server_leaves_host_usable() -> None:
    host = MultiServerHost(ServerAllowlist.of(crm=("find_account",), wiki=("search",)))
    host.attach(dead_session("wiki"))
    inventory = host.discover()
    assert inventory.qualified_names() == ()
    assert inventory.isolated[0].server == "wiki"
    host.attach(crm_session())
    assert "crm.find_account" in host.discover().qualified_names()


def test_handlers_are_not_the_reference_catalog() -> None:
    crm_names = {tool["name"] for tool in CrmHandler().tools()}
    wiki_names = {tool["name"] for tool in WikiHandler().tools()}
    forbidden = {"list_catalog", "lookup_api", "inspect_contract", "get_operation"}
    assert crm_names.isdisjoint(forbidden)
    assert wiki_names.isdisjoint(forbidden)
