// Auto-generated classic script bundle (run `python3 web_ui/build_bundle.py`).
(function () {
  'use strict';

  // --- src/data/providers.js ---
// All 27 OpenHands providers (src/utils/map-provider.ts) + DeepSeek (Gow)
const PROVIDER_PRESETS = {
        openai: { label: 'OpenAI', keyHint: 'sk-proj-...', models: ['gpt-4o', 'gpt-4o-mini', 'o3-mini'] },
        anthropic: { label: 'Anthropic', keyHint: 'sk-ant-...', models: ['claude-3.7-sonnet', 'claude-3.5-haiku'] },
        gemini: { label: 'Gemini', keyHint: 'AIza...', models: ['gemini-2.5-pro', 'gemini-2.5-flash'] },
        deepseek: { label: 'DeepSeek (Gow)', keyHint: 'sk-...', models: ['deepseek-chat', 'deepseek-reasoner'] },
        openrouter: { label: 'OpenRouter', keyHint: 'sk-or-...', models: ['openai/gpt-4o', 'anthropic/claude-3.7-sonnet'] },
        openhands: { label: 'OpenHands', keyHint: 'oh-...', models: ['openhands/claude-sonnet-4'] },
        azure: { label: 'Azure', keyHint: 'Azure API key', models: ['azure/gpt-4o', 'azure/gpt-4o-mini'] },
        azure_ai: { label: 'Azure AI Studio', keyHint: 'Azure AI key', models: ['azure_ai/llama-3.3-70b'] },
        vertex_ai: { label: 'VertexAI', keyHint: 'GCP credentials JSON', models: ['vertex_ai/gemini-2.5-pro'] },
        palm: { label: 'PaLM', keyHint: 'AIza...', models: ['palm/chat-bison'] },
        sagemaker: { label: 'AWS SageMaker', keyHint: 'AWS key', models: ['sagemaker/default'] },
        bedrock: { label: 'AWS Bedrock', keyHint: 'AWS key', models: ['bedrock/anthropic.claude-3-7-sonnet'] },
        mistral: { label: 'Mistral AI', keyHint: 'Mistral API key', models: ['mistral/mistral-large-latest', 'mistral/codestral-latest'] },
        anyscale: { label: 'Anyscale', keyHint: 'esecret_...', models: ['anyscale/meta-llama/Llama-3-70b'] },
        databricks: { label: 'Databricks', keyHint: 'dapi...', models: ['databricks/databricks-meta-llama-3-70b'] },
        ollama: { label: 'Ollama', keyHint: 'Không bắt buộc (local)', models: ['ollama/qwen2.5-coder', 'ollama/llama3.2'] },
        perplexity: { label: 'Perplexity AI', keyHint: 'pplx-...', models: ['perplexity/sonar-pro'] },
        friendliai: { label: 'FriendliAI', keyHint: 'flp_...', models: ['friendliai/meta-llama-3.3-70b'] },
        groq: { label: 'Groq', keyHint: 'gsk_...', models: ['groq/llama-3.3-70b-versatile'] },
        fireworks_ai: { label: 'Fireworks AI', keyHint: 'fw_...', models: ['fireworks_ai/accounts/fireworks/models/deepseek-v3'] },
        cloudflare: { label: 'Cloudflare Workers AI', keyHint: 'CF API token', models: ['cloudflare/@cf/meta/llama-3.3-70b'] },
        deepinfra: { label: 'DeepInfra', keyHint: 'DeepInfra key', models: ['deepinfra/meta-llama/Llama-3.3-70B-Instruct'] },
        ai21: { label: 'AI21', keyHint: 'AI21 key', models: ['ai21/jamba-1.5-large'] },
        replicate: { label: 'Replicate', keyHint: 'r8_...', models: ['replicate/meta/meta-llama-3-70b-instruct'] },
        voyage: { label: 'Voyage AI', keyHint: 'pa-...', models: ['voyage/voyage-code-3'] },
        lemonade: { label: 'Lemonade', keyHint: 'Lemonade key', models: ['lemonade/default'] },
        clarifai: { label: 'Clarifai', keyHint: 'PAT token', models: ['clarifai/default'] },
        moonshot: { label: 'Moonshot', keyHint: 'sk-...', models: ['moonshot/moonshot-v1-128k'] },
      };


  // --- src/data/prompts.js ---
// Quick prompt templates for the chat composer (+) menu
const PROMPT_TEMPLATES = [
        {
          value: 'bugfix',
          label: 'Sửa bug & chạy TestGate',
          text: 'Phân tích nguyên nhân lỗi, đề xuất diff tối thiểu và chạy lại TestGate để xác minh.'
        },
        {
          value: 'refactor',
          label: 'Refactor tối ưu & sạch code',
          text: 'Rà soát đoạn code đính kèm, tách hàm rõ ràng, giảm lặp code và giữ nguyên hành vi cũ.'
        },
        {
          value: 'tests',
          label: 'Viết unit test đầy đủ',
          text: 'Viết bộ unit test bao phủ luồng chính, edge case và error path cho phần thay đổi này.'
        },
        {
          value: 'explain',
          label: 'Giải thích luồng xử lý',
          text: 'Giải thích ngắn gọn kiến trúc, luồng dữ liệu chính và các rủi ro cần lưu ý trong file này.'
        },
      ];


  // --- src/data/settings-meta.js ---
const SETTINGS_META = {
        app: ['Application', 'Ngôn ngữ, theme, thông báo âm thanh và Git identity (F16).'],
        llm: ['LLM & Providers', 'Chọn nhà cung cấp có sẵn (chỉ cần API key) hoặc tự thêm endpoint tùy chỉnh.'],
        agent: ['Agent & Memory', 'Subagents (DelegateTool), bộ nhớ bền vững và Condenser.'],
        verify: ['Verification & Security', 'Confirmation Mode, Security Analyzer và TestGateVerifier (F15).'],
        runtime: ['Limits & Runtime', 'Max iterations, budget USD và môi trường Local / Worktree / Docker.'],
        integrations: ['Integrations', 'Liên kết tài khoản GitHub, GitLab, Telegram Bot, Slack, Discord và Linear.'],
        mcp: ['MCP & Secrets', 'Quản lý MCP servers (fail-closed) và kho biến môi trường / API keys.'],
      };


  // --- src/data/files.js ---
const WORKSPACE_FILES = [
        {
          path: 'kinetic_sdk/agent/loop_steps.py',
          content: '"""Loop steps written once for sync and async runtimes (ADR-0010)."""\n\nACCEPT = "accept"\nRETRY = "retry"\nFAIL = "fail"\n\ndef accept_final_answer(agent, answer, *, iteration, verification_retries_left, escalated):\n    if agent.completion_policy is not None and agent.task_plan is not None:\n        problems = agent.completion_policy.problems(...)\n        ...\n    if agent.answer_verifier is not None:\n        accepted, feedback = yield ("verify", answer)\n        ...',
        },
        {
          path: 'kinetic_sdk/agent/test_gate.py',
          content: '"""Verification gate: accept final answer only if commands exit 0."""\n\nclass TestGateVerifier:\n    def verify(self, task: str, answer: str, plan=None) -> VerificationResult:\n        for gate in self.commands:\n            result = self._runner(gate)\n            if not outcome.passed:\n                return VerificationResult(False, self._feedback(outcome))\n        return VerificationResult(True, summary)',
        },
        {
          path: 'kinetic_sdk/agent/retry_policy.py',
          content: '"""Cancellation-aware retry backoff policy."""\n\nasync def sleep_backoff_async(delay: float, cancel_event) -> bool:\n    try:\n        await asyncio.wait_for(cancel_event.wait(), timeout=delay)\n        return False  # cancelled\n    except asyncio.TimeoutError:\n        return True',
        },
        {
          path: 'kinetic_sdk/agent/config.py',
          content: '@dataclass(frozen=True)\nclass AgentConfig:\n    max_iterations: int = 20\n    verification_required: bool = False\n    max_verification_retries: int = 2',
        },
        {
          path: 'docs/architecture/0010-shared-agent-loop.md',
          content: '# ADR-0010 — One loop for Agent and AsyncAgent\nStatus: in progress — slice 1 shipped (loop_steps.py + common.py).\nTarget: generator of effects with sync/async drivers.',
        },
      ];


  // --- src/utils/icons.js ---
// Crisp monochrome SVG line icons (zero emoji)
const ATTACH_ICONS = {
  upload_file: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M12 18v-6"/><path d="m9 15 3-3 3 3"/></svg>',
  upload_img: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>',
  repo: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8"/></svg>',
  prompt: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M4 6h16"/><path d="M4 12h10"/><path d="M4 18h12"/><path d="m18 14 2 2-2 2"/></svg>',
};

const INTEGRATION_ICONS = {
  github: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg>',
  gitlab: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="m22 13.3-10 7.7-10-7.7 3-9.3 3.2 6h7.6L19 4z"/></svg>',
  telegram: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>',
  slack: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M6 12h12"/><path d="M12 6v12"/><rect x="4" y="4" width="16" height="16" rx="4"/></svg>',
  discord: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
  linear: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="m5.5 14.5 9-9"/><path d="m8.5 18 9.5-9.5"/></svg>',
};


  // --- src/utils/dom.js ---
// Small DOM & formatting helpers
const $ = (id) => document.getElementById(id);

const esc = (s) =>
  String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');


  // --- src/services/api.js ---
// Live API + SSE client for Gow's kinetic_sdk.server FastAPI backend
const API_BASE_URL =
  window.GOW_API_BASE || new URL('api', document.baseURI).toString().replace(/\/$/, '');

const AUTH_STORAGE_KEY = 'gow_auth_token';

function getAuthToken() {
  try {
    return localStorage.getItem(AUTH_STORAGE_KEY) || '';
  } catch (_) {
    return '';
  }
}

function setAuthToken(token) {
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

function fetchHealth() {
  return requestJson('/health');
}

function verifyAuthToken(token) {
  return requestJson('/auth/verify', {
    method: 'POST',
    body: JSON.stringify({ token }),
  });
}

function fetchWorkspace() {
  return requestJson('/workspace');
}

function fetchFiles(q = '', limit = 300) {
  const params = new URLSearchParams({ q, limit: String(limit) });
  return requestJson(`/files?${params.toString()}`);
}

function fetchFileContent(path) {
  const params = new URLSearchParams({ path });
  return requestJson(`/files/content?${params.toString()}`);
}

function fetchDiffs() {
  return requestJson('/diffs');
}

function runTerminal(command, cwd = null) {
  return requestJson('/terminal', {
    method: 'POST',
    body: JSON.stringify({ command, cwd }),
  });
}

function uploadFile({ filename, contentBase64, mediaType = '' }) {
  return requestJson('/uploads', {
    method: 'POST',
    body: JSON.stringify({ filename, contentBase64, mediaType }),
  });
}

function fetchSessions() {
  return requestJson('/sessions');
}

function fetchSession(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}`);
}

function createSession(title = 'Phiên mới') {
  return requestJson('/sessions', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
}

function updateSession(sessionId, payload) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

function deleteSession(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  });
}

function compactSession(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/compact`, {
    method: 'POST',
  });
}

function cancelSessionRun(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/cancel`, {
    method: 'POST',
  });
}

function resolveApproval(sessionId, approvalId, decision) {
  return requestJson(
    `/sessions/${encodeURIComponent(sessionId)}/approvals/${encodeURIComponent(approvalId)}`,
    {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }
  );
}

function fetchSettings() {
  return requestJson('/settings');
}

function saveSettings(bundle) {
  return requestJson('/settings', {
    method: 'PUT',
    body: JSON.stringify(bundle),
  });
}

function testLlmConnection(draft = null) {
  return requestJson('/settings/test-llm', {
    method: 'POST',
    body: JSON.stringify(draft || {}),
  });
}

function testMcpServer(server) {
  return requestJson('/mcp/test', {
    method: 'POST',
    body: JSON.stringify(server),
  });
}

function fetchMemory() {
  return requestJson('/memory');
}

function clearMemory() {
  return requestJson('/memory', {
    method: 'DELETE',
  });
}

function saveFileContent(path, content) {
  return requestJson('/files/content', {
    method: 'PUT',
    body: JSON.stringify({ path, content }),
  });
}

function revertGitFile(path) {
  return requestJson('/git/revert', {
    method: 'POST',
    body: JSON.stringify({ path }),
  });
}

function commitGitChanges(message, files = null) {
  const payload = files ? { message, files } : { message };
  return requestJson('/git/commit', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

function fetchAuditLog(limit = 100) {
  const params = new URLSearchParams({ limit: String(limit) });
  return requestJson(`/audit?${params.toString()}`);
}

function clearAuditLog() {
  return requestJson('/audit', {
    method: 'DELETE',
  });
}

function mergeSessionWorktree(sessionId, deleteAfter = false) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/worktree/merge`, {
    method: 'POST',
    body: JSON.stringify({ deleteAfter }),
  });
}

function cleanupSessionWorktree(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/worktree`, {
    method: 'DELETE',
  });
}

function fetchSkills() {
  return requestJson('/skills');
}

function uploadSkillZip({ filename, contentBase64 }) {
  return requestJson('/skills/upload-zip', {
    method: 'POST',
    body: JSON.stringify({ filename, contentBase64 }),
  });
}

function deleteSkill(name) {
  return requestJson(`/skills/${encodeURIComponent(name)}`, {
    method: 'DELETE',
  });
}

function testIntegration({ id, token = '' }) {
  return requestJson('/integrations/test', {
    method: 'POST',
    body: JSON.stringify({ id, token }),
  });
}

function fetchWorkspaces() {
  return requestJson('/workspaces');
}

function switchWorkspace(path) {
  return requestJson('/workspaces/switch', {
    method: 'POST',
    body: JSON.stringify({ path }),
  });
}

function stageGitFiles(paths, unstage = false) {
  return requestJson('/git/stage', {
    method: 'POST',
    body: JSON.stringify({ paths, unstage }),
  });
}

function fetchGitBranches() {
  return requestJson('/git/branches');
}

function checkoutGitBranch(branch, create = false) {
  return requestJson('/git/checkout', {
    method: 'POST',
    body: JSON.stringify({ branch, create }),
  });
}

function pushGitChanges(remote = 'origin', branch = null) {
  const payload = branch ? { remote, branch } : { remote };
  return requestJson('/git/push', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

function buildTerminalWsUrl() {
  const base = API_BASE_URL.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:');
  const token = getAuthToken();
  const q = token ? `?token=${encodeURIComponent(token)}` : '';
  return `${base}/terminal/ws${q}`;
}

function fetchRepoMap(maxChars = 3500) {
  const params = new URLSearchParams({ max_chars: String(maxChars) });
  return requestJson(`/workspace/map?${params.toString()}`);
}

function fetchCheckpoints(sessionId) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/checkpoints`);
}

function fetchPrDraft(base = null) {
  return requestJson('/git/pr/draft', {
    method: 'POST',
    body: JSON.stringify(base ? { base } : {}),
  });
}

function createPullRequestApi({ title, body = '', base = null, draft = false, push = true, runTests = false }) {
  return requestJson('/git/pr/create', {
    method: 'POST',
    body: JSON.stringify({ title, body, base, draft, push, runTests }),
  });
}

function fetchGitPrs(state = 'open') {
  return requestJson(`/git/prs?state=${encodeURIComponent(state)}`);
}

function fetchLspStatus() {
  return requestJson('/workspace/lsp/status');
}

function rewindSession(sessionId, checkpointId, { restoreFiles = true, mode = 'rewind' } = {}) {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/rewind`, {
    method: 'POST',
    body: JSON.stringify({ checkpointId, restoreFiles, mode }),
  });
}

async function sendPromptStream({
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

function semanticSearchWorkspace(q, topK = 8, pathPrefix = '') {
  const params = new URLSearchParams({ q, top_k: String(topK) });
  if (pathPrefix) params.set('path_prefix', pathPrefix);
  return requestJson(`/workspace/search?${params.toString()}`);
}

function reindexSemanticSearch(force = false) {
  return requestJson(`/workspace/search/reindex?force=${force ? 'true' : 'false'}`, {
    method: 'POST',
  });
}

function fetchRepoHooks() {
  return requestJson('/hooks');
}

function saveRepoHooks(hooks) {
  return requestJson('/hooks', {
    method: 'PUT',
    body: JSON.stringify({ hooks }),
  });
}

function fetchAnalytics() {
  return requestJson('/analytics');
}

function getSessionExportUrl(sessionId, format = 'html') {
  const token = getAuthToken();
  const params = new URLSearchParams({ format });
  if (token) params.set('token', token);
  return `${API_BASE_URL}/sessions/${encodeURIComponent(sessionId)}/export?${params.toString()}`;
}

async function downloadSessionExport(sessionId, format = 'html') {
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

function fetchBackgroundJobs() {
  return requestJson('/jobs');
}

function createBackgroundJob(payload) {
  return requestJson('/jobs', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

function cancelBackgroundJob(jobId) {
  return requestJson(`/jobs/${encodeURIComponent(jobId)}/cancel`, {
    method: 'POST',
  });
}

function deleteBackgroundJob(jobId) {
  return requestJson(`/jobs/${encodeURIComponent(jobId)}`, {
    method: 'DELETE',
  });
}

function reviewPullRequestApi(payload = {}) {
  return requestJson('/ci/review-pr', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

function fetchAuthMe() {
  return requestJson('/auth/me');
}



  // --- src/state.js ---
// Shared UI state, helpers, markdown & diff renderers


      function toast(msg) {
        const el = $('toast');
        el.textContent = msg;
        el.classList.remove('opacity-0', 'translate-y-3');
        el.classList.add('opacity-100', 'translate-y-0');
        clearTimeout(toast._t);
        toast._t = setTimeout(() => {
          el.classList.add('opacity-0', 'translate-y-3');
          el.classList.remove('opacity-100', 'translate-y-0');
        }, 1800);
      }

      function copyText(text, label = 'Đã copy') {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(() => toast(label)).catch(() => fallbackCopy(text, label));
        } else {
          fallbackCopy(text, label);
        }
      }
      function fallbackCopy(text, label) {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); toast(label); } catch (_) { toast('Không thể copy'); }
        document.body.removeChild(ta);
      }

      function renderMarkdown(text) {
        let html = esc(text);
        html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
          const enc = encodeURIComponent(code.trim());
          return `<div class="my-2.5 overflow-hidden rounded-xl border border-line bg-rail">
            <div class="flex items-center justify-between border-b border-line px-3 py-1.5 text-[11px] text-inkFaint">
              <span class="font-mono">${lang || 'text'}</span>
              <button type="button" data-copy-code="${enc}" class="copy-code-btn hover:text-ink transition">Copy</button>
            </div>
            <pre class="p-3 font-mono text-xs leading-relaxed text-neutral-200 overflow-x-auto">${code.trim()}</pre>
          </div>`;
        });
        html = html.replace(/`([^`]+)`/g, '<code class="rounded bg-hover px-1.5 py-0.5 font-mono text-[12px] text-neutral-200">$1</code>');
        html = html.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-semibold text-ink">$1</strong>');
        html = html.replace(/\n/g, '<br>');
        return html;
      }

      function renderDiffLines(lines) {
        return lines
          .map((line) => {
            const cls = line.startsWith('+')
              ? 'diff-add'
              : line.startsWith('-')
              ? 'diff-del'
              : line.startsWith('@@')
              ? 'diff-hunk'
              : 'text-inkMuted';
            return `<div class="px-3 py-0.5 font-mono text-[11px] leading-5 whitespace-pre-wrap break-all ${cls}">${esc(line)}</div>`;
          })
          .join('');
      }

      // -------------------- Repo Files Mock --------------------
      // Imported from ./data/files.js

      let seq = 300;
      const uid = (p) => `${p}_${++seq}`;

      const state = {
        backendConnected: false,
        backendMode: 'offline',
        workspaceFiles: WORKSPACE_FILES.map((f) => ({ path: f.path, size: (f.content || '').length })),
        fileCache: Object.fromEntries(WORKSPACE_FILES.map((f) => [f.path, f.content])),
        abortController: null,
        project: 'Gow',
        branch: 'main',
        activeSessionId: 's_adr10',
        model: 'gpt-4o',
        mode: 'build',
        policy: 'ask',
        search: '',
        panelTab: 'changes',
        panelOpenMobile: false,
        leftCollapsed: false,
        selectedFile: 'kinetic_sdk/agent/loop_steps.py',
        attachedFiles: [],
        uploadedFiles: [],
        showAddSecret: false,
        llmTestResult: null,
        llmTesting: false,
        mcpTestStatus: {},
        memorySummary: null,
        editingFile: false,
        editingFileContent: '',
        eventsViewMode: 'sse',
        diffSplitMode: false,
        auditEntries: [],
        skills: [],
        skillError: '',
        integrationTestStatus: {},
        workspaces: [],
        gitBranches: [],
        ptyMode: false,
        ptyConnected: false,
        ptySocket: null,
        ptyOutput: '',
        ptyTerm: null,
        ptyFitAddon: null,
        ptyResizeObs: null,
        running: false,
        pendingApproval: null,
        timers: [],
        settingsTab: 'app',
        settingsDirty: false,
        settings: {
          theme: 'neutral',
          language: 'vi',
          sound: false,
          gitName: 'gow-dev',
          gitEmail: 'dev@gow.local',
          titleModel: 'auto',
          providerMode: 'preset',
          presetProvider: 'openai',
          presetApiKey: '',
          customName: '',
          customModel: '',
          baseUrl: '',
          apiKey: '',
          subagentsEnabled: true,
          persistentMemory: true,
          repoMapEnabled: true,
          autoDiagnostics: true,
          enableFallbackChain: true,
          fallbackModels: '',
          retryMaxAttempts: 1,
          hooksEnabled: true,
          semanticSearchEnabled: true,
          streamingEnabled: true,
          promptCaching: true,
          condenserEnabled: true,
          condenserKind: 'llm_summarizing',
          condenserMaxSize: 240,
          keepFirstEvents: 2,
          securityAnalyzer: 'llm_risk',
          criticEnabled: true,
          criticCommands: 'pytest -q && ruff check .',
          maxVerificationRetries: 2,
          maxIterations: 20,
          maxBudgetUsd: '2.00',
          subagentTimeoutSeconds: 120,
          subagentMaxToolCalls: 60,
          subagentMaxCostUsd: '1.00',
          runtimeMode: 'local',
          worktreeBase: 'main',
          worktreePrefix: 'gow/',
          dockerImage: 'python:3.12-slim',
          dockerCpu: '2',
          dockerMem: '4g',
        },
        subagents: [
          {
            name: 'researcher',
            model: 'gemini-2.5-flash',
            description: 'Phân tích, tổng hợp thông tin chi tiết và lập kế hoạch (read-only).',
            prompt: 'Bạn là subagent chuyên phân tích và tổng hợp (chỉ đọc). Trả lời ngắn gọn, có cấu trúc.',
            tools: ['glob', 'grep', 'file_editor', 'lsp', 'web_fetch'],
            enabled: true,
          },
          {
            name: 'coder',
            model: 'claude-3.7-sonnet',
            description: 'Viết code, sửa lỗi và áp dụng patch sạch.',
            prompt: 'Bạn là subagent chuyên lập trình. Đưa ra code sạch và chạy được.',
            tools: ['glob', 'grep', 'file_editor', 'apply_patch', 'lsp', 'run_shell', 'git'],
            enabled: true,
          },
          {
            name: 'reviewer',
            model: 'gpt-4o',
            description: 'Rà soát diff, tìm bug, lỗ hổng bảo mật và đề xuất sửa (read-only).',
            prompt: 'Bạn là subagent code reviewer khắt khe. Chỉ ra bug, edge case và rủi ro bảo mật.',
            tools: ['glob', 'grep', 'file_editor', 'lsp', 'git'],
            enabled: true,
          },
          {
            name: 'tester',
            model: 'gpt-4o-mini',
            description: 'Viết test, chạy pytest/ruff và kiểm tra giao diện bằng browser_verify.',
            prompt: 'Bạn là subagent QA/Tester. Viết test tái hiện lỗi và xác minh kết quả.',
            tools: ['glob', 'grep', 'file_editor', 'run_shell', 'browser_verify', 'lsp'],
            enabled: true,
          },
        ],
        showAddSubagent: false,
        secrets: [
          { name: 'OPENAI_API_KEY', value: 'sk-proj-••••••••' },
          { name: 'GITHUB_TOKEN', value: 'ghp_••••••••' },
        ],
        showAddMcp: false,
        newMcpTransport: 'stdio',
        editingIntegration: null,
        integrations: [
          { id: 'github', name: 'GitHub', desc: 'Repo, PR, Issues và tự động push commit.', placeholder: 'ghp_... (Personal Access Token)', connected: false, detail: '' },
          { id: 'gitlab', name: 'GitLab', desc: 'Đồng bộ merge request & pipeline CI/CD.', placeholder: 'glpat-...', connected: false, detail: '' },
          { id: 'telegram', name: 'Telegram Bot', desc: 'Điều khiển Gow qua bot_telegram.py.', placeholder: '123456:ABC-DEF... (Bot Token)', connected: false, detail: '' },
          { id: 'slack', name: 'Slack', desc: 'Gửi cảnh báo & xác nhận tool từ channel.', placeholder: 'xoxb-... hoặc Webhook URL', connected: false, detail: '' },
          { id: 'discord', name: 'Discord', desc: 'Nhận thông báo session & TestGate.', placeholder: 'https://discord.com/api/webhooks/...', connected: false, detail: '' },
          { id: 'linear', name: 'Linear', desc: 'Đọc ticket, cập nhật trạng thái issue.', placeholder: 'lin_api_...', connected: false, detail: '' },
        ],
        mcpServers: [
          { name: 'filesystem-local', transport: 'stdio', endpoint: 'npx @modelcontextprotocol/server-filesystem .', scope: 'read_only', enabled: true },
          { name: 'github-mcp', transport: 'stdio', endpoint: 'npx @modelcontextprotocol/server-github', scope: 'issues, pr', enabled: true },
          { name: 'postgres-prod', transport: 'sse', endpoint: 'http://localhost:3100/sse', scope: 'blocked', enabled: false },
        ],
        terminal: [
          { cmd: 'git status -s', out: 'M  kinetic_sdk/agent/loop_steps.py\nM  kinetic_sdk/agent/test_gate.py' },
          { cmd: 'pytest -q tests/test_loop_steps.py', out: '28 passed in 0.42s' },
        ],
        sessions: [
          {
            id: 's_adr10',
            title: 'ADR-0010 loop parity',
            updatedAt: 'vừa xong',
            tokens: 4280,
            cost: 0.0184,
            iterations: 3,
            maxIterations: 20,
            gateStatus: 'PASS',
            plan: [
              { label: 'Đọc loop_steps.py', status: 'done' },
              { label: 'Kiểm tra parity sync/async', status: 'done' },
              { label: 'Chạy TestGateVerifier', status: 'done' },
            ],
            diffs: [
              {
                file: 'kinetic_sdk/agent/loop_steps.py',
                add: 8,
                del: 2,
                lines: [
                  '@@ -118,6 +118,12 @@ def accept_final_answer(',
                  '     if agent.answer_verifier is not None:',
                  '-        accepted, feedback = agent.answer_verifier.verify(answer)',
                  '+        accepted, feedback = yield ("verify", answer)',
                  '         if not accepted:',
                  '             yield ("verification_failed",)',
                  '+            if verification_retries_left <= 0:',
                  '+                yield ("raise_not_verified", answer, feedback)',
                  '+                return FinalAnswerOutcome(FAIL, feedback=feedback)',
                  '             verification_retries_left -= 1',
                ],
              },
            ],
            events: [
              { ts: '21:01:02', type: 'agent.start', payload: { mode: 'build', model: 'gpt-4o' } },
              { ts: '21:01:03', type: 'thought.end', payload: { duration_ms: 820 } },
              { ts: '21:01:04', type: 'tool.call', payload: { tool: 'read_file', path: 'kinetic_sdk/agent/loop_steps.py' } },
              { ts: '21:01:05', type: 'verification.passed', payload: { gate: 'TestGateVerifier' } },
              { ts: '21:01:06', type: 'agent.done', payload: { tokens: 4280 } },
            ],
            items: [
              {
                id: 'i1',
                kind: 'user',
                mode: 'build',
                files: ['kinetic_sdk/agent/loop_steps.py'],
                text: 'Kiểm tra nhanh `loop_steps.py` và chạy `TestGateVerifier` xem slice 1 của ADR-0010 đã pass parity chưa.',
              },
              {
                id: 'i_th',
                kind: 'thought',
                duration: '0.8s',
                open: false,
                text: 'Cần xác minh loop_steps.py không phụ thuộc asyncio/threading, rồi kiểm tra parity event giữa Agent và AsyncAgent bằng TestGateVerifier.',
              },
              {
                id: 'i2',
                kind: 'tool',
                verb: 'Read',
                target: 'kinetic_sdk/agent/loop_steps.py',
                status: 'done',
                ms: 18,
                input: { path: 'kinetic_sdk/agent/loop_steps.py', lines: '1-150' },
                output: 'def accept_final_answer(...) -> Generator[Effect, Any, FinalAnswerOutcome]',
                open: false,
              },
              {
                id: 'i3',
                kind: 'tool',
                verb: 'Patch',
                target: 'kinetic_sdk/agent/loop_steps.py',
                status: 'done',
                ms: 26,
                add: 8,
                del: 2,
                diff: [
                  '@@ -118,6 +118,12 @@',
                  '-        accepted, feedback = agent.answer_verifier.verify(answer)',
                  '+        accepted, feedback = yield ("verify", answer)',
                  '+            if verification_retries_left <= 0:',
                  '+                yield ("raise_not_verified", answer, feedback)',
                ],
                open: true,
              },
              {
                id: 'i4',
                kind: 'testgate',
                attempt: '1/2',
                status: 'pass',
                open: false,
                commands: [
                  { cmd: 'pytest -q tests/test_loop_steps.py tests/test_agent_async_parity.py', exit: 0, tail: '28 passed in 0.42s' },
                  { cmd: 'ruff check kinetic_sdk/agent/loop_steps.py', exit: 0, tail: 'All checks passed!' },
                ],
              },
              {
                id: 'i5',
                kind: 'assistant',
                text: 'Slice 1 của **ADR-0010** (`accept_final_answer`) đã hoạt động đúng chuẩn Sans-I/O effect generator và pass parity.\n\nXem diff đầy đủ ở tab **Diff** bên phải, duyệt code ở tab **Files**, hoặc gõ lệnh trực tiếp trong tab **Terminal**. Bạn cũng có thể gõ `/` để test luồng `/fix`, `/delegate`, `/audit` hoặc bấm **⌘K**.',
              },
            ],
          },
          {
            id: 's_blank',
            title: 'Phiên mới (Starter)',
            updatedAt: '5 phút trước',
            tokens: 0,
            cost: 0,
            iterations: 0,
            maxIterations: 20,
            gateStatus: 'IDLE',
            plan: [],
            diffs: [],
            events: [],
            items: [],
          },
        ],
      };

      const cur = () => state.sessions.find((s) => s.id === state.activeSessionId) || state.sessions[0];



  // --- src/timeline.js ---
// Rail, header, plan strip, timeline & task renderers
      // -------------------- Render --------------------
      function renderAll() {
        renderRail();
        renderHeader();
        renderPlanStrip();
        renderTimeline();
        renderAttachedBar();
        renderComposerControls();
        renderWorkspacePanel();
        if (window.lucide) window.lucide.createIcons();
      }

      function renderRail() {
        $('branch-name').textContent = state.branch;
        const s = cur();
        const totalAdd = s.diffs.reduce((a, d) => a + d.add, 0);
        const totalDel = s.diffs.reduce((a, d) => a + d.del, 0);
        $('rail-diff-stat').innerHTML = `<span class="text-emerald-400">+${totalAdd}</span> <span class="text-rose-400">-${totalDel}</span>`;

        const q = state.search.trim().toLowerCase();
        const filtered = q ? state.sessions.filter((x) => x.title.toLowerCase().includes(q)) : state.sessions;
        $('session-count').textContent = String(filtered.length);
        $('session-list').innerHTML = filtered.length
          ? filtered
              .map((sess) => {
                const active = sess.id === state.activeSessionId;
                return `<div data-sid="${sess.id}" class="session-row group flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 cursor-pointer transition ${
                  active ? 'bg-hover text-ink' : 'text-inkMuted hover:bg-hover/60 hover:text-ink'
                }">
                  <div class="min-w-0 flex-1">
                    <div class="truncate text-xs">${esc(sess.title)}</div>
                    <div class="mt-0.5 text-[10px] text-inkFaint">${esc(sess.updatedAt)} · ${sess.tokens.toLocaleString()} tok</div>
                  </div>
                  ${
                    state.sessions.length > 1
                      ? `<button type="button" data-del-sid="${sess.id}" class="del-sid-btn opacity-0 group-hover:opacity-100 rounded p-1 text-inkFaint hover:text-rose-400 transition" title="Xóa">
                          <i data-lucide="x" class="h-3 w-3"></i>
                        </button>`
                      : ''
                  }
                </div>`;
              })
              .join('')
          : '<div class="px-2.5 py-3 text-[11px] text-inkFaint">Không tìm thấy session.</div>';
      }

      function renderHeader() {
        const s = cur();
        $('session-title').textContent = s.title;
        const cachedPart = s.cacheReadTokens ? ` (${s.cacheReadTokens.toLocaleString()} cached)` : '';
        $('top-usage').textContent = `${s.tokens.toLocaleString()} tok${cachedPart} · $${s.cost.toFixed(4)}`;

        const live = $('live-status');
        if (state.pendingApproval) {
          live.classList.remove('hidden'); live.classList.add('inline-flex');
          $('live-status-text').textContent = 'chờ xác nhận';
        } else if (state.running) {
          live.classList.remove('hidden'); live.classList.add('inline-flex');
          $('live-status-text').textContent = 'đang chạy';
        } else {
          live.classList.add('hidden'); live.classList.remove('inline-flex');
        }

        const gd = $('top-gate-dot');
        const gt = $('top-gate-text');
        if (s.gateStatus === 'PASS') {
          gd.className = 'h-1.5 w-1.5 rounded-full bg-emerald-400';
          gt.textContent = 'gate pass';
        } else if (s.gateStatus === 'RUNNING') {
          gd.className = 'h-1.5 w-1.5 rounded-full bg-amber-400 pulse-dot';
          gt.textContent = 'gate running';
        } else {
          gd.className = 'h-1.5 w-1.5 rounded-full bg-neutral-600';
          gt.textContent = 'gate idle';
        }
      }

      function renderPlanStrip() {
        const s = cur();
        const strip = $('plan-strip');
        if (!s.plan || !s.plan.length) {
          strip.classList.add('hidden');
          return;
        }
        strip.classList.remove('hidden');
        const done = s.plan.filter((p) => p.status === 'done').length;
        const activeStep = s.plan.find((p) => p.status === 'active');
        $('plan-summary').textContent = activeStep
          ? `Đang làm (${done}/${s.plan.length}): ${activeStep.label}`
          : `Kế hoạch: ${done}/${s.plan.length} hoàn tất`;
        $('plan-dots').innerHTML = s.plan
          .map(
            (p) => `<span title="${esc(p.label)}" class="h-1.5 w-5 rounded-full ${
              p.status === 'done' ? 'bg-emerald-400' : p.status === 'active' ? 'bg-amber-400 pulse-dot' : 'bg-lineStrong'
            }"></span>`
          )
          .join('');
      }

      function renderTimeline() {
        const s = cur();
        const root = $('timeline');
        if (!s.items.length) {
          root.innerHTML = `
            <div class="my-auto flex flex-col items-center justify-center gap-6 py-8 text-center">
              <div class="flex flex-col items-center gap-3">
                <div class="flex h-11 w-11 items-center justify-center rounded-2xl border border-lineStrong bg-panel text-lg font-bold tracking-tight text-ink shadow-sm">
                  g
                </div>
                <div class="inline-flex items-center gap-1.5 rounded-full border border-line bg-panel px-2.5 py-0.5 font-mono text-[10px] text-inkMuted">
                  <span class="h-1.5 w-1.5 rounded-full ${state.backendConnected ? (state.backendMode === 'live' ? 'bg-emerald-400' : 'bg-amber-400') : 'bg-neutral-500'}"></span>
                  <span>${esc(state.project)} · ${esc(state.branch)} · ${state.backendConnected ? (state.backendMode === 'live' ? 'LLM sẵn sàng' : 'Demo Mode (chưa có API Key)') : 'offline preview'}</span>
                </div>
                <div class="space-y-1">
                  <h1 class="text-xl font-semibold tracking-tight text-ink sm:text-2xl">Giao việc cho ${esc(state.project)}</h1>
                  <p class="max-w-xs text-xs leading-relaxed text-inkMuted sm:max-w-sm">Code, vá diff, chạy kiểm thử và điều phối subagent ngay trong một khung làm việc.</p>
                </div>
              </div>

              <div class="grid w-full max-w-md grid-cols-1 gap-2 text-left sm:grid-cols-2">
                <button type="button" data-cmd="fix" class="empty-chip group flex items-start gap-3 rounded-xl border border-line bg-panel p-3 transition hover:border-lineStrong hover:bg-elevated active:scale-[0.99]">
                  <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-line bg-elevated text-inkMuted group-hover:text-ink">
                    <i data-lucide="wrench" class="h-3.5 w-3.5"></i>
                  </span>
                  <div class="min-w-0">
                    <div class="text-xs font-medium text-ink">Sửa bug &amp; Diff</div>
                    <div class="mt-0.5 text-[11px] text-inkFaint truncate">Vá code + chạy TestGate</div>
                  </div>
                </button>
                <button type="button" data-cmd="delegate" class="empty-chip group flex items-start gap-3 rounded-xl border border-line bg-panel p-3 transition hover:border-lineStrong hover:bg-elevated active:scale-[0.99]">
                  <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-line bg-elevated text-inkMuted group-hover:text-ink">
                    <i data-lucide="git-branch" class="h-3.5 w-3.5"></i>
                  </span>
                  <div class="min-w-0">
                    <div class="text-xs font-medium text-ink">Subagent song song</div>
                    <div class="mt-0.5 text-[11px] text-inkFaint truncate">Chia task cho nhiều agent</div>
                  </div>
                </button>
                <button type="button" data-cmd="audit" class="empty-chip group flex items-start gap-3 rounded-xl border border-line bg-panel p-3 transition hover:border-lineStrong hover:bg-elevated active:scale-[0.99]">
                  <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-line bg-elevated text-inkMuted group-hover:text-ink">
                    <i data-lucide="shield-check" class="h-3.5 w-3.5"></i>
                  </span>
                  <div class="min-w-0">
                    <div class="text-xs font-medium text-ink">Audit bảo mật</div>
                    <div class="mt-0.5 text-[11px] text-inkFaint truncate">Quét quyền MCP &amp; policy</div>
                  </div>
                </button>
                <button type="button" data-cmd="plan" class="empty-chip group flex items-start gap-3 rounded-xl border border-line bg-panel p-3 transition hover:border-lineStrong hover:bg-elevated active:scale-[0.99]">
                  <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-line bg-elevated text-inkMuted group-hover:text-ink">
                    <i data-lucide="list-checks" class="h-3.5 w-3.5"></i>
                  </span>
                  <div class="min-w-0">
                    <div class="text-xs font-medium text-ink">Lên kế hoạch</div>
                    <div class="mt-0.5 text-[11px] text-inkFaint truncate">Chia bước trước khi sửa</div>
                  </div>
                </button>
              </div>

              <div class="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 font-mono text-[10px] text-inkFaint">
                <span><kbd class="rounded border border-line bg-panel px-1 py-0.5 text-inkMuted">@</kbd> gắn file</span>
                <span><kbd class="rounded border border-line bg-panel px-1 py-0.5 text-inkMuted">/</kbd> lệnh nhanh</span>
                <span><kbd class="rounded border border-line bg-panel px-1 py-0.5 text-inkMuted">⌘K</kbd> bảng lệnh</span>
              </div>
            </div>`;
          if (window.lucide) window.lucide.createIcons({ root });
          return;
        }
        root.innerHTML = s.items.map(renderItem).join('');
        $('scroll-area').scrollTop = $('scroll-area').scrollHeight;
      }

      function renderItem(it) {
        if (it.kind === 'user') {
          const pills = (it.files || [])
            .map((f) => `<span class="rounded bg-panel border border-line px-1.5 py-0.5 font-mono text-[10px] text-inkMuted">@${esc(f.split('/').pop())}</span>`)
            .join('');
          const cpActions = it.checkpointId
            ? `<div class="ml-auto flex items-center gap-1 opacity-75 group-hover:opacity-100 transition">
                <button type="button" data-rewind-cp="${esc(it.checkpointId)}" class="rewind-cp-btn rounded border border-line bg-panel px-1.5 py-0.5 font-mono text-[10px] text-inkMuted hover:border-amber-500/40 hover:text-amber-300 transition" title="Quay lại chat & file trước lượt này">↺ Rewind</button>
                <button type="button" data-fork-cp="${esc(it.checkpointId)}" class="fork-cp-btn rounded border border-line bg-panel px-1.5 py-0.5 font-mono text-[10px] text-inkMuted hover:border-sky-500/40 hover:text-sky-300 transition" title="Tạo nhánh hội thoại mới từ trước lượt này">⑂ Fork</button>
              </div>`
            : '';
          return `<div class="group rounded-xl border border-line bg-elevated px-4 py-3 space-y-1.5">
            ${(it.mode || pills || cpActions) ? `<div class="flex flex-wrap items-center gap-1.5">
              ${it.mode ? `<span class="rounded bg-hover px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-inkMuted">${esc(it.mode)}</span>` : ''}
              ${pills}
              ${cpActions}
            </div>` : ''}
            <div class="text-[14px] leading-relaxed text-ink">${renderMarkdown(it.text)}</div>
          </div>`;
        }

        if (it.kind === 'thought') {
          return `<div class="my-[-6px]">
            <button type="button" data-toggle="${it.id}" data-open="${it.open ? 'true' : 'false'}" class="row-trigger flex h-7 items-center gap-2 rounded-md px-1.5 text-left text-xs text-inkFaint hover:text-inkMuted transition">
              <i data-lucide="sparkles" class="h-3 w-3 shrink-0"></i>
              <span>Thought for ${esc(it.duration)}</span>
              <i data-lucide="${it.open ? 'chevron-down' : 'chevron-right'}" class="row-chevron h-3 w-3"></i>
            </button>
            ${it.open ? `<div class="mt-1 ml-3 border-l border-line pl-3 text-xs italic leading-relaxed text-inkMuted">${esc(it.text)}</div>` : ''}
          </div>`;
        }

        if (it.kind === 'tool') {
          const dot =
            it.status === 'running'
              ? '<span class="h-1.5 w-1.5 rounded-full bg-amber-400 pulse-dot shrink-0"></span>'
              : it.status === 'denied'
              ? '<span class="h-1.5 w-1.5 rounded-full bg-rose-400 shrink-0"></span>'
              : '<span class="h-1.5 w-1.5 rounded-full bg-neutral-500 shrink-0"></span>';
          const diffBadge = (it.add || it.del)
            ? `<span class="font-mono text-[10.5px]"><span class="text-emerald-400">+${it.add || 0}</span> <span class="text-rose-400">-${it.del || 0}</span></span>`
            : `<span class="font-mono text-[10.5px] text-inkFaint">${it.status === 'running' ? '...' : `${it.ms || 20}ms`}</span>`;
          const diags = Array.isArray(it.diagnostics) ? it.diagnostics : [];
          const errCount = diags.filter((d) => String(d.severity || '').toLowerCase() === 'error').length;
          const warnCount = diags.length - errCount;
          const diagBadge = diags.length
            ? `<span class="rounded border ${errCount ? 'border-rose-500/40 bg-rose-500/15 text-rose-300' : 'border-amber-500/40 bg-amber-500/15 text-amber-300'} px-1.5 py-0.5 font-mono text-[9.5px]">${errCount ? `${errCount} err` : `${warnCount} warn`}</span>`
            : '';
          const diagBlock = diags.length
            ? `<div class="mt-1.5 rounded-lg border border-amber-500/30 bg-amber-500/5 p-2 font-mono text-[11px] space-y-1">
                <div class="text-[10px] uppercase tracking-wider text-amber-300">Auto-Diagnostics (${diags.length})</div>
                ${diags
                  .map((d) => {
                    const isErr = String(d.severity || '').toLowerCase() === 'error';
                    const loc = d.line ? `L${d.line}${d.col ? `:${d.col}` : ''}` : '';
                    return `<div class="${isErr ? 'text-rose-300' : 'text-amber-200'} break-words">[${esc(d.source || 'lint')}${d.code ? ` ${esc(d.code)}` : ''}] ${esc(loc)} ${esc(d.message || '')}</div>`;
                  })
                  .join('')}
              </div>`
            : '';

          return `<div class="my-[-6px]">
            <button type="button" data-toggle="${it.id}" data-open="${it.open ? 'true' : 'false'}" class="row-trigger flex h-8 w-full items-center justify-between gap-2 rounded-md px-1.5 text-left hover:bg-white/[0.03] transition">
              <div class="flex items-center gap-2 min-w-0">
                ${dot}
                <span class="text-xs font-medium text-neutral-300 shrink-0">${esc(it.verb)}</span>
                <span class="truncate font-mono text-xs text-inkMuted">${esc(it.target)}</span>
              </div>
              <div class="flex items-center gap-2 shrink-0">
                ${diagBadge}
                ${diffBadge}
                <i data-lucide="${it.open ? 'chevron-down' : 'chevron-right'}" class="row-chevron h-3.5 w-3.5 text-inkFaint"></i>
              </div>
            </button>
            ${
              it.open
                ? it.diff
                  ? `<div class="mt-1 mb-1.5 ml-3 space-y-1.5">
                      <div class="overflow-hidden rounded-lg border border-line bg-rail">${renderDiffLines(it.diff)}</div>
                      ${diagBlock}
                    </div>`
                  : `<div class="mt-1 mb-1.5 ml-3 border-l border-line pl-3 space-y-1.5 font-mono text-[11px]">
                      <pre class="rounded-lg bg-rail border border-line p-2 text-inkMuted">${esc(JSON.stringify(it.input, null, 2))}</pre>
                      ${it.output ? `<pre class="rounded-lg bg-rail border border-line p-2 text-neutral-300">${esc(it.output)}</pre>` : ''}
                      ${diagBlock}
                    </div>`
                : ''
            }
          </div>`;
        }

        if (it.kind === 'testgate') {
          const isRunning = it.status === 'running';
          const ok = it.status === 'pass';
          const badgeCls = isRunning ? 'text-amber-300' : ok ? 'text-emerald-400' : 'text-rose-400';
          const badgeTxt = isRunning ? 'running...' : ok ? 'passed' : 'failed';
          const leadIcon = isRunning
            ? '<span class="h-2.5 w-2.5 rounded-full bg-amber-400 pulse-dot shrink-0"></span>'
            : `<i data-lucide="${ok ? 'check' : 'alert-circle'}" class="h-3.5 w-3.5 ${ok ? 'text-emerald-400' : 'text-rose-400'} shrink-0"></i>`;
          return `<div class="my-[-6px]">
            <button type="button" data-toggle="${it.id}" data-open="${it.open ? 'true' : 'false'}" class="row-trigger flex h-8 w-full items-center justify-between gap-2 rounded-md px-1.5 text-left hover:bg-white/[0.03] transition">
              <div class="flex items-center gap-2 min-w-0">
                ${leadIcon}
                <span class="text-xs font-medium text-neutral-300">TestGate</span>
                <span class="truncate font-mono text-xs text-inkMuted">${esc((it.commands || []).map((c) => String(c.cmd || '').split(' ')[0]).join(', '))}</span>
              </div>
              <div class="flex items-center gap-2 shrink-0">
                <span class="font-mono text-[10.5px] ${badgeCls}">${badgeTxt} · ${esc(it.attempt)}</span>
                <i data-lucide="${it.open ? 'chevron-down' : 'chevron-right'}" class="row-chevron h-3.5 w-3.5 text-inkFaint"></i>
              </div>
            </button>
            ${
              it.open
                ? `<div class="mt-1 mb-1.5 ml-3 border-l border-line pl-3 space-y-1 font-mono text-[11px]">
                    ${(it.commands || [])
                      .map((c) => {
                        const cs = c.status || (c.exit === 0 ? 'pass' : c.exit === null || c.exit === undefined ? 'pending' : 'fail');
                        const rightTxt = cs === 'running' ? 'running...' : cs === 'pending' ? 'pending' : `exit ${c.exit}`;
                        const rightCls = cs === 'pass' ? 'text-emerald-400' : cs === 'running' ? 'text-amber-300' : cs === 'pending' ? 'text-inkFaint' : 'text-rose-400';
                        return `<div class="rounded-lg bg-rail border border-line px-2.5 py-1.5">
                          <div class="flex justify-between gap-2"><span class="text-neutral-300">$ ${esc(c.cmd)}</span><span class="${rightCls}">${rightTxt}</span></div>
                          ${c.tail ? `<div class="text-inkFaint mt-0.5 whitespace-pre-wrap">${esc(c.tail)}</div>` : ''}
                        </div>`;
                      })
                      .join('')}
                  </div>`
                : ''
            }
          </div>`;
        }

        if (it.kind === 'subagent') {
          const isRunning = it.status === 'running';
          const isBad = ['error', 'timed_out', 'cancelled', 'budget_exceeded', 'repetition_limit'].includes(String(it.status || ''));
          const dot = isRunning
            ? '<span class="h-1.5 w-1.5 rounded-full bg-amber-400 pulse-dot shrink-0"></span>'
            : isBad
            ? '<span class="h-1.5 w-1.5 rounded-full bg-rose-400 shrink-0"></span>'
            : '<span class="h-1.5 w-1.5 rounded-full bg-emerald-400 shrink-0"></span>';
          const isOpen = it.open !== false;
          const metaParts = [];
          if (it.ms) metaParts.push(`${it.ms}ms`);
          if (it.tokens) metaParts.push(`${Number(it.tokens).toLocaleString()} tok`);
          if (it.cost) metaParts.push(`$${Number(it.cost).toFixed(4)}`);
          return `<div class="rounded-xl border border-line bg-elevated/70 px-3 py-2 space-y-1.5">
            <button type="button" data-toggle="${esc(it.id)}" data-open="${isOpen ? 'true' : 'false'}" class="row-trigger flex w-full items-center justify-between gap-2 text-left text-xs">
              <div class="flex items-center gap-2 min-w-0">
                ${dot}
                <span class="font-mono font-semibold text-neutral-100 shrink-0">@${esc(it.name)}</span>
                ${it.model ? `<span class="rounded border border-line bg-panel px-1.5 py-0.5 font-mono text-[9.5px] text-inkMuted shrink-0">${esc(it.model)}</span>` : ''}
                ${it.resumed ? '<span class="rounded border border-sky-500/40 bg-sky-500/10 px-1.5 py-0.5 font-mono text-[9.5px] text-sky-300 shrink-0">resumed</span>' : ''}
                <span class="text-inkMuted truncate">${esc(it.task || '')}</span>
              </div>
              <div class="flex items-center gap-2 shrink-0 font-mono text-[10px]">
                ${metaParts.length ? `<span class="text-inkFaint hidden sm:inline">${esc(metaParts.join(' · '))}</span>` : ''}
                <span class="${isRunning ? 'text-amber-300' : isBad ? 'text-rose-300' : 'text-emerald-300'}">${esc(it.status || 'running')}</span>
                <i data-lucide="${isOpen ? 'chevron-down' : 'chevron-right'}" class="row-chevron h-3.5 w-3.5 text-inkFaint"></i>
              </div>
            </button>
            ${
              isOpen
                ? `<div class="ml-1.5 border-l border-lineStrong pl-3 space-y-1 text-[11.5px] font-mono text-inkMuted">
                    ${Array.isArray(it.tools) && it.tools.length ? `<div class="text-[10px] text-inkFaint">tools: ${esc(it.tools.join(', '))}</div>` : ''}
                    ${(it.steps || []).map((st) => `<div class="truncate">${esc(st)}</div>`).join('')}
                  </div>`
                : ''
            }
          </div>`;
        }

        if (it.kind === 'approval') {
          const d = it.decision;
          const risk = String(it.riskLevel || '').toLowerCase();
          const riskBadge = risk === 'high'
            ? '<span class="rounded border border-rose-500/40 bg-rose-500/15 px-1.5 py-0.5 font-mono text-[9.5px] font-semibold text-rose-300">HIGH RISK</span>'
            : risk === 'medium'
            ? '<span class="rounded border border-amber-500/40 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[9.5px] text-amber-300">MEDIUM</span>'
            : '';
          return `<div class="rounded-xl border border-lineStrong border-l-2 ${
            d === 'approved' ? 'border-l-emerald-400' : d === 'denied' ? 'border-l-rose-400' : risk === 'high' ? 'border-l-rose-500' : 'border-l-amber-400'
          } bg-elevated px-4 py-3 space-y-2">
            <div class="flex items-center justify-between gap-2 text-xs">
              <div class="flex flex-wrap items-center gap-2 min-w-0">
                <span class="font-medium text-ink">${d === 'approved' ? 'Đã cho phép chạy lệnh' : d === 'denied' ? 'Đã từ chối lệnh' : 'Xác nhận chạy lệnh?'}</span>
                ${riskBadge}
              </div>
              <span class="font-mono text-[11px] text-inkFaint shrink-0">${esc(it.tool)}</span>
            </div>
            ${it.riskReason && !d ? `<div class="text-[11px] text-inkMuted">${esc(it.riskReason)}</div>` : ''}
            <pre class="rounded-lg bg-rail border border-line px-3 py-2 font-mono text-xs text-neutral-200 overflow-x-auto">$ ${esc(it.command)}</pre>
            ${
              !d
                ? `<div class="flex items-center gap-2">
                    <button type="button" data-approve="${it.id}" class="approve-btn rounded-lg bg-ink px-3 py-1 text-xs font-medium text-canvas hover:bg-neutral-300 transition">Allow</button>
                    <button type="button" data-deny="${it.id}" class="deny-btn rounded-lg border border-lineStrong px-3 py-1 text-xs font-medium text-inkMuted hover:bg-hover hover:text-ink transition">Deny</button>
                  </div>`
                : ''
            }
          </div>`;
        }

        if (it.kind === 'plan_card') {
          const steps = Array.isArray(it.steps) ? it.steps : [];
          const isDraft = (it.status || 'draft') === 'draft';
          const isExec = it.status === 'executing';
          const isDone = it.status === 'completed';
          const badge = isDone
            ? '<span class="rounded border border-emerald-500/40 bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">completed</span>'
            : isExec
            ? '<span class="rounded border border-amber-500/40 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] text-amber-300">executing...</span>'
            : '<span class="rounded border border-sky-500/40 bg-sky-500/15 px-1.5 py-0.5 font-mono text-[10px] text-sky-300">editable plan</span>';
          return `<div data-plan-card="${esc(it.id)}" class="rounded-xl border border-lineStrong bg-elevated px-4 py-3 space-y-2.5">
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-2 min-w-0">
                <span class="text-xs font-semibold text-ink truncate">Kế hoạch thực thi</span>
                ${badge}
              </div>
              <span class="font-mono text-[10.5px] text-inkFaint shrink-0">${steps.filter((st) => st.checked !== false).length}/${steps.length} bước</span>
            </div>
            <div class="space-y-1.5">
              ${steps
                .map(
                  (st, idx) => `<div class="flex items-center gap-2 rounded-lg border border-line bg-panel px-2.5 py-1.5">
                    <input type="checkbox" data-plan-chk="${esc(it.id)}" data-step-idx="${idx}" ${st.checked !== false ? 'checked' : ''} ${!isDraft ? 'disabled' : ''} class="plan-step-chk h-3.5 w-3.5 shrink-0 accent-white cursor-pointer" />
                    <input type="text" data-plan-input="${esc(it.id)}" data-step-idx="${idx}" value="${esc(st.label || '')}" ${!isDraft ? 'readonly' : ''} class="plan-step-input min-w-0 flex-1 bg-transparent text-xs ${st.checked === false ? 'line-through text-inkFaint' : 'text-ink'} focus:outline-none" />
                    ${isDraft ? `<button type="button" data-plan-del="${esc(it.id)}" data-step-idx="${idx}" class="plan-step-del text-inkFaint hover:text-rose-400 text-xs px-1" title="Xóa bước">×</button>` : ''}
                  </div>`
                )
                .join('')}
            </div>
            ${
              isDraft
                ? `<div class="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <button type="button" data-plan-add="${esc(it.id)}" class="plan-step-add rounded-lg border border-lineStrong px-2.5 py-1 text-[11px] text-inkMuted hover:bg-hover hover:text-ink transition">+ Thêm bước</button>
                    <button type="button" data-plan-exec="${esc(it.id)}" class="plan-execute-btn rounded-lg bg-ink px-3 py-1 text-xs font-semibold text-canvas hover:bg-neutral-300 transition">Execute Plan →</button>
                  </div>`
                : ''
            }
          </div>`;
        }

        if (it.kind === 'assistant') {
          return `<div data-assistant-id="${esc(it.id)}" class="px-1 text-[14.5px] leading-7 text-neutral-200 ${it.streaming ? 'typing-cursor' : ''}">${renderMarkdown(it.text)}</div>`;
        }

        if (it.kind === 'system') {
          return `<div class="text-center text-[11px] text-inkFaint">${esc(it.text)}</div>`;
        }
        return '';
      }

      function renderAttachedBar() {
        const bar = $('attached-files-bar');
        if (!state.attachedFiles.length && !state.uploadedFiles.length) {
          bar.classList.add('hidden');
          bar.classList.remove('flex');
          return;
        }
        bar.classList.remove('hidden');
        bar.classList.add('flex');
        const repoPills = state.attachedFiles.map(
          (f) => `<span class="inline-flex items-center gap-1 rounded-md border border-lineStrong bg-panel px-2 py-0.5 font-mono text-[10.5px] text-neutral-300">
              @${esc(f.split('/').pop())}
              <button type="button" data-unattach="${esc(f)}" class="unattach-btn text-inkFaint hover:text-ink">×</button>
            </span>`
        );
        const uploadPills = state.uploadedFiles.map(
          (u) => `<span class="inline-flex items-center gap-1 rounded-md border ${u.isImage ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200' : 'border-lineStrong bg-panel text-neutral-200'} px-2 py-0.5 font-mono text-[10.5px]">
              ${u.isImage ? 'img:' : 'file:'}${esc(u.filename || u.label)}
              <button type="button" data-unupload="${esc(u.uploadId)}" class="unupload-btn text-inkFaint hover:text-ink">×</button>
            </span>`
        );
        bar.innerHTML = [...repoPills, ...uploadPills].join('');
      }

      function renderComposerControls() {
        const modeMap = { build: 'Build', plan: 'Plan', review: 'Review' };
        if ($('mode-label')) $('mode-label').textContent = modeMap[state.mode] || state.mode;
        if ($('model-label')) $('model-label').textContent = state.model;
        $('policy-dot').className = state.policy === 'ask' ? 'h-1.5 w-1.5 rounded-full bg-amber-400' : 'h-1.5 w-1.5 rounded-full bg-emerald-400';
        $('policy-text').textContent = state.policy === 'ask' ? 'Ask shell' : 'Auto-allow';
        const stop = $('stop-btn');
        const send = $('send-btn');
        if (state.running) {
          stop.classList.remove('hidden'); stop.classList.add('inline-flex');
          send.disabled = true;
        } else {
          stop.classList.add('hidden'); stop.classList.remove('inline-flex');
          send.disabled = false;
        }
      }

      function renderTasksPane() {
        const s = cur();
        if (!Array.isArray(s.plan)) s.plan = [];
        const total = s.plan.length;
        const done = s.plan.filter((p) => p.status === 'done').length;
        if ($('tab-tasks-count')) $('tab-tasks-count').textContent = String(total);
        if ($('tasks-progress-text')) $('tasks-progress-text').textContent = `${done}/${total} hoàn tất`;
        if ($('tasks-progress-bar')) $('tasks-progress-bar').style.width = total ? `${Math.round((done / total) * 100)}%` : '0%';
        const root = $('tasks-list');
        if (!root) return;
        if (!total) {
          root.innerHTML = `<div class="rounded-xl border border-dashed border-line p-5 text-center text-xs text-inkFaint">Chưa có task nào cho phiên này.<br><span class="text-[11px]">Thêm bước ở ô trên hoặc chạy /plan trong chat.</span></div>`;
          return;
        }
        root.innerHTML = s.plan.map((p, i) => {
          const isDone = p.status === 'done';
          const isAct = p.status === 'active';
          const icon = isDone
            ? '<span class="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-400"><svg class="h-2.5 w-2.5" fill="none" stroke="currentColor" stroke-width="2.6" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/></svg></span>'
            : isAct
            ? '<span class="flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-amber-400/70 bg-amber-400/10"><span class="h-1.5 w-1.5 rounded-full bg-amber-400"></span></span>'
            : '<span class="flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-lineStrong"></span>';
          const badge = isDone ? 'done' : isAct ? 'doing' : 'todo';
          return `<div class="group flex items-start gap-2.5 rounded-xl border border-line bg-panel px-3 py-2.5 transition hover:border-lineStrong">
            <button type="button" data-cycle-task="${i}" class="task-cycle mt-0.5 shrink-0" title="Đổi trạng thái (todo → doing → done)">${icon}</button>
            <div class="min-w-0 flex-1">
              <div class="text-xs leading-snug ${isDone ? 'line-through text-inkFaint' : 'text-ink'}">${esc(p.label)}</div>
              <div class="mt-1 flex items-center gap-2 font-mono text-[10px]">
                <span class="${isDone ? 'text-emerald-400' : isAct ? 'text-amber-400' : 'text-inkFaint'}">${badge}</span>
                ${!isDone ? `<button type="button" data-run-task="${i}" class="task-run text-inkMuted hover:text-ink transition">Giao Gow →</button>` : ''}
              </div>
            </div>
            <button type="button" data-del-task="${i}" class="task-del shrink-0 rounded p-0.5 text-inkFaint hover:text-rose-400" title="Xóa task">×</button>
          </div>`;
        }).join('');
      }



  // --- src/workspace.js ---
// Workspace panel, ANSI/PTY WebSocket controller, Git & live helpers
      function renderWorkspacePanel() {
        const s = cur();
        $('tab-diff-count').textContent = String(s.diffs.length);
        renderTasksPane();
        $('files-root-label').textContent = `${state.project} /`;

        // Diffs + Worktree banner + Git Branch/Push bar + Quick Commit bar
        const branchOptions = (state.gitBranches && state.gitBranches.length ? state.gitBranches : [state.branch || 'main'])
          .map((b) => `<option value="${esc(b)}" class="bg-elevated text-ink"${b === state.branch ? ' selected' : ''}>${esc(b)}</option>`)
          .join('');
        const gitBar = `<div class="flex flex-wrap items-center justify-between gap-1.5 rounded-xl border border-line bg-panel p-2 text-[11px]">
            <div class="flex items-center gap-1.5 min-w-0">
              <span class="font-mono text-inkFaint shrink-0">branch:</span>
              <select id="git-branch-select" class="max-w-[140px] rounded border border-lineStrong bg-elevated px-2 py-0.5 font-mono text-[11px] text-ink focus:outline-none">${branchOptions}</select>
              <button type="button" id="git-new-branch-btn" class="rounded border border-line bg-elevated px-2 py-0.5 text-[10.5px] text-inkMuted hover:text-ink transition">+ Branch</button>
            </div>
            <div class="flex items-center gap-1.5 shrink-0">
              <button type="button" id="diff-view-toggle" class="rounded border border-line bg-elevated px-2 py-0.5 text-[10.5px] text-inkMuted hover:text-ink transition" title="Chuyển chế độ xem Diff Unified / Side-by-Side">${state.diffSplitMode ? 'Unified' : 'Split'}</button>
              <button type="button" id="git-pr-btn" class="rounded border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-0.5 text-[10.5px] text-emerald-200 hover:bg-emerald-500/20 transition">Create PR</button>
              <button type="button" id="git-push-btn" class="rounded border border-sky-500/40 bg-sky-500/10 px-2.5 py-0.5 text-[10.5px] text-sky-200 hover:bg-sky-500/20 transition">Push</button>
            </div>
          </div>`;
        const prPanel = state.prDraftOpen
          ? `<div class="rounded-xl border border-emerald-500/30 bg-panel p-3 space-y-2 text-xs">
              <div class="flex items-center justify-between gap-2">
                <span class="font-medium text-emerald-200">Tạo Pull Request (${esc(state.prDraft?.branch || state.branch)} → ${esc(state.prDraft?.baseBranch || 'main')})</span>
                <button type="button" id="git-pr-cancel" class="text-[11px] text-inkFaint hover:text-ink">Đóng</button>
              </div>
              <input id="git-pr-title" type="text" value="${esc(state.prDraft?.title || '')}" placeholder="PR title..." class="w-full rounded-md border border-lineStrong bg-elevated px-2.5 py-1 text-xs text-ink focus:outline-none" />
              <textarea id="git-pr-body" rows="4" placeholder="PR description (Markdown)..." class="w-full rounded-md border border-lineStrong bg-elevated p-2 font-mono text-[11px] text-ink focus:outline-none">${esc(state.prDraft?.body || '')}</textarea>
              <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-inkMuted">
                <div class="flex items-center gap-3">
                  <label class="inline-flex items-center gap-1.5 cursor-pointer"><input id="git-pr-draft" type="checkbox" class="accent-white" /> Draft</label>
                  <label class="inline-flex items-center gap-1.5 cursor-pointer"><input id="git-pr-tests" type="checkbox" class="accent-white" /> Chạy TestGate</label>
                </div>
                <button type="button" id="git-pr-submit" class="rounded-md bg-emerald-500 px-3 py-1 text-[11px] font-semibold text-canvas hover:bg-emerald-400 transition">Mở PR</button>
              </div>
            </div>`
          : '';
        const wtBanner = s.worktreeBranch
          ? `<div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-500/30 bg-sky-500/10 px-3 py-2 text-[11px]">
              <span class="font-mono text-sky-200 truncate">worktree: ${esc(s.worktreeBranch)}</span>
              <div class="flex items-center gap-1.5 shrink-0">
                <button type="button" id="wt-merge-btn" class="rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-0.5 text-[10.5px] text-emerald-200 hover:bg-emerald-500/25 transition">Merge</button>
                <button type="button" id="wt-clean-btn" class="rounded border border-line bg-panel px-2 py-0.5 text-[10.5px] text-inkMuted hover:text-rose-300 transition">Xóa WT</button>
              </div>
            </div>`
          : '';
        const commitBar = s.diffs.length
          ? `<div class="flex items-center gap-1.5 rounded-xl border border-line bg-panel p-2">
              <input id="git-commit-msg" type="text" placeholder="Commit message..." class="min-w-0 flex-1 rounded-md border border-lineStrong bg-elevated px-2.5 py-1 text-xs text-ink placeholder-inkFaint focus:outline-none" />
              <button type="button" id="git-commit-btn" class="shrink-0 rounded-md bg-ink px-2.5 py-1 text-[11px] font-semibold text-canvas hover:bg-neutral-300 transition">Commit</button>
            </div>`
          : '';
        function renderSplitDiffLines(lines, filePath) {
          const rows = [];
          let i = 0;
          let lineIdx = 0;
          while (i < lines.length) {
            const ln = lines[i] || '';
            if (ln.startsWith('@@')) {
              rows.push(`<div class="grid grid-cols-2 border-y border-line/60 bg-elevated/60 font-mono text-[10.5px] text-sky-300"><div class="col-span-2 px-2 py-0.5">${esc(ln)}</div></div>`);
              i += 1;
              continue;
            }
            if (ln.startsWith('-') && !ln.startsWith('---')) {
              const next = lines[i + 1] || '';
              if (next.startsWith('+') && !next.startsWith('+++')) {
                lineIdx += 1;
                rows.push(`<div class="group grid grid-cols-2 border-b border-line/30 font-mono text-[11px]">
                  <div class="bg-rose-500/10 text-rose-200 px-2 py-0.5 whitespace-pre-wrap break-all border-r border-line/50">${esc(ln)}</div>
                  <div class="bg-emerald-500/10 text-emerald-200 px-2 py-0.5 whitespace-pre-wrap break-all flex items-start justify-between gap-1"><span>${esc(next)}</span><button type="button" data-diff-comment-file="${esc(filePath)}" data-diff-comment-line="${esc(next.slice(1).trim().slice(0, 80))}" class="diff-comment-btn opacity-0 group-hover:opacity-100 shrink-0 rounded bg-panel px-1 text-[9.5px] text-sky-300 border border-line" title="Nhận xét dòng này cho Agent">+💬</button></div>
                </div>`);
                i += 2;
                continue;
              }
              rows.push(`<div class="grid grid-cols-2 border-b border-line/30 font-mono text-[11px]">
                <div class="bg-rose-500/10 text-rose-200 px-2 py-0.5 whitespace-pre-wrap break-all border-r border-line/50">${esc(ln)}</div>
                <div class="bg-rail/40 px-2 py-0.5"></div>
              </div>`);
              i += 1;
              continue;
            }
            if (ln.startsWith('+') && !ln.startsWith('+++')) {
              lineIdx += 1;
              rows.push(`<div class="group grid grid-cols-2 border-b border-line/30 font-mono text-[11px]">
                <div class="bg-rail/40 px-2 py-0.5 border-r border-line/50"></div>
                <div class="bg-emerald-500/10 text-emerald-200 px-2 py-0.5 whitespace-pre-wrap break-all flex items-start justify-between gap-1"><span>${esc(ln)}</span><button type="button" data-diff-comment-file="${esc(filePath)}" data-diff-comment-line="${esc(ln.slice(1).trim().slice(0, 80))}" class="diff-comment-btn opacity-0 group-hover:opacity-100 shrink-0 rounded bg-panel px-1 text-[9.5px] text-sky-300 border border-line" title="Nhận xét dòng này cho Agent">+💬</button></div>
              </div>`);
              i += 1;
              continue;
            }
            rows.push(`<div class="grid grid-cols-2 border-b border-line/20 font-mono text-[11px] text-inkMuted">
              <div class="px-2 py-0.5 whitespace-pre-wrap break-all border-r border-line/40">${esc(ln)}</div>
              <div class="px-2 py-0.5 whitespace-pre-wrap break-all">${esc(ln)}</div>
            </div>`);
            i += 1;
          }
          return rows.join('');
        }
        const diffCards = s.diffs.length
          ? s.diffs
              .map(
                (d) => `<div class="overflow-hidden rounded-xl border border-line bg-panel">
                  <div class="flex items-center justify-between gap-2 border-b border-line px-3 py-2 text-xs">
                    <span class="font-mono text-neutral-200 truncate">${esc(d.file)}${d.staged ? ' <span class="ml-1 rounded bg-emerald-500/15 border border-emerald-500/30 px-1 py-0.5 text-[9.5px] text-emerald-300">staged</span>' : ''}</span>
                    <div class="flex items-center gap-1.5 shrink-0">
                      <span class="font-mono text-[10.5px]"><span class="text-emerald-400">+${d.add}</span> <span class="text-rose-400">-${d.del}</span></span>
                      <button type="button" data-diff-comment-file="${esc(d.file)}" data-diff-comment-line="" class="diff-comment-btn rounded border border-line px-1.5 py-0.5 text-[10px] text-inkMuted hover:border-sky-500/40 hover:text-sky-300 transition" title="Nhận xét file này gửi cho Agent">💬</button>
                      <button type="button" data-stage-file="${esc(d.file)}" data-staged="${d.staged ? '1' : '0'}" class="diff-stage-btn rounded border border-line px-1.5 py-0.5 text-[10px] text-inkMuted hover:border-emerald-500/40 hover:text-emerald-300 transition">${d.staged ? 'Unstage' : 'Stage'}</button>
                      <button type="button" data-revert-file="${esc(d.file)}" class="diff-revert-btn rounded border border-line px-1.5 py-0.5 text-[10px] text-inkMuted hover:border-rose-500/40 hover:text-rose-300 transition">Revert</button>
                    </div>
                  </div>
                  <div class="py-1">${state.diffSplitMode ? renderSplitDiffLines(d.lines, d.file) : renderDiffLines(d.lines)}</div>
                </div>`
              )
              .join('')
          : '<div class="py-12 text-center text-xs text-inkFaint">Chưa có thay đổi file trong phiên này.</div>';
        $('pane-changes').innerHTML = gitBar + prPanel + wtBanner + commitBar + diffCards;

        // Files
        const filesList = state.workspaceFiles.length ? state.workspaceFiles : WORKSPACE_FILES;
        $('file-tree').innerHTML = filesList.map((f) => {
          const active = f.path === state.selectedFile;
          return `<button type="button" data-open-file="${esc(f.path)}" class="file-row flex w-full items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left transition ${
            active ? 'bg-hover text-ink' : 'text-inkMuted hover:bg-hover/50 hover:text-ink'
          }">
            <span class="truncate">${esc(f.path)}</span>
            <span class="text-[10px] text-inkFaint shrink-0">+@</span>
          </button>`;
        }).join('');
        const currentPath = state.selectedFile || (filesList[0] ? filesList[0].path : '');
        const previewContent = currentPath
          ? (state.fileCache[currentPath] ?? 'Đang tải nội dung file...')
          : 'Không có file nào trong workspace.';
        if (!currentPath) {
          $('file-preview').innerHTML = '<div class="py-8 text-center text-xs text-inkFaint">Không có file nào.</div>';
        } else if (state.editingFile) {
          $('file-preview').innerHTML = `<div class="mb-2 flex items-center justify-between gap-2 border-b border-line pb-2 text-[11px]">
              <span class="text-neutral-300 truncate">${esc(currentPath)}</span>
              <div class="flex shrink-0 items-center gap-1.5">
                <button type="button" id="cancel-file-btn" class="rounded border border-line bg-panel px-2 py-0.5 text-[10px] text-inkMuted hover:text-ink">Hủy</button>
                <button type="button" id="save-file-btn" class="rounded bg-ink px-2 py-0.5 text-[10px] font-semibold text-canvas hover:bg-neutral-300">Lưu</button>
              </div>
            </div>
            <textarea id="file-editor-ta" spellcheck="false" class="h-72 w-full resize-y rounded-lg border border-lineStrong bg-rail p-2.5 font-mono text-[11.5px] leading-relaxed text-neutral-200 focus:outline-none">${esc(state.editingFileContent)}</textarea>`;
        } else {
          $('file-preview').innerHTML = `<div class="mb-2 flex items-center justify-between gap-2 border-b border-line pb-2 text-[11px]">
              <span class="text-neutral-300 truncate">${esc(currentPath)}</span>
              <div class="flex shrink-0 items-center gap-1.5">
                <button type="button" id="edit-file-btn" class="rounded border border-line bg-elevated px-2 py-0.5 text-[10px] text-inkMuted hover:text-ink">Sửa</button>
                <button type="button" data-attach-file="${esc(currentPath)}" class="attach-from-preview rounded border border-line bg-elevated px-2 py-0.5 text-[10px] text-inkMuted hover:text-ink">Gắn @context</button>
              </div>
            </div><pre class="text-neutral-300">${esc(previewContent)}</pre>`;
        }

        // Terminal (Real vendored xterm.js PTY WebSocket, or ANSI/Exec fallback)
        const ptyDot = $('pty-status-dot');
        const ptyLabel = $('pty-status-label');
        const ptyToggle = $('pty-mode-toggle');
        const xtermEl = $('xterm-container');
        const termOutEl = $('term-output');
        const hasXterm = typeof window !== 'undefined' && typeof window.Terminal === 'function' && Boolean(xtermEl);
        if (ptyDot && ptyLabel && ptyToggle) {
          ptyDot.className = state.ptyMode
            ? (state.ptyConnected ? 'h-1.5 w-1.5 rounded-full bg-emerald-400' : 'h-1.5 w-1.5 rounded-full bg-amber-400 pulse-dot')
            : 'h-1.5 w-1.5 rounded-full bg-neutral-500';
          ptyLabel.textContent = state.ptyMode
            ? (state.ptyConnected ? (hasXterm ? 'xterm pty' : 'pty live') : 'pty connecting')
            : 'exec';
          ptyToggle.textContent = state.ptyMode ? 'Exec mode' : 'PTY WS';
        }
        if (state.ptyMode && hasXterm) {
          xtermEl.classList.remove('hidden');
          termOutEl.classList.add('hidden');
          ensureXtermMounted();
          fitXterm();
        } else {
          if (xtermEl) xtermEl.classList.add('hidden');
          termOutEl.classList.remove('hidden');
          if (state.ptyMode) {
            termOutEl.innerHTML = `<pre class="whitespace-pre-wrap break-all text-neutral-200">${ansiToHtml(state.ptyOutput || 'Đang mở shell PTY...\n')}</pre>`;
          } else {
            termOutEl.innerHTML = state.terminal
              .map(
                (t) => `<div class="space-y-0.5">
                  <div class="text-neutral-200"><span class="text-emerald-400">$</span> ${esc(t.cmd)}</div>
                  <pre class="text-inkMuted pl-3">${esc(t.out)}</pre>
                </div>`
              )
              .join('');
          }
          termOutEl.scrollTop = termOutEl.scrollHeight;
        }

        // Events / Audit Log
        $('ev-tokens').textContent = s.tokens.toLocaleString();
        $('ev-cost').textContent = `$${s.cost.toFixed(4)}`;
        $('ev-iters').textContent = `${s.iterations}/${s.maxIterations}`;
        const sseBtn = $('events-mode-sse');
        const auditBtn = $('events-mode-audit');
        if (sseBtn && auditBtn) {
          const isAudit = state.eventsViewMode === 'audit';
          sseBtn.className = isAudit ? 'rounded px-2 py-0.5 text-inkMuted hover:text-ink transition' : 'rounded px-2 py-0.5 bg-hover text-ink transition';
          auditBtn.className = isAudit ? 'rounded px-2 py-0.5 bg-hover text-ink transition' : 'rounded px-2 py-0.5 text-inkMuted hover:text-ink transition';
        }
        if (state.eventsViewMode === 'audit') {
          $('sse-list').innerHTML = state.auditEntries.length
            ? state.auditEntries
                .map(
                  (en) => `<div class="rounded-md border border-line bg-elevated p-2 space-y-0.5">
                    <div class="flex justify-between gap-2">
                      <span class="text-ink truncate">${esc(en.event || 'event')} · <span class="text-sky-300">${esc(en.tool_name || '')}</span></span>
                      <span class="text-inkFaint text-[10px] shrink-0">${esc(String(en.timestamp || '').slice(11, 19))}</span>
                    </div>
                    <div class="text-[10px] text-inkMuted break-all">${esc(JSON.stringify(en.decision || en.result || en.input || {}))}</div>
                  </div>`
                )
                .join('')
            : '<div class="p-2 text-inkFaint font-sans">Chưa có bản ghi Audit Log.</div>';
        } else {
          $('sse-list').innerHTML = s.events.length
            ? s.events
                .slice()
                .reverse()
                .map(
                  (ev) => `<div class="rounded-md border border-line bg-elevated p-2">
                    <div class="flex justify-between"><span class="text-ink">${esc(ev.type)}</span><span class="text-inkFaint text-[10px]">${esc(ev.ts)}</span></div>
                    <div class="mt-0.5 text-[10.5px] text-inkMuted break-all">${esc(JSON.stringify(ev.payload))}</div>
                  </div>`
                )
                .join('')
            : '<div class="p-2 text-inkFaint font-sans">Chưa có sự kiện nào.</div>';
        }
      }

      function switchPanelTab(tab) {
        state.panelTab = tab;
        document.querySelectorAll('.ptab').forEach((b) => {
          const active = b.getAttribute('data-ptab') === tab;
          b.className = active
            ? 'ptab shrink-0 rounded-md px-2.5 py-1 text-xs font-medium bg-hover text-ink'
            : 'ptab shrink-0 rounded-md px-2.5 py-1 text-xs font-medium text-inkMuted hover:text-ink';
        });
        document.querySelectorAll('.wpane').forEach((p) => {
          p.classList.add('hidden');
          p.classList.remove('flex');
        });
        const target = $(`pane-${tab}`);
        target.classList.remove('hidden');
        if (['files', 'tasks', 'terminal', 'events'].includes(tab)) target.classList.add('flex');
        if (tab === 'terminal' && state.ptyMode) {
          requestAnimationFrame(() => {
            fitXterm();
            if (state.ptyTerm) state.ptyTerm.focus();
          });
        }
      }

      function emit(s, type, payload) {
        s.events.push({ ts: new Date().toTimeString().slice(0, 8), type, payload });
        renderWorkspacePanel();
      }

      function attachFile(path) {
        if (!state.attachedFiles.includes(path)) {
          state.attachedFiles.push(path);
          renderAttachedBar();
          toast(`Đã gắn @${path.split('/').pop()}`);
        }
      }

      // -------------------- Live Backend Helpers --------------------
      async function loadWorkspaceFile(path) {
        if (!path || !state.backendConnected) return;
        if (Object.prototype.hasOwnProperty.call(state.fileCache, path)) return;
        try {
          const data = await fetchFileContent(path);
          state.fileCache[path] = data.content || '';
          renderWorkspacePanel();
        } catch (err) {
          state.fileCache[path] = `Lỗi đọc file: ${err.message}`;
          renderWorkspacePanel();
        }
      }

      function ansiToHtml(raw) {
        const escaped = esc(String(raw || ''));
        const colors = {
          30: 'text-neutral-500', 31: 'text-rose-400', 32: 'text-emerald-400',
          33: 'text-amber-300', 34: 'text-sky-400', 35: 'text-fuchsia-300',
          36: 'text-cyan-300', 37: 'text-neutral-200',
          90: 'text-neutral-400', 91: 'text-rose-300', 92: 'text-emerald-300',
          93: 'text-amber-200', 94: 'text-sky-300', 95: 'text-fuchsia-200',
          96: 'text-cyan-200', 97: 'text-white',
        };
        let open = false;
        const out = escaped.replace(/\x1b\[([0-9;]*)m/g, (_, seq) => {
          const codes = String(seq || '0').split(';').map((n) => parseInt(n, 10));
          if (codes.includes(0)) {
            const close = open ? '</span>' : '';
            open = false;
            return close;
          }
          const matched = codes.find((c) => colors[c]);
          if (matched) {
            const close = open ? '</span>' : '';
            open = true;
            return `${close}<span class="${colors[matched]}">`;
          }
          return '';
        });
        return open ? `${out}</span>` : out;
      }

      function sendPtyResize(cols, rows) {
        if (state.ptySocket && state.ptySocket.readyState === WebSocket.OPEN && cols > 0 && rows > 0) {
          state.ptySocket.send(JSON.stringify({ type: 'resize', cols, rows }));
        }
      }

      function fitXterm() {
        if (!state.ptyTerm || !state.ptyFitAddon) return;
        const el = $('xterm-container');
        if (!el || el.classList.contains('hidden') || el.offsetWidth === 0 || el.offsetHeight === 0) return;
        try {
          state.ptyFitAddon.fit();
          sendPtyResize(state.ptyTerm.cols, state.ptyTerm.rows);
        } catch (_) {}
      }

      function ensureXtermMounted() {
        const container = $('xterm-container');
        if (!container || typeof window === 'undefined' || typeof window.Terminal !== 'function') return null;
        if (state.ptyTerm) return state.ptyTerm;
        const term = new window.Terminal({
          cursorBlink: true,
          fontSize: 12,
          lineHeight: 1.25,
          fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
          scrollback: 3000,
          theme: {
            background: '#0a0a0a',
            foreground: '#e5e5e5',
            cursor: '#f4f4f5',
            selectionBackground: 'rgba(255, 255, 255, 0.22)',
            black: '#171717',
            red: '#f87171',
            green: '#34d399',
            yellow: '#fbbf24',
            blue: '#60a5fa',
            magenta: '#e879f9',
            cyan: '#22d3ee',
            white: '#e5e5e5',
          },
        });
        const FitCtor = window.FitAddon && (window.FitAddon.FitAddon || window.FitAddon);
        let fitAddon = null;
        if (typeof FitCtor === 'function') {
          fitAddon = new FitCtor();
          term.loadAddon(fitAddon);
        }
        container.innerHTML = '';
        term.open(container);
        term.onData((data) => {
          sendPtyInput(data);
        });
        term.onResize((sz) => {
          sendPtyResize(sz.cols, sz.rows);
        });
        if (typeof ResizeObserver === 'function') {
          const obs = new ResizeObserver(() => fitXterm());
          obs.observe(container);
          state.ptyResizeObs = obs;
        }
        state.ptyTerm = term;
        state.ptyFitAddon = fitAddon;
        requestAnimationFrame(() => fitXterm());
        return term;
      }

      function disconnectPtyTerminal() {
        if (state.ptySocket) {
          try { state.ptySocket.close(); } catch (_) {}
          state.ptySocket = null;
        }
        state.ptyConnected = false;
      }

      function sendPtyInput(data) {
        if (state.ptySocket && state.ptySocket.readyState === WebSocket.OPEN) {
          state.ptySocket.send(JSON.stringify({ type: 'input', data }));
          return true;
        }
        return false;
      }

      function connectPtyTerminal() {
        if (!state.backendConnected) {
          state.ptyMode = false;
          renderWorkspacePanel();
          return;
        }
        disconnectPtyTerminal();
        state.ptyMode = true;
        state.ptyConnected = false;
        state.ptyOutput = '';
        renderWorkspacePanel();
        const term = ensureXtermMounted();
        if (term) {
          term.reset();
          term.writeln('\x1b[90mConnecting to Gow PTY WebSocket...\x1b[0m');
        }
        try {
          const ws = new WebSocket(buildTerminalWsUrl());
          state.ptySocket = ws;
          ws.onopen = () => {
            state.ptyConnected = true;
            renderWorkspacePanel();
            fitXterm();
            if (state.ptyTerm) state.ptyTerm.focus();
          };
          ws.onmessage = (ev) => {
            try {
              const msg = JSON.parse(ev.data);
              if (msg.type === 'output' && typeof msg.data === 'string') {
                if (state.ptyTerm) {
                  state.ptyTerm.write(msg.data);
                } else {
                  state.ptyOutput = (state.ptyOutput + msg.data).slice(-40000);
                  renderWorkspacePanel();
                }
              } else if (msg.type === 'ready') {
                state.ptyConnected = true;
                if (state.ptyTerm) {
                  state.ptyTerm.writeln(`\x1b[32m[PTY ready: ${msg.cwd}]\x1b[0m`);
                  fitXterm();
                } else {
                  state.ptyOutput += `[PTY ready: ${msg.cwd}]\n`;
                }
                renderWorkspacePanel();
              } else if (msg.type === 'exit') {
                if (state.ptyTerm) state.ptyTerm.writeln(`\r\n\x1b[33m[process exited ${msg.code}]\x1b[0m`);
                else state.ptyOutput += `\n[process exited ${msg.code}]\n`;
                state.ptyConnected = false;
                renderWorkspacePanel();
              } else if (msg.type === 'error') {
                if (state.ptyTerm) state.ptyTerm.writeln(`\r\n\x1b[31m[PTY error: ${msg.error}]\x1b[0m`);
                else state.ptyOutput += `\n[PTY error: ${msg.error}]\n`;
                state.ptyConnected = false;
                renderWorkspacePanel();
              }
            } catch (_) {
              const txt = String(ev.data || '');
              if (state.ptyTerm) state.ptyTerm.write(txt);
              else {
                state.ptyOutput = (state.ptyOutput + txt).slice(-40000);
                renderWorkspacePanel();
              }
            }
          };
          ws.onerror = () => {
            state.ptyConnected = false;
            state.ptyMode = false;
            toast('Không mở được PTY WebSocket — đã chuyển về Exec mode.');
            renderWorkspacePanel();
          };
          ws.onclose = () => {
            state.ptyConnected = false;
            if (state.ptySocket === ws) state.ptySocket = null;
            renderWorkspacePanel();
          };
        } catch (err) {
          state.ptyMode = false;
          state.ptyConnected = false;
          toast(`Lỗi PTY WS: ${err.message}`);
          renderWorkspacePanel();
        }
      }

      async function refreshGitBranches() {
        if (!state.backendConnected) return;
        try {
          const res = await fetchGitBranches();
          if (res) {
            if (res.current) state.branch = res.current;
            if (Array.isArray(res.branches)) state.gitBranches = res.branches;
            renderHeader();
            renderWorkspacePanel();
          }
        } catch (_) {}
      }

      async function refreshDiffsFromBackend() {
        if (!state.backendConnected) return;
        try {
          const [diffRes, wsRes] = await Promise.all([fetchDiffs(), fetchWorkspace()]);
          const s = cur();
          s.diffs = Array.isArray(diffRes.diffs) ? diffRes.diffs : [];
          if (wsRes && wsRes.branch) state.branch = wsRes.branch;
          if (wsRes && wsRes.project) state.project = wsRes.project;
          renderRail();
          renderWorkspacePanel();
        } catch (_) {}
      }

      async function persistSettingsBundle(silent = false) {
        if (!state.backendConnected) return;
        try {
          const res = await saveSettings({
            model: state.model,
            policy: state.policy,
            settings: state.settings,
            subagents: state.subagents,
            secrets: state.secrets,
            integrations: state.integrations,
            mcpServers: state.mcpServers,
          });
          if (res && res.settings) state.settings = { ...state.settings, ...res.settings };
          if (res && Array.isArray(res.secrets)) state.secrets = res.secrets;
          if (res && typeof res.llmConfigured === 'boolean') {
            state.backendMode = res.llmConfigured ? 'live' : 'demo';
            updateApiStatusCard();
          }
          if (!silent) toast('Đã lưu Settings vào server');
        } catch (err) {
          toast(`Lỗi lưu settings: ${err.message}`);
        }
      }

      function syncSessionPlan(s) {
        if (!state.backendConnected || !s) return;
        updateSession(s.id, { plan: s.plan || [] }).catch(() => {});
      }

      function updateApiStatusCard() {
        const el = $('api-status-card');
        if (!el) return;
        if (!state.backendConnected) {
          el.innerHTML = 'Đang chạy <strong class="text-ink">chế độ xem trước offline</strong> (chưa thấy server FastAPI ở <code class="font-mono text-ink">/api</code>).';
        } else if (state.backendMode === 'live') {
          el.innerHTML = 'Đã kết nối <strong class="text-emerald-400">Live LLM + FastAPI SSE</strong> trên workspace <code class="font-mono text-ink">' + esc(state.project) + '</code>.';
        } else {
          el.innerHTML = 'Đã kết nối <strong class="text-amber-400">FastAPI SSE (Demo Mode)</strong> trên workspace <code class="font-mono text-ink">' + esc(state.project) + '</code>. Mở <strong>Settings → LLM</strong> để nhập API Key chạy model thật.';
        }
      }



  // --- src/settings.js ---
// Command palette, custom pickers, i18n/theme & Settings modal
      // -------------------- Command Palette & Settings --------------------
      const COMMANDS = [
        { label: 'Tạo phiên mới', hint: 'Session', action: () => $('new-session-btn').click() },
        { label: '/fix — Sửa bug + Diff + TestGate', hint: 'Run', action: () => runFlow('Sửa bug cancellation trong retry_policy.py', 'fix') },
        { label: '/delegate — Gọi Subagent song song', hint: 'Run', action: () => runFlow('Phân tích slice 2 ADR-0010 bằng subagent', 'delegate') },
        { label: '/audit — Quét bảo mật MCP & Tenant', hint: 'Run', action: () => runFlow('Audit bảo mật MCP và tenant isolation', 'audit') },
        { label: '/compact — Nén context window', hint: 'Context', action: () => runFlow('/compact', 'compact') },
        { label: 'Mở tab Diff / Changes', hint: 'Panel', action: () => switchPanelTab('changes') },
        { label: 'Mở tab Files browser', hint: 'Panel', action: () => switchPanelTab('files') },
        { label: 'Mở tab Terminal', hint: 'Panel', action: () => switchPanelTab('terminal') },
        { label: 'Mở Settings & MCP Servers', hint: 'Config', action: () => openSettings(true) },
      ];

      function renderCmdk(filter = '') {
        const q = filter.trim().toLowerCase();
        const rows = COMMANDS.filter((c) => c.label.toLowerCase().includes(q));
        $('cmdk-list').innerHTML = rows
          .map(
            (c, i) => `<button type="button" data-cmdk-idx="${COMMANDS.indexOf(c)}" class="cmdk-row flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-neutral-200 hover:bg-hover transition">
              <span>${esc(c.label)}</span>
              <span class="font-mono text-[10px] text-inkFaint">${esc(c.hint)}</span>
            </button>`
          )
          .join('') || '<div class="px-3 py-4 text-center text-inkFaint">Không có lệnh khớp.</div>';
      }

      function openCmdk(open) {
        const m = $('cmdk-modal');
        m.classList.toggle('hidden', !open);
        m.classList.toggle('flex', open);
        if (open) {
          $('cmdk-input').value = '';
          renderCmdk('');
          setTimeout(() => $('cmdk-input').focus(), 20);
        }
      }

      // Toàn bộ 27 provider từ OpenHands src/utils/map-provider.ts + DeepSeek (Gow)
      // Imported from ./data/providers.js

      // Imported from ./data/settings-meta.js

      let settingsDraft = null;

      function applyThemePreview(theme) {
        const map = {
          neutral: '#0b0b0b',
          deepsea: '#0a1019',
          paper: '#171310',
        };
        document.body.style.background = map[theme] || '#0b0b0b';
      }

      function applyLanguage(lang) {
        const isEn = lang === 'en';
        document.documentElement.lang = isEn ? 'en' : 'vi';
        if ($('chat-input')) {
          $('chat-input').placeholder = isEn ? 'Ask Gow to build, fix, or review...' : 'Giao việc cho Gow...';
        }
        if ($('session-search')) {
          $('session-search').placeholder = isEn ? 'Search sessions...' : 'Tìm session...';
        }
        if ($('new-task-input')) {
          $('new-task-input').placeholder = isEn ? 'Add a new task...' : 'Thêm task mới...';
        }
        if ($('settings-reset-btn')) {
          $('settings-reset-btn').textContent = isEn ? 'Reset' : 'Hoàn tác';
        }
        if ($('settings-save-btn')) {
          $('settings-save-btn').textContent = isEn ? 'Save Changes' : 'Lưu thay đổi';
        }
        const openSettingsLabel = document.querySelector('#open-settings-btn span');
        if (openSettingsLabel) {
          openSettingsLabel.textContent = isEn ? 'Settings & MCP' : 'Cài đặt & MCP';
        }
      }

      function updateSettingsDirty(dirty) {
        state.settingsDirty = dirty;
        $('settings-save-btn').disabled = !dirty;
        $('settings-reset-btn').disabled = !dirty;
        $('settings-dirty-note').textContent = dirty ? 'Có thay đổi chưa lưu.' : 'Đã đồng bộ với cấu hình hiện tại.';
        $('settings-dirty-note').className = dirty ? 'text-[11px] text-amber-400' : 'text-[11px] text-inkFaint';
      }


      let activePicker = null;
      function customSelectBtn(pickerKey, currentLabel, mono = false, compact = false, surface = 'bg-panel') {
        const pad = compact ? 'px-2.5 py-1.5' : 'px-3 py-2';
        return `<button type="button" data-open-picker="${pickerKey}" class="w-full flex items-center justify-between gap-2 rounded-lg border border-lineStrong ${surface} ${pad} text-left text-xs text-ink hover:bg-hover/60 focus:outline-none focus:border-inkFaint transition ${mono ? 'font-mono' : ''}">
          <span class="truncate">${esc(currentLabel)}</span>
          <svg class="h-3.5 w-3.5 shrink-0 text-inkMuted" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m6 9 6 6 6-6"/></svg>
        </button>`;
      }

      function renderCustomPickerItems(filter = '') {
        if (!activePicker) return;
        const q = filter.trim().toLowerCase();
        const filtered = activePicker.options.filter((opt) =>
          !q || opt.label.toLowerCase().includes(q) || String(opt.value).toLowerCase().includes(q)
        );
        const listEl = $('custom-picker-list');
        if (!filtered.length) {
          listEl.innerHTML = '<div class="px-3 py-6 text-center text-xs text-inkFaint">Không tìm thấy kết quả phù hợp.</div>';
          return;
        }
        listEl.innerHTML = filtered.map((opt) => {
          const selected = String(opt.value) === String(activePicker.value);
          const iconHtml = opt.icon ? `<span class="flex h-4 w-4 shrink-0 items-center justify-center text-inkMuted">${opt.icon}</span>` : '';
          return `<button type="button" data-picker-val="${esc(opt.value)}" class="w-full flex items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-left text-xs transition ${selected ? 'bg-hover text-ink font-medium' : 'text-inkMuted hover:bg-hover/50 hover:text-ink'}">
            <span class="flex min-w-0 items-center gap-2.5">${iconHtml}<span class="truncate ${activePicker.mono ? 'font-mono' : ''}">${esc(opt.label)}</span></span>
            ${selected ? '<svg class="h-3.5 w-3.5 shrink-0 text-ink" fill="none" stroke="currentColor" stroke-width="2.4" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/></svg>' : ''}
          </button>`;
        }).join('');
      }

      function openCustomPicker(config) {
        activePicker = config;
        $('custom-picker-title').textContent = config.title || 'Chọn';
        const showSearch = config.options.length > 6;
        $('custom-picker-search-wrap').classList.toggle('hidden', !showSearch);
        const searchInput = $('custom-picker-search');
        searchInput.value = '';
        renderCustomPickerItems('');
        const ov = $('custom-picker-overlay');
        if (pickerCloseTimer) { clearTimeout(pickerCloseTimer); pickerCloseTimer = null; }
        ov.classList.remove('hidden');
        ov.classList.add('flex');
        requestAnimationFrame(() => {
          requestAnimationFrame(() => ov.classList.add('is-open'));
        });
        if (showSearch && window.innerWidth >= 640) setTimeout(() => searchInput.focus(), 60);
      }

      let pickerCloseTimer = null;
      function closeCustomPicker() {
        activePicker = null;
        const ov = $('custom-picker-overlay');
        ov.classList.remove('is-open');
        pickerCloseTimer = setTimeout(() => {
          ov.classList.add('hidden');
          ov.classList.remove('flex');
          pickerCloseTimer = null;
        }, 170);
      }

      function getPickerConfig(key) {
        const d = settingsDraft;
        if (!d) return null;
        const preset = PROVIDER_PRESETS[d.presetProvider] || PROVIDER_PRESETS.openai;
        if (key === 'theme') return {
          title: 'Color Theme', value: d.theme, mono: false,
          options: [
            { value: 'neutral', label: 'Neutral Dark (mặc định)' },
            { value: 'deepsea', label: 'DeepSea' },
            { value: 'paper', label: 'Warm Paper (Dark)' },
          ],
          onSelect: (val) => { d.theme = val; applyThemePreview(val); updateSettingsDirty(true); renderSettingsBody(); }
        };
        if (key === 'language') return {
          title: 'Ngôn ngữ UI', value: d.language, mono: false,
          options: [
            { value: 'vi', label: 'Tiếng Việt' },
            { value: 'en', label: 'English' },
          ],
          onSelect: (val) => { d.language = val; applyLanguage(val); updateSettingsDirty(true); renderSettingsBody(); }
        };
        if (key === 'presetProvider') return {
          title: 'Nhà cung cấp LLM (28)', value: d.presetProvider, mono: false,
          options: Object.entries(PROVIDER_PRESETS).map(([k, v]) => ({ value: k, label: v.label })),
          onSelect: (val) => {
            d.presetProvider = val;
            state.settings.presetProvider = val;
            state.model = (PROVIDER_PRESETS[val] || PROVIDER_PRESETS.openai).models[0];
            state.llmTestResult = null;
            updateSettingsDirty(true);
            renderComposerControls();
            renderSettingsBody();
            persistSettingsBundle(true);
          }
        };
        if (key === 'presetModel') return {
          title: `Model (${preset.label})`, value: state.model, mono: true,
          options: preset.models.map((m) => ({ value: m, label: m })),
          onSelect: (val) => {
            state.model = val;
            renderComposerControls();
            renderSettingsBody();
            persistSettingsBundle(true);
            toast(`Model: ${state.model}`);
          }
        };
        if (key === 'titleModel') return {
          title: 'Title Generation Model', value: d.titleModel, mono: true,
          options: [
            { value: 'auto', label: 'Automatic (recommended)' },
            { value: 'gpt-4o-mini', label: 'gpt-4o-mini' },
            { value: 'gemini-2.5-flash', label: 'gemini-2.5-flash' },
          ],
          onSelect: (val) => { d.titleModel = val; updateSettingsDirty(true); renderSettingsBody(); }
        };
        if (key === 'condenserKind') return {
          title: 'Condenser Kind', value: d.condenserKind, mono: false,
          options: [
            { value: 'llm_summarizing', label: 'LLM Summarizer' },
            { value: 'no_op', label: 'None (No-op)' },
          ],
          onSelect: (val) => { d.condenserKind = val; updateSettingsDirty(true); renderSettingsBody(); }
        };
        if (key === 'securityAnalyzer') return {
          title: 'Security Analyzer', value: d.securityAnalyzer, mono: false,
          options: [
            { value: 'llm_risk', label: 'LLM Risk Analyzer (mặc định)' },
            { value: 'strict', label: 'Strict (Fail-Closed)' },
            { value: 'none', label: 'None' },
          ],
          onSelect: (val) => { d.securityAnalyzer = val; updateSettingsDirty(true); renderSettingsBody(); }
        };
        if (key === 'mcpTransport') return {
          title: 'MCP Transport', value: state.newMcpTransport, mono: true,
          options: [
            { value: 'stdio', label: 'stdio (lệnh local npx / python)' },
            { value: 'sse', label: 'sse (Server-Sent Events URL)' },
            { value: 'http', label: 'http (Streamable HTTP URL)' },
          ],
          onSelect: (val) => { state.newMcpTransport = val; renderSettingsBody(); }
        };
        return null;
      }

      function renderSettingsBody() {
        const tab = state.settingsTab;
        const d = settingsDraft || state.settings;
        const [title, sub] = SETTINGS_META[tab];
        $('settings-heading').textContent = title;
        $('settings-sub').textContent = sub;

        document.querySelectorAll('.stab').forEach((b) => {
          const active = b.getAttribute('data-stab') === tab;
          b.className = active
            ? 'stab flex shrink-0 items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium bg-hover text-ink text-left'
            : 'stab flex shrink-0 items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-inkMuted hover:bg-hover/60 hover:text-ink text-left';
        });

        let html = '';
        if (tab === 'app') {
          html = `
            <div class="grid gap-4 sm:grid-cols-2">
              <label class="space-y-1.5">
                <span class="font-medium text-ink">Color Theme</span>
                ${customSelectBtn('theme', d.theme === 'deepsea' ? 'DeepSea' : d.theme === 'paper' ? 'Warm Paper (Dark)' : 'Neutral Dark (mặc định)')}
              </label>
              <label class="space-y-1.5">
                <span class="font-medium text-ink">Ngôn ngữ UI</span>
                ${customSelectBtn('language', d.language === 'en' ? 'English' : 'Tiếng Việt')}
              </label>
            </div>
            <div class="flex items-center justify-between rounded-xl border border-line bg-panel p-3.5">
              <div>
                <div class="font-medium text-ink">Sound Notifications</div>
                <div class="text-[11px] text-inkMuted mt-0.5">Phát âm thanh khi agent hoàn tất hoặc cần xác nhận tool.</div>
              </div>
              <input type="checkbox" data-sfield="sound" ${d.sound?'checked':''} class="h-4 w-4 accent-white cursor-pointer" />
            </div>
            <div class="space-y-2.5 border-t border-line pt-4">
              <div class="font-medium text-ink">Git Identity (dùng khi agent commit)</div>
              <div class="grid gap-3 sm:grid-cols-2">
                <label class="space-y-1">
                  <span class="text-[11px] text-inkMuted">Git Username</span>
                  <input type="text" data-sfield="gitName" value="${esc(d.gitName)}" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-2 font-mono text-xs text-ink focus:outline-none" />
                </label>
                <label class="space-y-1">
                  <span class="text-[11px] text-inkMuted">Git Email</span>
                  <input type="email" data-sfield="gitEmail" value="${esc(d.gitEmail)}" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-2 font-mono text-xs text-ink focus:outline-none" />
                </label>
              </div>
            </div>`;
        } else if (tab === 'llm') {
          const isPreset = d.providerMode !== 'custom';
          const preset = PROVIDER_PRESETS[d.presetProvider] || PROVIDER_PRESETS.openai;
          html = `
            <div class="grid grid-cols-2 gap-1.5 rounded-xl border border-line bg-panel p-1">
              <button type="button" data-pmode="preset" class="pmode-btn rounded-lg py-2 text-xs font-medium transition ${isPreset ? 'bg-hover text-ink' : 'text-inkMuted hover:text-ink'}">Chọn sẵn (Preset)</button>
              <button type="button" data-pmode="custom" class="pmode-btn rounded-lg py-2 text-xs font-medium transition ${!isPreset ? 'bg-hover text-ink' : 'text-inkMuted hover:text-ink'}">Tùy chỉnh (Custom)</button>
            </div>
            ${isPreset ? `
            <div class="space-y-4 rounded-xl border border-line bg-panel p-4">
              <div class="grid gap-3 sm:grid-cols-2">
                <label class="space-y-1.5">
                  <span class="font-medium text-ink">Nhà cung cấp</span>
                  ${customSelectBtn('presetProvider', preset.label, false, false, 'bg-elevated')}
                </label>
                <label class="space-y-1.5">
                  <span class="font-medium text-ink">Model chính</span>
                  ${customSelectBtn('presetModel', preset.models.includes(state.model) ? state.model : preset.models[0], true, false, 'bg-elevated')}
                </label>
              </div>
              <label class="block space-y-1.5">
                <span class="font-medium text-ink">API Key (${esc(preset.label)})</span>
                <input type="password" data-sfield="presetApiKey" value="${esc(d.presetApiKey)}" placeholder="${esc(preset.keyHint)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-3 py-2 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                <p class="text-[10.5px] text-inkFaint">Base URL của ${esc(preset.label)} đã được cấu hình sẵn, bạn chỉ cần nhập API Key.</p>
              </label>
            </div>` : `
            <div class="space-y-3.5 rounded-xl border border-line bg-panel p-4">
              <div class="grid gap-3 sm:grid-cols-2">
                <label class="space-y-1.5">
                  <span class="font-medium text-ink">Tên hiển thị</span>
                  <input type="text" data-sfield="customName" value="${esc(d.customName)}" placeholder="VD: Groq, Ollama, vLLM..." class="w-full rounded-lg border border-lineStrong bg-elevated px-3 py-2 text-xs text-ink placeholder-inkFaint focus:outline-none" />
                </label>
                <label class="space-y-1.5">
                  <span class="font-medium text-ink">Model ID</span>
                  <input type="text" data-sfield="customModel" value="${esc(d.customModel)}" placeholder="VD: llama-3.3-70b-versatile" class="w-full rounded-lg border border-lineStrong bg-elevated px-3 py-2 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                </label>
              </div>
              <label class="block space-y-1.5">
                <span class="font-medium text-ink">Base URL (OpenAI-compatible)</span>
                <input type="text" data-sfield="baseUrl" value="${esc(d.baseUrl)}" placeholder="https://api.example.com/v1" class="w-full rounded-lg border border-lineStrong bg-elevated px-3 py-2 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
              </label>
              <label class="block space-y-1.5">
                <span class="font-medium text-ink">API Key</span>
                <input type="password" data-sfield="apiKey" value="${esc(d.apiKey)}" placeholder="sk-..." class="w-full rounded-lg border border-lineStrong bg-elevated px-3 py-2 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
              </label>
            </div>`}
            <label class="block space-y-1.5 border-t border-line pt-4">
              <span class="font-medium text-ink">Title Generation Model</span>
              ${customSelectBtn('titleModel', d.titleModel === 'auto' ? 'Automatic (recommended)' : d.titleModel, true)}
            </label>
            <div class="flex flex-col gap-2 border-t border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
              <div class="text-[11px] text-inkFaint">Gửi probe ngắn với cấu hình hiện tại (kể cả draft chưa lưu).</div>
              <button type="button" id="test-llm-btn" class="whitespace-nowrap rounded-lg border border-lineStrong bg-panel px-3 py-1.5 text-xs font-medium text-ink hover:bg-hover transition disabled:opacity-50" ${state.llmTesting ? 'disabled' : ''}>${state.llmTesting ? 'Đang kiểm tra...' : 'Test kết nối LLM'}</button>
            </div>
            ${state.llmTestResult ? `
              <div class="rounded-lg border px-3 py-2 text-[11px] ${state.llmTestResult.ok ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300' : 'border-rose-500/40 bg-rose-500/10 text-rose-300'}">
                ${state.llmTestResult.ok
                  ? `Kết nối OK · <span class="font-mono">${esc(state.llmTestResult.model || state.model)}</span> · ${esc(String(state.llmTestResult.latencyMs || 1))}ms${state.llmTestResult.reply ? ` · "${esc(String(state.llmTestResult.reply).slice(0, 60))}"` : ''}`
                  : `Lỗi: ${esc(state.llmTestResult.error || 'Unknown error')}`}
              </div>` : ''}`;
        } else if (tab === 'agent') {
          const memCount = state.memorySummary ? Number(state.memorySummary.count || 0) : null;
          html = `
            <div class="rounded-xl border border-line bg-panel p-3.5 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <div class="font-medium text-ink">AST Repo-Map (Code Intelligence)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Tự động lập bản đồ cấu trúc class/hàm bằng AST và bơm vào system prompt để agent tìm đúng file nhanh hơn.</div>
                </div>
                <input type="checkbox" data-sfield="repoMapEnabled" ${d.repoMapEnabled !== false ? 'checked' : ''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              <div class="flex items-center justify-between gap-2 border-t border-line pt-3">
                <div>
                  <div class="font-medium text-ink">Post-Edit Auto-Diagnostics</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Chạy kiểm tra cú pháp / ruff / node sau mỗi lần sửa file và tự động báo lỗi lại cho LLM sửa ngay.</div>
                </div>
                <input type="checkbox" data-sfield="autoDiagnostics" ${d.autoDiagnostics !== false ? 'checked' : ''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              <div class="flex items-center justify-between gap-2 border-t border-line pt-3">
                <div>
                  <div class="font-medium text-ink">Token Streaming (SSE)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Hiển thị câu trả lời từng chữ theo thời gian thực ngay khi model đang sinh.</div>
                </div>
                <input type="checkbox" data-sfield="streamingEnabled" ${d.streamingEnabled !== false ? 'checked' : ''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              <div class="flex items-center justify-between gap-2 border-t border-line pt-3">
                <div>
                  <div class="font-medium text-ink">Prompt Caching</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Tự động chèn cache breakpoint cho system prompt &amp; ngữ cảnh dài (tiết kiệm 50–80% chi phí token).</div>
                </div>
                <input type="checkbox" data-sfield="promptCaching" ${d.promptCaching !== false ? 'checked' : ''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              <div class="flex items-center justify-between gap-2 border-t border-line pt-3">
                <div>
                  <div class="font-medium text-ink">Semantic Code Search (AST + FTS5 + Cosine)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Bật công cụ semantic_search giúp agent tìm code theo ngữ nghĩa trên toàn repo.</div>
                </div>
                <input type="checkbox" data-sfield="semanticSearchEnabled" ${d.semanticSearchEnabled !== false ? 'checked' : ''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              <div class="flex items-center justify-between gap-2 border-t border-line pt-3">
                <div>
                  <div class="font-medium text-ink">Repo Lifecycle Hooks (.gow/hooks.json)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Chạy tự động shell hooks PreToolUse / PostToolUse / OnTurnEnd khai báo trong repo.</div>
                </div>
                <input type="checkbox" data-sfield="hooksEnabled" ${d.hooksEnabled !== false ? 'checked' : ''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              <div class="space-y-2 border-t border-line pt-3">
                <div class="flex items-center justify-between gap-2">
                  <div>
                    <div class="font-medium text-ink">Model Fallback Chain (Failover tự động)</div>
                    <div class="text-[11px] text-inkMuted mt-0.5">Tự chuyển sang model dự phòng khi gặp 429 Rate Limit / 5xx / timeout.</div>
                  </div>
                  <input type="checkbox" data-sfield="enableFallbackChain" ${d.enableFallbackChain !== false ? 'checked' : ''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
                </div>
                ${d.enableFallbackChain !== false ? `<div class="grid gap-2.5 sm:grid-cols-3">
                  <label class="space-y-1 sm:col-span-2">
                    <span class="text-[10.5px] text-inkMuted">Fallback Models (phân tách dấu phẩy)</span>
                    <input type="text" data-sfield="fallbackModels" value="${esc(d.fallbackModels || '')}" placeholder="gpt-4o-mini, gemini-2.5-flash" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                  </label>
                  <label class="space-y-1">
                    <span class="text-[10.5px] text-inkMuted">Retries / model</span>
                    <input type="number" min="0" max="5" data-sfield="retryMaxAttempts" value="${esc(d.retryMaxAttempts ?? 1)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                  </label>
                </div>` : ''}
              </div>
            </div>
            <div class="rounded-xl border border-line bg-panel p-3.5 space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <div class="font-medium text-ink">Persistent Agent Memory</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Cho phép agent ghi nhớ và gọi lại ngữ cảnh qua các phiên làm việc (JsonFileMemory).</div>
                </div>
                <input type="checkbox" data-sfield="persistentMemory" ${d.persistentMemory?'checked':''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              <div class="flex items-center justify-between border-t border-line pt-2 text-[11px]">
                <span class="text-inkFaint">${memCount === null ? 'Chưa đồng bộ memory từ backend.' : `Đang lưu ${memCount} mục ghi nhớ.`}</span>
                <button type="button" id="clear-memory-btn" class="rounded border border-line px-2 py-0.5 text-[10.5px] text-inkMuted hover:border-rose-500/40 hover:text-rose-300 transition">Xóa memory</button>
              </div>
            </div>
            <div class="rounded-xl border border-line bg-panel p-4 space-y-3">
              <div class="flex items-center justify-between">
                <div>
                  <div class="font-medium text-ink">Memory Condensation (Condenser)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Tóm tắt hội thoại dài để tránh tràn context window.</div>
                </div>
                <input type="checkbox" data-sfield="condenserEnabled" ${d.condenserEnabled?'checked':''} class="h-4 w-4 accent-white cursor-pointer" />
              </div>
              ${d.condenserEnabled ? `
              <div class="grid gap-3 pt-2 border-t border-line sm:grid-cols-3">
                <label class="space-y-1">
                  <span class="text-[11px] text-inkMuted">Condenser Kind</span>
                  ${customSelectBtn('condenserKind', d.condenserKind === 'no_op' ? 'None (No-op)' : 'LLM Summarizer', false, true, 'bg-elevated')}
                </label>
                <label class="space-y-1">
                  <span class="text-[11px] text-inkMuted">Max Size (events)</span>
                  <input type="number" data-sfield="condenserMaxSize" value="${esc(d.condenserMaxSize)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                </label>
                <label class="space-y-1">
                  <span class="text-[11px] text-inkMuted">Keep First Events</span>
                  <input type="number" data-sfield="keepFirstEvents" value="${esc(d.keepFirstEvents)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                </label>
              </div>` : ''}
            </div>
            <div class="rounded-xl border border-line bg-panel p-4 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <div class="font-medium text-ink">Subagents (DelegateTool &amp; .gow/agents/*.md)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Khai báo agent con, giới hạn tool allowlist, ngân sách và hỗ trợ tiếp tục phiên (resume).</div>
                </div>
                <input type="checkbox" data-sfield="subagentsEnabled" ${d.subagentsEnabled?'checked':''} class="h-4 w-4 shrink-0 accent-white cursor-pointer" />
              </div>
              ${d.subagentsEnabled ? `
              <div class="grid gap-2.5 border-t border-line pt-3 sm:grid-cols-3">
                <label class="block space-y-1">
                  <span class="text-[10.5px] text-inkMuted">Timeout (giây)</span>
                  <input type="number" data-sfield="subagentTimeoutSeconds" value="${esc(d.subagentTimeoutSeconds ?? 120)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                </label>
                <label class="block space-y-1">
                  <span class="text-[10.5px] text-inkMuted">Max tool calls</span>
                  <input type="number" data-sfield="subagentMaxToolCalls" value="${esc(d.subagentMaxToolCalls ?? 60)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                </label>
                <label class="block space-y-1">
                  <span class="text-[10.5px] text-inkMuted">Max cost (USD)</span>
                  <input type="text" data-sfield="subagentMaxCostUsd" value="${esc(d.subagentMaxCostUsd ?? '1.00')}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                </label>
              </div>
              <div class="space-y-2 border-t border-line pt-3">
                ${state.subagents.map((sa, i) => `
                  <div class="flex items-start justify-between gap-2 rounded-lg border border-line bg-elevated p-2.5">
                    <div class="min-w-0 flex-1">
                      <div class="flex flex-wrap items-center gap-1.5">
                        <span class="font-mono text-xs font-semibold text-ink">@${esc(sa.name)}</span>
                        <span class="rounded bg-panel border border-line px-1.5 py-0.5 font-mono text-[10px] text-inkMuted">${esc(sa.model || 'inherit')}</span>
                        ${Array.isArray(sa.tools) && sa.tools.length
                          ? `<span class="rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 font-mono text-[9.5px] text-sky-300" title="Tool allowlist">${esc(sa.tools.join(', '))}</span>`
                          : '<span class="rounded border border-line bg-panel px-1.5 py-0.5 font-mono text-[9.5px] text-inkFaint">all tools</span>'}
                      </div>
                      <p class="mt-1 text-[11px] leading-snug text-inkMuted">${esc(sa.description)}</p>
                    </div>
                    <div class="flex shrink-0 items-center gap-1.5">
                      <button type="button" data-toggle-sa="${i}" class="sa-toggle rounded-md border px-2 py-0.5 font-mono text-[10px] transition ${sa.enabled?'border-emerald-500/40 bg-emerald-500/10 text-emerald-300':'border-line text-inkFaint hover:text-ink'}">${sa.enabled?'ON':'OFF'}</button>
                      <button type="button" data-del-sa="${i}" class="sa-del rounded p-1 text-inkFaint hover:text-rose-400" title="Xóa subagent">×</button>
                    </div>
                  </div>`).join('')}
                ${state.showAddSubagent ? `
                  <div class="space-y-2 rounded-lg border border-lineStrong bg-elevated p-3">
                    <div class="grid gap-2 sm:grid-cols-2">
                      <input id="new-sa-name" type="text" placeholder="Tên (vd: auditor)" class="rounded-lg border border-lineStrong bg-panel px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                      <input id="new-sa-model" type="text" placeholder="Model (vd: gpt-4o-mini)" class="rounded-lg border border-lineStrong bg-panel px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                    </div>
                    <input id="new-sa-tools" type="text" placeholder="Tools allowlist (vd: glob, grep, file_editor, lsp — để trống = tất cả)" class="w-full rounded-lg border border-lineStrong bg-panel px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                    <input id="new-sa-desc" type="text" placeholder="Mô tả vai trò ngắn gọn" class="w-full rounded-lg border border-lineStrong bg-panel px-2.5 py-1.5 text-xs text-ink placeholder-inkFaint focus:outline-none" />
                    <textarea id="new-sa-prompt" rows="2" placeholder="System prompt cho subagent..." class="w-full resize-none rounded-lg border border-lineStrong bg-panel px-2.5 py-1.5 text-xs text-ink placeholder-inkFaint focus:outline-none"></textarea>
                    <div class="flex justify-end gap-2">
                      <button type="button" id="cancel-sa-btn" class="rounded-md border border-line px-2.5 py-1 text-[11px] text-inkMuted hover:text-ink">Hủy</button>
                      <button type="button" id="confirm-sa-btn" class="rounded-md bg-ink px-2.5 py-1 text-[11px] font-semibold text-canvas hover:bg-neutral-300">Lưu Subagent</button>
                    </div>
                  </div>` : `
                  <button type="button" id="open-add-sa-btn" class="w-full rounded-lg border border-dashed border-lineStrong py-1.5 text-xs text-inkMuted hover:bg-hover hover:text-ink transition">+ Thêm Subagent</button>`}
              </div>` : ''}
            </div>
            <div class="rounded-xl border border-line bg-panel p-4 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <div class="font-medium text-ink">Agent Skills (SKILL.md + Zip Vetting)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Tự quét an toàn trước khi nạp skill từ file .zip hoặc thư mục skills/.</div>
                </div>
                <button type="button" id="import-skill-zip-btn" class="whitespace-nowrap rounded-lg border border-lineStrong bg-elevated px-2.5 py-1 text-[11px] font-medium text-ink hover:bg-hover transition">+ Import .zip</button>
              </div>
              ${state.skillError ? `<div class="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-[11px] text-rose-300">${esc(state.skillError)}</div>` : ''}
              <div class="space-y-1.5">
                ${state.skills.length
                  ? state.skills.map((sk) => `
                    <div class="flex items-start justify-between gap-2 rounded-lg border border-line bg-elevated p-2.5">
                      <div class="min-w-0 flex-1">
                        <div class="flex flex-wrap items-center gap-1.5">
                          <span class="font-mono text-xs font-semibold text-ink">${esc(sk.name)}</span>
                          <span class="rounded border border-line bg-panel px-1.5 py-0.5 font-mono text-[9.5px] uppercase text-inkMuted">${esc(sk.source || 'local')}</span>
                        </div>
                        <p class="mt-0.5 text-[11px] leading-snug text-inkMuted">${esc(sk.description || '')}</p>
                      </div>
                      ${sk.removable ? `<button type="button" data-del-skill="${esc(sk.name)}" class="del-skill-btn shrink-0 rounded p-1 text-inkFaint hover:text-rose-400" title="Xóa skill">×</button>` : ''}
                    </div>`).join('')
                  : '<div class="rounded-lg border border-dashed border-line px-3 py-2.5 text-center text-[11px] text-inkFaint">Chưa có skill nào. Nhấn "+ Import .zip" để thêm.</div>'}
              </div>
            </div>`;
        } else if (tab === 'verify') {
          html = `
            <div class="space-y-2">
              <div class="font-medium text-ink">Confirmation Mode (Permission Policy)</div>
              <div class="grid gap-2 sm:grid-cols-2">
                <button type="button" data-set-policy="ask" class="set-policy-btn rounded-xl border ${state.policy==='ask'?'border-neutral-400 bg-hover':'border-line bg-panel'} p-3 text-left transition">
                  <div class="font-medium text-ink">Safe (Ask shell)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Hỏi Allow/Deny trước khi chạy lệnh shell.</div>
                </button>
                <button type="button" data-set-policy="auto" class="set-policy-btn rounded-xl border ${state.policy==='auto'?'border-neutral-400 bg-hover':'border-line bg-panel'} p-3 text-left transition">
                  <div class="font-medium text-ink">Auto-allow</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Tự động thực thi tool không dừng hỏi.</div>
                </button>
              </div>
            </div>
            <label class="block space-y-1.5">
              <span class="font-medium text-ink">Security Analyzer</span>
              ${customSelectBtn('securityAnalyzer', d.securityAnalyzer === 'strict' ? 'Strict (Fail-Closed)' : d.securityAnalyzer === 'none' ? 'None' : 'LLM Risk Analyzer (mặc định)')}
            </label>
            <div class="rounded-xl border border-line bg-panel p-4 space-y-3">
              <div class="flex items-center justify-between">
                <div>
                  <div class="font-medium text-ink">TestGateVerifier (Gow)</div>
                  <div class="text-[11px] text-inkMuted mt-0.5">Chỉ chốt câu trả lời cuối khi các lệnh kiểm thử exit 0.</div>
                </div>
                <input type="checkbox" data-sfield="criticEnabled" ${d.criticEnabled?'checked':''} class="h-4 w-4 accent-white cursor-pointer" />
              </div>
              <div class="grid gap-3 pt-2 border-t border-line sm:grid-cols-3">
                <label class="space-y-1 sm:col-span-2">
                  <span class="text-[11px] text-inkMuted">Gate commands</span>
                  <input type="text" data-sfield="criticCommands" value="${esc(d.criticCommands)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                </label>
                <label class="space-y-1">
                  <span class="text-[11px] text-inkMuted">Max Retries</span>
                  <input type="number" data-sfield="maxVerificationRetries" value="${esc(d.maxVerificationRetries)}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink focus:outline-none" />
                </label>
              </div>
            </div>`;
        } else if (tab === 'runtime') {
          html = `
            <div class="grid gap-4 sm:grid-cols-2">
              <label class="space-y-1.5">
                <span class="font-medium text-ink">Max Iterations</span>
                <input type="number" data-sfield="maxIterations" value="${esc(d.maxIterations)}" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-2 font-mono text-xs text-ink focus:outline-none" />
              </label>
              <label class="space-y-1.5">
                <span class="font-medium text-ink">Default Budget / Run (USD)</span>
                <input type="text" data-sfield="maxBudgetUsd" value="${esc(d.maxBudgetUsd)}" placeholder="để trống = không giới hạn" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-2 font-mono text-xs text-ink focus:outline-none" />
              </label>
            </div>
            <div class="space-y-2 border-t border-line pt-4">
              <span class="font-medium text-ink">Default Runtime</span>
              <div class="grid grid-cols-3 gap-2">
                ${['local','worktree','docker'].map((m) => `
                  <button type="button" data-rt="${m}" class="rt-btn rounded-lg border px-3 py-2 text-xs font-medium capitalize transition ${d.runtimeMode===m?'border-neutral-400 bg-hover text-ink':'border-line bg-panel text-inkMuted hover:text-ink'}">${m}</button>
                `).join('')}
              </div>
              ${d.runtimeMode==='worktree' ? `
                <div class="grid gap-3 pt-2 sm:grid-cols-2">
                  <label class="space-y-1"><span class="text-[11px] text-inkMuted">Create worktree from</span><input type="text" data-sfield="worktreeBase" value="${esc(d.worktreeBase)}" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-1.5 font-mono text-xs text-ink" /></label>
                  <label class="space-y-1"><span class="text-[11px] text-inkMuted">Branch prefix</span><input type="text" data-sfield="worktreePrefix" value="${esc(d.worktreePrefix)}" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-1.5 font-mono text-xs text-ink" /></label>
                </div>` : ''}
              ${d.runtimeMode==='docker' ? `
                <div class="space-y-2.5 pt-2">
                  <label class="block space-y-1"><span class="text-[11px] text-inkMuted">Docker Image</span><input type="text" data-sfield="dockerImage" value="${esc(d.dockerImage || 'python:3.12-slim')}" placeholder="python:3.12-slim" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-1.5 font-mono text-xs text-ink" /></label>
                  <div class="grid gap-3 sm:grid-cols-2">
                    <label class="space-y-1"><span class="text-[11px] text-inkMuted">CPU limit</span><input type="text" data-sfield="dockerCpu" value="${esc(d.dockerCpu)}" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-1.5 font-mono text-xs text-ink" /></label>
                    <label class="space-y-1"><span class="text-[11px] text-inkMuted">Memory limit</span><input type="text" data-sfield="dockerMem" value="${esc(d.dockerMem)}" class="w-full rounded-lg border border-lineStrong bg-panel px-3 py-1.5 font-mono text-xs text-ink" /></label>
                  </div>
                </div>` : ''}
            </div>`;
        } else if (tab === 'integrations') {
          const intIcons = {
            github: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg>',
            gitlab: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="m22 13.3-10 7.7-10-7.7 3-9.3 3.2 6h7.6L19 4z"/></svg>',
            telegram: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>',
            slack: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M6 12h12"/><path d="M12 6v12"/><rect x="4" y="4" width="16" height="16" rx="4"/></svg>',
            discord: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
            linear: '<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="m5.5 14.5 9-9"/><path d="m8.5 18 9.5-9.5"/></svg>',
          };
          html = `
            <div class="space-y-2.5">
              ${state.integrations.map((it) => {
                const isEditing = state.editingIntegration === it.id;
                const itst = state.integrationTestStatus[it.id];
                return `
                  <div class="rounded-xl border ${it.connected ? 'border-emerald-500/30' : 'border-line'} bg-panel p-3.5 space-y-2.5">
                    <div class="flex items-start justify-between gap-3">
                      <div class="flex items-start gap-3 min-w-0">
                        <span class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-elevated text-inkMuted">${intIcons[it.id] || ''}</span>
                        <div class="min-w-0">
                          <div class="flex flex-wrap items-center gap-2">
                            <span class="text-xs font-semibold text-ink">${esc(it.name)}</span>
                            ${it.connected
                              ? '<span class="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 px-2 py-0.5 font-mono text-[10px] text-emerald-300"><span class="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>Đã liên kết</span>'
                              : '<span class="rounded-full border border-line px-2 py-0.5 font-mono text-[10px] text-inkFaint">Chưa kết nối</span>'}
                          </div>
                          <p class="mt-0.5 text-[11px] text-inkMuted leading-snug">${esc(it.desc)}</p>
                          ${it.connected && it.detail ? `<div class="mt-1 font-mono text-[10px] text-inkFaint truncate">${esc(it.detail)}</div>` : ''}
                        </div>
                      </div>
                      <div class="flex shrink-0 items-center gap-1.5">
                        ${it.connected
                          ? `<button type="button" data-test-int="${it.id}" class="int-test-btn whitespace-nowrap rounded-lg border border-line px-2 py-1 text-[11px] text-inkMuted hover:bg-hover hover:text-ink transition" ${itst && itst.testing ? 'disabled' : ''}>${itst && itst.testing ? '...' : 'Test'}</button>
                             <button type="button" data-disc-int="${it.id}" class="int-disc-btn whitespace-nowrap rounded-lg border border-line px-2.5 py-1 text-[11px] text-inkMuted hover:border-rose-500/40 hover:text-rose-300 transition">Ngắt</button>`
                          : `<button type="button" data-edit-int="${it.id}" class="int-edit-btn whitespace-nowrap rounded-lg border border-lineStrong bg-elevated px-2.5 py-1 text-[11px] font-medium text-ink hover:bg-hover transition">${isEditing ? 'Đóng' : 'Liên kết'}</button>`}
                      </div>
                    </div>
                    ${itst && !itst.testing ? `
                      <div class="rounded border px-2 py-1 font-mono text-[10px] ${itst.ok ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300' : 'border-rose-500/30 bg-rose-500/10 text-rose-300'}">
                        ${itst.ok ? `OK · ${esc(itst.detail || 'Connected')}` : esc(itst.error || 'Connection test failed')}
                      </div>` : ''}
                    ${isEditing ? `
                      <div class="flex flex-col gap-2 border-t border-line pt-2.5 sm:flex-row">
                        <input id="int-token-${it.id}" type="password" placeholder="${esc(it.placeholder)}" class="flex-1 rounded-lg border border-lineStrong bg-elevated px-3 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                        <button type="button" data-test-int="${it.id}" class="int-test-btn whitespace-nowrap rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 text-xs text-inkMuted hover:text-ink transition" ${itst && itst.testing ? 'disabled' : ''}>Test</button>
                        <button type="button" data-save-int="${it.id}" class="int-save-btn whitespace-nowrap rounded-lg bg-ink px-3 py-1.5 text-xs font-semibold text-canvas hover:bg-neutral-300 transition">Lưu &amp; Kết nối</button>
                      </div>` : ''}
                  </div>`;
              }).join('')}
            </div>`;
        } else {
          html = `
            <div class="space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <span class="font-medium text-ink">MCP Servers (Fail-Closed)</span>
                  <div class="text-[10.5px] text-inkFaint">deny-by-default · stdio / sse / http</div>
                </div>
                <button type="button" id="open-add-mcp-btn" class="whitespace-nowrap rounded-lg border border-lineStrong bg-panel px-2.5 py-1 text-[11px] font-medium text-ink hover:bg-hover transition">+ Thêm MCP</button>
              </div>
              ${state.showAddMcp ? `
                <div class="space-y-2.5 rounded-xl border border-lineStrong bg-panel p-3.5">
                  <div class="grid gap-2 sm:grid-cols-2">
                    <input id="new-mcp-name" type="text" placeholder="Tên server (vd: notion-mcp)" class="rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                    ${customSelectBtn('mcpTransport', state.newMcpTransport, true, true, 'bg-elevated')}
                  </div>
                  <input id="new-mcp-endpoint" type="text" placeholder="${state.newMcpTransport === 'stdio' ? 'Lệnh chạy (vd: npx @modelcontextprotocol/server-memory)' : 'Endpoint URL (vd: https://mcp.example.com/sse)'}" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                  <input id="new-mcp-scope" type="text" placeholder="Scope quyền (vd: read_only, search)" class="w-full rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                  <div class="flex justify-end gap-2">
                    <button type="button" id="cancel-mcp-btn" class="rounded-lg border border-line px-2.5 py-1 text-[11px] text-inkMuted hover:text-ink">Hủy</button>
                    <button type="button" id="confirm-mcp-btn" class="rounded-lg bg-ink px-3 py-1 text-[11px] font-semibold text-canvas hover:bg-neutral-300">Lưu Server</button>
                  </div>
                </div>` : ''}
              <div class="space-y-1.5">
                ${state.mcpServers.map((m, i) => {
                  const tst = state.mcpTestStatus[m.name];
                  return `
                  <div class="rounded-xl border border-line bg-panel px-3 py-2.5 space-y-1.5">
                    <div class="flex items-start justify-between gap-2">
                      <div class="min-w-0 flex-1">
                        <div class="flex flex-wrap items-center gap-1.5">
                          <span class="font-mono text-xs font-semibold text-ink">${esc(m.name)}</span>
                          <span class="rounded border border-line bg-elevated px-1.5 py-0.5 font-mono text-[9.5px] uppercase text-inkMuted">${esc(m.transport || 'stdio')}</span>
                        </div>
                        ${m.endpoint ? `<div class="mt-0.5 truncate font-mono text-[10px] text-inkFaint">${esc(m.endpoint)}</div>` : ''}
                        <div class="mt-0.5 text-[10.5px] text-inkFaint">scope: ${esc(m.scope)}</div>
                      </div>
                      <div class="flex shrink-0 items-center gap-1.5">
                        <button type="button" data-test-mcp="${i}" class="mcp-test rounded-md border border-line px-2 py-0.5 text-[10px] text-inkMuted hover:bg-hover hover:text-ink transition" ${tst && tst.testing ? 'disabled' : ''}>${tst && tst.testing ? '...' : 'Test'}</button>
                        <button type="button" data-toggle-mcp="${i}" class="mcp-toggle rounded-md border px-2 py-0.5 font-mono text-[10.5px] transition ${m.enabled?'border-emerald-500/40 bg-emerald-500/10 text-emerald-300':'border-line text-inkFaint hover:text-ink'}">${m.enabled?'ON':'OFF'}</button>
                        <button type="button" data-del-mcp="${i}" class="mcp-del rounded p-1 text-inkFaint hover:text-rose-400" title="Xóa MCP server">×</button>
                      </div>
                    </div>
                    ${tst && !tst.testing ? `
                      <div class="rounded border px-2 py-1 font-mono text-[10px] ${tst.ok ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300' : 'border-rose-500/30 bg-rose-500/10 text-rose-300'}">
                        ${tst.ok
                          ? `OK · ${esc(String(tst.count || 0))} tools${Array.isArray(tst.tools) && tst.tools.length ? `: ${esc(tst.tools.slice(0, 6).join(', '))}` : ''}`
                          : esc(tst.error || 'Lỗi kết nối MCP')}
                      </div>` : ''}
                  </div>`;
                }).join('')}
              </div>
            </div>
            <div class="space-y-2 border-t border-line pt-4">
              <div class="flex items-center justify-between">
                <span class="font-medium text-ink">Secrets Vault (env vars)</span>
                <button type="button" id="add-secret-btn" class="rounded border border-line bg-panel px-2 py-0.5 text-[11px] text-inkMuted hover:text-ink">+ Thêm</button>
              </div>
              ${state.showAddSecret ? `
                <div class="space-y-2 rounded-xl border border-lineStrong bg-panel p-3">
                  <div class="grid gap-2 sm:grid-cols-2">
                    <input id="new-secret-name" type="text" placeholder="TÊN_BIẾN (vd: GROQ_API_KEY)" class="rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                    <input id="new-secret-value" type="password" placeholder="Giá trị secret..." class="rounded-lg border border-lineStrong bg-elevated px-2.5 py-1.5 font-mono text-xs text-ink placeholder-inkFaint focus:outline-none" />
                  </div>
                  <div class="flex justify-end gap-2">
                    <button type="button" id="cancel-secret-btn" class="rounded-md border border-line px-2.5 py-1 text-[11px] text-inkMuted hover:text-ink">Hủy</button>
                    <button type="button" id="confirm-secret-btn" class="rounded-md bg-ink px-2.5 py-1 text-[11px] font-semibold text-canvas hover:bg-neutral-300">Lưu Secret</button>
                  </div>
                </div>` : ''}
              <div class="space-y-1.5">
                ${state.secrets.map((sec, i) => `
                  <div class="flex items-center justify-between rounded-lg border border-line bg-panel px-3 py-2 font-mono text-[11px]">
                    <span class="text-neutral-200">${esc(sec.name)}</span>
                    <div class="flex items-center gap-2">
                      <span class="text-inkFaint">${esc(sec.value)}</span>
                      <button type="button" data-del-secret="${i}" class="del-secret-btn text-inkFaint hover:text-rose-400">×</button>
                    </div>
                  </div>`).join('')}
              </div>
            </div>`;
        }

        $('settings-body').innerHTML = html;
        if (window.lucide) window.lucide.createIcons();
      }

      let settingsCloseTimer = null;
      function openSettings(open, tab = null) {
        const m = $('settings-modal');
        if (settingsCloseTimer) { clearTimeout(settingsCloseTimer); settingsCloseTimer = null; }
        if (open) {
          if (tab) state.settingsTab = tab;
          settingsDraft = { ...state.settings };
          updateSettingsDirty(false);
          renderSettingsBody();
          if (state.settingsTab === 'agent') loadMemorySummary();
          m.classList.remove('hidden');
          m.classList.add('flex');
          requestAnimationFrame(() => {
            requestAnimationFrame(() => m.classList.add('is-open'));
          });
        } else {
          m.classList.remove('is-open');
          settingsCloseTimer = setTimeout(() => {
            m.classList.add('hidden');
            m.classList.remove('flex');
            settingsCloseTimer = null;
          }, 180);
        }
      }



  // --- src/palette.js ---
// Command Palette (Ctrl/Cmd+K), Semantic Search, Analytics/Replay, Background Jobs & Hooks Modal
      function ensureProOverlayRoot() {
        let el = document.getElementById('gow-pro-overlay');
        if (!el) {
          el = document.createElement('div');
          el.id = 'gow-pro-overlay';
          el.className = 'fixed inset-0 z-50 hidden items-start justify-center bg-black/70 backdrop-blur-xs p-4 pt-16';
          el.addEventListener('click', (e) => {
            if (e.target === el) closeProOverlay();
          });
          document.body.appendChild(el);
        }
        return el;
      }

      function closeProOverlay() {
        const el = document.getElementById('gow-pro-overlay');
        if (el) {
          el.classList.add('hidden');
          el.classList.remove('flex');
          el.innerHTML = '';
        }
      }

      function openCommandPalette() {
        const root = ensureProOverlayRoot();
        const actions = [
          { id: 'search', label: 'Semantic Code Search (AST + FTS5 + Cosine)', hint: 'Tìm code theo ngữ nghĩa', run: () => openSemanticSearchModal() },
          { id: 'jobs', label: 'Background Jobs (Parallel Worktree Queue)', hint: 'Giao task chạy nền song song', run: () => openBackgroundJobsModal() },
          { id: 'analytics', label: 'Cost & Token Analytics Dashboard', hint: 'Thống kê model, cache, subagent', run: () => openAnalyticsModal() },
          { id: 'export-html', label: 'Export Interactive HTML Replay', hint: 'Tải file replay HTML offline cho phiên hiện tại', run: () => { closeProOverlay(); downloadSessionExport(cur().id, 'html').then(() => toast('Đã tải Gow HTML Replay')).catch((e) => toast(e.message)); } },
          { id: 'export-md', label: 'Export Session Markdown (.md)', hint: 'Xuất biên bản hội thoại Markdown', run: () => { closeProOverlay(); downloadSessionExport(cur().id, 'markdown').then(() => toast('Đã tải Markdown')).catch((e) => toast(e.message)); } },
          { id: 'hooks', label: 'Repo Lifecycle Hooks (.gow/hooks.json)', hint: 'PreToolUse / PostToolUse / OnTurnEnd', run: () => openHooksModal() },
          { id: 'review-pr', label: 'Automated PR / Diff Review Bot', hint: 'Quét bảo mật + review diff hiện tại', run: () => openPrReviewModal() },
          { id: 'split-diff', label: `Toggle Diff View (${state.diffSplitMode ? 'Unified' : 'Side-by-Side'})`, hint: 'Đổi kiểu hiển thị Diff', run: () => { state.diffSplitMode = !state.diffSplitMode; closeProOverlay(); switchPanelTab('changes'); renderWorkspacePanel(); } },
          { id: 'settings', label: 'Open Settings', hint: 'Model, Fallback Chain, Subagents, MCP', run: () => { closeProOverlay(); openSettings('models'); } },
          { id: 'new-session', label: 'New Session', hint: 'Tạo phiên hội thoại mới', run: () => { closeProOverlay(); $('new-session-btn')?.click(); } },
        ];
        const sessionItems = (state.sessions || []).slice(0, 8).map((s) => ({
          id: `sess-${s.id}`,
          label: `Session: ${s.title || s.id}`,
          hint: `${s.model || ''} · ${(s.tokens || 0).toLocaleString()} tok`,
          run: () => {
            closeProOverlay();
            state.activeSessionId = s.id;
            renderAll();
          },
        }));
        const allItems = [...actions, ...sessionItems];

        root.innerHTML = `<div class="w-full max-w-xl overflow-hidden rounded-2xl border border-lineStrong bg-panel shadow-2xl">
          <div class="flex items-center gap-2 border-b border-line px-4 py-3">
            <span class="font-mono text-xs text-inkFaint">⌘K</span>
            <input id="cmd-palette-input" type="text" placeholder="Tìm lệnh, Semantic Search, Background Jobs, Analytics, phiên..." class="w-full bg-transparent text-sm text-ink placeholder-inkFaint focus:outline-none" />
            <button type="button" id="cmd-palette-close" class="rounded border border-line px-1.5 py-0.5 text-[10px] text-inkMuted hover:text-ink">ESC</button>
          </div>
          <div id="cmd-palette-list" class="max-h-96 overflow-y-auto p-2 space-y-1"></div>
        </div>`;
        root.classList.remove('hidden');
        root.classList.add('flex');

        const input = document.getElementById('cmd-palette-input');
        const listEl = document.getElementById('cmd-palette-list');
        let selectedIdx = 0;
        let filtered = allItems;

        function renderList() {
          const q = (input.value || '').trim().toLowerCase();
          filtered = q
            ? allItems.filter((it) => `${it.label} ${it.hint}`.toLowerCase().includes(q))
            : allItems;
          selectedIdx = Math.min(selectedIdx, Math.max(0, filtered.length - 1));
          listEl.innerHTML = filtered.length
            ? filtered
                .map(
                  (it, idx) => `<button type="button" data-cmd-idx="${idx}" class="cmd-item flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-xs transition ${
                    idx === selectedIdx ? 'bg-hover text-ink' : 'text-inkMuted hover:bg-hover/60 hover:text-ink'
                  }">
                    <span class="font-medium truncate">${esc(it.label)}</span>
                    <span class="text-[10.5px] text-inkFaint shrink-0">${esc(it.hint)}</span>
                  </button>`
                )
                .join('')
            : '<div class="px-3 py-6 text-center text-xs text-inkFaint">Không tìm thấy lệnh phù hợp.</div>';
        }

        listEl.addEventListener('click', (e) => {
          const btn = e.target.closest('.cmd-item');
          if (!btn) return;
          const idx = Number(btn.getAttribute('data-cmd-idx'));
          if (filtered[idx]) filtered[idx].run();
        });
        input.addEventListener('input', () => {
          selectedIdx = 0;
          renderList();
        });
        input.addEventListener('keydown', (e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            selectedIdx = Math.min(filtered.length - 1, selectedIdx + 1);
            renderList();
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            selectedIdx = Math.max(0, selectedIdx - 1);
            renderList();
          } else if (e.key === 'Enter' && filtered[selectedIdx]) {
            e.preventDefault();
            filtered[selectedIdx].run();
          } else if (e.key === 'Escape') {
            closeProOverlay();
          }
        });
        document.getElementById('cmd-palette-close')?.addEventListener('click', closeProOverlay);
        renderList();
        requestAnimationFrame(() => input.focus());
      }

      async function openAnalyticsModal() {
        const root = ensureProOverlayRoot();
        root.innerHTML = `<div class="w-full max-w-2xl rounded-2xl border border-lineStrong bg-panel p-5 shadow-2xl space-y-4">
          <div class="flex items-center justify-between"><h3 class="text-sm font-semibold text-ink">Cost & Token Analytics + Session Replay</h3><button type="button" id="pro-close" class="text-xs text-inkMuted hover:text-ink">Đóng</button></div>
          <div id="analytics-body" class="text-xs text-inkMuted">Đang tải dữ liệu thống kê...</div>
        </div>`;
        root.classList.remove('hidden');
        root.classList.add('flex');
        document.getElementById('pro-close')?.addEventListener('click', closeProOverlay);
        try {
          const data = await fetchAnalytics();
          const s = data.summary || {};
          const cachePct = Math.round((s.cacheHitRatio || 0) * 100);
          const modelRows = (data.byModel || [])
            .map((m) => `<tr class="border-t border-line/50"><td class="py-1.5 font-mono text-ink">${esc(m.model)}</td><td class="py-1.5 text-right">${m.sessions}</td><td class="py-1.5 text-right">${(m.tokens || 0).toLocaleString()}</td><td class="py-1.5 text-right text-emerald-300">${(m.cachedTokens || 0).toLocaleString()}</td><td class="py-1.5 text-right">$${Number(m.costUsd || 0).toFixed(4)}</td></tr>`)
            .join('');
          const saRows = (data.bySubagent || [])
            .map((a) => `<span class="inline-flex items-center gap-1 rounded-full border border-line bg-elevated px-2.5 py-0.5 text-[11px]">@${esc(a.name)} · ${a.runs} runs · $${Number(a.costUsd || 0).toFixed(4)}</span>`)
            .join('');
          document.getElementById('analytics-body').innerHTML = `
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
              <div class="rounded-xl border border-line bg-elevated p-3"><div class="text-[10.5px] text-inkFaint">Sessions</div><div class="mt-1 text-base font-semibold text-ink">${s.totalSessions || 0}</div></div>
              <div class="rounded-xl border border-line bg-elevated p-3"><div class="text-[10.5px] text-inkFaint">Total Tokens</div><div class="mt-1 text-base font-semibold text-ink">${(s.totalTokens || 0).toLocaleString()}</div></div>
              <div class="rounded-xl border border-line bg-elevated p-3"><div class="text-[10.5px] text-inkFaint">Prompt Cache Hit</div><div class="mt-1 text-base font-semibold text-emerald-300">${cachePct}%</div></div>
              <div class="rounded-xl border border-line bg-elevated p-3"><div class="text-[10.5px] text-inkFaint">Total Cost</div><div class="mt-1 text-base font-semibold text-amber-300">$${Number(s.totalCostUsd || 0).toFixed(4)}</div></div>
            </div>
            <div class="mt-4 overflow-x-auto rounded-xl border border-line bg-elevated p-3">
              <div class="mb-2 text-[11px] font-medium text-ink">Breakdown by Model</div>
              <table class="w-full text-[11px]"><thead><tr class="text-inkFaint"><th class="text-left pb-1">Model</th><th class="text-right pb-1">Sessions</th><th class="text-right pb-1">Tokens</th><th class="text-right pb-1">Cached</th><th class="text-right pb-1">Cost</th></tr></thead><tbody>${modelRows || '<tr><td colspan="5" class="py-2 text-inkFaint">Chưa có dữ liệu.</td></tr>'}</tbody></table>
            </div>
            ${saRows ? `<div class="mt-3 flex flex-wrap gap-1.5">${saRows}</div>` : ''}
            <div class="mt-4 flex flex-wrap items-center justify-end gap-2">
              <button type="button" id="exp-md-btn" class="rounded-lg border border-line bg-elevated px-3 py-1.5 text-xs text-ink hover:border-lineStrong">Export Markdown (.md)</button>
              <button type="button" id="exp-html-btn" class="rounded-lg bg-ink px-3 py-1.5 text-xs font-semibold text-canvas hover:bg-neutral-300">Export HTML Replay</button>
            </div>`;
          document.getElementById('exp-md-btn')?.addEventListener('click', () => downloadSessionExport(cur().id, 'markdown').then(() => toast('Đã tải Markdown')));
          document.getElementById('exp-html-btn')?.addEventListener('click', () => downloadSessionExport(cur().id, 'html').then(() => toast('Đã tải HTML Replay')));
        } catch (err) {
          document.getElementById('analytics-body').textContent = `Lỗi tải analytics: ${err.message}`;
        }
      }

      function openSemanticSearchModal() {
        const root = ensureProOverlayRoot();
        root.innerHTML = `<div class="w-full max-w-2xl rounded-2xl border border-lineStrong bg-panel p-5 shadow-2xl space-y-3">
          <div class="flex items-center justify-between"><h3 class="text-sm font-semibold text-ink">Semantic Code Search (AST + SQLite FTS5 + Cosine)</h3><button type="button" id="pro-close" class="text-xs text-inkMuted hover:text-ink">Đóng</button></div>
          <div class="flex gap-2">
            <input id="sem-q" type="text" placeholder="Ví dụ: authentication RBAC token verification..." class="flex-1 rounded-lg border border-lineStrong bg-elevated px-3 py-2 text-xs text-ink focus:outline-none" />
            <button type="button" id="sem-go" class="rounded-lg bg-ink px-3 py-2 text-xs font-semibold text-canvas">Tìm</button>
            <button type="button" id="sem-reindex" class="rounded-lg border border-line bg-elevated px-2.5 py-2 text-xs text-inkMuted hover:text-ink">Reindex</button>
          </div>
          <div id="sem-results" class="max-h-96 overflow-y-auto space-y-2 text-xs text-inkMuted">Nhập câu hỏi ngữ nghĩa hoặc tên khái niệm để tìm nhanh trong toàn bộ repo.</div>
        </div>`;
        root.classList.remove('hidden');
        root.classList.add('flex');
        document.getElementById('pro-close')?.addEventListener('click', closeProOverlay);
        const qInput = document.getElementById('sem-q');
        const resEl = document.getElementById('sem-results');

        async function runSearch() {
          const q = (qInput.value || '').trim();
          if (!q) return;
          resEl.innerHTML = '<div class="py-4 text-center">Đang tìm kiếm...</div>';
          try {
            const data = await semanticSearchWorkspace(q, 10);
            const hits = data.results || [];
            resEl.innerHTML = hits.length
              ? hits
                  .map(
                    (h) => `<div class="rounded-xl border border-line bg-elevated p-3 space-y-1">
                      <div class="flex items-center justify-between gap-2">
                        <span class="font-mono text-sky-300 truncate">${esc(h.path)}:${h.startLine}-${h.endLine} · ${esc(h.symbol)}</span>
                        <div class="flex items-center gap-1.5 shrink-0">
                          <span class="rounded bg-panel px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">${h.score}</span>
                          <button type="button" data-sem-attach="${esc(h.path)}" class="sem-attach rounded border border-line px-2 py-0.5 text-[10px] text-ink hover:bg-hover">+@context</button>
                        </div>
                      </div>
                      <pre class="max-h-28 overflow-auto rounded bg-rail p-2 font-mono text-[10.5px] text-neutral-300">${esc(h.snippet)}</pre>
                    </div>`
                  )
                  .join('')
              : '<div class="py-6 text-center text-inkFaint">Không tìm thấy kết quả phù hợp.</div>';
          } catch (err) {
            resEl.textContent = `Lỗi tìm kiếm: ${err.message}`;
          }
        }
        resEl.addEventListener('click', (e) => {
          const btn = e.target.closest('.sem-attach');
          if (!btn) return;
          attachFile(btn.getAttribute('data-sem-attach'));
        });
        document.getElementById('sem-go')?.addEventListener('click', runSearch);
        qInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') runSearch(); });
        document.getElementById('sem-reindex')?.addEventListener('click', async () => {
          const stats = await reindexSemanticSearch(true);
          toast(`Đã reindex ${stats.totalChunks || 0} chunks`);
        });
        requestAnimationFrame(() => qInput.focus());
      }

      async function openBackgroundJobsModal() {
        const root = ensureProOverlayRoot();
        root.innerHTML = `<div class="w-full max-w-2xl rounded-2xl border border-lineStrong bg-panel p-5 shadow-2xl space-y-3">
          <div class="flex items-center justify-between"><h3 class="text-sm font-semibold text-ink">Background Autonomous Jobs (Multi-Worktree Queue)</h3><button type="button" id="pro-close" class="text-xs text-inkMuted hover:text-ink">Đóng</button></div>
          <div class="rounded-xl border border-line bg-elevated p-3 space-y-2">
            <input id="bg-title" type="text" placeholder="Tiêu đề ngắn (tùy chọn)..." class="w-full rounded-md border border-lineStrong bg-panel px-2.5 py-1.5 text-xs text-ink focus:outline-none" />
            <textarea id="bg-prompt" rows="2" placeholder="Mô tả tác vụ để Agent chạy ngầm trên git worktree riêng..." class="w-full rounded-md border border-lineStrong bg-panel p-2 text-xs text-ink focus:outline-none"></textarea>
            <div class="flex items-center justify-between text-[11px] text-inkMuted">
              <div class="flex gap-3">
                <label class="inline-flex items-center gap-1"><input id="bg-wt" type="checkbox" checked class="accent-white" /> Isolated Worktree</label>
                <label class="inline-flex items-center gap-1"><input id="bg-pr" type="checkbox" class="accent-white" /> Auto PR</label>
              </div>
              <button type="button" id="bg-enqueue" class="rounded-md bg-ink px-3 py-1 text-xs font-semibold text-canvas">+ Chạy nền</button>
            </div>
          </div>
          <div id="bg-jobs-list" class="max-h-80 overflow-y-auto space-y-2 text-xs text-inkMuted">Đang tải hàng đợi...</div>
        </div>`;
        root.classList.remove('hidden');
        root.classList.add('flex');
        document.getElementById('pro-close')?.addEventListener('click', closeProOverlay);

        async function refreshJobs() {
          const listEl = document.getElementById('bg-jobs-list');
          if (!listEl) return;
          try {
            const data = await fetchBackgroundJobs();
            const jobs = data.jobs || [];
            listEl.innerHTML = jobs.length
              ? jobs
                  .map(
                    (j) => `<div class="rounded-xl border border-line bg-elevated p-3 space-y-1">
                      <div class="flex items-center justify-between gap-2">
                        <span class="font-medium text-ink truncate">${esc(j.title)}</span>
                        <div class="flex items-center gap-1.5 shrink-0">
                          <span class="rounded-full border border-line bg-panel px-2 py-0.5 font-mono text-[10px]">${esc(j.status)}</span>
                          ${j.status === 'running' || j.status === 'queued' ? `<button type="button" data-job-cancel="${esc(j.id)}" class="job-cancel rounded border border-amber-500/40 px-1.5 py-0.5 text-[10px] text-amber-300">Hủy</button>` : ''}
                          <button type="button" data-job-del="${esc(j.id)}" class="job-del rounded border border-line px-1.5 py-0.5 text-[10px] text-inkMuted hover:text-rose-300">Xóa</button>
                        </div>
                      </div>
                      <div class="font-mono text-[10.5px] text-inkFaint">${esc(j.id)}${j.branch ? ` · branch: ${esc(j.branch)}` : ''} · ${(j.tokens || 0).toLocaleString()} tok</div>
                      ${j.summary ? `<div class="text-[11px] text-neutral-300 line-clamp-3">${esc(j.summary)}</div>` : ''}
                      ${j.error ? `<div class="text-[11px] text-rose-300">${esc(j.error)}</div>` : ''}
                    </div>`
                  )
                  .join('')
              : '<div class="py-6 text-center text-inkFaint">Chưa có background job nào.</div>';
          } catch (err) {
            listEl.textContent = `Lỗi tải jobs: ${err.message}`;
          }
        }
        document.getElementById('bg-enqueue')?.addEventListener('click', async () => {
          const prompt = (document.getElementById('bg-prompt')?.value || '').trim();
          const title = (document.getElementById('bg-title')?.value || '').trim();
          if (!prompt) return toast('Nhập prompt cho background job');
          await createBackgroundJob({
            prompt,
            title,
            useWorktree: Boolean(document.getElementById('bg-wt')?.checked),
            autoPr: Boolean(document.getElementById('bg-pr')?.checked),
          });
          document.getElementById('bg-prompt').value = '';
          toast('Đã đưa tác vụ vào hàng đợi chạy nền');
          refreshJobs();
        });
        document.getElementById('bg-jobs-list')?.addEventListener('click', async (e) => {
          const c = e.target.closest('.job-cancel');
          if (c) { await cancelBackgroundJob(c.getAttribute('data-job-cancel')); refreshJobs(); return; }
          const d = e.target.closest('.job-del');
          if (d) { await deleteBackgroundJob(d.getAttribute('data-job-del')); refreshJobs(); }
        });
        refreshJobs();
      }

      async function openHooksModal() {
        const root = ensureProOverlayRoot();
        root.innerHTML = `<div class="w-full max-w-2xl rounded-2xl border border-lineStrong bg-panel p-5 shadow-2xl space-y-3">
          <div class="flex items-center justify-between"><h3 class="text-sm font-semibold text-ink">Repo Lifecycle Hooks (.gow/hooks.json)</h3><button type="button" id="pro-close" class="text-xs text-inkMuted hover:text-ink">Đóng</button></div>
          <p class="text-[11px] text-inkMuted">Cấu hình lệnh shell tự chạy tại PreToolUse / PostToolUse / OnTurnEnd (dùng biến $GOW_TOOL_NAME, $GOW_FILE_PATH).</p>
          <textarea id="hooks-json-ta" rows="10" spellcheck="false" class="w-full rounded-xl border border-lineStrong bg-rail p-3 font-mono text-[11.5px] text-neutral-200 focus:outline-none"></textarea>
          <div class="flex justify-end gap-2">
            <button type="button" id="hooks-add-sample" class="rounded-lg border border-line bg-elevated px-3 py-1.5 text-xs text-inkMuted hover:text-ink">+ Mẫu ruff format</button>
            <button type="button" id="hooks-save-btn" class="rounded-lg bg-ink px-3 py-1.5 text-xs font-semibold text-canvas">Lưu .gow/hooks.json</button>
          </div>
        </div>`;
        root.classList.remove('hidden');
        root.classList.add('flex');
        document.getElementById('pro-close')?.addEventListener('click', closeProOverlay);
        const ta = document.getElementById('hooks-json-ta');
        try {
          const data = await fetchRepoHooks();
          ta.value = JSON.stringify(data.hooks || [], null, 2);
        } catch (err) {
          ta.value = '[]';
        }
        document.getElementById('hooks-add-sample')?.addEventListener('click', () => {
          let curHooks = [];
          try { curHooks = JSON.parse(ta.value || '[]'); } catch (_) {}
          curHooks.push({
            id: 'format-py',
            event: 'PostToolUse',
            matcher: 'file_editor|apply_patch',
            fileGlob: '*.py',
            command: 'ruff check --fix "$GOW_FILE_PATH" || true',
            timeoutSeconds: 15,
            blockOnNonZero: false,
            enabled: true,
          });
          ta.value = JSON.stringify(curHooks, null, 2);
        });
        document.getElementById('hooks-save-btn')?.addEventListener('click', async () => {
          try {
            const parsed = JSON.parse(ta.value || '[]');
            await saveRepoHooks(Array.isArray(parsed) ? parsed : (parsed.hooks || []));
            toast('Đã lưu .gow/hooks.json');
            closeProOverlay();
          } catch (err) {
            toast(`Lỗi lưu hooks: ${err.message}`);
          }
        });
      }

      async function openPrReviewModal() {
        const root = ensureProOverlayRoot();
        root.innerHTML = `<div class="w-full max-w-2xl rounded-2xl border border-lineStrong bg-panel p-5 shadow-2xl space-y-3">
          <div class="flex items-center justify-between"><h3 class="text-sm font-semibold text-ink">Automated PR / Diff Review Bot</h3><button type="button" id="pro-close" class="text-xs text-inkMuted hover:text-ink">Đóng</button></div>
          <div id="pr-rev-out" class="max-h-96 overflow-y-auto rounded-xl border border-line bg-rail p-3 font-mono text-[11.5px] whitespace-pre-wrap text-neutral-200">Đang phân tích git diff...</div>
        </div>`;
        root.classList.remove('hidden');
        root.classList.add('flex');
        document.getElementById('pro-close')?.addEventListener('click', closeProOverlay);
        try {
          const res = await reviewPullRequestApi({ base: 'HEAD~1', useLlm: false });
          document.getElementById('pr-rev-out').textContent = res.markdown || 'Không có thay đổi để review.';
        } catch (err) {
          document.getElementById('pr-rev-out').textContent = `Lỗi review: ${err.message}`;
        }
      }


  // --- src/app.js ---







      // -------------------- Agent Execution (Live SSE + Offline Fallback) --------------------
      function wait(ms) {
        return new Promise((resolve) => {
          const t = setTimeout(() => {
            state.timers = state.timers.filter((x) => x !== t);
            resolve();
          }, ms);
          state.timers.push(t);
        });
      }

      function cancelRun() {
        state.timers.forEach((t) => clearTimeout(t));
        state.timers = [];
        const s = cur();
        if (state.backendConnected) {
          if (state.abortController) {
            state.abortController.abort();
            state.abortController = null;
          }
          cancelSessionRun(s.id).catch(() => {});
        }
        if (state.pendingApproval) {
          state.pendingApproval.resolve('cancelled');
          state.pendingApproval = null;
        }
        state.running = false;
        s.items.forEach((it) => {
          if (it.streaming) it.streaming = false;
          if (it.status === 'running') it.status = 'denied';
        });
        s.items.push({ id: uid('sys'), kind: 'system', text: 'Đã dừng lượt chạy.' });
        emit(s, 'agent.cancelled', { reason: 'user' });
        renderAll();
      }

      async function streamText(s, fullText) {
        const msg = { id: uid('a'), kind: 'assistant', text: '', streaming: true };
        s.items.push(msg);
        renderTimeline();
        const words = fullText.split(' ');
        for (let i = 0; i < words.length; i++) {
          if (!state.running) return;
          msg.text += (i === 0 ? '' : ' ') + words[i];
          if (i % 3 === 0 || i === words.length - 1) renderTimeline();
          await wait(20);
        }
        msg.streaming = false;
        renderTimeline();
      }

      async function askApproval(s, tool, command) {
        if (state.policy === 'auto') {
          emit(s, 'permission.auto_allowed', { tool, command });
          return 'approved';
        }
        const item = { id: uid('ap'), kind: 'approval', tool, command, decision: null };
        s.items.push(item);
        emit(s, 'permission.requested', { tool, command });
        renderAll();
        return new Promise((resolve) => {
          state.pendingApproval = {
            id: item.id,
            resolve: (dec) => {
              item.decision = dec === 'approved' ? 'approved' : 'denied';
              state.pendingApproval = null;
              emit(s, dec === 'approved' ? 'permission.approved' : 'permission.denied', { tool });
              renderAll();
              resolve(dec);
            },
          };
        });
      }

      function playNotificationChime(kind = 'done') {
        if (!state.settings || !state.settings.sound) return;
        try {
          const AudioCtx = window.AudioContext || window.webkitAudioContext;
          if (!AudioCtx) return;
          const ctx = new AudioCtx();
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.type = 'sine';
          osc.frequency.value = kind === 'approval' ? 660 : 520;
          gain.gain.value = 0.04;
          osc.connect(gain);
          gain.connect(ctx.destination);
          osc.start();
          osc.stop(ctx.currentTime + 0.14);
        } catch (_) {}
      }

      function mergeServerSession(localSess, serverSess) {
        if (!serverSess) return;
        const openById = new Map((localSess.items || []).map((it) => [it.id, it.open]));
        if (serverSess.title) localSess.title = serverSess.title;
        if (typeof serverSess.tokens === 'number') localSess.tokens = serverSess.tokens;
        if (typeof serverSess.cacheReadTokens === 'number') localSess.cacheReadTokens = serverSess.cacheReadTokens;
        if (typeof serverSess.cost === 'number') localSess.cost = serverSess.cost;
        if (typeof serverSess.iterations === 'number') localSess.iterations = serverSess.iterations;
        if (typeof serverSess.maxIterations === 'number') localSess.maxIterations = serverSess.maxIterations;
        if (serverSess.gateStatus) localSess.gateStatus = serverSess.gateStatus;
        if (serverSess.runtimeMode) localSess.runtimeMode = serverSess.runtimeMode;
        if (Object.prototype.hasOwnProperty.call(serverSess, 'worktreeBranch')) {
          localSess.worktreeBranch = serverSess.worktreeBranch || null;
        }
        if (Array.isArray(serverSess.plan)) localSess.plan = serverSess.plan;
        if (Array.isArray(serverSess.diffs)) localSess.diffs = serverSess.diffs;
        if (Array.isArray(serverSess.events)) localSess.events = serverSess.events;
        if (Array.isArray(serverSess.items)) {
          localSess.items = serverSess.items.map((it) =>
            openById.has(it.id) ? { ...it, open: openById.get(it.id) } : it
          );
        }
        const pendingAp = (localSess.items || []).find((it) => it.kind === 'approval' && !it.decision);
        if (pendingAp && (!state.pendingApproval || state.pendingApproval.id !== pendingAp.id)) {
          state.pendingApproval = {
            id: pendingAp.id,
            resolve: (dec) => {
              if (dec === 'cancelled') return;
              const normalized = dec === 'approved' ? 'approved' : 'denied';
              pendingAp.decision = normalized;
              state.pendingApproval = null;
              renderAll();
              resolveApproval(localSess.id, pendingAp.id, normalized).catch((err) => {
                toast(`Lỗi gửi xác nhận: ${err.message}`);
              });
            },
          };
        } else if (!pendingAp && state.pendingApproval) {
          state.pendingApproval = null;
        }
      }

      async function runBackendFlow(s, prompt, attached, uploadedItems = [], approvedPlan = null) {
        state.running = true;
        state.abortController = new AbortController();
        const displayFiles = [
          ...attached,
          ...uploadedItems.map((u) => (u.isImage ? `[img] ${u.filename || u.label}` : u.filename || u.label)),
        ];
        const uploadIds = uploadedItems.map((u) => u.uploadId).filter(Boolean);
        const userItem = { id: uid('u'), kind: 'user', mode: state.mode, files: displayFiles, text: prompt };
        if (!s.items.length) s.title = prompt.slice(0, 36) + (prompt.length > 36 ? '…' : '');
        s.updatedAt = 'vừa xong';
        s.items.push(userItem);
        renderAll();

        let activeAssistant = null;
        let syncing = false;
        const pollTimer = setInterval(async () => {
          if (!state.running || syncing) return;
          syncing = true;
          try {
            const snap = await fetchSession(s.id);
            if (!state.running) return;
            const prevSig = `${s.items.length}:${s.events.length}:${JSON.stringify(s.items[s.items.length - 1] || {})}`;
            mergeServerSession(s, snap);
            const nextSig = `${s.items.length}:${s.events.length}:${JSON.stringify(s.items[s.items.length - 1] || {})}`;
            if (prevSig !== nextSig) renderAll();
          } catch (_) {
          } finally {
            syncing = false;
          }
        }, 400);

        try {
          await sendPromptStream({
            sessionId: s.id,
            prompt,
            mode: state.mode,
            model: state.model,
            policy: state.policy,
            files: attached,
            uploads: uploadIds,
            approvedPlan,
            signal: state.abortController.signal,
            onEvent: (frame) => {
              if (!frame || !frame.type) return;
              const evType = frame.type;
              const p = frame.payload || {};
              s.events.push({ ts: frame.ts || new Date().toTimeString().slice(0, 8), type: evType, payload: p });

              if (evType === 'agent.start') {
                if (p.title) s.title = p.title;
                if (p.runtimeMode) s.runtimeMode = p.runtimeMode;
                if (Object.prototype.hasOwnProperty.call(p, 'worktreeBranch')) s.worktreeBranch = p.worktreeBranch || null;
                if (p.userItem && p.userItem.id) userItem.id = p.userItem.id;
                if (p.userItem && p.userItem.checkpointId) userItem.checkpointId = p.userItem.checkpointId;
              } else if (evType === 'agent.turn_started') {
                if (typeof p.iteration === 'number') s.iterations = p.iteration;
                if (typeof p.maxIterations === 'number') s.maxIterations = p.maxIterations;
              } else if (evType === 'agent.reasoning_trace') {
                const thId = p.id || uid('th');
                if (!s.items.some((x) => x.id === thId)) {
                  s.items.push({
                    id: thId,
                    kind: 'thought',
                    duration: p.duration || 'thinking',
                    text: p.text || '',
                    open: false,
                  });
                }
              } else if (evType === 'tool.started') {
                const tid = p.id || uid('t');
                if (!s.items.some((x) => x.id === tid)) {
                  s.items.push({
                    id: tid,
                    kind: 'tool',
                    verb: p.verb || p.tool || 'Tool',
                    target: p.target || '',
                    status: 'running',
                    ms: 0,
                    input: p.input || {},
                    output: '',
                    open: false,
                  });
                }
              } else if (evType === 'tool.finished') {
                const target = s.items.find((x) => x.id === p.id);
                if (target) {
                  target.status = p.status || (p.isError ? 'denied' : 'done');
                  target.ms = p.ms || 1;
                  target.output = p.output || '';
                  if (Array.isArray(p.diff)) target.diff = p.diff;
                  if (typeof p.add === 'number') target.add = p.add;
                  if (typeof p.del === 'number') target.del = p.del;
                  if (Array.isArray(p.diagnostics) && p.diagnostics.length) {
                    target.diagnostics = p.diagnostics;
                    if (p.diagnostics.some((d) => String(d.severity || '').toLowerCase() === 'error')) {
                      target.open = true;
                    }
                  }
                }
              } else if (evType === 'gate.started') {
                s.gateStatus = 'RUNNING';
                if (p.item && !s.items.some((x) => x.id === p.item.id)) {
                  s.items.push(p.item);
                }
              } else if (evType === 'gate.command_started') {
                const tg = s.items.find((x) => x.id === p.id);
                if (tg && Array.isArray(tg.commands) && tg.commands[p.index]) {
                  tg.commands[p.index].status = 'running';
                }
              } else if (evType === 'gate.command_finished') {
                const tg = s.items.find((x) => x.id === p.id);
                if (tg && Array.isArray(tg.commands) && tg.commands[p.index]) {
                  tg.commands[p.index].status = p.status;
                  tg.commands[p.index].exit = p.exit;
                  tg.commands[p.index].tail = p.tail || '';
                }
                if (p.gateStatus) s.gateStatus = p.gateStatus;
                if (p.done && tg) {
                  tg.status = p.gateStatus === 'PASS' ? 'pass' : 'fail';
                  tg.open = p.gateStatus !== 'PASS';
                }
              } else if (evType === 'permission.requested') {
                const apId = p.approvalId || uid('ap');
                let apItem = s.items.find((x) => x.id === apId);
                if (!apItem) {
                  apItem = {
                    id: apId,
                    kind: 'approval',
                    tool: p.tool || 'run_shell',
                    command: p.command || '',
                    riskLevel: p.riskLevel || 'low',
                    riskReason: p.riskReason || '',
                    decision: null,
                  };
                  s.items.push(apItem);
                } else {
                  if (p.riskLevel) apItem.riskLevel = p.riskLevel;
                  if (p.riskReason) apItem.riskReason = p.riskReason;
                }
                playNotificationChime('approval');
                state.pendingApproval = {
                  id: apId,
                  resolve: (dec) => {
                    if (dec === 'cancelled') return;
                    const normalized = dec === 'approved' ? 'approved' : 'denied';
                    apItem.decision = normalized;
                    state.pendingApproval = null;
                    renderAll();
                    resolveApproval(s.id, apId, normalized).catch((err) => {
                      toast(`Lỗi gửi xác nhận: ${err.message}`);
                    });
                  },
                };
              } else if (evType === 'permission.resolved') {
                const ap = s.items.find((x) => x.id === p.approvalId);
                if (ap) ap.decision = p.decision;
                if (state.pendingApproval && state.pendingApproval.id === p.approvalId) {
                  state.pendingApproval = null;
                }
              } else if (evType === 'agent.text_delta') {
                const aid = p.id || uid('a');
                activeAssistant = s.items.find((x) => x.id === aid) || activeAssistant;
                if (!activeAssistant || (p.id && activeAssistant.id !== p.id)) {
                  activeAssistant = { id: aid, kind: 'assistant', text: '', streaming: true };
                  s.items.push(activeAssistant);
                  renderAll();
                }
                activeAssistant.text += p.delta || '';
                const el = document.querySelector(`[data-assistant-id="${activeAssistant.id}"]`);
                if (el) {
                  el.innerHTML = renderMarkdown(activeAssistant.text);
                  const sc = $('scroll-area');
                  if (sc) sc.scrollTop = sc.scrollHeight;
                  return;
                }
              } else if (evType === 'llm.usage') {
                if (typeof p.tokens === 'number') s.tokens = p.tokens;
                if (typeof p.cacheReadTokens === 'number') s.cacheReadTokens = p.cacheReadTokens;
                if (typeof p.cost === 'number') s.cost = p.cost;
              } else if (evType === 'plan.proposed' && p.item) {
                if (!s.items.some((x) => x.id === p.item.id)) s.items.push(p.item);
                if (Array.isArray(p.plan)) s.plan = p.plan;
              } else if (evType === 'plan.completed') {
                const pc = s.items.find((x) => x.kind === 'plan_card' && x.id === p.id);
                if (pc) pc.status = 'completed';
                if (Array.isArray(p.plan)) s.plan = p.plan;
              } else if (evType === 'agent.plan_created' && Array.isArray(p.plan)) {
                s.plan = p.plan;
              } else if (evType === 'subagent.spawned' && p.id) {
                const existing = s.items.find((x) => x.id === p.id);
                if (existing) {
                  Object.assign(existing, {
                    status: p.status || 'running',
                    task: p.task || existing.task,
                    model: p.model || existing.model,
                    resumed: Boolean(p.resumed),
                    open: true,
                  });
                  if (Array.isArray(p.steps)) existing.steps = p.steps;
                } else {
                  s.items.push({
                    id: p.id,
                    agentId: p.agentId || '',
                    kind: 'subagent',
                    name: p.name || 'subagent',
                    model: p.model || '',
                    task: p.task || '',
                    tools: Array.isArray(p.tools) ? p.tools : [],
                    resumed: Boolean(p.resumed),
                    status: p.status || 'running',
                    ms: p.ms || 0,
                    tokens: p.tokens || 0,
                    cost: p.cost || 0,
                    summary: p.summary || '',
                    open: true,
                    steps: Array.isArray(p.steps) ? p.steps : [],
                  });
                }
              } else if (evType === 'subagent.step' && p.id) {
                const target = s.items.find((x) => x.id === p.id);
                if (target && Array.isArray(p.steps)) {
                  target.steps = p.steps;
                }
              } else if (evType === 'subagent.finished' && p.id) {
                const target = s.items.find((x) => x.id === p.id);
                if (target) {
                  target.status = p.status || 'done';
                  if (typeof p.ms === 'number') target.ms = p.ms;
                  if (typeof p.tokens === 'number') target.tokens = p.tokens;
                  if (typeof p.cost === 'number') target.cost = p.cost;
                  if (typeof p.summary === 'string') target.summary = p.summary;
                  if (Array.isArray(p.steps)) target.steps = p.steps;
                }
              } else if (evType === 'agent.model_fallback') {
                toast(`Fallback model: ${p.fromModel || '?'} → ${p.toModel || '?'}`);
              } else if (evType === 'hook.executed') {
                if (p.blocked) {
                  toast(`Hook ${p.hookId || 'repo'} chặn ${p.toolName || 'tool'}`);
                }
              } else if (evType === 'verification.completed') {
                if (p.gateStatus) s.gateStatus = p.gateStatus;
                if (p.item) {
                  const existingTg = s.items.find((x) => x.id === p.item.id);
                  if (existingTg) Object.assign(existingTg, p.item);
                  else s.items.push(p.item);
                }
              } else if (evType === 'session.title_updated' && p.title) {
                s.title = p.title;
              } else if (evType === 'agent.done') {
                if (activeAssistant) activeAssistant.streaming = false;
                if (p.title) s.title = p.title;
                if (p.runtimeMode) s.runtimeMode = p.runtimeMode;
                if (Object.prototype.hasOwnProperty.call(p, 'worktreeBranch')) s.worktreeBranch = p.worktreeBranch || null;
                if (typeof p.tokens === 'number') s.tokens = p.tokens;
                if (typeof p.cacheReadTokens === 'number') s.cacheReadTokens = p.cacheReadTokens;
                if (typeof p.cost === 'number') s.cost = p.cost;
                if (typeof p.iterations === 'number') s.iterations = p.iterations;
                if (p.gateStatus) s.gateStatus = p.gateStatus;
                if (Array.isArray(p.diffs)) s.diffs = p.diffs;
                playNotificationChime('done');
              } else if (evType === 'agent.error') {
                if (activeAssistant) activeAssistant.streaming = false;
                s.items.push({ id: uid('sys'), kind: 'system', text: `Lỗi: ${p.error || 'Unknown error'}` });
              }
              renderAll();
            },
          });
        } catch (err) {
          if (err && err.name !== 'AbortError') {
            s.items.push({ id: uid('sys'), kind: 'system', text: `Lỗi kết nối server: ${err.message}` });
          }
        } finally {
          clearInterval(pollTimer);
          try {
            const finalSnap = await fetchSession(s.id);
            mergeServerSession(s, finalSnap);
          } catch (_) {}
          if (activeAssistant) activeAssistant.streaming = false;
          s.items.forEach((it) => { if (it.streaming) it.streaming = false; });
          state.abortController = null;
          state.pendingApproval = null;
          state.running = false;
          renderAll();
          refreshDiffsFromBackend();
        }
      }

      async function runFlow(prompt, cmd = null) {
        if (state.running) return;
        const s = cur();
        if (cmd === 'compact') {
          if (state.backendConnected) {
            try {
              const updated = await compactSession(s.id);
              Object.assign(s, updated);
              renderAll();
              toast('Đã nén context');
            } catch (err) {
              toast(`Lỗi nén context: ${err.message}`);
            }
            return;
          }
          const before = s.tokens;
          s.tokens = Math.max(450, Math.round(before * 0.35));
          s.items.push({ id: uid('sys'), kind: 'system', text: `Đã nén context: ${before.toLocaleString()} → ${s.tokens.toLocaleString()} tokens.` });
          emit(s, 'context.compacted', { before, after: s.tokens });
          renderAll();
          return;
        }

        const attached = [...state.attachedFiles];
        const uploadedItems = [...state.uploadedFiles];
        state.attachedFiles = [];
        state.uploadedFiles = [];
        renderAttachedBar();
        if (state.backendConnected) {
          await runBackendFlow(s, prompt, attached, uploadedItems);
          return;
        }

        if (!s.items.length) s.title = prompt.slice(0, 32) + (prompt.length > 32 ? '…' : '');
        s.updatedAt = 'vừa xong';
        s.items.push({ id: uid('u'), kind: 'user', mode: state.mode, files: attached, text: prompt });
        state.running = true;
        emit(s, 'agent.start', { mode: state.mode, model: state.model, attached });
        renderAll();

        const lower = prompt.toLowerCase();
        const sc =
          cmd ||
          (lower.includes('subagent') || lower.includes('delegate')
            ? 'delegate'
            : lower.includes('audit') || lower.includes('mcp')
            ? 'audit'
            : 'fix');

        try {
          if (sc === 'fix') {
            s.plan = [
              { label: 'Đọc retry_policy.py', status: 'active' },
              { label: 'Áp dụng patch hủy async', status: 'pending' },
              { label: 'Chạy TestGateVerifier', status: 'pending' },
            ];
            renderPlanStrip();
            await wait(300);
            if (!state.running) return;
            s.items.push({
              id: uid('th'),
              kind: 'thought',
              duration: '0.9s',
              open: false,
              text: 'Hàm sleep_backoff chưa kiểm tra cancel_event trong lúc chờ async. Cần đổi sang asyncio.wait_for và xác nhận bằng pytest.',
            });
            s.items.push({
              id: uid('t'),
              kind: 'tool',
              verb: 'Read',
              target: 'kinetic_sdk/agent/retry_policy.py',
              status: 'done',
              ms: 17,
              input: { path: 'kinetic_sdk/agent/retry_policy.py' },
              output: 'def sleep_backoff(delay, cancel_event): time.sleep(delay)',
              open: false,
            });
            s.plan[0].status = 'done';
            s.plan[1].status = 'active';
            s.iterations += 1;
            s.tokens += 540;
            s.cost += 0.0024;
            renderAll();

            await wait(380);
            if (!state.running) return;
            const diffLines = [
              '@@ -12,4 +12,7 @@ async def sleep_backoff_async(',
              '-    await asyncio.sleep(delay)',
              '-    return True',
              '+    try:',
              '+        await asyncio.wait_for(cancel_event.wait(), timeout=delay)',
              '+        return False',
              '+    except asyncio.TimeoutError:',
              '+        return True',
            ];
            s.items.push({
              id: uid('t'),
              kind: 'tool',
              verb: 'Patch',
              target: 'kinetic_sdk/agent/retry_policy.py',
              status: 'done',
              ms: 29,
              add: 5,
              del: 2,
              diff: diffLines,
              open: true,
            });
            const existingDiff = s.diffs.find((d) => d.file === 'kinetic_sdk/agent/retry_policy.py');
            if (!existingDiff) {
              s.diffs.push({ file: 'kinetic_sdk/agent/retry_policy.py', add: 5, del: 2, lines: diffLines });
            }
            s.plan[1].status = 'done';
            s.plan[2].status = 'active';
            s.iterations += 1;
            emit(s, 'tool.result', { tool: 'apply_patch', file: 'kinetic_sdk/agent/retry_policy.py' });
            switchPanelTab('changes');
            renderAll();

            const dec = await askApproval(s, 'run_shell', 'pytest -q tests/test_agent_async_parity.py && ruff check .');
            if (!state.running || dec === 'cancelled') return;

            if (dec === 'denied') {
              await streamText(s, 'Đã giữ bản vá trong tab **Diff**, nhưng bỏ qua chạy `pytest` vì bạn đã từ chối quyền shell.');
            } else {
              s.gateStatus = 'RUNNING';
              renderHeader();
              await wait(600);
              if (!state.running) return;
              s.gateStatus = 'PASS';
              s.plan[2].status = 'done';
              s.items.push({
                id: uid('tg'),
                kind: 'testgate',
                attempt: '1/2',
                status: 'pass',
                open: false,
                commands: [
                  { cmd: 'pytest -q tests/test_agent_async_parity.py', exit: 0, tail: '19 passed in 0.38s' },
                  { cmd: 'ruff check .', exit: 0, tail: 'All checks passed!' },
                ],
              });
              state.terminal.push({ cmd: 'pytest -q tests/test_agent_async_parity.py', out: '19 passed in 0.38s' });
              s.iterations += 1;
              s.tokens += 860;
              s.cost += 0.0038;
              emit(s, 'verification.passed', { gate: 'TestGateVerifier' });
              renderAll();
              await streamText(s, 'Đã vá xong `retry_policy.py` (xem diff chi tiết ở tab **Diff** bên phải) và pass **TestGateVerifier**.');
            }
          } else if (sc === 'delegate') {
            s.plan = [
              { label: 'Chạy @researcher', status: 'active' },
              { label: 'Chạy @coder', status: 'pending' },
            ];
            renderPlanStrip();
            await wait(320);
            if (!state.running) return;
            s.items.push({
              id: uid('sub'),
              kind: 'subagent',
              name: 'researcher',
              task: 'Xác định slice tiếp theo của ADR-0010',
              status: '390ms',
              steps: ['Đọc docs/architecture/0010-shared-agent-loop.md', 'Đề xuất port tool_batch và call_llm.'],
            });
            s.plan[0].status = 'done';
            s.plan[1].status = 'active';
            emit(s, 'subagent.completed', { name: 'researcher' });
            renderAll();

            await wait(420);
            if (!state.running) return;
            s.items.push({
              id: uid('sub'),
              kind: 'subagent',
              name: 'coder',
              task: 'Thiết kế effect tuple cho tool_batch',
              status: '480ms',
              steps: ['Yield ("run_tools", calls, timeout) từ loop_steps.py'],
            });
            s.plan[1].status = 'done';
            s.iterations += 2;
            s.tokens += 1180;
            s.cost += 0.0052;
            emit(s, 'subagent.completed', { name: 'coder' });
            renderAll();
            await streamText(s, 'Cả hai subagent đã hoàn tất: ưu tiên tách `tool_batch` sang `loop_steps.py` để giảm thêm ~140 dòng trùng lặp giữa `Agent` và `AsyncAgent`.');
          } else {
            await wait(280);
            if (!state.running) return;
            s.items.push({
              id: uid('t'),
              kind: 'tool',
              verb: 'Grep',
              target: 'require_tenant_scope|authorized= (kinetic_sdk/agent)',
              status: 'done',
              ms: 14,
              input: { pattern: 'require_tenant_scope|authorized=' },
              output: 'enterprise_security/security.py:142: require_tenant_scope=True\nintegrations/integrations.py:218: # caller boolean removed',
              open: false,
            });
            s.iterations += 1;
            s.tokens += 520;
            s.cost += 0.0022;
            emit(s, 'tool.result', { tool: 'grep_contents', matches: 2 });
            renderAll();
            await streamText(s, 'Audit nhanh bảo mật **Gow**:\n- **MCP & A2A**: đã bỏ cờ `allowed=True`/`authorized=True` từ caller; thiếu `authorizer` tự động **DENY**.\n- **Tenant isolation**: tài nguyên chưa đăng ký bị chặn fail-closed.');
          }
          if (state.running) emit(s, 'agent.done', { tokens: s.tokens });
        } finally {
          state.running = false;
          renderAll();
        }
      }


      // -------------------- Event Listeners --------------------
      function closeMenus() {
        $('slash-menu').classList.add('hidden');
        $('mention-menu').classList.add('hidden');
      }

      const renderMentionList = () => {
        const filesList = state.workspaceFiles.length ? state.workspaceFiles : WORKSPACE_FILES;
        $('mention-list').innerHTML = filesList.slice(0, 100).map(
          (f) => `<button type="button" data-mention="${esc(f.path)}" class="mention-item flex w-full items-center gap-2 px-3 py-1.5 text-left font-mono text-[11.5px] text-inkMuted hover:bg-hover hover:text-ink transition">
            <i data-lucide="file-code" class="h-3 w-3 shrink-0 text-inkFaint"></i>
            <span class="truncate">${esc(f.path)}</span>
          </button>`
        ).join('');
        if (window.lucide) window.lucide.createIcons();
      };

      const input = $('chat-input');
      const submit = () => {
        const text = input.value.trim();
        if (!text || state.running) return;
        closeMenus();
        input.value = '';
        input.style.height = 'auto';
        if (text === '/compact') return runFlow(text, 'compact');
        if (text === '/fix') return runFlow('Sửa bug cancellation trong retry_policy.py', 'fix');
        if (text === '/delegate') return runFlow('Phân tích slice 2 ADR-0010 bằng subagent', 'delegate');
        if (text === '/audit') return runFlow('Audit bảo mật MCP và tenant isolation', 'audit');
        runFlow(text);
      };

      $('send-btn').addEventListener('click', submit);
      $('stop-btn').addEventListener('click', cancelRun);
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          submit();
        } else if (e.key === 'Escape') {
          closeMenus();
        }
      });
      input.addEventListener('input', () => {
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 160) + 'px';
        if (input.value === '/') {
          closeMenus();
          $('slash-menu').classList.remove('hidden');
        } else if (input.value.endsWith('@')) {
          closeMenus();
          renderMentionList();
          $('mention-menu').classList.remove('hidden');
        } else {
          closeMenus();
        }
      });

      $('slash-btn').addEventListener('click', (e) => {
        e.stopPropagation();
        const open = $('slash-menu').classList.contains('hidden');
        closeMenus();
        if (open) $('slash-menu').classList.remove('hidden');
      });
      $('mention-btn').addEventListener('click', (e) => {
        e.stopPropagation();
        const open = $('mention-menu').classList.contains('hidden');
        closeMenus();
        if (open) { renderMentionList(); $('mention-menu').classList.remove('hidden'); }
      });
      document.addEventListener('click', (e) => {
        if (!e.target.closest('#slash-menu') && !e.target.closest('#slash-btn') && !e.target.closest('#mention-menu') && !e.target.closest('#mention-btn')) {
          closeMenus();
        }
      });

      document.querySelectorAll('.slash-item').forEach((b) => {
        b.addEventListener('click', () => {
          closeMenus();
          const cmd = b.getAttribute('data-cmd');
          const prompts = {
            fix: 'Sửa bug cancellation trong retry_policy.py và chạy TestGateVerifier',
            delegate: 'Ủy quyền @researcher và @coder để lên kế hoạch slice 2 ADR-0010',
            audit: 'Audit bảo mật MCP và tenant isolation trong Gow',
            compact: '/compact',
          };
          runFlow(prompts[cmd], cmd);
        });
      });

      $('mention-list').addEventListener('click', (e) => {
        const btn = e.target.closest('.mention-item');
        if (!btn) return;
        attachFile(btn.getAttribute('data-mention'));
        if (input.value.endsWith('@')) input.value = input.value.slice(0, -1);
        closeMenus();
        input.focus();
      });

      $('attached-files-bar').addEventListener('click', (e) => {
        const ub = e.target.closest('.unupload-btn');
        if (ub) {
          const uidVal = ub.getAttribute('data-unupload');
          state.uploadedFiles = state.uploadedFiles.filter((x) => x.uploadId !== uidVal);
          renderAttachedBar();
          return;
        }
        const b = e.target.closest('.unattach-btn');
        if (!b) return;
        const p = b.getAttribute('data-unattach');
        state.attachedFiles = state.attachedFiles.filter((x) => x !== p);
        renderAttachedBar();
      });

      $('timeline').addEventListener('click', (e) => {
        const emptyChip = e.target.closest('.empty-chip');
        if (emptyChip) {
          const cmd = emptyChip.getAttribute('data-cmd');
          runFlow(`/${cmd}`, cmd);
          return;
        }
        const tgl = e.target.closest('[data-toggle]');
        if (tgl) {
          const id = tgl.getAttribute('data-toggle');
          const it = cur().items.find((x) => x.id === id);
          if (it) { it.open = !it.open; renderTimeline(); if (window.lucide) window.lucide.createIcons({ root: $('timeline') }); }
          return;
        }
        const ap = e.target.closest('.approve-btn');
        if (ap) {
          const aid = ap.getAttribute('data-approve');
          if (state.pendingApproval && state.pendingApproval.id === aid) {
            state.pendingApproval.resolve('approved');
          } else if (state.backendConnected && aid) {
            const it = cur().items.find((x) => x.id === aid);
            if (it) it.decision = 'approved';
            renderAll();
            resolveApproval(cur().id, aid, 'approved').catch((err) => toast(`Lỗi gửi xác nhận: ${err.message}`));
          }
          return;
        }
        const dn = e.target.closest('.deny-btn');
        if (dn) {
          const aid = dn.getAttribute('data-deny');
          if (state.pendingApproval && state.pendingApproval.id === aid) {
            state.pendingApproval.resolve('denied');
          } else if (state.backendConnected && aid) {
            const it = cur().items.find((x) => x.id === aid);
            if (it) it.decision = 'denied';
            renderAll();
            resolveApproval(cur().id, aid, 'denied').catch((err) => toast(`Lỗi gửi xác nhận: ${err.message}`));
          }
          return;
        }
        const rw = e.target.closest('.rewind-cp-btn');
        if (rw) {
          const cpId = rw.getAttribute('data-rewind-cp');
          if (!cpId || state.running || !state.backendConnected) return;
          const active = cur();
          rewindSession(active.id, cpId, { restoreFiles: true, mode: 'rewind' })
            .then((res) => {
              if (res && res.session) {
                mergeServerSession(active, res.session);
                state.fileCache = {};
                renderAll();
                refreshDiffsFromBackend();
                toast('Đã quay lại checkpoint (chat + files)');
              }
            })
            .catch((err) => toast(`Lỗi rewind: ${err.message}`));
          return;
        }
        const fk = e.target.closest('.fork-cp-btn');
        if (fk) {
          const cpId = fk.getAttribute('data-fork-cp');
          if (!cpId || state.running || !state.backendConnected) return;
          const active = cur();
          rewindSession(active.id, cpId, { restoreFiles: false, mode: 'fork' })
            .then((res) => {
              if (res && res.session) {
                state.sessions.unshift(res.session);
                state.activeSessionId = res.session.id;
                renderAll();
                refreshDiffsFromBackend();
                toast('Đã tạo nhánh hội thoại (fork) từ checkpoint');
              }
            })
            .catch((err) => toast(`Lỗi fork: ${err.message}`));
          return;
        }
        const cp = e.target.closest('.copy-code-btn');
        if (cp) { copyText(decodeURIComponent(cp.getAttribute('data-copy-code')), 'Đã copy code'); return; }

        const pDel = e.target.closest('.plan-step-del');
        if (pDel) {
          const pid = pDel.getAttribute('data-plan-del');
          const idx = Number(pDel.getAttribute('data-step-idx'));
          const card = cur().items.find((x) => x.kind === 'plan_card' && x.id === pid);
          if (card && Array.isArray(card.steps)) {
            card.steps.splice(idx, 1);
            renderTimeline();
          }
          return;
        }
        const pAdd = e.target.closest('.plan-step-add');
        if (pAdd) {
          const pid = pAdd.getAttribute('data-plan-add');
          const card = cur().items.find((x) => x.kind === 'plan_card' && x.id === pid);
          if (card && Array.isArray(card.steps)) {
            card.steps.push({ id: uid('st'), label: 'Bước mới...', checked: true, status: 'todo' });
            renderTimeline();
          }
          return;
        }
        const pExec = e.target.closest('.plan-execute-btn');
        if (pExec) {
          if (state.running) return;
          const pid = pExec.getAttribute('data-plan-exec');
          const active = cur();
          const card = active.items.find((x) => x.kind === 'plan_card' && x.id === pid);
          if (!card || !Array.isArray(card.steps)) return;
          const selected = card.steps.filter((st) => st.checked !== false && String(st.label || '').trim());
          if (!selected.length) { toast('Chọn ít nhất 1 bước để thực thi'); return; }
          state.mode = 'build';
          card.status = 'executing';
          renderAll();
          if (state.backendConnected) {
            runBackendFlow(active, `Thực thi kế hoạch: ${card.title || ''}`.trim(), [], [], {
              id: card.id,
              title: card.title,
              steps: card.steps,
            });
          } else {
            toast('Cần kết nối backend để thực thi kế hoạch');
          }
        }
      });

      $('timeline').addEventListener('change', (e) => {
        const chk = e.target.closest('.plan-step-chk');
        if (!chk) return;
        const pid = chk.getAttribute('data-plan-chk');
        const idx = Number(chk.getAttribute('data-step-idx'));
        const card = cur().items.find((x) => x.kind === 'plan_card' && x.id === pid);
        if (card && card.steps && card.steps[idx]) {
          card.steps[idx].checked = Boolean(chk.checked);
          renderTimeline();
        }
      });

      $('timeline').addEventListener('input', (e) => {
        const inp = e.target.closest('.plan-step-input');
        if (!inp) return;
        const pid = inp.getAttribute('data-plan-input');
        const idx = Number(inp.getAttribute('data-step-idx'));
        const card = cur().items.find((x) => x.kind === 'plan_card' && x.id === pid);
        if (card && card.steps && card.steps[idx]) {
          card.steps[idx].label = inp.value;
        }
      });

      // Terminal command runner (live PTY WebSocket or TerminalTool /api/terminal with offline fallback)
      if ($('pty-mode-toggle')) {
        $('pty-mode-toggle').addEventListener('click', () => {
          if (state.ptyMode) {
            state.ptyMode = false;
            disconnectPtyTerminal();
            renderWorkspacePanel();
          } else {
            connectPtyTerminal();
          }
        });
      }
      if ($('pty-ctrlc-btn')) {
        $('pty-ctrlc-btn').addEventListener('click', () => {
          if (state.ptyMode && sendPtyInput('\x03')) return;
          toast('PTY chưa kết nối.');
        });
      }
      if ($('term-clear-btn')) {
        $('term-clear-btn').addEventListener('click', () => {
          if (state.ptyMode) {
            state.ptyOutput = '';
            if (state.ptyTerm) state.ptyTerm.clear();
          } else {
            state.terminal = [];
          }
          renderWorkspacePanel();
        });
      }
      $('term-input').addEventListener('keydown', async (e) => {
        if (e.key === 'c' && e.ctrlKey && state.ptyMode) {
          e.preventDefault();
          sendPtyInput('\x03');
          return;
        }
        if (e.key !== 'Enter') return;
        const cmd = e.target.value;
        e.target.value = '';
        if (state.ptyMode && state.ptyConnected) {
          sendPtyInput(`${cmd}\r`);
          return;
        }
        const trimmed = cmd.trim();
        if (!trimmed) return;
        if (trimmed === 'clear') { state.terminal = []; renderWorkspacePanel(); return; }

        if (state.backendConnected) {
          const entry = { cmd: trimmed, out: 'Đang chạy...' };
          state.terminal.push(entry);
          renderWorkspacePanel();
          try {
            const res = await runTerminal(trimmed);
            const body = (res.output || '').trim();
            entry.out = body || `(exit ${res.exitCode})`;
            if (res.exitCode !== 0 && !entry.out.includes('exit')) {
              entry.out += `\n[exit ${res.exitCode}]`;
            }
            renderWorkspacePanel();
            refreshDiffsFromBackend();
          } catch (err) {
            entry.out = `Lỗi terminal: ${err.message}`;
            renderWorkspacePanel();
          }
          return;
        }

        let out = `sh: simulated output for "${trimmed}"`;
        if (trimmed.startsWith('pytest')) out = '28 passed in 0.41s';
        else if (trimmed.startsWith('ruff')) out = 'All checks passed!';
        else if (trimmed.startsWith('git status')) out = cur().diffs.length ? cur().diffs.map((d) => `M  ${d.file}`).join('\n') : 'nothing to commit, working tree clean';
        else if (trimmed === 'ls') out = WORKSPACE_FILES.map((f) => f.path).join('\n');
        state.terminal.push({ cmd: trimmed, out });
        renderWorkspacePanel();
      });

      // Workspace panel tabs & file browser
      document.querySelectorAll('.ptab').forEach((b) => {
        b.addEventListener('click', () => {
          const tab = b.getAttribute('data-ptab');
          switchPanelTab(tab);
          if (tab === 'changes') { refreshDiffsFromBackend(); refreshGitBranches(); }
          if (tab === 'files' && state.selectedFile) loadWorkspaceFile(state.selectedFile);
          if (tab === 'events' && state.eventsViewMode === 'audit') loadAuditEntries();
        });
      });
      $('pane-changes').addEventListener('change', async (e) => {
        const sel = e.target.closest('#git-branch-select');
        if (!sel) return;
        const target = sel.value;
        if (!target || target === state.branch) return;
        if (!state.backendConnected) { toast('Cần kết nối backend để đổi nhánh'); return; }
        try {
          const res = await checkoutGitBranch(target, false);
          state.branch = res.branch || target;
          await refreshGitBranches();
          await refreshDiffsFromBackend();
          toast(`Đã chuyển sang nhánh ${state.branch}`);
        } catch (err) {
          toast(`Lỗi đổi nhánh: ${err.message}`);
          sel.value = state.branch;
        }
      });
      $('pane-changes').addEventListener('click', async (e) => {
        const stageBtn = e.target.closest('.diff-stage-btn');
        if (stageBtn) {
          const fpath = stageBtn.getAttribute('data-stage-file');
          const unstage = stageBtn.getAttribute('data-staged') === '1';
          if (!fpath) return;
          if (!state.backendConnected) { toast('Cần kết nối backend để stage'); return; }
          try {
            await stageGitFiles([fpath], unstage);
            await refreshDiffsFromBackend();
            toast(unstage ? `Đã unstage ${fpath}` : `Đã stage ${fpath}`);
          } catch (err) {
            toast(`Lỗi stage: ${err.message}`);
          }
          return;
        }
        const newBrBtn = e.target.closest('#git-new-branch-btn');
        if (newBrBtn) {
          if (!state.backendConnected) { toast('Cần kết nối backend để tạo nhánh'); return; }
          const name = window.prompt('Tên nhánh mới (vd: feat/my-change):');
          if (!name || !name.trim()) return;
          try {
            const res = await checkoutGitBranch(name.trim(), true);
            state.branch = res.branch || name.trim();
            await refreshGitBranches();
            toast(`Đã tạo và chuyển sang ${state.branch}`);
          } catch (err) {
            toast(`Lỗi tạo nhánh: ${err.message}`);
          }
          return;
        }
        if (e.target.closest('#diff-view-toggle')) {
          state.diffSplitMode = !state.diffSplitMode;
          renderWorkspacePanel();
          return;
        }
        const commentBtn = e.target.closest('.diff-comment-btn');
        if (commentBtn) {
          const fpath = commentBtn.getAttribute('data-diff-comment-file') || '';
          const snippet = commentBtn.getAttribute('data-diff-comment-line') || '';
          if (fpath) attachFile(fpath);
          const prefix = snippet
            ? `Review @${fpath} (dòng \`${snippet}\`): `
            : `Review thay đổi trong @${fpath}: `;
          const inp = $('prompt-input');
          if (inp) {
            inp.value = inp.value ? `${inp.value}\n${prefix}` : prefix;
            inp.focus();
          }
          toast(`Đã gắn nhận xét cho ${fpath}`);
          return;
        }
        const prBtn = e.target.closest('#git-pr-btn');
        if (prBtn) {
          if (!state.backendConnected) { toast('Cần kết nối backend để tạo PR'); return; }
          prBtn.disabled = true;
          try {
            const draft = await fetchPrDraft();
            state.prDraft = draft;
            state.prDraftOpen = true;
            renderWorkspacePanel();
          } catch (err) {
            toast(`Lỗi chuẩn bị PR: ${err.message}`);
          } finally {
            prBtn.disabled = false;
          }
          return;
        }
        if (e.target.closest('#git-pr-cancel')) {
          state.prDraftOpen = false;
          renderWorkspacePanel();
          return;
        }
        const prSub = e.target.closest('#git-pr-submit');
        if (prSub) {
          if (!state.backendConnected) return;
          const title = ($('git-pr-title')?.value || '').trim();
          const body = $('git-pr-body')?.value || '';
          const isDraft = Boolean($('git-pr-draft')?.checked);
          const runTests = Boolean($('git-pr-tests')?.checked);
          if (!title) { toast('Nhập tiêu đề PR trước nhé'); return; }
          prSub.disabled = true;
          try {
            const res = await createPullRequestApi({
              title,
              body,
              base: state.prDraft?.baseBranch || null,
              draft: isDraft,
              push: true,
              runTests,
            });
            if (res && res.ok) {
              state.prDraftOpen = false;
              renderWorkspacePanel();
              toast(res.url ? `Đã mở PR: ${res.url}` : 'Đã tạo Pull Request');
            } else {
              toast(`Tạo PR thất bại: ${res?.error || 'Unknown error'}`);
            }
          } catch (err) {
            toast(`Lỗi tạo PR: ${err.message}`);
          } finally {
            prSub.disabled = false;
          }
          return;
        }
        const pushBtn = e.target.closest('#git-push-btn');
        if (pushBtn) {
          if (!state.backendConnected) { toast('Cần kết nối backend để push'); return; }
          pushBtn.disabled = true;
          try {
            const res = await pushGitChanges('origin', state.branch || null);
            toast(`Đã push ${res.remote}/${res.branch}`);
          } catch (err) {
            toast(`Lỗi push: ${err.message}`);
          } finally {
            pushBtn.disabled = false;
          }
          return;
        }
        const revBtn = e.target.closest('.diff-revert-btn');
        if (revBtn) {
          const fpath = revBtn.getAttribute('data-revert-file');
          if (!fpath) return;
          if (!state.backendConnected) { toast('Cần kết nối backend để revert'); return; }
          try {
            const res = await revertGitFile(fpath);
            delete state.fileCache[fpath];
            await refreshDiffsFromBackend();
            toast(`Đã revert ${fpath} (${res.action || 'ok'})`);
          } catch (err) {
            toast(`Lỗi revert: ${err.message}`);
          }
          return;
        }
        if (e.target.closest('#git-commit-btn')) {
          if (!state.backendConnected) { toast('Cần kết nối backend để commit'); return; }
          const msgEl = $('git-commit-msg');
          const msg = (msgEl?.value || '').trim();
          if (!msg) { toast('Nhập commit message trước nhé'); return; }
          try {
            const res = await commitGitChanges(msg);
            if (msgEl) msgEl.value = '';
            if (res && res.branch) state.branch = res.branch;
            await refreshDiffsFromBackend();
            toast(`Đã commit trên ${res.branch || state.branch}`);
          } catch (err) {
            toast(`Lỗi commit: ${err.message}`);
          }
          return;
        }
        if (e.target.closest('#wt-merge-btn')) {
          if (!state.backendConnected) return;
          const s = cur();
          try {
            const res = await mergeSessionWorktree(s.id, true);
            s.worktreeBranch = null;
            s.runtimeMode = 'local';
            await refreshDiffsFromBackend();
            toast(`Đã merge ${res.branch} → ${res.targetBranch}`);
          } catch (err) {
            toast(`Lỗi merge worktree: ${err.message}`);
          }
          return;
        }
        if (e.target.closest('#wt-clean-btn')) {
          if (!state.backendConnected) return;
          const s = cur();
          try {
            await cleanupSessionWorktree(s.id);
            s.worktreeBranch = null;
            s.runtimeMode = 'local';
            renderWorkspacePanel();
            toast('Đã xóa worktree');
          } catch (err) {
            toast(`Lỗi xóa worktree: ${err.message}`);
          }
        }
      });
      $('file-tree').addEventListener('click', (e) => {
        const b = e.target.closest('.file-row');
        if (!b) return;
        state.selectedFile = b.getAttribute('data-open-file');
        state.editingFile = false;
        state.editingFileContent = '';
        renderWorkspacePanel();
        loadWorkspaceFile(state.selectedFile);
      });
      $('file-preview').addEventListener('click', async (e) => {
        const b = e.target.closest('.attach-from-preview');
        if (b) { attachFile(b.getAttribute('data-attach-file')); return; }
        if (e.target.closest('#edit-file-btn')) {
          const p = state.selectedFile;
          if (!p) return;
          state.editingFile = true;
          state.editingFileContent = String(state.fileCache[p] ?? '');
          renderWorkspacePanel();
          setTimeout(() => $('file-editor-ta')?.focus(), 20);
          return;
        }
        if (e.target.closest('#cancel-file-btn')) {
          state.editingFile = false;
          state.editingFileContent = '';
          renderWorkspacePanel();
          return;
        }
        if (e.target.closest('#save-file-btn')) {
          const p = state.selectedFile;
          if (!p) return;
          const content = $('file-editor-ta')?.value ?? state.editingFileContent;
          if (!state.backendConnected) { toast('Cần kết nối backend để lưu file'); return; }
          try {
            await saveFileContent(p, content);
            state.fileCache[p] = content;
            state.editingFile = false;
            state.editingFileContent = '';
            renderWorkspacePanel();
            refreshDiffsFromBackend();
            toast(`Đã lưu ${p.split('/').pop()}`);
          } catch (err) {
            toast(`Lỗi lưu file: ${err.message}`);
          }
        }
      });

      // Left rail controls
      $('project-select').addEventListener('change', async (e) => {
        const val = e.target.value;
        if (state.backendConnected && val && val.startsWith('/')) {
          try {
            const info = await switchWorkspace(val);
            toast(`Đã chuyển workspace: ${info.project || val}`);
            await hydrateFromBackend();
          } catch (err) {
            toast(`Không chuyển được workspace: ${err.message}`);
            await hydrateFromBackend();
          }
          return;
        }
        state.project = val;
        renderAll();
        toast(`Workspace: ${state.project}`);
      });

      $('skill-zip-input')?.addEventListener('change', async (e) => {
        const file = (e.target.files || [])[0];
        e.target.value = '';
        if (!file || !state.backendConnected) return;
        try {
          const dataUrl = await readFileAsDataUrl(file);
          const res = await uploadSkillZip({
            filename: file.name,
            contentBase64: dataUrl,
          });
          state.skills = Array.isArray(res && res.skills) ? res.skills : state.skills;
          state.skillError = '';
          const names = Array.isArray(res && res.installed) ? res.installed.join(', ') : file.name;
          toast(`Đã cài skill: ${names}`);
        } catch (err) {
          state.skillError = err.message || 'Vetting/import skill thất bại';
          toast(`Lỗi skill: ${state.skillError}`);
        }
        renderSettingsBody();
      });
      $('session-search').addEventListener('input', (e) => {
        state.search = e.target.value;
        renderRail();
        if (window.lucide) window.lucide.createIcons();
      });
      $('new-session-btn').addEventListener('click', async () => {
        if (state.running) cancelRun();
        if (state.backendConnected) {
          try {
            const created = await createSession('Phiên mới');
            state.sessions.unshift(created);
            state.activeSessionId = created.id;
            renderAll();
            input.focus();
            return;
          } catch (err) {
            toast(`Lỗi tạo phiên: ${err.message}`);
          }
        }
        const id = uid('s');
        state.sessions.unshift({
          id,
          title: 'Phiên mới',
          updatedAt: 'vừa tạo',
          tokens: 0,
          cost: 0,
          iterations: 0,
          maxIterations: 20,
          gateStatus: 'IDLE',
          plan: [],
          diffs: [],
          events: [],
          items: [],
        });
        state.activeSessionId = id;
        renderAll();
        input.focus();
      });
      $('session-list').addEventListener('click', (e) => {
        const del = e.target.closest('.del-sid-btn');
        if (del) {
          e.stopPropagation();
          const delId = del.getAttribute('data-del-sid');
          if (state.sessions.length <= 1) return;
          if (delId === state.activeSessionId && state.running) cancelRun();
          if (state.backendConnected) deleteSession(delId).catch(() => {});
          state.sessions = state.sessions.filter((s) => s.id !== delId);
          if (state.activeSessionId === delId) state.activeSessionId = state.sessions[0].id;
          renderAll(); return;
        }
        const row = e.target.closest('.session-row');
        if (row) {
          const sid = row.getAttribute('data-sid');
          if (sid !== state.activeSessionId) { if (state.running) cancelRun(); state.activeSessionId = sid; }
          if (window.innerWidth < 768) { $('left-rail').classList.add('-translate-x-full'); $('backdrop').classList.add('hidden'); }
          renderAll();
        }
      });

      // Imported from ./data/prompts.js

      $('attach-btn').addEventListener('click', () => {
        openCustomPicker({
          title: 'Đính kèm vào cuộc trò chuyện',
          value: '',
          mono: false,
          options: [
            {
              value: 'upload_file',
              label: 'Tải file bất kỳ từ máy',
              icon: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M12 18v-6"/><path d="m9 15 3-3 3 3"/></svg>'
            },
            {
              value: 'upload_img',
              label: 'Tải ảnh từ thư viện',
              icon: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>'
            },
            {
              value: 'repo',
              label: 'Gắn file từ repo',
              icon: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8"/></svg>'
            },
            {
              value: 'prompt',
              label: 'Đính kèm Prompt mẫu',
              icon: '<svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M4 6h16"/><path d="M4 12h10"/><path d="M4 18h12"/><path d="m18 14 2 2-2 2"/></svg>'
            },
          ],
          onSelect: (val) => {
            if (val === 'upload_file') {
              $('attach-file-input').click();
            } else if (val === 'upload_img') {
              $('attach-img-input').click();
            } else if (val === 'repo') {
              $('mention-btn').click();
            } else if (val === 'prompt') {
              setTimeout(() => {
                openCustomPicker({
                  title: 'Chọn Prompt mẫu',
                  value: '',
                  mono: false,
                  options: PROMPT_TEMPLATES.map((p) => ({ value: p.value, label: p.label })),
                  onSelect: (pid) => {
                    const tpl = PROMPT_TEMPLATES.find((p) => p.value === pid);
                    if (!tpl) return;
                    const inp = $('chat-input');
                    const curVal = inp.value.trim();
                    inp.value = curVal ? `${curVal}\n\n${tpl.text}` : tpl.text;
                    inp.dispatchEvent(new Event('input'));
                    inp.focus();
                    toast(`Đã chèn: ${tpl.label}`);
                  }
                });
              }, 190);
            }
          }
        });
      });

      function readFileAsDataUrl(file) {
        return new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result || ''));
          reader.onerror = () => reject(reader.error || new Error('Không đọc được file'));
          reader.readAsDataURL(file);
        });
      }

      async function handleLocalAttach(e, label) {
        const files = Array.from(e.target.files || []);
        if (!files.length) return;
        e.target.value = '';
        let okCount = 0;
        for (const file of files) {
          const kb = Math.max(1, Math.round(file.size / 1024));
          const display = `${file.name} (${kb}KB)`;
          if (state.backendConnected) {
            try {
              const dataUrl = await readFileAsDataUrl(file);
              const meta = await uploadFile({
                filename: file.name,
                contentBase64: dataUrl,
                mediaType: file.type || '',
              });
              state.uploadedFiles.push({
                uploadId: meta.uploadId,
                label: display,
                filename: meta.filename || file.name,
                isImage: Boolean(meta.isImage),
              });
              okCount += 1;
            } catch (err) {
              toast(`Lỗi tải ${file.name}: ${err.message}`);
            }
          } else {
            if (!state.attachedFiles.includes(display)) state.attachedFiles.push(display);
            okCount += 1;
          }
        }
        renderAttachedBar();
        if (okCount > 0) toast(`Đã đính kèm ${okCount} ${label}`);
      }
      $('attach-file-input').addEventListener('change', (e) => handleLocalAttach(e, 'file'));
      $('attach-img-input').addEventListener('change', (e) => handleLocalAttach(e, 'ảnh'));

      // Composer selectors (custom dark picker — matches Settings aesthetic)
      $('mode-btn').addEventListener('click', () => {
        openCustomPicker({
          title: 'Chế độ Agent',
          value: state.mode,
          mono: false,
          options: [
            { value: 'build', label: 'Build — Sửa code & chạy lệnh' },
            { value: 'plan', label: 'Plan — Lập kế hoạch trước' },
            { value: 'review', label: 'Review — Chỉ đọc & đánh giá' },
          ],
          onSelect: (val) => { state.mode = val; renderComposerControls(); toast(`Mode: ${val}`); }
        });
      });
      $('model-btn').addEventListener('click', () => {
        const preset = PROVIDER_PRESETS[state.settings.presetProvider] || PROVIDER_PRESETS.openai;
        const pool = [...new Set([state.model, ...preset.models, 'gpt-4o', 'gemini-2.5-pro', 'claude-3.7-sonnet', 'deepseek-chat'])];
        openCustomPicker({
          title: 'Chọn Model nhanh',
          value: state.model,
          mono: true,
          options: pool.map((m) => ({ value: m, label: m })),
          onSelect: (val) => {
            state.model = val;
            renderComposerControls();
            persistSettingsBundle(true);
            toast(`Model: ${val}`);
          }
        });
      });
      $('policy-btn').addEventListener('click', () => {
        state.policy = state.policy === 'ask' ? 'auto' : 'ask';
        renderComposerControls();
        persistSettingsBundle(true);
        toast(state.policy === 'ask' ? 'Safe: Ask shell' : 'Auto-allow tools');
      });

      // Header & responsive drawers
      $('toggle-left-btn').addEventListener('click', () => {
        const rail = $('left-rail');
        if (window.innerWidth >= 768) {
          state.leftCollapsed = !state.leftCollapsed;
          rail.classList.toggle('md:hidden', state.leftCollapsed);
        } else {
          rail.classList.toggle('-translate-x-full');
          $('backdrop').classList.toggle('hidden', rail.classList.contains('-translate-x-full'));
        }
      });
      $('toggle-workspace-btn').addEventListener('click', () => {
        const wp = $('workspace-panel');
        if (window.innerWidth >= 1024) {
          wp.classList.toggle('lg:hidden');
        } else {
          state.panelOpenMobile = !state.panelOpenMobile;
          wp.classList.toggle('translate-x-full', !state.panelOpenMobile);
          $('backdrop').classList.toggle('hidden', !state.panelOpenMobile);
        }
      });
      $('close-workspace-btn').addEventListener('click', () => {
        state.panelOpenMobile = false;
        $('workspace-panel').classList.add('translate-x-full');
        $('backdrop').classList.add('hidden');
      });
      $('backdrop').addEventListener('click', () => {
        state.panelOpenMobile = false;
        $('workspace-panel').classList.add('translate-x-full');
        if (window.innerWidth < 768) $('left-rail').classList.add('-translate-x-full');
        $('backdrop').classList.add('hidden');
      });
      $('top-gate-btn').addEventListener('click', () => switchPanelTab('terminal'));
      $('plan-strip').classList.add('cursor-pointer');
      $('plan-strip').addEventListener('click', () => {
        switchPanelTab('tasks');
        if (window.innerWidth < 1024) {
          state.panelOpenMobile = true;
          $('workspace-panel').classList.remove('translate-x-full');
          $('backdrop').classList.remove('hidden');
        }
      });

      function addNewTaskFromInput() {
        const inp = $('new-task-input');
        const label = (inp.value || '').trim();
        if (!label) return;
        const s = cur();
        if (!Array.isArray(s.plan)) s.plan = [];
        s.plan.push({ label, status: 'todo' });
        inp.value = '';
        renderPlanStrip();
        renderTasksPane();
        syncSessionPlan(s);
        toast('Đã thêm task');
      }
      $('add-task-btn').addEventListener('click', addNewTaskFromInput);
      $('new-task-input').addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { e.preventDefault(); addNewTaskFromInput(); }
      });
      $('tasks-list').addEventListener('click', (e) => {
        const s = cur();
        if (!Array.isArray(s.plan)) s.plan = [];
        const cyc = e.target.closest('.task-cycle');
        if (cyc) {
          const t = s.plan[Number(cyc.getAttribute('data-cycle-task'))];
          if (t) {
            t.status = t.status === 'todo' ? 'active' : t.status === 'active' ? 'done' : 'todo';
            renderPlanStrip();
            renderTasksPane();
            syncSessionPlan(s);
          }
          return;
        }
        const del = e.target.closest('.task-del');
        if (del) {
          s.plan.splice(Number(del.getAttribute('data-del-task')), 1);
          renderPlanStrip();
          renderTasksPane();
          syncSessionPlan(s);
          return;
        }
        const run = e.target.closest('.task-run');
        if (run) {
          const t = s.plan[Number(run.getAttribute('data-run-task'))];
          if (t) {
            t.status = 'active';
            renderPlanStrip();
            renderTasksPane();
            syncSessionPlan(s);
            const inp = $('chat-input');
            inp.value = `Thực hiện task: ${t.label}`;
            inp.dispatchEvent(new Event('input'));
            inp.focus();
            if (window.innerWidth < 1024) {
              state.panelOpenMobile = false;
              $('workspace-panel').classList.add('translate-x-full');
              $('backdrop').classList.add('hidden');
            }
          }
        }
      });

      // Copy / Export / Events
      async function loadAuditEntries() {
        if (!state.backendConnected) {
          state.auditEntries = [];
          renderWorkspacePanel();
          return;
        }
        try {
          const res = await fetchAuditLog(100);
          state.auditEntries = Array.isArray(res && res.entries) ? res.entries : [];
          renderWorkspacePanel();
        } catch (err) {
          toast(`Lỗi tải Audit Log: ${err.message}`);
        }
      }
      $('events-mode-sse')?.addEventListener('click', () => {
        state.eventsViewMode = 'sse';
        renderWorkspacePanel();
      });
      $('events-mode-audit')?.addEventListener('click', () => {
        state.eventsViewMode = 'audit';
        renderWorkspacePanel();
        loadAuditEntries();
      });
      $('copy-sse-btn').addEventListener('click', () => {
        if (state.eventsViewMode === 'audit') {
          copyText(JSON.stringify(state.auditEntries, null, 2), 'Đã copy Audit JSON');
        } else {
          copyText(JSON.stringify(cur().events, null, 2), 'Đã copy SSE JSON');
        }
      });
      $('clear-sse-btn').addEventListener('click', async () => {
        if (state.eventsViewMode === 'audit') {
          if (state.backendConnected) {
            try {
              await clearAuditLog();
              state.auditEntries = [];
              renderWorkspacePanel();
              toast('Đã xóa Audit Log');
            } catch (err) {
              toast(`Lỗi xóa Audit Log: ${err.message}`);
            }
          } else {
            state.auditEntries = [];
            renderWorkspacePanel();
          }
          return;
        }
        cur().events = [];
        renderWorkspacePanel();
        toast('Đã xóa log');
      });
      $('copy-api-btn').addEventListener('click', () => copyText($('api-code').textContent, 'Đã copy FastAPI code'));
      $('export-session-btn').addEventListener('click', () => {
        const s = cur();
        const md = `# ${s.title}\n\n` + s.items.map((i) => (i.text ? `### ${i.kind}\n${i.text}` : `- [${i.kind}] ${i.verb || i.name || i.tool || ''}`)).join('\n\n');
        copyText(md, 'Đã copy phiên chat (Markdown)');
      });

      // Modals & Cmd+K
      $('cmdk-btn').addEventListener('click', () => openCmdk(true));
      $('cmdk-input').addEventListener('input', (e) => renderCmdk(e.target.value));
      $('cmdk-list').addEventListener('click', (e) => {
        const b = e.target.closest('.cmdk-row');
        if (!b) return;
        const idx = Number(b.getAttribute('data-cmdk-idx'));
        openCmdk(false);
        if (COMMANDS[idx]) COMMANDS[idx].action();
      });
      $('cmdk-modal').addEventListener('click', (e) => { if (e.target.id === 'cmdk-modal') openCmdk(false); });

      $('open-settings-btn').addEventListener('click', () => openSettings(true));
      $('close-settings-btn').addEventListener('click', () => openSettings(false));
      $('settings-modal').addEventListener('click', (e) => { if (e.target.id === 'settings-modal') openSettings(false); });
      document.querySelectorAll('.stab').forEach((b) => {
        b.addEventListener('click', () => {
          state.settingsTab = b.getAttribute('data-stab');
          renderSettingsBody();
          if (state.settingsTab === 'agent') loadMemorySummary();
        });
      });
      $('settings-body').addEventListener('input', (e) => {
        const f = e.target.getAttribute('data-sfield');
        if (!f || !settingsDraft) return;
        settingsDraft[f] = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
        if (f === 'theme') applyThemePreview(settingsDraft[f]);
        updateSettingsDirty(true);
      });
      $('settings-body').addEventListener('change', (e) => {
        if (e.target.getAttribute('data-sfield-model')) {
          state.model = e.target.value;
          renderComposerControls();
          persistSettingsBundle(true);
          toast(`Model: ${state.model}`);
          return;
        }
        const f = e.target.getAttribute('data-sfield');
        if (!f || !settingsDraft) return;
        settingsDraft[f] = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
        if (f === 'theme') applyThemePreview(settingsDraft[f]);
        updateSettingsDirty(true);
        if (f === 'presetProvider') {
          const firstModel = (PROVIDER_PRESETS[settingsDraft.presetProvider] || PROVIDER_PRESETS.openai).models[0];
          state.model = firstModel;
          state.settings.presetProvider = settingsDraft.presetProvider;
          state.llmTestResult = null;
          renderComposerControls();
          renderSettingsBody();
          persistSettingsBundle(true);
          return;
        }
        if (f === 'condenserEnabled' || f === 'subagentsEnabled') renderSettingsBody();
      });
      $('custom-picker-close').addEventListener('click', closeCustomPicker);
      $('custom-picker-overlay').addEventListener('click', (e) => {
        if (e.target === $('custom-picker-overlay')) closeCustomPicker();
      });
      $('custom-picker-search').addEventListener('input', (e) => {
        renderCustomPickerItems(e.target.value);
      });
      $('custom-picker-list').addEventListener('click', (e) => {
        const item = e.target.closest('[data-picker-val]');
        if (!item || !activePicker) return;
        const val = item.getAttribute('data-picker-val');
        const cb = activePicker.onSelect;
        closeCustomPicker();
        if (cb) cb(val);
      });
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && activePicker) closeCustomPicker();
      });

      $('settings-body').addEventListener('click', async (e) => {
        const pickBtn = e.target.closest('[data-open-picker]');
        if (pickBtn) {
          const cfg = getPickerConfig(pickBtn.getAttribute('data-open-picker'));
          if (cfg) openCustomPicker(cfg);
          return;
        }
        const pmBtn = e.target.closest('.pmode-btn');
        if (pmBtn && settingsDraft) {
          settingsDraft.providerMode = pmBtn.getAttribute('data-pmode');
          state.llmTestResult = null;
          updateSettingsDirty(true);
          renderSettingsBody();
          return;
        }
        if (e.target.closest('#test-llm-btn')) {
          if (!state.backendConnected) {
            toast('Chưa kết nối backend FastAPI');
            return;
          }
          state.llmTesting = true;
          state.llmTestResult = null;
          renderSettingsBody();
          try {
            const res = await testLlmConnection({ model: state.model, settings: settingsDraft || state.settings });
            state.llmTestResult = res;
            if (res && res.ok) toast(`Kết nối LLM OK (${res.latencyMs || 1}ms)`);
            else toast(`Test LLM thất bại`);
          } catch (err) {
            state.llmTestResult = { ok: false, error: err.message };
            toast(`Lỗi test LLM: ${err.message}`);
          } finally {
            state.llmTesting = false;
            renderSettingsBody();
          }
          return;
        }
        if (e.target.closest('#clear-memory-btn')) {
          if (!state.backendConnected) {
            toast('Chưa kết nối backend FastAPI');
            return;
          }
          try {
            await clearMemory();
            state.memorySummary = { enabled: Boolean(state.settings.persistentMemory), count: 0, entries: [] };
            renderSettingsBody();
            toast('Đã xóa Persistent Memory');
          } catch (err) {
            toast(`Lỗi xóa memory: ${err.message}`);
          }
          return;
        }
        const saToggle = e.target.closest('.sa-toggle');
        if (saToggle) {
          const i = Number(saToggle.getAttribute('data-toggle-sa'));
          state.subagents[i].enabled = !state.subagents[i].enabled;
          renderSettingsBody();
          persistSettingsBundle(true);
          return;
        }
        const saDel = e.target.closest('.sa-del');
        if (saDel) {
          state.subagents.splice(Number(saDel.getAttribute('data-del-sa')), 1);
          renderSettingsBody();
          persistSettingsBundle(true);
          return;
        }
        if (e.target.closest('#open-add-sa-btn')) {
          state.showAddSubagent = true;
          renderSettingsBody();
          return;
        }
        if (e.target.closest('#cancel-sa-btn')) {
          state.showAddSubagent = false;
          renderSettingsBody();
          return;
        }
        if (e.target.closest('#confirm-sa-btn')) {
          const name = ($('new-sa-name').value || '').trim().replace(/^@/, '');
          const model = ($('new-sa-model').value || '').trim() || state.model;
          const rawTools = ($('new-sa-tools')?.value || '').trim();
          const tools = rawTools ? rawTools.split(',').map((t) => t.trim()).filter(Boolean) : [];
          const desc = ($('new-sa-desc').value || '').trim() || 'Subagent chuyên biệt.';
          const prompt = ($('new-sa-prompt').value || '').trim();
          if (!name) { toast('Nhập tên subagent nhé'); return; }
          state.subagents.push({ name, model, tools, description: desc, prompt, enabled: true });
          state.showAddSubagent = false;
          renderSettingsBody();
          persistSettingsBundle(true);
          toast(`Đã thêm @${name}`);
          return;
        }
        const pBtn = e.target.closest('.set-policy-btn');
        if (pBtn) {
          state.policy = pBtn.getAttribute('data-set-policy');
          renderComposerControls();
          renderSettingsBody();
          persistSettingsBundle(true);
          toast(state.policy === 'ask' ? 'Safe: Ask shell' : 'Auto-allow tools');
          return;
        }
        const rtBtn = e.target.closest('.rt-btn');
        if (rtBtn && settingsDraft) {
          settingsDraft.runtimeMode = rtBtn.getAttribute('data-rt');
          updateSettingsDirty(true);
          renderSettingsBody();
          return;
        }
        const intTest = e.target.closest('.int-test-btn');
        if (intTest) {
          if (!state.backendConnected) {
            toast('Chưa kết nối backend FastAPI');
            return;
          }
          const id = intTest.getAttribute('data-test-int');
          const it = state.integrations.find((x) => x.id === id);
          if (!it) return;
          const typedTok = ($(`int-token-${id}`)?.value || '').trim();
          state.integrationTestStatus[id] = { testing: true };
          renderSettingsBody();
          try {
            const res = await testIntegration({ id, token: typedTok });
            state.integrationTestStatus[id] = res;
            if (res && res.ok) {
              if (res.detail) it.detail = res.detail;
              toast(`${it.name}: ${res.detail || 'OK'}`);
            } else {
              toast(`${it.name}: lỗi xác thực`);
            }
          } catch (err) {
            state.integrationTestStatus[id] = { ok: false, error: err.message };
            toast(`Lỗi test ${it.name}: ${err.message}`);
          }
          renderSettingsBody();
          return;
        }
        if (e.target.closest('#import-skill-zip-btn')) {
          if (!state.backendConnected) {
            toast('Cần kết nối backend để import skill');
            return;
          }
          $('skill-zip-input')?.click();
          return;
        }
        const delSkill = e.target.closest('.del-skill-btn');
        if (delSkill) {
          const sname = delSkill.getAttribute('data-del-skill');
          if (!sname || !state.backendConnected) return;
          try {
            await deleteSkill(sname);
            state.skills = state.skills.filter((sk) => sk.name !== sname);
            state.skillError = '';
            renderSettingsBody();
            toast(`Đã xóa skill ${sname}`);
          } catch (err) {
            toast(`Lỗi xóa skill: ${err.message}`);
          }
          return;
        }
        const intEdit = e.target.closest('.int-edit-btn');
        if (intEdit) {
          const id = intEdit.getAttribute('data-edit-int');
          state.editingIntegration = state.editingIntegration === id ? null : id;
          renderSettingsBody();
          return;
        }
        const intSave = e.target.closest('.int-save-btn');
        if (intSave) {
          const id = intSave.getAttribute('data-save-int');
          const it = state.integrations.find((x) => x.id === id);
          const tok = ($(`int-token-${id}`)?.value || '').trim();
          if (it) {
            if (!tok) {
              toast(`Nhập token cho ${it.name} trước nhé`);
              return;
            }
            const secretName = `${id.toUpperCase()}_TOKEN`;
            const existing = state.secrets.find((sec) => sec.name === secretName);
            if (existing) existing.value = tok;
            else state.secrets.push({ name: secretName, value: tok });
            it.connected = true;
            it.detail = `Secret: ${secretName} (${tok.slice(0, 4)}••••)`;
            state.editingIntegration = null;
            renderSettingsBody();
            persistSettingsBundle(true);
            toast(`Đã lưu token ${it.name}`);
          }
          return;
        }
        const intDisc = e.target.closest('.int-disc-btn');
        if (intDisc) {
          const id = intDisc.getAttribute('data-disc-int');
          const it = state.integrations.find((x) => x.id === id);
          if (it) {
            const secretName = `${id.toUpperCase()}_TOKEN`;
            state.secrets = state.secrets.filter((sec) => sec.name !== secretName);
            it.connected = false;
            it.detail = '';
            renderSettingsBody();
            persistSettingsBundle(true);
            toast(`Đã ngắt kết nối ${it.name}`);
          }
          return;
        }
        if (e.target.closest('#open-add-mcp-btn')) {
          state.showAddMcp = true;
          renderSettingsBody();
          return;
        }
        if (e.target.closest('#cancel-mcp-btn')) {
          state.showAddMcp = false;
          renderSettingsBody();
          return;
        }
        if (e.target.closest('#confirm-mcp-btn')) {
          const name = ($('new-mcp-name')?.value || '').trim();
          const endpoint = ($('new-mcp-endpoint')?.value || '').trim();
          const scope = ($('new-mcp-scope')?.value || '').trim() || 'read_only';
          if (!name) { toast('Nhập tên MCP server trước nha'); return; }
          state.mcpServers.push({ name, transport: state.newMcpTransport, endpoint: endpoint || '', scope, enabled: true });
          state.showAddMcp = false;
          renderSettingsBody();
          persistSettingsBundle(true);
          toast(`Đã thêm MCP: ${name}`);
          return;
        }
        const mcpTest = e.target.closest('.mcp-test');
        if (mcpTest) {
          if (!state.backendConnected) {
            toast('Chưa kết nối backend FastAPI');
            return;
          }
          const idx = Number(mcpTest.getAttribute('data-test-mcp'));
          const srv = state.mcpServers[idx];
          if (!srv) return;
          state.mcpTestStatus[srv.name] = { testing: true };
          renderSettingsBody();
          try {
            const res = await testMcpServer(srv);
            state.mcpTestStatus[srv.name] = res;
            if (res && res.ok) toast(`MCP ${srv.name}: ${res.count || 0} tools`);
            else toast(`MCP ${srv.name}: lỗi kết nối`);
          } catch (err) {
            state.mcpTestStatus[srv.name] = { ok: false, error: err.message };
            toast(`Lỗi test MCP: ${err.message}`);
          }
          renderSettingsBody();
          return;
        }
        const mcpDel = e.target.closest('.mcp-del');
        if (mcpDel) {
          const removed = state.mcpServers.splice(Number(mcpDel.getAttribute('data-del-mcp')), 1);
          if (removed[0]) delete state.mcpTestStatus[removed[0].name];
          renderSettingsBody();
          persistSettingsBundle(true);
          if (removed[0]) toast(`Đã xóa MCP: ${removed[0].name}`);
          return;
        }
        const mcpBtn = e.target.closest('.mcp-toggle');
        if (mcpBtn) {
          const i = Number(mcpBtn.getAttribute('data-toggle-mcp'));
          state.mcpServers[i].enabled = !state.mcpServers[i].enabled;
          renderSettingsBody();
          persistSettingsBundle(true);
          return;
        }
        const delSec = e.target.closest('.del-secret-btn');
        if (delSec) {
          state.secrets.splice(Number(delSec.getAttribute('data-del-secret')), 1);
          renderSettingsBody();
          persistSettingsBundle(true);
          return;
        }
        if (e.target.closest('#add-secret-btn')) {
          state.showAddSecret = true;
          renderSettingsBody();
          setTimeout(() => $('new-secret-name')?.focus(), 20);
          return;
        }
        if (e.target.closest('#cancel-secret-btn')) {
          state.showAddSecret = false;
          renderSettingsBody();
          return;
        }
        if (e.target.closest('#confirm-secret-btn')) {
          const name = ($('new-secret-name')?.value || '').trim().toUpperCase().replace(/[^A-Z0-9_]/g, '_');
          const value = ($('new-secret-value')?.value || '').trim();
          if (!name || !value) {
            toast('Nhập đầy đủ tên biến và giá trị secret nhé');
            return;
          }
          const existing = state.secrets.find((sec) => sec.name === name);
          if (existing) existing.value = value;
          else state.secrets.push({ name, value });
          state.showAddSecret = false;
          renderSettingsBody();
          persistSettingsBundle(true);
          toast(`Đã lưu secret ${name}`);
        }
      });
      $('settings-reset-btn').addEventListener('click', () => {
        settingsDraft = { ...state.settings };
        state.llmTestResult = null;
        applyThemePreview(state.settings.theme);
        applyLanguage(state.settings.language);
        updateSettingsDirty(false);
        renderSettingsBody();
      });
      $('settings-save-btn').addEventListener('click', async () => {
        state.settings = { ...settingsDraft };
        cur().maxIterations = Number(state.settings.maxIterations) || 20;
        applyThemePreview(state.settings.theme);
        updateSettingsDirty(false);
        renderWorkspacePanel();
        if (state.backendConnected) {
          await persistSettingsBundle(false);
        } else {
          toast('Đã lưu Settings');
        }
      });

      $('open-palette-btn')?.addEventListener('click', () => openCommandPalette());
      document.addEventListener('keydown', (e) => {
        if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
          e.preventDefault();
          const ov = document.getElementById('gow-pro-overlay');
          if (ov && !ov.classList.contains('hidden')) closeProOverlay();
          else openCommandPalette();
        } else if (e.key === 'Escape') {
          closeProOverlay();
          openCmdk(false);
          openSettings(false);
          closeMenus();
        }
      });

      function openAuthModal(open, errMsg = '') {
        const modal = $('auth-modal');
        if (!modal) return;
        const errEl = $('auth-error-text');
        if (errEl) {
          if (errMsg) {
            errEl.textContent = errMsg;
            errEl.classList.remove('hidden');
          } else {
            errEl.textContent = '';
            errEl.classList.add('hidden');
          }
        }
        if (open) {
          modal.classList.remove('hidden');
          modal.classList.add('flex');
          setTimeout(() => $('auth-token-input')?.focus(), 30);
        } else {
          modal.classList.add('hidden');
          modal.classList.remove('flex');
        }
      }

      async function submitAuthToken() {
        const inp = $('auth-token-input');
        const tok = (inp?.value || '').trim();
        if (!tok) {
          openAuthModal(true, 'Vui lòng nhập token.');
          return;
        }
        try {
          await verifyAuthToken(tok);
          setAuthToken(tok);
          if (inp) inp.value = '';
          openAuthModal(false);
          await hydrateFromBackend();
          toast('Xác thực thành công');
        } catch (err) {
          openAuthModal(true, err.status === 401 ? 'Token không hợp lệ.' : `Lỗi xác thực: ${err.message}`);
        }
      }
      $('auth-submit-btn')?.addEventListener('click', submitAuthToken);
      $('auth-token-input')?.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          submitAuthToken();
        }
      });

      async function loadMemorySummary() {
        if (!state.backendConnected) return;
        try {
          const [memRes, skillsRes] = await Promise.all([
            fetchMemory().catch(() => null),
            fetchSkills().catch(() => null),
          ]);
          if (memRes) state.memorySummary = memRes;
          if (skillsRes && Array.isArray(skillsRes.skills)) state.skills = skillsRes.skills;
          if (state.settingsTab === 'agent' && !$('settings-modal').classList.contains('hidden')) {
            renderSettingsBody();
          }
        } catch (_) {}
      }

      async function hydrateFromBackend() {
        try {
          const health = await fetchHealth();
          if (!health || health.status !== 'ok') return;
          state.backendConnected = true;
          state.backendMode = health.mode || (health.llmConfigured ? 'live' : 'demo');

          if (health.authRequired && !getAuthToken()) {
            openAuthModal(true);
            updateApiStatusCard();
            return;
          }

          const [ws, settingsRes, filesRes, diffsRes, sessionsRes, workspacesRes, branchesRes] = await Promise.all([
            fetchWorkspace(),
            fetchSettings(),
            fetchFiles('', 300),
            fetchDiffs(),
            fetchSessions(),
            fetchWorkspaces().catch(() => null),
            fetchGitBranches().catch(() => null),
          ]);

          if (ws) {
            state.project = ws.project || state.project;
            state.branch = ws.branch || state.branch;
          }
          if (branchesRes && Array.isArray(branchesRes.branches)) {
            state.gitBranches = branchesRes.branches;
            if (branchesRes.current) state.branch = branchesRes.current;
          }

          const projSel = $('project-select');
          if (projSel) {
            if (workspacesRes && Array.isArray(workspacesRes.workspaces) && workspacesRes.workspaces.length) {
              state.workspaces = workspacesRes.workspaces;
              projSel.innerHTML = workspacesRes.workspaces
                .map((w) => `<option value="${esc(w.path)}" class="bg-elevated text-ink"${w.active ? ' selected' : ''}>${esc(w.name)}</option>`)
                .join('');
              const activeWs = workspacesRes.workspaces.find((w) => w.active);
              if (activeWs) {
                projSel.value = activeWs.path;
                state.project = activeWs.name || state.project;
              }
            } else {
              projSel.innerHTML = `<option value="${esc(state.project)}" class="bg-elevated text-ink">${esc(state.project)}</option>`;
              projSel.value = state.project;
            }
          }

          if (settingsRes) {
            if (settingsRes.model) state.model = settingsRes.model;
            if (settingsRes.policy) state.policy = settingsRes.policy;
            if (settingsRes.settings) {
              state.settings = { ...state.settings, ...settingsRes.settings };
              applyThemePreview(state.settings.theme);
              applyLanguage(state.settings.language);
            }
            if (Array.isArray(settingsRes.subagents)) state.subagents = settingsRes.subagents;
            if (Array.isArray(settingsRes.secrets)) state.secrets = settingsRes.secrets;
            if (Array.isArray(settingsRes.integrations)) state.integrations = settingsRes.integrations;
            if (Array.isArray(settingsRes.mcpServers)) state.mcpServers = settingsRes.mcpServers;
          }

          if (filesRes && Array.isArray(filesRes.files) && filesRes.files.length) {
            state.workspaceFiles = filesRes.files;
            state.fileCache = {};
            state.selectedFile = filesRes.files[0].path;
            loadWorkspaceFile(state.selectedFile);
          }

          if (sessionsRes && Array.isArray(sessionsRes.sessions) && sessionsRes.sessions.length) {
            state.sessions = sessionsRes.sessions;
            state.activeSessionId = sessionsRes.sessions[0].id;
          }

          if (diffsRes && Array.isArray(diffsRes.diffs)) {
            cur().diffs = diffsRes.diffs;
          }

          state.terminal = [];
          openAuthModal(false);
          updateApiStatusCard();
          renderAll();
        } catch (err) {
          if (err && err.status === 401) {
            setAuthToken('');
            openAuthModal(true, 'Phiên xác thực hết hạn hoặc token sai.');
            updateApiStatusCard();
            return;
          }
          // Offline preview fallback when opened without FastAPI server
          state.backendConnected = false;
          state.backendMode = 'offline';
          updateApiStatusCard();
        }
      }

      applyLanguage(state.settings.language);
      renderAll();
      hydrateFromBackend();


})();
