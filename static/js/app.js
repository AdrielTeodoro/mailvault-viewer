/**
 * MailVault Viewer - Script Principal do Leitor Offline
 * Suporte a Tema Claro / Escuro, Seletor Nativo do Windows e Onboarding
 */

const state = {
    currentDirectory: '',
    currentFolder: 'all',
    searchQuery: '',
    searchField: 'all',          // 'all', 'subject', 'from', 'to'
    filterDateFrom: '',          // 'YYYY-MM-DDTHH:MM'
    filterDateTo: '',            // 'YYYY-MM-DDTHH:MM'
    filterYear: 'all',           // 'all' ou ano específico (ex: '2026')
    filterScope: 'all',          // 'all' ou 'current'
    filterHasAttachments: false,
    sortAscending: false,
    selectedEmailId: null,
    emails: [],
    folders: [],
    activeEmailDetail: null,
    activeViewMode: 'html',
    isDarkMode: false,
    // Paginação sob demanda e controle de fluxo
    page: 1,
    pageSize: 50,
    totalEmails: 0,
    totalPages: 1,
    isLoadingMore: false,
    isInitialLoading: false
};

// =====================================================================
// 1. GERENCIAMENTO DE TEMA (CLARO / ESCURO)
// =====================================================================

function initTheme() {
    const savedTheme = localStorage.getItem('mailvault_theme');
    const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    const isDark = savedTheme === 'dark' || (!savedTheme && prefersDark);
    
    setTheme(isDark, false);

    const themeBtn = document.getElementById('btn-theme-toggle');
    if (themeBtn) {
        themeBtn.addEventListener('click', () => {
            const currentDark = document.documentElement.classList.contains('dark');
            setTheme(!currentDark, true);
        });
    }
}

function setTheme(isDark, saveToStorage = true) {
    state.isDarkMode = isDark;
    const sunIcon = document.getElementById('theme-icon-sun');
    const moonIcon = document.getElementById('theme-icon-moon');

    if (isDark) {
        document.documentElement.classList.add('dark');
        sunIcon?.classList.remove('hidden');
        moonIcon?.classList.add('hidden');
        if (saveToStorage) localStorage.setItem('mailvault_theme', 'dark');
    } else {
        document.documentElement.classList.remove('dark');
        sunIcon?.classList.add('hidden');
        moonIcon?.classList.remove('hidden');
        if (saveToStorage) localStorage.setItem('mailvault_theme', 'light');
    }
}

// =====================================================================
// 2. TUTORIAL INTERATIVO (ONBOARDING)
// =====================================================================

const TUTORIAL_STEPS = [
    {
        number: 1,
        title: "1. Escolha a Pasta com seus Backups",
        desc: "Clique no botão azul 'Selecionar Pasta no Windows' na barra lateral para abrir o explorador de arquivos e escolher a pasta onde você guardou seus arquivos .eml ou .msg. O MailVault Viewer indexa suas mensagens automaticamente.",
        icon: "folder-search",
        highlightId: "sidebar-folder-card"
    },
    {
        number: 2,
        title: "2. Pesquisa Instantânea e Filtros Avançados",
        desc: "Use a barra superior para localizar qualquer e-mail por remetente, destinatário, assunto ou conteúdo, além de filtros avançados por data, hora, ano e anexos. Pressione '/' ou 'Ctrl+K' a qualquer momento para buscar.",
        icon: "search",
        highlightId: "header-search-bar"
    },
    {
        number: 3,
        title: "3. Leitura Segura e Anexos",
        desc: "Clique em qualquer mensagem da lista para abrir a leitura em uma folha branca de alto contraste, garantindo legibilidade para tabelas, imagens e links, com alternância entre HTML e texto puro e download de anexos com um clique.",
        icon: "mail-open",
        highlightId: "email-detail-container"
    },
    {
        number: 4,
        title: "4. Modo Escuro e Central de Ajuda",
        desc: "Alterne entre Modo Claro e Escuro pelo ícone de Sol/Lua no topo. Se quiser rever este tutorial do MailVault Viewer a qualquer momento, basta clicar no botão 'Tutorial' no cabeçalho.",
        icon: "help-circle",
        highlightId: "btn-open-tutorial"
    }
];

let currentTutorialStep = 0;

function checkFirstTimeTutorial() {
    const visto = localStorage.getItem('mailvault_tutorial_visto');
    if (!visto) {
        setTimeout(() => {
            openWelcomeTutorialModal();
        }, 600);
    }
}

function openWelcomeTutorialModal() {
    const modal = document.getElementById('welcome-tutorial-modal');
    modal?.classList.remove('hidden');
}

function closeWelcomeTutorialModal() {
    const modal = document.getElementById('welcome-tutorial-modal');
    modal?.classList.add('hidden');
}

function startGuidedTutorial() {
    closeWelcomeTutorialModal();
    currentTutorialStep = 0;
    renderTutorialStep(currentTutorialStep);
    const modal = document.getElementById('guided-tutorial-modal');
    modal?.classList.remove('hidden');
}

function closeGuidedTutorial() {
    const modal = document.getElementById('guided-tutorial-modal');
    modal?.classList.add('hidden');
    localStorage.setItem('mailvault_tutorial_visto', 'true');
}

function renderTutorialStep(stepIndex) {
    const step = TUTORIAL_STEPS[stepIndex];
    if (!step) return;

    document.getElementById('tutorial-step-number').textContent = step.number;
    document.getElementById('tutorial-step-title').textContent = step.title;
    document.getElementById('tutorial-step-desc').textContent = step.desc;

    const iconWrap = document.getElementById('tutorial-step-icon-wrap');
    if (iconWrap) {
        iconWrap.innerHTML = `<i data-lucide="${step.icon}" class="w-6 h-6"></i>`;
    }

    // Atualizar pontinhos indicadores
    const dots = document.querySelectorAll('.tutorial-dot');
    dots.forEach((dot, idx) => {
        if (idx === stepIndex) {
            dot.className = 'tutorial-dot w-2.5 h-2.5 rounded-full bg-blue-600';
        } else {
            dot.className = 'tutorial-dot w-2 h-2 rounded-full bg-slate-300 dark:bg-slate-700';
        }
    });

    // Botões
    const prevBtn = document.getElementById('btn-tutorial-prev');
    const nextBtn = document.getElementById('btn-tutorial-next');

    if (stepIndex === 0) {
        prevBtn?.classList.add('hidden');
    } else {
        prevBtn?.classList.remove('hidden');
    }

    if (stepIndex === TUTORIAL_STEPS.length - 1) {
        nextBtn.innerHTML = `<span>Concluir</span><i data-lucide="check" class="w-3.5 h-3.5"></i>`;
    } else {
        nextBtn.innerHTML = `<span>Próximo</span><i data-lucide="arrow-right" class="w-3.5 h-3.5"></i>`;
    }

    initLucide();
}

// =====================================================================
// 3. SELETOR NATIVO DE PASTA DO WINDOWS (EXPLORADOR DE ARQUIVOS)
// =====================================================================

async function triggerNativeFolderDialog() {
    const btnChange = document.getElementById('btn-change-folder');
    const btnModalNative = document.getElementById('btn-modal-native-dialog');

    try {
        if (btnChange) {
            btnChange.disabled = true;
            btnChange.innerHTML = `<i data-lucide="loader-2" class="w-3.5 h-3.5 animate-spin"></i><span>Aguardando seleção...</span>`;
        }
        if (btnModalNative) {
            btnModalNative.disabled = true;
            btnModalNative.innerHTML = `<i data-lucide="loader-2" class="w-3.5 h-3.5 animate-spin"></i><span>Abrindo...</span>`;
        }
        initLucide();

        const res = await fetch('/api/select-folder-dialog');
        if (res.ok) {
            const data = await res.json();
            if (data.selected) {
                // Fechar modal manual se estiver aberto
                document.getElementById('folder-modal')?.classList.add('hidden');
                // Iniciar monitoramento de progresso e recarregar
                startProgressPolling();
                await loadDirectory(true);
            }
        }
    } catch (e) {
        console.error('Erro ao acionar diálogo nativo do Windows:', e);
    } finally {
        if (btnChange) {
            btnChange.disabled = false;
            btnChange.innerHTML = `<i data-lucide="folder-search" class="w-3.5 h-3.5"></i><span>Selecionar Pasta no Windows</span>`;
        }
        if (btnModalNative) {
            btnModalNative.disabled = false;
            btnModalNative.innerHTML = `<i data-lucide="folder-search" class="w-3.5 h-3.5"></i><span>Procurar...</span>`;
        }
        initLucide();
    }
}

// =====================================================================
// 4. ESTILOS DE AVATARES E FORMATAÇÃO DE DATAS
// =====================================================================

function getAvatarStyle(name) {
    const PALETTE = [
        { bg: 'bg-[#3b82f6]', text: 'text-white' }, // Blue
        { bg: 'bg-[#8b5cf6]', text: 'text-white' }, // Purple
        { bg: 'bg-[#f59e0b]', text: 'text-white' }, // Amber
        { bg: 'bg-[#ec4899]', text: 'text-white' }, // Pink
        { bg: 'bg-[#14b8a6]', text: 'text-white' }, // Teal
        { bg: 'bg-[#6366f1]', text: 'text-white' }, // Indigo
        { bg: 'bg-[#fb7185]', text: 'text-white' }, // Rose
        { bg: 'bg-[#06b6d4]', text: 'text-white' }, // Cyan
        { bg: 'bg-[#10b981]', text: 'text-white' }, // Emerald
    ];

    let hash = 0;
    for (let i = 0; i < (name || '').length; i++) {
        hash = name.charCodeAt(i) + ((hash << 5) - hash);
    }
    const idx = Math.abs(hash) % PALETTE.length;
    return PALETTE[idx];
}

function getInitials(name) {
    if (!name) return '??';
    const clean = name.trim().replace(/[<>()[\]"']/g, '');
    const parts = clean.split(/\s+/).filter(p => p.length > 0);
    if (parts.length === 1) {
        return parts[0].substring(0, 2).toUpperCase();
    }
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function formatReferenceDate(isoString) {
    if (!isoString) return '';
    const cleanStr = String(isoString).replace(' ', 'T');
    const date = new Date(cleanStr);
    if (isNaN(date.getTime())) return String(isoString);
    const now = new Date();
    
    const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));
    
    const hours = String(date.getHours()).padStart(2, '0');
    const minutes = String(date.getMinutes()).padStart(2, '0');
    const timeStr = `${hours}:${minutes}`;

    const weekdays = ['domingo', 'segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado'];
    const months = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];

    if (diffDays >= 0 && diffDays < 7) {
        return `${weekdays[date.getDay()]}, ${timeStr}`;
    }
    return `${date.getDate()} ${months[date.getMonth()]} ${date.getFullYear() !== now.getFullYear() ? date.getFullYear() + ' ' : ''}${timeStr}`;
}

function initLucide() {
    if (window.lucide) {
        window.lucide.createIcons();
    }
}

// =====================================================================
// 5. INICIALIZAÇÃO DA INTERFACE, EVENTOS E POLLING DE PROGRESSO
// =====================================================================

let progressInterval = null;

function startProgressPolling() {
    if (progressInterval) clearInterval(progressInterval);
    const banner = document.getElementById('indexing-progress-banner');

    progressInterval = setInterval(async () => {
        try {
            const res = await fetch('/api/progress');
            if (!res.ok) return;
            const p = await res.json();

            if (p.is_indexing) {
                if (banner) {
                    banner.classList.remove('hidden', 'opacity-0');
                    document.getElementById('progress-title').textContent = 'Indexando backup de e-mails...';
                    document.getElementById('progress-percent').textContent = `${Math.round(p.percentage)}%`;
                    document.getElementById('progress-bar-fill').style.width = `${p.percentage}%`;
                    document.getElementById('progress-counts').textContent = 
                        `${p.processed.toLocaleString('pt-BR')} / ${p.total.toLocaleString('pt-BR')} arquivos`;
                    document.getElementById('progress-eta').textContent = 
                        p.eta_formatted ? `Tempo estimado: ${p.eta_formatted} (${Math.round(p.speed_fps)} arq/s)` : 'Calculando...';
                    document.getElementById('progress-details').textContent = p.current_file || 'Lendo cabeçalhos em paralelo...';
                }
            } else if (p.completed && banner && !banner.classList.contains('hidden')) {
                document.getElementById('progress-percent').textContent = '100%';
                document.getElementById('progress-bar-fill').style.width = '100%';
                document.getElementById('progress-title').textContent = 'Indexação concluída!';
                document.getElementById('progress-eta').textContent = 'Finalizado com sucesso';
                document.getElementById('progress-counts').textContent = 
                    `${p.total.toLocaleString('pt-BR')} arquivos indexados`;

                clearInterval(progressInterval);
                progressInterval = null;

                // Atualiza dados da pasta e lista de e-mails
                await loadDirectory(false);

                // Esconde a barra suavemente após 2 segundos
                setTimeout(() => {
                    banner.classList.add('transition-opacity', 'duration-500', 'opacity-0');
                    setTimeout(() => {
                        banner.classList.add('hidden');
                        banner.classList.remove('opacity-0', 'transition-opacity', 'duration-500');
                    }, 500);
                }, 2000);
            } else {
                clearInterval(progressInterval);
                progressInterval = null;
            }
        } catch (e) {
            console.error('Erro ao consultar progresso:', e);
        }
    }, 300);
}

document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initLucide();
    setupEvents();
    setupInfiniteScroll();
    loadDirectory(true);
    checkFirstTimeTutorial();
});

function setupEvents() {
    // 1. Busca ampla central com filtro no backend
    const searchInput = document.getElementById('search-input');
    const clearBtn = document.getElementById('btn-clear-search');
    const searchTrigger = document.getElementById('btn-search-trigger');
    let debounceTimer;

    searchInput.addEventListener('input', (e) => {
        state.searchQuery = e.target.value.trim();
        clearBtn.classList.toggle('hidden', state.searchQuery.length === 0);

        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
            state.page = 1;
            fetchEmails(true);
        }, 250);
    });

    clearBtn.addEventListener('click', () => {
        searchInput.value = '';
        state.searchQuery = '';
        clearBtn.classList.add('hidden');

        state.page = 1;
        fetchEmails(true);
    });

    searchTrigger.addEventListener('click', () => {
        state.searchQuery = searchInput.value.trim();
        state.page = 1;
        fetchEmails(true);
    });

    searchInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            clearTimeout(debounceTimer);
            state.searchQuery = searchInput.value.trim();
            state.page = 1;
            fetchEmails(true);
        }
    });

    // 1.1 Painel Compacto de Filtros Avançados
    const btnToggleFilters = document.getElementById('btn-toggle-filters');
    const filtersPanel = document.getElementById('advanced-filters-panel');
    const btnCloseFilters = document.getElementById('btn-close-filters-panel');
    const btnApplyFilters = document.getElementById('btn-apply-filters');
    const btnResetFilters = document.getElementById('btn-reset-filters');

    const inputDateFrom = document.getElementById('filter-date-from');
    const inputDateTo = document.getElementById('filter-date-to');
    const selectYear = document.getElementById('filter-year');
    const selectSearchField = document.getElementById('filter-search-field');
    const selectScope = document.getElementById('filter-scope');
    const checkHasAttachments = document.getElementById('filter-has-attachments');

    function toggleFiltersPanel(forceState) {
        if (!filtersPanel) return;
        const willOpen = forceState !== undefined ? forceState : filtersPanel.classList.contains('hidden');
        if (willOpen) {
            filtersPanel.classList.remove('hidden');
            btnToggleFilters?.classList.add('bg-blue-50', 'dark:bg-blue-900/40', 'text-blue-600', 'dark:text-blue-300', 'font-semibold');
            if (inputDateFrom) inputDateFrom.value = state.filterDateFrom || '';
            if (inputDateTo) inputDateTo.value = state.filterDateTo || '';
            if (selectYear) selectYear.value = state.filterYear || 'all';
            if (selectSearchField) selectSearchField.value = state.searchField || 'all';
            if (selectScope) selectScope.value = state.filterScope || 'all';
            if (checkHasAttachments) checkHasAttachments.checked = Boolean(state.filterHasAttachments);
            initLucide();
        } else {
            filtersPanel.classList.add('hidden');
            let hasActive = Boolean(state.filterDateFrom || state.filterDateTo || (state.filterYear && state.filterYear !== 'all') || (state.searchField && state.searchField !== 'all') || state.filterHasAttachments);
            if (!hasActive) {
                btnToggleFilters?.classList.remove('bg-blue-50', 'dark:bg-blue-900/40', 'text-blue-600', 'dark:text-blue-300', 'font-semibold');
            }
        }
    }

    btnToggleFilters?.addEventListener('click', (e) => {
        e.preventDefault();
        toggleFiltersPanel();
    });

    btnCloseFilters?.addEventListener('click', () => {
        toggleFiltersPanel(false);
    });

    // Atalhos rápidos de período
    const pad2 = (n) => String(n).padStart(2, '0');
    const formatLocalDT = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}`;

    document.getElementById('shortcut-today')?.addEventListener('click', () => {
        const now = new Date();
        const start = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0);
        const end = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 23, 59, 59);
        if (inputDateFrom) inputDateFrom.value = formatLocalDT(start);
        if (inputDateTo) inputDateTo.value = formatLocalDT(end);
        if (selectYear) selectYear.value = 'all';
    });

    document.getElementById('shortcut-7days')?.addEventListener('click', () => {
        const now = new Date();
        const start = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
        if (inputDateFrom) inputDateFrom.value = formatLocalDT(start);
        if (inputDateTo) inputDateTo.value = formatLocalDT(now);
        if (selectYear) selectYear.value = 'all';
    });

    document.getElementById('shortcut-30days')?.addEventListener('click', () => {
        const now = new Date();
        const start = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
        if (inputDateFrom) inputDateFrom.value = formatLocalDT(start);
        if (inputDateTo) inputDateTo.value = formatLocalDT(now);
        if (selectYear) selectYear.value = 'all';
    });

    document.getElementById('shortcut-thisyear')?.addEventListener('click', () => {
        const now = new Date();
        const y = now.getFullYear();
        if (inputDateFrom) inputDateFrom.value = `${y}-01-01T00:00`;
        if (inputDateTo) inputDateTo.value = `${y}-12-31T23:59`;
        if (selectYear) selectYear.value = String(y);
    });

    selectYear?.addEventListener('change', () => {
        const val = selectYear.value;
        if (val && val !== 'all') {
            if (inputDateFrom) inputDateFrom.value = `${val}-01-01T00:00`;
            if (inputDateTo) inputDateTo.value = `${val}-12-31T23:59`;
        }
    });

    btnApplyFilters?.addEventListener('click', () => {
        state.filterDateFrom = inputDateFrom?.value || '';
        state.filterDateTo = inputDateTo?.value || '';
        state.filterYear = selectYear?.value || 'all';
        state.searchField = selectSearchField?.value || 'all';
        state.filterScope = selectScope?.value || 'all';
        state.filterHasAttachments = Boolean(checkHasAttachments?.checked);

        updateActiveFiltersBadge();
        state.page = 1;
        fetchEmails(true);
    });

    btnResetFilters?.addEventListener('click', () => {
        resetAllFilters();
    });

    // Atalho global de busca '/' ou 'Ctrl+K'
    window.addEventListener('keydown', (e) => {
        if ((e.key === '/' && document.activeElement !== searchInput) || (e.ctrlKey && e.key === 'k')) {
            e.preventDefault();
            searchInput.focus();
            searchInput.select();
        }
    });

    // 2. Alternador de ordenação por data
    document.getElementById('btn-sort-toggle').addEventListener('click', () => {
        state.sortAscending = !state.sortAscending;
        state.page = 1;
        fetchEmails(true);
    });

    // 3. Alternador de Visualização HTML / Texto Puro
    document.getElementById('tab-view-html').addEventListener('click', () => switchViewMode('html'));
    document.getElementById('tab-view-plain').addEventListener('click', () => switchViewMode('plain'));

    // 4. Ações do Leitor
    document.getElementById('btn-toggle-favorite').addEventListener('click', toggleFavorite);
    document.getElementById('btn-print-email').addEventListener('click', printEmail);
    document.getElementById('btn-download-raw').addEventListener('click', downloadRaw);

    // 5. Botões que acionam a janela nativa do Windows (Explorador de Arquivos)
    document.getElementById('btn-change-folder')?.addEventListener('click', () => {
        triggerNativeFolderDialog();
    });
    document.getElementById('btn-header-change-folder')?.addEventListener('click', () => {
        triggerNativeFolderDialog();
    });
    document.getElementById('btn-modal-native-dialog')?.addEventListener('click', () => {
        triggerNativeFolderDialog();
    });

    // 6. Recarregar pasta ativa (força reindexação com progresso)
    document.getElementById('btn-refresh-folder')?.addEventListener('click', async () => {
        try {
            await fetch('/api/directory/refresh', { method: 'POST' });
            startProgressPolling();
        } catch (e) {
            loadDirectory(true);
        }
    });

    // 7. Modal Manual de Configuração de Pasta
    const folderModal = document.getElementById('folder-modal');
    const btnOpenFolderModal = document.getElementById('btn-open-folder-modal');
    const btnCloseFolderModal = document.getElementById('btn-close-folder-modal');
    const btnCancelFolderModal = document.getElementById('btn-cancel-folder-modal');
    const btnConfirmFolderModal = document.getElementById('btn-confirm-folder-modal');
    const inputFolderModal = document.getElementById('modal-input-folder');
    const feedbackFolderModal = document.getElementById('modal-folder-feedback');

    btnOpenFolderModal?.addEventListener('click', () => {
        inputFolderModal.value = state.currentDirectory;
        feedbackFolderModal.textContent = 'O MailVault Viewer fará a varredura automática de mensagens e subpastas.';
        feedbackFolderModal.className = 'text-[11px] text-slate-500 dark:text-slate-400';
        folderModal.classList.remove('hidden');
        inputFolderModal.focus();
    });

    btnCloseFolderModal?.addEventListener('click', () => folderModal.classList.add('hidden'));
    btnCancelFolderModal?.addEventListener('click', () => folderModal.classList.add('hidden'));

    btnConfirmFolderModal?.addEventListener('click', async () => {
        const path = inputFolderModal.value.trim();
        if (!path) return;

        feedbackFolderModal.textContent = 'Verificando diretório e iniciando indexação...';
        feedbackFolderModal.className = 'text-[11px] text-blue-600 dark:text-blue-400 font-medium';

        try {
            const res = await fetch('/api/directory', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path })
            });

            if (res.ok) {
                folderModal.classList.add('hidden');
                startProgressPolling();
                await loadDirectory(true);
            } else {
                const err = await res.json();
                feedbackFolderModal.textContent = err.detail || 'Caminho não encontrado ou inválido.';
                feedbackFolderModal.className = 'text-[11px] text-rose-600 dark:text-rose-400 font-medium';
            }
        } catch (e) {
            feedbackFolderModal.textContent = 'Erro ao conectar ao servidor local.';
            feedbackFolderModal.className = 'text-[11px] text-rose-600 dark:text-rose-400 font-medium';
        }
    });

    // 8. Eventos do Tutorial / Onboarding
    document.getElementById('btn-open-tutorial')?.addEventListener('click', () => {
        startGuidedTutorial();
    });

    document.getElementById('btn-start-welcome-tour')?.addEventListener('click', () => {
        startGuidedTutorial();
    });

    document.getElementById('btn-skip-welcome-tour')?.addEventListener('click', () => {
        closeWelcomeTutorialModal();
        localStorage.setItem('mailvault_tutorial_visto', 'true');
    });

    document.getElementById('btn-close-guided-tutorial')?.addEventListener('click', () => {
        closeGuidedTutorial();
    });

    document.getElementById('btn-tutorial-skip')?.addEventListener('click', () => {
        closeGuidedTutorial();
    });

    document.getElementById('btn-tutorial-prev')?.addEventListener('click', () => {
        if (currentTutorialStep > 0) {
            currentTutorialStep--;
            renderTutorialStep(currentTutorialStep);
        }
    });

    document.getElementById('btn-tutorial-next')?.addEventListener('click', () => {
        if (currentTutorialStep < TUTORIAL_STEPS.length - 1) {
            currentTutorialStep++;
            renderTutorialStep(currentTutorialStep);
        } else {
            closeGuidedTutorial();
        }
    });

    // Pastas de navegação
    document.querySelectorAll('.folder-item').forEach(btn => {
        btn.addEventListener('click', () => {
            const folder = btn.getAttribute('data-folder');
            setActiveFolder(folder);
        });
    });
}

// =====================================================================
// 6. CARREGAMENTO DE E-MAILS, SUBPASTAS E SCROLL INFINITO
// =====================================================================

function setupInfiniteScroll() {
    const listEl = document.getElementById('email-list');
    if (!listEl) return;

    listEl.addEventListener('scroll', () => {
        if (state.isLoadingMore || state.isInitialLoading) return;
        if (state.page >= state.totalPages) return;

        const scrollRemaining = listEl.scrollHeight - listEl.scrollTop - listEl.clientHeight;
        if (scrollRemaining <= 150) {
            state.isLoadingMore = true;
            state.page += 1;
            fetchEmails(false);
        }
    });
}

async function loadDirectory(triggerPolling = true) {
    try {
        const res = await fetch('/api/directory');
        if (res.ok) {
            const data = await res.json();
            state.currentDirectory = data.path;

            document.getElementById('label-active-folder').textContent = data.path;
            document.getElementById('label-active-folder').title = data.path;

            const countStr = data.total_files > 0 ? data.total_files.toLocaleString('pt-BR') : '0';
            document.getElementById('badge-inbox').textContent = countStr;

            renderCustomSubfolders(data.folders);
            populateYearOptions(data.years);

            if (data.is_indexing && triggerPolling) {
                startProgressPolling();
            }

            await fetchEmails(true);
        }
    } catch (e) {
        console.error('Erro ao ler diretório:', e);
    }
}

function renderCustomSubfolders(folders) {
    const container = document.getElementById('custom-subfolders-container');
    const list = document.getElementById('custom-subfolders-list');

    if (!folders || folders.length <= 1) {
        container.classList.add('hidden');
        list.innerHTML = '';
        return;
    }

    container.classList.remove('hidden');
    let html = '';
    folders.forEach(f => {
        if (f.name === 'Raiz') return;
        const isActive = state.currentFolder === f.name;
        const activeClass = isActive
            ? 'subfolder-btn active w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs text-blue-900 dark:text-blue-200 bg-blue-100/90 dark:bg-blue-900/40 font-semibold transition-colors border-l-3 border-blue-600 dark:border-blue-400 shadow-2xs'
            : 'subfolder-btn w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-200/60 dark:hover:bg-slate-800/60 transition-colors font-medium';

        html += `
            <button 
                data-subfolder="${escapeHtml(f.name)}" 
                class="${activeClass}"
                title="${escapeHtml(f.name)}"
            >
                <span class="truncate flex items-center gap-1.5 min-w-0">
                    <i data-lucide="folder" class="w-3.5 h-3.5 text-blue-500 flex-shrink-0"></i>
                    <span class="truncate">${escapeHtml(f.name)}</span>
                </span>
                <span class="text-[10px] text-slate-400 dark:text-slate-500 font-mono flex-shrink-0 ml-1">${f.count.toLocaleString('pt-BR')}</span>
            </button>
        `;
    });
    list.innerHTML = html;
    initLucide();

    list.querySelectorAll('.subfolder-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const sub = btn.getAttribute('data-subfolder');
            setActiveFolder(sub);
        });
    });
}

function setActiveFolder(folderName) {
    state.currentFolder = folderName;

    // Atualiza visual da Caixa de Entrada Principal
    document.querySelectorAll('.folder-item').forEach(b => {
        const isCurrent = b.getAttribute('data-folder') === folderName;
        if (isCurrent) {
            b.className = 'folder-item active w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-blue-900 dark:text-blue-200 bg-blue-100/90 dark:bg-blue-900/40 font-semibold transition-colors border-l-3 border-blue-600 dark:border-blue-400 shadow-2xs';
        } else {
            b.className = 'folder-item w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-200/60 dark:hover:bg-slate-800/60 transition-colors font-medium';
        }
    });

    // Atualiza visual de cada subpasta do backup
    document.querySelectorAll('.subfolder-btn').forEach(b => {
        const isCurrent = b.getAttribute('data-subfolder') === folderName;
        if (isCurrent) {
            b.className = 'subfolder-btn active w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs text-blue-900 dark:text-blue-200 bg-blue-100/90 dark:bg-blue-900/40 font-semibold transition-colors border-l-3 border-blue-600 dark:border-blue-400 shadow-2xs';
        } else {
            b.className = 'subfolder-btn w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-200/60 dark:hover:bg-slate-800/60 transition-colors font-medium';
        }
    });

    // Atualiza label do cabeçalho da lista
    const label = folderName === 'all' ? 'Inbox' : folderName;
    const labelEl = document.getElementById('current-folder-label');
    if (labelEl) {
        labelEl.querySelector('span').textContent = label;
        labelEl.title = label;
    }

    state.page = 1;
    fetchEmails(true);
}

function populateYearOptions(years) {
    const selectYear = document.getElementById('filter-year');
    if (!selectYear) return;
    const currentVal = selectYear.value || state.filterYear || 'all';
    selectYear.innerHTML = '<option value="all">Todos os anos</option>';
    if (Array.isArray(years) && years.length > 0) {
        years.forEach(y => {
            const opt = document.createElement('option');
            opt.value = String(y);
            opt.textContent = String(y);
            if (String(y) === currentVal) opt.selected = true;
            selectYear.appendChild(opt);
        });
    }
}

function updateActiveFiltersBadge() {
    let count = 0;
    if (state.filterDateFrom) count++;
    if (state.filterDateTo) count++;
    if (state.filterYear && state.filterYear !== 'all') count++;
    if (state.searchField && state.searchField !== 'all') count++;
    if (state.filterScope && state.filterScope !== 'all') count++;
    if (state.filterHasAttachments) count++;

    const badge = document.getElementById('badge-active-filters-count');
    const btnToggle = document.getElementById('btn-toggle-filters');
    if (badge) {
        if (count > 0) {
            badge.textContent = count;
            badge.classList.remove('hidden');
            badge.classList.add('flex');
            btnToggle?.classList.add('text-blue-600', 'dark:text-blue-400', 'bg-blue-50', 'dark:bg-blue-950/60', 'font-semibold');
        } else {
            badge.classList.add('hidden');
            badge.classList.remove('flex');
            btnToggle?.classList.remove('text-blue-600', 'dark:text-blue-400', 'bg-blue-50', 'dark:bg-blue-950/60', 'font-semibold');
        }
    }
}

function resetAllFilters() {
    state.filterDateFrom = '';
    state.filterDateTo = '';
    state.filterYear = 'all';
    state.searchField = 'all';
    state.filterScope = 'all';
    state.filterHasAttachments = false;

    const inputDateFrom = document.getElementById('filter-date-from');
    const inputDateTo = document.getElementById('filter-date-to');
    const selectYear = document.getElementById('filter-year');
    const selectSearchField = document.getElementById('filter-search-field');
    const selectScope = document.getElementById('filter-scope');
    const checkHasAttachments = document.getElementById('filter-has-attachments');

    if (inputDateFrom) inputDateFrom.value = '';
    if (inputDateTo) inputDateTo.value = '';
    if (selectYear) selectYear.value = 'all';
    if (selectSearchField) selectSearchField.value = 'all';
    if (selectScope) selectScope.value = 'all';
    if (checkHasAttachments) checkHasAttachments.checked = false;

    updateActiveFiltersBadge();
    state.page = 1;
    fetchEmails(true);
}

async function fetchEmails(reset = true) {
    const listContainer = document.getElementById('email-list');
    const listLoader = document.getElementById('email-list-loader');

    if (reset) {
        state.page = 1;
        state.isInitialLoading = true;
        listContainer.innerHTML = `
            <div class="p-8 text-center text-slate-400 space-y-2">
                <div class="inline-block animate-spin text-blue-600 dark:text-blue-400">
                    <i data-lucide="loader-2" class="w-5 h-5"></i>
                </div>
                <p class="text-xs">Carregando mensagens...</p>
            </div>
        `;
        initLucide();
    } else {
        if (listLoader) listLoader.classList.remove('hidden');
    }

    let url = `/api/emails?page=${state.page}&page_size=${state.pageSize}&`;
    if (state.currentFolder && state.currentFolder !== 'all') {
        url += `folder=${encodeURIComponent(state.currentFolder)}&`;
    }
    if (state.searchQuery) {
        url += `q=${encodeURIComponent(state.searchQuery)}&`;
    }
    if (state.searchField && state.searchField !== 'all') {
        url += `search_field=${encodeURIComponent(state.searchField)}&`;
    }
    if (state.filterDateFrom) {
        url += `date_from=${encodeURIComponent(state.filterDateFrom)}&`;
    }
    if (state.filterDateTo) {
        url += `date_to=${encodeURIComponent(state.filterDateTo)}&`;
    }
    if (state.filterYear && state.filterYear !== 'all') {
        url += `year=${encodeURIComponent(state.filterYear)}&`;
    }
    if (state.filterScope) {
        url += `scope=${encodeURIComponent(state.filterScope)}&`;
    }
    if (state.filterHasAttachments) {
        url += `has_attachment=true&`;
    }
    url += `sort=${state.sortAscending ? 'asc' : 'desc'}`;

    try {
        const res = await fetch(url);
        if (res.ok) {
            const data = await res.json();
            state.totalEmails = data.total;
            state.totalPages = data.total_pages;

            if (reset) {
                state.emails = data.emails || [];
            } else {
                state.emails = state.emails.concat(data.emails || []);
            }

            const countEl = document.getElementById('folder-count-text');
            if (countEl) {
                countEl.textContent = state.totalEmails.toLocaleString('pt-BR');
                countEl.title = `${state.emails.length} exibidos de ${state.totalEmails.toLocaleString('pt-BR')} mensagens`;
            }

            // Atualiza indicação visual de pasta ou busca com filtros avançados no cabeçalho da lista
            const labelEl = document.getElementById('current-folder-label');
            const hasAnyFilter = Boolean(
                state.searchQuery ||
                state.filterDateFrom ||
                state.filterDateTo ||
                (state.filterYear && state.filterYear !== 'all') ||
                (state.searchField && state.searchField !== 'all') ||
                state.filterHasAttachments ||
                (state.filterScope === 'current' && state.currentFolder !== 'all')
            );

            if (labelEl) {
                if (hasAnyFilter) {
                    const countMsg = state.totalEmails === 1 ? '1 resultado encontrado' : `${state.totalEmails.toLocaleString('pt-BR')} resultados encontrados`;
                    let extraDesc = '';
                    if (state.searchQuery) {
                        extraDesc += ` "${state.searchQuery}"`;
                    }
                    if (state.searchField && state.searchField !== 'all') {
                        const fieldNames = { subject: 'Assunto', from: 'Remetente', to: 'Destinatário' };
                        extraDesc += ` em [${fieldNames[state.searchField] || state.searchField}]`;
                    }
                    if (state.filterYear && state.filterYear !== 'all') {
                        extraDesc += ` [Ano: ${state.filterYear}]`;
                    }
                    if (state.filterDateFrom || state.filterDateTo) {
                        extraDesc += ` [Data/Hora]`;
                    }
                    if (state.filterHasAttachments) {
                        extraDesc += ` [Com anexos]`;
                    }
                    if (state.filterScope === 'current' && state.currentFolder && state.currentFolder !== 'all') {
                        extraDesc += ` na pasta [${state.currentFolder}]`;
                    } else {
                        extraDesc += ` (Todas as pastas)`;
                    }

                    labelEl.innerHTML = `
                        <i data-lucide="filter" class="w-3.5 h-3.5 text-blue-600 dark:text-blue-400 flex-shrink-0"></i>
                        <span class="truncate font-semibold text-blue-700 dark:text-blue-300">${escapeHtml(countMsg + extraDesc)}</span>
                    `;
                    labelEl.title = `${countMsg}${extraDesc}`;
                } else {
                    const lbl = state.currentFolder === 'all' ? 'Inbox' : state.currentFolder;
                    labelEl.innerHTML = `<i data-lucide="inbox" class="w-3.5 h-3.5 text-blue-600 dark:text-blue-400 flex-shrink-0"></i><span class="truncate">${escapeHtml(lbl)}</span>`;
                    labelEl.title = lbl;
                }
                initLucide();
            }

            renderEmailList(reset);
        } else {
            if (reset) {
                listContainer.innerHTML = `<div class="p-6 text-center text-xs text-rose-500">Falha ao listar e-mails da pasta.</div>`;
            }
        }
    } catch (e) {
        if (reset) {
            listContainer.innerHTML = `<div class="p-6 text-center text-xs text-slate-400">Servidor offline.</div>`;
        }
    } finally {
        state.isInitialLoading = false;
        state.isLoadingMore = false;
        if (listLoader) listLoader.classList.add('hidden');
    }
}

function renderEmailList(reset = true) {
    const listContainer = document.getElementById('email-list');

    if (state.emails.length === 0) {
        const hasAnyFilter = Boolean(
            state.searchQuery ||
            state.filterDateFrom ||
            state.filterDateTo ||
            (state.searchField && state.searchField !== 'all') ||
            state.filterHasAttachments
        );

        listContainer.innerHTML = `
            <div class="p-8 text-center text-slate-400 dark:text-slate-500 space-y-2">
                <div class="inline-flex items-center justify-center w-10 h-10 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-400 dark:text-slate-500 mb-1">
                    <i data-lucide="search-x" class="w-5 h-5"></i>
                </div>
                <p class="text-xs font-semibold text-slate-700 dark:text-slate-200">0 resultados encontrados</p>
                <p class="text-[11px] text-slate-500 dark:text-slate-400 max-w-xs mx-auto">
                    ${hasAnyFilter ? 'Nenhuma mensagem corresponde aos critérios de data, hora ou filtros aplicados.' : 'Nenhuma mensagem encontrada nesta pasta.'}
                </p>
                ${hasAnyFilter ? `
                    <button id="btn-empty-reset-filters" class="mt-2.5 px-3 py-1.5 text-xs text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 bg-blue-50 dark:bg-blue-950/60 hover:bg-blue-100 dark:hover:bg-blue-900/60 rounded border border-blue-200 dark:border-blue-800 font-semibold inline-flex items-center gap-1.5 transition-colors">
                        <i data-lucide="rotate-ccw" class="w-3.5 h-3.5"></i>
                        <span>Redefinir filtros e exibir todas as mensagens</span>
                    </button>
                ` : ''}
            </div>
        `;
        initLucide();
        document.getElementById('btn-empty-reset-filters')?.addEventListener('click', () => {
            const searchInput = document.getElementById('search-input');
            const clearBtn = document.getElementById('btn-clear-search');
            if (searchInput) searchInput.value = '';
            if (clearBtn) clearBtn.classList.add('hidden');
            state.searchQuery = '';
            resetAllFilters();
        });
        return;
    }

    let html = '';
    state.emails.forEach(item => {
        const isSelected = item.id === state.selectedEmailId;
        const color = getAvatarStyle(item.from_name);
        const initials = getInitials(item.from_name);
        const dateFormatted = formatReferenceDate(item.date_iso);

        html += `
            <div 
                data-id="${item.id}" 
                class="email-card p-3 cursor-pointer transition-colors border-b border-slate-100 dark:border-slate-800 flex items-start gap-2.5
                ${isSelected 
                    ? 'bg-blue-50/90 dark:bg-blue-950/60 border-l-3 border-l-blue-600 dark:border-l-blue-400' 
                    : 'bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/60'}
                "
            >
                <div class="w-8 h-8 rounded-full ${color.bg} ${color.text} flex items-center justify-center text-xs font-bold flex-shrink-0 mt-0.5 shadow-2xs">
                    ${initials}
                </div>

                <div class="flex-1 min-w-0">
                    <div class="flex items-baseline justify-between gap-1 mb-0.5">
                        <span class="text-xs font-bold text-blue-700 dark:text-blue-400 truncate">
                            ${escapeHtml(item.from_name)}
                        </span>
                        <span class="text-[10px] text-slate-400 dark:text-slate-500 font-medium flex-shrink-0">
                            ${dateFormatted}
                        </span>
                    </div>

                    <div class="flex items-center gap-1.5 text-xs text-slate-700 dark:text-slate-300">
                        <i data-lucide="${item.has_attachments ? 'paperclip' : 'mail'}" class="w-3.5 h-3.5 text-blue-500 dark:text-blue-400 flex-shrink-0"></i>
                        <span class="truncate leading-tight text-[11px] font-medium">
                            ${escapeHtml(item.subject)}
                        </span>
                    </div>

                    ${item.preview ? `
                        <p class="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-1 leading-snug">
                            ${escapeHtml(item.preview)}
                        </p>
                    ` : ''}

                    <!-- Tag identificadora da pasta de origem -->
                    <div class="flex items-center gap-1.5 mt-1.5 flex-wrap">
                        <span class="inline-flex items-center gap-1 text-[9px] font-semibold text-slate-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700/80 px-1.5 py-0.5 rounded font-mono truncate max-w-[150px]" title="Pasta de origem: ${escapeHtml(item.folder)}">
                            <i data-lucide="folder" class="w-2.5 h-2.5 text-blue-500 flex-shrink-0"></i>
                            <span class="truncate">${escapeHtml(item.folder)}</span>
                        </span>
                        ${item.has_attachments ? `
                            <span class="inline-flex items-center gap-0.5 text-[9px] font-semibold text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-950/60 border border-blue-200 dark:border-blue-900 px-1.5 py-0.5 rounded">
                                <i data-lucide="paperclip" class="w-2.5 h-2.5"></i>
                                <span>Anexo</span>
                            </span>
                        ` : ''}
                    </div>
                </div>
            </div>
        `;
    });

    listContainer.innerHTML = html;
    initLucide();

    listContainer.querySelectorAll('.email-card').forEach(card => {
        card.addEventListener('click', () => {
            const id = card.getAttribute('data-id');
            selectEmail(id);
        });
    });
}

// =====================================================================
// 7. DETALHES DO E-MAIL & RENDERIZAÇÃO ESTILO FOLHA DE PAPEL
// =====================================================================

async function selectEmail(emailId) {
    state.selectedEmailId = emailId;
    renderEmailList();

    const emptyState = document.getElementById('empty-state');
    const detailContainer = document.getElementById('email-detail-container');

    try {
        const res = await fetch(`/api/emails/${emailId}`);
        if (!res.ok) throw new Error('Não foi possível carregar o arquivo');

        const email = await res.json();
        state.activeEmailDetail = email;

        emptyState.classList.add('hidden');
        detailContainer.classList.remove('hidden');

        document.getElementById('detail-subject').textContent = email.subject || '(Sem assunto)';
        const ext = email.filename.endsWith('.msg') ? 'MSG' : 'EML';
        document.getElementById('detail-filetype').textContent = ext;
        document.getElementById('detail-filepath').textContent = email.filepath || email.filename;

        const initials = getInitials(email.from_name);
        const color = getAvatarStyle(email.from_name);
        const avatarEl = document.getElementById('detail-avatar');
        avatarEl.className = `w-10 h-10 rounded-full ${color.bg} ${color.text} font-bold text-sm flex items-center justify-center flex-shrink-0 shadow-2xs`;
        avatarEl.textContent = initials;

        document.getElementById('detail-from-name').textContent = email.from_name || 'Desconhecido';
        document.getElementById('detail-from-email').textContent = email.from_email ? `<${email.from_email}>` : '';
        document.getElementById('detail-to').textContent = email.to_raw || 'Não informado';

        document.getElementById('detail-date-full').textContent = formatReferenceDate(email.date_iso);
        updateStarButton(email.is_favorite);

        // Anexos
        const attSection = document.getElementById('detail-attachments-section');
        const attList = document.getElementById('detail-attachments-list');
        const attCount = document.getElementById('detail-attachment-count');

        if (email.attachments && email.attachments.length > 0) {
            attSection.classList.remove('hidden');
            attCount.textContent = email.attachments.length;

            let attHtml = '';
            email.attachments.forEach(att => {
                attHtml += `
                    <a 
                        href="/api/emails/${email.id}/attachments/${att.index}" 
                        download="${escapeHtml(att.filename)}"
                        class="flex items-center gap-2 p-2 bg-slate-50 dark:bg-slate-800 hover:bg-blue-50 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 rounded text-xs transition-colors group"
                    >
                        <i data-lucide="file" class="w-3.5 h-3.5 text-blue-600 dark:text-blue-400"></i>
                        <span class="truncate flex-1 font-medium text-slate-700 dark:text-slate-200 group-hover:text-blue-700 dark:group-hover:text-blue-300">${escapeHtml(att.filename)}</span>
                        <i data-lucide="download" class="w-3.5 h-3.5 text-slate-400 group-hover:text-blue-600 dark:group-hover:text-blue-400"></i>
                    </a>
                `;
            });
            attList.innerHTML = attHtml;
        } else {
            attSection.classList.add('hidden');
            attList.innerHTML = '';
        }

        renderEmailBody(email);
        initLucide();
    } catch (e) {
        console.error('Erro ao abrir e-mail:', e);
    }
}

/**
 * Renderiza o corpo do e-mail com 100% de contraste e legibilidade.
 * O iframe é SEMPRE uma "folha de papel" branca com texto escuro,
 * eliminando problemas de texto branco sobre tabelas claras embutidas no e-mail.
 */
function renderEmailBody(email) {
    const frame = document.getElementById('email-html-frame');
    const plainWrapper = document.getElementById('body-plain-wrapper');

    const htmlContent = email.body_html || `<div style="font-family: sans-serif; white-space: pre-wrap; padding: 20px;">${escapeHtml(email.body_plain || '(Mensagem sem corpo de texto)')}</div>`;

    // CONTRASTE GARANTIDO: Fundo branco e texto escuro sempre dentro do e-mail
    const iframeBg = '#ffffff';
    const iframeColor = '#1f2937';
    const codeBg = '#f1f5f9';

    const doc = frame.contentWindow.document;
    doc.open();
    doc.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <base target="_blank">
            <style>
                body {
                    margin: 0;
                    padding: 24px;
                    background-color: ${iframeBg};
                    color: ${iframeColor};
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                    font-size: 13.5px;
                    line-height: 1.6;
                    word-break: break-word;
                }
                img {
                    max-width: 100% !important;
                    height: auto !important;
                    display: inline-block;
                    vertical-align: middle;
                }
                table { max-width: 100%; border-collapse: collapse; }
                code, pre { background: ${codeBg}; padding: 2px 5px; border-radius: 4px; font-family: monospace; color: #0f172a; }
                a { color: #2563eb; text-decoration: underline; }
            </style>
        </head>
        <body>${htmlContent}</body>
        </html>
    `);
    doc.close();

    const adjustHeight = () => {
        try {
            const b = frame.contentWindow && frame.contentWindow.document && frame.contentWindow.document.body;
            if (b) {
                const h = b.scrollHeight;
                frame.style.height = Math.max(h + 30, 420) + 'px';
            }
        } catch (e) {}
    };

    setTimeout(adjustHeight, 50);
    setTimeout(adjustHeight, 250);
    setTimeout(adjustHeight, 800);

    try {
        const imgs = frame.contentWindow.document.querySelectorAll('img');
        imgs.forEach(img => {
            if (!img.complete) {
                img.addEventListener('load', adjustHeight);
                img.addEventListener('error', adjustHeight);
            }
        });
    } catch (e) {}

    plainWrapper.textContent = email.body_plain || email.preview || '(Sem conteúdo em texto simples)';
    switchViewMode(state.activeViewMode);
}

function switchViewMode(mode) {
    state.activeViewMode = mode;
    const btnHtml = document.getElementById('tab-view-html');
    const btnPlain = document.getElementById('tab-view-plain');
    const htmlWrapper = document.getElementById('body-html-wrapper');
    const plainWrapper = document.getElementById('body-plain-wrapper');

    if (mode === 'html') {
        btnHtml.className = 'px-2.5 py-0.5 rounded bg-white dark:bg-slate-700 text-blue-700 dark:text-blue-300 shadow-2xs font-semibold';
        btnPlain.className = 'px-2.5 py-0.5 rounded text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white';
        htmlWrapper.classList.remove('hidden');
        plainWrapper.classList.add('hidden');
    } else {
        btnPlain.className = 'px-2.5 py-0.5 rounded bg-white dark:bg-slate-700 text-blue-700 dark:text-blue-300 shadow-2xs font-semibold';
        btnHtml.className = 'px-2.5 py-0.5 rounded text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white';
        plainWrapper.classList.remove('hidden');
        htmlWrapper.classList.add('hidden');
    }
}

function updateStarButton(isFav) {
    const starBtn = document.getElementById('btn-toggle-favorite');
    if (isFav) {
        starBtn.className = 'p-1.5 text-amber-500 hover:bg-amber-50 dark:hover:bg-amber-950/40 rounded transition-colors';
        starBtn.innerHTML = '<i data-lucide="star" class="w-4 h-4 fill-amber-400"></i>';
    } else {
        starBtn.className = 'p-1.5 text-slate-400 hover:text-amber-500 hover:bg-slate-100 dark:hover:bg-slate-800 rounded transition-colors';
        starBtn.innerHTML = '<i data-lucide="star" class="w-4 h-4"></i>';
    }
    initLucide();
}

async function toggleFavorite() {
    if (!state.activeEmailDetail) return;
    const emailId = state.activeEmailDetail.id;

    try {
        const res = await fetch(`/api/emails/${emailId}/toggle-favorite`, { method: 'POST' });
        if (res.ok) {
            const data = await res.json();
            state.activeEmailDetail.is_favorite = data.is_favorite;
            updateStarButton(data.is_favorite);
        }
    } catch (e) {
        console.error(e);
    }
}

function downloadRaw() {
    if (!state.activeEmailDetail) return;
    window.location.href = `/api/emails/${state.activeEmailDetail.id}/raw`;
}

function printEmail() {
    if (!state.activeEmailDetail) return;
    const frame = document.getElementById('email-html-frame');
    try {
        frame.contentWindow.focus();
        frame.contentWindow.print();
    } catch (e) {
        window.print();
    }
}

function escapeHtml(text) {
    if (!text) return '';
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
