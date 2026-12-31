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
