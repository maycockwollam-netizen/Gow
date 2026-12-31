"""Headless Browser & Visual Verification tool for Gow.

Uses Playwright when available (capturing console errors, uncaught page errors,
failed network requests, DOM summary, and PNG screenshots saved into
``<state_dir>/screenshots/``). Falls back cleanly to a stdlib HTTP/HTML
inspector when Playwright is not installed so agents can still verify local
or remote web apps without extra dependencies.

Security:
* Enforces SSRF protection: blocks ``file://``, ``javascript:``, cloud metadata
  (``169.254.169.254``), and private LAN IPs.
* Localhost (``127.0.0.1`` / ``localhost`` / ``::1``) is allowed only when
  ``allow_localhost=True`` (intended for inspecting local dev servers).
"""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import uuid
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from kinetic_sdk.security import redact_secrets
from kinetic_sdk.tool import Tool, ToolResult

_MAX_HTTP_BYTES = 2 * 1024 * 1024


def _validate_browser_url(
    url: str,
    *,
    allow_localhost: bool = True,
    block_private_ips: bool = True,
) -> str | None:
    """Return an error string if *url* violates SSRF rules, else ``None``."""
    raw = (url or "").strip()
    if not raw:
        return "URL is required"
    parts = urllib.parse.urlsplit(raw)
    if parts.scheme.lower() not in ("http", "https"):
        return f"unsupported scheme {parts.scheme!r} (only http/https allowed)"
    host = (parts.hostname or "").strip().lower()
    if not host:
        return "URL is missing a hostname"
    if host in ("169.254.169.254", "metadata.google.internal", "metadata"):
        return f"blocked cloud metadata host {host!r}"
    is_loopback = host in ("localhost", "127.0.0.1", "::1")
    if is_loopback:
        return None if allow_localhost else "localhost access is disabled"
    if not block_private_ips:
        return None
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80))
    except socket.gaierror:
        return f"could not resolve host {host!r}"
    for info in infos:
        addr_str = str(info[4][0]).split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(addr_str)
        except ValueError:
            continue
        if ip.is_loopback:
            if not allow_localhost:
                return f"blocked loopback address {addr_str}"
            continue
        if ip.is_private or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            return f"blocked non-public IP address {addr_str} for host {host!r}"
    return None


class _HTMLSummaryParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._in_title = False
        self._skip_depth = 0
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.headings: list[str] = []
        self._in_heading = False
        self._heading_buf: list[str] = []
        self.scripts: list[str] = []
        self.links: list[str] = []
        self.forms = 0
        self.images = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self._in_title = True
        elif t in ("script", "style", "noscript"):
            self._skip_depth += 1
            if t == "script" and attr_map.get("src"):
                self.scripts.append(attr_map["src"])
        elif t in ("h1", "h2", "h3"):
            self._in_heading = True
            self._heading_buf = []
        elif t == "a" and attr_map.get("href"):
            self.links.append(attr_map["href"])
        elif t == "form":
            self.forms += 1
        elif t == "img":
            self.images += 1

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif t in ("h1", "h2", "h3") and self._in_heading:
            self._in_heading = False
            heading = " ".join("".join(self._heading_buf).split())
            if heading:
                self.headings.append(heading[:120])

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._in_heading:
            self._heading_buf.append(data)
        if self._skip_depth == 0:
            cleaned = " ".join(data.split())
            if cleaned:
                self.text_parts.append(cleaned)


class _GuardedRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, *, allow_localhost: bool, block_private_ips: bool) -> None:
        self._allow_localhost = allow_localhost
        self._block_private_ips = block_private_ips

    def redirect_request(  # type: ignore[override]
        self, req: urllib.request.Request, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> urllib.request.Request | None:
        err = _validate_browser_url(
            newurl,
            allow_localhost=self._allow_localhost,
            block_private_ips=self._block_private_ips,
        )
        if err is not None:
            raise urllib.error.URLError(f"redirect blocked: {err}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)  # type: ignore[arg-type]


def _playwright_available() -> bool:
    try:
        import playwright.sync_api  # type: ignore[import-not-found]  # noqa: F401

        return True
    except Exception:  # noqa: BLE001
        return False


class BrowserVerifyTool(Tool):
    """Inspect web pages, capture console/network errors, and take screenshots."""

    name = "browser_verify"
    description = (
        "Inspect a running web page or local dev server (HTTP status, DOM summary, "
        "console/page errors, optional click/fill interaction, and screenshot via Playwright "
        "with automatic HTTP/HTML fallback)."
    )
    idempotent = False
    thread_safe = True
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["inspect", "click", "fill"],
                "default": "inspect",
            },
            "url": {"type": "string", "description": "Target http(s) URL (e.g. http://127.0.0.1:8000)."},
            "selector": {"type": "string", "description": "CSS selector for click/fill actions."},
            "value": {"type": "string", "description": "Input value for fill action."},
            "screenshot": {
                "type": "boolean",
                "default": True,
                "description": "Capture PNG screenshot when Playwright is available.",
            },
            "timeout_seconds": {"type": "number", "default": 12.0},
        },
        "required": ["url"],
    }

    def __init__(
        self,
        screenshot_dir: Path,
        *,
        allow_localhost: bool = True,
        block_private_ips: bool = True,
    ) -> None:
        self._screenshot_dir = screenshot_dir
        self._allow_localhost = allow_localhost
        self._block_private_ips = block_private_ips

    def _run_http_fallback(self, url: str, timeout: float) -> dict[str, Any]:
        opener = urllib.request.build_opener(
            _GuardedRedirectHandler(
                allow_localhost=self._allow_localhost,
                block_private_ips=self._block_private_ips,
            )
        )
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Gow-BrowserVerify/1.0", "Accept": "text/html,*/*"},
        )
        with opener.open(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200))
            content_type = str(resp.headers.get("Content-Type") or "")
            raw = resp.read(_MAX_HTTP_BYTES)
        body = raw.decode("utf-8", errors="replace")
        parser = _HTMLSummaryParser()
        if "html" in content_type.lower() or "<html" in body[:500].lower():
            parser.feed(body)
        title = " ".join("".join(parser.title_parts).split())
        text_preview = " ".join(parser.text_parts)[:1500]
        if not text_preview:
            text_preview = re.sub(r"\s+", " ", body)[:1500]
        return {
            "ok": 200 <= status < 400,
            "engine": "http_inspector",
            "url": url,
            "status": status,
            "contentType": content_type,
            "title": title,
            "headings": parser.headings[:12],
            "scriptCount": len(parser.scripts),
            "linkCount": len(parser.links),
            "formCount": parser.forms,
            "imageCount": parser.images,
            "consoleErrors": [],
            "pageErrors": [],
            "failedRequests": [],
            "textPreview": redact_secrets(text_preview),
            "note": (
                "Playwright is not installed; used lightweight HTTP/HTML inspector. "
                "Install playwright (`pip install playwright && playwright install chromium`) "
                "for full JS rendering and visual screenshots."
            ),
        }

    def _run_playwright(
        self,
        url: str,
        *,
        action: str,
        selector: str,
        value: str,
        screenshot: bool,
        timeout: float,
    ) -> dict[str, Any]:
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]

        console_errors: list[str] = []
        page_errors: list[str] = []
        failed_requests: list[str] = []
        timeout_ms = int(max(2.0, min(30.0, timeout)) * 1000)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                page.on(
                    "console",
                    lambda m: console_errors.append(m.text[:240])
                    if getattr(m, "type", "") == "error"
                    else None,
                )
                page.on("pageerror", lambda e: page_errors.append(str(e)[:240]))
                page.on(
                    "requestfailed",
                    lambda r: failed_requests.append(
                        f"{r.method} {r.url} ({getattr(r.failure, 'error_text', 'failed')})"
                    ),
                )
                resp = page.goto(url, wait_until="networkidle", timeout=timeout_ms)
                status = int(resp.status) if resp is not None else 200
                if action == "click" and selector:
                    page.locator(selector).first.click(timeout=timeout_ms)
                elif action == "fill" and selector:
                    page.locator(selector).first.fill(value, timeout=timeout_ms)
                title = page.title()
                body_text = page.inner_text("body")[:1500]
                shot_name = ""
                if screenshot:
                    self._screenshot_dir.mkdir(parents=True, exist_ok=True)
                    shot_name = f"shot_{uuid.uuid4().hex[:10]}.png"
                    page.screenshot(path=str(self._screenshot_dir / shot_name), full_page=False)
                return {
                    "ok": (200 <= status < 400) and not page_errors,
                    "engine": "playwright",
                    "url": page.url,
                    "status": status,
                    "title": title,
                    "consoleErrors": console_errors[:20],
                    "pageErrors": page_errors[:20],
                    "failedRequests": failed_requests[:20],
                    "screenshot": f"/api/artifacts/screenshots/{shot_name}" if shot_name else None,
                    "textPreview": redact_secrets(body_text),
                }
            finally:
                browser.close()

    def execute(self, **kwargs: Any) -> ToolResult:
        url = str(kwargs.get("url") or "").strip()
        action = str(kwargs.get("action") or "inspect").strip().lower()
        selector = str(kwargs.get("selector") or "").strip()
        value = str(kwargs.get("value") or "")
        screenshot = bool(kwargs.get("screenshot", True))
        timeout = float(kwargs.get("timeout_seconds") or 12.0)

        err = _validate_browser_url(
            url,
            allow_localhost=self._allow_localhost,
            block_private_ips=self._block_private_ips,
        )
        if err is not None:
            return ToolResult(error=f"browser_verify blocked URL: {err}")

        try:
            if _playwright_available():
                try:
                    result = self._run_playwright(
                        url,
                        action=action,
                        selector=selector,
                        value=value,
                        screenshot=screenshot,
                        timeout=timeout,
                    )
                except Exception:  # noqa: BLE001 - fall back if browser binary absent
                    result = self._run_http_fallback(url, timeout)
            else:
                result = self._run_http_fallback(url, timeout)
            return ToolResult(
                output=json.dumps(result, ensure_ascii=False, indent=2),
                metadata=result,
            )
        except Exception as exc:  # noqa: BLE001
            return ToolResult(error=f"browser_verify failed: {redact_secrets(str(exc))}")
