// ----- settings -----

function gridGaps(size) {
  return {
    rowGap: Math.max(8, Math.min(16, Math.round(size * 0.16))),
    colGap: Math.max(10, Math.min(18, Math.round(size * 0.18))),
  };
}

function cardDimensions(size) {
  const { rowGap, colGap } = gridGaps(size);
  const gridWidth = 2 * size + colGap;
  const gridHeight = 3 * size + 2 * rowGap + 4;
  // Standard spacing around the grid matching the 88px default (260 x 388):
  // 68px total horizontal chrome (34px per side) and 92px total vertical chrome.
  return {
    width: Math.max(192, gridWidth + 68),
    height: 92 + gridHeight,
    rowGap,
    colGap,
  };
}

function updateIconSizePreview(size) {
  const parsed = Number.isFinite(Number(size)) ? Math.round(Number(size)) : iconSizeBounds.default;
  const clamped = Math.max(iconSizeBounds.min, Math.min(iconSizeBounds.max, parsed));
  card.style.setProperty("--preview-tile-size", `${clamped}px`);
  $("icon-size-value").textContent = `${clamped} px`;
  $("icon-size-slider").value = String(clamped);
  return clamped;
}

const THEME_OPTIONS = [
  { id: "dark", labelKey: "theme_dark", fallback: "Escuro", panel: "#1E1F24", field: "#15161A", line: "#34363E", accent: "#818CF8" },
  { id: "light", labelKey: "theme_light", fallback: "Claro", panel: "#F3F5F9", field: "#FFFFFF", line: "#CFD5E2", accent: "#3B82F6" },
  { id: "cyber", labelKey: "theme_cyber", fallback: "Cyber", panel: "#0D1120", field: "#070A14", line: "#1E3A5A", accent: "#22D3EE" },
  { id: "ocean", labelKey: "theme_ocean", fallback: "Oceano", panel: "#16212E", field: "#0F1822", line: "#2A3D52", accent: "#38BDF8" },
  { id: "forest", labelKey: "theme_forest", fallback: "Floresta", panel: "#16201A", field: "#0F1612", line: "#2B3D31", accent: "#4ADE80" },
  { id: "sunset", labelKey: "theme_sunset", fallback: "Âmbar", panel: "#211A1D", field: "#171214", line: "#3F3035", accent: "#F59E0B" },
];

const VALID_THEME_IDS = new Set(THEME_OPTIONS.map((t) => t.id));

function normalizeThemeId(value) {
  return VALID_THEME_IDS.has(value) ? value : "dark";
}

function applyTheme(themeId) {
  const normalized = normalizeThemeId(themeId);
  if (normalized === "dark") {
    document.documentElement.removeAttribute("data-theme");
  } else {
    document.documentElement.setAttribute("data-theme", normalized);
  }
  return normalized;
}

function renderThemeButtons(activeTheme = currentTheme) {
  const grid = $("theme-grid");
  if (!grid) return;
  const active = normalizeThemeId(activeTheme);
  grid.replaceChildren();
  for (const item of THEME_OPTIONS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "theme-card" + (item.id === active ? " active" : "");
    btn.dataset.themeId = item.id;
    btn.setAttribute("aria-pressed", String(item.id === active));

    const swatch = document.createElement("span");
    swatch.className = "theme-swatch";
    swatch.style.setProperty("--sw-panel", item.panel);
    swatch.style.setProperty("--sw-field", item.field);
    swatch.style.setProperty("--sw-line", item.line);
    swatch.style.setProperty("--sw-accent", item.accent);
    swatch.setAttribute("aria-hidden", "true");
    const dot = document.createElement("span");
    dot.className = "theme-swatch-dot";
    const acc = document.createElement("span");
    acc.className = "theme-swatch-accent";
    swatch.append(dot, acc);

    const lbl = document.createElement("span");
    lbl.className = "theme-card-label";
    lbl.textContent = tr(item.labelKey, item.fallback);

    btn.append(swatch, lbl);
    btn.addEventListener("click", () => {
      if (!draftSettings) return;
      draftSettings.theme = item.id;
      applyTheme(item.id);
      renderThemeButtons(item.id);
      syncSettingsDirtyUi();
    });
    grid.append(btn);
  }
}

function applyIconSize(size, { resize = true } = {}) {
  const clamped = updateIconSizePreview(size);
  const { width, height, rowGap, colGap } = cardDimensions(clamped);
  card.style.setProperty("--tile-size", `${clamped}px`);
  card.style.setProperty("--grid-row-gap", `${rowGap}px`);
  card.style.setProperty("--grid-col-gap", `${colGap}px`);
  card.classList.toggle("large-icons", clamped > iconSizeBounds.max);
  if (resize) {
    card.style.setProperty("--card-width", `${width}px`);
    card.style.setProperty("--card-height", `${height}px`);
    card.classList.toggle("compact", !mainUserResized && width < 220);
  }
  return clamped;
}

function updateTextSizePreview(size) {
  const parsed = Number.isFinite(Number(size)) ? Math.round(Number(size)) : textSizeBounds.default;
  const clamped = Math.max(textSizeBounds.min, Math.min(textSizeBounds.max, parsed));
  $("text-size-value").textContent = `${clamped} px`;
  $("text-size-slider").value = String(clamped);
  $("text-size-preview").style.fontSize = `${clamped}px`;
  return clamped;
}

const UI_I18N = {
  "pt-BR": {
    settings: "Configurações",
    settings_design: "Design e Animações",
    settings_general: "Geral",
    about: "Informações",
    history: "Histórico",
    quit: "Fechar EasyFiles",
    apply: "Aplicar",
    discard: "Descartar",
    cancel: "Cancelar",
    execute: "Executar",
    icon_size: "Tamanho dos ícones",
    text_size: "Tamanho do texto",
    sizes_group: "Tamanhos",
    animations_group: "Animações",
    theme_label: "Tema de aparência",
    theme_dark: "Escuro",
    theme_light: "Claro",
    theme_cyber: "Cyber",
    theme_ocean: "Oceano",
    theme_forest: "Floresta",
    theme_sunset: "Âmbar",
    home_mode: "Tela de Início",
    home_edit: "Alterar",
    language: "Idioma",
    viewer_mode: "Abrir arquivos via",
    download_dir: "Pasta de downloads",
    on: "Ligado",
    off: "Desligado",
    pipe_functions: "Funções",
    pipe_search: "Buscar função…",
    pipe_filters: "Filtros",
    pipe_filter_funcs: "Tipos de funções",
    pipe_filter_files: "Tipos de arquivos",
    pipe_filter_clear: "Limpar",
    pipe_filter_empty: "Nenhuma função corresponde aos filtros.",
    pipe_hide_invalid: "Ocultar funções incompatíveis",
    pipe_show_invalid: "Mostrar funções incompatíveis",
    pipe_incompatible_tip: "Incompatível com a saída da etapa anterior",
    pipe_create: "Criar pipeline",
    pipe_list: "Pipelines",
    pipe_quick: "Pipe rápido",
    pipe_use: "Usar",
    pipe_use_now: "Usar pipeline",
    pipe_empty_list: "Nenhum pipeline salvo ainda.",
    pipe_name_placeholder: "Nome do pipeline (ex.: Contrato pronto)",
    pipe_output_placeholder: "Nome de saída padrão em Downloads (opcional)",
    pipe_save: "Salvar",
    pipe_update: "Atualizar",
    pipe_clear: "Limpar",
    all: "Todos",
    update_available: "Nova atualização disponível",
    about_subtitle: "Ferramentas locais de PDF, Office, Markdown e Imagens",
    unsaved_warning: "As alterações não serão aplicadas se você sair sem confirmar. Clique em \"Aplicar\" para salvar ou em \"Descartar\" para desfazer.",
    text_preview: "Exemplo Aa",
    home_fixo: "Fixo",
    home_dinamico: "Dinâmico",
    home_personalizado: "Personalizado",
    viewer_local: "Local",
    viewer_app: "App",
    viewer_configurar: "Configurar",
    set_window_animation: "Subir a janela",
    set_icon_appear_animation: "Ícones pulando ao abrir",
    set_icon_hover_animation: "Ícones ao passar o mouse",
    set_tooltip_typing_animation: "Texto digitando",
  },
  en: {
    settings: "Settings",
    settings_design: "Design & Animations",
    settings_general: "General",
    about: "Information",
    history: "History",
    quit: "Quit EasyFiles",
    apply: "Apply",
    discard: "Discard",
    cancel: "Cancel",
    execute: "Run",
    icon_size: "Icon size",
    text_size: "Text size",
    sizes_group: "Sizes",
    animations_group: "Animations",
    theme_label: "Appearance theme",
    theme_dark: "Dark",
    theme_light: "Light",
    theme_cyber: "Cyber",
    theme_ocean: "Ocean",
    theme_forest: "Forest",
    theme_sunset: "Amber",
    home_mode: "Home Screen",
    home_edit: "Edit",
    language: "Language",
    viewer_mode: "Open files with",
    download_dir: "Downloads folder",
    on: "On",
    off: "Off",
    pipe_functions: "Functions",
    pipe_search: "Search function…",
    pipe_filters: "Filters",
    pipe_filter_funcs: "Function types",
    pipe_filter_files: "File types",
    pipe_filter_clear: "Clear",
    pipe_filter_empty: "No functions match the selected filters.",
    pipe_hide_invalid: "Hide incompatible functions",
    pipe_show_invalid: "Show incompatible functions",
    pipe_incompatible_tip: "Incompatible with the previous step output",
    pipe_create: "Create pipeline",
    pipe_list: "Pipelines",
    pipe_quick: "Quick pipe",
    pipe_use: "Use",
    pipe_use_now: "Use pipeline",
    pipe_empty_list: "No saved pipelines yet.",
    pipe_name_placeholder: "Pipeline name (e.g. Ready contract)",
    pipe_output_placeholder: "Default output name in Downloads (optional)",
    pipe_save: "Save",
    pipe_update: "Update",
    pipe_clear: "Clear",
    all: "All",
    update_available: "New update available",
    about_subtitle: "Local tools for PDF, Office, Markdown and Images",
    unsaved_warning: "Changes will not be saved if you leave. Click \"Apply\" to save or \"Discard\" to revert.",
    text_preview: "Sample Aa",
    home_fixo: "Fixed",
    home_dinamico: "Dynamic",
    home_personalizado: "Custom",
    viewer_local: "Local",
    viewer_app: "App",
    viewer_configurar: "Custom",
    set_window_animation: "Window slide up",
    set_icon_appear_animation: "Icons bounce on open",
    set_icon_hover_animation: "Icons on hover",
    set_tooltip_typing_animation: "Typing hint text",
  },
  es: {
    settings: "Configuración",
    settings_design: "Diseño y Animaciones",
    settings_general: "General",
    about: "Información",
    history: "Historial",
    quit: "Cerrar EasyFiles",
    apply: "Aplicar",
    discard: "Descartar",
    cancel: "Cancelar",
    execute: "Ejecutar",
    icon_size: "Tamaño de iconos",
    text_size: "Tamaño del texto",
    sizes_group: "Tamaños",
    animations_group: "Animaciones",
    theme_label: "Tema de apariencia",
    theme_dark: "Oscuro",
    theme_light: "Claro",
    theme_cyber: "Cyber",
    theme_ocean: "Océano",
    theme_forest: "Bosque",
    theme_sunset: "Ámbar",
    home_mode: "Pantalla de inicio",
    home_edit: "Editar",
    language: "Idioma",
    viewer_mode: "Abrir archivos con",
    download_dir: "Carpeta de descargas",
    on: "Activado",
    off: "Desactivado",
    pipe_functions: "Funciones",
    pipe_search: "Buscar función…",
    pipe_filters: "Filtros",
    pipe_filter_funcs: "Tipos de funciones",
    pipe_filter_files: "Tipos de archivos",
    pipe_filter_clear: "Limpiar",
    pipe_filter_empty: "Ninguna función coincide con los filtros.",
    pipe_hide_invalid: "Ocultar funciones incompatibles",
    pipe_show_invalid: "Mostrar funciones incompatibles",
    pipe_incompatible_tip: "Incompatible con la salida del paso anterior",
    pipe_create: "Crear pipeline",
    pipe_list: "Pipelines",
    pipe_quick: "Pipe rápido",
    pipe_use: "Usar",
    pipe_use_now: "Usar pipeline",
    pipe_empty_list: "Aún no hay pipelines guardados.",
    pipe_name_placeholder: "Nombre del pipeline (ej.: Contrato listo)",
    pipe_output_placeholder: "Nombre de salida en Descargas (opcional)",
    pipe_save: "Guardar",
    pipe_update: "Actualizar",
    pipe_clear: "Limpiar",
    all: "Todos",
    update_available: "Nueva actualización disponible",
    about_subtitle: "Herramientas locales para PDF, Office, Markdown e Imágenes",
    unsaved_warning: "Los cambios no se guardarán si sales sin confirmar. Pulsa \"Aplicar\" o \"Descartar\".",
    text_preview: "Ejemplo Aa",
    home_fixo: "Fijo",
    home_dinamico: "Dinámico",
    home_personalizado: "Personalizado",
    viewer_local: "Local",
    viewer_app: "App",
    viewer_configurar: "Configurar",
    set_window_animation: "Subir la ventana",
    set_icon_appear_animation: "Iconos saltando al abrir",
    set_icon_hover_animation: "Iconos al pasar el ratón",
    set_tooltip_typing_animation: "Texto escribiéndose",
  },
};

function tr(key, fallback = "") {
  const dict = UI_I18N[currentLang] || UI_I18N["pt-BR"];
  return dict[key] || UI_I18N["pt-BR"][key] || fallback || key;
}

function applyLanguageUi() {
  document.documentElement.lang = currentLang;
  const setTxt = (id, key) => {
    const el = $(id);
    if (el) el.textContent = tr(key);
  };
  setTxt("settings-icon-size-label", "icon_size");
  setTxt("settings-text-size-label", "text_size");
  setTxt("settings-sizes-label", "sizes_group");
  setTxt("settings-animations-label", "animations_group");
  setTxt("settings-theme-label", "theme_label");
  setTxt("settings-home-mode-label", "home_mode");
  renderThemeButtons(draftSettings ? draftSettings.theme : currentTheme);
  updateSettingsAccordionSummaries();
  setTxt("home-edit-btn-label", "home_edit");
  setTxt("settings-lang-label", "language");
  setTxt("settings-viewer-mode-label", "viewer_mode");
  setTxt("settings-folder-label", "download_dir");
  setTxt("settings-apply", "apply");
  setTxt("settings-discard", "discard");
  setTxt("cancel", "cancel");
  setTxt("menu-quit-label", "quit");
  setTxt("about-subtitle", "about_subtitle");
  setTxt("pipeline-pane-title", "pipe_functions");
  setTxt("pipeline-filter-label", "pipe_filters");
  setTxt("pipeline-filter-pop-title", "pipe_filters");
  setTxt("pipeline-filter-cats-title", "pipe_filter_funcs");
  setTxt("pipeline-filter-files-title", "pipe_filter_files");
  setTxt("pipeline-filter-clear", "pipe_filter_clear");
  setTxt("pipeline-filter-reset", "pipe_filter_clear");
  setTxt("pipeline-hide-invalid-label", "pipe_hide_invalid");
  setTxt("pipeline-clear", "pipe_clear");
  setTxt("text-size-preview", "text_preview");
  const searchEl = $("pipeline-search");
  if (searchEl) searchEl.placeholder = tr("pipe_search", "Buscar função…");
  const pipeNameEl = $("pipeline-name-input");
  if (pipeNameEl) pipeNameEl.placeholder = tr("pipe_name_placeholder", "Nome do pipeline (ex.: Contrato pronto)");
  const pipeOutEl = $("pipeline-output-name");
  if (pipeOutEl) pipeOutEl.placeholder = tr("pipe_output_placeholder", "Nome de saída padrão em Downloads (opcional)");
  const pipeUseEl = $("pipeline-use");
  if (pipeUseEl) pipeUseEl.textContent = tr("pipe_use", "Usar");
  const pipeSaveEl = $("pipeline-save");
  if (pipeSaveEl) {
    pipeSaveEl.textContent = pipelineState.editingId
      ? tr("pipe_update", "Atualizar")
      : tr("pipe_save", "Salvar");
  }
  const homeBtns = document.querySelectorAll("#home-mode-segmented .seg-btn");
  if (homeBtns[0]) homeBtns[0].textContent = tr("home_fixo");
  if (homeBtns[1]) homeBtns[1].textContent = tr("home_dinamico");
  if (homeBtns[2]) homeBtns[2].textContent = tr("home_personalizado");
  const viewerBtns = document.querySelectorAll("#viewer-mode-segmented .seg-btn");
  if (viewerBtns[0]) viewerBtns[0].textContent = tr("viewer_local");
  if (viewerBtns[1]) viewerBtns[1].textContent = tr("viewer_app");
  if (viewerBtns[2]) viewerBtns[2].textContent = tr("viewer_configurar");
}

function paintLanguageButtons(lang) {
  for (const btn of document.querySelectorAll("#language-segmented .seg-btn")) {
    const active = btn.dataset.lang === lang;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  }
}

function applyTextSize(size) {
  const clamped = updateTextSizePreview(size);
  document.documentElement.style.setProperty("--font-size", `${clamped}px`);
  document.documentElement.style.setProperty("--text-scale", (clamped / 13).toFixed(4));
  return clamped;
}

function normalizeCustomViewersClient(raw) {
  const out = {};
  for (const item of CUSTOM_VIEWER_ITEMS) {
    const val = raw && typeof raw === "object" ? raw[item.key] : "";
    out[item.key] = val === "EasyFiles" ? "EasyFiles" : "Apps locais";
  }
  return out;
}

function snapshotFromSettings(data) {
  return {
    window_animation: Boolean(data.settings.window_animation),
    icon_appear_animation: Boolean(data.settings.icon_appear_animation),
    icon_hover_animation: Boolean(data.settings.icon_hover_animation),
    tooltip_typing_animation: Boolean(data.settings.tooltip_typing_animation),
    icon_size: Number(data.settings.icon_size ?? iconSizeBounds.default),
    text_size: Number(data.settings.text_size ?? textSizeBounds.default),
    language: data.settings.language || "pt-BR",
    theme: normalizeThemeId(data.settings.theme),
    viewer_mode: data.settings.viewer_mode || "Apps locais",
    custom_viewers: normalizeCustomViewersClient(data.settings.custom_viewers),
    home_mode: data.settings.home_mode || "Fixo",
    home_order: normalizeHomeOrderClient(data.settings.home_order),
    home_hidden: normalizeHomeHiddenClient(data.settings.home_hidden),
    download_dir: data.download_dir || "",
  };
}

function cloneSettingsSnapshot(snap) {
  return {
    ...snap,
    custom_viewers: { ...(snap.custom_viewers || {}) },
    home_order: [...(snap.home_order || DEFAULT_HOME_ORDER)],
    home_hidden: [...(snap.home_hidden || [])],
  };
}

function hasSettingsChanges() {
  if (!savedSettingsSnapshot || !draftSettings) return false;
  return Object.keys(savedSettingsSnapshot).some((key) => {
    if (key === "custom_viewers") {
      return CUSTOM_VIEWER_ITEMS.some(
        (item) => draftSettings.custom_viewers?.[item.key] !== savedSettingsSnapshot.custom_viewers?.[item.key],
      );
    }
    if (key === "home_order") {
      const a = normalizeHomeOrderClient(draftSettings.home_order);
      const b = normalizeHomeOrderClient(savedSettingsSnapshot.home_order);
      return a.some((id, idx) => id !== b[idx]);
    }
    if (key === "home_hidden") {
      const a = normalizeHomeHiddenClient(draftSettings.home_hidden);
      const b = normalizeHomeHiddenClient(savedSettingsSnapshot.home_hidden);
      return a.length !== b.length || a.some((id, idx) => id !== b[idx]);
    }
    return draftSettings[key] !== savedSettingsSnapshot[key];
  });
}

function updateSettingsAccordionSummaries() {
  const src = draftSettings || null;
  const setSum = (id, text) => {
    const el = $(id);
    if (el) el.textContent = text;
  };
  const activeThemeId = normalizeThemeId(src ? src.theme : currentTheme);
  const themeOpt = THEME_OPTIONS.find((t) => t.id === activeThemeId);
  setSum("acc-summary-theme", themeOpt ? tr(themeOpt.labelKey, themeOpt.fallback) : activeThemeId);

  const iSize = src ? Number(src.icon_size ?? iconSizeBounds.default) : Number($("icon-size-slider")?.value || iconSizeBounds.default);
  const tSize = src ? Number(src.text_size ?? textSizeBounds.default) : Number($("text-size-slider")?.value || textSizeBounds.default);
  setSum("acc-summary-sizes", `${Math.round(iSize)} · ${Math.round(tSize)} px`);

  let animOn = 0;
  for (const [key] of SETTINGS) {
    if (src ? Boolean(src[key]) : Boolean(settingsControls[key]?.input?.checked)) animOn += 1;
  }
  setSum("acc-summary-animations", `${animOn}/${SETTINGS.length}`);

  const hMode = src ? src.home_mode : homeMode;
  const homeMap = { Fixo: tr("home_fixo", "Fixo"), Dinâmico: tr("home_dinamico", "Dinâmico"), Personalizado: tr("home_personalizado", "Personalizado") };
  setSum("acc-summary-home", homeMap[hMode] || hMode || "Fixo");

  const langVal = (src ? src.language : currentLang) || "pt-BR";
  setSum("acc-summary-language", langVal.toUpperCase());

  const vMode = src ? src.viewer_mode : viewerMode;
  const viewerMap = {
    "Apps locais": tr("viewer_local", "Local"),
    EasyFiles: tr("viewer_app", "App"),
    Personalizado: tr("viewer_configurar", "Configurar"),
  };
  setSum("acc-summary-viewer", viewerMap[vMode] || vMode || "Local");

  const folderRaw = String((src ? src.download_dir : $("folder-path")?.textContent) || "").trim();
  const folderName = folderRaw ? (folderRaw.split(/[\\/]/).filter(Boolean).pop() || folderRaw) : "Downloads";
  setSum("acc-summary-folder", folderName);
}

function setSettingsAccordionOpen(accEl, open) {
  if (!accEl) return;
  const isOpen = Boolean(open);
  accEl.classList.toggle("open", isOpen);
  const head = accEl.querySelector(".settings-acc-head");
  if (head) head.setAttribute("aria-expanded", String(isOpen));
}

function bindSettingsAccordions() {
  for (const acc of document.querySelectorAll("#view-settings .settings-acc")) {
    const chevron = acc.querySelector(".settings-acc-chevron");
    if (chevron) setIcon(chevron, "chevron-right");
    const head = acc.querySelector(".settings-acc-head");
    if (!head || head.dataset.accBound) continue;
    head.dataset.accBound = "1";
    head.addEventListener("click", () => {
      setSettingsAccordionOpen(acc, !acc.classList.contains("open"));
    });
  }
}

function syncSettingsDirtyUi() {
  const dirty = hasSettingsChanges();
  $("settings-apply").disabled = !dirty;
  $("settings-discard").disabled = !dirty;
  if (!dirty) {
    $("settings-warning").textContent = "";
    $("settings-warning").classList.add("hidden");
  }
  updateSettingsAccordionSummaries();
}

function warnUnsavedSettings() {
  if (!hasSettingsChanges()) return false;
  const box = $("settings-warning");
  box.textContent = tr("unsaved_warning");
  box.classList.remove("hidden");
  box.scrollIntoView({ block: "nearest", behavior: "smooth" });
  $("settings-apply").focus();
  return true;
}

function paintDraftSettings() {
  if (!draftSettings) return;
  for (const [key] of SETTINGS) {
    const ctrl = settingsControls[key];
    if (!ctrl) continue;
    const checked = Boolean(draftSettings[key]);
    ctrl.input.checked = checked;
    ctrl.paint(checked);
  }
  updateIconSizePreview(draftSettings.icon_size);
  updateTextSizePreview(draftSettings.text_size);
  applyTheme(draftSettings.theme || currentTheme);
  renderThemeButtons(draftSettings.theme || currentTheme);
  paintLanguageButtons(draftSettings.language || currentLang);
  paintViewerModeButtons(draftSettings.viewer_mode, draftSettings.custom_viewers);
  paintHomeModeButtons(draftSettings.home_mode, draftSettings.home_hidden);
  $("folder-path").textContent = draftSettings.download_dir;
  syncSettingsDirtyUi();
}

function renderCustomViewerRows(values) {
  const list = $("custom-viewer-list");
  if (!list) return;
  list.replaceChildren();
  const current = normalizeCustomViewersClient(values);
  for (const item of CUSTOM_VIEWER_ITEMS) {
    const row = document.createElement("div");
    row.className = "custom-viewer-row";

    const typeBox = document.createElement("div");
    typeBox.className = "custom-viewer-type";
    typeBox.tabIndex = 0;
    typeBox.setAttribute("aria-label", item.title);
    const icon = document.createElement("span");
    icon.className = "fa custom-viewer-icon";
    icon.style.color = COLORS[item.color] || COLORS.multi;
    setIcon(icon, item.icon);
    const tooltip = document.createElement("span");
    tooltip.className = "custom-viewer-tooltip";
    tooltip.setAttribute("role", "tooltip");
    tooltip.textContent = item.title;
    typeBox.append(icon, tooltip);

    const seg = document.createElement("div");
    seg.className = "custom-viewer-seg";
    seg.setAttribute("role", "group");
    seg.setAttribute("aria-label", `Abrir ${item.label} via`);
    for (const option of [
      { value: "Apps locais", label: "Local", title: "Abrir pelo aplicativo local" },
      { value: "EasyFiles", label: "App", title: "Abrir pelo EasyFiles" },
    ]) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "custom-viewer-btn";
      btn.dataset.viewerType = item.key;
      btn.dataset.viewerChoice = option.value;
      btn.textContent = option.label;
      btn.title = option.title;
      const active = current[item.key] === option.value;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
      btn.addEventListener("click", () => {
        if (!draftSettings) return;
        draftSettings.custom_viewers = normalizeCustomViewersClient(draftSettings.custom_viewers);
        draftSettings.custom_viewers[item.key] = option.value;
        renderCustomViewerRows(draftSettings.custom_viewers);
        syncSettingsDirtyUi();
      });
      seg.append(btn);
    }
    row.append(typeBox, seg);
    list.append(row);
  }
}

function setViewerModeHelpOpen(open) {
  const btn = $("viewer-mode-help-btn");
  const panel = $("viewer-mode-help");
  if (!btn || !panel) return;
  const isOpen = Boolean(open);
  panel.classList.toggle("open", isOpen);
  panel.setAttribute("aria-hidden", String(!isOpen));
  btn.classList.toggle("active", isOpen);
  btn.setAttribute("aria-expanded", String(isOpen));
}

function setHomeModeHelpOpen(open) {
  const btn = $("home-mode-help-btn");
  const panel = $("home-mode-help");
  if (!btn || !panel) return;
  const isOpen = Boolean(open);
  panel.classList.toggle("open", isOpen);
  panel.setAttribute("aria-hidden", String(!isOpen));
  btn.classList.toggle("active", isOpen);
  btn.setAttribute("aria-expanded", String(isOpen));
}

function paintHomeModeButtons(mode, hiddenRaw = homeHidden) {
  for (const btn of document.querySelectorAll("#home-mode-segmented .seg-btn")) {
    const active = btn.dataset.homeMode === mode;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  }
  const panel = $("custom-home-panel");
  if (panel) {
    const isCustom = mode === "Personalizado";
    panel.classList.toggle("open", isCustom);
    panel.setAttribute("aria-hidden", String(!isCustom));
  }
  const desc = $("custom-home-desc");
  if (desc) {
    const hiddenCount = normalizeHomeHiddenClient(hiddenRaw).length;
    const visibleCount = Math.max(1, DEFAULT_HOME_ORDER.length - hiddenCount);
    desc.textContent = `${visibleCount} de ${DEFAULT_HOME_ORDER.length} ícones visíveis`;
  }
}

function startHomeReorder() {
  if (!draftSettings) return;
  homeEditMode = true;
  homeEditOrder = normalizeHomeOrderClient(draftSettings.home_order || homeOrder);
  homeEditHidden = normalizeHomeHiddenClient(draftSettings.home_hidden || homeHidden);
  renderMain();
}

function cancelHomeReorder() {
  homeEditMode = false;
  stopHomeDrag();
  if (draftSettings) {
    openSettings("design");
    paintDraftSettings();
    fit();
  } else {
    renderMain();
  }
}

async function saveHomeReorder() {
  const nextOrder = normalizeHomeOrderClient(homeEditOrder);
  const nextHidden = normalizeHomeHiddenClient(homeEditHidden);
  const updated = await api.set_settings({
    home_mode: "Personalizado",
    home_order: nextOrder,
    home_hidden: nextHidden,
  });
  applySettings(updated);
  if (savedSettingsSnapshot) {
    savedSettingsSnapshot.home_mode = "Personalizado";
    savedSettingsSnapshot.home_order = [...nextOrder];
    savedSettingsSnapshot.home_hidden = [...nextHidden];
  }
  if (draftSettings) {
    draftSettings.home_mode = "Personalizado";
    draftSettings.home_order = [...nextOrder];
    draftSettings.home_hidden = [...nextHidden];
  }
  homeEditMode = false;
  stopHomeDrag();
  openSettings("design");
  paintDraftSettings();
  fit();
}

function paintViewerModeButtons(mode, customMap = customViewers) {
  for (const btn of document.querySelectorAll("#viewer-mode-segmented .seg-btn")) {
    const active = btn.dataset.viewerMode === mode;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  }
  const panel = $("custom-viewer-panel");
  if (panel) {
    const isCustom = mode === "Personalizado";
    panel.classList.toggle("open", isCustom);
    panel.setAttribute("aria-hidden", String(!isCustom));
    if (isCustom) {
      renderCustomViewerRows(customMap);
    }
  }
}

function applySettings(data) {
  if (data.icon_size_bounds) iconSizeBounds = data.icon_size_bounds;
  if (data.text_size_bounds) textSizeBounds = data.text_size_bounds;
  const iconSlider = $("icon-size-slider");
  iconSlider.min = String(iconSizeBounds.min);
  iconSlider.max = String(iconSizeBounds.max);
  $("icon-size-min").textContent = `${iconSizeBounds.min} px`;
  $("icon-size-max").textContent = `${iconSizeBounds.max} px`;

  const textSlider = $("text-size-slider");
  textSlider.min = String(textSizeBounds.min);
  textSlider.max = String(textSizeBounds.max);
  $("text-size-min").textContent = `${textSizeBounds.min} px`;
  $("text-size-max").textContent = `${textSizeBounds.max} px`;

  for (const [key, , bodyClass] of SETTINGS) {
    document.body.classList.toggle(bodyClass, !Boolean(data.settings[key]));
  }
  currentLang = data.settings.language || "pt-BR";
  currentTheme = applyTheme(data.settings.theme);
  paintLanguageButtons(currentLang);
  applyLanguageUi();
  viewerMode = data.settings.viewer_mode || "Apps locais";
  customViewers = normalizeCustomViewersClient(data.settings.custom_viewers);
  paintViewerModeButtons(viewerMode, customViewers);
  homeMode = data.settings.home_mode || "Fixo";
  homeOrder = normalizeHomeOrderClient(data.settings.home_order);
  homeHidden = normalizeHomeHiddenClient(data.settings.home_hidden);
  homeUsage = data.settings.home_usage && typeof data.settings.home_usage === "object"
    ? { ...data.settings.home_usage }
    : {};
  paintHomeModeButtons(homeMode, homeHidden);
  applyIconSize(data.settings.icon_size);
  applyTextSize(data.settings.text_size);
}

function openSettingsHub() {
  const grid = $("settings-hub-grid");
  grid.innerHTML = "";
  grid.append(tile(tr("settings_design", "Design e Animações"), "pencil", "multi", 0, () => openSettings("design")));
  grid.append(tile(tr("settings_general", "Geral"), "gear", "multi", 1, () => openSettings("general")));
  const infoTile = tile(tr("about", "Informações"), "circle-info", "multi", 2, openAbout);
  infoTile.style.position = "relative";
  const infoDot = document.createElement("span");
  infoDot.id = "settings-about-dot";
  infoDot.className = "tile-notif-dot" + (updateStatus.available ? "" : " hidden");
  infoDot.setAttribute("aria-hidden", "true");
  infoTile.append(infoDot);
  grid.append(infoTile);
  card.classList.remove("viewer-mode");
  setHeader(tr("settings", "Configurações"), "multi", { back: true, depth: 1 });
  showView("settings-hub");
  fit();
}

async function openSettings(section = settingsSection) {
  settingsSection = section === "general" ? "general" : "design";
  const data = await api.get_settings();
  applySettings(data);
  savedSettingsSnapshot = snapshotFromSettings(data);
  draftSettings = cloneSettingsSnapshot(savedSettingsSnapshot);
  settingsControls = {};
  const list = $("setting-list");
  list.innerHTML = "";
  for (const [key, label] of SETTINGS) {
    const on = Boolean(draftSettings[key]);
    const row = document.createElement("div");
    row.className = "row";

    const name = document.createElement("span");
    name.className = "label";
    name.textContent = tr(`set_${key}`, label);

    const right = document.createElement("div");
    right.className = "right";
    const state_text = document.createElement("span");
    state_text.className = "state";

    const switchLabel = document.createElement("label");
    switchLabel.className = "switch";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = on;
    const slider = document.createElement("span");
    slider.className = "slider";
    switchLabel.append(input, slider);

    const paint = (checked) => {
      state_text.textContent = checked ? tr("on", "Ligado") : tr("off", "Desligado");
      state_text.classList.toggle("off", !checked);
    };
    paint(on);
    input.addEventListener("change", () => {
      draftSettings[key] = input.checked;
      paint(input.checked);
      syncSettingsDirtyUi();
    });
    settingsControls[key] = { input, paint };

    right.append(state_text, switchLabel);
    row.append(name, right);
    list.append(row);
  }
  const designEl = $("settings-design-section");
  const generalEl = $("settings-general-section");
  if (designEl) designEl.classList.toggle("hidden", settingsSection !== "design");
  if (generalEl) generalEl.classList.toggle("hidden", settingsSection !== "general");
  paintDraftSettings();
  updateSettingsAccordionSummaries();
  setViewerModeHelpOpen(false);
  setHomeModeHelpOpen(false);
  const title = settingsSection === "general"
    ? tr("settings_general", "Geral")
    : tr("settings_design", "Design e Animações");
  setHeader(title, "multi", { back: true, depth: 2 });
  showView("settings");
  fit();
}

async function pickFolder() {
  const folder = await api.browse_download_dir();
  if (folder && draftSettings) {
    draftSettings.download_dir = folder;
    $("folder-path").textContent = folder;
    syncSettingsDirtyUi();
    fit();
  }
}

async function applyDraftSettings() {
  if (!draftSettings) return;
  const prevLang = currentLang;
  const updated = await api.set_settings(draftSettings);
  applySettings(updated);
  if (currentLang !== prevLang) {
    catalog = await api.get_catalog();
    anonymizeEntities = await api.get_anonymize_entities();
    for (const category of catalog) registerOperations(category);
    pipelineState.catalog = null;
    for (const [key, label] of SETTINGS) {
      const ctrl = settingsControls[key];
      if (!ctrl) continue;
      ctrl.paint(ctrl.input.checked);
    }
    const designTitle = settingsSection === "general"
      ? tr("settings_general", "Geral")
      : tr("settings_design", "Design e Animações");
    setHeader(designTitle, "multi", { back: true, depth: 2 });
    const rows = $("setting-list").querySelectorAll(".row .label");
    SETTINGS.forEach(([key, label], idx) => {
      if (rows[idx]) rows[idx].textContent = tr(`set_${key}`, label);
    });
  }
  savedSettingsSnapshot = snapshotFromSettings(updated);
  draftSettings = cloneSettingsSnapshot(savedSettingsSnapshot);
  paintDraftSettings();
  fit();
}

function discardDraftSettings() {
  if (!savedSettingsSnapshot) return;
  draftSettings = cloneSettingsSnapshot(savedSettingsSnapshot);
  paintDraftSettings();
  fit();
}

