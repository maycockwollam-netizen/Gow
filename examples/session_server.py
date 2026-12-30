"""Multi-turn session continuity using ``kinetic_sdk.server`` (offline demo).

Run it:
    python3 examples/session_server.py
"""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from kinetic_sdk.server import ServerConfig, SessionManager, SettingsStore, create_app
from kinetic_sdk.testing import MockLLMClient, text_response


def _extract_assistant_text(raw_sse: str) -> str:
    text = ""
    for chunk in raw_sse.split("\n\n"):
        for line in chunk.splitlines():
            if not line.startswith("data:"):
                continue
            frame = json.loads(line[5:].strip())
            if frame.get("type") == "agent.done":
                text = str((frame.get("payload") or {}).get("finalText") or text)
    return text


async def _run_demo() -> None:
    replies = iter(["first reply", "second reply"])

    def factory(model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        if model == "title-model":
            return MockLLMClient([text_response("Demo Session")])
        return MockLLMClient([text_response(next(replies, "done"))])

    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp)
        cfg = ServerConfig(workspace_root=ws, static_dir=ws)
        assert cfg.state_dir is not None
        store = SettingsStore(cfg.state_dir / "settings.json")
        store.update({"settings": {"titleModel": "title-model"}})
        sessions = SessionManager(cfg, store, llm_factory=factory)
        session = sessions.create_session("demo-session")

        turn1 = "".join(
            [
                chunk
                async for chunk in sessions.stream_prompt(
                    session.id, prompt="hello", mode="build", policy="auto"
                )
            ]
        )
        turn2 = "".join(
            [
                chunk
                async for chunk in sessions.stream_prompt(
                    session.id, prompt="continue", mode="build", policy="auto"
                )
            ]
        )
        print("TURN 1:", _extract_assistant_text(turn1))
        print("TURN 2:", _extract_assistant_text(turn2))

        try:
            app = create_app(cfg, llm_factory=factory)
            print("FASTAPI APP:", app.title)
        except ImportError:
            print("FASTAPI APP: install `pip install -e '.[server]'` to expose HTTP routes.")


if __name__ == "__main__":
    asyncio.run(_run_demo())
