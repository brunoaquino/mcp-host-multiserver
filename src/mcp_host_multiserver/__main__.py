from __future__ import annotations

import argparse
from typing import assert_never

from mcp_host_multiserver.demo import kill_wiki, live_host
from mcp_host_multiserver.types import (
    CallOutcome,
    Inventory,
    IsolatedCall,
    ToolDenied,
    ToolSuccess,
    UnknownTarget,
)


def format_inventory(inventory: Inventory) -> list[str]:
    lines = [f"tools: {', '.join(inventory.qualified_names()) or '(none)'}"]
    if inventory.denied:
        dropped = ", ".join(f"{item.server}.{item.name}" for item in inventory.denied)
        lines.append(f"denied: {dropped}")
    if inventory.isolated:
        dead = ", ".join(f"{item.server} ({item.error})" for item in inventory.isolated)
        lines.append(f"isolated: {dead}")
    return lines


def format_call(outcome: CallOutcome) -> str:
    if isinstance(outcome, ToolSuccess):
        return f"ok {outcome.server}.{outcome.name}: {outcome.text}"
    if isinstance(outcome, ToolDenied):
        return f"denied {outcome.server}.{outcome.name}: {outcome.reason}"
    if isinstance(outcome, IsolatedCall):
        return f"isolated {outcome.server}.{outcome.name}: {outcome.error}"
    if isinstance(outcome, UnknownTarget):
        return f"unknown {outcome.qualified}: {outcome.reason}"
    assert_never(outcome)


def run_script() -> int:
    host = live_host()
    print("1. two live servers")
    for line in format_inventory(host.discover()):
        print(f"   {line}")

    print("2. namespaced calls")
    print(f"   {format_call(host.call('crm.find_account', {'query': 'platform'}))}")
    print(f"   {format_call(host.call('wiki.search', {'q': 'slo'}))}")

    print("3. allowlist holds")
    print(f"   {format_call(host.call('wiki.shell', {}))}")
    print(f"   {format_call(host.call('wiki.get_account', {'id': 'acme'}))}")

    kill_wiki(host)
    print("4. wiki is dead; host stays up")
    for line in format_inventory(host.discover()):
        print(f"   {line}")
    print(f"   {format_call(host.call('crm.get_account', {'id': 'acme'}))}")
    print(f"   {format_call(host.call('wiki.search', {'q': 'slo'}))}")
    print("   host still accepting work")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MCP host over two in-process servers. A dead plugin does not kill the host.",
    )
    parser.add_argument(
        "--script",
        action="store_true",
        help="Run the scripted proof: namespace, allowlist, then a dead wiki.",
    )
    parser.add_argument("--call", metavar="SERVER.TOOL", help="Call one namespaced tool.")
    parser.add_argument("--arg", action="append", default=[], metavar="KEY=VALUE")
    args = parser.parse_args(argv)

    if args.script:
        return run_script()

    host = live_host()
    if args.call:
        arguments: dict[str, object] = {}
        for pair in args.arg:
            if "=" not in pair:
                parser.error(f"--arg must be KEY=VALUE, got {pair!r}")
            key, value = pair.split("=", 1)
            arguments[key] = value
        print(format_call(host.call(args.call, arguments)))
        return 0

    for line in format_inventory(host.discover()):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
