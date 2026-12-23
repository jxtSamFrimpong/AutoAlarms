"""Invariant 6: the core and the messages import no cloud SDK and no provider."""

import ast
from pathlib import Path

SOURCE = Path(__file__).parents[2] / "src/autoalarms"
FORBIDDEN = ("boto3", "botocore", "google", "azure", "autoalarms.providers")


def test_core_and_notify_import_nothing_cloud_specific():
    modules = [p for d in ("core", "notify") for p in (SOURCE / d).rglob("*.py")]
    assert modules
    for path in modules:
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            assert not [n for n in names if n.startswith(FORBIDDEN)], path.name
