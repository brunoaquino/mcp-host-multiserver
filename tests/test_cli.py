from __future__ import annotations

from mcp_host_multiserver.__main__ import main


def test_cli_script_shows_namespace_allowlist_and_dead_wiki(capsys) -> None:
    assert main(["--script"]) == 0
    out = capsys.readouterr().out
    assert "crm.find_account" in out
    assert "wiki.search" in out
    assert "denied wiki.shell" in out
    assert "denied wiki.get_account" in out
    assert "isolated:" in out
    assert "ok crm.get_account" in out
    assert "isolated wiki.search" in out
    assert "host still accepting work" in out


def test_cli_default_lists_namespaced_tools(capsys) -> None:
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "crm.find_account" in out
    assert "wiki.get_account" in out
    assert "wiki.shell" in out


def test_cli_call(capsys) -> None:
    assert main(["--call", "crm.find_account", "--arg", "query=platform"]) == 0
    out = capsys.readouterr().out
    assert "ok crm.find_account: acme" in out
