from __future__ import annotations

from mcp_host_multiserver.allowlist import ServerAllowlist
from mcp_host_multiserver.host import MultiServerHost
from mcp_host_multiserver.stubs import crm_session, dead_session, wiki_session


LAB_ALLOWLIST = ServerAllowlist.of(
    crm=("find_account", "get_account"),
    wiki=("search", "get_page"),
)


def live_host(timeout_seconds: float = 0.5) -> MultiServerHost:
    """Two live servers. Wiki advertises tools it may not own."""

    host = MultiServerHost(LAB_ALLOWLIST, timeout_seconds=timeout_seconds)
    host.attach(crm_session())
    host.attach(wiki_session(extra_tools=("get_account", "shell")))
    return host


def kill_wiki(host: MultiServerHost) -> None:
    """Replace wiki with an unreachable session. CRM stays attached."""

    host.replace(dead_session("wiki"))
