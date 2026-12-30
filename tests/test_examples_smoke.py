"""Smoke tests ensuring every example in ``examples/`` parses and resolves imports."""

from __future__ import annotations

import ast
import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = ROOT / "examples"


def _example_files() -> list[Path]:
    return sorted(EXAMPLES_DIR.glob("*.py"))


@pytest.mark.parametrize("path", _example_files(), ids=lambda p: p.name)
def test_example_parses_and_kinetic_imports_resolve(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("kinetic_sdk"):
            try:
                module = importlib.import_module(node.module)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{node.module}: {type(exc).__name__}: {exc}")
                continue
            for alias in node.names:
                if alias.name != "*" and not hasattr(module, alias.name):
                    errors.append(f"missing {alias.name!r} in {node.module}")
    assert not errors, f"{path.name} has broken imports:\n" + "\n".join(errors)


@pytest.mark.parametrize(
    ("filename", "expected_markers"),
    [
        ("02_server_and_structured_output.py", ["STRUCTURED:", '"score": 7']),
        ("session_server.py", ["TURN 1: first reply", "TURN 2: second reply"]),
    ],
)
def test_updated_server_examples_run(filename: str, expected_markers: list[str]) -> None:
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    proc = subprocess.run(
        [sys.executable, str(EXAMPLES_DIR / filename)],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"{filename} failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    for marker in expected_markers:
        assert marker in proc.stdout, f"Missing {marker!r} in output:\n{proc.stdout}"
