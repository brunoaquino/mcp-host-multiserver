from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from mcp_host_multiserver.namespace import validate_server_name, validate_tool_name


@dataclass(frozen=True)
class ServerAllowlist:
    """Which server may expose which tool. Frozen at construction.

    There is no `add`, no `update`, and no constructor that reads a prompt.
    A server that advertises `shell` is talking to itself. The host decides.
    An unknown server name is deny-all.
    """

    _by_server: Mapping[str, frozenset[str]]

    def __init__(self, by_server: Mapping[str, frozenset[str] | set[str] | tuple[str, ...]]) -> None:
        cleaned: dict[str, frozenset[str]] = {}
        for server, tools in by_server.items():
            key = validate_server_name(server)
            names = frozenset(validate_tool_name(name) for name in tools)
            if not names:
                raise ValueError(f"allowlist for {key!r} must contain at least one tool")
            cleaned[key] = names
        if not cleaned:
            raise ValueError("allowlist must name at least one server")
        object.__setattr__(self, "_by_server", cleaned)

    @classmethod
    def of(cls, **servers: tuple[str, ...] | set[str] | frozenset[str]) -> ServerAllowlist:
        return cls(servers)

    def servers(self) -> frozenset[str]:
        return frozenset(self._by_server)

    def tools_for(self, server: str) -> frozenset[str]:
        return self._by_server.get(server.strip().lower(), frozenset())

    def allows(self, server: str, tool: str) -> bool:
        permitted = self._by_server.get(server.strip().lower())
        if permitted is None:
            return False
        return tool.strip().lower() in permitted
