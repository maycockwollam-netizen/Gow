"""Expose Gow's built-in tools as a standard MCP Server (``gow mcp-serve``).

Lets external MCP clients (Cursor, VS Code, Claude Desktop, Zed, or another
Kinetic agent) call Gow's repository intelligence & coding tools over stdio
JSON-RPC with full permission-policy enforcement and audit logging.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from kinetic_sdk.files import ApplyPatchTool, FileTool, GlobTool, GrepTool
from kinetic_sdk.git import GitTool
from kinetic_sdk.mcp import MCPServer, PromptArgument, ServerPrompt, StdioTransport
from kinetic_sdk.security import AllowListPolicy, JSONLAuditLogger
from kinetic_sdk.server.browser_tool import BrowserVerifyTool
from kinetic_sdk.server.code_intel import build_repo_map
from kinetic_sdk.server.lsp_client import LSPManager, LSPTool
from kinetic_sdk.server.semantic_search import SemanticCodeIndex, SemanticSearchTool
from kinetic_sdk.terminal import TerminalTool
from kinetic_sdk.tool import Tool, ToolResult
from kinetic_sdk.workspace import LocalWorkspace


class RepoMapTool(Tool):
    """MCP-exposed AST Repo-Map tool summarizing symbols across the workspace."""

    name = "repo_map"
    description = (
        "Generate a compact AST-based repository map of files, classes, and "
        "functions/methods in the workspace."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "max_files": {
                "type": "integer",
                "description": "Maximum number of source files to include (default 40).",
                "default": 40,
            },
            "max_chars": {
                "type": "integer",
                "description": "Maximum character budget for the returned map (default 6000).",
                "default": 6000,
            },
        },
    }
    thread_safe = True

    def __init__(self, workspace_root: Path) -> None:
        self._workspace_root = workspace_root.resolve()

    def execute(self, *, idempotency_key: str | None = None, **params: Any) -> ToolResult:
        del idempotency_key
        try:
            max_files = max(5, min(200, int(params.get("max_files", 40))))
        except (TypeError, ValueError):
            max_files = 40
        try:
            max_chars = max(500, min(30000, int(params.get("max_chars", 6000))))
        except (TypeError, ValueError):
            max_chars = 6000
        repo_map = build_repo_map(
            self._workspace_root,
            max_files=max_files,
            max_chars=max_chars,
        )
        return ToolResult(
            output={
                "workspace": str(self._workspace_root),
                "repoMap": str(repo_map.get("text") or ""),
                "fileCount": int(repo_map.get("fileCount") or 0),
            }
        )


def build_gow_mcp_server(
    workspace_root: Path,
    *,
    allow_write: bool = False,
    allow_shell: bool = False,
    server_version: str = "0.2.0",
) -> MCPServer:
    """Build a configured :class:`MCPServer` exposing Gow's workspace tools.

    By default runs in safe read-only intelligence mode (``repo_map``,
    ``semantic_search``, ``lsp``, ``glob``, ``grep``, ``file_editor``, ``git``,
    ``browser_verify``). Pass ``allow_write=True`` to also permit ``apply_patch``
    and ``allow_shell=True`` to expose ``run_shell``.
    """
    ws_root = workspace_root.resolve()
    workspace = LocalWorkspace(ws_root)
    state_dir = ws_root / ".gow"
    state_dir.mkdir(parents=True, exist_ok=True)

    index = SemanticCodeIndex(ws_root, db_path=state_dir / "code_index.db")
    lsp_manager = LSPManager(ws_root, allow_spawn=allow_shell)

    tools: list[Tool] = [
        RepoMapTool(ws_root),
        SemanticSearchTool(index),
        LSPTool(lsp_manager),
        GlobTool(workspace),
        GrepTool(workspace),
        FileTool(workspace),
        GitTool(workdir=workspace.root_path),
        BrowserVerifyTool(state_dir / "screenshots"),
    ]
    allowed: list[str] = [
        "repo_map",
        "semantic_search",
        "lsp",
        "glob",
        "grep",
        "file_editor",
        "git",
        "browser_verify",
    ]
    if allow_write:
        tools.append(ApplyPatchTool(workspace))
        allowed.append("apply_patch")
    if allow_shell:
        tools.append(TerminalTool(workspace.root_path))
        allowed.append("run_shell")

    policy = AllowListPolicy(always_allow=allowed)
    audit = JSONLAuditLogger(state_dir / "mcp_server_audit.jsonl")

    prompts = {
        "gow-review": ServerPrompt(
            description="Review workspace changes for bugs, security risks, and missing tests.",
            arguments=(PromptArgument(name="focus", description="Area or file to focus on"),),
            template=(
                "Use repo_map, semantic_search, lsp, and git to review changes in "
                "the workspace. Focus: {focus}. Report concrete bugs with file:line."
            ),
        ),
        "gow-architecture": ServerPrompt(
            description="Summarize repository architecture and key call paths.",
            arguments=(PromptArgument(name="topic", description="Subsystem or question"),),
            template=(
                "Use repo_map and semantic_search to explain how {topic} is "
                "implemented in this repository, citing exact file paths and symbols."
            ),
        ),
    }

    map_res = build_repo_map(ws_root, max_files=30, max_chars=4000)
    resources = {
        f"gow://workspace/{ws_root.name}/repo-map": str(map_res.get("text") or "")
    }

    return MCPServer(
        tools=tools,
        permission_policy=policy,
        audit_logger=audit,
        server_name="gow-mcp-server",
        server_version=server_version,
        resources=resources,
        prompts=prompts,
    )


def serve_gow_mcp_stdio(
    workspace_root: Path,
    *,
    allow_write: bool = False,
    allow_shell: bool = False,
) -> None:
    """Run Gow as a blocking stdio MCP server until stdin closes."""
    server = build_gow_mcp_server(
        workspace_root,
        allow_write=allow_write,
        allow_shell=allow_shell,
    )
    server.serve_forever(StdioTransport.attach())
