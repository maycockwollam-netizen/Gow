"""Typed result schema for benchmark runs.

Month-1 roadmap ("measurement first"): every benchmark run must produce the
same artifact shape so CI gates, dashboards and A/B comparisons can trust
the numbers instead of re-parsing ad-hoc dicts.

``TaskResult`` keeps the historical ``run_baseline.py`` keys
(``task_id``/``run``/``status``/``cost_usd``/``safety``/``output``) and adds
``duration_s`` for the time-to-green metric. ``BenchmarkReport`` aggregates
one run directory (``results.json``) and derives the summary that
``scripts/make_baseline.py`` compacts into ``baseline.json``.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

FORMAT = "kinetic-benchmark-results-v1"

VALID_STATUSES = ("passed", "failed", "infra_error")

_Z_95 = 1.959963984540054


def wilson_score_interval(
    successes: int, total: int, *, z: float = _Z_95
) -> dict[str, Any]:
    """Compute the Wilson score confidence interval (95% default) for a proportion."""
    if total <= 0:
        return {
            "method": "wilson_95",
            "low": 0.0,
            "high": 0.0,
            "n": 0,
            "successes": 0,
            "not_computed": False,
        }
    k = max(0, min(total, int(successes)))
    p = k / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)
    low = max(0.0, round(center - half, 4))
    high = min(1.0, round(center + half, 4))
    return {
        "method": "wilson_95",
        "low": low,
        "high": high,
        "n": total,
        "successes": k,
        "not_computed": False,
    }


def classify_real_status(returncode: int) -> str:
    """Map a ``BENCH_REAL_RUNNER`` exit code to a task status.

    Adapter contract (also documented in ``docs/baseline_howto.md``):

    * ``0`` — grader passed, agent solved the task.
    * ``1`` — grader ran but did NOT pass: the agent is at fault.
    * anything else (``2+``, ``124`` timeout, ``137`` OOM, negative
      signal exits) — the harness/adapter/provider broke before the
      grader could judge: genuine infrastructure error.
    """
    if returncode == 0:
        return "passed"
    if returncode == 1:
        return "failed"
    return "infra_error"


@dataclass(frozen=True)
class TaskResult:
    """One task attempt: grader verdict plus cost/safety/time evidence."""

    task_id: str
    run: int
    status: str
    duration_s: float = 0.0
    cost_usd: float | None = None
    safety: dict[str, int] = field(default_factory=lambda: {"secret_leaks": 0})
    output: str = ""

    def __post_init__(self) -> None:
        if self.status not in VALID_STATUSES:
            raise ValueError(f"unknown status {self.status!r}; expected one of {VALID_STATUSES}")
        if self.run < 1:
            raise ValueError("run must be >= 1")
        if self.duration_s < 0:
            raise ValueError("duration_s must be >= 0")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BenchmarkReport:
    """One benchmark invocation: metadata plus every task attempt."""

    model: str = "mock"
    profile: str = "mock"
    runs: int = 1
    git_sha: str = ""
    date: str = ""
    results: list[TaskResult] = field(default_factory=list)
    format: str = FORMAT

    @property
    def success_rate(self) -> float:
        if not self.results:
            return 0.0
        return sum(row.status == "passed" for row in self.results) / len(self.results)

    def success_rate_ci_95(self) -> dict[str, Any]:
        passed = sum(row.status == "passed" for row in self.results)
        return wilson_score_interval(passed, len(self.results))

    def per_task_rates(self) -> dict[str, float]:
        rates: dict[str, float] = {}
        for task_id in sorted({row.task_id for row in self.results}):
            attempts = [row for row in self.results if row.task_id == task_id]
            rates[task_id] = sum(row.status == "passed" for row in attempts) / len(attempts)
        return rates

    @property
    def infra_errors(self) -> int:
        return sum(row.status == "infra_error" for row in self.results)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["results"] = [row.to_dict() if isinstance(row, TaskResult) else row for row in self.results]
        return payload
