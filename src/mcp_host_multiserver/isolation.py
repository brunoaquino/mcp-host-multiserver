from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass, field
from typing import Generic, Literal, TypeVar

from mcp_host_multiserver.protocol import ServerSession
from mcp_host_multiserver.types import InitializeResult, ToolSpec

T = TypeVar("T")


@dataclass(frozen=True)
class Isolated:
    kind: Literal["isolated"] = field(default="isolated", init=False)
    server: str
    error: str


@dataclass(frozen=True)
class Healthy(Generic[T]):
    kind: Literal["healthy"] = field(default="healthy", init=False)
    value: T


Probe = Healthy[T] | Isolated


class IsolatedSession:
    """Run one server call. Exceptions and timeouts stay inside this boundary.

    A timeout returns control to the host. It does not kill the worker
    thread — that is a different blast radius (a process, a pod). Pretending
    otherwise would be a lie. See the ADR.
    """

    def __init__(self, session: ServerSession, timeout_seconds: float = 1.0) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be > 0")
        self._session = session
        self._timeout_seconds = timeout_seconds

    @property
    def name(self) -> str:
        return self._session.name

    @property
    def timeout_seconds(self) -> float:
        return self._timeout_seconds

    def initialize(self) -> Probe[InitializeResult]:
        return self._run(self._session.initialize)

    def list_tools(self) -> Probe[tuple[ToolSpec, ...]]:
        return self._run(self._session.list_tools)

    def call_tool(self, name: str, arguments: dict[str, object]) -> Probe[str]:
        return self._run(lambda: self._session.call_tool(name, arguments))

    def _run(self, fn: Callable[[], T]) -> Probe[T]:
        pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"mcp-{self.name}")
        try:
            future = pool.submit(_invoke, fn)
            try:
                return Healthy(value=future.result(timeout=self._timeout_seconds))
            except FuturesTimeout:
                return Isolated(
                    server=self.name,
                    error=f"timeout after {self._timeout_seconds:.3f}s",
                )
            except Exception as exc:  # noqa: BLE001 — isolation boundary
                return Isolated(server=self.name, error=_format_error(exc))
        finally:
            pool.shutdown(wait=False, cancel_futures=True)


def _invoke(fn: Callable[[], T]) -> T:
    return fn()


def _format_error(exc: BaseException) -> str:
    detail = str(exc).strip()
    name = type(exc).__name__
    if detail:
        return f"{name}: {detail}"
    return name
