"""Outbound integration verification and notifications for the Gow web server."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any, Callable

from kinetic_sdk.security import redact_secrets

logger = logging.getLogger(__name__)

HttpTransport = Callable[[urllib.request.Request, float], tuple[int, bytes]]

_DISCORD_WEBHOOK_PREFIXES = (
    "https://discord.com/api/webhooks/",
    "https://discordapp.com/api/webhooks/",
)


def _default_transport(req: urllib.request.Request, timeout: float) -> tuple[int, bytes]:
    url = req.full_url
    if not url.startswith("https://"):
        raise ValueError("Only https:// integration endpoints are allowed")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - https enforced
            status = int(getattr(resp, "status", 200))
            body = resp.read(65_536)
            return status, body
    except urllib.error.HTTPError as exc:
        body = exc.read(4_096) if exc.fp is not None else b""
        return int(exc.code), body


def _parse_json(raw: bytes) -> dict[str, Any]:
    try:
        obj = json.loads(raw.decode("utf-8", errors="replace"))
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        return {}


def _split_telegram_token(raw_token: str) -> tuple[str, str | None]:
    tok = (raw_token or "").strip()
    if "@" in tok:
        bot_tok, chat_id = tok.split("@", 1)
        return bot_tok.strip(), chat_id.strip() or None
    return tok, None


class IntegrationNotifier:
    """Verifies integration credentials and sends redacted outbound notifications."""

    def __init__(
        self,
        transport: HttpTransport | None = None,
        timeout: float = 8.0,
    ) -> None:
        self._transport: HttpTransport = transport or _default_transport
        self._timeout = float(timeout)

    def _request(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> tuple[int, bytes]:
        if not url.startswith("https://"):
            raise ValueError("Only https:// integration endpoints are allowed")
        req_headers = {"User-Agent": "gow-server/0.2", **(headers or {})}
        data: bytes | None = None
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        return self._transport(req, self._timeout)

    def test_integration(self, integration_id: str, token: str) -> dict[str, Any]:
        """Verify credentials or webhook URL for one supported integration."""
        iid = (integration_id or "").strip().lower()
        tok = (token or "").strip()
        if not tok:
            return {"ok": False, "id": iid, "error": "Missing token or webhook URL"}

        try:
            if iid == "github":
                status, raw = self._request(
                    "https://api.github.com/user",
                    headers={
                        "Authorization": f"Bearer {tok}",
                        "Accept": "application/vnd.github+json",
                    },
                )
                data = _parse_json(raw)
                if status == 200 and data.get("login"):
                    return {"ok": True, "id": iid, "detail": f"GitHub @{data['login']}"}
                return {"ok": False, "id": iid, "error": redact_secrets(f"HTTP {status}: {data.get('message') or 'auth failed'}")[:200]}

            if iid == "gitlab":
                status, raw = self._request(
                    "https://gitlab.com/api/v4/user",
                    headers={"PRIVATE-TOKEN": tok},
                )
                data = _parse_json(raw)
                if status == 200 and data.get("username"):
                    return {"ok": True, "id": iid, "detail": f"GitLab @{data['username']}"}
                return {"ok": False, "id": iid, "error": redact_secrets(f"HTTP {status}: {data.get('message') or 'auth failed'}")[:200]}

            if iid == "telegram":
                bot_tok, _ = _split_telegram_token(tok)
                if not bot_tok:
                    return {"ok": False, "id": iid, "error": "Missing Telegram bot token"}
                status, raw = self._request(f"https://api.telegram.org/bot{bot_tok}/getMe")
                data = _parse_json(raw)
                if status == 200 and data.get("ok"):
                    username = (data.get("result") or {}).get("username") or "bot"
                    return {"ok": True, "id": iid, "detail": f"Telegram @{username}"}
                return {"ok": False, "id": iid, "error": redact_secrets(f"HTTP {status}: {data.get('description') or 'invalid bot token'}")[:200]}

            if iid == "slack":
                if tok.startswith("https://hooks.slack.com/"):
                    status, _ = self._request(
                        tok,
                        method="POST",
                        json_body={"text": "Gow webhook test: connected."},
                    )
                    if 200 <= status < 300:
                        return {"ok": True, "id": iid, "detail": "Slack Webhook OK"}
                    return {"ok": False, "id": iid, "error": f"Slack webhook HTTP {status}"}
                status, raw = self._request(
                    "https://slack.com/api/auth.test",
                    method="POST",
                    headers={"Authorization": f"Bearer {tok}"},
                )
                data = _parse_json(raw)
                if status == 200 and data.get("ok"):
                    return {"ok": True, "id": iid, "detail": f"Slack {data.get('team') or 'workspace'}"}
                return {"ok": False, "id": iid, "error": redact_secrets(f"HTTP {status}: {data.get('error') or 'auth failed'}")[:200]}

            if iid == "discord":
                if not tok.startswith(_DISCORD_WEBHOOK_PREFIXES):
                    return {"ok": False, "id": iid, "error": "Discord URL must be a valid https://discord.com/api/webhooks/... URL"}
                status, raw = self._request(tok, method="GET")
                data = _parse_json(raw)
                if status == 200:
                    name = data.get("name") or "webhook"
                    return {"ok": True, "id": iid, "detail": f"Discord #{name}"}
                return {"ok": False, "id": iid, "error": f"Discord HTTP {status}"}

            if iid == "linear":
                status, raw = self._request(
                    "https://api.linear.app/graphql",
                    method="POST",
                    headers={"Authorization": tok},
                    json_body={"query": "{ viewer { name email } }"},
                )
                data = _parse_json(raw)
                if status == 200 and not data.get("errors"):
                    viewer = ((data.get("data") or {}).get("viewer")) or {}
                    label = viewer.get("name") or viewer.get("email") or "OK"
                    return {"ok": True, "id": iid, "detail": f"Linear {label}"}
                return {"ok": False, "id": iid, "error": redact_secrets(f"Linear HTTP {status}")[:200]}

            return {"ok": False, "id": iid, "error": f"Unsupported integration: {iid}"}
        except Exception as exc:  # noqa: BLE001 - surfaced as JSON test error
            return {"ok": False, "id": iid, "error": redact_secrets(f"{type(exc).__name__}: {exc}")[:200]}

    def notify_event(
        self,
        event_type: str,
        summary: str,
        integrations: list[dict[str, Any]],
        secret_map: dict[str, str],
    ) -> list[dict[str, Any]]:
        """Dispatch a redacted notification to all connected notification integrations."""
        safe_text = redact_secrets(summary)[:1000]
        results: list[dict[str, Any]] = []
        connected_ids = {
            str(entry.get("id") or "").strip().lower()
            for entry in integrations
            if isinstance(entry, dict) and entry.get("connected")
        }

        if "slack" in connected_ids:
            tok = (secret_map.get("SLACK_TOKEN") or "").strip()
            if tok.startswith("https://hooks.slack.com/"):
                try:
                    status, _ = self._request(
                        tok,
                        method="POST",
                        json_body={"text": f"[Gow · {event_type}] {safe_text}"},
                    )
                    results.append({"id": "slack", "sent": 200 <= status < 300})
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Slack notify failed: %s", exc)
                    results.append({"id": "slack", "sent": False})

        if "discord" in connected_ids:
            tok = (secret_map.get("DISCORD_TOKEN") or "").strip()
            if tok.startswith(_DISCORD_WEBHOOK_PREFIXES):
                try:
                    status, _ = self._request(
                        tok,
                        method="POST",
                        json_body={"content": f"**[Gow · {event_type}]** {safe_text}"},
                    )
                    results.append({"id": "discord", "sent": 200 <= status < 300})
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Discord notify failed: %s", exc)
                    results.append({"id": "discord", "sent": False})

        if "telegram" in connected_ids:
            raw_tok = (secret_map.get("TELEGRAM_TOKEN") or "").strip()
            bot_tok, embedded_chat = _split_telegram_token(raw_tok)
            chat_id = embedded_chat or (secret_map.get("TELEGRAM_CHAT_ID") or "").strip()
            if bot_tok and chat_id:
                try:
                    status, _ = self._request(
                        f"https://api.telegram.org/bot{bot_tok}/sendMessage",
                        method="POST",
                        json_body={
                            "chat_id": chat_id,
                            "text": f"[Gow · {event_type}] {safe_text}",
                        },
                    )
                    results.append({"id": "telegram", "sent": 200 <= status < 300})
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Telegram notify failed: %s", exc)
                    results.append({"id": "telegram", "sent": False})

        return results


__all__ = ["HttpTransport", "IntegrationNotifier"]
