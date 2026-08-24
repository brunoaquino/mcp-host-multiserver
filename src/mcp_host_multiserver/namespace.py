from __future__ import annotations

import re
from dataclasses import dataclass

_SERVER = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
_TOOL = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class NamespaceError(ValueError):
    """Unqualified or malformed `{server}.{tool}` name."""


@dataclass(frozen=True)
class QualifiedName:
    server: str
    tool: str

    @property
    def qualified(self) -> str:
        return f"{self.server}.{self.tool}"


def validate_server_name(name: str) -> str:
    cleaned = name.strip().lower()
    if not _SERVER.match(cleaned):
        raise NamespaceError(
            f"invalid server name {name!r}; expected [a-z][a-z0-9-]*"
        )
    return cleaned


def validate_tool_name(name: str) -> str:
    cleaned = name.strip().lower()
    if not _TOOL.match(cleaned):
        raise NamespaceError(
            f"invalid tool name {name!r}; expected [a-z][a-z0-9_]*"
        )
    return cleaned


def parse_qualified(value: str) -> QualifiedName:
    """Require exactly one dot. `search` is not a name. `a.b.c` is not a name."""

    raw = value.strip()
    if not raw:
        raise NamespaceError("empty tool name")
    if raw.count(".") != 1:
        raise NamespaceError(
            f"{value!r} is not namespaced; expected exactly '{{server}}.{{tool}}'"
        )
    server_raw, tool_raw = raw.split(".", 1)
    return QualifiedName(
        server=validate_server_name(server_raw),
        tool=validate_tool_name(tool_raw),
    )


def qualify(server: str, tool: str) -> str:
    return QualifiedName(
        server=validate_server_name(server),
        tool=validate_tool_name(tool),
    ).qualified
