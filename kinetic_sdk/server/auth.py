"""Multi-user RBAC & bearer token authentication for Gow Server.

Supports three modes seamlessly:
1. **Open local mode** (no ``auth_token`` and no ``users``): all local calls
   act as ``role="admin"``.
2. **Single-token mode** (``--auth-token`` / ``GOW_AUTH_TOKEN``): legacy mode,
   valid token authenticates as ``role="admin"``.
3. **Multi-user RBAC mode** (``--users-file`` or ``GOW_USERS_JSON``): maps
   bearer tokens to ``{"user": "...", "role": "admin" | "developer" | "viewer"}``.

Role hierarchy:
* ``viewer`` (level 1): read-only access to sessions, files, diff, search,
  analytics, export, subagents, jobs list, LSP read queries.
* ``developer`` (level 2): everything in ``viewer`` + chat prompts, approvals,
  file writes, git stage/commit/PR, terminal/PTY, background jobs, CI bot, uploads.
* ``admin`` (level 3): everything in ``developer`` + settings update, hooks update,
  workspace switching, skills install/delete, integrations test, user listing.
"""

from __future__ import annotations

import hmac
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROLE_LEVELS: dict[str, int] = {
    "viewer": 1,
    "developer": 2,
    "admin": 3,
}


@dataclass(frozen=True)
class AuthIdentity:
    """Resolved caller identity for an authenticated request."""

    user: str
    role: str = "admin"
    authenticated: bool = True

    def has_role(self, required: str) -> bool:
        return ROLE_LEVELS.get(self.role, 0) >= ROLE_LEVELS.get(required, 99)

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "user": self.user,
            "role": self.role,
            "authenticated": self.authenticated,
        }


@dataclass(frozen=True)
class UserTokenRecord:
    """Stored token -> identity mapping (token never returned in public views)."""

    user: str
    role: str
    token: str


class RBACAuthenticator:
    """Constant-time token verifier supporting single-token and multi-user RBAC."""

    def __init__(
        self,
        *,
        auth_token: str | None = None,
        users: list[UserTokenRecord] | None = None,
    ) -> None:
        self._records: list[UserTokenRecord] = []
        if auth_token:
            self._records.append(
                UserTokenRecord(user="owner", role="admin", token=auth_token)
            )
        for rec in users or []:
            if rec.token and rec.role in ROLE_LEVELS:
                self._records.append(rec)

    @property
    def enabled(self) -> bool:
        return bool(self._records)

    def verify(self, candidate: str) -> AuthIdentity | None:
        """Verify *candidate* token and return :class:`AuthIdentity` or ``None``."""
        if not self._records:
            return AuthIdentity(user="local", role="admin", authenticated=True)
        if not candidate:
            return None
        for rec in self._records:
            if hmac.compare_digest(candidate, rec.token):
                return AuthIdentity(user=rec.user, role=rec.role, authenticated=True)
        return None

    def list_public_users(self) -> list[dict[str, str]]:
        """Return redacted user/role roster (never exposes tokens)."""
        return [{"user": r.user, "role": r.role} for r in self._records]


def load_rbac_users(
    *,
    users_file: Path | None = None,
    env_var: str = "GOW_USERS_JSON",
) -> list[UserTokenRecord]:
    """Load multi-user RBAC records from JSON file or ``GOW_USERS_JSON`` env."""
    raw_text: str | None = None
    if users_file is not None and users_file.is_file():
        raw_text = users_file.read_text(encoding="utf-8")
    elif os.environ.get(env_var, "").strip():
        raw_text = os.environ[env_var].strip()
    if not raw_text:
        return []
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        return []

    items: list[Any]
    if isinstance(parsed, list):
        items = parsed
    elif isinstance(parsed, dict) and isinstance(parsed.get("users"), list):
        items = parsed["users"]
    else:
        return []

    records: list[UserTokenRecord] = []
    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            continue
        token = str(entry.get("token") or "").strip()
        if not token:
            continue
        role = str(entry.get("role") or "developer").strip().lower()
        if role not in ROLE_LEVELS:
            role = "developer"
        user = str(entry.get("user") or entry.get("username") or f"user-{idx + 1}").strip()[:64]
        records.append(UserTokenRecord(user=user, role=role, token=token))
    return records
