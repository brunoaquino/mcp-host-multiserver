from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "mcp_host_multiserver"

# This repo is a host. Those libraries belong to other theses.
FORBIDDEN = frozenset(
    {
        "mcp",
        "mcp_server_reference",
        "langgraph",
        "langchain",
        "langchain_core",
        "langchain_openai",
        "openai",
        "anthropic",
        "boto3",
        "botocore",
        "httpx",
        "requests",
        "aiohttp",
    }
)


def _imported_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_package_does_not_import_sdks_or_paid_clients() -> None:
    leaked: list[str] = []
    for path in ROOT.rglob("*.py"):
        found = _imported_roots(path) & FORBIDDEN
        if found:
            leaked.append(f"{path.relative_to(ROOT)}: {sorted(found)}")
    assert leaked == []


def test_tests_do_not_import_paid_clients() -> None:
    tests = Path(__file__).resolve().parent
    leaked: list[str] = []
    for path in tests.rglob("*.py"):
        found = _imported_roots(path) & FORBIDDEN
        if found:
            leaked.append(f"{path.name}: {sorted(found)}")
    assert leaked == []


def test_source_does_not_clone_the_reference_server() -> None:
    forbidden_tokens = (
        "list_catalog",
        "lookup_api",
        "inspect_contract",
        "DENY.md",
        "CONTRACT.md",
    )
    leaked: list[str] = []
    for path in ROOT.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in forbidden_tokens:
            if token in text:
                leaked.append(f"{path.name}: {token}")
    assert leaked == []
