"""Hybrid Semantic Code Search (AST chunking + SQLite FTS5 BM25 + TF-IDF cosine).

Zero external dependencies: uses Python's stdlib ``ast``, ``sqlite3`` (FTS5),
and ``math`` to index any repository incrementally under ``.gow/code_index.db``.
Supports conceptual queries like *"where is JWT refresh handled?"* by combining
FTS5 BM25 ranking, CamelCase/snake_case identifier tokenization, and cosine
similarity over term-frequency vectors.
"""

from __future__ import annotations

import ast
import math
import os
import re
import sqlite3
import threading
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kinetic_sdk.tool import Tool, ToolResult

_SKIP_DIRS = {
    ".git",
    ".gow",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".next",
    "vendor",
}

_INDEXABLE_EXTS = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".go",
    ".rs",
    ".java",
    ".md",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".sh",
    ".sql",
    ".html",
    ".css",
}

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+")
_CAMEL_RE = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\b)|[0-9]+")
_STRUCT_HEADER_RE = re.compile(
    r"^(?:export\s+)?(?:async\s+)?(?:function|class|interface|type|const|func|struct|impl|def)\s+([A-Za-z_][A-Za-z0-9_]*)"
)


def tokenize_code(text: str) -> list[str]:
    """Split code/prose into lowercase tokens, expanding CamelCase & snake_case."""
    out: list[str] = []
    for raw in _TOKEN_RE.findall(text):
        low = raw.lower()
        if len(low) >= 2:
            out.append(low)
        for piece in raw.split("_"):
            if not piece:
                continue
            for sub in _CAMEL_RE.findall(piece):
                sub_low = sub.lower()
                if len(sub_low) >= 2 and sub_low != low:
                    out.append(sub_low)
    return out


@dataclass(frozen=True)
class CodeChunk:
    """One indexed symbol/block inside a repository file."""

    path: str
    symbol: str
    kind: str
    start_line: int
    end_line: int
    content: str


def _chunk_python(rel_path: str, source: str) -> list[CodeChunk]:
    lines = source.splitlines()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _chunk_generic(rel_path, source)

    chunks: list[CodeChunk] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = max(1, int(getattr(node, "lineno", 1)))
            end = max(start, int(getattr(node, "end_lineno", start)))
            snippet = "\n".join(lines[start - 1 : min(end, start + 120)])
            kind = "class" if isinstance(node, ast.ClassDef) else "function"
            chunks.append(
                CodeChunk(
                    path=rel_path,
                    symbol=node.name,
                    kind=kind,
                    start_line=start,
                    end_line=end,
                    content=snippet,
                )
            )
            if isinstance(node, ast.ClassDef):
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        c_start = max(1, int(getattr(child, "lineno", start)))
                        c_end = max(c_start, int(getattr(child, "end_lineno", c_start)))
                        c_snip = "\n".join(lines[c_start - 1 : min(c_end, c_start + 80)])
                        chunks.append(
                            CodeChunk(
                                path=rel_path,
                                symbol=f"{node.name}.{child.name}",
                                kind="method",
                                start_line=c_start,
                                end_line=c_end,
                                content=c_snip,
                            )
                        )
    if not chunks and source.strip():
        chunks.append(
            CodeChunk(
                path=rel_path,
                symbol=Path(rel_path).stem,
                kind="module",
                start_line=1,
                end_line=len(lines),
                content="\n".join(lines[:100]),
            )
        )
    return chunks


def _chunk_generic(rel_path: str, source: str, window: int = 55) -> list[CodeChunk]:
    lines = source.splitlines()
    if not lines:
        return []
    chunks: list[CodeChunk] = []
    # Split on top-level structural headers when possible; otherwise fixed windows.
    anchors: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, start=1):
        m = _STRUCT_HEADER_RE.match(line.strip())
        if m:
            anchors.append((idx, m.group(1)))
    if anchors:
        for i, (start, sym) in enumerate(anchors):
            end = (anchors[i + 1][0] - 1) if i + 1 < len(anchors) else len(lines)
            end = min(end, start + 90)
            chunks.append(
                CodeChunk(
                    path=rel_path,
                    symbol=sym,
                    kind="symbol",
                    start_line=start,
                    end_line=max(start, end),
                    content="\n".join(lines[start - 1 : max(start, end)]),
                )
            )
        return chunks

    for start in range(1, len(lines) + 1, window):
        end = min(len(lines), start + window - 1)
        chunks.append(
            CodeChunk(
                path=rel_path,
                symbol=f"{Path(rel_path).name}:{start}-{end}",
                kind="block",
                start_line=start,
                end_line=end,
                content="\n".join(lines[start - 1 : end]),
            )
        )
    return chunks


def _cosine_similarity(q_vec: Counter[str], d_vec: Counter[str]) -> float:
    if not q_vec or not d_vec:
        return 0.0
    dot = sum(w * d_vec.get(tok, 0) for tok, w in q_vec.items())
    if dot <= 0:
        return 0.0
    q_norm = math.sqrt(sum(w * w for w in q_vec.values()))
    d_norm = math.sqrt(sum(w * w for w in d_vec.values()))
    if q_norm == 0.0 or d_norm == 0.0:
        return 0.0
    return dot / (q_norm * d_norm)


class SemanticCodeIndex:
    """Incremental SQLite FTS5 + cosine semantic code index for a workspace."""

    def __init__(
        self,
        workspace_root: Path,
        *,
        db_path: Path | None = None,
        max_file_bytes: int = 250_000,
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.db_path = (db_path or (self.workspace_root / ".gow" / "code_index.db")).resolve()
        self.max_file_bytes = max_file_bytes
        self._lock = threading.RLock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS indexed_files (
                    path TEXT PRIMARY KEY,
                    mtime REAL NOT NULL,
                    size INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS code_chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    start_line INTEGER NOT NULL,
                    end_line INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    tokens TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_code_chunks_path ON code_chunks(path);
                CREATE VIRTUAL TABLE IF NOT EXISTS code_chunks_fts USING fts5(
                    path,
                    symbol,
                    tokens,
                    content,
                    content='code_chunks',
                    content_rowid='id'
                );
                """
            )

    def _iter_repo_files(self) -> list[tuple[str, Path, float, int]]:
        results: list[tuple[str, Path, float, int]] = []
        for dirpath, dirnames, filenames in os.walk(self.workspace_root):
            dirnames[:] = [
                d for d in sorted(dirnames) if d not in _SKIP_DIRS and not d.startswith(".")
            ]
            base = Path(dirpath)
            for fname in sorted(filenames):
                full = base / fname
                if full.suffix.lower() not in _INDEXABLE_EXTS:
                    continue
                if fname.endswith("bundle.js") or fname.endswith(".min.js"):
                    continue
                try:
                    st = full.stat()
                except OSError:
                    continue
                if st.st_size == 0 or st.st_size > self.max_file_bytes:
                    continue
                rel = full.relative_to(self.workspace_root).as_posix()
                results.append((rel, full, st.st_mtime, st.st_size))
        return results

    def reindex(self, *, force: bool = False) -> dict[str, int]:
        """Incrementally index modified/new files and prune deleted ones."""
        files = self._iter_repo_files()
        seen = {rel for rel, _, _, _ in files}
        indexed_files = 0
        skipped_files = 0
        pruned_files = 0
        total_chunks = 0

        with self._lock, self._connect() as conn:
            if force:
                conn.execute("DELETE FROM indexed_files")
                conn.execute("DELETE FROM code_chunks")
                conn.execute("INSERT INTO code_chunks_fts(code_chunks_fts) VALUES('rebuild')")

            existing = {
                row["path"]: (float(row["mtime"]), int(row["size"]))
                for row in conn.execute("SELECT path, mtime, size FROM indexed_files")
            }

            # Prune removed files
            for old_path in set(existing.keys()) - seen:
                conn.execute("DELETE FROM code_chunks WHERE path = ?", (old_path,))
                conn.execute("DELETE FROM indexed_files WHERE path = ?", (old_path,))
                pruned_files += 1

            changed = pruned_files > 0 or force
            for rel, full, mtime, size in files:
                prev = existing.get(rel)
                if prev is not None and abs(prev[0] - mtime) < 1e-6 and prev[1] == size:
                    skipped_files += 1
                    continue
                try:
                    source = full.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                chunks = (
                    _chunk_python(rel, source)
                    if full.suffix.lower() == ".py"
                    else _chunk_generic(rel, source)
                )
                conn.execute("DELETE FROM code_chunks WHERE path = ?", (rel,))
                for ch in chunks:
                    toks = " ".join(
                        tokenize_code(f"{ch.path} {ch.symbol} {ch.content}")
                    )
                    conn.execute(
                        """
                        INSERT INTO code_chunks(path, symbol, kind, start_line, end_line, content, tokens)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ch.path,
                            ch.symbol,
                            ch.kind,
                            ch.start_line,
                            ch.end_line,
                            ch.content,
                            toks,
                        ),
                    )
                conn.execute(
                    """
                    INSERT INTO indexed_files(path, mtime, size)
                    VALUES (?, ?, ?)
                    ON CONFLICT(path) DO UPDATE SET mtime = excluded.mtime, size = excluded.size
                    """,
                    (rel, mtime, size),
                )
                indexed_files += 1
                changed = True

            if changed:
                conn.execute("INSERT INTO code_chunks_fts(code_chunks_fts) VALUES('rebuild')")
            row_count = conn.execute("SELECT COUNT(*) FROM code_chunks").fetchone()
            total_chunks = int(row_count[0]) if row_count else 0

        return {
            "indexedFiles": indexed_files,
            "skippedFiles": skipped_files,
            "prunedFiles": pruned_files,
            "totalChunks": total_chunks,
        }

    def search(
        self,
        query: str,
        *,
        top_k: int = 8,
        auto_index: bool = True,
        path_prefix: str = "",
    ) -> list[dict[str, Any]]:
        """Search indexed chunks using hybrid FTS5 BM25 + cosine similarity."""
        clean_q = query.strip()
        if not clean_q:
            return []
        if auto_index:
            self.reindex(force=False)

        q_tokens = tokenize_code(clean_q)
        if not q_tokens:
            return []
        q_counter = Counter(q_tokens)
        # Build safe OR FTS5 query from deduplicated tokens
        fts_terms = list(dict.fromkeys(q_tokens))[:16]
        fts_query = " OR ".join(f'"{t}"' for t in fts_terms)

        candidates: list[sqlite3.Row] = []
        with self._lock, self._connect() as conn:
            try:
                sql = (
                    "SELECT c.id, c.path, c.symbol, c.kind, c.start_line, c.end_line, "
                    "c.content, c.tokens, bm25(code_chunks_fts) AS bm25_score "
                    "FROM code_chunks_fts "
                    "JOIN code_chunks c ON c.id = code_chunks_fts.rowid "
                    "WHERE code_chunks_fts MATCH ? "
                )
                params: list[Any] = [fts_query]
                if path_prefix:
                    sql += "AND c.path LIKE ? "
                    params.append(f"{path_prefix.rstrip('/')}%")
                sql += "ORDER BY bm25_score LIMIT ?"
                params.append(max(25, top_k * 5))
                candidates = conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError:
                candidates = []

            if not candidates:
                # Fallback scan if FTS returned nothing
                sql_fb = "SELECT id, path, symbol, kind, start_line, end_line, content, tokens, 0.0 AS bm25_score FROM code_chunks"
                params_fb: list[Any] = []
                if path_prefix:
                    sql_fb += " WHERE path LIKE ?"
                    params_fb.append(f"{path_prefix.rstrip('/')}%")
                sql_fb += " LIMIT 300"
                candidates = conn.execute(sql_fb, params_fb).fetchall()

        scored: list[tuple[float, dict[str, Any]]] = []
        for row in candidates:
            doc_tokens = str(row["tokens"]).split()
            cos = _cosine_similarity(q_counter, Counter(doc_tokens))
            # SQLite bm25 returns negative values (more negative = better)
            bm25_raw = float(row["bm25_score"] or 0.0)
            bm25_norm = 1.0 / (1.0 + math.exp(bm25_raw / 4.0)) if bm25_raw < 0 else 0.1
            sym_low = str(row["symbol"]).lower()
            sym_bonus = 0.25 if any(tok in sym_low for tok in fts_terms) else 0.0
            score = round(0.55 * cos + 0.35 * bm25_norm + sym_bonus, 4)
            if score <= 0.02:
                continue
            snippet_lines = str(row["content"]).splitlines()[:18]
            scored.append(
                (
                    score,
                    {
                        "path": str(row["path"]),
                        "symbol": str(row["symbol"]),
                        "kind": str(row["kind"]),
                        "startLine": int(row["start_line"]),
                        "endLine": int(row["end_line"]),
                        "score": score,
                        "snippet": "\n".join(snippet_lines),
                    },
                )
            )
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[: max(1, min(30, top_k))]]


class SemanticSearchTool(Tool):
    """Agent tool exposing hybrid AST + FTS5 + cosine semantic code search."""

    name = "semantic_search"
    description = (
        "Search the repository conceptually by meaning, symbol, or topic using "
        "hybrid AST chunking + SQLite FTS5 BM25 + TF-IDF cosine ranking. "
        "Use this when you don't know the exact identifier or file path."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Natural-language or symbol query (e.g. 'authentication bearer token RBAC').",
            },
            "top_k": {
                "type": "integer",
                "description": "Maximum number of ranked code chunks to return (default 6, max 20).",
                "default": 6,
            },
            "path_prefix": {
                "type": "string",
                "description": "Optional relative directory prefix to narrow results.",
            },
        },
        "required": ["query"],
    }
    thread_safe = True

    def __init__(self, index: SemanticCodeIndex) -> None:
        self._index = index

    def execute(self, *, idempotency_key: str | None = None, **params: Any) -> ToolResult:
        del idempotency_key
        query = str(params.get("query") or "").strip()
        if not query:
            return ToolResult(error="Missing required parameter 'query'.")
        try:
            top_k = max(1, min(20, int(params.get("top_k", 6))))
        except (TypeError, ValueError):
            top_k = 6
        path_prefix = str(params.get("path_prefix") or "").strip()
        hits = self._index.search(query, top_k=top_k, path_prefix=path_prefix)
        return ToolResult(output={"query": query, "count": len(hits), "results": hits})
