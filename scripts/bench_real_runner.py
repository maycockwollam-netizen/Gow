#!/usr/bin/env python3
"""CLI entrypoint for ``BENCH_REAL_RUNNER`` (used by ``scripts/run_baseline.py``)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kpi_sdk.bench.real_runner import run_real_task


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: bench_real_runner.py <task_root>", file=sys.stderr)
        return 2
    task_root = Path(sys.argv[1])
    model = os.environ.get("MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    api_key = os.environ.get("API_KEY") or None
    api_base = os.environ.get("API_BASE") or None
    max_cost_raw = os.environ.get("MAX_COST_USD", "1.0").strip()
    try:
        max_cost = float(max_cost_raw) if max_cost_raw else 1.0
    except ValueError:
        max_cost = 1.0
    max_steps_raw = os.environ.get("MAX_STEPS", "").strip()
    max_steps = int(max_steps_raw) if max_steps_raw.isdigit() else None

    code, metrics = run_real_task(
        task_root,
        model=model,
        api_key=api_key,
        api_base=api_base,
        max_iterations=max_steps,
        max_cost_usd=max_cost,
    )
    print("BENCH_METRICS: " + json.dumps(metrics, ensure_ascii=False))
    if metrics.get("error"):
        print(str(metrics["error"]), file=sys.stderr)
    elif metrics.get("grader_output"):
        print(str(metrics["grader_output"]))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
