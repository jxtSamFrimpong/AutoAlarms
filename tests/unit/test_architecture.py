"""Invariant 6: the core imports no cloud SDK and no provider."""

import ast
from pathlib import Path

CORE = Path(__file__).parents[2] / "src/autoalarms/core"
FORBIDDEN = ("boto3", "botocore", "google", "azure", "autoalarms.providers")


def test_core_imports_nothing_cloud_specific():
    modules = list(CORE.rglob("*.py"))
    assert modules
    for path in modules:
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            assert not [n for n in names if n.startswith(FORBIDDEN)], path.name
