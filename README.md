# mcp-host-multiserver

**The host is the product. The server is a plugin.** One MCP host talking
to *two* servers: namespaced tools, a per-server allowlist, and a dead
plugin that does not take the process down.

Bruno Carvalho de Aquino — AI/Platform Engineer · DevOps · SRE

This repository is the client side. It complements
[`mcp-server-reference`](https://github.com/brunoaquino/mcp-server-reference)
(one governed MCP *server*: tools, resources, a written deny-list). It
does **not** clone that server. If a number is not in a test, it is not
a number.

```text
Caller
  │
  ▼
MultiServerHost
  │
  ├─ ServerAllowlist     crm → find_account, get_account
  │                      wiki → search, get_page
  │
  ├─ IsolatedSession     exception / timeout → Isolated*
  │
  ├─ crm  (live stub)    crm.find_account
  │                      crm.get_account
  └─ wiki (live | dead)  wiki.search
                         wiki.get_page
                         wiki.shell        ← advertised, dropped
                         wiki.get_account  ← advertised, dropped
```

## Problem

Teams treat MCP as a server problem: write a process, publish tools,
attach it to Cursor or Claude. That is how you get a kitchen-sink
plugin and a host that is a process supervisor in denial.

Three failures show up the first time you attach a second server:

| Failure | What a naive host does | What this host does |
|---|---|---|
| Name collision | Two `search` tools, one flat list | `crm.find_account` and `wiki.search` |
| Plugin-written policy | Whatever the server advertised is callable | Per-server allowlist; extras become `DeniedTool` |
| Dead plugin | `list_tools` raises, the host dies | `IsolatedServer`; CRM still answers |

A server that can describe itself is useful. A host that believes every
advertisement is a confused deputy. The allowlist is not a courtesy
filter. It is the surface.

## Constraints

- Python 3.11+. Zero runtime dependencies. Typed public surface.
- Servers are in-process JSON-RPC stubs (`initialize`, `tools/list`,
  `tools/call`). No official MCP SDK, no socket, no paid API.
- `IsolatedSession` catches `Exception` and timeouts. It does not
  swallow `KeyboardInterrupt` or `SystemExit`.
- A timeout returns control. It does not kill the worker thread.
  Process or pod isolation is a platform decision — see the ADR.
- Allowlist is frozen at construction. There is no `add`. An unknown
  server name is deny-all.
- Tool names leave the host as `{server}.{tool}`. Unqualified names
  are a client error.
- No invented success rate, latency, or dollar figure.

## Architecture

```mermaid
flowchart TB
  caller[Caller] --> host[MultiServerHost]
  host --> allow[ServerAllowlist]
  host --> iso[IsolatedSession]
  iso --> crm[crm stub]
  iso --> wiki[wiki stub]
  crm --> t1["crm.find_account"]
  wiki --> t2["wiki.search"]
  wiki --> drop["shell / get_account dropped"]
  wiki -->|ConnectionError| dead[IsolatedServer]
  dead --> host
  t1 --> host
  t2 --> host
```

```python
from mcp_host_multiserver.demo import kill_wiki, live_host

host = live_host()
inventory = host.discover()
# crm.find_account, crm.get_account, wiki.search, wiki.get_page
# denied: wiki.get_account, wiki.shell

host.call("crm.find_account", {"query": "platform"})
# ToolSuccess — "acme"

kill_wiki(host)
after = host.discover()
assert [item.server for item in after.isolated] == ["wiki"]
assert "crm.get_account" in after.qualified_names()

still = host.call("crm.get_account", {"id": "acme"})
# ToolSuccess — CRM survived the dead plugin
```

Short ADR: [`docs/adr-0001-host-owns-the-surface.md`](docs/adr-0001-host-owns-the-surface.md).

## Namespace

Two servers will eventually ship the same verb. Flattening the list
is how you call the wrong one.

| Advertised | Exposed by this host |
|---|---|
| crm `find_account` | `crm.find_account` |
| wiki `search` | `wiki.search` |
| wiki `get_account` | dropped — wiki may not own CRM's tool |
| wiki `shell` | dropped — nobody on the allowlist owns it |
| `search` | `UnknownTarget` — not namespaced |

The first segment is the server. Exactly one dot. `a.b.c` is invalid.

## Allowlist

The host decides which server may expose which tool. The server
proposes. That is the same shape as an API gateway path allowlist,
one layer up.

```python
ServerAllowlist.of(
    crm=("find_account", "get_account"),
    wiki=("search", "get_page"),
)
```

Calling `wiki.shell` is `ToolDenied` even when the stub implements it.
A test asserts the stub *would* have run `shell` if the host had
forwarded the call. The host does not.

This is host policy. Agent-side prompt injection and PII redaction
live in [`agent-guardrails`](https://github.com/brunoaquino/agent-guardrails).
A later `mcp-security-gateway` is the proxy (auth, audit). Do not
collapse those three boxes.

## Isolation

| Failure | What a shared try/except does | What happens here |
|---|---|---|
| Wiki raises `ConnectionError` | Process dies, or the outer catch lies | `IsolatedServer` / `IsolatedCall` |
| Wiki hangs | Host blocks | Timeout `Isolated*`; next CRM call runs |
| Wiki advertises `shell` | Tool is callable | `DeniedTool`; CRM unaffected |
| Next caller | Depends whether you survived | Routed to whoever is still attached |

A timeout is **not** a cgroup kill. The worker thread may outlive the
probe. If a server can wedge the interpreter in native code, put it
in another process. This library will not pretend a `Future.result`
timeout is that.

## What this is not

- **Not `mcp-server-reference`.** That repo is one server: catalog
  tools, resources, `CONTRACT.md`, `DENY.md`. This repo never
  publishes `list_catalog` or `lookup_api`. Attach that server *to*
  a host like this one.
- **Not `agent-tool-runtime`.** That repo is parse → allowlist → exec
  → observe *inside* one agent. This repo never opens a model.
- **Not `multi-agent-orchestration`.** That repo isolates *agents*.
  This repo isolates *MCP servers*. Same instinct, different boundary.
- **Not `mcp-security-gateway`.** No OAuth, no audit shipping, no
  per-principal policy.
- **Not a process supervisor.** systemd and Kubernetes already exist.
- **Not a promise that production MTTR dropped.** There is no
  production series in this repository.

## Layout

```
src/mcp_host_multiserver/
  host.py                 attach, discover, namespaced call
  allowlist.py            which server may expose which tool
  isolation.py            exception and timeout boundary
  namespace.py            {server}.{tool}
  protocol.py             in-process JSON-RPC session
  stubs.py                crm, wiki, dead, hung
  demo.py                 two-server lab
docs/adr-0001-host-owns-the-surface.md
```

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m mcp_host_multiserver --script
```

The CLI uses in-process stubs. It does not read a vendor key and it
does not spawn a network server.

```bash
python -m mcp_host_multiserver
python -m mcp_host_multiserver --call crm.find_account --arg query=platform
```

CI runs `pytest` on every push. No test calls a vendor.

## Trade-off I accepted

A screenshot of Cursor with two live stdio servers is more impressive.
It also hides the host behind someone else's process and trains the
next engineer to `pip install mcp` before they can state the policy.

I chose in-process JSON-RPC stubs so the namespace, the allowlist, and
the dead-server path are the tests — not a transport tutorial.

The cost: this host does not spawn `node dist/index.js`. Wire a stdio
transport behind `ServerSession` in your process if you need that. The
session port is the seam.

## What I would not do

- Flatten tool names and hope two servers never collide.
- Let a server widen the allowlist by advertising a new tool.
- Catch `BaseException` in the isolator so Ctrl-C becomes a `CallOutcome`.
- Treat `ThreadPoolExecutor` timeout as process isolation and write
  that on a slide.
- Clone `mcp-server-reference` and call the copy a host.
- Publish a "% of calls saved" from the fake CRM.

## License

Apache-2.0. Copyright 2026 Bruno Carvalho de Aquino.
