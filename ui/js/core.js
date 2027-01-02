/* EasyFiles interface: screens, navigation and calls to the Python bridge (window.pywebview.api). */

// File-type colors (pdf, word, powerpoint, excel) and distinct main-window tool palette.
const COLORS = {
  // File types
  pdf: "#E5484D",
  word: "#3B82F6",
  powerpoint: "#F97316",
  excel: "#22C55E",
  image: "#06B6D4",
  data: "#FACC15",
  html: "#38BDF8",
  email: "#FB7185",
  text: "#B8C0CC",
  multi: "#9CA3AF",
  // Main-window tools (distinct from file-type colors)
  indigo: "#818CF8",   // Organizar
  teal: "#2DD4BF",     // Otimizar
  violet: "#A78BFA",   // Editar
  gold: "#E2C08D",     // Segurança
  lime: "#A3D977",     // Extrair
  fuchsia: "#E879F9",  // Converter
  pink: "#EC4899",     // Pipeline
  silver: "#CBD5E1",   // Visualizar
};

// Font Awesome 6 Free (solid) codepoints for the icon names used by main/catalog.py.
const ICONS = {
  "arrow-left": "f060",
  "arrow-right-arrow-left": "f0ec",
  "arrow-up": "f062",
  "arrow-up-right-from-square": "f08e",
  "bolt": "f0e7",
  "book-open": "f518",
  "bookmark": "f02e",
  "box-open": "f49e",
  "briefcase": "f0b1",
  "caret-down": "f0d7",
  "caret-up": "f0d8",
  "chevron-down": "f078",
  "chevron-left": "f053",
  "chevron-right": "f054",
  "circle-check": "f058",
  "circle-info": "f05a",
  "circle-question": "f059",
  "clock-rotate-left": "f1da",
  "code": "f121",
  "code-branch": "f126",
  "code-compare": "e13a",
  "compass": "f14e",
  "compress": "f066",
  "crop-simple": "f565",
  "cubes": "f1b3",
  "desktop": "f390",
  "diagram-project": "f542",
  "display": "e163",
  "download": "f019",
  "droplet": "f043",
  "envelope": "f0e0",
  "eraser": "f12d",
  "eye": "f06e",
  "eye-slash": "f070",
  "file": "f15b",
  "file-code": "f1c9",
  "file-excel": "f1c3",
  "file-export": "f56e",
  "file-image": "f1c5",
  "file-lines": "f15c",
  "file-pdf": "f1c1",
  "file-powerpoint": "f1c4",
  "file-word": "f1c2",
  "filter": "f0b0",
  "fire": "f06d",
  "folder": "f07b",
  "folder-open": "f07c",
  "gear": "f013",
  "gears": "f085",
  "gem": "f3a5",
  "hard-drive": "f0a0",
  "hashtag": "f292",
  "house": "f015",
  "image": "f03e",
  "images": "f302",
  "layer-group": "f5fd",
  "link": "f0c1",
  "list-ol": "f0cb",
  "lock": "f023",
  "magnet": "f076",
  "magnifying-glass": "f002",
  "magnifying-glass-minus": "f010",
  "magnifying-glass-plus": "f00e",
  "minus": "f068",
  "object-group": "f247",
  "paper-plane": "f1d8",
  "pen-to-square": "f044",
  "pencil": "f303",
  "plus": "f067",
  "power-off": "f011",
  "rocket": "f135",
  "rotate-right": "f2f9",
  "scissors": "f0c4",
  "screwdriver-wrench": "f7d9",
  "shield-halved": "f3ed",
  "shuffle": "f074",
  "signature": "f5b7",
  "sort": "f0dc",
  "star": "f005",
  "table": "f0ce",
  "trash-can": "f2ed",
  "triangle-exclamation": "f071",
  "unlink": "f127",
  "unlock": "f09c",
  "wand-magic-sparkles": "e2ca",
  "wrench": "f0ad",
};

// Settings shown in the Configurações screen, with the body class that turns each animation off.
const SETTINGS = [
  ["window_animation", "Subir a janela", "no-window-anim"],
  ["icon_appear_animation", "Ícones pulando ao abrir", "no-appear-anim"],
  ["icon_hover_animation", "Ícones ao passar o mouse", "no-hover-anim"],
  ["tooltip_typing_animation", "Texto digitando", "no-typing-anim"],
];

const SVG_ICONS = {
  pipe: '<svg class="tile-svg" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M3 5a1.5 1.5 0 0 1 1.5-1.5H7A1.5 1.5 0 0 1 8.5 5v.75h4.25A3.25 3.25 0 0 1 16 9v6.25h.5V14.5A1.5 1.5 0 0 1 18 13h2.5a1.5 1.5 0 0 1 1.5 1.5v5a1.5 1.5 0 0 1-1.5 1.5H18a1.5 1.5 0 0 1-1.5-1.5v-.75h-.75A3.25 3.25 0 0 1 12.5 15.5V9.25H8.5V10A1.5 1.5 0 0 1 7 11.5H4.5A1.5 1.5 0 0 1 3 10V5Zm2 0v5h1.5V5H5Zm13.5 9.5v5H20v-5h-1.5Z"/></svg>',
};

const $ = (id) => document.getElementById(id);
const card = $("card");
const state = { view: "main", op: null, paths: [], fileItems: [], trail: [], poll: null, lastResultPath: "", resultReturnView: null, lastRun: null, refreshFormFiles: null };
const DEFAULT_ICON_SIZE = 88;
const DEFAULT_TEXT_SIZE = 13;
let api = null;
let catalog = [];
let operations = {};
let typeTimer = null;
let iconSizeBounds = { min: 48, max: 96, default: DEFAULT_ICON_SIZE };
let textSizeBounds = { min: 11, max: 16, default: DEFAULT_TEXT_SIZE };
let savedSettingsSnapshot = null;
let draftSettings = null;
let settingsControls = {};
let signatureFonts = {};
let textFonts = {};
let anonymizeEntities = [];
let signState = null;
let redactState = null;
let cropState = null;
let organizeState = null;
let filePickerState = null;
let externalPickerPending = null;
let externalPickerSeq = 1;
let imageEditState = null;
let wordRedactState = null;
let excelRedactState = null;
let watermarkState = null;
let viewerDrag = null;
let redactDrag = null;
let cropDrag = null;
let imageEditDrag = null;
let stagePan = null;
let hidingTimer = null;
const DEFAULT_HOME_ORDER = ["organize", "optimize", "edit", "security", "extract", "conversor", "pipeline", "visualizar"];
let homeMode = "Fixo";
let homeOrder = [...DEFAULT_HOME_ORDER];
let homeHidden = [];
let homeUsage = {};
let homeEditMode = false;
let homeEditOrder = [...DEFAULT_HOME_ORDER];
let homeEditHidden = [];
let homeDragCleanup = null;
let currentLang = "pt-BR";
let currentTheme = "dark";
let mainCustomSize = null;
let mainUserResized = false;
let settingsSection = "design";
let viewerMode = "Apps locais";
let customViewers = {
  pdf: "Apps locais",
  docx: "Apps locais",
  pptx: "Apps locais",
  xlsx: "Apps locais",
  md: "Apps locais",
  html: "Apps locais",
  eml: "Apps locais",
  txt: "Apps locais",
};
const CUSTOM_VIEWER_ITEMS = [
  { key: "pdf", label: "PDF", title: "PDF (.pdf)", icon: "file-pdf", color: "pdf" },
  { key: "docx", label: "DOCX", title: "Word (.docx)", icon: "file-word", color: "word" },
  { key: "pptx", label: "PPTX", title: "PowerPoint (.pptx)", icon: "file-powerpoint", color: "powerpoint" },
  { key: "xlsx", label: "XLSX", title: "Excel (.xlsx)", icon: "file-excel", color: "excel" },
  { key: "md", label: "MD", title: "Markdown (.md)", icon: "hashtag", color: "text" },
  { key: "html", label: "HTML", title: "HTML (.html)", icon: "code", color: "html" },
  { key: "eml", label: "EML", title: "E-mail (.eml)", icon: "envelope", color: "email" },
  { key: "txt", label: "Texto", title: "Texto (.txt, .csv, .json, ...)", icon: "file-lines", color: "text" },
];
const TEXT_VIEWER_EXTS = [
  ".txt", ".csv", ".tsv", ".json", ".jsonl", ".log", ".xml", ".yaml", ".yml",
  ".ini", ".cfg", ".conf", ".toml", ".env", ".sql", ".py", ".js", ".ts",
  ".css", ".bat", ".ps1", ".sh", ".rst", ".tex",
];
let compareReturnView = "result";
let compareZoom = 1.0;
let wordReturnView = "result";
let wordZoom = 1.0;
let mdPreviewData = null;
let xlsxPreviewData = null;
let emlEditorState = null;
let emlPreviewTimer = null;
let pdfViewerState = null;
let zoomRenderTimer = null;
let pipelineState = {
  catalog: null,
  icons: [],
  opById: {},
  editingId: null,
  existing: [],
  name: "",
  icon: "pipe",
  returnView: "hub",
  initialSnapshot: "",
  filterCategories: new Set(),
  filterFileTypes: new Set(),
  search: "",
  hideIncompatible: false,
  steps: [],
  selectedIdx: null,
  validation: { valid: false, issues: [], transitions: [], final_output_type: "" },
  dragPayload: null,
  nextUid: 1,
};
let pipelineUseState = { record: null, inputPaths: [] };
let pipelineReturnPending = null;
let pipelineRunSession = null;

const INTERACTIVE_PIPELINE_OPS = new Set([
  "crop",
  "redact",
  "sign",
  "organize_pages",
  "remove_pages",
  "extract_pages",
  "powerpoint_organize_slides",
  "powerpoint_remove_slides",
  "powerpoint_extract_slides",
  "word_organize_sections",
  "word_remove_sections",
  "word_extract_sections",
  "excel_remove_sheets",
  "excel_extract_sheets",
  "word_redact",
  "excel_redact",
  "image_crop",
  "image_resize",
  "image_rotate",
]);

const PER_FILE_MANUAL_OPS = new Set([
  "sign",
  "crop",
  "redact",
  "organize_pages",
  "remove_pages",
  "extract_pages",
  "powerpoint_organize_slides",
  "powerpoint_remove_slides",
  "powerpoint_extract_slides",
  "word_organize_sections",
  "word_remove_sections",
  "word_extract_sections",
  "excel_remove_sheets",
  "excel_extract_sheets",
  "word_redact",
  "excel_redact",
]);

const ORGANIZE_VIEWER_OPS = {
  organize_pages: { kind: "pdf", action: "reorder", fieldKey: "order", singular: "Página", plural: "páginas", sidebarTitle: "Sequência do PDF", applyLabel: "Organizar PDF", tip: "Arraste as páginas na coluna direita para reordenar • Desmarque a caixa para excluir do PDF", emptyErr: "Mantenha ao menos uma página marcada para gerar o PDF." },
  remove_pages: { kind: "pdf", action: "remove", fieldKey: "pages", singular: "Página", plural: "páginas", sidebarTitle: "Páginas do PDF", applyLabel: "Remover páginas", tip: "Desmarque as páginas que deseja remover • Clique para pré-visualizar", emptyErr: "Mantenha ao menos uma página no PDF (não é possível remover todas)." },
  extract_pages: { kind: "pdf", action: "extract", fieldKey: "pages", singular: "Página", plural: "páginas", sidebarTitle: "Páginas do PDF", applyLabel: "Extrair páginas", tip: "Marque as páginas que deseja extrair • Clique para pré-visualizar", emptyErr: "Marque ao menos uma página para extrair." },
  powerpoint_organize_slides: { kind: "pptx", action: "reorder", fieldKey: "order", singular: "Slide", plural: "slides", sidebarTitle: "Sequência de slides", applyLabel: "Reordenar slides", tip: "Arraste os slides na coluna direita para reordenar • Desmarque para excluir", emptyErr: "Mantenha ao menos um slide marcado." },
  powerpoint_remove_slides: { kind: "pptx", action: "remove", fieldKey: "pages", singular: "Slide", plural: "slides", sidebarTitle: "Slides da apresentação", applyLabel: "Remover slides", tip: "Desmarque os slides que deseja remover • Clique para pré-visualizar", emptyErr: "Mantenha ao menos um slide na apresentação." },
  powerpoint_extract_slides: { kind: "pptx", action: "extract", fieldKey: "pages", singular: "Slide", plural: "slides", sidebarTitle: "Slides da apresentação", applyLabel: "Extrair slides", tip: "Marque os slides que deseja extrair • Clique para pré-visualizar", emptyErr: "Marque ao menos um slide para extrair." },
  word_organize_sections: { kind: "docx", action: "reorder", fieldKey: "order", singular: "Seção", plural: "seções", sidebarTitle: "Sequência de seções", applyLabel: "Reordenar seções", tip: "Arraste as seções na coluna direita para reordenar • Desmarque para excluir", emptyErr: "Mantenha ao menos uma seção marcada." },
  word_remove_sections: { kind: "docx", action: "remove", fieldKey: "pages", singular: "Seção", plural: "seções", sidebarTitle: "Seções do Word", applyLabel: "Remover seções", tip: "Desmarque as seções que deseja remover • Clique para pré-visualizar", emptyErr: "Mantenha ao menos uma seção no documento." },
  word_extract_sections: { kind: "docx", action: "extract", fieldKey: "pages", singular: "Seção", plural: "seções", sidebarTitle: "Seções do Word", applyLabel: "Extrair seções", tip: "Marque as seções que deseja extrair • Clique para pré-visualizar", emptyErr: "Marque ao menos uma seção para extrair." },
  excel_remove_sheets: { kind: "xlsx", action: "remove", fieldKey: "sheets", singular: "Aba", plural: "abas", sidebarTitle: "Abas da planilha", applyLabel: "Remover abas", tip: "Desmarque as abas que deseja remover • Clique para pré-visualizar", emptyErr: "Mantenha ao menos uma aba na planilha." },
  excel_extract_sheets: { kind: "xlsx", action: "extract", fieldKey: "sheets", singular: "Aba", plural: "abas", sidebarTitle: "Abas da planilha", applyLabel: "Extrair abas", tip: "Marque as abas que deseja extrair • Clique para pré-visualizar", emptyErr: "Marque ao menos uma aba para extrair." },
};

let pipelineErrorContext = null;

const PIPELINE_MANUAL_NOTICE =
  "Atenção: ao selecionar o modo Manual, o pipeline será pausado nesta etapa e exigirá sua interação para continuar e ser concluído.";

const VIEWER_DEFAULT_APPLY_LABELS = {
  "viewer-apply": "Assinar PDF",
  "redact-viewer-apply": "Anonimizar PDF",
  "word-redact-apply": "Anonimizar Word",
  "excel-redact-apply": "Anonimizar Excel",
  "crop-viewer-apply": "Recortar PDF",
  "organize-viewer-apply": "Organizar PDF",
  "img-edit-apply": "Aplicar",
};

function isManualInteractiveStep(step) {
  if (!step || !INTERACTIVE_PIPELINE_OPS.has(step.op_id)) return false;
  return String(step.values?.mode || "") === "Manual";
}

function pipelineHasManualSteps(steps) {
  return Array.isArray(steps) && steps.some((step) => isManualInteractiveStep(step));
}

function findNextManualStep(steps, startIdx = 0) {
  if (!Array.isArray(steps)) return -1;
  for (let i = Math.max(0, startIdx); i < steps.length; i++) {
    if (isManualInteractiveStep(steps[i])) return i;
  }
  return -1;
}

function makePipelineManualNotice(text = PIPELINE_MANUAL_NOTICE) {
  const el = document.createElement("div");
  el.className = "pipeline-manual-notice";
  el.setAttribute("role", "status");
  el.textContent = text;
  return el;
}

function restoreViewerApplyLabels() {
  for (const [id, label] of Object.entries(VIEWER_DEFAULT_APPLY_LABELS)) {
    const btn = $(id);
    if (btn) btn.textContent = label;
  }
}
let pendingDeletePipeline = null;
let updateStatus = { available: false, checked: false, download: { state: "idle" } };
let updatePollTimer = null;

const MIN_ZOOM = 0.5;
const MAX_ZOOM = 3.0;
const ZOOM_STEP = 0.25;

function clampZoom(value) {
  return Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, Math.round(value * 100) / 100));
}

function updateZoomUi(prefix, zoom) {
  $(`${prefix}-zoom-reset`).textContent = `${Math.round(zoom * 100)}%`;
  $(`${prefix}-zoom-out`).disabled = zoom <= MIN_ZOOM + 0.001;
  $(`${prefix}-zoom-in`).disabled = zoom >= MAX_ZOOM - 0.001;
}

function layoutZoomedPdfPage(stageId, pageId, meta, zoom) {
  const stage = $(stageId);
  const availW = Math.max(100, stage.clientWidth - 16);
  const availH = Math.max(100, stage.clientHeight - 16);
  const fitScale = Math.min(availW / meta.width, availH / meta.height);
  const scale = fitScale * (zoom || 1);
  const pageEl = $(pageId);
  pageEl.style.width = `${Math.floor(meta.width * scale)}px`;
  pageEl.style.height = `${Math.floor(meta.height * scale)}px`;
}

function schedulePdfZoomImageRefresh(imgId, pageNumber, zoom, meta, sourcePath = state.paths[0]) {
  if (!meta || !sourcePath) return;
  clearTimeout(zoomRenderTimer);
  zoomRenderTimer = setTimeout(async () => {
    const targetMaxWidth = Math.round(Math.min(2400, 900 * Math.max(1, zoom)));
    try {
      const pageData = await api.pdf_page_image(sourcePath, pageNumber, targetMaxWidth);
      $(imgId).src = pageData.src;
    } catch {
      // Keep the current rendered bitmap if the viewer closes mid-request.
    }
  }, 180);
}

function activeViewerZoomSpec() {
  switch (state.view) {
    case "sign-viewer":
      return { get: () => (signState ? signState.zoom || 1 : 1), set: setSignZoom };
    case "redact-viewer":
      return { get: () => (redactState ? redactState.zoom || 1 : 1), set: setRedactZoom };
    case "word-redact-viewer":
      return { get: () => (wordRedactState ? wordRedactState.zoom || 1 : 1), set: applyWordRedactZoom };
    case "excel-redact-viewer":
      return { get: () => (excelRedactState ? excelRedactState.zoom || 1 : 1), set: applyExcelRedactZoom };
    case "crop-viewer":
      return { get: () => (cropState ? cropState.zoom || 1 : 1), set: setCropZoom };
    case "organize-viewer":
      return { get: () => (organizeState ? organizeState.zoom || 1 : 1), set: setOrganizeZoom };
    case "image-editor":
      return { get: () => (imageEditState ? imageEditState.zoom || 1 : 1), set: setImageEditorZoom };
    case "compare-viewer":
      return { get: () => compareZoom, set: applyCompareZoom };
    case "word-viewer":
      return { get: () => wordZoom, set: applyWordZoom };
    case "eml-editor":
      return { get: () => (emlEditorState ? emlEditorState.zoom || 1 : 1), set: applyEmlEditorZoom };
    case "pdf-viewer":
      return { get: () => (pdfViewerState ? pdfViewerState.zoom || 1 : 1), set: setPdfViewerZoom };
    default:
      return null;
  }
}

function bindZoomControls(prefix, getZoom, setZoom, wheelStageId = null) {
  setIcon($(`${prefix}-zoom-out`), "magnifying-glass-minus");
  setIcon($(`${prefix}-zoom-in`), "magnifying-glass-plus");
  $(`${prefix}-zoom-out`).addEventListener("click", () => setZoom(getZoom() - ZOOM_STEP));
  $(`${prefix}-zoom-in`).addEventListener("click", () => setZoom(getZoom() + ZOOM_STEP));
  $(`${prefix}-zoom-reset`).addEventListener("click", () => setZoom(1.0));
  if (wheelStageId) {
    $(wheelStageId).addEventListener("wheel", (event) => {
      if (!event.ctrlKey) return;
      event.preventDefault();
      event.stopPropagation();
      const delta = event.deltaY < 0 ? 0.15 : -0.15;
      setZoom(getZoom() + delta);
    }, { passive: false });
  }
}

function bindStagePan(stageId) {
  const stage = $(stageId);
  stage.addEventListener("mousedown", (event) => {
    const wantsPan = event.button === 1 || (event.button === 0 && event.ctrlKey);
    if (!wantsPan) return;
    event.preventDefault();
    event.stopPropagation();
    stagePan = {
      stage,
      startX: event.clientX,
      startY: event.clientY,
      scrollLeft: stage.scrollLeft,
      scrollTop: stage.scrollTop,
    };
    stage.classList.add("panning");
  }, { capture: true });
  stage.addEventListener("auxclick", (event) => {
    if (event.button === 1) event.preventDefault();
  });
}

function setIcon(element, name) {
  if (SVG_ICONS[name]) {
    element.innerHTML = SVG_ICONS[name];
    return;
  }
  const hex = ICONS[name] || ICONS["file-lines"];
  element.textContent = String.fromCodePoint(parseInt(hex, 16));
}

function fit() {
  if (card.classList.contains("viewer-mode")) return;
  requestAnimationFrame(() => {
    if (!api || card.classList.contains("viewer-mode")) return;
    if (mainUserResized && mainCustomSize) {
      api.fit(mainCustomSize.width, mainCustomSize.height);
    } else {
      api.fit(card.offsetWidth, card.offsetHeight);
    }
  });
}

function closeMinimizeMenu() {
  $("minimize-menu").classList.add("hidden");
}

function toggleMinimizeMenu(forceOpen = null) {
  const menu = $("minimize-menu");
  const nextOpen = forceOpen === null ? menu.classList.contains("hidden") : Boolean(forceOpen);
  menu.classList.toggle("hidden", !nextOpen);
}

let activeSelectMenu = null;

function closeActiveSelectMenu() {
  if (!activeSelectMenu) return;
  const { menu, trigger } = activeSelectMenu;
  menu.remove();
  trigger.classList.remove("open");
  trigger.setAttribute("aria-expanded", "false");
  activeSelectMenu = null;
}

function syncEnhancedSelect(selectEl) {
  if (!selectEl || !selectEl._efSelect) return;
  const { wrap, trigger, valueEl } = selectEl._efSelect;
  wrap.classList.toggle("hidden", selectEl.classList.contains("hidden"));
  const selectedOpt = selectEl.selectedOptions?.[0] || selectEl.options?.[selectEl.selectedIndex] || null;
  valueEl.textContent = selectedOpt ? selectedOpt.textContent : "";
  if (selectedOpt?.style?.fontFamily) {
    trigger.style.fontFamily = selectedOpt.style.fontFamily;
    trigger.style.fontStyle = selectedOpt.style.fontStyle || "normal";
  } else if (selectEl.style?.fontFamily) {
    trigger.style.fontFamily = selectEl.style.fontFamily;
    trigger.style.fontStyle = selectEl.style.fontStyle || "normal";
  } else {
    trigger.style.fontFamily = "";
    trigger.style.fontStyle = "";
  }
}

function openEnhancedSelectMenu(selectEl) {
  const ctx = selectEl._efSelect;
  if (!ctx) return;
  const { trigger } = ctx;
  if (activeSelectMenu && activeSelectMenu.selectEl === selectEl) {
    closeActiveSelectMenu();
    return;
  }
  closeActiveSelectMenu();

  const opts = Array.from(selectEl.options || []);
  if (!opts.length) return;

  const menu = document.createElement("div");
  menu.className = "ef-select-menu";
  menu.setAttribute("role", "listbox");

  let focusedIdx = Math.max(0, selectEl.selectedIndex);
  const buttons = opts.map((opt, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "ef-select-option";
    btn.setAttribute("role", "option");
    const isSel = idx === selectEl.selectedIndex;
    btn.classList.toggle("selected", isSel);
    btn.setAttribute("aria-selected", isSel ? "true" : "false");
    btn.textContent = opt.textContent;
    if (opt.style?.fontFamily) {
      btn.style.fontFamily = opt.style.fontFamily;
      btn.style.fontStyle = opt.style.fontStyle || "normal";
    }
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (selectEl.value !== opt.value) {
        selectEl.value = opt.value;
        selectEl.dispatchEvent(new Event("change", { bubbles: true }));
      }
      syncEnhancedSelect(selectEl);
      closeActiveSelectMenu();
      trigger.focus();
    });
    menu.append(btn);
    return btn;
  });

  // Mount inside #card so bounds, theme colors (--accent) and window clipping match 100%.
  card.append(menu);
  const cardRect = card.getBoundingClientRect();
  const trigRect = trigger.getBoundingClientRect();
  const pad = 8;
  const maxMenuW = Math.max(120, cardRect.width - pad * 2);
  const width = Math.min(maxMenuW, Math.max(trigRect.width, 150));
  const left = Math.max(cardRect.left + pad, Math.min(trigRect.left, cardRect.right - width - pad));

  const spaceBelow = cardRect.bottom - trigRect.bottom - pad;
  const spaceAbove = trigRect.top - cardRect.top - pad;
  const openUp = spaceBelow < 110 && spaceAbove > spaceBelow;
  const avail = openUp ? spaceAbove : spaceBelow;
  const maxHeight = Math.max(76, Math.min(180, Math.floor(avail)));

  menu.style.width = `${Math.round(width)}px`;
  menu.style.left = `${Math.round(left)}px`;
  menu.style.maxHeight = `${maxHeight}px`;
  const renderedH = Math.min(menu.scrollHeight, maxHeight);
  const top = openUp
    ? Math.max(cardRect.top + pad, trigRect.top - renderedH - 4)
    : Math.min(cardRect.bottom - renderedH - pad, trigRect.bottom + 4);
  menu.style.top = `${Math.round(top)}px`;

  if (buttons[focusedIdx]) {
    buttons[focusedIdx].classList.add("focused");
    buttons[focusedIdx].scrollIntoView({ block: "nearest" });
  }

  trigger.classList.add("open");
  trigger.setAttribute("aria-expanded", "true");
  activeSelectMenu = {
    selectEl,
    trigger,
    menu,
    moveFocus(delta) {
      if (!buttons.length) return;
      buttons[focusedIdx]?.classList.remove("focused");
      focusedIdx = (focusedIdx + delta + buttons.length) % buttons.length;
      buttons[focusedIdx].classList.add("focused");
      buttons[focusedIdx].scrollIntoView({ block: "nearest" });
    },
    chooseFocused() {
      buttons[focusedIdx]?.click();
    },
  };
}

function enhanceSelect(selectEl, { inline = false } = {}) {
  if (!selectEl) return selectEl;
  if (selectEl._efSelect) {
    syncEnhancedSelect(selectEl);
    return selectEl;
  }
  const wrap = document.createElement("div");
  wrap.className = "ef-select";
  if (inline) wrap.classList.add("is-inline");
  if (selectEl.classList.contains("hidden")) wrap.classList.add("hidden");

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "ef-select-trigger";
  trigger.setAttribute("aria-haspopup", "listbox");
  trigger.setAttribute("aria-expanded", "false");
  const ariaLbl = selectEl.getAttribute("aria-label");
  if (ariaLbl) trigger.setAttribute("aria-label", ariaLbl);
  if (selectEl.title) trigger.title = selectEl.title;

  const valueEl = document.createElement("span");
  valueEl.className = "ef-select-value";
  const chevron = document.createElement("span");
  chevron.className = "fa ef-select-chevron";
  chevron.setAttribute("aria-hidden", "true");
  setIcon(chevron, "chevron-down");
  trigger.append(valueEl, chevron);

  if (selectEl.parentNode) {
    selectEl.parentNode.insertBefore(wrap, selectEl);
  }
  selectEl.classList.add("ef-select-native");
  wrap.append(selectEl, trigger);
  selectEl._efSelect = { wrap, trigger, valueEl };

  trigger.addEventListener("click", (e) => {
    e.stopPropagation();
    openEnhancedSelectMenu(selectEl);
  });
  trigger.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (activeSelectMenu?.selectEl === selectEl) activeSelectMenu.moveFocus(1);
      else openEnhancedSelectMenu(selectEl);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (activeSelectMenu?.selectEl === selectEl) activeSelectMenu.moveFocus(-1);
      else openEnhancedSelectMenu(selectEl);
    } else if (e.key === "Enter" || e.key === " ") {
      if (activeSelectMenu?.selectEl === selectEl) {
        e.preventDefault();
        activeSelectMenu.chooseFocused();
      } else {
        e.preventDefault();
        openEnhancedSelectMenu(selectEl);
      }
    }
  });
  selectEl.addEventListener("change", () => syncEnhancedSelect(selectEl));
  syncEnhancedSelect(selectEl);
  return selectEl;
}

function showView(view) {
  closeMinimizeMenu();
  closeActiveSelectMenu();
  if (view !== "main" || !homeEditMode) {
    card.classList.remove("home-edit-wide");
    hideHomeHiddenTooltip();
  }
  if (view !== "sign-viewer" && view !== "compare-viewer" && view !== "word-viewer" && view !== "word-redact-viewer" && view !== "excel-redact-viewer" && view !== "pdf-viewer" && view !== "redact-viewer" && view !== "crop-viewer" && view !== "organize-viewer" && view !== "file-picker" && view !== "image-editor" && view !== "eml-editor" && view !== "pipeline") {
    card.classList.remove("viewer-mode");
  }
  for (const name of ["main", "category", "history", "about", "settings-hub", "settings", "form", "file-picker", "sign-viewer", "redact-viewer", "word-redact-viewer", "excel-redact-viewer", "crop-viewer", "organize-viewer", "image-editor", "compare-viewer", "word-viewer", "eml-editor", "pdf-viewer", "pipeline-hub", "pipeline-list", "pipeline-use", "pipeline", "progress", "result"]) {
    $(`view-${name}`).classList.toggle("hidden", name !== view);
  }
  state.view = view;
  $(`view-${view}`).scrollTop = 0;
  clearHint();
}

const BACK_ON_MINIMIZE_VIEWS = new Set([
  "file-picker",
  "sign-viewer",
  "redact-viewer",
  "word-redact-viewer",
  "excel-redact-viewer",
  "crop-viewer",
  "organize-viewer",
  "image-editor",
  "compare-viewer",
  "word-viewer",
  "eml-editor",
  "pdf-viewer",
]);

async function minimizeWindow({ viewer = false } = {}) {
  if (state.view === "settings" && !viewer && warnUnsavedSettings()) {
    return;
  }
  if (homeEditMode) {
    homeEditMode = false;
    stopHomeDrag();
    card.classList.remove("home-edit-wide");
    hideHomeHiddenTooltip();
  }
  if (card.classList.contains("sink")) return;
  clearTimeout(hidingTimer);
  const animate = !document.body.classList.contains("no-window-anim");
  card.classList.remove("rise", "sink");
  if (animate) {
    void card.offsetWidth;
    card.classList.add("sink");
  }
  try {
    if (api) await api.hide_window(animate);
  } finally {
    card.classList.remove("sink");
    if (viewer) card.classList.remove("viewer-mode");
  }
}

function setHeader(title, color, { back = false, gear = false, history = false, depth = 0 } = {}) {
  $("title").textContent = title;
  card.dataset.color = color;
  card.style.setProperty("--accent", COLORS[color] || COLORS.multi);
  $("back").disabled = !back;
  $("gear").disabled = !gear;
  $("history-btn").disabled = !history;
  const indicator = $("navigation-depth");
  indicator.replaceChildren();
  for (let index = 0; index < depth; index++) {
    const dot = document.createElement("span");
    dot.classList.toggle("active", index === depth - 1);
    indicator.append(dot);
  }
  if (depth > 0) {
    indicator.setAttribute("aria-label", `Nível de navegação: ${depth}`);
    indicator.removeAttribute("aria-hidden");
  } else {
    indicator.removeAttribute("aria-label");
    indicator.setAttribute("aria-hidden", "true");
  }
}

function visibleDepth(trail) {
  if (!trail.length) return 0;
  if (
    trail.length >= 2
    && trail[0].groups.length === 1
    && !(trail[0].groups[0].groups && trail[0].groups[0].groups.length)
  ) {
    return trail.length - 1;
  }
  return trail.length;
}

function operationDepth() {
  return visibleDepth(state.trail) + 1;
}

function tile(label, icon, color, index, onClick, badge = null) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "tile tile-hit pop";
  button.style.setProperty("--c", COLORS[color] || COLORS.multi);
  button.style.setProperty("--i", index);
  button.setAttribute("aria-label", label);

  const face = document.createElement("span");
  face.className = "tile-card";
  if (badge) {
    face.classList.add("has-badge");
    const iconSpan = document.createElement("span");
    iconSpan.className = "tile-icon fa";
    setIcon(iconSpan, icon);
    const badgeSpan = document.createElement("span");
    badgeSpan.className = "tile-badge";
    badgeSpan.textContent = badge;
    face.append(iconSpan, badgeSpan);
  } else {
    setIcon(face, icon);
  }
  button.append(face);
  button.addEventListener("mouseenter", () => typeHint(label));
  button.addEventListener("mouseleave", clearHint);
  button.addEventListener("click", onClick);
  return button;
}

// Types the text under the grid one letter at a time (or shows it at once when the setting is off).
function typeHint(text) {
  clearInterval(typeTimer);
  const hint = $("hint");
  if (document.body.classList.contains("no-typing-anim")) {
    hint.textContent = text;
    return;
  }
  hint.textContent = "";
  let index = 0;
  typeTimer = setInterval(() => {
    index += 1;
    hint.textContent = text.slice(0, index);
    if (index >= text.length) clearInterval(typeTimer);
  }, 22);
}

function clearHint() {
  clearInterval(typeTimer);
  $("hint").textContent = "";
}

