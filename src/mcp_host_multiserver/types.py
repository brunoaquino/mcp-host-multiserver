from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Mapping


@dataclass(frozen=True)
class ToolSpec:
    """A tool as advertised by one MCP server — un-namespaced."""

    name: str
    description: str
    input_schema: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class NamespacedTool:
    """A tool the host is willing to expose: `{server}.{tool}`."""

    server: str
    name: str
    description: str
    input_schema: Mapping[str, object] = field(default_factory=dict)

    @property
    def qualified(self) -> str:
        return f"{self.server}.{self.name}"


@dataclass(frozen=True)
class DeniedTool:
    """Advertised by a server, dropped by the host allowlist."""

    server: str
    name: str
    reason: str


@dataclass(frozen=True)
class IsolatedServer:
    server: str
    error: str


@dataclass(frozen=True)
class Inventory:
    """Fresh probe of every attached server."""

    tools: tuple[NamespacedTool, ...]
    denied: tuple[DeniedTool, ...]
    isolated: tuple[IsolatedServer, ...]

    def qualified_names(self) -> tuple[str, ...]:
        return tuple(tool.qualified for tool in self.tools)

    def tool(self, qualified: str) -> NamespacedTool | None:
        for item in self.tools:
            if item.qualified == qualified:
                return item
        return None


@dataclass(frozen=True)
class ToolSuccess:
    kind: Literal["ok"] = field(default="ok", init=False)
    server: str
    name: str
    text: str


@dataclass(frozen=True)
class ToolDenied:
    kind: Literal["denied"] = field(default="denied", init=False)
    server: str
    name: str
    reason: str


@dataclass(frozen=True)
class IsolatedCall:
    kind: Literal["isolated"] = field(default="isolated", init=False)
    server: str
    name: str
    error: str


@dataclass(frozen=True)
class UnknownTarget:
    kind: Literal["unknown"] = field(default="unknown", init=False)
    qualified: str
    reason: str


CallOutcome = ToolSuccess | ToolDenied | IsolatedCall | UnknownTarget


@dataclass(frozen=True)
class InitializeResult:
    protocol_version: str
    server_name: str
    server_version: str
