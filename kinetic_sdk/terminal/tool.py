"""Shell execution tool: run a command under hard, explicit bounds.

An agent that cannot run commands cannot check its own work (tests, builds,
linters), so this tool is the counterpart of the verification loop. It is
deliberately narrow:

* **argv, never ``shell=True``** — the command string is handed to
  ``/bin/sh -lc`` as an argument, so Python never parses it.
* **cwd is confined** to the tool's root; ``..`` escapes are rejected after
  resolution (symlink-safe).
* **hard timeout** — the process runs in its own session and the whole group
  is SIGKILLed on expiry, so a hung ``pytest`` cannot wedge the loop.
* **bounded output** — head+tail truncation, because a noisy build must not
  be able to blow the context window.
* **no retries by default** — a command may have side effects, so
  ``idempotent = False`` and the agent never silently re-runs it.
* **optional container isolation** — pass ``image=`` to run through the
  Docker Engine wrapper in :mod:`kinetic_sdk.docker` (no network, read-only
  root filesystem, no capabilities) instead of on the host.

Permission is still decided by the agent's ``PermissionPolicy``: this tool is
``DESTRUCTIVE`` + ``LOCAL``/``FILESYSTEM``, so a deny-by-default policy
rejects it until the caller allow-lists ``run_shell``.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kinetic_sdk.docker import docker_run_wrapper
from kinetic_sdk.tool.base import (
    Tool,
    ToolCapability,
    ToolExecutionPolicy,
    ToolFailureCategory,
    ToolResult,
    ToolRiskLevel,
)

__all__ = ["DEFAULT_MAX_OUTPUT_CHARS", "DEFAULT_TIMEOUT_SECONDS", "TerminalTool"]

#: Commands get two minutes by default: long enough for a real test suite,
#: short enough that a wedged command does not stall a run.
DEFAULT_TIMEOUT_SECONDS = 120.0
#: Keep roughly 10k tokens of output (head+tail) in the tool result.
DEFAULT_MAX_OUTPUT_CHARS = 20_000
#: Refuse absurd command strings before they reach a shell.
MAX_COMMAND_CHARS = 8_000
#: Above this the shell itself is treated as misconfigured.
MAX_TIMEOUT_SECONDS = 3_600.0


@dataclass(frozen=True)
class _Completed:
    exit_code: int
    output: str
    timed_out: bool
    duration_seconds: float


class TerminalTool(Tool):
    """Run one shell command inside a confined root, with timeout + output cap."""

    name: str = "run_shell"
    description: str = (
        "Run a shell command and return its combined stdout/stderr plus the exit "
        "code. Use it to build, test or lint your work (e.g. 'pytest -q'). The "
        "command runs with a hard timeout and its output is truncated; a non-zero "
        "exit code is reported as an error."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The command line to run, e.g. 'pytest -q tests/test_x.py'.",
            },
            "cwd": {
                "type": "string",
                "description": "Working directory, relative to the workspace root (default: root).",
            },
            "timeout_seconds": {
                "type": "number",
                "description": "Wall-clock limit for this command (default 120, max 3600).",
            },
        },
        "required": ["command"],
    }

    risk_level: ToolRiskLevel = ToolRiskLevel.DESTRUCTIVE
    capabilities: frozenset[ToolCapability] = frozenset(
        {ToolCapability.LOCAL, ToolCapability.FILESYSTEM}
    )
    execution_policy: ToolExecutionPolicy = ToolExecutionPolicy(
        # The tool enforces its own timeout per call (and kills the process
        # group); a slightly larger agent-side timeout guarantees the tool gets
        # to report instead of being abandoned mid-kill.
        timeout_seconds=DEFAULT_TIMEOUT_SECONDS + 15.0,
        circuit_breaker_threshold=3,
    )
    #: Every call is a fresh process with no shared mutable state.
    thread_safe: bool = True
    #: Commands may have side effects: never silently re-run one.
    idempotent: bool = False

    def __init__(
        self,
        root: str | os.PathLike[str] = ".",
        *,
        image: str | None = None,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        max_output_chars: int = DEFAULT_MAX_OUTPUT_CHARS,
        env: dict[str, str] | None = None,
        shell: str = "/bin/sh",
        memory_limit: str | None = None,
        cpu_limit: float | None = None,
        pids_limit: int | None = None,
    ) -> None:
        """Create the tool.

        Args:
            root: Directory every ``cwd`` is resolved inside (default: cwd).
            image: Run commands inside a fresh container from this image via
                :func:`kinetic_sdk.docker.docker_run_wrapper` instead of the
                host. ``None`` runs on the host.
            timeout_seconds: Default per-command wall-clock limit (> 0).
            max_output_chars: Head+tail cap for the returned output
                (``0`` disables truncation).
            env: Extra environment variables for the child process.
            shell: Shell used for ``-lc`` (tests use a different one rarely).
            memory_limit: Optional Docker memory limit (e.g. ``"4g"``).
            cpu_limit: Optional Docker CPU core limit (e.g. ``2.0``).
            pids_limit: Optional Docker process count limit.
        """
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if max_output_chars < 0:
            raise ValueError("max_output_chars must be >= 0 (0 disables the cap)")
        self.root = Path(root).expanduser().resolve()
        self.image = image
        self.timeout_seconds = float(timeout_seconds)
        self.max_output_chars = max_output_chars
        self.env = dict(env or {})
        self.shell = shell
        self.memory_limit = memory_limit
        self.cpu_limit = cpu_limit
        self.pids_limit = pids_limit

    # --- Tool API -------------------------------------------------------

    def execute(  # type: ignore[override]
        self,
        *,
        command: str,
        cwd: str | None = None,
        timeout_seconds: float | None = None,
        idempotency_key: str | None = None,
    ) -> ToolResult:
        """Run *command* in *cwd* and return exit code + combined output."""
        if not isinstance(command, str) or not command.strip():
            return ToolResult(
                error="command must be a non-empty string",
                failure_category=ToolFailureCategory.RECOVERABLE_INPUT,
            )
        if len(command) > MAX_COMMAND_CHARS:
            return ToolResult(
                error=f"command is too long ({len(command)} > {MAX_COMMAND_CHARS} chars)",
                failure_category=ToolFailureCategory.RECOVERABLE_INPUT,
            )
        try:
            workdir = self._resolve_cwd(cwd)
        except ValueError as exc:
            return ToolResult(error=str(exc), failure_category=ToolFailureCategory.RECOVERABLE_INPUT)
        timeout = self._resolve_timeout(timeout_seconds)
        if timeout is None:
            return ToolResult(
                error=f"timeout_seconds must be > 0 and <= {MAX_TIMEOUT_SECONDS}",
                failure_category=ToolFailureCategory.RECOVERABLE_INPUT,
            )

        completed = self._run(command, workdir, timeout)
        output = self._cap(completed.output)
        metadata = {
            "command": command,
            "cwd": str(workdir),
            "exit_code": completed.exit_code,
            "timed_out": completed.timed_out,
            "duration_seconds": completed.duration_seconds,
            "container_image": self.image,
        }
        if completed.timed_out:
            return ToolResult(
                error=(
                    f"command timed out after {timeout:g}s and was killed "
                    f"(process group); partial output below"
                ),
                output=output,
                metadata=metadata,
                failure_category=ToolFailureCategory.TRANSIENT,
                duration_seconds=completed.duration_seconds,
            )
        if completed.exit_code != 0:
            return ToolResult(
                error=f"command exited with code {completed.exit_code}",
                output=output,
                metadata=metadata,
                failure_category=ToolFailureCategory.RECOVERABLE_INPUT,
                duration_seconds=completed.duration_seconds,
            )
        return ToolResult(
            output=output,
            metadata=metadata,
            duration_seconds=completed.duration_seconds,
        )

    # --- internals ------------------------------------------------------

    def _resolve_cwd(self, cwd: str | None) -> Path:
        candidate = (self.root / cwd).resolve() if cwd else self.root
        if candidate != self.root and self.root not in candidate.parents:
            raise ValueError(f"cwd {cwd!r} escapes the workspace root {self.root}")
        if not candidate.is_dir():
            raise ValueError(f"cwd {cwd!r} is not a directory")
        return candidate

    def _resolve_timeout(self, timeout_seconds: float | None) -> float | None:
        timeout = self.timeout_seconds if timeout_seconds is None else float(timeout_seconds)
        if timeout <= 0 or timeout > MAX_TIMEOUT_SECONDS:
            return None
        return timeout

    def _argv(self, command: str) -> list[str]:
        argv = [self.shell, "-lc", command]
        if self.image is not None:
            argv = docker_run_wrapper(
                self.image,
                workdir="/workspace",
                volumes=[f"{self.root}:/workspace"],
                memory_limit=self.memory_limit,
                cpu_limit=self.cpu_limit,
                pids_limit=self.pids_limit,
            ) + argv
        return argv

    def _run(self, command: str, workdir: Path, timeout: float) -> _Completed:
        env = {**os.environ, **self.env}
        started = time.perf_counter()
        process = subprocess.Popen(
            self._argv(command),
            cwd=str(workdir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            env=env,
            start_new_session=True,  # own process group: killpg takes children too
        )
        timed_out = False
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            self._kill(process)
            output, _ = process.communicate()
        return _Completed(
            exit_code=process.returncode if process.returncode is not None else -1,
            output=output or "",
            timed_out=timed_out,
            duration_seconds=time.perf_counter() - started,
        )

    @staticmethod
    def _kill(process: subprocess.Popen[str]) -> None:
        """SIGKILL the whole process group (children included), best effort."""
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):  # pragma: no cover - race
            process.kill()

    def _cap(self, output: str) -> str:
        if self.max_output_chars <= 0 or len(output) <= self.max_output_chars:
            return output
        head = self.max_output_chars // 2
        tail = self.max_output_chars - head
        omitted = len(output) - self.max_output_chars
        return (
            output[:head]
            + f"\n... [truncated: {omitted} of {len(output)} chars omitted] ...\n"
            + output[-tail:]
        )
