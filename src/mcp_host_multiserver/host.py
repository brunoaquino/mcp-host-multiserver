from __future__ import annotations

from mcp_host_multiserver.allowlist import ServerAllowlist
from mcp_host_multiserver.isolation import Isolated, IsolatedSession
from mcp_host_multiserver.namespace import NamespaceError, parse_qualified, validate_server_name
from mcp_host_multiserver.protocol import ServerSession
from mcp_host_multiserver.types import (
    CallOutcome,
    DeniedTool,
    Inventory,
    IsolatedCall,
    IsolatedServer,
    NamespacedTool,
    ToolDenied,
    ToolSuccess,
    UnknownTarget,
)


class MultiServerHost:
    """MCP host: attach servers, namespace tools, enforce the allowlist.

    The host is the product. A server is a plugin. One dead plugin is an
    `IsolatedServer`, not a process crash.
    """

    def __init__(
        self,
        allowlist: ServerAllowlist,
        timeout_seconds: float = 1.0,
    ) -> None:
        self._allowlist = allowlist
        self._timeout_seconds = timeout_seconds
        self._sessions: dict[str, IsolatedSession] = {}

    @property
    def allowlist(self) -> ServerAllowlist:
        return self._allowlist

    def attached(self) -> tuple[str, ...]:
        return tuple(self._sessions)

    def attach(self, session: ServerSession) -> None:
        name = validate_server_name(session.name)
        if name in self._sessions:
            raise ValueError(f"server {name!r} is already attached")
        isolated = IsolatedSession(session, timeout_seconds=self._timeout_seconds)
        isolated.initialize()
        self._sessions[name] = isolated

    def detach(self, name: str) -> None:
        key = name.strip().lower()
        self._sessions.pop(key, None)

    def replace(self, session: ServerSession) -> None:
        self.detach(session.name)
        self.attach(session)

    def discover(self) -> Inventory:
        tools: list[NamespacedTool] = []
        denied: list[DeniedTool] = []
        isolated: list[IsolatedServer] = []

        for name, session in self._sessions.items():
            probe = session.list_tools()
            if isinstance(probe, Isolated):
                isolated.append(IsolatedServer(server=probe.server, error=probe.error))
                continue
            for spec in probe.value:
                if not self._allowlist.allows(name, spec.name):
                    denied.append(
                        DeniedTool(
                            server=name,
                            name=spec.name,
                            reason="not_on_allowlist",
                        )
                    )
                    continue
                tools.append(
                    NamespacedTool(
                        server=name,
                        name=spec.name,
                        description=spec.description,
                        input_schema=spec.input_schema,
                    )
                )
        return Inventory(
            tools=tuple(tools),
            denied=tuple(denied),
            isolated=tuple(isolated),
        )

    def call(self, qualified: str, arguments: dict[str, object] | None = None) -> CallOutcome:
        try:
            target = parse_qualified(qualified)
        except NamespaceError as exc:
            return UnknownTarget(qualified=qualified, reason=str(exc))

        if not self._allowlist.allows(target.server, target.tool):
            return ToolDenied(
                server=target.server,
                name=target.tool,
                reason="not_on_allowlist",
            )

        session = self._sessions.get(target.server)
        if session is None:
            return UnknownTarget(
                qualified=target.qualified,
                reason=f"server {target.server!r} is not attached",
            )

        probe = session.call_tool(target.tool, dict(arguments or {}))
        if isinstance(probe, Isolated):
            return IsolatedCall(
                server=target.server,
                name=target.tool,
                error=probe.error,
            )
        return ToolSuccess(server=target.server, name=target.tool, text=probe.value)
