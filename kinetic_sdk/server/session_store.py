"""SQLite-backed session persistence for the Gow web server."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any


class SqliteSessionStore:
    """Thread-safe SQLite (WAL) store for serialized ``SessionRecord`` dicts."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        id TEXT PRIMARY KEY,
                        updated_at TEXT NOT NULL,
                        payload TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_sessions_updated "
                    "ON sessions(updated_at DESC)"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS checkpoints (
                        id TEXT PRIMARY KEY,
                        session_id TEXT NOT NULL,
                        turn_index INTEGER NOT NULL,
                        prompt_preview TEXT NOT NULL,
                        tree_sha TEXT NOT NULL,
                        snapshot_kind TEXT NOT NULL,
                        items_json TEXT NOT NULL,
                        conversation_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_checkpoints_session "
                    "ON checkpoints(session_id, turn_index DESC)"
                )
                conn.commit()
            finally:
                conn.close()

    def load_all(self) -> list[dict[str, Any]]:
        """Return all stored session dicts ordered by ``updated_at DESC``."""
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT payload FROM sessions ORDER BY updated_at DESC"
                ).fetchall()
            finally:
                conn.close()
        out: list[dict[str, Any]] = []
        for (raw,) in rows:
            try:
                decoded = json.loads(raw)
                if isinstance(decoded, dict):
                    out.append(decoded)
            except (TypeError, json.JSONDecodeError):
                continue
        return out

    def upsert(self, session_dict: dict[str, Any]) -> None:
        """Atomically insert or update a single session record."""
        sid = str(session_dict.get("id") or "")
        if not sid:
            return
        updated_at = str(session_dict.get("updatedAt") or session_dict.get("updated_at") or "")
        payload = json.dumps(session_dict, ensure_ascii=False)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO sessions (id, updated_at, payload)
                    VALUES (?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        updated_at = excluded.updated_at,
                        payload = excluded.payload
                    """,
                    (sid, updated_at, payload),
                )
                conn.commit()
            finally:
                conn.close()

    def upsert_many(self, session_dicts: list[dict[str, Any]]) -> None:
        """Upsert multiple session records inside one transaction."""
        rows: list[tuple[str, str, str]] = []
        for item in session_dicts:
            if not isinstance(item, dict):
                continue
            sid = str(item.get("id") or "")
            if not sid:
                continue
            updated_at = str(item.get("updatedAt") or item.get("updated_at") or "")
            rows.append((sid, updated_at, json.dumps(item, ensure_ascii=False)))
        if not rows:
            return
        with self._lock:
            conn = self._connect()
            try:
                conn.executemany(
                    """
                    INSERT INTO sessions (id, updated_at, payload)
                    VALUES (?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        updated_at = excluded.updated_at,
                        payload = excluded.payload
                    """,
                    rows,
                )
                conn.commit()
            finally:
                conn.close()

    def delete(self, session_id: str) -> None:
        """Delete a session record by ID."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
                conn.commit()
            finally:
                conn.close()

    def migrate_from_json(self, json_path: Path) -> int:
        """One-time migration from legacy ``sessions.json`` when the DB is empty."""
        if not json_path.is_file():
            return 0
        with self._lock:
            conn = self._connect()
            try:
                count_row = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()
                if count_row and int(count_row[0]) > 0:
                    return 0
            finally:
                conn.close()
        try:
            raw = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0
        if not isinstance(raw, list):
            return 0
        valid = [item for item in raw if isinstance(item, dict) and item.get("id")]
        if valid:
            self.upsert_many(valid)
        try:
            backup = json_path.with_suffix(".json.bak")
            json_path.replace(backup)
        except OSError:
            pass
        return len(valid)

    # --- time-travel checkpoints ---------------------------------------

    def save_checkpoint(self, cp: dict[str, Any]) -> None:
        """Persist one pre-turn checkpoint (chat state + workspace tree ref)."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO checkpoints (
                        id, session_id, turn_index, prompt_preview,
                        tree_sha, snapshot_kind, items_json, conversation_json, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        tree_sha = excluded.tree_sha,
                        snapshot_kind = excluded.snapshot_kind,
                        items_json = excluded.items_json,
                        conversation_json = excluded.conversation_json
                    """,
                    (
                        str(cp["id"]),
                        str(cp["sessionId"]),
                        int(cp.get("turnIndex") or 0),
                        str(cp.get("promptPreview") or ""),
                        str(cp.get("treeSha") or ""),
                        str(cp.get("snapshotKind") or "git_tree"),
                        json.dumps(cp.get("items") or [], ensure_ascii=False),
                        json.dumps(cp.get("conversation") or {}, ensure_ascii=False),
                        str(cp.get("createdAt") or ""),
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def list_checkpoints(self, session_id: str) -> list[dict[str, Any]]:
        """Return lightweight checkpoint metadata for *session_id* (newest first)."""
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT id, session_id, turn_index, prompt_preview,
                           tree_sha, snapshot_kind, created_at
                    FROM checkpoints
                    WHERE session_id = ?
                    ORDER BY turn_index DESC, created_at DESC
                    """,
                    (session_id,),
                ).fetchall()
            finally:
                conn.close()
        return [
            {
                "id": str(r[0]),
                "sessionId": str(r[1]),
                "turnIndex": int(r[2]),
                "promptPreview": str(r[3]),
                "treeSha": str(r[4]),
                "snapshotKind": str(r[5]),
                "createdAt": str(r[6]),
            }
            for r in rows
        ]

    def get_checkpoint(self, session_id: str, checkpoint_id: str) -> dict[str, Any] | None:
        """Load one full checkpoint including serialized items & conversation."""
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT id, session_id, turn_index, prompt_preview,
                           tree_sha, snapshot_kind, items_json, conversation_json, created_at
                    FROM checkpoints
                    WHERE session_id = ? AND id = ?
                    """,
                    (session_id, checkpoint_id),
                ).fetchone()
            finally:
                conn.close()
        if row is None:
            return None
        try:
            items = json.loads(row[6])
        except (TypeError, json.JSONDecodeError):
            items = []
        try:
            conv = json.loads(row[7])
        except (TypeError, json.JSONDecodeError):
            conv = {}
        return {
            "id": str(row[0]),
            "sessionId": str(row[1]),
            "turnIndex": int(row[2]),
            "promptPreview": str(row[3]),
            "treeSha": str(row[4]),
            "snapshotKind": str(row[5]),
            "items": items if isinstance(items, list) else [],
            "conversation": conv if isinstance(conv, dict) else {},
            "createdAt": str(row[8]),
        }

    def db_mtime_ns(self) -> int:
        """Return latest modification timestamp (ns) across DB and WAL files."""
        latest = 0
        for candidate in (self.db_path, Path(f"{self.db_path}-wal")):
            try:
                st = candidate.stat()
                if st.st_mtime_ns > latest:
                    latest = st.st_mtime_ns
            except OSError:
                pass
        return latest

    def delete_checkpoints_after(
        self, session_id: str, turn_index: int
    ) -> list[tuple[str, str]]:
        """Remove checkpoints created at/after *turn_index* and return deleted ``(ref, kind)``."""
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT tree_sha, snapshot_kind FROM checkpoints "
                    "WHERE session_id = ? AND turn_index >= ?",
                    (session_id, int(turn_index)),
                ).fetchall()
                conn.execute(
                    "DELETE FROM checkpoints WHERE session_id = ? AND turn_index >= ?",
                    (session_id, int(turn_index)),
                )
                conn.commit()
            finally:
                conn.close()
        return [(str(r[0]), str(r[1])) for r in rows]

    def delete_session_checkpoints(self, session_id: str) -> list[tuple[str, str]]:
        """Remove all checkpoints belonging to *session_id* and return deleted ``(ref, kind)``."""
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT tree_sha, snapshot_kind FROM checkpoints WHERE session_id = ?",
                    (session_id,),
                ).fetchall()
                conn.execute("DELETE FROM checkpoints WHERE session_id = ?", (session_id,))
                conn.commit()
            finally:
                conn.close()
        return [(str(r[0]), str(r[1])) for r in rows]

    def prune_session_checkpoints(
        self, session_id: str, *, keep_latest: int = 40
    ) -> list[tuple[str, str]]:
        """Delete oldest checkpoints beyond *keep_latest* and return pruned ``(ref, kind)``."""
        if keep_latest < 1:
            return []
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT id, tree_sha, snapshot_kind
                    FROM checkpoints
                    WHERE session_id = ?
                    ORDER BY turn_index DESC, created_at DESC
                    LIMIT -1 OFFSET ?
                    """,
                    (session_id, int(keep_latest)),
                ).fetchall()
                if rows:
                    ids = [str(r[0]) for r in rows]
                    placeholders = ",".join("?" for _ in ids)
                    conn.execute(
                        f"DELETE FROM checkpoints WHERE id IN ({placeholders})",
                        ids,
                    )
                    conn.commit()
            finally:
                conn.close()
        return [(str(r[1]), str(r[2])) for r in rows]


__all__ = ["SqliteSessionStore"]
