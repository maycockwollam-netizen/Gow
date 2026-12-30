#!/usr/bin/env python3
"""Convenience entrypoint for the Gow terminal CLI.

Examples:
    python3 gow.py                              # interactive REPL
    python3 gow.py "summarize this repository"  # one-shot prompt
    python3 gow.py map                          # AST repository map
    python3 gow.py sessions                     # list shared SQLite sessions
    python3 gow.py --server http://127.0.0.1:8000 sessions
"""

from kinetic_sdk.server.gow_cli import main

if __name__ == "__main__":
    main()
