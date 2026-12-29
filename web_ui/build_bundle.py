"""Build a classic non-module IIFE bundle (web_ui/src/bundle.js) from ES module sources.

Ensures gow-web-ui runs reliably inside sandboxed/mobile Preview iframes where
``<script type="module">`` is blocked by opaque-origin CORS restrictions.
"""

from __future__ import annotations

import re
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
    UI_ROOT / "src/app.js",
]
OUT_FILE = UI_ROOT / "src/bundle.js"

IMPORT_RE = re.compile(r"^\s*import\s+[\s\S]*?from\s+['\"][^'\"]+['\"];?\s*$", re.MULTILINE)
EXPORT_RE = re.compile(r"^(\s*)export\s+(?=(?:async\s+)?(?:function|const|let|var|class)\b)", re.MULTILINE)


def build() -> Path:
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
    OUT_FILE.write_text("\n".join(parts), encoding="utf-8")
    return OUT_FILE


if __name__ == "__main__":
    out = build()
    print(f"Built {out} ({out.stat().st_size} bytes)")
