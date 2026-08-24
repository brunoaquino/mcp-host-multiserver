from __future__ import annotations

import pytest

from mcp_host_multiserver.allowlist import ServerAllowlist
from mcp_host_multiserver.namespace import NamespaceError


def test_allows_only_listed_tools_for_listed_server() -> None:
    policy = ServerAllowlist.of(crm=("find_account", "get_account"), wiki=("search",))
    assert policy.allows("crm", "find_account")
    assert not policy.allows("crm", "search")
    assert not policy.allows("wiki", "find_account")
    assert not policy.allows("ops", "search")


def test_unknown_server_is_deny_all() -> None:
    policy = ServerAllowlist.of(crm=("find_account",))
    assert policy.tools_for("wiki") == frozenset()
    assert policy.allows("wiki", "search") is False


def test_empty_policy_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least one server"):
        ServerAllowlist({})


def test_empty_server_entry_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least one tool"):
        ServerAllowlist({"crm": frozenset()})


def test_invalid_names_are_rejected() -> None:
    with pytest.raises(NamespaceError):
        ServerAllowlist.of(**{"crm.prod": ("find_account",)})  # type: ignore[arg-type]


def test_allowlist_has_no_add() -> None:
    policy = ServerAllowlist.of(crm=("find_account",))
    assert not hasattr(policy, "add")
    assert not hasattr(policy, "update")
