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

