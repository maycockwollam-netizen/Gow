"""Structured output + FastAPI server wiring (offline demo).

Run it:
    python3 examples/02_server_and_structured_output.py

To serve live HTTP traffic instead:
    python3 web_server.py --host 127.0.0.1 --port 8000 --workspace .
"""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path
from typing import Any

from kinetic_sdk.agent import Agent
from kinetic_sdk.security import AllowListPolicy
from kinetic_sdk.server import ServerConfig, create_app
from kinetic_sdk.testing import MockLLMClient, text_response

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "score": {"type": "integer"},
        "verdict": {"type": "string"},
    },
    "required": ["score"],
}


async def _call_health(app: Any) -> dict[str, Any]:
    """Invoke ``GET /api/health`` in-process over ASGI without extra deps."""
    body_sent = False
    response_done = asyncio.Event()
    chunks: list[bytes] = []

    async def receive() -> dict[str, Any]:
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await response_done.wait()
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        if message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))
            if not message.get("more_body", False):
                response_done.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/api/health",
        "raw_path": b"/api/health",
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }
    await app(scope, receive, send)
    return json.loads(b"".join(chunks).decode("utf-8"))


def main() -> None:
    agent = Agent(
        llm=MockLLMClient([text_response('{"score": 7, "verdict": "ok"}')]),
        permission_policy=AllowListPolicy(),
    )
    raw = agent.run("rate this patch", output_schema=SCHEMA)
    print("STRUCTURED:", json.dumps(agent.structured_output or json.loads(raw), indent=2))

    with tempfile.TemporaryDirectory() as tmp:
        cfg = ServerConfig(workspace_root=Path(tmp), static_dir=Path(tmp))
        try:
            app = create_app(
                cfg,
                llm_factory=lambda _m, _k, _b: MockLLMClient(
                    [text_response('{"score": 7, "verdict": "ok"}')]
                ),
            )
        except ImportError:
            print("SERVER: install `pip install -e '.[server]'` to run create_app().")
            return
        health = asyncio.run(_call_health(app))
        print("HEALTH:", json.dumps(health, indent=2))


if __name__ == "__main__":
    main()
