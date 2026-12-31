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

