# ADR 0001 — The host owns the surface

- Status: accepted
- Date: 2026-08-24
- Author: Bruno Carvalho de Aquino

## Context

MCP arrived as a server story: write a process, publish tools, attach it
to a host. That is the plugin. The product is the host — the process
that decides which servers exist, what their tools are called, and what
happens when one of them dies.

A neighbouring repository already covers the server side:

- [`mcp-server-reference`](https://github.com/brunoaquino/mcp-server-reference)
  is one governed MCP *server*: a small catalog, a contract, a deny-list.
  It is a plugin surface. This repository does not copy it.

The missing piece is the other side of the socket: **one host, two
servers, a policy that is not the union of whatever they advertise.**

Without that, three things go wrong:

1. Two servers ship a tool named `search`. The host flattens the list
   and the model calls the wrong one.
2. A server advertises `shell` or a peer's `get_account`. The host
   forwards the advertisement. The plugin wrote the policy.
3. One server is unreachable. `list_tools` raises and the host process
   dies with it. That is a single crash domain with extra labels.

## Decision

1. The host talks to **two** MCP sessions. Tools leave the host as
   `{server}.{tool}`. An unqualified name is a client error.
2. `ServerAllowlist` is frozen at construction and keyed by server.
   A server that is not listed is deny-all. There is no `add`.
   Advertisements that miss the allowlist are recorded as `DeniedTool`
   and never become callable names.
3. Every session call goes through `IsolatedSession`. Exceptions and
   timeouts become `Isolated` / `IsolatedCall`. `BaseException` is not
   swallowed — `KeyboardInterrupt` and `SystemExit` still stop the
   process.
4. Servers in this lab are in-process JSON-RPC stubs
   (`initialize`, `tools/list`, `tools/call`). No official SDK, no
   socket, no paid model. The message shape is the contract; stdio is
   a transport you can add later.
5. The stubs are a CRM and a wiki. They are not an OpenAPI catalog and
   they do not implement `mcp-server-reference`.

A timeout returns control to the host. It does **not** kill the worker
thread. Real blast-radius isolation for a runaway native call is a
subprocess or a pod — that is a platform decision, not this library.

`mcp-security-gateway` (a later repo) is the proxy in front of MCP:
auth, audit, a different box. This host is the composition root.

## Consequences

- `crm.find_account` and `wiki.search` can coexist. The namespace is
  the product surface.
- Wiki can advertise `shell` and `get_account`. The host drops both.
  Calling them is `ToolDenied`, even if the stub would have run them.
- Wiki can die. `discover()` still returns CRM tools. The next
  `crm.get_account` still runs. That is the proof this repo exists
  to make.
- This is not a process supervisor. Thread timeout is control flow,
  not a cgroup kill.
- This is not a clone of the reference server. If you need a governed
  catalog plugin, use that repository and attach it *as* a server.
- No success-rate, latency, or dollar figure is published. The tests
  are the measurement.
