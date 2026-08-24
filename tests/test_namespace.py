from __future__ import annotations

import pytest

from mcp_host_multiserver.namespace import (
    NamespaceError,
    parse_qualified,
    qualify,
    validate_server_name,
)


def test_qualify_joins_server_and_tool() -> None:
    assert qualify("crm", "find_account") == "crm.find_account"


def test_parse_requires_exactly_one_dot() -> None:
    parsed = parse_qualified("wiki.search")
    assert parsed.server == "wiki"
    assert parsed.tool == "search"


@pytest.mark.parametrize(
    "value",
    ["search", "crm", "crm.find.account", "", ".", "crm.", ".search"],
)
def test_unqualified_or_malformed_names_fail(value: str) -> None:
    with pytest.raises(NamespaceError):
        parse_qualified(value)


def test_qualified_names_are_canonicalized() -> None:
    parsed = parse_qualified("CRM.Find_account")
    assert parsed.qualified == "crm.find_account"


def test_server_name_rejects_uppercase_punctuation() -> None:
    with pytest.raises(NamespaceError):
        validate_server_name("Wiki_1")
