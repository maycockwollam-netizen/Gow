"""Interactive POSIX PTY session wrapper for the Gow WebSocket terminal."""

from __future__ import annotations

import errno
import os
import shutil
import signal
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

_POSIX_PTY_AVAILABLE = sys.platform != "win32"
fcntl: Any = None
pty: Any = None
termios: Any = None
if _POSIX_PTY_AVAILABLE:  # pragma: no branch
    try:
        import fcntl as _fcntl
        import pty as _pty
        import termios as _termios

        fcntl = _fcntl
        pty = _pty
        termios = _termios
    except ImportError:  # pragma: no cover - non-POSIX
        _POSIX_PTY_AVAILABLE = False

_MAX_WRITE_BYTES = 64 * 1024


def _default_shell() -> str:
    return shutil.which("bash") or "/bin/sh"


class PtySession:
    """Manages a single pseudo-terminal child shell bound to a workspace directory."""

    def __init__(
        self,
        cwd: Path,
        *,
        env: dict[str, str] | None = None,
        cols: int = 100,
        rows: int = 28,
    ) -> None:
        if not _POSIX_PTY_AVAILABLE or pty is None or fcntl is None or termios is None:
            raise RuntimeError("Interactive POSIX PTY is not supported on this platform")
        self.cwd = Path(cwd).expanduser().resolve()
        self.master_fd, slave_fd = pty.openpty()
        merged_env = {
            **os.environ,
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
            **(env or {}),
        }
        shell = _default_shell()
        self._closed = False
        try:
            self.resize(cols, rows)
            self._proc = subprocess.Popen(
                [shell, "-i"],
                cwd=str(self.cwd),
                env=merged_env,
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                start_new_session=True,
                close_fds=True,
            )
        except Exception:
            os.close(self.master_fd)
            raise
        finally:
            os.close(slave_fd)
        os.set_blocking(self.master_fd, False)

    def resize(self, cols: int, rows: int) -> None:
        """Update PTY window dimensions, clamped to safe bounds."""
        if self._closed or fcntl is None or termios is None:
            return
        safe_cols = max(10, min(400, int(cols)))
        safe_rows = max(4, min(120, int(rows)))
        winsize = struct.pack("HHHH", safe_rows, safe_cols, 0, 0)
        try:
            fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ, winsize)
        except OSError:
            pass

    def write(self, data: str) -> None:
        """Write UTF-8 terminal input bytes to the PTY master with bounded retries."""
        if self._closed or not data:
            return
        raw = data.encode("utf-8", errors="replace")[:_MAX_WRITE_BYTES]
        view = memoryview(raw)
        offset = 0
        attempts = 0
        while offset < len(raw) and attempts < 100:
            try:
                written = os.write(self.master_fd, view[offset:])
                if written <= 0:
                    break
                offset += written
            except BlockingIOError:
                attempts += 1
                time.sleep(0.005)
            except OSError:
                break

    def read_chunk(self, max_bytes: int = 4096) -> bytes:
        """Non-blocking read of available PTY output; returns ``b''`` when idle/EOF."""
        if self._closed:
            return b""
        try:
            return os.read(self.master_fd, max_bytes)
        except BlockingIOError:
            return b""
        except OSError as exc:
            if exc.errno in (errno.EIO, errno.EBADF, errno.EAGAIN):
                return b""
            raise

    def poll(self) -> int | None:
        """Return child exit code if exited, else ``None``."""
        return self._proc.poll()

    def close(self) -> None:
        """Idempotently terminate the shell process group and close the master FD."""
        if self._closed:
            return
        self._closed = True
        try:
            pgid = os.getpgid(self._proc.pid)
        except OSError:
            pgid = None
        if self._proc.poll() is None:
            try:
                if pgid is not None:
                    os.killpg(pgid, signal.SIGTERM)
                else:
                    self._proc.terminate()
            except OSError:
                pass
            deadline = time.monotonic() + 0.5
            while self._proc.poll() is None and time.monotonic() < deadline:
                time.sleep(0.02)
            if self._proc.poll() is None:
                try:
                    if pgid is not None:
                        os.killpg(pgid, signal.SIGKILL)
                    else:
                        self._proc.kill()
                except OSError:
                    pass
                try:
                    self._proc.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    pass
        try:
            os.close(self.master_fd)
        except OSError:
            pass


__all__ = ["PtySession"]
