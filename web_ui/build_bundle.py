"""Build a classic non-module IIFE bundle (web_ui/src/bundle.js) and sync packaged static assets.

Ensures gow-web-ui runs reliably inside sandboxed/mobile Preview iframes where
``<script type="module">`` is blocked by opaque-origin CORS restrictions, and
keeps ``kinetic_sdk/server/static/`` in sync for ``pip install .`` wheels.

Usage:
    python3 web_ui/build_bundle.py          # build bundle.js + sync static/
    python3 web_ui/build_bundle.py --check  # verify both are up to date (CI)
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

UI_ROOT = Path(__file__).resolve().parent
SOURCES = [
    UI_ROOT / "src/data/providers.js",
    UI_ROOT / "src/data/prompts.js",
    UI_ROOT / "src/data/settings-meta.js",
    UI_ROOT / "src/data/files.js",
    UI_ROOT / "src/utils/icons.js",
    UI_ROOT / "src/utils/dom.js",
    UI_ROOT / "src/services/api.js",
    UI_ROOT / "src/state.js",
    UI_ROOT / "src/timeline.js",
    UI_ROOT / "src/workspace.js",
    UI_ROOT / "src/settings.js",
    UI_ROOT / "src/palette.js",
    UI_ROOT / "src/app.js",
]
OUT_FILE = UI_ROOT / "src/bundle.js"
STATIC_OUT = UI_ROOT.parent / "kinetic_sdk/server/static"

IMPORT_RE = re.compile(r"^\s*import\s+[\s\S]*?from\s+['\"][^'\"]+['\"];?\s*$", re.MULTILINE)
EXPORT_RE = re.compile(
    r"^(\s*)export\s+(?=(?:async\s+)?(?:function|const|let|var|class)\b)", re.MULTILINE
)


def render_bundle() -> str:
    """Concatenate modular JS sources into one classic IIFE script string."""
    parts = [
        "// Auto-generated classic script bundle (run `python3 web_ui/build_bundle.py`).",
        "(function () {",
        "  'use strict';",
    ]
    for src in SOURCES:
        code = src.read_text(encoding="utf-8")
        code = IMPORT_RE.sub("", code)
        code = EXPORT_RE.sub(r"\1", code)
        parts.append(f"\n  // --- {src.relative_to(UI_ROOT).as_posix()} ---")
        parts.append(code)
    parts.append("\n})();\n")
    return "\n".join(parts)


def _runtime_assets() -> list[tuple[Path, Path]]:
    """Return ``(source_path, dest_rel_path)`` pairs to copy into ``static/``."""
    pairs: list[tuple[Path, Path]] = [
        (UI_ROOT / "index.html", Path("index.html")),
        (UI_ROOT / "styles/tokens.css", Path("styles/tokens.css")),
        (UI_ROOT / "styles/app.css", Path("styles/app.css")),
        (UI_ROOT / "src/tailwind.config.js", Path("src/tailwind.config.js")),
        (OUT_FILE, Path("src/bundle.js")),
    ]
    vendor_dir = UI_ROOT / "vendor"
    if vendor_dir.is_dir():
        for f in sorted(vendor_dir.rglob("*")):
            if f.is_file():
                pairs.append((f, Path("vendor") / f.relative_to(vendor_dir)))
    return pairs


def sync_static() -> list[Path]:
    """Copy runtime UI assets into ``kinetic_sdk/server/static/`` for wheel packaging."""
    if STATIC_OUT.exists():
        shutil.rmtree(STATIC_OUT)
    copied: list[Path] = []
    for src, rel in _runtime_assets():
        if not src.is_file():
            continue
        dst = STATIC_OUT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(dst)
    return copied


def build() -> tuple[Path, int]:
    """Write ``bundle.js`` and sync ``kinetic_sdk/server/static/``."""
    bundle_text = render_bundle()
    OUT_FILE.write_text(bundle_text, encoding="utf-8")
    copied = sync_static()
    return OUT_FILE, len(copied)


def check() -> list[str]:
    """Return human-readable drift messages if bundle or packaged static files are stale."""
    problems: list[str] = []
    expected_bundle = render_bundle()
    if not OUT_FILE.is_file() or OUT_FILE.read_text(encoding="utf-8") != expected_bundle:
        problems.append(f"stale bundle: {OUT_FILE.relative_to(UI_ROOT.parent)}")

    expected_rels: set[Path] = set()
    for src, rel in _runtime_assets():
        if not src.is_file():
            continue
        expected_rels.add(rel)
        dst = STATIC_OUT / rel
        if not dst.is_file():
            problems.append(f"missing packaged asset: {dst.relative_to(UI_ROOT.parent)}")
            continue
        expected_bytes = (
            expected_bundle.encode("utf-8") if src == OUT_FILE else src.read_bytes()
        )
        if dst.read_bytes() != expected_bytes:
            problems.append(f"stale packaged asset: {dst.relative_to(UI_ROOT.parent)}")

    if STATIC_OUT.is_dir():
        for existing in sorted(STATIC_OUT.rglob("*")):
            if existing.is_file() and existing.relative_to(STATIC_OUT) not in expected_rels:
                problems.append(f"extra packaged asset: {existing.relative_to(UI_ROOT.parent)}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or check Gow Web UI bundle and static copy.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify bundle.js and kinetic_sdk/server/static/ are up to date.",
    )
    args = parser.parse_args(argv)
    if args.check:
        problems = check()
        if problems:
            print("Web UI bundle/static check failed:", file=sys.stderr)
            for item in problems:
                print(f"  - {item}", file=sys.stderr)
            print("Run `python3 web_ui/build_bundle.py` to regenerate.", file=sys.stderr)
            return 1
        print("Web UI bundle and packaged static assets are in sync.")
        return 0
    out, count = build()
    print(f"Built {out} ({out.stat().st_size} bytes) and synced {count} static files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
