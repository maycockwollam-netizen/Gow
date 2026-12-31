// Live API + SSE client for Gow's kinetic_sdk.server FastAPI backend
export const API_BASE_URL =
  window.GOW_API_BASE || new URL('api', document.baseURI).toString().replace(/\/$/, '');

const AUTH_STORAGE_KEY = 'gow_auth_token';

export function getAuthToken() {
  try {
    return localStorage.getItem(AUTH_STORAGE_KEY) || '';
  } catch (_) {
    return '';
  }
}

export function setAuthToken(token) {
  try {
    if (token) localStorage.setItem(AUTH_STORAGE_KEY, token);
    else localStorage.removeItem(AUTH_STORAGE_KEY);
  } catch (_) {}
}

function buildAuthHeaders(extra = {}) {
  const token = getAuthToken();
  const headers = { 'Content-Type': 'application/json', ...extra };
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

async function requestJson(path, options = {}) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: buildAuthHeaders(options.headers || {}),
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body && body.detail) detail = body.detail;
    } catch (_) {}
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export function fetchHealth() {
  return requestJson('/health');
}

export function verifyAuthToken(token) {
  return requestJson('/auth/verify', {
    method: 'POST',
    body: JSON.stringify({ token }),
  });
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

export function uploadFile({ filename, contentBase64, mediaType = '' }) {
  return requestJson('/uploads', {
    method: 'POST',
    body: JSON.stringify({ filename, contentBase64, mediaType }),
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

export function testLlmConnection(draft = null) {
  return requestJson('/settings/test-llm', {
    method: 'POST',
    body: JSON.stringify(draft || {}),
  });
}

export function testMcpServer(server) {
  return requestJson('/mcp/test', {
    method: 'POST',
    body: JSON.stringify(server),
  });
}

export function fetchMemory() {
  return requestJson('/memory');
}

export function clearMemory() {
  return requestJson('/memory', {
    method: 'DELETE',
  });
}

export function saveFileContent(path, content) {
  return requestJson('/files/content', {
    method: 'PUT',
    body: JSON.stringify({ path, content }),
  });
}

export function revertGitFile(path) {
  return requestJson('/git/revert', {
    method: 'POST',
    body: JSON.stringify({ path }),
  });
}

export function commitGitChanges(message, files = null) {
  const payload = files ? { message, files } : { message };
  return requestJson('/git/commit', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchAuditLog(limit = 100) {
  const params = new URLSearchParams({ limit: String(limit) });
  return requestJson(`/audit?${params.toString()}`);
}

export function clearAuditLog() {
  return requestJson('/audit', {
    method: 'DELETE',
  });
}

export function mergeSessionWorktree(sessionId, deleteAfter = false) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/worktree/merge`, {
    method: 'POST',
    body: JSON.stringify({ deleteAfter }),
  });
}

export function cleanupSessionWorktree(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/worktree`, {
    method: 'DELETE',
  });
}

export function fetchSkills() {
  return requestJson('/skills');
}

export function uploadSkillZip({ filename, contentBase64 }) {
  return requestJson('/skills/upload-zip', {
    method: 'POST',
    body: JSON.stringify({ filename, contentBase64 }),
  });
}

export function deleteSkill(name) {
  return requestJson(`/skills/${encodeURIComponent(name)}`, {
    method: 'DELETE',
  });
}

export function testIntegration({ id, token = '' }) {
  return requestJson('/integrations/test', {
    method: 'POST',
    body: JSON.stringify({ id, token }),
  });
}

export function fetchWorkspaces() {
  return requestJson('/workspaces');
}

export function switchWorkspace(path) {
  return requestJson('/workspaces/switch', {
    method: 'POST',
    body: JSON.stringify({ path }),
  });
}

export function stageGitFiles(paths, unstage = false) {
  return requestJson('/git/stage', {
    method: 'POST',
    body: JSON.stringify({ paths, unstage }),
  });
}

export function fetchGitBranches() {
  return requestJson('/git/branches');
}

export function checkoutGitBranch(branch, create = false) {
  return requestJson('/git/checkout', {
    method: 'POST',
    body: JSON.stringify({ branch, create }),
  });
}

export function pushGitChanges(remote = 'origin', branch = null) {
  const payload = branch ? { remote, branch } : { remote };
  return requestJson('/git/push', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function buildTerminalWsUrl() {
  const base = API_BASE_URL.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:');
  const token = getAuthToken();
  const q = token ? `?token=${encodeURIComponent(token)}` : '';
  return `${base}/terminal/ws${q}`;
}

export function fetchRepoMap(maxChars = 3500) {
  const params = new URLSearchParams({ max_chars: String(maxChars) });
  return requestJson(`/workspace/map?${params.toString()}`);
}

export function fetchCheckpoints(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/checkpoints`);
}

export function fetchPrDraft(base = null) {
  return requestJson('/git/pr/draft', {
    method: 'POST',
    body: JSON.stringify(base ? { base } : {}),
  });
}

export function createPullRequestApi({ title, body = '', base = null, draft = false, push = true, runTests = false }) {
  return requestJson('/git/pr/create', {
    method: 'POST',
    body: JSON.stringify({ title, body, base, draft, push, runTests }),
  });
}

export function fetchGitPrs(state = 'open') {
  return requestJson(`/git/prs?state=${encodeURIComponent(state)}`);
}

export function fetchLspStatus() {
  return requestJson('/workspace/lsp/status');
}

export function rewindSession(sessionId, checkpointId, { restoreFiles = true, mode = 'rewind' } = {}) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/rewind`, {
    method: 'POST',
    body: JSON.stringify({ checkpointId, restoreFiles, mode }),
  });
}

export async function sendPromptStream({
  sessionId,
  prompt,
  mode,
  model,
  policy,
  files = [],
  uploads = [],
  approvedPlan = null,
  signal,
  onEvent,
}) {
  const payload = { prompt, mode, model, policy, files, uploads };
  if (approvedPlan) payload.approvedPlan = approvedPlan;
  const res = await fetch(`${API_BASE_URL}/sessions/${encodeURIComponent(sessionId)}/events`, {
    method: 'POST',
    headers: buildAuthHeaders(),
    body: JSON.stringify(payload),
    signal,
  });
  if (!res.ok || !res.body) {
    const err = new Error(`HTTP ${res.status} when connecting to ${API_BASE_URL}`);
    err.status = res.status;
    throw err;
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

export function semanticSearchWorkspace(q, topK = 8, pathPrefix = '') {
  const params = new URLSearchParams({ q, top_k: String(topK) });
  if (pathPrefix) params.set('path_prefix', pathPrefix);
  return requestJson(`/workspace/search?${params.toString()}`);
}

export function reindexSemanticSearch(force = false) {
  return requestJson(`/workspace/search/reindex?force=${force ? 'true' : 'false'}`, {
    method: 'POST',
  });
}

export function fetchRepoHooks() {
  return requestJson('/hooks');
}

export function saveRepoHooks(hooks) {
  return requestJson('/hooks', {
    method: 'PUT',
    body: JSON.stringify({ hooks }),
  });
}

export function fetchAnalytics() {
  return requestJson('/analytics');
}

export function getSessionExportUrl(sessionId, format = 'html') {
  const token = getAuthToken();
  const params = new URLSearchParams({ format });
  if (token) params.set('token', token);
  return `${API_BASE_URL}/sessions/${encodeURIComponent(sessionId)}/export?${params.toString()}`;
}

export async function downloadSessionExport(sessionId, format = 'html') {
  const res = await fetch(
    `${API_BASE_URL}/sessions/${encodeURIComponent(sessionId)}/export?format=${encodeURIComponent(format)}`,
    { headers: buildAuthHeaders() }
  );
  if (!res.ok) throw new Error(`Export failed (HTTP ${res.status})`);
  const text = await res.text();
  const ext = format === 'html' ? 'html' : format === 'json' ? 'json' : 'md';
  const blob = new Blob([text], { type: res.headers.get('content-type') || 'text/plain' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `gow-${format}-${sessionId.slice(0, 12)}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function fetchBackgroundJobs() {
  return requestJson('/jobs');
}

export function createBackgroundJob(payload) {
  return requestJson('/jobs', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function cancelBackgroundJob(jobId) {
  return requestJson(`/jobs/${encodeURIComponent(jobId)}/cancel`, {
    method: 'POST',
  });
}

export function deleteBackgroundJob(jobId) {
  return requestJson(`/jobs/${encodeURIComponent(jobId)}`, {
    method: 'DELETE',
  });
}

export function reviewPullRequestApi(payload = {}) {
  return requestJson('/ci/review-pr', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchAuthMe() {
  return requestJson('/auth/me');
}

