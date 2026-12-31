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

