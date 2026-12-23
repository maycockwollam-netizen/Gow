"""Terminal package: the shell-execution tool (bounded, cancel-safe)."""

from kinetic_sdk.terminal.tool import (
    DEFAULT_MAX_OUTPUT_CHARS,
    DEFAULT_TIMEOUT_SECONDS,
    TerminalTool,
)

__all__ = ["DEFAULT_MAX_OUTPUT_CHARS", "DEFAULT_TIMEOUT_SECONDS", "TerminalTool"]
