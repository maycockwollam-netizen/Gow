"""Session Replay export (Markdown / self-contained HTML / JSON) and Cost Analytics."""

from __future__ import annotations

import html
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any


def compute_workspace_analytics(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate token, cache, cost, model, subagent, and tool metrics across sessions."""
    total_sessions = len(sessions)
    total_tokens = 0
    total_cached_tokens = 0
    total_cost_usd = 0.0
    total_messages = 0
    total_tool_calls = 0
    total_tool_errors = 0
    total_subagent_runs = 0
    total_subagent_cost = 0.0

    by_model: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"sessions": 0, "tokens": 0, "cachedTokens": 0, "costUsd": 0.0}
    )
    by_tool: dict[str, dict[str, int]] = defaultdict(lambda: {"calls": 0, "errors": 0})
    by_subagent: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"runs": 0, "tokens": 0, "costUsd": 0.0, "errors": 0}
    )
    session_rows: list[dict[str, Any]] = []

    for sess in sessions:
        sid = str(sess.get("id") or "")
        title = str(sess.get("title") or "Untitled")
        model = str(sess.get("model") or "unknown")
        tokens = int(sess.get("tokens") or 0)
        cached = int(sess.get("cachedTokens") or 0)
        cost = float(sess.get("cost") or 0.0)
        items = list(sess.get("items") or [])

        total_tokens += tokens
        total_cached_tokens += cached
        total_cost_usd += cost

        m_bucket = by_model[model]
        m_bucket["sessions"] += 1
        m_bucket["tokens"] += tokens
        m_bucket["cachedTokens"] += cached
        m_bucket["costUsd"] = round(float(m_bucket["costUsd"]) + cost, 6)

        sess_tools = 0
        sess_subagents = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            kind = str(item.get("kind") or "")
            if kind in ("user", "assistant"):
                total_messages += 1
            elif kind == "tool":
                total_tool_calls += 1
                sess_tools += 1
                t_name = str(item.get("tool") or item.get("verb") or "tool")
                by_tool[t_name]["calls"] += 1
                if str(item.get("status") or "") in ("error", "denied"):
                    total_tool_errors += 1
                    by_tool[t_name]["errors"] += 1
            elif kind == "subagent":
                total_subagent_runs += 1
                sess_subagents += 1
                sa_name = str(item.get("name") or "subagent")
                sa_tok = int(item.get("tokens") or 0)
                sa_cost = float(item.get("costUsd") or 0.0)
                total_subagent_cost += sa_cost
                sb = by_subagent[sa_name]
                sb["runs"] += 1
                sb["tokens"] += sa_tok
                sb["costUsd"] = round(float(sb["costUsd"]) + sa_cost, 6)
                if str(item.get("status") or "") == "error":
                    sb["errors"] += 1

        session_rows.append(
            {
                "id": sid,
                "title": title,
                "model": model,
                "tokens": tokens,
                "cachedTokens": cached,
                "costUsd": round(cost, 6),
                "toolCalls": sess_tools,
                "subagentRuns": sess_subagents,
                "updatedAt": sess.get("updatedAt") or "",
            }
        )

    cache_hit_ratio = (
        round(total_cached_tokens / total_tokens, 4) if total_tokens > 0 else 0.0
    )
    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "totalSessions": total_sessions,
            "totalMessages": total_messages,
            "totalTokens": total_tokens,
            "totalCachedTokens": total_cached_tokens,
            "cacheHitRatio": cache_hit_ratio,
            "totalCostUsd": round(total_cost_usd, 6),
            "totalToolCalls": total_tool_calls,
            "totalToolErrors": total_tool_errors,
            "totalSubagentRuns": total_subagent_runs,
            "totalSubagentCostUsd": round(total_subagent_cost, 6),
        },
        "byModel": [
            {"model": k, **v}
            for k, v in sorted(by_model.items(), key=lambda kv: kv[1]["costUsd"], reverse=True)
        ],
        "byTool": [
            {"tool": k, **v}
            for k, v in sorted(by_tool.items(), key=lambda kv: kv[1]["calls"], reverse=True)
        ],
        "bySubagent": [
            {"name": k, **v}
            for k, v in sorted(by_subagent.items(), key=lambda kv: kv[1]["runs"], reverse=True)
        ],
        "sessions": session_rows[:50],
    }


def export_session_markdown(session: dict[str, Any]) -> str:
    """Render a session transcript as clean, shareable GitHub-flavored Markdown."""
    title = str(session.get("title") or "Gow Session")
    sid = str(session.get("id") or "")
    model = str(session.get("model") or "unknown")
    tokens = int(session.get("tokens") or 0)
    cached = int(session.get("cachedTokens") or 0)
    cost = float(session.get("cost") or 0.0)

    lines: list[str] = [
        f"# {title}",
        "",
        f"- **Session ID**: `{sid}`",
        f"- **Model**: `{model}`",
        f"- **Tokens**: `{tokens:,}` (cached: `{cached:,}`)",
        f"- **Estimated Cost**: `${cost:.4f}`",
        "",
        "---",
        "",
    ]
    for idx, item in enumerate(session.get("items") or [], start=1):
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "")
        if kind == "user":
            lines.append(f"## [{idx}] User")
            lines.append("")
            lines.append(str(item.get("text") or ""))
            lines.append("")
        elif kind == "assistant":
            lines.append(f"## [{idx}] Assistant")
            lines.append("")
            lines.append(str(item.get("text") or ""))
            lines.append("")
        elif kind == "tool":
            verb = str(item.get("verb") or item.get("tool") or "tool")
            target = str(item.get("target") or "")
            status = str(item.get("status") or "done")
            lines.append(f"### [{idx}] Tool: `{verb}` {target} (`{status}`)")
            out = str(item.get("output") or "").strip()
            if out:
                lines.append("")
                lines.append("```text")
                lines.append(out[:3000])
                lines.append("```")
            lines.append("")
        elif kind == "subagent":
            name = str(item.get("name") or "subagent")
            s_model = str(item.get("model") or "")
            status = str(item.get("status") or "done")
            dur = int(item.get("durationMs") or 0)
            lines.append(
                f"### [{idx}] Subagent `@{name}` ({s_model}) — `{status}` ({dur}ms)"
            )
            summary = str(item.get("summary") or "").strip()
            if summary:
                lines.append("")
                lines.append(summary[:2000])
            lines.append("")
        elif kind == "reasoning":
            text = str(item.get("text") or "").strip()
            if text:
                lines.append(f"<details><summary>[{idx}] Reasoning</summary>\n\n{text}\n\n</details>\n")
    return "\n".join(lines).strip() + "\n"


def export_session_html_replay(session: dict[str, Any]) -> str:
    """Build a self-contained offline HTML interactive replay viewer for *session*."""
    title = html.escape(str(session.get("title") or "Gow Session Replay"))
    payload_json = json.dumps(session, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title} — Gow Replay</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin: 0; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; background: #0c0d10; color: #e5e7eb; }}
  header {{ position: sticky; top: 0; z-index: 10; background: #12141a; border-bottom: 1px solid #242731; padding: 12px 20px; display: flex; flex-wrap: wrap; align-items: center; gap: 12px; justify-content: space-between; }}
  .meta {{ font-family: ui-monospace, SFMono-Regular, monospace; font-size: 12px; color: #9ca3af; display: flex; gap: 12px; flex-wrap: wrap; }}
  .controls {{ display: flex; align-items: center; gap: 8px; }}
  button {{ background: #1c1f29; color: #e5e7eb; border: 1px solid #2d3240; border-radius: 8px; padding: 6px 12px; font-size: 12px; cursor: pointer; }}
  button:hover {{ border-color: #60a5fa; color: #fff; }}
  main {{ max-width: 920px; margin: 20px auto; padding: 0 16px 64px; display: flex; flex-direction: column; gap: 12px; }}
  .card {{ background: #14171f; border: 1px solid #252936; border-radius: 10px; padding: 14px 16px; }}
  .card.user {{ border-left: 3px solid #60a5fa; }}
  .card.assistant {{ border-left: 3px solid #34d399; }}
  .card.tool {{ border-left: 3px solid #fbbf24; font-family: ui-monospace, monospace; font-size: 12px; }}
  .card.subagent {{ border-left: 3px solid #a78bfa; }}
  .badge {{ display: inline-block; font-size: 11px; padding: 2px 7px; border-radius: 999px; background: #1f2430; color: #cbd5e1; margin-right: 6px; }}
  pre {{ white-space: pre-wrap; word-break: break-word; background: #0d1016; padding: 10px; border-radius: 6px; border: 1px solid #1f2330; overflow-x: auto; font-size: 12px; }}
  input[type=range] {{ width: 160px; }}
</style>
</head>
<body>
<header>
  <div>
    <strong>{title}</strong>
    <div class="meta" id="meta"></div>
  </div>
  <div class="controls">
    <button id="prev-btn">◀ Prev</button>
    <button id="play-btn">▶ Play</button>
    <button id="next-btn">Next ▶</button>
    <input id="scrubber" type="range" min="0" max="0" value="0" />
    <span class="meta" id="step-label">0 / 0</span>
  </div>
</header>
<main id="timeline"></main>
<script>
(function() {{
  const session = {payload_json};
  const items = Array.isArray(session.items) ? session.items : [];
  const metaEl = document.getElementById('meta');
  const tl = document.getElementById('timeline');
  const scrubber = document.getElementById('scrubber');
  const stepLabel = document.getElementById('step-label');
  const playBtn = document.getElementById('play-btn');
  metaEl.textContent = `Model: ${{session.model || 'unknown'}} · Tokens: ${{(session.tokens || 0).toLocaleString()}} · Cached: ${{(session.cachedTokens || 0).toLocaleString()}} · Cost: $${{Number(session.cost || 0).toFixed(4)}}`;
  scrubber.max = String(items.length);
  let cursor = items.length;
  let timer = null;

  function esc(s) {{
    return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }}
  function render() {{
    scrubber.value = String(cursor);
    stepLabel.textContent = `${{cursor}} / ${{items.length}}`;
    tl.innerHTML = items.slice(0, cursor).map((it, idx) => {{
      const k = it.kind || 'note';
      if (k === 'user' || k === 'assistant') {{
        return `<div class="card ${{k}}"><div class="badge">#${{idx+1}} ${{k.toUpperCase()}}</div><pre>${{esc(it.text)}}</pre></div>`;
      }}
      if (k === 'tool') {{
        return `<div class="card tool"><div><span class="badge">#${{idx+1}} TOOL</span><strong>${{esc(it.verb || it.tool)}}</strong> ${{esc(it.target)}} <span class="badge">${{esc(it.status)}}</span></div>${{it.output ? `<pre>${{esc(it.output)}}</pre>` : ''}}</div>`;
      }}
      if (k === 'subagent') {{
        return `<div class="card subagent"><div><span class="badge">#${{idx+1}} @${{esc(it.name)}}</span><span class="badge">${{esc(it.model)}}</span><span class="badge">${{esc(it.status)}}</span></div>${{it.summary ? `<pre>${{esc(it.summary)}}</pre>` : ''}}</div>`;
      }}
      return `<div class="card"><span class="badge">#${{idx+1}} ${{esc(k)}}</span><pre>${{esc(it.text || JSON.stringify(it))}}</pre></div>`;
    }}).join('');
  }}
  document.getElementById('prev-btn').onclick = () => {{ cursor = Math.max(0, cursor - 1); render(); }};
  document.getElementById('next-btn').onclick = () => {{ cursor = Math.min(items.length, cursor + 1); render(); }};
  scrubber.oninput = () => {{ cursor = Number(scrubber.value); render(); }};
  playBtn.onclick = () => {{
    if (timer) {{ clearInterval(timer); timer = null; playBtn.textContent = '▶ Play'; return; }}
    if (cursor >= items.length) cursor = 0;
    playBtn.textContent = '⏸ Pause';
    timer = setInterval(() => {{
      if (cursor >= items.length) {{ clearInterval(timer); timer = null; playBtn.textContent = '▶ Play'; return; }}
      cursor += 1;
      render();
    }}, 650);
  }};
  render();
}})();
</script>
</body>
</html>
"""
