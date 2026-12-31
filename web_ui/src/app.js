import { PROVIDER_PRESETS } from './data/providers.js';
import { PROMPT_TEMPLATES } from './data/prompts.js';
import { SETTINGS_META } from './data/settings-meta.js';
import { WORKSPACE_FILES } from './data/files.js';
import { ATTACH_ICONS, INTEGRATION_ICONS } from './utils/icons.js';
import { $, esc } from './utils/dom.js';
import {
  getAuthToken,
  setAuthToken,
  fetchHealth,
  verifyAuthToken,
  fetchWorkspace,
  fetchFiles,
  fetchFileContent,
  fetchDiffs,
  runTerminal,
  uploadFile,
  fetchSessions,
  fetchSession,
  createSession,
  updateSession,
  deleteSession,
  compactSession,
  cancelSessionRun,
  resolveApproval,
  fetchSettings,
  saveSettings,
  testLlmConnection,
  testMcpServer,
  fetchMemory,
  clearMemory,
  saveFileContent,
  revertGitFile,
  commitGitChanges,
  fetchAuditLog,
  clearAuditLog,
  mergeSessionWorktree,
  cleanupSessionWorktree,
  fetchSkills,
  uploadSkillZip,
  deleteSkill,
  testIntegration,
  fetchWorkspaces,
  switchWorkspace,
  stageGitFiles,
  fetchGitBranches,
  checkoutGitBranch,
  pushGitChanges,
  buildTerminalWsUrl,
  fetchRepoMap,
  fetchCheckpoints,
  fetchPrDraft,
  createPullRequestApi,
  rewindSession,
  sendPromptStream,
} from './services/api.js';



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
