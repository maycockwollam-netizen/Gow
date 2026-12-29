// Live API + SSE client for Gow's kinetic_sdk.server FastAPI backend
export const API_BASE_URL =
  window.GOW_API_BASE || new URL('api', document.baseURI).toString().replace(/\/$/, '');

async function requestJson(path, options = {}) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body && body.detail) detail = body.detail;
    } catch (_) {}
    throw new Error(detail);
  }
  return res.json();
}

export function fetchHealth() {
  return requestJson('/health');
}

export function fetchWorkspace() {
  return requestJson('/workspace');
}

export function fetchFiles(q = '', limit = 300) {
  const params = new URLSearchParams({ q, limit: String(limit) });
  return requestJson(`/files?${params.toString()}`);
}

export function fetchFileContent(path) {
  const params = new URLSearchParams({ path });
  return requestJson(`/files/content?${params.toString()}`);
}

export function fetchDiffs() {
  return requestJson('/diffs');
}

export function runTerminal(command, cwd = null) {
  return requestJson('/terminal', {
    method: 'POST',
    body: JSON.stringify({ command, cwd }),
  });
}

export function fetchSessions() {
  return requestJson('/sessions');
}

export function fetchSession(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}`);
}

export function createSession(title = 'Phiên mới') {
  return requestJson('/sessions', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
}

export function updateSession(sessionId, payload) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function deleteSession(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  });
}

export function compactSession(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/compact`, {
    method: 'POST',
  });
}

export function cancelSessionRun(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/cancel`, {
    method: 'POST',
  });
}

export function resolveApproval(sessionId, approvalId, decision) {
  return requestJson(
    `/sessions/${encodeURIComponent(sessionId)}/approvals/${encodeURIComponent(approvalId)}`,
    {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }
  );
}

export function fetchSettings() {
  return requestJson('/settings');
}

export function saveSettings(bundle) {
  return requestJson('/settings', {
    method: 'PUT',
    body: JSON.stringify(bundle),
  });
}

export async function sendPromptStream({
  sessionId,
  prompt,
  mode,
  model,
  policy,
  files = [],
  signal,
  onEvent,
}) {
  const res = await fetch(`${API_BASE_URL}/sessions/${encodeURIComponent(sessionId)}/events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt, mode, model, policy, files }),
    signal,
  });
  if (!res.ok || !res.body) {
    throw new Error(`HTTP ${res.status} when connecting to ${API_BASE_URL}`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const chunks = buf.split('\n\n');
    buf = chunks.pop() || '';
    for (const chunk of chunks) {
      const line = chunk.split('\n').find((l) => l.startsWith('data:'));
      if (!line) continue;
      try {
        onEvent?.(JSON.parse(line.slice(5).trim()));
      } catch (_) {}
    }
  }
  if (buf.trim()) {
    const line = buf.split('\n').find((l) => l.startsWith('data:'));
    if (line) {
      try {
        onEvent?.(JSON.parse(line.slice(5).trim()));
      } catch (_) {}
    }
  }
}
