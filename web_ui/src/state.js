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

