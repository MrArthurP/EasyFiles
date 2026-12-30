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
    if (api && !card.classList.contains("viewer-mode")) {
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

// ----- main and category screens -----

function normalizeHomeOrderClient(raw) {
  const out = [];
  if (Array.isArray(raw)) {
    for (const id of raw) {
      if (typeof id === "string" && DEFAULT_HOME_ORDER.includes(id) && !out.includes(id)) {
        out.push(id);
      }
    }
  }
  for (const id of DEFAULT_HOME_ORDER) {
    if (!out.includes(id)) out.push(id);
  }
  return out;
}

function homeItemCatalogMap() {
  const byId = {};
  for (const category of catalog) {
    byId[category.id] = {
      id: category.id,
      label: category.label,
      icon: category.icon,
      color: category.color,
      action: () => openCategory(category),
    };
  }
  byId.visualizar = {
    id: "visualizar",
    label: "Visualizar",
    icon: "eye",
    color: "silver",
    action: openQuickViewer,
  };
  byId.pipeline = {
    id: "pipeline",
    label: "Pipeline",
    icon: "pipe",
    color: "pink",
    action: openPipelineHub,
  };
  return byId;
}

function categoryIdForOperation(opId) {
  for (const category of catalog) {
    const stack = [...(category.groups || [])];
    while (stack.length) {
      const grp = stack.pop();
      if ((grp.operations || []).some((op) => op.id === opId)) {
        return category.id;
      }
      if (grp.groups) stack.push(...grp.groups);
    }
  }
  return null;
}

function bumpLocalHomeUsage(itemId) {
  if (!itemId || !DEFAULT_HOME_ORDER.includes(itemId)) return;
  homeUsage = { ...(homeUsage || {}), [itemId]: (Number(homeUsage?.[itemId]) || 0) + 1 };
}

function normalizeHomeHiddenClient(raw) {
  const out = [];
  if (Array.isArray(raw)) {
    for (const id of raw) {
      if (typeof id === "string" && DEFAULT_HOME_ORDER.includes(id) && !out.includes(id)) {
        out.push(id);
      }
    }
  }
  return out.length >= DEFAULT_HOME_ORDER.length ? [] : out;
}

function resolvedHomeOrder() {
  if (homeEditMode) {
    const order = normalizeHomeOrderClient(homeEditOrder);
    const hidden = new Set(normalizeHomeHiddenClient(homeEditHidden));
    const visible = order.filter((id) => !hidden.has(id));
    return visible.length ? visible : order;
  }
  if (homeMode === "Dinâmico") {
    return [...DEFAULT_HOME_ORDER].sort((a, b) => {
      const diff = (Number(homeUsage?.[b]) || 0) - (Number(homeUsage?.[a]) || 0);
      if (diff !== 0) return diff;
      return DEFAULT_HOME_ORDER.indexOf(a) - DEFAULT_HOME_ORDER.indexOf(b);
    });
  }
  if (homeMode === "Personalizado") {
    const order = normalizeHomeOrderClient(homeOrder);
    const hidden = new Set(normalizeHomeHiddenClient(homeHidden));
    const visible = order.filter((id) => !hidden.has(id));
    return visible.length ? visible : order;
  }
  return [...DEFAULT_HOME_ORDER];
}

function stopHomeDrag() {
  if (homeDragCleanup) {
    homeDragCleanup();
    homeDragCleanup = null;
  }
}

function bindHomeTileDrag(tileEl, grid, label) {
  tileEl.addEventListener("pointerdown", (event) => {
    if (!homeEditMode || event.button !== 0) return;
    event.preventDefault();
    stopHomeDrag();

    const startX = event.clientX;
    const startY = event.clientY;
    const rect = tileEl.getBoundingClientRect();
    const offsetX = startX - rect.left;
    const offsetY = startY - rect.top;
    let dragging = false;
    let ghost = null;

    const cleanup = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onEnd);
      window.removeEventListener("pointercancel", onEnd);
      if (ghost) ghost.remove();
      tileEl.classList.remove("home-dragging");
      if (homeEditMode) clearHint();
      homeDragCleanup = null;
    };

    const onMove = (moveEvent) => {
      const dx = moveEvent.clientX - startX;
      const dy = moveEvent.clientY - startY;
      if (!dragging) {
        if (Math.hypot(dx, dy) < 4) return;
        dragging = true;
        tileEl.classList.remove("pop");
        tileEl.classList.add("home-dragging");
        const sourceCard = tileEl.querySelector(".tile-card");
        ghost = sourceCard ? sourceCard.cloneNode(true) : document.createElement("div");
        ghost.className = "tile-card home-drag-ghost";
        ghost.style.width = `${rect.width}px`;
        ghost.style.height = `${rect.height}px`;
        const tileColor = tileEl.style.getPropertyValue("--c");
        if (tileColor) {
          ghost.style.setProperty("--c", tileColor);
        }
        document.body.append(ghost);
        typeHint(`Movendo: ${label}`);
      }

      ghost.style.left = `${moveEvent.clientX - offsetX}px`;
      ghost.style.top = `${moveEvent.clientY - offsetY}px`;

      const gridRect = grid.getBoundingClientRect();
      if (moveEvent.clientY < gridRect.top + 28) {
        grid.scrollTop = Math.max(0, grid.scrollTop - 10);
      } else if (moveEvent.clientY > gridRect.bottom - 28) {
        grid.scrollTop = Math.min(grid.scrollHeight, grid.scrollTop + 10);
      }

      const siblings = Array.from(grid.children);
      let target = null;
      for (const candidate of siblings) {
        if (candidate === tileEl) continue;
        const r = candidate.getBoundingClientRect();
        if (
          moveEvent.clientX >= r.left && moveEvent.clientX <= r.right &&
          moveEvent.clientY >= r.top && moveEvent.clientY <= r.bottom
        ) {
          target = candidate;
          break;
        }
      }
      if (target) {
        const fromIdx = siblings.indexOf(tileEl);
        const toIdx = siblings.indexOf(target);
        if (fromIdx < toIdx) {
          grid.insertBefore(tileEl, target.nextSibling);
        } else {
          grid.insertBefore(tileEl, target);
        }
        homeEditOrder = Array.from(grid.children).map((el) => el.dataset.homeId);
      }
    };

    const onEnd = () => cleanup();

    homeDragCleanup = cleanup;
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onEnd);
    window.addEventListener("pointercancel", onEnd);
  });
}

function hideHomeHiddenTooltip() {
  const tip = $("home-hidden-tooltip");
  if (tip) {
    tip.classList.add("hidden");
    tip.textContent = "";
  }
}

function showHomeHiddenTooltip(chipEl, text) {
  const tip = $("home-hidden-tooltip");
  if (!tip || !chipEl) return;
  const rect = chipEl.getBoundingClientRect();
  tip.textContent = text;
  tip.style.left = `${Math.round(rect.right + 8)}px`;
  tip.style.top = `${Math.round(rect.top + rect.height / 2)}px`;
  tip.classList.remove("hidden");
}

function renderMain() {
  stopHomeDrag();
  hideHomeHiddenTooltip();
  const grid = $("grid");
  const viewMain = $("view-main");
  const editBar = $("home-edit-bar");
  grid.innerHTML = "";
  state.op = null;
  state.trail = [];

  const byId = homeItemCatalogMap();
  const order = resolvedHomeOrder();
  let visualIndex = 0;
  for (const itemId of order) {
    const item = byId[itemId];
    if (!item) continue;
    const btn = tile(
      item.label,
      item.icon,
      item.color,
      visualIndex,
      homeEditMode ? () => {} : item.action,
    );
    btn.dataset.homeId = item.id;
    if (homeEditMode) {
      btn.classList.add("home-editable");
      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "home-tile-remove";
      removeBtn.title = `Remover ${item.label} da tela inicial`;
      removeBtn.setAttribute("aria-label", `Remover ${item.label} da tela inicial`);
      const removeIcon = document.createElement("span");
      removeIcon.className = "fa";
      setIcon(removeIcon, "trash-can");
      removeBtn.append(removeIcon);
      removeBtn.addEventListener("pointerdown", (event) => {
        event.stopPropagation();
      });
      removeBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        const visibleCount = resolvedHomeOrder().length;
        if (visibleCount <= 1) {
          typeHint("Mantenha pelo menos 1 ícone na tela inicial");
          return;
        }
        homeEditHidden = normalizeHomeHiddenClient([...homeEditHidden, item.id]);
        renderMain();
      });
      btn.append(removeBtn);
      bindHomeTileDrag(btn, grid, item.label);
    }
    grid.append(btn);
    visualIndex += 1;
  }

  const hiddenSection = $("home-hidden-section");
  const hiddenList = $("home-hidden-list");
  if (hiddenSection && hiddenList) {
    hiddenList.replaceChildren();
    hiddenList.onscroll = hideHomeHiddenTooltip;
    const hiddenIds = homeEditMode ? normalizeHomeHiddenClient(homeEditHidden) : [];
    hiddenSection.classList.toggle("hidden", !homeEditMode);
    if (homeEditMode) {
      if (!hiddenIds.length) {
        const empty = document.createElement("div");
        empty.className = "home-hidden-empty";
        empty.title = "Ícones removidos aparecem aqui";
        const emptyIcon = document.createElement("span");
        emptyIcon.className = "fa";
        setIcon(emptyIcon, "trash-can");
        empty.append(emptyIcon);
        hiddenList.append(empty);
      } else {
        const orderMap = normalizeHomeOrderClient(homeEditOrder);
        const sortedHidden = [...hiddenIds].sort((a, b) => orderMap.indexOf(a) - orderMap.indexOf(b));
        for (const hiddenId of sortedHidden) {
          const item = byId[hiddenId];
          if (!item) continue;
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = "home-hidden-chip";
          chip.setAttribute("aria-label", `Restaurar ${item.label}`);
          const plus = document.createElement("span");
          plus.className = "fa home-hidden-plus";
          setIcon(plus, "plus");
          const icon = document.createElement("span");
          icon.className = "fa";
          icon.style.color = COLORS[item.color] || COLORS.multi;
          setIcon(icon, item.icon);
          chip.append(icon, plus);
          chip.addEventListener("pointerenter", () => showHomeHiddenTooltip(chip, item.label));
          chip.addEventListener("focus", () => showHomeHiddenTooltip(chip, item.label));
          chip.addEventListener("pointerleave", hideHomeHiddenTooltip);
          chip.addEventListener("blur", hideHomeHiddenTooltip);
          chip.addEventListener("click", () => {
            hideHomeHiddenTooltip();
            homeEditHidden = homeEditHidden.filter((id) => id !== item.id);
            renderMain();
          });
          hiddenList.append(chip);
        }
      }
    }
  }

  card.classList.toggle("home-edit-wide", homeEditMode);
  viewMain.classList.toggle("home-editing", homeEditMode);
  viewMain.classList.toggle("scrollable", !homeEditMode && grid.children.length > 6);
  if (editBar) editBar.classList.toggle("hidden", !homeEditMode);
  if (homeEditMode) {
    setHeader("Organizar Início", "multi", { back: true, depth: 2 });
  } else {
    setHeader("EasyFiles", "multi", { gear: true, history: true });
  }
  showView("main");
  fit();
}

function openCategory(category) {
  if (category.groups.length === 1) {
    openTrail([category, category.groups[0]]);
    return;
  }
  openTrail([category]);
}

function openTrail(trail) {
  if (!trail.length) {
    renderMain();
    return;
  }
  const node = trail[trail.length - 1];
  const subgroups = node.groups || [];
  const ops = node.operations || [];

  const grid = $("cat-grid");
  grid.innerHTML = "";
  let idx = 0;
  for (const child of subgroups) {
    grid.append(tile(
      child.label, child.icon, child.color || node.color, idx++, () => openTrail([...trail, child]), child.badge,
    ));
  }
  for (const op of ops) {
    grid.append(tile(op.label, op.icon, op.color, idx++, () => beginOperation(op, trail), op.badge));
  }
  $("view-category").classList.toggle("scrollable", subgroups.length + ops.length > 6);
  state.trail = trail;
  const isSingleWrapper = trail.length === 2 && trail[0].groups.length === 1 && !subgroups.length;
  const title = isSingleWrapper ? trail[0].label : node.label;
  setHeader(title, node.color || trail[0].color, { back: true, depth: visibleDepth(trail) });
  showView("category");
  fit();
}

function returnTo() {
  if (state.resultReturnView === "pipeline-use" && pipelineUseState.record) {
    openPipelineUse(pipelineUseState.record, { keepFiles: true });
    return;
  }
  if (state.trail.length) {
    openTrail(state.trail);
  } else {
    renderMain();
  }
}

function goBack() {
  if (state.view === "sign-viewer") {
    exitSignViewer();
  } else if (state.view === "redact-viewer") {
    exitRedactViewer();
  } else if (state.view === "word-redact-viewer") {
    exitWordRedactViewer();
  } else if (state.view === "excel-redact-viewer") {
    exitExcelRedactViewer();
  } else if (state.view === "crop-viewer") {
    exitCropViewer();
  } else if (state.view === "organize-viewer") {
    exitOrganizeViewer();
  } else if (state.view === "file-picker") {
    cancelFilePicker();
  } else if (state.view === "image-editor") {
    exitImageEditor();
  } else if (state.view === "compare-viewer") {
    exitCompareViewer();
  } else if (state.view === "word-viewer") {
    exitWordViewer();
  } else if (state.view === "eml-editor") {
    exitEmlEditor();
  } else if (state.view === "pdf-viewer") {
    exitPdfViewer();
  } else if (state.view === "main" && homeEditMode) {
    cancelHomeReorder();
  } else if (state.view === "form" || state.view === "result") {
    returnTo();
  } else if (state.view === "category") {
    if (visibleDepth(state.trail) <= 1) {
      renderMain();
    } else {
      openTrail(state.trail.slice(0, -1));
    }
  } else if (state.view === "settings-hub") {
    renderMain();
  } else if (state.view === "settings") {
    if (warnUnsavedSettings()) return;
    openSettingsHub();
  } else if (state.view === "about") {
    openSettingsHub();
  } else if (state.view === "history") {
    renderMain();
  } else if (state.view === "pipeline-hub") {
    renderMain();
  } else if (state.view === "pipeline-list") {
    if (pendingDeletePipeline) {
      closePipelineDeleteConfirm();
      return;
    }
    openPipelineHub();
  } else if (state.view === "pipeline-use") {
    if (pipelineUseState.record?.quick) {
      openPipeline(null, pipelineUseState.record.returnView || "hub", { keepDraft: true });
    } else {
      openPipelineList();
    }
  } else if (state.view === "pipeline") {
    if (pendingDeletePipeline) {
      closePipelineDeleteConfirm();
      return;
    }
    if (isPipelineUnsavedConfirmOpen()) {
      closePipelineUnsavedConfirm();
      return;
    }
    exitPipeline();
  }
}

// ----- operations: file picker, form, progress and result -----

const VIEWER_FILE_EXTS = [
  ".pdf", ".docx", ".pptx", ".xlsx", ".xlsm",
  ".md", ".markdown", ".html", ".htm", ".eml",
  ".txt", ".csv", ".tsv", ".json", ".jsonl",
  ".log", ".xml", ".yaml", ".yml", ".ini", ".cfg", ".conf", ".toml",
];

const PIPELINE_DEFAULT_EXTS = [
  ".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls",
  ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp",
  ".md", ".txt", ".html", ".eml",
];

function pickerFileVisual(ext) {
  const e = String(ext || "").toLowerCase();
  if (e === ".pdf") return { icon: "file-pdf", color: COLORS.pdf };
  if (e === ".doc" || e === ".docx") return { icon: "file-word", color: COLORS.word };
  if (e === ".ppt" || e === ".pptx") return { icon: "file-powerpoint", color: COLORS.powerpoint };
  if (e === ".xls" || e === ".xlsx" || e === ".xlsm") return { icon: "file-excel", color: COLORS.excel };
  if ([".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico"].includes(e)) {
    return { icon: "file-image", color: COLORS.image };
  }
  if ([".csv", ".tsv"].includes(e)) return { icon: "table", color: COLORS.data };
  if ([".json", ".jsonl", ".xml", ".rdf", ".yaml", ".yml"].includes(e)) {
    return { icon: "file-code", color: COLORS.data };
  }
  if ([".html", ".htm"].includes(e)) return { icon: "code", color: COLORS.html };
  if (e === ".eml") return { icon: "envelope", color: COLORS.email };
  if ([".md", ".markdown"].includes(e)) return { icon: "hashtag", color: COLORS.text };
  if ([".txt", ".bib", ".ris", ".nbib", ".enw", ".log", ".rst", ".tex"].includes(e)) {
    return { icon: "file-lines", color: COLORS.text };
  }
  return { icon: "file", color: COLORS.multi };
}

function renderPickerSelectedTray() {
  if (!filePickerState) return;
  const sel = filePickerState.selected;
  const bar = $("picker-selected-bar");
  const chips = $("picker-selected-chips");
  chips.replaceChildren();
  bar.classList.toggle("hidden", !sel.length);
  for (let i = 0; i < sel.length; i++) {
    const fullPath = sel[i];
    const parts = splitFilePathParts(fullPath);
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "picker-selected-chip";
    chip.title = fullPath;
    const label = document.createElement("span");
    label.textContent = parts.name;
    const x = document.createElement("span");
    x.textContent = "×";
    chip.append(label, x);
    chip.addEventListener("click", () => {
      filePickerState.selected.splice(i, 1);
      filePickerState.selectedSet.delete(fullPath);
      renderPickerSelectedTray();
      renderPickerRows();
    });
    chips.append(chip);
  }
  const count = sel.length;
  const isSingle = Boolean(filePickerState.singleSelect);
  const confirmBtn = $("picker-confirm");
  confirmBtn.disabled = count === 0;
  confirmBtn.textContent = (!isSingle && count > 0) ? `Selecionar (${count})` : "Selecionar";
  const summary = $("picker-summary");
  if (count === 0) {
    summary.textContent = isSingle
      ? "Selecione 1 arquivo"
      : "Marque os arquivos desejados em quantas pastas precisar";
  } else if (count === 1) {
    summary.textContent = "1 arquivo selecionado";
  } else {
    summary.textContent = `${count} arquivos selecionados`;
  }
}

function renderPickerBreadcrumbs(crumbs) {
  const box = $("picker-breadcrumbs");
  box.replaceChildren();
  (crumbs || []).forEach((crumb, idx) => {
    if (idx > 0) {
      const sep = document.createElement("span");
      sep.className = "picker-crumb-sep";
      sep.textContent = "›";
      box.append(sep);
    }
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "picker-crumb";
    btn.textContent = crumb.label;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      loadPickerDir(crumb.path, true);
    });
    box.append(btn);
  });
  box.scrollLeft = box.scrollWidth;
}

function renderPickerPlaces() {
  if (!filePickerState) return;
  const box = $("picker-places");
  box.replaceChildren();
  const curNorm = (filePickerState.current || "").replace(/[\\/]+$/, "").toLowerCase();
  for (const place of filePickerState.places) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "picker-place-btn";
    const pNorm = (place.path || "").replace(/[\\/]+$/, "").toLowerCase();
    btn.classList.toggle("active", Boolean(curNorm && pNorm === curNorm));
    btn.title = place.path;
    const icon = document.createElement("span");
    icon.className = "fa";
    setIcon(icon, place.icon || "folder");
    const label = document.createElement("span");
    label.textContent = place.label;
    btn.append(icon, label);
    btn.addEventListener("click", () => loadPickerDir(place.path, true));
    box.append(btn);
  }
}

function renderPickerTypesPopover() {
  if (!filePickerState) return;
  const grid = $("picker-types-grid");
  grid.replaceChildren();
  const activeIds = filePickerState.activeTypeIds;
  const types = filePickerState.fileTypes || [];

  for (const t of types) {
    const active = activeIds.has(t.id);
    const label = document.createElement("label");
    label.className = "picker-type-item";
    label.classList.toggle("active", active);
    label.title = `${t.label} (${t.exts.join(", ")})`;

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = active;
    cb.setAttribute("aria-label", t.label);
    cb.addEventListener("change", () => {
      if (cb.checked) activeIds.add(t.id);
      else activeIds.delete(t.id);
      filePickerState.usingDefaultFilter = false;
      renderPickerTypesPopover();
      loadPickerDir(filePickerState.current, false);
    });

    const icon = document.createElement("span");
    icon.className = "fa";
    icon.style.color = t.color;
    setIcon(icon, t.icon);

    label.append(cb, icon);
    grid.append(label);
  }

  const badge = $("picker-types-badge");
  if (filePickerState.usingDefaultFilter) {
    badge.textContent = "";
  } else if (activeIds.size === types.length) {
    badge.textContent = "Todos";
  } else {
    badge.textContent = String(activeIds.size);
  }
}

function activePickerCustomExts() {
  if (!filePickerState) return null;
  if (filePickerState.usingDefaultFilter) {
    return filePickerState.initialCustomExts ? [...filePickerState.initialCustomExts] : null;
  }
  const exts = [];
  for (const t of filePickerState.fileTypes || []) {
    if (filePickerState.activeTypeIds.has(t.id)) {
      for (const e of t.exts) exts.push(e);
    }
  }
  return exts;
}

function togglePickerFileSelection(filePath, nextChecked) {
  if (!filePickerState || !filePath) return;
  if (nextChecked) {
    if (filePickerState.singleSelect) {
      filePickerState.selected = [filePath];
      filePickerState.selectedSet = new Set([filePath]);
    } else if (!filePickerState.selectedSet.has(filePath)) {
      filePickerState.selectedSet.add(filePath);
      filePickerState.selected.push(filePath);
    }
  } else {
    filePickerState.selectedSet.delete(filePath);
    filePickerState.selected = filePickerState.selected.filter((p) => p !== filePath);
  }
  renderPickerSelectedTray();
  renderPickerRows();
  syncPickerPreviewToggleBtn();
}

const PICKER_COL_DEFAULTS = {
  type: { visible: true, width: 58 },
  size: { visible: true, width: 78 },
  created: { visible: true, width: 118 },
};
let pickerCols = {
  type: { ...PICKER_COL_DEFAULTS.type },
  size: { ...PICKER_COL_DEFAULTS.size },
  created: { ...PICKER_COL_DEFAULTS.created },
};

function applyPickerColumnLayout() {
  const main = $("picker-main");
  if (!main) return;
  const parts = ["62px", "minmax(110px, 1fr)"];
  const classMap = { type: "hide-col-type", size: "hide-col-size", created: "hide-col-date" };
  for (const key of ["type", "size", "created"]) {
    const col = pickerCols[key];
    main.classList.toggle(classMap[key], !col.visible);
    if (col.visible) parts.push(`${Math.round(col.width)}px`);
  }
  main.style.setProperty("--picker-grid-cols", parts.join(" "));
  for (const cb of document.querySelectorAll("#picker-col-menu [data-col-toggle]")) {
    const key = cb.dataset.colToggle;
    if (pickerCols[key]) cb.checked = Boolean(pickerCols[key].visible);
  }
}

function closePickerColMenu() {
  const menu = $("picker-col-menu");
  if (menu) menu.classList.add("hidden");
}

function openPickerColMenu(x, y) {
  const menu = $("picker-col-menu");
  if (!menu) return;
  applyPickerColumnLayout();
  menu.classList.remove("hidden");
  const maxX = Math.max(8, window.innerWidth - 168);
  const maxY = Math.max(8, window.innerHeight - 160);
  menu.style.left = `${Math.min(Math.max(8, x), maxX)}px`;
  menu.style.top = `${Math.min(Math.max(8, y), maxY)}px`;
}

function syncPickerSortHeaders() {
  if (!filePickerState) return;
  for (const btn of document.querySelectorAll(".picker-sort-btn")) {
    const active = btn.dataset.sort === filePickerState.sortKey;
    btn.classList.toggle("active", active);
    const ind = btn.querySelector(".sort-ind");
    if (ind) {
      ind.textContent = active ? (filePickerState.sortDir === "asc" ? "▲" : "▼") : "";
    }
  }
}

function closePickerPreview() {
  if (filePickerState) {
    filePickerState.previewPath = "";
    filePickerState.previewToken += 1;
  }
  const body = $("picker-body");
  if (body) body.classList.remove("preview-open");
  for (const row of document.querySelectorAll("#picker-list .picker-row.previewing")) {
    row.classList.remove("previewing");
  }
}

function syncPickerPreviewToggleBtn() {
  if (!filePickerState || !filePickerState.previewPath) return;
  const btn = $("picker-preview-toggle");
  const isChecked = filePickerState.selectedSet.has(filePickerState.previewPath);
  btn.textContent = isChecked ? "Desmarcar" : "Marcar";
  btn.className = isChecked ? "btn ghost btn-sm" : "btn primary btn-sm";
}

async function openPickerPreview(file) {
  if (!filePickerState || !file) return;
  filePickerState.previewPath = file.path;
  const token = ++filePickerState.previewToken;

  $("picker-body").classList.add("preview-open");
  const vis = pickerFileVisual(file.ext);
  setIcon($("picker-preview-icon"), vis.icon);
  $("picker-preview-icon").style.color = vis.color;
  $("picker-preview-title").textContent = file.name;
  $("picker-preview-title").title = file.path;
  $("picker-preview-meta").textContent = `${file.size || "—"} • ${file.created || ""}`;
  $("picker-preview-meta").title = file.path;
  syncPickerPreviewToggleBtn();

  for (const row of document.querySelectorAll("#picker-list .picker-row")) {
    row.classList.toggle("previewing", row.dataset.path === file.path);
  }

  const body = $("picker-preview-body");
  body.innerHTML = '<div class="picker-preview-msg">Carregando pré-visualização…</div>';
  try {
    const res = await api.preview_picker_file(file.path);
    if (!filePickerState || filePickerState.previewToken !== token) return;
    body.replaceChildren();
    if (res.kind === "image" && res.src) {
      const img = document.createElement("img");
      img.src = res.src;
      img.alt = file.name;
      body.append(img);
    } else if (res.kind === "html" && typeof res.html === "string") {
      const frame = document.createElement("iframe");
      frame.setAttribute("sandbox", "");
      frame.title = file.name;
      if (res.white_bg) frame.classList.add("white-bg");
      frame.srcdoc = injectViewerTextScale(res.html);
      body.append(frame);
    } else {
      const msg = document.createElement("div");
      msg.className = "picker-preview-msg";
      msg.textContent = res.message || "Sem pré-visualização disponível.";
      body.append(msg);
    }
    const extra = res.meta ? ` • ${res.meta}` : "";
    $("picker-preview-meta").textContent = `${res.size || file.size || "—"}${extra} • ${res.created || file.created || ""}`;
  } catch (err) {
    if (!filePickerState || filePickerState.previewToken !== token) return;
    body.innerHTML = "";
    const msg = document.createElement("div");
    msg.className = "picker-preview-msg";
    msg.textContent = err.message || String(err);
    body.append(msg);
  }
}

function sortedPickerFiles(files) {
  const key = filePickerState?.sortKey || "name";
  const dir = filePickerState?.sortDir === "desc" ? -1 : 1;
  return [...files].sort((a, b) => {
    let cmp = 0;
    if (key === "size") {
      cmp = (a.size_bytes || 0) - (b.size_bytes || 0);
    } else if (key === "created") {
      cmp = (a.created_ts || 0) - (b.created_ts || 0);
    } else if (key === "type") {
      cmp = String(a.ext || "").localeCompare(String(b.ext || ""), undefined, { sensitivity: "base" });
    }
    if (cmp === 0) {
      cmp = String(a.name || "").localeCompare(String(b.name || ""), undefined, { sensitivity: "base" });
    }
    return cmp * dir;
  });
}

function renderPickerRows() {
  if (!filePickerState) return;
  const list = $("picker-list");
  list.replaceChildren();
  const q = ($("picker-search").value || "").trim().toLowerCase();
  const folderDir = filePickerState.sortKey === "name" && filePickerState.sortDir === "desc" ? -1 : 1;
  const folders = (filePickerState.listing?.folders || [])
    .filter((f) => !q || f.name.toLowerCase().includes(q))
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }) * folderDir);
  const rawFiles = (filePickerState.listing?.files || []).filter(
    (f) => !q || f.name.toLowerCase().includes(q),
  );
  const files = sortedPickerFiles(rawFiles);
  syncPickerSortHeaders();

  // Sync master checkbox
  const checkAll = $("picker-check-all");
  const isSingle = Boolean(filePickerState.singleSelect);
  const checkAllWrap = checkAll.parentElement;
  if (checkAllWrap) {
    checkAllWrap.style.visibility = isSingle ? "hidden" : "";
  }
  const visibleSelected = files.filter((f) => filePickerState.selectedSet.has(f.path)).length;
  checkAll.disabled = isSingle || files.length === 0;
  checkAll.checked = !isSingle && files.length > 0 && visibleSelected === files.length;
  checkAll.indeterminate = !isSingle && visibleSelected > 0 && visibleSelected < files.length;

  if (!folders.length && !files.length) {
    const empty = document.createElement("div");
    empty.className = "picker-empty";
    empty.textContent = q
      ? "Nenhum item corresponde à busca nesta pasta."
      : "Nenhuma pasta ou arquivo compatível aqui.";
    list.append(empty);
    return;
  }

  for (const folder of folders) {
    const row = document.createElement("div");
    row.className = "picker-row";
    row.title = folder.path;

    const blankCheck = document.createElement("span");
    blankCheck.className = "picker-col-check";

    const nameCell = document.createElement("div");
    nameCell.className = "picker-name-cell";
    const icon = document.createElement("span");
    icon.className = "fa picker-item-icon";
    icon.style.color = "#FBBF24";
    setIcon(icon, "folder");
    const nameText = document.createElement("span");
    nameText.className = "picker-name-text";
    nameText.textContent = folder.name;
    nameCell.append(icon, nameText);

    const typeCell = document.createElement("span");
    typeCell.className = "picker-col-type";
    typeCell.textContent = "PASTA";
    const sizeCell = document.createElement("span");
    sizeCell.className = "picker-col-size";
    sizeCell.textContent = "";
    const dateCell = document.createElement("span");
    dateCell.className = "picker-col-date";
    dateCell.textContent = folder.created || "";

    row.append(blankCheck, nameCell, typeCell, sizeCell, dateCell);
    row.addEventListener("click", () => loadPickerDir(folder.path, true));
    list.append(row);
  }

  for (const file of files) {
    const isChecked = filePickerState.selectedSet.has(file.path);
    const isPreviewing = filePickerState.previewPath === file.path;
    const row = document.createElement("div");
    row.className = "picker-row";
    row.classList.toggle("selected", isChecked);
    row.classList.toggle("previewing", isPreviewing);
    row.dataset.path = file.path;
    row.title = file.path;

    const checkWrap = document.createElement("span");
    checkWrap.className = "picker-col-check";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = isChecked;
    cb.setAttribute("aria-label", file.name);
    checkWrap.append(cb);

    const toggleFile = (nextChecked) => togglePickerFileSelection(file.path, nextChecked);

    checkWrap.addEventListener("click", (e) => e.stopPropagation());
    cb.addEventListener("click", (e) => e.stopPropagation());
    cb.addEventListener("change", () => toggleFile(cb.checked));

    const nameCell = document.createElement("div");
    nameCell.className = "picker-name-cell";
    const vis = pickerFileVisual(file.ext);
    const icon = document.createElement("span");
    icon.className = "fa picker-item-icon";
    icon.style.color = vis.color;
    setIcon(icon, vis.icon);
    const nameText = document.createElement("span");
    nameText.className = "picker-name-text";
    nameText.textContent = file.name;
    nameCell.append(icon, nameText);

    const typeCell = document.createElement("span");
    typeCell.className = "picker-col-type";
    typeCell.textContent = (file.ext || "").replace(".", "") || "—";
    const sizeCell = document.createElement("span");
    sizeCell.className = "picker-col-size";
    sizeCell.textContent = file.size || "";
    const dateCell = document.createElement("span");
    dateCell.className = "picker-col-date";
    dateCell.textContent = file.created || file.modified || "";

    row.append(checkWrap, nameCell, typeCell, sizeCell, dateCell);
    row.draggable = true;
    row.addEventListener("dragstart", (e) => {
      const pathsToDrag = (
        !filePickerState.singleSelect
        && filePickerState.selectedSet.has(file.path)
        && filePickerState.selected.length > 1
      )
        ? [...filePickerState.selected]
        : [file.path];
      e.dataTransfer.setData("application/x-easyfiles-path", JSON.stringify(pathsToDrag));
      e.dataTransfer.setData("text/plain", file.path);
      e.dataTransfer.effectAllowed = "copy";

      const ghost = document.createElement("div");
      ghost.className = "picker-drag-ghost";
      ghost.style.setProperty("--c", vis.color);
      const gIcon = document.createElement("span");
      gIcon.className = "fa";
      setIcon(gIcon, vis.icon);
      const gLabel = document.createElement("span");
      gLabel.className = "picker-drag-ghost-label";
      gLabel.textContent = pathsToDrag.length > 1 ? `${pathsToDrag.length} arquivos` : file.name;
      ghost.append(gIcon, gLabel);
      document.body.append(ghost);
      e.dataTransfer.setDragImage?.(ghost, 20, 18);
      setTimeout(() => ghost.remove(), 0);

      row.classList.add("dragging");
    });
    row.addEventListener("dragend", () => {
      row.classList.remove("dragging");
    });
    // Single-click selects the file and opens/updates the right-hand preview drawer.
    row.addEventListener("click", () => {
      const nextChecked = filePickerState.singleSelect
        ? true
        : !filePickerState.selectedSet.has(file.path);
      filePickerState.previewPath = file.path;
      togglePickerFileSelection(file.path, nextChecked);
      openPickerPreview(file);
    });
    list.append(row);
  }
}

async function loadPickerDir(targetPath, pushHistory = false) {
  if (!filePickerState) return;
  const errEl = $("picker-error");
  errEl.classList.add("hidden");
  errEl.textContent = "";
  try {
    const customExts = activePickerCustomExts();
    const data = await api.list_picker_dir(
      targetPath || "",
      filePickerState.op.id,
      false,
      customExts,
    );
    if (pushHistory && filePickerState.current && filePickerState.current !== data.current) {
      filePickerState.history.push(filePickerState.current);
    }
    filePickerState.current = data.current;
    filePickerState.parent = data.parent || "";
    filePickerState.listing = data;
    if (filePickerState.usingDefaultFilter && !filePickerState.initialCustomExts && Array.isArray(data.allowed_exts)) {
      const allowed = new Set(data.allowed_exts.map((e) => e.toLowerCase()));
      filePickerState.defaultTypeIds = new Set(
        (filePickerState.fileTypes || [])
          .filter((t) => t.exts.some((e) => allowed.has(e.toLowerCase())))
          .map((t) => t.id),
      );
      if (!filePickerState.defaultTypeIds.size) {
        filePickerState.defaultTypeIds = new Set((filePickerState.fileTypes || []).map((t) => t.id));
      }
      filePickerState.activeTypeIds = new Set(filePickerState.defaultTypeIds);
      renderPickerTypesPopover();
    }
    $("picker-back").disabled = filePickerState.history.length === 0;
    $("picker-up").disabled = !filePickerState.parent;
    $("picker-path-input").value = data.current;
    $("picker-path-input").classList.add("hidden");
    $("picker-breadcrumbs").classList.remove("hidden");
    renderPickerBreadcrumbs(data.breadcrumbs);
    renderPickerPlaces();
    renderPickerRows();
    $("picker-list").scrollTop = 0;
  } catch (err) {
    errEl.textContent = err.message || String(err);
    errEl.classList.remove("hidden");
  }
}

async function openFilePicker(
  op,
  {
    initialPaths = [],
    initialDir = "",
    autoPreview = false,
    onConfirm,
    onCancel,
    singleSelect = false,
    customExts = null,
    title = null,
    color = null,
    depth = null,
  } = {},
) {
  // Always keep the small corner window visible by opening the standalone picker window when supported.
  if (api && typeof api.open_picker_window === "function") {
    const requestId = `picker-${externalPickerSeq++}`;
    externalPickerPending = { requestId, onConfirm, onCancel };
    const opened = await api.open_picker_window({
      request_id: requestId,
      op_id: op.id || "",
      title: title || op.label || "Selecionar arquivos",
      color: color || op.color || "multi",
      single_select: Boolean(singleSelect),
      initial_paths: Array.isArray(initialPaths) ? [...initialPaths] : [],
      initial_dir: String(initialDir || ""),
      auto_preview: Boolean(autoPreview),
      custom_exts: Array.isArray(customExts) ? customExts.map((e) => String(e).toLowerCase()).filter(Boolean) : null,
    });
    if (opened) return;
    externalPickerPending = null;
  }

  const [places, fileTypes] = await Promise.all([
    api.get_picker_places(),
    api.get_picker_file_types(),
  ]);
  const isSingle = Boolean(singleSelect);
  const deduped = [];
  const seen = new Set();
  for (const p of initialPaths || []) {
    if (p && !seen.has(p)) {
      deduped.push(p);
      seen.add(p);
      if (isSingle) break;
    }
  }
  const normalizedCustomExts = Array.isArray(customExts)
    ? customExts.map((e) => String(e).toLowerCase()).filter(Boolean)
    : null;
  let initialTypeIds = new Set((fileTypes || []).map((t) => t.id));
  if (normalizedCustomExts && normalizedCustomExts.length) {
    const allowed = new Set(normalizedCustomExts);
    const matched = (fileTypes || [])
      .filter((t) => t.exts.some((e) => allowed.has(e.toLowerCase())))
      .map((t) => t.id);
    if (matched.length) initialTypeIds = new Set(matched);
  }
  filePickerState = {
    op,
    places: places || [],
    fileTypes: fileTypes || [],
    singleSelect: isSingle,
    initialCustomExts: normalizedCustomExts,
    defaultTypeIds: new Set(initialTypeIds),
    activeTypeIds: new Set(initialTypeIds),
    usingDefaultFilter: true,
    sortKey: "name",
    sortDir: "asc",
    current: "",
    parent: "",
    history: [],
    listing: null,
    selected: deduped,
    selectedSet: seen,
    previewPath: "",
    previewToken: 0,
    onConfirm,
    onCancel,
  };
  setIcon($("picker-back"), "arrow-left");
  setIcon($("picker-up"), "arrow-up");
  setIcon($("picker-types-icon"), "filter");
  $("picker-types-popover").classList.add("hidden");
  $("picker-types-btn").classList.remove("open");
  $("picker-types-btn").setAttribute("aria-expanded", "false");
  $("picker-search").value = "";
  closePickerPreview();
  closePickerColMenu();
  applyPickerColumnLayout();
  renderPickerTypesPopover();
  renderPickerSelectedTray();
  card.classList.add("viewer-mode");
  await api.fit_viewer(960);
  setHeader(title || op.label, color || op.color, { back: true, depth: depth ?? operationDepth() });
  showView("file-picker");
  // Start in explicit initialDir (e.g. processed folder), else folder of first selected file, else Downloads
  let startDir = String(initialDir || "").trim();
  if (!startDir && deduped.length) {
    const sep = Math.max(deduped[0].lastIndexOf("\\"), deduped[0].lastIndexOf("/"));
    if (sep > 0) startDir = deduped[0].slice(0, sep);
  }
  await loadPickerDir(startDir, false);
  if (autoPreview && deduped.length === 1) {
    const targetPath = deduped[0];
    const match = (filePickerState?.listing?.files || []).find((f) => f.path === targetPath);
    openPickerPreview(match || {
      path: targetPath,
      name: splitName(targetPath),
      ext: fileExtLower(targetPath),
      size: "",
      created: "",
    });
  }
}

async function pickSinglePngWithAppPicker({ label, color, depth, onRestore, onPicked }) {
  await openFilePicker(
    { id: "__png__", label: label || "Escolher PNG", color: color || "multi" },
    {
      singleSelect: true,
      customExts: [".png"],
      title: label || "Escolher PNG",
      color: color || "multi",
      depth,
      onConfirm: async (paths) => {
        const picked = paths.length ? await api.load_png_image(paths[0]) : null;
        await onRestore();
        if (picked && picked.path && onPicked) {
          await onPicked(picked);
        }
      },
      onCancel: async () => {
        if (state.view === "file-picker") await onRestore();
      },
    },
  );
}

async function confirmFilePicker() {
  if (!filePickerState) return;
  const cb = filePickerState.onConfirm;
  let paths = filePickerState.singleSelect
    ? filePickerState.selected.slice(0, 1)
    : [...filePickerState.selected];
  if (!paths.length) return;
  if (api.authorize_paths) {
    paths = await api.authorize_paths(paths);
  }
  filePickerState = null;
  if (cb) await cb(paths);
}

async function cancelFilePicker() {
  if (!filePickerState) return;
  const cb = filePickerState.onCancel;
  filePickerState = null;
  card.classList.remove("viewer-mode");
  if (cb) await cb();
}

async function beginOperation(op, trail = []) {
  state.resultReturnView = null;
  state.op = op;
  state.trail = trail;
  await openFilePicker(op, {
    initialPaths: [],
    onConfirm: async (paths) => {
      if (!paths.length) {
        card.classList.remove("viewer-mode");
        returnTo();
        return;
      }
      card.classList.remove("viewer-mode");
      state.fileItems = paths.map((p) => ({ path: p, checked: true }));
      syncCheckedPaths();
      const fields = await api.form(op.id, state.paths);
      renderForm(op, state.paths, fields);
      setHeader(op.label, op.color, { back: true, depth: operationDepth() });
      showView("form");
      fit();
    },
    onCancel: () => {
      if (state.view === "file-picker") returnTo();
    },
  });
}

function syncCheckedPaths() {
  state.paths = (state.fileItems || []).filter((item) => item.checked).map((item) => item.path);
}

function splitFilePathParts(fullPath) {
  const s = String(fullPath || "");
  const sep = Math.max(s.lastIndexOf("\\"), s.lastIndexOf("/"));
  if (sep < 0) return { name: s, dir: "" };
  const name = s.slice(sep + 1);
  const rawDir = s.slice(0, sep);
  const dirParts = rawDir.split(/[\\/]+/).filter(Boolean);
  const shortDir = dirParts.length > 2 ? `…\\${dirParts.slice(-2).join("\\")}` : rawDir;
  return { name, dir: shortDir };
}

function ensureSingleFileForManualViewer() {
  syncCheckedPaths();
  if (!state.paths.length) {
    $("error").textContent = "Marque ao menos um arquivo.";
    return false;
  }
  if (state.paths.length > 1) {
    $("error").textContent = "No modo Manual, marque apenas 1 arquivo por vez.";
    return false;
  }
  return true;
}

function updateOutputFieldBatchLabel(box, op) {
  const checkedCount = state.paths.length;
  const isBatch = Boolean(op && op.batch_capable && checkedCount > 1);
  const nameCtrl = box.querySelector('[data-key="name"], [data-key="folder"]');
  if (!nameCtrl) return;
  const fieldWrap = nameCtrl.closest(".field");
  if (!fieldWrap) return;
  const labelSpan = fieldWrap.querySelector(".field-label span");
  if (!labelSpan) return;
  if (!labelSpan.dataset.singleLabel) {
    labelSpan.dataset.singleLabel = labelSpan.textContent;
  }
  labelSpan.textContent = isBatch
    ? "Nome da pasta do lote em Downloads"
    : labelSpan.dataset.singleLabel;
}

function buildFileManager(op, formBox) {
  const wrap = document.createElement("div");
  wrap.className = "file-manager";
  let dragIdx = null;

  const head = document.createElement("div");
  head.className = "file-manager-head";
  const summary = document.createElement("span");
  summary.className = "file-manager-summary";

  const actions = document.createElement("div");
  actions.className = "file-manager-actions";

  const addBtn = document.createElement("button");
  addBtn.type = "button";
  addBtn.className = "file-manager-add";
  addBtn.textContent = "+ Adicionar";
  addBtn.title = "Abrir explorador para adicionar ou desmarcar arquivos";

  actions.append(addBtn);
  head.append(summary, actions);

  const list = document.createElement("div");
  list.className = "file-manager-list";

  const note = document.createElement("div");
  note.className = "file-manager-note hidden";

  const refreshMeta = () => {
    syncCheckedPaths();
    const count = state.paths.length;
    if (count === 0) {
      summary.textContent = "Nenhum arquivo";
    } else if (count === 1) {
      summary.textContent = "1 arquivo selecionado";
    } else {
      summary.textContent = `${count} arquivos selecionados`;
    }

    if (op.pair_only && count !== 2) {
      note.textContent = "Adicione exatamente 2 arquivos para comparar (use + Adicionar para buscar em outra pasta).";
      note.classList.remove("hidden");
      note.classList.add("warn");
    } else if (op.batch_capable && count > 1) {
      note.textContent = `Modo lote: os ${count} arquivos serão salvos em uma pasta em Downloads.`;
      note.classList.remove("hidden", "warn");
    } else if (op.reorderable && count > 1) {
      note.textContent = "Arraste os itens ou use ↑/↓ para definir a ordem final.";
      note.classList.remove("hidden", "warn");
    } else {
      note.classList.add("hidden");
      note.classList.remove("warn");
    }
    updateOutputFieldBatchLabel(formBox, op);
  };

  const renderRows = () => {
    list.replaceChildren();
    const canReorder = Boolean(op.reorderable && state.fileItems.length > 1);
    state.fileItems.forEach((item, idx) => {
      const row = document.createElement("div");
      row.className = "file-manager-row";
      row.classList.toggle("reorderable", canReorder);
      row.dataset.index = String(idx);
      row.title = item.path;

      const info = document.createElement("div");
      info.className = "file-manager-info";
      const parts = splitFilePathParts(item.path);
      const nameEl = document.createElement("span");
      nameEl.className = "file-manager-name";
      nameEl.textContent = parts.name;
      const dirEl = document.createElement("span");
      dirEl.className = "file-manager-dir";
      dirEl.textContent = parts.dir;
      info.append(nameEl, dirEl);

      const btns = document.createElement("div");
      btns.className = "file-manager-row-btns";

      if (op.reorderable) {
        const upBtn = document.createElement("button");
        upBtn.type = "button";
        upBtn.className = "file-manager-mini-btn fa file-manager-arrow-btn";
        setIcon(upBtn, "caret-up");
        upBtn.title = "Mover para cima";
        upBtn.setAttribute("aria-label", "Mover para cima");
        upBtn.disabled = idx === 0;
        upBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          if (idx <= 0) return;
          const [moved] = state.fileItems.splice(idx, 1);
          state.fileItems.splice(idx - 1, 0, moved);
          renderRows();
          refreshMeta();
        });

        const downBtn = document.createElement("button");
        downBtn.type = "button";
        downBtn.className = "file-manager-mini-btn fa file-manager-arrow-btn";
        setIcon(downBtn, "caret-down");
        downBtn.title = "Mover para baixo";
        downBtn.setAttribute("aria-label", "Mover para baixo");
        downBtn.disabled = idx === state.fileItems.length - 1;
        downBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          if (idx >= state.fileItems.length - 1) return;
          const [moved] = state.fileItems.splice(idx, 1);
          state.fileItems.splice(idx + 1, 0, moved);
          renderRows();
          refreshMeta();
        });
        btns.append(upBtn, downBtn);
      }

      const rmBtn = document.createElement("button");
      rmBtn.type = "button";
      rmBtn.className = "file-manager-mini-btn remove";
      rmBtn.textContent = "×";
      rmBtn.title = "Remover da lista";
      rmBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        state.fileItems.splice(idx, 1);
        renderRows();
        refreshMeta();
        if (externalPickerPending) {
          api.sync_picker_selection?.(state.fileItems.map((i) => i.path));
        }
        fit();
      });
      btns.append(rmBtn);

      if (canReorder) {
        row.draggable = true;
        row.addEventListener("dragstart", (e) => {
          dragIdx = idx;
          row.classList.add("dragging");
          if (e.dataTransfer) {
            e.dataTransfer.effectAllowed = "move";
            e.dataTransfer.setData("text/plain", String(idx));
          }
        });
        row.addEventListener("dragend", () => {
          dragIdx = null;
          row.classList.remove("dragging");
          for (const el of list.querySelectorAll(".drop-before,.drop-after")) {
            el.classList.remove("drop-before", "drop-after");
          }
        });
        row.addEventListener("dragover", (e) => {
          if (dragIdx === null || dragIdx === idx) return;
          e.preventDefault();
          const rect = row.getBoundingClientRect();
          const after = e.clientY > rect.top + rect.height / 2;
          row.classList.toggle("drop-before", !after);
          row.classList.toggle("drop-after", after);
        });
        row.addEventListener("dragleave", () => {
          row.classList.remove("drop-before", "drop-after");
        });
        row.addEventListener("drop", (e) => {
          if (dragIdx === null || dragIdx === idx) return;
          e.preventDefault();
          const rect = row.getBoundingClientRect();
          const after = e.clientY > rect.top + rect.height / 2;
          const [moved] = state.fileItems.splice(dragIdx, 1);
          let target = idx + (after ? 1 : 0);
          if (dragIdx < target) target -= 1;
          state.fileItems.splice(Math.max(0, Math.min(state.fileItems.length, target)), 0, moved);
          dragIdx = null;
          renderRows();
          refreshMeta();
        });
      }

      row.append(info, btns);
      list.append(row);
    });
  };

  addBtn.addEventListener("click", () => {
    openFilePicker(op, {
      initialPaths: state.fileItems.map((i) => i.path),
      onConfirm: (nextPaths) => {
        card.classList.remove("viewer-mode");
        state.fileItems = nextPaths.map((p) => ({ path: p, checked: true }));
        syncCheckedPaths();
        $("error").textContent = "";
        setHeader(op.label, op.color, { back: true, depth: operationDepth() });
        showView("form");
        renderRows();
        refreshMeta();
        fit();
      },
      onCancel: () => {
        card.classList.remove("viewer-mode");
        if (state.view !== "form") {
          setHeader(op.label, op.color, { back: true, depth: operationDepth() });
          showView("form");
          fit();
        }
      },
    });
  });

  state.refreshFormFiles = () => {
    renderRows();
    refreshMeta();
    fit();
  };

  wrap.append(head, list, note);
  renderRows();
  requestAnimationFrame(refreshMeta);
  return wrap;
}

function renderForm(op, paths, fields) {
  const box = $("fields");
  box.innerHTML = "";
  $("error").textContent = "";
  $("form-submit").textContent = "Executar";
  state.refreshFormFiles = null;

  if (!state.fileItems || !state.fileItems.length) {
    state.fileItems = (paths || []).map((p) => ({ path: p, checked: true }));
    syncCheckedPaths();
  }
  box.append(buildFileManager(op, box));

  if (ORGANIZE_VIEWER_OPS[op.id]) {
    renderOrganizeForm(box, fields);
    return;
  }

  if (op.id === "sign") {
    renderSignForm(box, fields);
    return;
  }
  if (op.id === "page_numbers" || op.id === "word_page_numbers") {
    renderPageNumbersForm(box, fields);
    return;
  }
  if (op.id === "watermark") {
    renderWatermarkForm(box, fields);
    return;
  }
  if (op.id === "redact") {
    renderRedactForm(box, fields);
    return;
  }
  if (op.id === "word_redact") {
    renderWordRedactForm(box, fields);
    return;
  }
  if (op.id === "excel_redact") {
    renderExcelRedactForm(box, fields);
    return;
  }
  if (op.id === "crop") {
    renderCropForm(box, fields);
    return;
  }
  if (op.id === "image_crop" || op.id === "image_resize" || op.id === "image_rotate") {
    renderImageToolForm(op, box, fields);
    return;
  }
  if (op.id === "eml_edit") {
    renderEmlEditForm(box, fields);
    return;
  }

  for (const field of fields) {
    box.append(buildFieldElement(field));
  }
}

function buildEntityChecklist(catalogItems, selectedSet, onChange) {
  const quickActions = document.createElement("div");
  quickActions.className = "entity-actions";
  const allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.className = "link-btn";
  allBtn.textContent = "Todos";
  const noneBtn = document.createElement("button");
  noneBtn.type = "button";
  noneBtn.className = "link-btn";
  noneBtn.textContent = "Limpar";
  quickActions.append(allBtn, noneBtn);

  const entityList = document.createElement("div");
  entityList.className = "entity-list";
  const checkboxes = [];
  for (const item of catalogItems) {
    const row = document.createElement("label");
    row.className = "entity-option";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = selectedSet.has(item.key);
    cb.addEventListener("change", () => {
      if (cb.checked) selectedSet.add(item.key);
      else selectedSet.delete(item.key);
      onChange();
    });
    const text = document.createElement("span");
    text.textContent = item.label;
    row.append(cb, text);
    entityList.append(row);
    checkboxes.push({ key: item.key, cb });
  }
  allBtn.addEventListener("click", () => {
    for (const { key, cb } of checkboxes) {
      cb.checked = true;
      selectedSet.add(key);
    }
    onChange();
  });
  noneBtn.addEventListener("click", () => {
    selectedSet.clear();
    for (const { cb } of checkboxes) cb.checked = false;
    onChange();
  });
  return { quickActions, entityList };
}

function buildFieldElement(field) {
  const wrapper = document.createElement("div");
  wrapper.className = "field";

  const labelRow = document.createElement("div");
  labelRow.className = "field-label";
  const text = document.createElement("span");
  text.textContent = field.label;
  labelRow.append(text);
  wrapper.append(labelRow);

  let helpCollapse = null;
  if (field.help) {
    const helpButton = document.createElement("button");
    helpButton.type = "button";
    helpButton.className = "help-btn";
    helpButton.setAttribute("aria-label", "Como preencher");
    helpButton.setAttribute("aria-expanded", "false");
    setIcon(helpButton, "circle-question");
    helpCollapse = document.createElement("div");
    helpCollapse.className = "help-collapse";
    const helpInner = document.createElement("div");
    helpInner.className = "help-collapse-inner";
    const helpBox = document.createElement("div");
    helpBox.className = "help-box";
    helpBox.textContent = field.help;
    helpInner.append(helpBox);
    helpCollapse.append(helpInner);
    helpButton.addEventListener("click", () => {
      const open = helpCollapse.classList.toggle("open");
      helpButton.classList.toggle("active", open);
      helpButton.setAttribute("aria-expanded", String(open));
      fit();
    });
    labelRow.append(helpButton);
    wrapper.append(helpCollapse);
  }

  let control;
  if (field.key === "entities") {
    const defaults = String(field.value || "").split(",").map((s) => s.trim()).filter(Boolean);
    const catalogItems = anonymizeEntities.length
      ? anonymizeEntities
      : defaults.map((key) => ({ key, label: key.toUpperCase() }));
    const selectedSet = new Set(defaults.length ? defaults : catalogItems.map((item) => item.key));
    control = document.createElement("input");
    control.type = "hidden";
    control.dataset.key = field.key;
    control.value = Array.from(selectedSet).join(",");
    const { quickActions, entityList } = buildEntityChecklist(catalogItems, selectedSet, () => {
      control.value = Array.from(selectedSet).join(",");
      control.dispatchEvent(new Event("change", { bubbles: true }));
    });
    labelRow.classList.add("field-label-split");
    labelRow.append(quickActions);
    wrapper.append(control, entityList);
    return wrapper;
  }

  if (field.kind === "choice" && (field.key === "format" || field.key === "aspect_ratio")) {
    control = document.createElement("input");
    control.type = "hidden";
    control.value = field.value;
    control.dataset.key = field.key;
    const chips = document.createElement("div");
    chips.className = "format-chips";
    const buttons = [];
    for (const option of field.options) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "format-chip";
      btn.textContent = field.key === "format" ? option.toUpperCase() : option;
      btn.classList.toggle("active", option === field.value);
      btn.addEventListener("click", () => {
        control.value = option;
        for (const other of buttons) other.classList.toggle("active", other === btn);
        control.dispatchEvent(new Event("change", { bubbles: true }));
      });
      buttons.push(btn);
      chips.append(btn);
    }
    wrapper.append(control, chips);
    return wrapper;
  }
  if (field.kind === "choice") {
    control = document.createElement("select");
    for (const option of field.options) {
      const item = document.createElement("option");
      item.value = option;
      item.textContent = option;
      control.append(item);
    }
    control.value = field.value;
    control.dataset.key = field.key;
    wrapper.append(control);
    enhanceSelect(control);
    return wrapper;
  } else {
    control = document.createElement("input");
    control.type = field.kind === "password" ? "password" : "text";
    control.value = field.value;
    if (field.kind === "pages") control.placeholder = "Ex.: 1-5, 6, 9, f, l, 1-3o";
  }
  control.dataset.key = field.key;
  wrapper.append(control);
  return wrapper;
}

function makeSegmented(labelText, options, current, onChange) {
  const wrapper = document.createElement("div");
  wrapper.className = "field";
  const labelRow = document.createElement("div");
  labelRow.className = "field-label";
  const span = document.createElement("span");
  span.textContent = labelText;
  labelRow.append(span);
  wrapper.append(labelRow);

  const group = document.createElement("div");
  group.className = "segmented";
  const buttons = options.map((opt) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "seg-btn";
    btn.textContent = opt;
    btn.classList.toggle("active", opt === current);
    btn.setAttribute("aria-pressed", String(opt === current));
    btn.addEventListener("click", () => {
      for (const other of buttons) {
        const active = other === btn;
        other.classList.toggle("active", active);
        other.setAttribute("aria-pressed", String(active));
      }
      onChange(opt);
    });
    group.append(btn);
    return btn;
  });
  wrapper.append(group);
  return wrapper;
}

function makeRangeField(labelText, key, min, max, initial, unit, onInput) {
  const wrapper = document.createElement("div");
  wrapper.className = "field";
  const labelRow = document.createElement("div");
  labelRow.className = "field-label field-label-split";
  const label = document.createElement("span");
  label.textContent = labelText;
  const readout = document.createElement("span");
  readout.className = "range-value";
  readout.textContent = `${initial}${unit}`;
  labelRow.append(label, readout);

  const slider = document.createElement("input");
  slider.type = "range";
  slider.className = "size-slider";
  slider.min = String(min);
  slider.max = String(max);
  slider.step = "1";
  slider.value = String(initial);
  if (key) slider.dataset.key = key;
  slider.addEventListener("input", () => {
    readout.textContent = `${slider.value}${unit}`;
    onInput(Number(slider.value));
  });

  wrapper.append(labelRow, slider);
  return { wrapper, slider, readout };
}

function makeMiniPage() {
  const stage = document.createElement("div");
  stage.className = "mini-preview-stage";
  const page = document.createElement("div");
  page.className = "mini-page";
  const lines = document.createElement("div");
  lines.className = "mini-lines";
  for (let i = 0; i < 6; i++) {
    lines.append(document.createElement("span"));
  }
  const overlay = document.createElement("div");
  overlay.className = "mini-overlay";
  page.append(lines, overlay);
  stage.append(page);
  return { stage, page, overlay };
}

function buildPngPicker(labelText, onPick) {
  const pngField = document.createElement("div");
  pngField.className = "field";
  const pngLabelRow = document.createElement("div");
  pngLabelRow.className = "field-label";
  const pngLabel = document.createElement("span");
  pngLabel.textContent = labelText;
  pngLabelRow.append(pngLabel);
  pngField.append(pngLabelRow);

  const pickerRow = document.createElement("div");
  pickerRow.className = "png-picker";
  const pickBtn = document.createElement("button");
  pickBtn.type = "button";
  pickBtn.className = "btn ghost";
  pickBtn.textContent = "Escolher PNG…";
  const pngName = document.createElement("span");
  pngName.className = "png-name";
  pngName.textContent = "Nenhum arquivo";
  const thumbWrap = document.createElement("div");
  thumbWrap.className = "png-thumb-wrap hidden";
  const thumbImg = document.createElement("img");
  thumbImg.alt = "Pré-visualização PNG";
  thumbWrap.append(thumbImg);

  pickBtn.addEventListener("click", async () => {
    const activeOp = state.op;
    const restoreForm = () => {
      card.classList.remove("viewer-mode");
      if (activeOp) {
        setHeader(activeOp.label, activeOp.color, { back: true, depth: operationDepth() });
      }
      showView("form");
      fit();
    };
    await pickSinglePngWithAppPicker({
      label: labelText,
      color: activeOp?.color || "multi",
      depth: operationDepth() + 1,
      onRestore: restoreForm,
      onPicked: (picked) => {
        pngName.textContent = picked.name;
        thumbImg.onload = () => {
          const ratio = thumbImg.naturalHeight > 0 ? thumbImg.naturalWidth / thumbImg.naturalHeight : 2.5;
          onPick(picked, ratio);
          if (state.view === "form") fit();
        };
        thumbImg.src = picked.preview;
        thumbWrap.classList.remove("hidden");
      },
    });
  });
  pickerRow.append(pickBtn, pngName);
  pngField.append(pickerRow, thumbWrap);
  return pngField;
}

function renderPageNumbersForm(box, fields) {
  const map = Object.fromEntries(fields.map((f) => [f.key, f]));
  const posField = buildFieldElement(map.position);
  const fontField = buildFieldElement(map.font);
  const posSelect = posField.querySelector("select");
  const fontSelect = fontField.querySelector("select");
  let currentSize = Number(map.size ? map.size.value : 10) || 10;

  const { stage, overlay } = makeMiniPage();
  const numEl = document.createElement("span");
  numEl.className = "mini-page-num";
  numEl.textContent = "1";
  overlay.append(numEl);

  const updatePreview = () => {
    const pos = posSelect.value;
    const spec = textFonts[fontSelect.value] || { css: "sans-serif", weight: "400" };
    numEl.style.fontFamily = spec.css;
    numEl.style.fontWeight = spec.weight || "400";
    numEl.style.fontSize = `${Math.max(6, Math.round(currentSize * 0.55))}px`;
    numEl.style.top = pos.startsWith("Superior") ? "6px" : "auto";
    numEl.style.bottom = pos.startsWith("Inferior") ? "6px" : "auto";
    if (pos.endsWith("esquerda")) {
      numEl.style.left = "8px";
      numEl.style.right = "auto";
      numEl.style.transform = "none";
    } else if (pos.endsWith("direita")) {
      numEl.style.right = "8px";
      numEl.style.left = "auto";
      numEl.style.transform = "none";
    } else {
      numEl.style.left = "50%";
      numEl.style.right = "auto";
      numEl.style.transform = "translateX(-50%)";
    }
  };

  const sizeRange = makeRangeField("Tamanho da fonte", "size", 8, 24, currentSize, " pt", (val) => {
    currentSize = val;
    updatePreview();
  });
  posSelect.addEventListener("change", updatePreview);
  fontSelect.addEventListener("change", updatePreview);

  box.append(posField, fontField, sizeRange.wrapper, stage);
  if (map.pages) box.append(buildFieldElement(map.pages));
  box.append(buildFieldElement(map.name));
  updatePreview();
}

function renderWatermarkForm(box, fields) {
  const map = Object.fromEntries(fields.map((f) => [f.key, f]));
  watermarkState = {
    source: "Texto",
    text: map.text ? map.text.value : "CONFIDENCIAL",
    font: map.font ? map.font.value : "Arial Negrito",
    pattern: map.pattern ? map.pattern.value : "Diagonal (centro)",
    position: map.position ? map.position.value : "Centro",
    fontSize: Number(map.size ? map.size.value : 36) || 36,
    imageScale: 40,
    opacity: Number(map.opacity ? map.opacity.value : 35) || 35,
    imagePath: "",
    imagePreview: "",
    pages: map.pages ? map.pages.value : "",
    name: map.name ? map.name.value : "",
  };

  const textGroup = document.createElement("div");
  const pngGroup = document.createElement("div");
  const textField = buildFieldElement(map.text);
  const textInput = textField.querySelector("input");
  const fontField = buildFieldElement(map.font);
  const fontSelect = fontField.querySelector("select");
  textGroup.append(textField, fontField);

  const pngField = buildPngPicker("Imagem PNG da marca d'água", (picked) => {
    watermarkState.imagePath = picked.path;
    watermarkState.imagePreview = picked.preview;
    updatePreview();
  });
  pngGroup.append(pngField);

  const patternField = buildFieldElement(map.pattern);
  const patternSelect = patternField.querySelector("select");
  const posField = buildFieldElement(map.position);
  const posSelect = posField.querySelector("select");

  const textSizeRange = makeRangeField("Tamanho do texto", null, 12, 96, watermarkState.fontSize, " pt", (val) => {
    watermarkState.fontSize = val;
    updatePreview();
  });
  const imageSizeRange = makeRangeField("Tamanho da imagem", null, 15, 95, watermarkState.imageScale, "%", (val) => {
    watermarkState.imageScale = val;
    updatePreview();
  });
  const opacityRange = makeRangeField("Opacidade", null, 10, 90, watermarkState.opacity, "%", (val) => {
    watermarkState.opacity = val;
    updatePreview();
  });

  const { stage, overlay } = makeMiniPage();

  const placeInMini = (el, position) => {
    el.style.left = "50%";
    el.style.top = "50%";
    el.style.transform = "translate(-50%, -50%)";
    if (position === "Centro") return;
    el.style.top = position.startsWith("Superior") ? "10px" : "auto";
    el.style.bottom = position.startsWith("Inferior") ? "10px" : "auto";
    if (position.endsWith("esquerda")) {
      el.style.left = "8px";
      el.style.transform = "none";
    } else if (position.endsWith("direita")) {
      el.style.left = "auto";
      el.style.right = "8px";
      el.style.transform = "none";
    } else {
      el.style.left = "50%";
      el.style.transform = "translateX(-50%)";
    }
  };

  const updatePreview = () => {
    const isPng = watermarkState.source === "Imagem PNG";
    const isFixed = watermarkState.pattern === "Posição fixa";
    const isFill = watermarkState.pattern === "Preencher página inteira";
    textGroup.classList.toggle("hidden", isPng);
    pngGroup.classList.toggle("hidden", !isPng);
    posField.classList.toggle("hidden", !isFixed);
    textSizeRange.wrapper.classList.toggle("hidden", isPng || isFill);
    imageSizeRange.wrapper.classList.toggle("hidden", !isPng || isFill);

    overlay.replaceChildren();
    overlay.style.opacity = String(watermarkState.opacity / 100);
    const spec = textFonts[watermarkState.font] || { css: "sans-serif", weight: "700" };
    const text = watermarkState.text.trim() || "MARCA";

    const makeItem = (fontSizePx, imgWidthPx) => {
      if (isPng && watermarkState.imagePreview) {
        const img = document.createElement("img");
        img.className = "mini-wm-img";
        img.src = watermarkState.imagePreview;
        img.style.width = `${imgWidthPx}px`;
        img.style.height = "auto";
        return img;
      }
      const span = document.createElement("span");
      span.textContent = isPng ? "PNG" : text;
      span.style.fontFamily = spec.css;
      span.style.fontWeight = spec.weight || "700";
      span.style.fontSize = `${fontSizePx}px`;
      return span;
    };

    if (watermarkState.pattern === "Grade (repetida)") {
      const grid = document.createElement("div");
      grid.className = "mini-wm-grid";
      const fs = Math.max(5, Math.round(watermarkState.fontSize * 0.14));
      const iw = Math.max(12, Math.round(watermarkState.imageScale * 0.25));
      for (let i = 0; i < 12; i++) {
        const cell = makeItem(fs, iw);
        cell.classList.add("mini-wm-grid-cell");
        grid.append(cell);
      }
      overlay.append(grid);
    } else if (isFill) {
      const item = makeItem(Math.max(11, Math.min(20, Math.round(130 / Math.max(4, text.length)))), 82);
      item.classList.add("mini-wm-item");
      item.style.left = "50%";
      item.style.top = "50%";
      item.style.transform = isPng ? "translate(-50%, -50%)" : "translate(-50%, -50%) rotate(-52deg)";
      if (isPng && watermarkState.imagePreview) {
        item.style.maxWidth = "86px";
        item.style.maxHeight = "120px";
      }
      overlay.append(item);
    } else if (isFixed) {
      const item = makeItem(Math.max(6, Math.round(watermarkState.fontSize * 0.22)), Math.max(14, Math.round(watermarkState.imageScale * 0.72)));
      item.classList.add("mini-wm-item");
      placeInMini(item, watermarkState.position);
      overlay.append(item);
    } else {
      const item = makeItem(Math.max(7, Math.round(watermarkState.fontSize * 0.24)), Math.max(16, Math.round(watermarkState.imageScale * 0.78)));
      item.classList.add("mini-wm-item");
      item.style.left = "50%";
      item.style.top = "50%";
      item.style.transform = "translate(-50%, -50%) rotate(-45deg)";
      overlay.append(item);
    }
  };

  textInput.addEventListener("input", () => {
    watermarkState.text = textInput.value;
    updatePreview();
  });
  fontSelect.addEventListener("change", () => {
    watermarkState.font = fontSelect.value;
    updatePreview();
  });
  patternSelect.addEventListener("change", () => {
    watermarkState.pattern = patternSelect.value;
    updatePreview();
  });
  posSelect.addEventListener("change", () => {
    watermarkState.position = posSelect.value;
    updatePreview();
  });

  const pagesField = buildFieldElement(map.pages);
  pagesField.querySelector("input").addEventListener("input", (e) => {
    watermarkState.pages = e.target.value;
  });
  const nameField = buildFieldElement(map.name);
  nameField.querySelector("input").addEventListener("input", (e) => {
    watermarkState.name = e.target.value;
  });

  box.append(
    makeSegmented("Tipo da marca d'água", ["Texto", "Imagem PNG"], watermarkState.source, (source) => {
      watermarkState.source = source;
      updatePreview();
    }),
    textGroup,
    pngGroup,
    patternField,
    posField,
    textSizeRange.wrapper,
    imageSizeRange.wrapper,
    opacityRange.wrapper,
    stage,
    pagesField,
    nameField,
  );
  updatePreview();
}

function submitWatermarkForm() {
  $("error").textContent = "";
  const isPng = watermarkState.source === "Imagem PNG";
  if (!isPng && !watermarkState.text.trim()) {
    $("error").textContent = "Informe o texto da marca d'água.";
    return;
  }
  if (isPng && !watermarkState.imagePath) {
    $("error").textContent = "Escolha uma imagem PNG para a marca d'água.";
    return;
  }
  if (!watermarkState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  runOperation({
    text: isPng ? "" : watermarkState.text,
    font: watermarkState.font,
    pattern: watermarkState.pattern,
    position: watermarkState.position,
    size: String(watermarkState.fontSize),
    opacity: String(watermarkState.opacity),
    image_path: isPng ? watermarkState.imagePath : "",
    image_scale: String(watermarkState.imageScale),
    pages: watermarkState.pages,
    name: watermarkState.name,
  });
}

function renderSignForm(box, fields) {
  const map = Object.fromEntries(fields.map((f) => [f.key, f]));
  signState = {
    mode: map.mode ? map.mode.value : "Automática",
    source: "Texto",
    text: map.text ? map.text.value : "",
    font: map.font ? map.font.value : "",
    imagePath: "",
    imageName: "",
    imagePreview: "",
    imageRatio: 2.6,
    position: map.position ? map.position.value : "",
    pages: map.pages ? map.pages.value : "",
    name: map.name ? map.name.value : "",
    placements: [],
    activeId: null,
    page: 1,
    pageCount: 1,
    pagesInfo: [],
    nextId: 1,
  };

  const textGroup = document.createElement("div");
  const pngGroup = document.createElement("div");
  const autoGroup = document.createElement("div");

  const syncSignForm = () => {
    const isManual = signState.mode === "Manual";
    const isPng = signState.source === "Imagem PNG";
    textGroup.classList.toggle("hidden", isPng);
    pngGroup.classList.toggle("hidden", !isPng);
    autoGroup.classList.toggle("hidden", isManual);
    $("form-submit").textContent = isManual ? "Abrir visualizador" : "Executar";
  };

  box.append(
    makeSegmented("Modo de assinatura", ["Automático", "Manual"], signState.mode === "Automática" ? "Automático" : signState.mode, (mode) => {
      signState.mode = mode;
      syncSignForm();
    }),
    makeSegmented("Tipo de assinatura", ["Texto", "Imagem PNG"], signState.source, (source) => {
      signState.source = source;
      syncSignForm();
    }),
  );

  // Text + font fields with live font preview
  const textField = buildFieldElement(map.text);
  const textInput = textField.querySelector("input");
  const fontField = buildFieldElement(map.font);
  const fontSelect = fontField.querySelector("select");
  const fontPreview = document.createElement("div");
  fontPreview.className = "sig-font-preview";
  const updateFontPreview = () => {
    const spec = signatureFonts[signState.font] || { css: "inherit", style: "normal" };
    fontPreview.style.fontFamily = spec.css;
    fontPreview.style.fontStyle = spec.style || "normal";
    fontPreview.textContent = signState.text.trim() || "Sua assinatura";
  };
  textInput.addEventListener("input", () => {
    signState.text = textInput.value;
    updateFontPreview();
  });
  fontSelect.addEventListener("change", () => {
    signState.font = fontSelect.value;
    updateFontPreview();
  });
  fontField.append(fontPreview);
  textGroup.append(textField, fontField);
  updateFontPreview();

  pngGroup.append(buildPngPicker("Imagem PNG da assinatura", (picked, ratio) => {
    signState.imagePath = picked.path;
    signState.imageName = picked.name;
    signState.imagePreview = picked.preview;
    signState.imageRatio = ratio;
  }));

  // Automatic-only fields
  const posField = buildFieldElement(map.position);
  posField.querySelector("select").addEventListener("change", (event) => {
    signState.position = event.target.value;
  });
  const pagesField = buildFieldElement(map.pages);
  pagesField.querySelector("input").addEventListener("input", (event) => {
    signState.pages = event.target.value;
  });
  autoGroup.append(posField, pagesField);

  // Output filename
  const nameField = buildFieldElement(map.name);
  nameField.querySelector("input").addEventListener("input", (event) => {
    signState.name = event.target.value;
  });

  box.append(textGroup, pngGroup, autoGroup, nameField);
  syncSignForm();
}

function buildSignValues() {
  const isPng = signState.source === "Imagem PNG";
  const values = {
    mode: signState.mode,
    text: isPng ? "" : signState.text,
    font: signState.font,
    image_path: isPng ? signState.imagePath : "",
    position: signState.position,
    pages: signState.pages,
    name: signState.name,
  };
  if (signState.mode === "Manual") {
    values.placements = JSON.stringify(
      signState.placements.map(({ page, x, y, width, height }) => ({ page, x, y, width, height })),
    );
  }
  return values;
}

function submitSignForm() {
  $("error").textContent = "";
  if (signState.source === "Texto" && !signState.text.trim()) {
    $("error").textContent = "Informe o texto da assinatura.";
    return;
  }
  if (signState.source === "Imagem PNG" && !signState.imagePath) {
    $("error").textContent = "Escolha uma imagem PNG da assinatura.";
    return;
  }
  if (!signState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  if (signState.mode === "Manual") {
    openSignViewer();
    return;
  }
  runOperation(buildSignValues());
}

// ----- interactive PDF signature viewer -----

function syncSignViewerEditor() {
  if (!signState) return;
  const fontKeys = Object.keys(signatureFonts);
  if (!signState.font && fontKeys.length) signState.font = fontKeys[0];
  const isPng = signState.source === "Imagem PNG";
  const textBtn = $("viewer-sig-src-text");
  const pngBtn = $("viewer-sig-src-png");
  if (textBtn) textBtn.classList.toggle("active", !isPng);
  if (pngBtn) pngBtn.classList.toggle("active", isPng);
  const textCtrl = $("viewer-sig-text-controls");
  const pngCtrl = $("viewer-sig-png-controls");
  if (textCtrl) textCtrl.classList.toggle("hidden", isPng);
  if (pngCtrl) pngCtrl.classList.toggle("hidden", !isPng);
  const textInput = $("viewer-sig-text");
  if (textInput && textInput.value !== (signState.text || "")) {
    textInput.value = signState.text || "";
  }
  const fontSelect = $("viewer-sig-font");
  if (fontSelect) {
    if (!fontSelect.options.length && fontKeys.length) {
      for (const key of fontKeys) {
        const opt = document.createElement("option");
        opt.value = key;
        opt.textContent = key;
        const spec = signatureFonts[key];
        if (spec && spec.css) opt.style.fontFamily = spec.css;
        fontSelect.append(opt);
      }
    }
    if (signState.font) fontSelect.value = signState.font;
    const activeSpec = signatureFonts[signState.font] || { css: "inherit", style: "normal" };
    fontSelect.style.fontFamily = activeSpec.css;
    fontSelect.style.fontStyle = activeSpec.style || "normal";
    enhanceSelect(fontSelect, { inline: true });
    syncEnhancedSelect(fontSelect);
    if (textInput) {
      textInput.style.fontFamily = activeSpec.css;
      textInput.style.fontStyle = activeSpec.style || "normal";
    }
  }
  const pngName = $("viewer-sig-png-name");
  if (pngName) {
    pngName.textContent = signState.imageName
      ? signState.imageName
      : (signState.imagePath ? signState.imagePath.split(/[\\/]/).pop() : "Nenhum PNG selecionado");
  }
}

async function openSignViewer({ preservePlacements = false } = {}) {
  $("error").textContent = "";
  if (!ensureSingleFileForManualViewer()) return;
  if (!preservePlacements) {
    let info;
    try {
      info = await api.pdf_info(state.paths[0]);
    } catch (error) {
      $("error").textContent = error.message || String(error);
      return;
    }
    signState.pageCount = info.page_count;
    signState.pagesInfo = info.pages;
    signState.page = 1;
    signState.zoom = 1.0;
    signState.placements = [];
    signState.activeId = null;
    signState.nextId = 1;
  }
  if (signState.source === "Imagem PNG" && signState.imagePath && !signState.imagePreview && api.load_png_image) {
    try {
      const loaded = await api.load_png_image(signState.imagePath);
      if (loaded && loaded.preview) {
        signState.imagePreview = loaded.preview;
        signState.imageName = signState.imageName || loaded.name || "";
        if (loaded.width && loaded.height) signState.imageRatio = loaded.width / loaded.height;
      }
    } catch (_) {
      // ignore missing PNG preview; user can pick a new PNG in the viewer
    }
  }
  syncSignViewerEditor();
  updateZoomUi("viewer", signState.zoom || 1.0);

  card.classList.add("viewer-mode");
  await api.fit_viewer(null);
  setHeader("Assinar PDF", state.op.color, { back: true, depth: operationDepth() });
  showView("sign-viewer");
  $("viewer-error").textContent = "";
  await loadViewerPage(signState.page || 1);
}

function exitSignViewer() {
  viewerDrag = null;
  if (pipelineReturnPending) {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

async function loadViewerPage(pageNumber) {
  if (!signState) return;
  const clamped = Math.max(1, Math.min(signState.pageCount, pageNumber));
  signState.page = clamped;
  $("viewer-page-label").textContent = `Página ${clamped} / ${signState.pageCount}`;
  $("viewer-prev").disabled = clamped <= 1;
  $("viewer-next").disabled = clamped >= signState.pageCount;

  const maxW = Math.round(Math.min(2400, 900 * Math.max(1, signState.zoom || 1)));
  const pageData = await api.pdf_page_image(state.paths[0], clamped, maxW);
  const img = $("viewer-img");
  await new Promise((resolve) => {
    img.onload = resolve;
    img.src = pageData.src;
  });
  layoutViewerPage();
  renderViewerOverlays();
}

function layoutViewerPage() {
  if (!signState || state.view !== "sign-viewer") return;
  const meta = signState.pagesInfo[signState.page - 1];
  if (!meta) return;
  layoutZoomedPdfPage("viewer-stage", "viewer-page", meta, signState.zoom || 1);
}

function setSignZoom(nextZoom) {
  if (!signState) return;
  signState.zoom = clampZoom(nextZoom);
  updateZoomUi("viewer", signState.zoom);
  layoutViewerPage();
  renderViewerOverlays();
  if (signState.zoom > 1.05) {
    schedulePdfZoomImageRefresh(
      "viewer-img", signState.page, signState.zoom, signState.pagesInfo[signState.page - 1],
    );
  }
}

function defaultSignatureBox(pageNumber) {
  const meta = signState.pagesInfo[pageNumber - 1] || { width: 595, height: 842 };
  let wPt;
  let hPt;
  if (signState.source === "Imagem PNG") {
    const ratio = Math.max(0.4, Math.min(5.0, signState.imageRatio || 2.5));
    wPt = 150;
    hPt = wPt / ratio;
    if (hPt > 120) {
      hPt = 120;
      wPt = hPt * ratio;
    }
  } else {
    wPt = Math.max(130, Math.min(250, signState.text.trim().length * 9 + 24));
    hPt = 42;
  }
  return {
    width: Math.min(0.75, Math.max(0.10, wPt / meta.width)),
    height: Math.min(0.30, Math.max(0.045, hPt / meta.height)),
  };
}

function minSignatureSize(pageEl = null) {
  const isPng = Boolean(signState && signState.source === "Imagem PNG");
  const w = pageEl ? (pageEl.clientWidth || 0) : 0;
  const h = pageEl ? (pageEl.clientHeight || 0) : 0;
  if (isPng) {
    return {
      minW: Math.max(0.08, w > 0 ? 48 / w : 0.08),
      minH: Math.max(0.04, h > 0 ? 24 / h : 0.04),
    };
  }
  return {
    minW: Math.max(0.14, w > 0 ? 96 / w : 0.14),
    minH: Math.max(0.058, h > 0 ? 38 / h : 0.058),
  };
}

function clampPlacement(item) {
  const { minW, minH } = minSignatureSize($("viewer-page"));
  item.width = Math.max(minW, Math.min(0.95, item.width));
  item.height = Math.max(minH, Math.min(0.60, item.height));
  item.x = Math.max(0, Math.min(1 - item.width, item.x));
  item.y = Math.max(0, Math.min(1 - item.height, item.y));
}

function createPlacementAt(cx, cy) {
  const box = defaultSignatureBox(signState.page);
  const item = {
    id: signState.nextId++,
    page: signState.page,
    x: cx - box.width / 2,
    y: cy - box.height / 2,
    width: box.width,
    height: box.height,
  };
  clampPlacement(item);
  signState.placements.push(item);
  signState.activeId = item.id;
  $("viewer-error").textContent = "";
  return item;
}

function removeSignature(id) {
  signState.placements = signState.placements.filter((item) => item.id !== id);
  if (signState.activeId === id) {
    const onPage = signState.placements.filter((item) => item.page === signState.page);
    const fallback = onPage[onPage.length - 1] || signState.placements[signState.placements.length - 1];
    signState.activeId = fallback ? fallback.id : null;
  }
  renderViewerOverlays();
}

function todayFormatted() {
  const now = new Date();
  const d = String(now.getDate()).padStart(2, "0");
  const m = String(now.getMonth() + 1).padStart(2, "0");
  return `${d}/${m}/${now.getFullYear()}`;
}

function renderViewerOverlays() {
  if (!signState) return;
  const layer = $("viewer-overlays");
  layer.replaceChildren();
  const pageEl = $("viewer-page");
  const pageW = pageEl.clientWidth || 1;
  const pageH = pageEl.clientHeight || 1;
  const dateText = todayFormatted();
  const fontSpec = signatureFonts[signState.font] || { css: "inherit", style: "normal" };

  for (const item of signState.placements) {
    if (item.page !== signState.page) continue;
    const el = document.createElement("div");
    el.className = "sig-overlay";
    el.classList.toggle("active", item.id === signState.activeId);
    el.dataset.id = String(item.id);
    el.style.left = `${item.x * 100}%`;
    el.style.top = `${item.y * 100}%`;
    el.style.width = `${item.width * 100}%`;
    el.style.height = `${item.height * 100}%`;

    if (signState.source === "Imagem PNG") {
      const img = document.createElement("img");
      img.className = "sig-overlay-img";
      img.src = signState.imagePreview;
      img.alt = "Assinatura";
      el.append(img);
    } else {
      const boxH = item.height * pageH;
      const boxW = item.width * pageW;
      const dateArea = Math.min(13, Math.max(8, boxH * 0.3));
      const textArea = Math.max(10, boxH - dateArea);
      const textSize = Math.max(8, Math.min(22, textArea * 0.62, (boxW - 8) / Math.max(4, signState.text.trim().length * 0.52)));

      const sigText = document.createElement("span");
      sigText.className = "sig-overlay-text";
      sigText.textContent = signState.text.trim();
      sigText.style.fontFamily = fontSpec.css;
      sigText.style.fontStyle = fontSpec.style || "normal";
      sigText.style.fontSize = `${textSize}px`;

      const line = document.createElement("div");
      line.className = "sig-overlay-line";

      const dateSpan = document.createElement("span");
      dateSpan.className = "sig-overlay-date";
      dateSpan.textContent = dateText;
      dateSpan.style.fontSize = `${Math.max(6, Math.min(9, dateArea * 0.62))}px`;

      el.append(sigText, line, dateSpan);
    }

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "sig-remove";
    removeBtn.textContent = "×";
    removeBtn.setAttribute("aria-label", "Remover assinatura");

    const resizeHandle = document.createElement("span");
    resizeHandle.className = "sig-resize";

    el.append(removeBtn, resizeHandle);
    layer.append(el);
  }

  const total = signState.placements.length;
  $("viewer-count").textContent = total === 1 ? "1 assinatura" : `${total} assinaturas`;
  $("viewer-remove").disabled = signState.activeId === null;
}

function normalizedPointIn(element, event) {
  const rect = element.getBoundingClientRect();
  return {
    x: Math.max(0, Math.min(1, (event.clientX - rect.left) / Math.max(1, rect.width))),
    y: Math.max(0, Math.min(1, (event.clientY - rect.top) / Math.max(1, rect.height))),
  };
}

function pageNormalizedPoint(event) {
  return normalizedPointIn($("viewer-page"), event);
}

// ----- anonymization form & interactive PDF redaction viewer -----

function renderRedactForm(box, fields) {
  const map = Object.fromEntries(fields.map((field) => [field.key, field]));
  const defaults = (map.entities?.value || "").split(",").map((s) => s.trim()).filter(Boolean);
  const catalogItems = anonymizeEntities.length
    ? anonymizeEntities
    : defaults.map((key) => ({ key, label: key.toUpperCase() }));

  redactState = {
    mode: map.mode?.value || "Automática",
    entities: new Set(defaults.length ? defaults : catalogItems.map((item) => item.key)),
    pages: map.pages?.value || "",
    name: map.name.value,
    tool: "text",
    page: 1,
    pageCount: 1,
    pagesInfo: [],
    wordsByPage: {},
    placements: [],
    activeId: null,
    nextId: 1,
  };

  const autoGroup = document.createElement("div");
  const syncRedactForm = () => {
    const isManual = redactState.mode === "Manual";
    autoGroup.classList.toggle("hidden", isManual);
    $("form-submit").textContent = isManual ? "Abrir visualizador" : "Executar";
    fit();
  };

  box.append(
    makeSegmented("Modo de anonimização", ["Automático", "Manual"], redactState.mode === "Automática" ? "Automático" : redactState.mode, (mode) => {
      redactState.mode = mode;
      syncRedactForm();
    }),
  );

  const entityField = document.createElement("div");
  entityField.className = "field";
  const labelRow = document.createElement("div");
  labelRow.className = "field-label field-label-split";
  const labelText = document.createElement("span");
  labelText.textContent = "O que anonimizar";
  const { quickActions, entityList } = buildEntityChecklist(catalogItems, redactState.entities, () => {});
  labelRow.append(labelText, quickActions);

  entityField.append(labelRow, entityList);
  const pagesField = buildFieldElement(map.pages);
  pagesField.querySelector("input").addEventListener("input", (event) => {
    redactState.pages = event.target.value;
  });
  autoGroup.append(entityField, pagesField);

  const nameField = buildFieldElement(map.name);
  nameField.querySelector("input").addEventListener("input", (event) => {
    redactState.name = event.target.value;
  });

  box.append(autoGroup, nameField);
  syncRedactForm();
}

function submitRedactForm() {
  $("error").textContent = "";
  if (!redactState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  if (redactState.mode === "Manual") {
    openRedactViewer();
    return;
  }
  if (!redactState.entities.size) {
    $("error").textContent = "Selecione ao menos um tipo de dado para anonimizar.";
    return;
  }
  runOperation({
    mode: "Automático",
    entities: [...redactState.entities].join(","),
    pages: redactState.pages,
    name: redactState.name,
  });
}

// ----- Word anonymization form & interactive text selection viewer -----

function renderWordRedactForm(box, fields) {
  const map = Object.fromEntries(fields.map((field) => [field.key, field]));
  const defaults = (map.entities?.value || "").split(",").map((s) => s.trim()).filter(Boolean);
  const catalogItems = anonymizeEntities.length
    ? anonymizeEntities
    : defaults.map((key) => ({ key, label: key.toUpperCase() }));

  wordRedactState = {
    mode: map.mode?.value === "Manual" ? "Manual" : "Automático",
    entities: new Set(defaults.length ? defaults : catalogItems.map((item) => item.key)),
    name: map.name.value,
    terms: [],
    zoom: 1.0,
  };

  const autoGroup = document.createElement("div");
  const syncWordRedactForm = () => {
    const isManual = wordRedactState.mode === "Manual";
    autoGroup.classList.toggle("hidden", isManual);
    $("form-submit").textContent = isManual ? "Abrir visualizador" : "Executar";
    fit();
  };

  box.append(
    makeSegmented("Modo de anonimização", ["Automático", "Manual"], wordRedactState.mode, (mode) => {
      wordRedactState.mode = mode;
      syncWordRedactForm();
    }),
  );

  const entityField = document.createElement("div");
  entityField.className = "field";
  const labelRow = document.createElement("div");
  labelRow.className = "field-label field-label-split";
  const labelText = document.createElement("span");
  labelText.textContent = "O que anonimizar";
  const { quickActions, entityList } = buildEntityChecklist(catalogItems, wordRedactState.entities, () => {});
  labelRow.append(labelText, quickActions);
  entityField.append(labelRow, entityList);
  autoGroup.append(entityField);

  const nameField = buildFieldElement(map.name);
  nameField.querySelector("input").addEventListener("input", (event) => {
    wordRedactState.name = event.target.value;
  });

  box.append(autoGroup, nameField);
  syncWordRedactForm();
}

function submitWordRedactForm() {
  $("error").textContent = "";
  if (!wordRedactState) return;
  if (!wordRedactState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  if (wordRedactState.mode === "Manual") {
    openWordRedactViewer();
    return;
  }
  if (!wordRedactState.entities.size) {
    $("error").textContent = "Selecione ao menos um tipo de dado para anonimizar.";
    return;
  }
  runOperation({
    mode: "Automático",
    entities: [...wordRedactState.entities].join(","),
    name: wordRedactState.name,
  });
}

function applyWordRedactZoom(nextZoom) {
  if (!wordRedactState) return;
  wordRedactState.zoom = clampZoom(nextZoom);
  updateZoomUi("word-redact", wordRedactState.zoom);
  const frame = $("word-redact-frame");
  frame.style.width = "100%";
  frame.style.height = "100%";
  frame.style.transform = "none";
  frame.style.zoom = String(wordRedactState.zoom);
}

function renderWordRedactChips() {
  if (!wordRedactState) return;
  const terms = wordRedactState.terms;
  const box = $("word-redact-chips");
  box.replaceChildren();
  box.classList.toggle("hidden", !terms.length);
  $("word-redact-count").textContent = terms.length === 1 ? "1 seleção" : `${terms.length} seleções`;
  $("word-redact-remove").disabled = !terms.length;
  $("word-redact-clear").disabled = !terms.length;

  terms.forEach((term, idx) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "word-redact-chip";
    chip.title = `Remover "${term}"`;
    const lbl = document.createElement("span");
    lbl.textContent = term;
    const x = document.createElement("span");
    x.textContent = "×";
    chip.append(lbl, x);
    chip.addEventListener("click", () => {
      wordRedactState.terms.splice(idx, 1);
      renderWordRedactChips();
      highlightWordRedactFrame();
    });
    box.append(chip);
  });
}

const REDACT_MARK_CSS = `
  body { cursor: text; }
  mark.ef-redact-mark {
    background: #111216;
    color: transparent;
    border: 1.5px solid #E5484D;
    border-radius: 2px;
    padding: 0 2px;
    cursor: pointer;
    box-shadow: 0 0 0 1px rgba(229, 72, 77, 0.22);
    user-select: none;
    transition: background 0.12s, color 0.12s;
  }
  mark.ef-redact-mark:hover {
    background: rgba(229, 72, 77, 0.92);
    color: #fff;
  }
  td.ef-redact-cell {
    background: #111216 !important;
    color: transparent !important;
    outline: 1.5px solid #E5484D;
    outline-offset: -1.5px;
    cursor: pointer;
    user-select: none;
    transition: background 0.12s, color 0.12s;
  }
  td.ef-redact-cell:hover {
    background: rgba(229, 72, 77, 0.92) !important;
    color: #fff !important;
  }
  td[data-cell] { cursor: pointer; }
  td[data-cell]:not(.ef-redact-cell):hover {
    outline: 1px dashed rgba(229, 72, 77, 0.65);
    outline-offset: -1px;
  }
`;

function _escapeRegexTerm(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function highlightDocumentRedactMarks(doc, terms, onRemoveTerm) {
  if (!doc || !doc.body) return;
  // Unwrap previous marks cleanly
  for (const mark of Array.from(doc.querySelectorAll("mark.ef-redact-mark"))) {
    const parent = mark.parentNode;
    if (!parent) continue;
    parent.replaceChild(doc.createTextNode(mark.textContent || ""), mark);
    parent.normalize();
  }
  if (!terms || !terms.length) return;

  const ordered = [...terms].sort((a, b) => b.length - a.length);
  const BLOCK_SELECTOR = "p, li, td, th, h1, h2, h3, h4, h5, h6, blockquote";
  const blocks = Array.from(doc.querySelectorAll(BLOCK_SELECTOR));
  const containers = blocks.length
    ? blocks.filter((el) => !el.querySelector(BLOCK_SELECTOR))
    : [doc.body];

  for (const container of containers) {
    const walker = doc.createTreeWalker(container, NodeFilter.SHOW_TEXT);
    const segments = [];
    let flat = "";
    let node;
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.parentElement) continue;
      if (node.parentElement.closest("style, script, mark.ef-redact-mark")) continue;
      segments.push({ node, start: flat.length, end: flat.length + node.nodeValue.length });
      flat += node.nodeValue;
    }
    if (!flat) continue;

    const matches = [];
    for (const term of ordered) {
      if (!term) continue;
      let idx = 0;
      let foundExact = false;
      while ((idx = flat.indexOf(term, idx)) !== -1) {
        matches.push([idx, idx + term.length, term]);
        idx += term.length;
        foundExact = true;
      }
      if (!foundExact) {
        const parts = term.split(/\s+/).filter(Boolean).map(_escapeRegexTerm);
        if (parts.length > 1) {
          const rx = new RegExp(parts.join("\\s+"), "g");
          let m;
          while ((m = rx.exec(flat)) !== null) {
            matches.push([m.index, m.index + m[0].length, term]);
          }
        }
      }
    }
    if (!matches.length) continue;

    matches.sort((a, b) => a[0] - b[0] || (b[1] - b[0]) - (a[1] - a[0]));
    const merged = [];
    for (const m of matches) {
      if (!merged.length || m[0] >= merged[merged.length - 1][1]) merged.push(m);
    }

    // Apply from end to start so earlier node offsets remain valid
    for (let i = merged.length - 1; i >= 0; i--) {
      const [mStart, mEnd, term] = merged[i];
      for (let s = segments.length - 1; s >= 0; s--) {
        const seg = segments[s];
        if (seg.end <= mStart || seg.start >= mEnd) continue;
        const localStart = Math.max(0, mStart - seg.start);
        const localEnd = Math.min(seg.node.nodeValue.length, mEnd - seg.start);
        if (localEnd <= localStart) continue;
        const original = seg.node.nodeValue;
        const frag = doc.createDocumentFragment();
        const leadNode = localStart > 0 ? doc.createTextNode(original.slice(0, localStart)) : null;
        if (leadNode) frag.appendChild(leadNode);
        const mark = doc.createElement("mark");
        mark.className = "ef-redact-mark";
        mark.dataset.term = term;
        mark.title = "Clique para remover esta anonimização";
        mark.textContent = original.slice(localStart, localEnd);
        mark.addEventListener("click", (e) => {
          e.stopPropagation();
          onRemoveTerm(term);
        });
        frag.appendChild(mark);
        if (localEnd < original.length) frag.appendChild(doc.createTextNode(original.slice(localEnd)));
        seg.node.parentNode.replaceChild(frag, seg.node);
        // Update segment length for any earlier match inside the same text node
        if (leadNode) {
          seg.node = leadNode;
          seg.end = seg.start + localStart;
        } else {
          segments.splice(s, 1);
        }
      }
    }
  }
}

function highlightWordRedactFrame() {
  if (!wordRedactState) return;
  const doc = $("word-redact-frame").contentDocument;
  highlightDocumentRedactMarks(doc, wordRedactState.terms, (term) => {
    wordRedactState.terms = wordRedactState.terms.filter((t) => t !== term);
    renderWordRedactChips();
    highlightWordRedactFrame();
  });
}

async function openWordRedactViewer() {
  if (!wordRedactState) return;
  $("error").textContent = "";
  $("word-redact-error").textContent = "";
  if (!ensureSingleFileForManualViewer()) return;
  let preview;
  try {
    preview = await api.read_word_html(state.paths[0]);
  } catch (error) {
    $("error").textContent = error.message || String(error);
    return;
  }
  wordRedactState.terms = [];
  wordRedactState.zoom = 1.0;

  const markStyle = `<style>${REDACT_MARK_CSS}</style>`;
  const html = /<\/head>/i.test(preview.html)
    ? preview.html.replace(/<\/head>/i, `${markStyle}</head>`)
    : `${markStyle}${preview.html}`;

  const frame = $("word-redact-frame");
  frame.onload = () => {
    const doc = frame.contentDocument;
    if (!doc) return;
    doc.addEventListener("wheel", (event) => {
      if (!event.ctrlKey) return;
      event.preventDefault();
      applyWordRedactZoom((wordRedactState ? wordRedactState.zoom || 1 : 1) + (event.deltaY < 0 ? 0.15 : -0.15));
    }, { passive: false });
    doc.addEventListener("mouseup", () => {
      const sel = doc.getSelection();
      const picked = sel ? sel.toString().trim() : "";
      if (!picked || picked.length < 2) return;
      if (!wordRedactState.terms.includes(picked)) {
        wordRedactState.terms.push(picked);
        $("word-redact-error").textContent = "";
        renderWordRedactChips();
        highlightWordRedactFrame();
      }
      sel.removeAllRanges();
    });
  };
  frame.srcdoc = injectViewerTextScale(html);

  renderWordRedactChips();
  applyWordRedactZoom(1.0);
  card.classList.add("viewer-mode");
  const viewerWidth = preview.viewer_width || null;
  await api.fit_viewer(viewerWidth);
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("word-redact-viewer");
}

function exitWordRedactViewer() {
  if (pipelineReturnPending) {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

// ----- Excel anonymizer form + interactive spreadsheet redaction viewer -----

function renderExcelRedactForm(box, fields) {
  const map = Object.fromEntries(fields.map((field) => [field.key, field]));
  const defaults = (map.entities?.value || "").split(",").map((s) => s.trim()).filter(Boolean);
  const catalogItems = anonymizeEntities.length
    ? anonymizeEntities
    : defaults.map((key) => ({ key, label: key.toUpperCase() }));

  excelRedactState = {
    mode: map.mode?.value === "Manual" ? "Manual" : "Automático",
    entities: new Set(defaults.length ? defaults : catalogItems.map((item) => item.key)),
    name: map.name.value,
    selections: [],
    sheets: [],
    activeSheetIndex: 0,
    zoom: 1.0,
  };

  const autoGroup = document.createElement("div");
  const syncExcelRedactForm = () => {
    const isManual = excelRedactState.mode === "Manual";
    autoGroup.classList.toggle("hidden", isManual);
    $("form-submit").textContent = isManual ? "Abrir visualizador" : "Executar";
    fit();
  };

  box.append(
    makeSegmented("Modo de anonimização", ["Automático", "Manual"], excelRedactState.mode, (mode) => {
      excelRedactState.mode = mode;
      syncExcelRedactForm();
    }),
  );

  const entityField = document.createElement("div");
  entityField.className = "field";
  const labelRow = document.createElement("div");
  labelRow.className = "field-label field-label-split";
  const labelText = document.createElement("span");
  labelText.textContent = "Dados a anonimizar";
  const { quickActions, entityList } = buildEntityChecklist(catalogItems, excelRedactState.entities, () => {});
  labelRow.append(labelText, quickActions);
  entityField.append(labelRow, entityList);
  autoGroup.append(entityField);

  const nameField = buildFieldElement(map.name);
  nameField.querySelector("input").addEventListener("input", (event) => {
    excelRedactState.name = event.target.value;
  });

  box.append(autoGroup, nameField);
  syncExcelRedactForm();
}

function submitExcelRedactForm() {
  $("error").textContent = "";
  if (!excelRedactState) return;
  if (!excelRedactState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  if (excelRedactState.mode === "Manual") {
    openExcelRedactViewer();
    return;
  }
  if (!excelRedactState.entities.size) {
    $("error").textContent = "Selecione ao menos um tipo de dado para anonimizar.";
    return;
  }
  runOperation({
    mode: "Automático",
    entities: [...excelRedactState.entities].join(","),
    name: excelRedactState.name,
  });
}

function applyExcelRedactZoom(nextZoom) {
  if (!excelRedactState) return;
  excelRedactState.zoom = clampZoom(nextZoom);
  updateZoomUi("excel-redact", excelRedactState.zoom);
  const frame = $("excel-redact-frame");
  frame.style.width = "100%";
  frame.style.height = "100%";
  frame.style.transform = "none";
  frame.style.zoom = String(excelRedactState.zoom);
}

function renderExcelRedactChips() {
  if (!excelRedactState) return;
  const items = excelRedactState.selections;
  const box = $("excel-redact-chips");
  box.replaceChildren();
  box.classList.toggle("hidden", !items.length);
  $("excel-redact-count").textContent = items.length === 1 ? "1 seleção" : `${items.length} seleções`;
  $("excel-redact-remove").disabled = !items.length;
  $("excel-redact-clear").disabled = !items.length;
  items.forEach((sel, idx) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "word-redact-chip";
    chip.title = "Clique para remover";
    const label = document.createElement("span");
    label.textContent = sel.kind === "cell"
      ? `${sel.sheet}!${sel.cell}`
      : sel.text;
    const x = document.createElement("span");
    x.textContent = "×";
    chip.append(label, x);
    chip.addEventListener("click", () => {
      excelRedactState.selections.splice(idx, 1);
      renderExcelRedactChips();
      highlightExcelRedactFrame();
    });
    box.append(chip);
  });
}

function highlightExcelRedactFrame() {
  if (!excelRedactState) return;
  const doc = $("excel-redact-frame").contentDocument;
  if (!doc || !doc.body) return;
  const sheet = excelRedactState.sheets[excelRedactState.activeSheetIndex];
  const sheetName = sheet ? (sheet.title || sheet.name || "") : "";

  for (const td of Array.from(doc.querySelectorAll("td.ef-redact-cell"))) {
    td.classList.remove("ef-redact-cell");
    td.removeAttribute("title");
  }

  const textTerms = [];
  for (const sel of excelRedactState.selections) {
    if (sel.kind === "cell" && sel.sheet === sheetName) {
      const td = doc.querySelector(`td[data-cell="${sel.cell}"]`);
      if (td) {
        td.classList.add("ef-redact-cell");
        td.title = "Clique para remover esta anonimização";
      }
    } else if (sel.kind === "text" && sel.text) {
      textTerms.push(sel.text);
    }
  }

  highlightDocumentRedactMarks(doc, textTerms, (term) => {
    excelRedactState.selections = excelRedactState.selections.filter(
      (s) => !(s.kind === "text" && s.text === term),
    );
    renderExcelRedactChips();
    highlightExcelRedactFrame();
  });
}

function selectExcelRedactSheet(index) {
  if (!excelRedactState || !excelRedactState.sheets.length) return;
  const clamped = Math.max(0, Math.min(excelRedactState.sheets.length - 1, index));
  excelRedactState.activeSheetIndex = clamped;
  const sheet = excelRedactState.sheets[clamped];
  const markStyle = `<style>${REDACT_MARK_CSS}</style>`;
  const html = /<\/head>/i.test(sheet.html)
    ? sheet.html.replace(/<\/head>/i, `${markStyle}</head>`)
    : `${markStyle}${sheet.html}`;

  const frame = $("excel-redact-frame");
  frame.onload = () => {
    const doc = frame.contentDocument;
    if (!doc) return;
    doc.addEventListener("wheel", (event) => {
      if (!event.ctrlKey) return;
      event.preventDefault();
      applyExcelRedactZoom((excelRedactState ? excelRedactState.zoom || 1 : 1) + (event.deltaY < 0 ? 0.15 : -0.15));
    }, { passive: false });
    highlightExcelRedactFrame();

    doc.addEventListener("mouseup", () => {
      const sel = doc.getSelection();
      const picked = sel ? sel.toString().trim() : "";
      if (picked && picked.length >= 2) {
        const exists = excelRedactState.selections.some((s) => s.kind === "text" && s.text === picked);
        if (!exists) {
          excelRedactState.selections.push({ kind: "text", text: picked });
          $("excel-redact-error").textContent = "";
          renderExcelRedactChips();
          highlightExcelRedactFrame();
        }
        sel.removeAllRanges();
      }
    });

    doc.addEventListener("click", (event) => {
      const sel = doc.getSelection();
      if (sel && sel.toString().trim().length >= 2) return;
      if (event.target.closest("mark.ef-redact-mark")) return;
      const td = event.target.closest("td[data-cell]");
      if (!td) return;
      const coord = td.dataset.cell;
      const sheetName = sheet.title || sheet.name || "";
      const existingIdx = excelRedactState.selections.findIndex(
        (s) => s.kind === "cell" && s.sheet === sheetName && s.cell === coord,
      );
      if (existingIdx >= 0) {
        excelRedactState.selections.splice(existingIdx, 1);
      } else {
        if (!td.textContent.trim()) return;
        excelRedactState.selections.push({ kind: "cell", sheet: sheetName, cell: coord });
        $("excel-redact-error").textContent = "";
      }
      renderExcelRedactChips();
      highlightExcelRedactFrame();
    });
  };
  frame.srcdoc = injectViewerTextScale(html);

  const bar = $("excel-redact-sheet-bar");
  for (const btn of bar.querySelectorAll(".xlsx-sheet-tab")) {
    const active = Number(btn.dataset.sheetIndex) === clamped;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  }
}

async function openExcelRedactViewer() {
  if (!excelRedactState) return;
  $("error").textContent = "";
  $("excel-redact-error").textContent = "";
  if (!ensureSingleFileForManualViewer()) return;
  let preview;
  try {
    preview = await api.read_excel_html(state.paths[0]);
  } catch (error) {
    $("error").textContent = error.message || String(error);
    return;
  }
  excelRedactState.sheets = preview.sheets || [];
  excelRedactState.activeSheetIndex = 0;
  excelRedactState.selections = [];
  excelRedactState.zoom = 1.0;

  const bar = $("excel-redact-sheet-bar");
  bar.replaceChildren();
  excelRedactState.sheets.forEach((sheet, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "xlsx-sheet-tab";
    btn.dataset.sheetIndex = String(idx);
    btn.setAttribute("role", "tab");
    btn.textContent = sheet.title || sheet.name || `Aba ${idx + 1}`;
    btn.addEventListener("click", () => selectExcelRedactSheet(idx));
    bar.append(btn);
  });
  bar.classList.toggle("hidden", excelRedactState.sheets.length <= 1);

  selectExcelRedactSheet(0);
  renderExcelRedactChips();
  applyExcelRedactZoom(1.0);
  card.classList.add("viewer-mode");
  const viewerWidth = preview.viewer_width || null;
  await api.fit_viewer(viewerWidth);
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("excel-redact-viewer");
}

function exitExcelRedactViewer() {
  if (pipelineReturnPending) {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

function setRedactTool(tool) {
  if (!redactState) return;
  redactState.tool = tool;
  for (const btn of document.querySelectorAll("#view-redact-viewer .tool-btn")) {
    btn.classList.toggle("active", btn.dataset.tool === tool);
  }
  $("redact-page").style.cursor = tool === "text" ? "text" : "crosshair";
  const tips = {
    text: "Arraste sobre o texto ou clique em uma palavra • Clique em uma área para mover/redimensionar",
    rect: "Clique ou arraste para criar um quadrado • Clique em uma área para mover/redimensionar",
    circle: "Clique ou arraste para criar um círculo • Clique em uma área para mover/redimensionar",
  };
  $("redact-tip").textContent = tips[tool] || tips.text;
}

async function openRedactViewer() {
  $("error").textContent = "";
  if (!ensureSingleFileForManualViewer()) return;
  let info;
  try {
    info = await api.pdf_info(state.paths[0]);
  } catch (error) {
    $("error").textContent = error.message || String(error);
    return;
  }
  redactState.pageCount = info.page_count;
  redactState.pagesInfo = info.pages;
  redactState.page = 1;
  redactState.zoom = 1.0;
  redactState.wordsByPage = {};
  redactState.placements = [];
  redactState.activeId = null;
  redactState.nextId = 1;
  updateZoomUi("redact", 1.0);
  setRedactTool("text");

  card.classList.add("viewer-mode");
  await api.fit_viewer(null);
  setHeader("Anonimizar PDF", state.op.color, { back: true, depth: operationDepth() });
  showView("redact-viewer");
  $("redact-error").textContent = "";
  await loadRedactPage(1);
}

function exitRedactViewer() {
  redactDrag = null;
  if (pipelineReturnPending) {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

async function loadRedactPage(pageNumber) {
  if (!redactState) return;
  const clamped = Math.max(1, Math.min(redactState.pageCount, pageNumber));
  redactState.page = clamped;
  $("redact-page-label").textContent = `Página ${clamped} / ${redactState.pageCount}`;
  $("redact-prev").disabled = clamped <= 1;
  $("redact-next").disabled = clamped >= redactState.pageCount;

  const maxW = Math.round(Math.min(2400, 900 * Math.max(1, redactState.zoom || 1)));
  const [pageData, words] = await Promise.all([
    api.pdf_page_image(state.paths[0], clamped, maxW),
    redactState.wordsByPage[clamped]
      ? Promise.resolve(redactState.wordsByPage[clamped])
      : api.pdf_page_words(state.paths[0], clamped),
  ]);
  redactState.wordsByPage[clamped] = words;

  const img = $("redact-img");
  await new Promise((resolve) => {
    img.onload = resolve;
    img.src = pageData.src;
  });
  layoutRedactPage();
  renderRedactOverlays();
}

function layoutRedactPage() {
  if (!redactState || state.view !== "redact-viewer") return;
  const meta = redactState.pagesInfo[redactState.page - 1];
  if (!meta) return;
  layoutZoomedPdfPage("redact-stage", "redact-page", meta, redactState.zoom || 1);
}

function setRedactZoom(nextZoom) {
  if (!redactState) return;
  redactState.zoom = clampZoom(nextZoom);
  updateZoomUi("redact", redactState.zoom);
  layoutRedactPage();
  renderRedactOverlays();
  if (redactState.zoom > 1.05) {
    schedulePdfZoomImageRefresh(
      "redact-img", redactState.page, redactState.zoom, redactState.pagesInfo[redactState.page - 1],
    );
  }
}

function clampRedactItem(item) {
  item.width = Math.max(0.012, Math.min(0.98, item.width));
  item.height = Math.max(0.012, Math.min(0.98, item.height));
  item.x = Math.max(0, Math.min(1 - item.width, item.x));
  item.y = Math.max(0, Math.min(1 - item.height, item.y));
}

function addRedactItem({ shape, x, y, width, height }) {
  const item = { id: redactState.nextId++, page: redactState.page, shape, x, y, width, height };
  clampRedactItem(item);
  redactState.placements.push(item);
  redactState.activeId = item.id;
  $("redact-error").textContent = "";
  return item;
}

function removeRedactItem(id) {
  redactState.placements = redactState.placements.filter((item) => item.id !== id);
  if (redactState.activeId === id) {
    const onPage = redactState.placements.filter((item) => item.page === redactState.page);
    const fallback = onPage[onPage.length - 1] || redactState.placements[redactState.placements.length - 1];
    redactState.activeId = fallback ? fallback.id : null;
  }
  renderRedactOverlays();
}

function findWordIndexAt(words, pt, pad = 0.008) {
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    if (pt.x >= w.x - pad && pt.x <= w.x + w.width + pad && pt.y >= w.y - pad && pt.y <= w.y + w.height + pad) {
      return i;
    }
  }
  return -1;
}

function wordsInRedactSelection(startPt, endPt) {
  const words = (redactState && redactState.wordsByPage[redactState.page]) || [];
  if (!words.length) return [];
  const dist = Math.hypot(endPt.x - startPt.x, endPt.y - startPt.y);
  if (dist < 0.012) {
    const hit = findWordIndexAt(words, endPt, 0.004);
    return hit >= 0 ? [words[hit]] : [];
  }
  const idxA = findWordIndexAt(words, startPt, 0.006);
  const idxB = findWordIndexAt(words, endPt, 0.006);
  if (idxA >= 0 && idxB >= 0 && words[idxA].block === words[idxB].block) {
    const lo = Math.min(idxA, idxB);
    const hi = Math.max(idxA, idxB);
    return words.slice(lo, hi + 1);
  }
  const x0 = Math.min(startPt.x, endPt.x);
  const y0 = Math.min(startPt.y, endPt.y);
  const x1 = Math.max(startPt.x, endPt.x);
  const y1 = Math.max(startPt.y, endPt.y);
  return words.filter((w) => w.x + w.width >= x0 && w.x <= x1 && w.y + w.height >= y0 && w.y <= y1);
}

function commitRedactTextSelection(selectedWords) {
  if (!selectedWords.length) {
    const words = redactState.wordsByPage[redactState.page] || [];
    if (!words.length) {
      $("redact-error").textContent = "Nenhuma palavra selecionável nesta página; use Quadrado ou Círculo.";
    }
    return;
  }
  const groups = new Map();
  for (const w of selectedWords) {
    const key = `${w.block}:${w.line}`;
    if (!groups.has(key)) {
      groups.set(key, { x0: w.x, y0: w.y, x1: w.x + w.width, y1: w.y + w.height });
    } else {
      const box = groups.get(key);
      box.x0 = Math.min(box.x0, w.x);
      box.y0 = Math.min(box.y0, w.y);
      box.x1 = Math.max(box.x1, w.x + w.width);
      box.y1 = Math.max(box.y1, w.y + w.height);
    }
  }
  for (const box of groups.values()) {
    const padX = 0.002;
    const padY = 0.002;
    addRedactItem({
      shape: "rect",
      x: box.x0 - padX,
      y: box.y0 - padY,
      width: (box.x1 - box.x0) + padX * 2,
      height: (box.y1 - box.y0) + padY * 2,
    });
  }
}

function commitRedactShapeDraw(shape, startPt, endPt) {
  const w = Math.abs(endPt.x - startPt.x);
  const h = Math.abs(endPt.y - startPt.y);
  if (w >= 0.015 || h >= 0.015) {
    addRedactItem({
      shape,
      x: Math.min(startPt.x, endPt.x),
      y: Math.min(startPt.y, endPt.y),
      width: Math.max(0.018, w),
      height: Math.max(0.018, h),
    });
    return;
  }
  const meta = redactState.pagesInfo[redactState.page - 1] || { width: 595, height: 842 };
  const defW = shape === "circle" ? 0.11 : 0.18;
  const defH = shape === "circle" ? Math.max(0.03, defW * (meta.width / Math.max(1, meta.height))) : 0.045;
  addRedactItem({
    shape,
    x: endPt.x - defW / 2,
    y: endPt.y - defH / 2,
    width: defW,
    height: defH,
  });
}

function renderRedactOverlays() {
  if (!redactState) return;
  const layer = $("redact-overlays");
  layer.replaceChildren();

  for (const item of redactState.placements) {
    if (item.page !== redactState.page) continue;
    const el = document.createElement("div");
    el.className = "redact-overlay";
    if (item.shape === "circle") el.classList.add("circle");
    el.classList.toggle("active", item.id === redactState.activeId);
    el.dataset.id = String(item.id);
    el.style.left = `${item.x * 100}%`;
    el.style.top = `${item.y * 100}%`;
    el.style.width = `${item.width * 100}%`;
    el.style.height = `${item.height * 100}%`;

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "sig-remove";
    removeBtn.textContent = "×";
    removeBtn.setAttribute("aria-label", "Remover marcação");

    const resizeHandle = document.createElement("span");
    resizeHandle.className = "sig-resize";

    el.append(removeBtn, resizeHandle);
    layer.append(el);
  }

  if (redactDrag && redactDrag.kind === "draw") {
    const draft = document.createElement("div");
    draft.className = `redact-draft ${redactDrag.shape === "circle" ? "circle" : ""}`;
    const x0 = Math.min(redactDrag.startPt.x, redactDrag.currentPt.x);
    const y0 = Math.min(redactDrag.startPt.y, redactDrag.currentPt.y);
    const w = Math.abs(redactDrag.currentPt.x - redactDrag.startPt.x);
    const h = Math.abs(redactDrag.currentPt.y - redactDrag.startPt.y);
    draft.style.left = `${x0 * 100}%`;
    draft.style.top = `${y0 * 100}%`;
    draft.style.width = `${Math.max(0.005, w) * 100}%`;
    draft.style.height = `${Math.max(0.005, h) * 100}%`;
    layer.append(draft);
  } else if (redactDrag && redactDrag.kind === "select-text") {
    for (const w of redactDrag.selectedWords) {
      const mark = document.createElement("div");
      mark.className = "redact-word-preview";
      mark.style.left = `${w.x * 100}%`;
      mark.style.top = `${w.y * 100}%`;
      mark.style.width = `${w.width * 100}%`;
      mark.style.height = `${w.height * 100}%`;
      layer.append(mark);
    }
  }

  const total = redactState.placements.length;
  $("redact-count").textContent = total === 1 ? "1 marcação" : `${total} marcações`;
  $("redact-remove").disabled = redactState.activeId === null;
}

// ----- crop form & interactive crop ruler viewer -----

function defaultCropBox(meta = { width: 595, height: 842 }) {
  const marginPt = 10 * (72 / 25.4);
  const mx = Math.max(0.03, Math.min(0.15, marginPt / Math.max(1, meta.width)));
  const my = Math.max(0.03, Math.min(0.15, marginPt / Math.max(1, meta.height)));
  return { x: mx, y: my, width: 1 - 2 * mx, height: 1 - 2 * my };
}

function organizeOpCfg(opId = state.op?.id) {
  return ORGANIZE_VIEWER_OPS[opId] || ORGANIZE_VIEWER_OPS.organize_pages;
}

function renderOrganizeForm(box, fields) {
  const cfg = organizeOpCfg();
  const map = Object.fromEntries(fields.map((f) => [f.key, f]));
  const specField = map[cfg.fieldKey];
  organizeState = {
    opId: state.op?.id || "organize_pages",
    kind: cfg.kind,
    action: cfg.action,
    fieldKey: cfg.fieldKey,
    mode: map.mode?.value === "Manual" ? "Manual" : "Automático",
    specValue: specField?.value || "",
    splitMode: map.split_mode?.value || "Automático",
    name: map.name?.value || "organizado.pdf",
    pages: [],
    activeIndex: 0,
    zoom: 1.0,
    dragIndex: null,
  };

  const autoGroup = document.createElement("div");
  const syncOrganizeForm = () => {
    const isManual = organizeState.mode === "Manual";
    autoGroup.classList.toggle("hidden", isManual);
    $("form-submit").textContent = isManual ? "Abrir organizador" : "Executar";
    updateOutputFieldBatchLabel(box, state.op);
    fit();
  };

  box.append(
    makeSegmented("Modo", ["Automático", "Manual"], organizeState.mode, (mode) => {
      organizeState.mode = mode;
      syncOrganizeForm();
    }),
  );

  if (map.split_mode) {
    const splitField = buildFieldElement(map.split_mode);
    const splitSelect = splitField.querySelector("select");
    if (splitSelect) {
      splitSelect.addEventListener("change", (e) => {
        organizeState.splitMode = e.target.value;
      });
    }
    box.append(splitField);
  }

  if (specField) {
    const fieldEl = buildFieldElement(specField);
    const input = fieldEl.querySelector("input");
    if (input) {
      input.addEventListener("input", (e) => {
        organizeState.specValue = e.target.value;
      });
    }
    autoGroup.append(fieldEl);
  }

  const nameField = buildFieldElement(map.name);
  const nameInput = nameField.querySelector("input");
  nameInput.addEventListener("input", (e) => {
    organizeState.name = e.target.value;
  });

  box.append(autoGroup, nameField);
  syncOrganizeForm();
}

function submitOrganizeForm() {
  $("error").textContent = "";
  if (!organizeState) return;
  const cfg = organizeOpCfg(organizeState.opId);
  syncCheckedPaths();
  if (!state.paths.length) {
    $("error").textContent = "Marque ao menos um arquivo.";
    return;
  }
  if (!organizeState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  if (organizeState.mode === "Manual") {
    openOrganizeViewer();
    return;
  }
  if (!organizeState.specValue.trim()) {
    $("error").textContent = `Informe os itens (${cfg.plural}) desejados.`;
    return;
  }
  const values = {
    mode: "Automático",
    name: organizeState.name.trim(),
  };
  values[cfg.fieldKey] = organizeState.specValue.trim();
  if (cfg.kind === "docx") values.split_mode = organizeState.splitMode || "Automático";
  runOperation(values);
}

function setOrganizeZoom(nextZoom) {
  if (!organizeState) return;
  organizeState.zoom = clampZoom(nextZoom);
  updateZoomUi("organize", organizeState.zoom);
  if (organizeState.kind !== "pdf") {
    const frame = $("organize-frame");
    if (frame) {
      frame.style.width = "100%";
      frame.style.height = "100%";
      frame.style.transform = "none";
      frame.style.zoom = String(organizeState.zoom);
    }
    return;
  }
  const img = $("organize-img");
  if (!img || !img.naturalWidth) return;
  const stage = $("organize-stage");
  const availW = Math.max(180, stage.clientWidth - 28);
  const availH = Math.max(180, stage.clientHeight - 28);
  const baseScale = Math.min(availW / img.naturalWidth, availH / img.naturalHeight, 1.8);
  const w = Math.max(80, Math.round(img.naturalWidth * baseScale * organizeState.zoom));
  const h = Math.max(80, Math.round(img.naturalHeight * baseScale * organizeState.zoom));
  const pageEl = $("organize-page");
  pageEl.style.width = `${w}px`;
  pageEl.style.height = `${h}px`;
}

async function selectOrganizePage(index) {
  if (!organizeState || !organizeState.pages.length) return;
  const cfg = organizeOpCfg(organizeState.opId);
  const clamped = Math.max(0, Math.min(organizeState.pages.length - 1, index));
  organizeState.activeIndex = clamped;
  const entry = organizeState.pages[clamped];
  const total = organizeState.pages.length;
  $("organize-page-label").textContent = `${cfg.singular} ${clamped + 1} / ${total}` + (entry.title ? ` — ${entry.title}` : ` (orig. ${entry.page})`);
  $("organize-prev").disabled = clamped === 0;
  $("organize-next").disabled = clamped === total - 1;

  for (const cardEl of $("organize-list").querySelectorAll(".organize-page-card")) {
    cardEl.classList.toggle("active", Number(cardEl.dataset.index) === clamped);
  }

  const pageBox = $("organize-page");
  const frame = $("organize-frame");
  if (organizeState.kind !== "pdf") {
    pageBox?.classList.add("hidden");
    if (frame) {
      frame.classList.remove("hidden");
      frame.srcdoc = injectViewerTextScale(entry.html || "");
      setOrganizeZoom(organizeState.zoom);
    }
    return;
  }

  frame?.classList.add("hidden");
  pageBox?.classList.remove("hidden");
  try {
    const rendered = await api.pdf_page_image(state.paths[0], entry.page, 900);
    if (!organizeState || organizeState.activeIndex !== clamped) return;
    const img = $("organize-img");
    img.onload = () => setOrganizeZoom(organizeState.zoom);
    img.src = rendered.src;
  } catch (err) {
    $("organize-error").textContent = err.message || String(err);
  }
}

function updateOrganizeCounts() {
  if (!organizeState) return;
  const cfg = organizeOpCfg(organizeState.opId);
  const total = organizeState.pages.length;
  const included = organizeState.pages.filter((p) => p.included).length;
  const removed = total - included;
  $("organize-count").textContent = `${included} / ${total}`;
  $("organize-sidebar-count").textContent = cfg.action === "remove"
    ? `${removed} para remover`
    : `${included} incluídas`;
  const disabled = cfg.action === "remove"
    ? (removed === 0 || included === 0)
    : included === 0;
  $("organize-viewer-apply").disabled = disabled;
}

function renderOrganizeList() {
  if (!organizeState) return;
  const cfg = organizeOpCfg(organizeState.opId);
  const canReorder = cfg.action === "reorder";
  const list = $("organize-list");
  list.replaceChildren();

  let outPos = 0;
  organizeState.pages.forEach((entry, idx) => {
    const isIncluded = Boolean(entry.included);
    if (isIncluded) outPos += 1;
    const displayPos = outPos;

    const cardEl = document.createElement("div");
    cardEl.className = "organize-page-card";
    cardEl.classList.toggle("active", idx === organizeState.activeIndex);
    cardEl.classList.toggle("excluded", !isIncluded);
    cardEl.dataset.index = String(idx);
    cardEl.draggable = canReorder;

    const check = document.createElement("input");
    check.type = "checkbox";
    check.className = "organize-page-check";
    check.checked = isIncluded;
    check.title = isIncluded ? "Desmarcar para excluir" : "Marcar para manter";
    check.setAttribute("aria-label", `Manter ${cfg.singular.toLowerCase()} ${entry.page}`);
    check.addEventListener("click", (e) => e.stopPropagation());
    check.addEventListener("change", () => {
      entry.included = check.checked;
      $("organize-error").textContent = "";
      renderOrganizeList();
    });

    const thumbWrap = document.createElement("div");
    thumbWrap.className = "organize-thumb-wrap";
    if (organizeState.kind === "pdf") {
      const sheet = document.createElement("div");
      sheet.className = "organize-thumb-sheet";
      const img = document.createElement("img");
      img.src = entry.src;
      img.alt = `Página ${entry.page}`;
      img.draggable = false;
      sheet.append(img, check);
      thumbWrap.append(sheet);
    } else if (organizeState.kind === "docx" || organizeState.kind === "pptx") {
      const sheet = document.createElement("div");
      sheet.className = "organize-mini-sheet";
      if (organizeState.kind === "pptx") sheet.classList.add("is-slide");
      const miniFrame = document.createElement("iframe");
      miniFrame.className = "organize-mini-frame";
      miniFrame.setAttribute("sandbox", "");
      miniFrame.setAttribute("tabindex", "-1");
      miniFrame.setAttribute("scrolling", "no");
      miniFrame.title = entry.title || `${cfg.singular} ${entry.page}`;
      miniFrame.srcdoc = entry.html || "";
      sheet.append(miniFrame, check);
      thumbWrap.append(sheet);
    } else {
      const box = document.createElement("div");
      box.className = "organize-item-thumb";
      const t = document.createElement("div");
      t.className = "organize-item-thumb-title";
      t.textContent = entry.title || `${cfg.singular} ${entry.page}`;
      box.append(t);
      if (entry.summary) {
        const sub = document.createElement("div");
        sub.className = "organize-item-thumb-sub";
        sub.textContent = entry.summary;
        box.append(sub);
      }
      box.style.position = "relative";
      box.append(check);
      thumbWrap.append(box);
    }

    const meta = document.createElement("div");
    meta.className = "organize-page-meta";
    const posSpan = document.createElement("span");
    posSpan.className = "organize-page-pos";
    posSpan.textContent = isIncluded
      ? (canReorder ? `#${displayPos}` : "Manter")
      : (cfg.action === "remove" ? "Remover" : "Excluída");
    const origSpan = document.createElement("span");
    origSpan.textContent = `${cfg.singular.toLowerCase().slice(0, 4)}. ${entry.page}`;
    meta.append(posSpan, origSpan);

    if (canReorder) {
      const arrows = document.createElement("div");
      arrows.className = "organize-card-arrows";
      const upBtn = document.createElement("button");
      upBtn.type = "button";
      upBtn.className = "file-manager-mini-btn fa file-manager-arrow-btn";
      setIcon(upBtn, "caret-up");
      upBtn.title = "Mover para cima";
      upBtn.setAttribute("aria-label", "Mover para cima");
      upBtn.disabled = idx === 0;
      upBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (idx <= 0) return;
        const [moved] = organizeState.pages.splice(idx, 1);
        organizeState.pages.splice(idx - 1, 0, moved);
        if (organizeState.activeIndex === idx) organizeState.activeIndex = idx - 1;
        else if (organizeState.activeIndex === idx - 1) organizeState.activeIndex = idx;
        renderOrganizeList();
        selectOrganizePage(organizeState.activeIndex);
      });
      const downBtn = document.createElement("button");
      downBtn.type = "button";
      downBtn.className = "file-manager-mini-btn fa file-manager-arrow-btn";
      setIcon(downBtn, "caret-down");
      downBtn.title = "Mover para baixo";
      downBtn.setAttribute("aria-label", "Mover para baixo");
      downBtn.disabled = idx === organizeState.pages.length - 1;
      downBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (idx >= organizeState.pages.length - 1) return;
        const [moved] = organizeState.pages.splice(idx, 1);
        organizeState.pages.splice(idx + 1, 0, moved);
        if (organizeState.activeIndex === idx) organizeState.activeIndex = idx + 1;
        else if (organizeState.activeIndex === idx + 1) organizeState.activeIndex = idx;
        renderOrganizeList();
        selectOrganizePage(organizeState.activeIndex);
      });
      arrows.append(upBtn, downBtn);
      meta.append(arrows);

      cardEl.addEventListener("dragstart", (e) => {
        organizeState.dragIndex = idx;
        cardEl.classList.add("dragging");
        if (e.dataTransfer) {
          e.dataTransfer.effectAllowed = "move";
          e.dataTransfer.setData("text/plain", String(idx));
        }
      });
      cardEl.addEventListener("dragend", () => {
        organizeState.dragIndex = null;
        cardEl.classList.remove("dragging");
        for (const el of list.querySelectorAll(".drop-before,.drop-after")) {
          el.classList.remove("drop-before", "drop-after");
        }
      });
      cardEl.addEventListener("dragover", (e) => {
        if (organizeState.dragIndex === null || organizeState.dragIndex === idx) return;
        e.preventDefault();
        const rect = cardEl.getBoundingClientRect();
        const after = e.clientY > rect.top + rect.height / 2;
        cardEl.classList.toggle("drop-before", !after);
        cardEl.classList.toggle("drop-after", after);
      });
      cardEl.addEventListener("dragleave", () => {
        cardEl.classList.remove("drop-before", "drop-after");
      });
      cardEl.addEventListener("drop", (e) => {
        if (organizeState.dragIndex === null || organizeState.dragIndex === idx) return;
        e.preventDefault();
        const fromIdx = organizeState.dragIndex;
        const rect = cardEl.getBoundingClientRect();
        const after = e.clientY > rect.top + rect.height / 2;
        const activePageObj = organizeState.pages[organizeState.activeIndex];
        const [moved] = organizeState.pages.splice(fromIdx, 1);
        let target = idx + (after ? 1 : 0);
        if (fromIdx < target) target -= 1;
        target = Math.max(0, Math.min(organizeState.pages.length, target));
        organizeState.pages.splice(target, 0, moved);
        organizeState.activeIndex = organizeState.pages.indexOf(activePageObj);
        organizeState.dragIndex = null;
        renderOrganizeList();
        selectOrganizePage(organizeState.activeIndex);
      });
    }

    cardEl.addEventListener("click", () => selectOrganizePage(idx));
    cardEl.append(thumbWrap, meta);
    list.append(cardEl);
  });
  updateOrganizeCounts();
}

async function openOrganizeViewer() {
  if (!organizeState) return;
  const cfg = organizeOpCfg(organizeState.opId);
  $("error").textContent = "";
  $("organize-error").textContent = "";
  if (!ensureSingleFileForManualViewer()) return;

  try {
    if (cfg.kind === "pdf") {
      const thumbs = await api.pdf_thumbnails(state.paths[0], 180);
      if (!thumbs?.pages?.length) throw new Error("O PDF não possui páginas para organizar.");
      organizeState.pages = thumbs.pages.map((item) => ({
        page: item.page, src: item.src, width: item.width, height: item.height, included: true,
      }));
    } else if (cfg.kind === "pptx") {
      const data = await api.pptx_slides_preview(state.paths[0]);
      if (!data?.slides?.length) throw new Error("A apresentação não possui slides.");
      organizeState.pages = data.slides.map((item) => ({
        page: item.index, title: item.title, html: item.html, included: true,
      }));
    } else if (cfg.kind === "docx") {
      const data = await api.docx_sections_preview(state.paths[0], organizeState.splitMode || "Automático");
      if (!data?.sections?.length) throw new Error("O documento Word está vazio.");
      organizeState.pages = data.sections.map((item) => ({
        page: item.index, title: item.title, summary: item.summary, html: item.html, included: true,
      }));
    } else if (cfg.kind === "xlsx") {
      const data = await api.xlsx_sheets_preview(state.paths[0]);
      if (!data?.sheets?.length) throw new Error("A planilha não possui abas.");
      organizeState.pages = data.sheets.map((item) => ({
        page: item.index, title: item.title, html: item.html, included: true,
      }));
    }
  } catch (err) {
    $("error").textContent = err.message || String(err);
    return;
  }

  organizeState.activeIndex = 0;
  organizeState.zoom = 1.0;
  const splitSel = $("organize-split-mode");
  if (splitSel) {
    if (cfg.kind === "docx") {
      const splitField = (state.op?.fields || []).find((f) => f.key === "split_mode");
      const opts = splitField?.options || ["Automático", "Páginas do Word", "Quebra de página", "Quebra de seção", "Título 1", "Título 2", "Título 3", "Qualquer título (1-3)", "Por tabela", "Por parágrafo", "Linha em branco"];
      splitSel.replaceChildren();
      for (const opt of opts) {
        const o = document.createElement("option");
        o.value = opt;
        o.textContent = opt;
        splitSel.append(o);
      }
      splitSel.value = organizeState.splitMode || "Automático";
      splitSel.classList.remove("hidden");
    } else {
      splitSel.classList.add("hidden");
    }
    enhanceSelect(splitSel, { inline: true });
    syncEnhancedSelect(splitSel);
  }
  $("organize-sidebar-title").textContent = cfg.sidebarTitle;
  $("organize-tip").textContent = cfg.tip;
  $("organize-viewer-apply").textContent = cfg.applyLabel;
  $("organize-invert").classList.toggle("hidden", cfg.action !== "reorder");

  setIcon($("organize-prev"), "chevron-left");
  setIcon($("organize-next"), "chevron-right");
  renderOrganizeList();
  card.classList.add("viewer-mode");
  await api.fit_viewer(960, 620);
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("organize-viewer");
  await selectOrganizePage(0);
}

function exitOrganizeViewer() {
  if (pipelineReturnPending) {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

function renderCropForm(box, fields) {
  const map = Object.fromEntries(fields.map((field) => [field.key, field]));
  cropState = {
    mode: map.mode?.value || "Automático",
    margins: map.margins?.value || "10, 10, 10, 10",
    pages: map.pages?.value || "",
    name: map.name.value,
    page: 1,
    pageCount: 1,
    pagesInfo: [],
    zoom: 1.0,
    applyAll: true,
    allBox: defaultCropBox(),
    perPage: {},
  };

  const marginsField = buildFieldElement(map.margins);
  const marginsInput = marginsField.querySelector("input");
  marginsInput.addEventListener("input", (event) => {
    cropState.margins = event.target.value;
  });

  const syncCropForm = () => {
    const isManual = cropState.mode === "Manual";
    marginsField.classList.toggle("hidden", isManual);
    $("form-submit").textContent = isManual ? "Abrir visualizador" : "Executar";
    fit();
  };

  box.append(
    makeSegmented("Modo de corte", ["Automático", "Manual"], cropState.mode, (mode) => {
      cropState.mode = mode;
      syncCropForm();
    }),
    marginsField,
  );

  const pagesField = buildFieldElement(map.pages);
  const pagesInput = pagesField.querySelector("input");
  pagesInput.addEventListener("input", (event) => {
    cropState.pages = event.target.value;
  });
  const nameField = buildFieldElement(map.name);
  const nameInput = nameField.querySelector("input");
  nameInput.addEventListener("input", (event) => {
    cropState.name = event.target.value;
  });
  cropState.syncInputs = () => {
    cropState.margins = marginsInput.value;
    cropState.pages = pagesInput.value;
    cropState.name = nameInput.value;
  };
  box.append(pagesField, nameField);
  syncCropForm();
}

function submitCropForm() {
  $("error").textContent = "";
  if (cropState.syncInputs) cropState.syncInputs();
  if (!cropState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  if (cropState.mode === "Manual") {
    openCropViewer();
    return;
  }
  if (!cropState.margins.trim()) {
    $("error").textContent = "Informe as margens a cortar.";
    return;
  }
  runOperation({
    mode: "Automático",
    margins: cropState.margins,
    pages: cropState.pages,
    name: cropState.name,
  });
}

function activeCropBox() {
  if (!cropState) return defaultCropBox();
  if (cropState.applyAll) return cropState.allBox;
  if (!cropState.perPage[cropState.page]) {
    cropState.perPage[cropState.page] = { ...cropState.allBox };
  }
  return cropState.perPage[cropState.page];
}

async function openCropViewer() {
  $("error").textContent = "";
  if (!ensureSingleFileForManualViewer()) return;
  let info;
  try {
    info = await api.pdf_info(state.paths[0]);
  } catch (error) {
    $("error").textContent = error.message || String(error);
    return;
  }
  cropState.pageCount = info.page_count;
  cropState.pagesInfo = info.pages;
  cropState.page = 1;
  cropState.zoom = 1.0;
  cropState.applyAll = true;
  cropState.allBox = defaultCropBox(info.pages[0]);
  cropState.perPage = {};
  $("crop-all-pages").checked = true;
  updateZoomUi("crop", 1.0);

  card.classList.add("viewer-mode");
  await api.fit_viewer(null);
  setHeader("Recortar PDF", state.op.color, { back: true, depth: operationDepth() });
  showView("crop-viewer");
  $("crop-error").textContent = "";
  await loadCropPage(1);
}

function exitCropViewer() {
  cropDrag = null;
  if (pipelineReturnPending) {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

async function loadCropPage(pageNumber) {
  if (!cropState) return;
  const clamped = Math.max(1, Math.min(cropState.pageCount, pageNumber));
  cropState.page = clamped;
  $("crop-page-label").textContent = `Página ${clamped} / ${cropState.pageCount}`;
  $("crop-prev").disabled = clamped <= 1;
  $("crop-next").disabled = clamped >= cropState.pageCount;

  const maxW = Math.round(Math.min(2400, 900 * Math.max(1, cropState.zoom || 1)));
  const pageData = await api.pdf_page_image(state.paths[0], clamped, maxW);
  const img = $("crop-img");
  await new Promise((resolve) => {
    img.onload = resolve;
    img.src = pageData.src;
  });
  layoutCropPage();
  renderCropOverlay();
}

function layoutCropPage() {
  if (!cropState || state.view !== "crop-viewer") return;
  const meta = cropState.pagesInfo[cropState.page - 1];
  if (!meta) return;
  layoutZoomedPdfPage("crop-stage", "crop-page", meta, cropState.zoom || 1);
}

function setCropZoom(nextZoom) {
  if (!cropState) return;
  cropState.zoom = clampZoom(nextZoom);
  updateZoomUi("crop", cropState.zoom);
  layoutCropPage();
  renderCropOverlay();
  if (cropState.zoom > 1.05) {
    schedulePdfZoomImageRefresh(
      "crop-img", cropState.page, cropState.zoom, cropState.pagesInfo[cropState.page - 1],
    );
  }
}

function renderCropOverlay() {
  if (!cropState) return;
  const layer = $("crop-overlays");
  layer.replaceChildren();
  const box = activeCropBox();

  const el = document.createElement("div");
  el.className = "crop-box";
  el.style.left = `${box.x * 100}%`;
  el.style.top = `${box.y * 100}%`;
  el.style.width = `${box.width * 100}%`;
  el.style.height = `${box.height * 100}%`;

  for (const edge of ["n", "s", "w", "e"]) {
    const bar = document.createElement("span");
    bar.className = `crop-edge ${edge}`;
    bar.dataset.dir = edge;
    el.append(bar);
  }
  for (const corner of ["nw", "ne", "sw", "se"]) {
    const handle = document.createElement("span");
    handle.className = `crop-handle ${corner}`;
    handle.dataset.dir = corner;
    el.append(handle);
  }
  layer.append(el);

  const meta = cropState.pagesInfo[cropState.page - 1] || { width: 595, height: 842 };
  const PT_TO_MM = 25.4 / 72;
  const leftMm = Math.round(box.x * meta.width * PT_TO_MM);
  const rightMm = Math.round(Math.max(0, (1 - box.x - box.width) * meta.width * PT_TO_MM));
  const topMm = Math.round(box.y * meta.height * PT_TO_MM);
  const bottomMm = Math.round(Math.max(0, (1 - box.y - box.height) * meta.height * PT_TO_MM));
  $("crop-dims").textContent = `E:${leftMm} D:${rightMm} S:${topMm} I:${bottomMm} mm`;
}

function updateCropBoxFromDrag(dir, startBox, dx, dy) {
  const MIN = 0.04;
  let x0 = startBox.x;
  let y0 = startBox.y;
  let x1 = startBox.x + startBox.width;
  let y1 = startBox.y + startBox.height;

  if (dir === "move") {
    const nx = Math.max(0, Math.min(1 - startBox.width, startBox.x + dx));
    const ny = Math.max(0, Math.min(1 - startBox.height, startBox.y + dy));
    return { x: nx, y: ny, width: startBox.width, height: startBox.height };
  }
  if (dir.includes("w")) x0 = Math.max(0, Math.min(x1 - MIN, startBox.x + dx));
  if (dir.includes("e")) x1 = Math.min(1, Math.max(x0 + MIN, startBox.x + startBox.width + dx));
  if (dir.includes("n")) y0 = Math.max(0, Math.min(y1 - MIN, startBox.y + dy));
  if (dir.includes("s")) y1 = Math.min(1, Math.max(y0 + MIN, startBox.y + startBox.height + dy));
  return { x: x0, y: y0, width: x1 - x0, height: y1 - y0 };
}

// ----- interactive image editor (crop + rotate/flip + resize preview) -----

const IMAGE_CROP_RATIOS = {
  free: null,
  "1:1": 1,
  "4:3": 4 / 3,
  "16:9": 16 / 9,
  "3:4": 3 / 4,
  "9:16": 9 / 16,
};

function defaultImageCropBox(enabled = true) {
  return enabled
    ? { x: 0.08, y: 0.08, width: 0.84, height: 0.84 }
    : { x: 0, y: 0, width: 1, height: 1 };
}

function renderImageToolForm(op, box, fields) {
  const map = Object.fromEntries(fields.map((field) => [field.key, field]));
  imageEditState = {
    opId: op.id,
    mode: "Manual",
    index: 0,
    zoom: 1.0,
    cropEnabled: op.id === "image_crop",
    previewResult: false,
    cropRatio: "free",
    cropBox: defaultImageCropBox(op.id === "image_crop"),
    rotateDeg: op.id === "image_rotate" ? 90 : 0,
    flipH: false,
    flipV: false,
    width: map.width?.value || "",
    height: map.height?.value || "",
    keepAspect: (map.keep_aspect?.value || "Sim") !== "Não",
    transform: map.transform?.value || "90° horário",
    margins: map.margins?.value || "10, 10, 10, 10",
    aspectRatio: map.aspect_ratio?.value || "Livre",
    name: map.name.value,
    loaded: {},
  };

  const autoGroup = document.createElement("div");
  const builtAuto = [];
  for (const field of fields) {
    if (field.key === "name") continue;
    const el = buildFieldElement(field);
    autoGroup.append(el);
    builtAuto.push([field.key, el]);
  }
  const nameField = buildFieldElement(map.name);

  const syncAutoValues = () => {
    for (const [key, el] of builtAuto) {
      const ctrl = el.querySelector(`[data-key="${key}"]`);
      if (!ctrl) continue;
      if (key === "keep_aspect") imageEditState.keepAspect = ctrl.value !== "Não";
      else if (key === "aspect_ratio") imageEditState.aspectRatio = ctrl.value || "Livre";
      else imageEditState[key] = ctrl.value;
    }
    const nameInp = nameField.querySelector("input");
    if (nameInp) imageEditState.name = nameInp.value;
  };
  imageEditState.syncInputs = syncAutoValues;

  for (const [key, el] of builtAuto) {
    const ctrl = el.querySelector(`[data-key="${key}"]`);
    if (ctrl) ctrl.addEventListener("input", syncAutoValues);
    if (ctrl) ctrl.addEventListener("change", syncAutoValues);
  }

  const syncImageMode = () => {
    const isManual = imageEditState.mode === "Manual";
    autoGroup.classList.toggle("hidden", isManual);
    $("form-submit").textContent = isManual ? "Abrir visualizador" : "Executar";
    fit();
  };

  box.append(
    makeSegmented("Modo de edição", ["Automático", "Manual"], imageEditState.mode, (mode) => {
      imageEditState.mode = mode;
      syncImageMode();
    }),
    autoGroup,
    nameField,
  );
  syncImageMode();
}

function submitImageToolForm() {
  $("error").textContent = "";
  if (!imageEditState) return;
  if (imageEditState.syncInputs) imageEditState.syncInputs();
  if (!imageEditState.name.trim()) {
    $("error").textContent = "Informe o nome do arquivo.";
    return;
  }
  if (imageEditState.mode === "Manual") {
    if (imageEditState.opId === "image_rotate") {
      const t = imageEditState.transform || "90° horário";
      imageEditState.rotateDeg = t === "90° horário" ? 90 : t === "90° anti-horário" ? 270 : t === "180°" ? 180 : 0;
      imageEditState.flipH = t === "Espelhar horizontal";
      imageEditState.flipV = t === "Espelhar vertical";
    }
    if (imageEditState.opId === "image_resize" && imageEditState.aspectRatio && imageEditState.aspectRatio !== "Livre") {
      if (Object.hasOwn(IMAGE_CROP_RATIOS, imageEditState.aspectRatio)) {
        imageEditState.cropRatio = imageEditState.aspectRatio;
        imageEditState.cropEnabled = true;
      }
    }
    openImageEditor();
    return;
  }
  const values = { name: imageEditState.name };
  if (imageEditState.opId === "image_crop") {
    if (!String(imageEditState.margins || "").trim()) {
      $("error").textContent = "Informe as margens de corte em %.";
      return;
    }
    values.margins = imageEditState.margins;
  } else if (imageEditState.opId === "image_resize") {
    values.aspect_ratio = imageEditState.aspectRatio || "Livre";
    values.width = imageEditState.width || "";
    values.height = imageEditState.height || "";
    values.keep_aspect = imageEditState.keepAspect ? "Sim" : "Não";
  } else if (imageEditState.opId === "image_rotate") {
    values.transform = imageEditState.transform || "90° horário";
  }
  runOperation(values);
}

function currentImageTotalAngle() {
  if (!imageEditState) return 0;
  return (((Number(imageEditState.rotateDeg) || 0) % 360) + 360) % 360;
}

function currentRotatedImageDims(meta) {
  const natW = Math.max(1, meta?.width || 1);
  const natH = Math.max(1, meta?.height || 1);
  const deg = currentImageTotalAngle();
  const rad = (deg * Math.PI) / 180;
  const c = Math.abs(Math.cos(rad));
  const s = Math.abs(Math.sin(rad));
  return {
    origW: natW,
    origH: natH,
    rotW: Math.max(1, Math.round(natW * c + natH * s)),
    rotH: Math.max(1, Math.round(natW * s + natH * c)),
  };
}

function currentCroppedImageDims(meta) {
  const { origW, origH, rotW, rotH } = currentRotatedImageDims(meta);
  const box = imageEditState?.cropEnabled ? imageEditState.cropBox : { x: 0, y: 0, width: 1, height: 1 };
  const cropW = Math.max(1, Math.round(box.width * rotW));
  const cropH = Math.max(1, Math.round(box.height * rotH));
  const reqW = parseInt(String(imageEditState?.width || ""), 10) || 0;
  const reqH = parseInt(String(imageEditState?.height || ""), 10) || 0;
  let outW = cropW;
  let outH = cropH;
  if (reqW > 0 && reqH > 0) {
    if (imageEditState?.keepAspect) {
      const scale = Math.min(reqW / cropW, reqH / cropH);
      outW = Math.max(1, Math.round(cropW * scale));
      outH = Math.max(1, Math.round(cropH * scale));
    } else {
      outW = reqW;
      outH = reqH;
    }
  } else if (reqW > 0) {
    outW = reqW;
    outH = Math.max(1, Math.round(cropH * (reqW / cropW)));
  } else if (reqH > 0) {
    outH = reqH;
    outW = Math.max(1, Math.round(cropW * (reqH / cropH)));
  }
  return { origW, origH, rotW, rotH, cropW, cropH, outW, outH };
}

function applyImageCropAspectBox(ratioKey, rotW, rotH) {
  if (!imageEditState) return;
  imageEditState.cropRatio = ratioKey;
  for (const btn of document.querySelectorAll(".img-ratio-btn")) {
    btn.classList.toggle("active", btn.dataset.ratio === ratioKey);
  }
  const ratio = IMAGE_CROP_RATIOS[ratioKey];
  if (!ratio || !rotW || !rotH) return;
  const box = imageEditState.cropBox;
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  const targetNormRatio = ratio * (rotH / rotW);
  let w = box.width;
  let h = w / targetNormRatio;
  if (h > 0.92) {
    h = 0.92;
    w = h * targetNormRatio;
  }
  if (w > 0.92) {
    w = 0.92;
    h = w / targetNormRatio;
  }
  const nx = Math.max(0, Math.min(1 - w, cx - w / 2));
  const ny = Math.max(0, Math.min(1 - h, cy - h / 2));
  imageEditState.cropBox = { x: nx, y: ny, width: w, height: h };
}

function updateImageBoxWithAspect(dir, startBox, dx, dy, rotW, rotH, ratioKey) {
  const ratio = IMAGE_CROP_RATIOS[ratioKey];
  if (!ratio || dir === "move") {
    return updateCropBoxFromDrag(dir, startBox, dx, dy);
  }
  const normRatio = ratio * (rotH / Math.max(1, rotW));
  const MIN = 0.05;
  let x0 = startBox.x;
  let y0 = startBox.y;
  let x1 = startBox.x + startBox.width;
  let y1 = startBox.y + startBox.height;

  if (dir === "e" || dir === "w") {
    if (dir === "w") x0 = Math.max(0, Math.min(x1 - MIN, startBox.x + dx));
    else x1 = Math.min(1, Math.max(x0 + MIN, startBox.x + startBox.width + dx));
    const w = x1 - x0;
    const h = Math.min(1, Math.max(MIN, w / normRatio));
    const cy = (y0 + y1) / 2;
    y0 = Math.max(0, Math.min(1 - h, cy - h / 2));
    y1 = y0 + h;
    const actualW = Math.min(w, (y1 - y0) * normRatio);
    if (dir === "w") x0 = x1 - actualW;
    else x1 = x0 + actualW;
    return { x: x0, y: y0, width: x1 - x0, height: y1 - y0 };
  }
  if (dir === "n" || dir === "s") {
    if (dir === "n") y0 = Math.max(0, Math.min(y1 - MIN, startBox.y + dy));
    else y1 = Math.min(1, Math.max(y0 + MIN, startBox.y + startBox.height + dy));
    const h = y1 - y0;
    const w = Math.min(1, Math.max(MIN, h * normRatio));
    const cx = (x0 + x1) / 2;
    x0 = Math.max(0, Math.min(1 - w, cx - w / 2));
    x1 = x0 + w;
    const actualH = Math.min(h, (x1 - x0) / normRatio);
    if (dir === "n") y0 = y1 - actualH;
    else y1 = y0 + actualH;
    return { x: x0, y: y0, width: x1 - x0, height: y1 - y0 };
  }
  // Corner drag: anchor opposite corner
  const anchorX = dir.includes("w") ? startBox.x + startBox.width : startBox.x;
  const anchorY = dir.includes("n") ? startBox.y + startBox.height : startBox.y;
  const rawW = dir.includes("w") ? anchorX - (startBox.x + dx) : (startBox.x + startBox.width + dx) - anchorX;
  const rawH = dir.includes("n") ? anchorY - (startBox.y + dy) : (startBox.y + startBox.height + dy) - anchorY;
  const maxW = dir.includes("w") ? anchorX : 1 - anchorX;
  const maxH = dir.includes("n") ? anchorY : 1 - anchorY;
  let w = Math.max(MIN, Math.min(maxW, Math.max(rawW, rawH * normRatio)));
  let h = w / normRatio;
  if (h > maxH) {
    h = maxH;
    w = h * normRatio;
  }
  return {
    x: dir.includes("w") ? anchorX - w : anchorX,
    y: dir.includes("n") ? anchorY - h : anchorY,
    width: w,
    height: h,
  };
}

function syncImageEditorToolbarUi() {
  if (!imageEditState) return;
  $("img-edit-crop-toggle").classList.toggle("active", Boolean(imageEditState.cropEnabled));
  $("img-edit-preview-toggle").classList.toggle("active", Boolean(imageEditState.previewResult));
  $("img-edit-flip-h").classList.toggle("active", Boolean(imageEditState.flipH));
  $("img-edit-flip-v").classList.toggle("active", Boolean(imageEditState.flipV));
  $("img-edit-aspect-lock").classList.toggle("active", Boolean(imageEditState.keepAspect));
  $("img-edit-aspect-lock").setAttribute("aria-pressed", String(Boolean(imageEditState.keepAspect)));
  $("img-edit-aspect-lock").title = imageEditState.keepAspect ? "Manter proporção (ligado)" : "Proporção livre (desligado)";
  setIcon($("img-edit-aspect-icon"), imageEditState.keepAspect ? "link" : "unlink");
  const deg = Math.round(Number(imageEditState.rotateDeg) || 0);
  $("img-edit-angle").value = String(deg);
  $("img-edit-angle-val").textContent = `${deg}°`;
  for (const btn of document.querySelectorAll(".img-ratio-btn")) {
    btn.classList.toggle("active", btn.dataset.ratio === (imageEditState.cropRatio || "free"));
  }
}

function renderImageEditorCanvasAndOverlay() {
  if (!imageEditState) return;
  const path = state.paths[imageEditState.index];
  const meta = imageEditState.loaded[path];
  if (!meta) return;

  const dims = currentCroppedImageDims(meta);
  const stage = $("img-edit-stage");
  const page = $("img-edit-page");
  const canvas = $("img-edit-canvas");
  const layer = $("img-edit-overlays");

  const zoom = imageEditState.zoom || 1;
  const isResultPreview = Boolean(imageEditState.previewResult);
  const displayW = isResultPreview ? dims.outW : dims.rotW;
  const displayH = isResultPreview ? dims.outH : dims.rotH;

  const availW = Math.max(240, stage.clientWidth - 20);
  const availH = Math.max(200, stage.clientHeight - 20);
  const baseScale = Math.min(availW / displayW, availH / displayH);
  const cssW = Math.max(60, Math.round(displayW * baseScale * zoom));
  const cssH = Math.max(60, Math.round(displayH * baseScale * zoom));

  page.style.width = `${cssW}px`;
  page.style.height = `${cssH}px`;
  page.classList.toggle("crop-inactive", isResultPreview || !imageEditState.cropEnabled);

  const dpr = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = Math.max(1, Math.round(cssW * dpr));
  canvas.height = Math.max(1, Math.round(cssH * dpr));
  canvas.style.width = `${cssW}px`;
  canvas.style.height = `${cssH}px`;

  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  // Offscreen rotated canvas guarantees WYSIWYG crop & aspect-preview rendering
  const rotCanvas = document.createElement("canvas");
  const previewScale = Math.min(1, 1400 / Math.max(dims.rotW, dims.rotH));
  rotCanvas.width = Math.max(1, Math.round(dims.rotW * previewScale));
  rotCanvas.height = Math.max(1, Math.round(dims.rotH * previewScale));
  const rctx = rotCanvas.getContext("2d");
  rctx.save();
  rctx.translate(rotCanvas.width / 2, rotCanvas.height / 2);
  rctx.rotate((currentImageTotalAngle() * Math.PI) / 180);
  rctx.scale(imageEditState.flipH ? -1 : 1, imageEditState.flipV ? -1 : 1);
  const drawW = dims.origW * previewScale;
  const drawH = dims.origH * previewScale;
  rctx.drawImage(meta.img, -drawW / 2, -drawH / 2, drawW, drawH);
  rctx.restore();

  if (isResultPreview) {
    const box = imageEditState.cropEnabled ? imageEditState.cropBox : { x: 0, y: 0, width: 1, height: 1 };
    const sx = box.x * rotCanvas.width;
    const sy = box.y * rotCanvas.height;
    const sw = Math.max(1, box.width * rotCanvas.width);
    const sh = Math.max(1, box.height * rotCanvas.height);
    ctx.drawImage(rotCanvas, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
  } else {
    ctx.drawImage(rotCanvas, 0, 0, canvas.width, canvas.height);
  }

  layer.replaceChildren();
  if (!isResultPreview && imageEditState.cropEnabled) {
    const box = imageEditState.cropBox;
    const el = document.createElement("div");
    el.className = "crop-box";
    el.style.left = `${box.x * 100}%`;
    el.style.top = `${box.y * 100}%`;
    el.style.width = `${box.width * 100}%`;
    el.style.height = `${box.height * 100}%`;
    for (const edge of ["n", "s", "w", "e"]) {
      const bar = document.createElement("span");
      bar.className = `crop-edge ${edge}`;
      bar.dataset.dir = edge;
      el.append(bar);
    }
    for (const corner of ["nw", "ne", "sw", "se"]) {
      const handle = document.createElement("span");
      handle.className = `crop-handle ${corner}`;
      handle.dataset.dir = corner;
      el.append(handle);
    }
    layer.append(el);
  }

  $("img-edit-dims").textContent =
    `Orig: ${dims.origW}×${dims.origH} • Corte: ${dims.cropW}×${dims.cropH} • Saída: ${dims.outW}×${dims.outH} px`;
  syncImageEditorToolbarUi();
}

function setImageEditorZoom(nextZoom) {
  if (!imageEditState) return;
  imageEditState.zoom = clampZoom(nextZoom);
  updateZoomUi("img-edit", imageEditState.zoom);
  renderImageEditorCanvasAndOverlay();
}

async function loadImageEditorPreview(index) {
  if (!imageEditState) return;
  const count = state.paths.length;
  const clamped = Math.max(0, Math.min(count - 1, index));
  imageEditState.index = clamped;
  const path = state.paths[clamped];

  $("img-edit-nav").classList.toggle("hidden", count <= 1);
  $("img-edit-prev").disabled = clamped <= 0;
  $("img-edit-next").disabled = clamped >= count - 1;
  $("img-edit-file-label").textContent = `${clamped + 1} / ${count}`;

  if (!imageEditState.loaded[path]) {
    const data = await api.image_preview(path, 1400);
    const img = new Image();
    await new Promise((resolve, reject) => {
      img.onload = resolve;
      img.onerror = reject;
      img.src = data.src;
    });
    imageEditState.loaded[path] = { img, width: data.width, height: data.height, name: data.name };
  }
  if (imageEditState.cropEnabled && imageEditState.cropRatio && imageEditState.cropRatio !== "free") {
    const { rotW, rotH } = currentRotatedImageDims(imageEditState.loaded[path]);
    applyImageCropAspectBox(imageEditState.cropRatio, rotW, rotH);
  }
  renderImageEditorCanvasAndOverlay();
}

async function openImageEditor() {
  if (!imageEditState) return;
  $("error").textContent = "";
  $("img-edit-error").textContent = "";
  imageEditState.zoom = 1.0;
  updateZoomUi("img-edit", 1.0);
  $("img-edit-width").value = imageEditState.width || "";
  $("img-edit-height").value = imageEditState.height || "";

  const applyLabel =
    imageEditState.opId === "image_crop" ? "Cortar imagem"
    : imageEditState.opId === "image_resize" ? "Redimensionar"
    : "Aplicar rotação";
  $("img-edit-apply").textContent = applyLabel;

  card.classList.add("viewer-mode");
  await api.fit_viewer(null);
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("image-editor");
  try {
    await loadImageEditorPreview(0);
  } catch (error) {
    $("img-edit-error").textContent = error.message || String(error);
  }
}

function exitImageEditor() {
  imageEditDrag = null;
  if (pipelineReturnPending) {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

function submitImageEditorResult() {
  if (!imageEditState) return;
  const deg = currentImageTotalAngle();
  const values = {
    name: imageEditState.name,
    width: String(imageEditState.width || "").trim(),
    height: String(imageEditState.height || "").trim(),
    keep_aspect: imageEditState.keepAspect ? "Sim" : "Não",
    rotate_deg: String(deg),
    flip_h: imageEditState.flipH ? "Sim" : "Não",
    flip_v: imageEditState.flipV ? "Sim" : "Não",
    crop_box: imageEditState.cropEnabled ? JSON.stringify(imageEditState.cropBox) : "",
  };
  if (
    imageEditState.opId === "image_resize"
    && !values.width && !values.height && !values.crop_box
    && Math.abs(deg) < 1e-3 && !imageEditState.flipH && !imageEditState.flipV
  ) {
    $("img-edit-error").textContent = "Defina largura, altura, corte ou rotação antes de aplicar.";
    return;
  }
  if (
    imageEditState.opId === "image_crop"
    && !values.crop_box && !values.width && !values.height
    && Math.abs(deg) < 1e-3 && !imageEditState.flipH && !imageEditState.flipV
  ) {
    $("img-edit-error").textContent = "Ajuste a área de corte, rotação ou tamanho antes de aplicar.";
    return;
  }
  if (pipelineReturnPending) {
    card.classList.remove("viewer-mode");
    resumePipelineFromManualStep({ ...values, mode: "Manual" });
    return;
  }
  card.classList.remove("viewer-mode");
  runOperation(values);
}

function injectViewerTextScale(rawHtml) {
  const scale = Number(document.documentElement.style.getPropertyValue("--text-scale")) || 1;
  if (Math.abs(scale - 1) < 0.01) return rawHtml;
  const styleTag = `<style data-ef-text-scale>body { zoom: ${scale.toFixed(3)}; }</style>`;
  if (/<\/head>/i.test(rawHtml)) return rawHtml.replace(/<\/head>/i, `${styleTag}</head>`);
  return `${styleTag}${rawHtml}`;
}

function styledCompareHtml(rawHtml) {
  const theme = `<style>
    html, body { margin: 0; padding: 10px; background: #15161A; color: #F2F2F4; font: 12px/1.45 "Consolas", "Segoe UI", monospace; }
    table.diff { width: 100%; border-collapse: collapse; font-family: "Consolas", "Courier New", monospace; font-size: 12px; }
    table.diff th, table.diff td { padding: 3px 6px; border: 1px solid #2A2C34; vertical-align: top; white-space: pre-wrap; word-break: break-word; }
    .diff_header { background: #23252C; color: #9A9CA6; font-weight: 600; }
    td.diff_header { text-align: right; user-select: none; min-width: 28px; }
    .diff_next { background: #1E2028; color: #9A9CA6; text-align: center; }
    .diff_next a { color: #9CA3AF; text-decoration: none; }
    .diff_add { background: #1B4332; color: #D8F3DC; }
    .diff_chg { background: #4A3B12; color: #FEF08A; }
    .diff_sub { background: #5C1D24; color: #FECACA; }
    table[summary="Legends"] { margin-top: 12px; width: auto; font-family: "Segoe UI", sans-serif; font-size: 11px; color: #9A9CA6; }
    table[summary="Legends"] td, table[summary="Legends"] th { border-color: #2A2C34; padding: 3px 8px; }
  </style>`;
  const themed = /<\/head>/i.test(rawHtml) ? rawHtml.replace(/<\/head>/i, `${theme}</head>`) : `${theme}${rawHtml}`;
  return injectViewerTextScale(themed);
}

function applyCompareZoom(nextZoom) {
  compareZoom = clampZoom(nextZoom);
  updateZoomUi("compare", compareZoom);
  const frame = $("compare-frame");
  frame.style.width = "100%";
  frame.style.height = "100%";
  frame.style.transform = "none";
  frame.style.zoom = String(compareZoom);
}

function viewerDepth(returnView) {
  if (returnView === "main" || returnView === "pipeline") return 1;
  if (returnView === "history") return 2;
  return operationDepth();
}

async function openCompareViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const html = targetPath ? await api.read_result_html(targetPath) : await api.read_result_html();
  compareReturnView = returnView;
  $("compare-frame").srcdoc = styledCompareHtml(html);
  applyCompareZoom(1.0);
  card.classList.add("viewer-mode");
  await api.fit_viewer(null);
  const label = title || (state.op ? state.op.label : "Comparar PDFs");
  const accent = color || (state.op ? state.op.color : "multi");
  setHeader(label, accent, { back: true, depth: viewerDepth(returnView) });
  showView("compare-viewer");
}

function exitCompareViewer() {
  if (compareReturnView === "pipeline" || compareReturnView === "pipeline-use") {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  if (compareReturnView === "main") {
    renderMain();
    return;
  }
  if (compareReturnView === "history") {
    openHistory();
    return;
  }
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("result");
  fit();
}

function applyWordZoom(nextZoom) {
  wordZoom = clampZoom(nextZoom);
  updateZoomUi("word", wordZoom);
  const frame = $("word-frame");
  frame.style.width = "100%";
  frame.style.height = "100%";
  frame.style.transform = "none";
  frame.style.zoom = String(wordZoom);
}

async function presentWordFrame({
  srcdoc,
  pageLabel,
  title,
  accent,
  returnView,
  viewerWidth = null,
  htmlMode = false,
  showMdTabs = false,
  tabLabels = ["Visual", "Código"],
  showXlsxTabs = false,
}) {
  wordReturnView = returnView;
  $("md-mode-tabs").classList.toggle("hidden", !showMdTabs);
  $("md-tab-preview").textContent = tabLabels[0] || "Visual";
  $("md-tab-code").textContent = tabLabels[1] || "Código";
  $("xlsx-sheet-bar").classList.toggle("hidden", !showXlsxTabs);
  const frame = $("word-frame");
  frame.classList.toggle("html-mode", htmlMode);
  if (srcdoc !== undefined) frame.srcdoc = injectViewerTextScale(srcdoc);
  $("word-page-label").textContent = pageLabel;
  applyWordZoom(1.0);
  card.classList.add("viewer-mode");
  await api.fit_viewer(viewerWidth || null);
  setHeader(title, accent, { back: true, depth: viewerDepth(returnView) });
  showView("word-viewer");
}

async function openWordViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const preview = targetPath ? await api.read_word_html(targetPath) : await api.read_word_html();
  mdPreviewData = null;
  xlsxPreviewData = null;
  const count = preview.page_count || 1;
  await presentWordFrame({
    srcdoc: preview.html,
    pageLabel: count === 1 ? "1 página" : `${count} páginas`,
    title: title || preview.name || (state.op ? state.op.label : "Word"),
    accent: color || (state.op ? state.op.color : "word"),
    returnView,
    viewerWidth: preview.viewer_width,
  });
}

async function openPowerPointViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const preview = targetPath ? await api.read_powerpoint_html(targetPath) : await api.read_powerpoint_html();
  mdPreviewData = null;
  xlsxPreviewData = null;
  const count = preview.page_count || 1;
  await presentWordFrame({
    srcdoc: preview.html,
    pageLabel: count === 1 ? "1 slide" : `${count} slides`,
    title: title || preview.name || (state.op ? state.op.label : "PowerPoint"),
    accent: color || (state.op ? state.op.color : "powerpoint"),
    returnView,
    viewerWidth: preview.viewer_width,
  });
}

function selectExcelSheet(index) {
  if (!xlsxPreviewData || !xlsxPreviewData.sheets || !xlsxPreviewData.sheets.length) return;
  const clamped = Math.max(0, Math.min(xlsxPreviewData.sheets.length - 1, index));
  xlsxPreviewData.activeIndex = clamped;
  const sheet = xlsxPreviewData.sheets[clamped];
  $("word-frame").srcdoc = injectViewerTextScale(sheet.html);
  const count = xlsxPreviewData.sheets.length;
  const dims = sheet.rows_count && sheet.cols_count
    ? `${sheet.rows_count} linhas × ${sheet.cols_count} col.`
    : "planilha vazia";
  $("word-page-label").textContent = count > 1
    ? `Aba ${clamped + 1} / ${count} • ${dims}`
    : `${dims}`;
  const bar = $("xlsx-sheet-bar");
  for (const btn of bar.querySelectorAll(".xlsx-sheet-tab")) {
    const active = Number(btn.dataset.sheetIndex) === clamped;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  }
}

async function openExcelViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const preview = targetPath ? await api.read_excel_html(targetPath) : await api.read_excel_html();
  mdPreviewData = null;
  xlsxPreviewData = {
    sheets: preview.sheets || [],
    activeIndex: 0,
  };
  const bar = $("xlsx-sheet-bar");
  bar.replaceChildren();
  xlsxPreviewData.sheets.forEach((sheet, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "xlsx-sheet-tab";
    btn.dataset.sheetIndex = String(idx);
    btn.setAttribute("role", "tab");
    btn.textContent = sheet.title || `Planilha ${idx + 1}`;
    btn.title = sheet.title || `Planilha ${idx + 1}`;
    btn.addEventListener("click", () => selectExcelSheet(idx));
    bar.append(btn);
  });
  await presentWordFrame({
    pageLabel: preview.name || "Excel",
    title: title || preview.name || (state.op ? state.op.label : "Excel"),
    accent: color || (state.op ? state.op.color : "excel"),
    returnView,
    viewerWidth: preview.viewer_width,
    showXlsxTabs: true,
  });
  selectExcelSheet(0);
}

function styledPlainHtml(rawHtml) {
  const base = '<style>html, body { background: #ffffff; color: #111827; }</style>';
  if (/<head[^>]*>/i.test(rawHtml)) {
    return rawHtml.replace(/<head[^>]*>/i, (match) => `${match}${base}`);
  }
  if (/<html[^>]*>/i.test(rawHtml)) {
    return rawHtml.replace(/<html[^>]*>/i, (match) => `${match}<head>${base}</head>`);
  }
  return `${base}${rawHtml}`;
}

async function openHtmlViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const html = targetPath ? await api.read_result_html(targetPath) : await api.read_result_html();
  mdPreviewData = null;
  xlsxPreviewData = null;
  await presentWordFrame({
    srcdoc: styledPlainHtml(html),
    pageLabel: "Página HTML",
    title: title || (state.op ? state.op.label : "HTML"),
    accent: color || (state.op ? state.op.color : "multi"),
    returnView,
    htmlMode: true,
  });
}

function setMarkdownTab(tab) {
  if (!mdPreviewData) return;
  const isCode = tab === "code";
  $("md-tab-preview").classList.toggle("active", !isCode);
  $("md-tab-code").classList.toggle("active", isCode);
  $("word-frame").srcdoc = injectViewerTextScale(isCode ? mdPreviewData.code_html : mdPreviewData.html);
}

async function openMarkdownViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const preview = targetPath ? await api.read_markdown_html(targetPath) : await api.read_markdown_html();
  xlsxPreviewData = null;
  mdPreviewData = { html: preview.html, code_html: preview.code_html || preview.html };
  setMarkdownTab("preview");
  await presentWordFrame({
    pageLabel: preview.name || "Markdown (.md)",
    title: title || preview.name || (state.op ? state.op.label : "Markdown"),
    accent: color || (state.op ? state.op.color : "multi"),
    returnView,
    viewerWidth: preview.viewer_width,
    showMdTabs: true,
    tabLabels: ["Visual", "Código"],
  });
}

async function openEmlViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const preview = targetPath ? await api.read_eml_html(targetPath) : await api.read_eml_html();
  xlsxPreviewData = null;
  mdPreviewData = { html: preview.html, code_html: preview.code_html || preview.html };
  setMarkdownTab("preview");
  await presentWordFrame({
    pageLabel: preview.name || "E-mail (.eml)",
    title: title || preview.name || (state.op ? state.op.label : "E-mail"),
    accent: color || (state.op ? state.op.color : "email"),
    returnView,
    viewerWidth: preview.viewer_width,
    showMdTabs: true,
    tabLabels: ["Visual", "Código"],
  });
}

function escapeHtmlText(raw) {
  return String(raw || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function applyEmlEditorZoom(nextZoom) {
  if (!emlEditorState) return;
  emlEditorState.zoom = clampZoom(nextZoom);
  updateZoomUi("eml-editor", emlEditorState.zoom);
  const frame = $("eml-preview-frame");
  frame.style.width = "100%";
  frame.style.height = "100%";
  frame.style.transform = "none";
  frame.style.zoom = String(emlEditorState.zoom);
}

function updateEmlEditorBodyMeta() {
  if (!emlEditorState) return;
  const body = $("eml-ed-body").value || "";
  const len = body.length;
  $("eml-ed-count").textContent = len === 1 ? "1 caractere" : `${len} caracteres`;
  const badge = $("eml-editor-body-status");
  if (!badge) return;
  if (emlEditorState.original.has_html) {
    const edited = body.replace(/\r\n/g, "\n") !== (emlEditorState.original.body || "").replace(/\r\n/g, "\n");
    badge.classList.remove("hidden");
    badge.classList.toggle("modified", edited);
    badge.textContent = edited
      ? "Texto alterado (salvo junto ao HTML)"
      : "HTML original preservado";
  } else {
    badge.classList.add("hidden");
  }
}

function renderEmlEditorPreview() {
  if (!emlEditorState) return;
  const frame = $("eml-preview-frame");
  if (!frame) return;
  const orig = emlEditorState.original || {};
  const from = $("eml-ed-from").value.trim();
  const to = $("eml-ed-to").value.trim();
  const cc = $("eml-ed-cc").value.trim();
  const bcc = $("eml-ed-bcc").value.trim();
  const dateVal = $("eml-ed-date").value.trim();
  const subject = $("eml-ed-subject").value.trim() || "(Sem assunto)";
  const body = $("eml-ed-body").value || "";
  const bodyChanged = body.replace(/\r\n/g, "\n") !== String(orig.body || "").replace(/\r\n/g, "\n");
  const useHtml = Boolean(orig.has_html && orig.html_body && !bodyChanged);

  const rows = [];
  for (const [label, val] of [["De", from], ["Para", to], ["Cc", cc], ["Cco", bcc], ["Data", dateVal]]) {
    if (val) {
      rows.push(`<div class="eml-row"><span class="eml-lbl">${label}</span><span class="eml-val">${escapeHtmlText(val)}</span></div>`);
    }
  }
  const atts = Array.isArray(orig.attachments) ? orig.attachments : [];
  let attachHtml = "";
  if (atts.length) {
    const chips = atts
      .map((a) => `<span class="eml-att">${escapeHtmlText(a.name)} <small>(${escapeHtmlText(a.size_label || "")})</small></span>`)
      .join("");
    attachHtml = `<div class="eml-row"><span class="eml-lbl">Anexos</span><div class="eml-atts">${chips}</div></div>`;
  }
  const bodyInner = useHtml
    ? `<div class="eml-html-body">${orig.html_body}</div>`
    : `<pre class="eml-text-body">${escapeHtmlText(body || "(Sem conteúdo)")}</pre>`;
  const bodyBg = useHtml ? "#FFFFFF" : "#1E1F24";
  const bodyColor = useHtml ? "#17181C" : "#F2F2F4";
  const html = `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>
    *{box-sizing:border-box}
    body{margin:0;padding:14px;background:#15161A;color:#F2F2F4;font:13.5px/1.55 "Segoe UI",system-ui,sans-serif}
    .eml-card{background:#1E1F24;border:1px solid #34363E;border-radius:10px;overflow:hidden}
    .eml-head{padding:14px 16px;border-bottom:1px solid #34363E;display:flex;flex-direction:column;gap:5px}
    .eml-subject{margin:0 0 4px;font-size:16px;font-weight:700;word-break:break-word}
    .eml-row{display:flex;align-items:baseline;gap:8px;font-size:12.5px}
    .eml-lbl{flex:0 0 50px;font-weight:700;color:#9A9CA6}
    .eml-val{flex:1;min-width:0;word-break:break-word}
    .eml-atts{flex:1;display:flex;flex-wrap:wrap;gap:5px}
    .eml-att{padding:2px 7px;border-radius:999px;background:#2A2C36;border:1px solid #34363E;font-size:11.5px}
    .eml-att small{color:#9A9CA6}
    .eml-body{padding:16px;background:${bodyBg};color:${bodyColor};overflow-x:auto}
    .eml-text-body{margin:0;white-space:pre-wrap;word-break:break-word;font:13px/1.55 "Segoe UI",system-ui,sans-serif}
    .eml-html-body img{max-width:100%;height:auto}
  </style></head><body><article class="eml-card"><header class="eml-head"><h1 class="eml-subject">${escapeHtmlText(subject)}</h1>${rows.join("")}${attachHtml}</header><main class="eml-body">${bodyInner}</main></article></body></html>`;
  frame.srcdoc = injectViewerTextScale(html);
}

function scheduleEmlEditorPreview() {
  updateEmlEditorBodyMeta();
  clearTimeout(emlPreviewTimer);
  emlPreviewTimer = setTimeout(renderEmlEditorPreview, 120);
}

function populateEmlEditorFields(meta, outputName) {
  $("eml-ed-from").value = meta.from || "";
  $("eml-ed-to").value = meta.to || "";
  $("eml-ed-cc").value = meta.cc || "";
  $("eml-ed-bcc").value = meta.bcc || "";
  $("eml-ed-date").value = meta.date || "";
  $("eml-ed-subject").value = meta.subject || "";
  $("eml-ed-body").value = meta.body || "";
  if (outputName !== undefined) $("eml-ed-name").value = outputName;
  const attWrap = $("eml-ed-attachments");
  const attList = $("eml-ed-att-list");
  attList.replaceChildren();
  const atts = Array.isArray(meta.attachments) ? meta.attachments : [];
  if (atts.length) {
    for (const a of atts) {
      const chip = document.createElement("span");
      chip.className = "eml-ed-att-chip";
      chip.textContent = a.name;
      if (a.size_label) {
        const sm = document.createElement("small");
        sm.textContent = ` (${a.size_label})`;
        chip.append(sm);
      }
      attList.append(chip);
    }
    attWrap.classList.remove("hidden");
  } else {
    attWrap.classList.add("hidden");
  }
  updateEmlEditorBodyMeta();
  renderEmlEditorPreview();
}

async function openEmlEditor() {
  $("error").textContent = "";
  $("eml-editor-error").textContent = "";
  if (!ensureSingleFileForManualViewer()) return;
  let meta;
  try {
    meta = await api.read_eml_meta(state.paths[0]);
  } catch (error) {
    $("error").textContent = error.message || String(error);
    return;
  }
  const defaultOut = emlEditorState?.name || `${meta.name.replace(/\.eml$/i, "")}_editado.eml`;
  emlEditorState = {
    original: meta,
    name: defaultOut,
    zoom: 1.0,
    previewVisible: true,
  };
  $("eml-editor-file-label").textContent = meta.name || "E-mail (.eml)";
  $("eml-editor-workspace").classList.remove("preview-hidden");
  const toggleBtn = $("eml-editor-preview-toggle");
  if (toggleBtn) {
    toggleBtn.classList.add("active");
    toggleBtn.setAttribute("aria-pressed", "true");
  }
  populateEmlEditorFields(meta, defaultOut);
  applyEmlEditorZoom(1.0);
  card.classList.add("viewer-mode");
  await api.fit_viewer(1020, 660);
  setHeader(state.op?.label || "Editar e-mail", "email", { back: true, depth: operationDepth() });
  showView("eml-editor");
}

function exitEmlEditor() {
  clearTimeout(emlPreviewTimer);
  card.classList.remove("viewer-mode");
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

function submitEmlEditor() {
  if (!emlEditorState) return;
  const outName = $("eml-ed-name").value.trim();
  if (!outName) {
    $("eml-editor-error").textContent = "Informe o nome do arquivo de saída.";
    $("eml-ed-name").focus();
    return;
  }
  $("eml-editor-error").textContent = "";
  const values = {
    from: $("eml-ed-from").value,
    to: $("eml-ed-to").value,
    cc: $("eml-ed-cc").value,
    bcc: $("eml-ed-bcc").value,
    date: $("eml-ed-date").value,
    subject: $("eml-ed-subject").value,
    body: $("eml-ed-body").value,
    name: outName,
  };
  card.classList.remove("viewer-mode");
  runOperation(values);
}

function bindEmlEditorSplitter() {
  const splitter = $("eml-editor-splitter");
  const workspace = $("eml-editor-workspace");
  if (!splitter || !workspace) return;
  const minPreview = 260;
  const minForm = 280;
  splitter.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || workspace.classList.contains("preview-hidden")) return;
    event.preventDefault();
    const startX = event.clientX;
    const previewPane = $("eml-editor-preview-pane");
    const startW = previewPane ? previewPane.getBoundingClientRect().width : workspace.clientWidth * 0.48;
    splitter.classList.add("dragging");
    document.body.classList.add("win-resizing");
    const onMove = (moveEvent) => {
      const dx = moveEvent.clientX - startX;
      const maxW = Math.max(minPreview, workspace.clientWidth - minForm - 12);
      const clamped = Math.max(minPreview, Math.min(maxW, Math.round(startW - dx)));
      workspace.style.setProperty("--eml-preview-width", `${clamped}px`);
    };
    const onEnd = () => {
      splitter.classList.remove("dragging");
      document.body.classList.remove("win-resizing");
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onEnd);
      window.removeEventListener("pointercancel", onEnd);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onEnd);
    window.addEventListener("pointercancel", onEnd);
  });
  splitter.addEventListener("dblclick", () => {
    workspace.style.setProperty("--eml-preview-width", "48%");
  });
}

function renderEmlEditForm(box, fields) {
  const map = Object.fromEntries(fields.map((f) => [f.key, f]));
  emlEditorState = { original: null, name: map.name?.value || "email_editado.eml", zoom: 1.0, previewVisible: true };
  if (map.name) {
    const nameField = buildFieldElement(map.name);
    const input = nameField.querySelector("input");
    if (input) {
      input.addEventListener("input", (e) => {
        if (emlEditorState) emlEditorState.name = e.target.value;
      });
    }
    box.append(nameField);
  }
  const hint = document.createElement("p");
  hint.className = "file-manager-note";
  hint.textContent = "Edite remetente, destinatários, assunto, data e corpo com pré-visualização ao vivo em janela ampla.";
  box.append(hint);
  $("form-submit").textContent = "Abrir editor";
}

async function openTextViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const preview = targetPath ? await api.read_text_html(targetPath) : await api.read_text_html();
  xlsxPreviewData = null;
  const hasTabs = Boolean(preview.has_tabs);
  mdPreviewData = { html: preview.html, code_html: preview.code_html || preview.html };
  setMarkdownTab("preview");
  const linesText = preview.line_count === 1 ? "1 linha" : `${preview.line_count} linhas`;
  const kindMeta = [preview.kind, preview.encoding, linesText].filter(Boolean).join(" • ");
  await presentWordFrame({
    pageLabel: kindMeta || preview.name || "Texto",
    title: title || preview.name || (state.op ? state.op.label : "Texto"),
    accent: color || (state.op ? state.op.color : "multi"),
    returnView,
    viewerWidth: preview.viewer_width,
    showMdTabs: hasTabs,
    tabLabels: preview.tab_labels || ["Visual", "Código"],
  });
}

function exitWordViewer() {
  mdPreviewData = null;
  xlsxPreviewData = null;
  $("xlsx-sheet-bar").classList.add("hidden");
  $("md-mode-tabs").classList.add("hidden");
  if (wordReturnView === "pipeline" || wordReturnView === "pipeline-use") {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  if (wordReturnView === "main") {
    renderMain();
    return;
  }
  if (wordReturnView === "history") {
    openHistory();
    return;
  }
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("result");
  fit();
}

async function loadPdfViewerPage(pageNumber) {
  if (!pdfViewerState) return;
  const clamped = Math.max(1, Math.min(pdfViewerState.pageCount, pageNumber));
  pdfViewerState.page = clamped;
  $("pdf-page-label").textContent = `Página ${clamped} / ${pdfViewerState.pageCount}`;
  $("pdf-prev").disabled = clamped <= 1;
  $("pdf-next").disabled = clamped >= pdfViewerState.pageCount;

  const maxW = Math.round(Math.min(2400, 900 * Math.max(1, pdfViewerState.zoom || 1)));
  const pageData = await api.pdf_page_image(pdfViewerState.path, clamped, maxW);
  const img = $("pdf-img");
  await new Promise((resolve) => {
    img.onload = resolve;
    img.src = pageData.src;
  });
  layoutPdfViewerPage();
}

function layoutPdfViewerPage() {
  if (!pdfViewerState || state.view !== "pdf-viewer") return;
  const meta = pdfViewerState.pagesInfo[pdfViewerState.page - 1];
  if (!meta) return;
  layoutZoomedPdfPage("pdf-stage", "pdf-page", meta, pdfViewerState.zoom || 1);
}

function setPdfViewerZoom(nextZoom) {
  if (!pdfViewerState) return;
  pdfViewerState.zoom = clampZoom(nextZoom);
  updateZoomUi("pdf", pdfViewerState.zoom);
  layoutPdfViewerPage();
  if (pdfViewerState.zoom > 1.05) {
    schedulePdfZoomImageRefresh(
      "pdf-img", pdfViewerState.page, pdfViewerState.zoom,
      pdfViewerState.pagesInfo[pdfViewerState.page - 1], pdfViewerState.path,
    );
  }
}

async function openPdfViewer(targetPath, returnView = "result", title = null, color = null) {
  const info = await api.pdf_info(targetPath);
  pdfViewerState = {
    path: targetPath,
    returnView,
    page: 1,
    pageCount: info.page_count,
    pagesInfo: info.pages,
    zoom: 1.0,
  };
  updateZoomUi("pdf", 1.0);
  const first = info.pages[0];
  const widthHint = first && first.width > first.height ? Math.round(first.width * 1.1) : null;
  card.classList.add("viewer-mode");
  await api.fit_viewer(widthHint);
  const label = title || (state.op ? state.op.label : "Visualizar PDF");
  const accent = color || (state.op ? state.op.color : "pdf");
  setHeader(label, accent, { back: true, depth: viewerDepth(returnView) });
  showView("pdf-viewer");
  $("pdf-error").textContent = "";
  await loadPdfViewerPage(1);
}

function exitPdfViewer() {
  const ret = pdfViewerState ? pdfViewerState.returnView : "result";
  pdfViewerState = null;
  if (ret === "pipeline" || ret === "pipeline-use") {
    returnFromPipelineViewer();
    return;
  }
  card.classList.remove("viewer-mode");
  if (ret === "main") {
    renderMain();
    return;
  }
  if (ret === "history") {
    openHistory();
    return;
  }
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("result");
  fit();
}

async function openQuickViewer() {
  try {
    await openFilePicker(
      { id: "__viewer__", label: "Visualizar", color: "silver" },
      {
        singleSelect: true,
        customExts: VIEWER_FILE_EXTS,
        title: "Visualizar",
        color: "silver",
        depth: 1,
        onConfirm: async (paths) => {
          const pickedPath = paths[0];
          if (!pickedPath) {
            renderMain();
            return;
          }
          bumpLocalHomeUsage("visualizar");
          api.record_viewer_usage?.();
          const name = pickedPath.split(/[\\/]/).pop() || "Visualizar";
          await openOutputFile(pickedPath, {
            returnView: "main",
            title: name,
            fromHistory: false,
            forceInternal: true,
          });
        },
        onCancel: () => {
          if (state.view === "file-picker") renderMain();
        },
      },
    );
  } catch (error) {
    renderMain();
    typeHint(error.message || "Não foi possível abrir o visualizador.");
  }
}

// ----- pipeline studio -----

async function ensurePipelineCatalog() {
  if (pipelineState.catalog) return;
  const [data, icons] = await Promise.all([api.get_pipeline_catalog(), api.get_pipeline_icons()]);
  pipelineState.catalog = data;
  pipelineState.icons = icons || ["pipe"];
  pipelineState.opById = Object.fromEntries(data.operations.map((op) => [op.id, op]));
}

function pickRandomPipelineIcon(exclude = null) {
  const pool = (pipelineState.icons && pipelineState.icons.length) ? pipelineState.icons : ["pipe"];
  const candidates = pool.filter((name) => name !== exclude);
  const source = candidates.length ? candidates : pool;
  return source[Math.floor(Math.random() * source.length)];
}

function hasDuplicatePipelineIdentity() {
  const name = ($("pipeline-name-input")?.value ?? pipelineState.name ?? "").trim();
  const icon = pipelineState.icon || "pipe";
  if (!name) return false;
  return (pipelineState.existing || []).some(
    (item) => item.id !== pipelineState.editingId
      && String(item.name || "").trim() === name
      && (item.icon || "pipe") === icon,
  );
}

function pipelineSnapshot() {
  const nameInp = $("pipeline-name-input");
  const outInp = $("pipeline-output-name");
  return JSON.stringify({
    name: (nameInp ? nameInp.value : pipelineState.name || "").trim(),
    icon: pipelineState.icon || "pipe",
    output_name: (outInp ? outInp.value : "").trim(),
    steps: (pipelineState.steps || []).map(({ op_id, values }) => ({
      op_id,
      values: values || {},
    })),
  });
}

function isPipelineDirty() {
  return Boolean(pipelineState.initialSnapshot) && pipelineSnapshot() !== pipelineState.initialSnapshot;
}

function isPipelineUnsavedConfirmOpen() {
  const modal = $("pipeline-unsaved-confirm");
  return Boolean(modal && !modal.classList.contains("hidden"));
}

function closePipelineUnsavedConfirm() {
  const modal = $("pipeline-unsaved-confirm");
  if (modal) modal.classList.add("hidden");
}

function askPipelineUnsavedConfirm() {
  setIcon($("pipeline-unsaved-icon"), "triangle-exclamation");
  $("pipeline-unsaved-confirm").classList.remove("hidden");
  $("pipeline-unsaved-cancel").focus();
}

function syncPipelineIdentityUi() {
  const iconBtn = $("pipeline-icon-btn");
  if (iconBtn) {
    setIcon(iconBtn, pipelineState.icon || "pipe");
    iconBtn.style.setProperty("--c", COLORS.pink);
  }
  const nameInp = $("pipeline-name-input");
  if (nameInp && nameInp.value !== pipelineState.name) {
    nameInp.value = pipelineState.name;
  }
  const saveBtn = $("pipeline-save");
  if (saveBtn) {
    saveBtn.textContent = pipelineState.editingId
      ? tr("pipe_update", "Atualizar")
      : tr("pipe_save", "Salvar");
  }
  const useBtn = $("pipeline-use");
  if (useBtn) {
    useBtn.textContent = tr("pipe_use", "Usar");
  }
  const idBar = document.querySelector(".pipeline-identity-bar");
  if (idBar) idBar.classList.remove("hidden");
}

function renderPipelineIconPicker() {
  const grid = $("pipeline-icon-grid");
  if (!grid) return;
  grid.replaceChildren();
  for (const iconName of pipelineState.icons) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pipeline-icon-choice";
    btn.classList.toggle("active", pipelineState.icon === iconName);
    btn.title = iconName;
    setIcon(btn, iconName);
    btn.addEventListener("click", () => {
      pipelineState.icon = iconName;
      syncPipelineControls();
      renderPipelineIconPicker();
      $("pipeline-icon-popover").classList.add("hidden");
    });
    grid.append(btn);
  }
}

function openPipelineHub() {
  const grid = $("pipeline-hub-grid");
  grid.innerHTML = "";
  grid.append(tile(tr("pipe_create", "Criar pipeline"), "plus", "pink", 0, () => openPipeline(null, "hub")));
  grid.append(tile(tr("pipe_list", "Pipelines"), "pipe", "pink", 1, openPipelineList));
  card.classList.remove("viewer-mode");
  setHeader("Pipeline", "pink", { back: true, depth: 1 });
  showView("pipeline-hub");
  fit();
}

function closePipelineDeleteConfirm() {
  pendingDeletePipeline = null;
  const modal = $("pipeline-delete-confirm");
  if (modal) modal.classList.add("hidden");
  const okBtn = $("pipeline-delete-ok");
  if (okBtn) okBtn.disabled = false;
}

function askPipelineDeleteConfirm(item) {
  pendingDeletePipeline = item;
  setIcon($("pipeline-delete-icon"), "trash-can");
  $("pipeline-delete-title").textContent = `Excluir pipeline "${item.name}"?`;
  $("pipeline-delete-ok").disabled = false;
  $("pipeline-delete-confirm").classList.remove("hidden");
  $("pipeline-delete-cancel").focus();
}

const PIPELINE_MINI_FLOW_LIMIT = 4;

function buildPipelineMiniFlow(steps) {
  const safeSteps = Array.isArray(steps) ? steps : [];
  if (!safeSteps.length) return null;

  const flow = document.createElement("div");
  flow.className = "pipeline-mini-flow";
  flow.setAttribute("aria-label", "Fluxo inicial do pipeline");

  const visible = safeSteps.slice(0, PIPELINE_MINI_FLOW_LIMIT);
  visible.forEach((step, idx) => {
    if (idx > 0) {
      const arrow = document.createElement("span");
      arrow.className = "fa pipeline-mini-arrow";
      arrow.setAttribute("aria-hidden", "true");
      setIcon(arrow, "chevron-right");
      flow.append(arrow);
    }
    const meta = pipelineState.opById[step.op_id];
    const chip = document.createElement("span");
    chip.className = "pipeline-mini-step";
    const color = COLORS[meta?.color] || COLORS.multi;
    chip.style.setProperty("--c", color);
    const label = meta?.label || step.op_id;
    chip.title = `${idx + 1}. ${label}`;
    chip.setAttribute("aria-label", `${idx + 1}. ${label}`);

    const icon = document.createElement("span");
    icon.className = "fa";
    setIcon(icon, meta?.icon || "file");
    chip.append(icon);
    flow.append(chip);
  });

  const remaining = safeSteps.length - visible.length;
  if (remaining > 0) {
    const more = document.createElement("span");
    more.className = "pipeline-mini-more";
    more.textContent = `+${remaining}`;
    const restLabels = safeSteps
      .slice(PIPELINE_MINI_FLOW_LIMIT)
      .map((step, idx) => `${PIPELINE_MINI_FLOW_LIMIT + idx + 1}. ${pipelineState.opById[step.op_id]?.label || step.op_id}`);
    more.title = restLabels.join("\n");
    more.setAttribute("aria-label", `Mais ${remaining} ${remaining === 1 ? "etapa" : "etapas"}`);
    flow.append(more);
  }

  return flow;
}

async function openPipelineList() {
  closePipelineDeleteConfirm();
  await ensurePipelineCatalog();
  const items = await api.list_pipelines();
  const list = $("pipeline-list");
  list.replaceChildren();
  $("pipeline-list-error").textContent = "";

  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "history-empty";
    empty.textContent = tr("pipe_empty_list", "Nenhum pipeline salvo ainda.");
    const createBtn = document.createElement("button");
    createBtn.type = "button";
    createBtn.className = "btn primary";
    createBtn.textContent = tr("pipe_create", "Criar pipeline");
    createBtn.addEventListener("click", () => openPipeline(null, "list"));
    list.append(empty, createBtn);
  } else {
    for (const item of items) {
      const row = document.createElement("div");
      row.className = "pipeline-saved-row";

      const top = document.createElement("div");
      top.className = "pipeline-saved-top";

      const iconWrap = document.createElement("div");
      iconWrap.className = "pipeline-saved-icon-wrap";

      const icon = document.createElement("span");
      icon.className = "fa history-icon";
      icon.style.color = COLORS.pink;
      setIcon(icon, item.icon || "pipe");

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "pipeline-edit-badge fa";
      editBtn.title = `Editar "${item.name}"`;
      editBtn.setAttribute("aria-label", `Editar ${item.name}`);
      setIcon(editBtn, "pencil");
      editBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openPipeline(item, "list");
      });

      iconWrap.append(icon, editBtn);

      const info = document.createElement("div");
      info.className = "history-info";
      const name = document.createElement("span");
      name.className = "history-name";
      name.textContent = item.name;
      name.title = item.name;
      const meta = document.createElement("span");
      meta.className = "history-meta";
      const countLabel = item.steps.length === 1 ? "1 etapa" : `${item.steps.length} etapas`;
      meta.textContent = item.updated_at ? `${countLabel} • ${item.updated_at}` : countLabel;
      info.append(name, meta);

      const actions = document.createElement("div");
      actions.className = "pipeline-saved-actions";

      const useBtn = document.createElement("button");
      useBtn.type = "button";
      useBtn.className = "btn primary btn-sm";
      useBtn.textContent = "Usar";
      useBtn.addEventListener("click", () => openPipelineUse(item));

      actions.append(useBtn);
      top.append(iconWrap, info, actions);
      row.append(top);

      const miniFlow = buildPipelineMiniFlow(item.steps);
      if (miniFlow) {
        row.append(miniFlow);
      }
      list.append(row);
    }
  }
  card.classList.remove("viewer-mode");
  setHeader("Pipelines", "pink", { back: true, depth: 2 });
  showView("pipeline-list");
  fit();
}

function defaultStepValues(meta) {
  const values = {};
  for (const field of meta.fields || []) {
    values[field.key] = field.value || "";
  }
  if (meta.id === "watermark") {
    values.image_path = "";
    values.image_name = "";
  }
  if (meta.id === "sign") {
    values.image_path = "";
    values.image_name = "";
  }
  return values;
}

function stepOutputTypeClient(step) {
  const meta = pipelineState.opById[step.op_id];
  if (!meta) return "";
  if (meta.output_mode === "table_fmt") {
    const fmt = (step.values.format || "xlsx").toLowerCase();
    return fmt === "csv" ? "folder(csv)" : fmt;
  }
  if (meta.output_mode === "image_fmt") {
    const fmt = (step.values.format || "png").toLowerCase();
    return `folder(${fmt})`;
  }
  if (meta.output_mode === "ref_fmt") {
    return (step.values.format || "bib").toLowerCase();
  }
  return meta.output_type;
}

function isNextStepCompatibleClient(prevOut, nextIn) {
  if (!prevOut) return true;
  if (prevOut === nextIn) return true;
  if (prevOut === "docx" && nextIn === "word_doc") return true;
  if (prevOut === "pptx" && nextIn === "powerpoint_doc") return true;
  if (prevOut === "xlsx" && ["excel_doc", "xlsx_multi", "xlsx_pair"].includes(nextIn)) return true;
  if (prevOut === "pdf" && nextIn === "pdf_multi") return true;
  if (prevOut === "folder(pdf)" && nextIn === "pdf_multi") return true;
  if (prevOut === "folder(xlsx)" && ["xlsx", "excel_doc", "xlsx_multi", "xlsx_pair"].includes(nextIn)) return true;
  if (prevOut === "folder(csv)" && nextIn === "csv") return true;
  if (["txt", "md", "html"].includes(prevOut) && nextIn === "ref_source") return true;
  if (["png", "jpg", "webp", "tiff", "bmp", "ico"].includes(prevOut) && (nextIn === "image" || nextIn === "image_multi")) {
    return true;
  }
  if (prevOut.startsWith("folder(")) {
    const inner = prevOut.slice(7, -1);
    if (["png", "jpg", "webp", "tiff", "bmp", "ico"].includes(inner) && ["image", "image_multi"].includes(nextIn)) return true;
  }
  return false;
}

function summarizePipelineStep(step, meta) {
  const v = step.values || {};
  if (meta.id === "crop") {
    if (v.mode === "Manual") {
      return "Manual • Requer interação";
    }
    return `Automático • ${v.margins || "10, 10, 10, 10"} mm${v.pages ? ` • Pág. ${v.pages}` : ""}`;
  }
  if (meta.id === "rotate") {
    return `${v.degrees || "90"}°${v.pages ? ` • Pág. ${v.pages}` : " • Todas"}`;
  }
  if (meta.id === "compress") {
    return `Nível: ${v.level || "Recomendada"}`;
  }
  if (meta.id === "ocr_pdf") {
    return `${v.mode || "Pular com texto"}${v.pages ? ` • Pág. ${v.pages}` : ""}`;
  }
  if (meta.id === "sign") {
    const mode = v.mode || "Automática";
    if (mode === "Manual") {
      return "Manual • Requer interação";
    }
    return `Automática • ${v.image_name ? `PNG: ${v.image_name}` : (v.text || "Texto")}`;
  }
  if (meta.id === "redact") {
    const mode = v.mode || "Automática";
    if (mode === "Manual") {
      return "Manual • Requer interação";
    }
    const cnt = String(v.entities || "").split(",").filter(Boolean).length;
    return `Automática • ${cnt} tipos`;
  }
  if (INTERACTIVE_PIPELINE_OPS.has(meta.id) && v.mode === "Manual") {
    return "Manual • Requer interação";
  }
  if (meta.id === "watermark") {
    const src = v.image_name ? `PNG: ${v.image_name}` : `"${v.text || "CONFIDENCIAL"}"`;
    return `${src} • ${v.pattern || "Diagonal (centro)"}`;
  }
  if (meta.id === "page_numbers" || meta.id === "word_page_numbers") {
    return `${v.position || "Inferior centro"} • ${v.size || "10"} pt`;
  }
  if (meta.id === "word_replace" || meta.id === "powerpoint_replace") {
    return v.find ? `"${v.find}" → "${v.replace || ""}"` : "Informe o texto a substituir";
  }
  if (meta.id === "protect" || meta.id === "unlock") {
    return v.password ? "Senha configurada" : "Informe a senha";
  }
  if (meta.id.endsWith("_tables") || meta.id.endsWith("_images")) {
    return `Formato: ${(v.format || "").toUpperCase()}`;
  }
  if (v.pages) return `Páginas: ${v.pages}`;
  if (v.order) return `Ordem: ${v.order}`;
  return `${meta.input_label} → ${meta.output_label}`;
}

async function refreshPipelineState({ renderPalette = true, renderFlow = true } = {}) {
  const payloadSteps = pipelineState.steps.map(({ op_id, values }) => ({ op_id, values }));
  pipelineState.validation = await api.validate_pipeline(payloadSteps, null);
  if (renderPalette) renderPipelinePalette();
  if (renderFlow) renderPipelineFlow();
  syncPipelineControls();
}

function syncPipelineControls() {
  const clearBtn = $("pipeline-clear");
  const useBtn = $("pipeline-use");
  const saveBtn = $("pipeline-save");
  const errEl = $("pipeline-error");
  const duplicate = hasDuplicatePipelineIdentity();

  clearBtn.disabled = !pipelineState.steps.length && !pipelineState.name.trim();
  if (useBtn) useBtn.disabled = !pipelineState.steps.length || !pipelineState.validation.valid;
  saveBtn.disabled = !pipelineState.steps.length || !pipelineState.validation.valid || duplicate;
  syncPipelineIdentityUi();

  if (!pipelineState.validation.valid && pipelineState.steps.length > 0 && pipelineState.validation.issues.length) {
    errEl.textContent = pipelineState.validation.issues[0].message;
  } else if (duplicate) {
    errEl.textContent = "Já existe um pipeline com esse mesmo nome e ícone. Altere o nome ou escolha outro ícone.";
  } else {
    errEl.textContent = "";
  }
}

const PIPELINE_FILE_FILTER_GROUPS = [
  { id: "pdf", label: "PDF", icon: "file-pdf", color: "pdf", types: ["pdf", "pdf_multi", "pdf_pair", "folder(pdf)"] },
  { id: "word", label: "Word", icon: "file-word", color: "word", types: ["docx", "docx_multi", "word_doc", "folder(docx)"] },
  { id: "powerpoint", label: "PowerPoint", icon: "file-powerpoint", color: "powerpoint", types: ["pptx", "pptx_multi", "powerpoint_doc", "folder(pptx)"] },
  { id: "excel", label: "Excel", icon: "file-excel", color: "excel", types: ["xlsx", "xlsx_multi", "xlsx_pair", "excel_doc", "folder(xlsx)"] },
  { id: "image", label: "Imagens", icon: "file-image", color: "image", types: ["image", "image_multi", "png", "jpg", "webp", "tiff", "bmp", "ico", "folder(png)", "folder(jpg)", "folder(webp)", "folder(tiff)", "folder(bmp)", "folder(ico)"] },
  { id: "csv", label: "CSV", icon: "table", color: "data", types: ["csv", "folder(csv)"] },
  { id: "json", label: "JSON", icon: "file-code", color: "data", types: ["json"] },
  { id: "md", label: "Markdown", icon: "hashtag", color: "text", types: ["md"] },
  { id: "html", label: "HTML", icon: "code", color: "html", types: ["html"] },
  { id: "eml", label: "E-mail", icon: "envelope", color: "email", types: ["eml"] },
  { id: "txt", label: "TXT", icon: "file-lines", color: "text", types: ["txt"] },
  { id: "ref", label: "Referências", icon: "book-open", color: "text", types: ["ref_source", "bib", "ris", "xml", "nbib", "rdf", "enw"] },
];

const PIPELINE_TYPE_TO_FILTER = (() => {
  const map = {};
  for (const grp of PIPELINE_FILE_FILTER_GROUPS) {
    for (const t of grp.types) map[t] = grp.id;
  }
  return map;
})();

function opFileFilterIds(op) {
  const ids = new Set();
  if (!op) return ids;
  const inGrp = PIPELINE_TYPE_TO_FILTER[op.input_type];
  if (inGrp) ids.add(inGrp);
  const outGrp = PIPELINE_TYPE_TO_FILTER[op.output_type];
  if (outGrp) ids.add(outGrp);
  if (op.output_mode === "table_fmt") {
    for (const id of ["excel", "csv", "json", "md", "html", "txt"]) ids.add(id);
  } else if (op.output_mode === "image_fmt") {
    ids.add("image");
  } else if (op.output_mode === "ref_fmt") {
    ids.add("ref");
  }
  return ids;
}

function pipelineActiveFilterCount() {
  return (
    pipelineState.filterCategories.size
    + pipelineState.filterFileTypes.size
    + (pipelineState.hideIncompatible ? 1 : 0)
  );
}

function syncPipelineFilterUi() {
  const count = pipelineActiveFilterCount();
  const btn = $("pipeline-filter-btn");
  const badge = $("pipeline-filter-badge");
  const resetBtn = $("pipeline-filter-reset");
  const clearPopBtn = $("pipeline-filter-clear");
  if (btn) btn.classList.toggle("has-filters", count > 0);
  if (badge) {
    badge.textContent = String(count);
    badge.classList.toggle("hidden", count === 0);
  }
  if (resetBtn) resetBtn.classList.toggle("hidden", count === 0);
  if (clearPopBtn) clearPopBtn.disabled = count === 0;
  const hideChk = $("pipeline-hide-invalid");
  if (hideChk) {
    hideChk.checked = Boolean(pipelineState.hideIncompatible);
  }
}

function openPipelineFilterPopover() {
  const workspace = $("pipeline-workspace");
  const pop = $("pipeline-filter-popover");
  const btn = $("pipeline-filter-btn");
  if (!pop || !btn) return;
  renderPipelineFilters();
  if (workspace) workspace.classList.add("filters-open");
  pop.classList.add("open");
  pop.setAttribute("aria-hidden", "false");
  btn.classList.add("open");
  btn.setAttribute("aria-expanded", "true");
}

function closePipelineFilterPopover() {
  const workspace = $("pipeline-workspace");
  const pop = $("pipeline-filter-popover");
  const btn = $("pipeline-filter-btn");
  if (workspace) workspace.classList.remove("filters-open");
  if (pop) {
    pop.classList.remove("open");
    pop.setAttribute("aria-hidden", "true");
  }
  if (btn) {
    btn.classList.remove("open");
    btn.setAttribute("aria-expanded", "false");
  }
}

function clearPipelineFilters() {
  pipelineState.filterCategories.clear();
  pipelineState.filterFileTypes.clear();
  pipelineState.hideIncompatible = false;
  renderPipelineFilters();
  renderPipelinePalette({ resetScroll: true });
}

function renderPipelineFilters() {
  const catsBox = $("pipeline-filter-cats");
  const filesBox = $("pipeline-filter-files");
  if (catsBox) {
    catsBox.replaceChildren();
    const cats = pipelineState.catalog?.categories || [];
    for (const cat of cats) {
      const row = document.createElement("label");
      row.className = "pipeline-filter-option";
      const chk = document.createElement("input");
      chk.type = "checkbox";
      chk.checked = pipelineState.filterCategories.has(cat.id);
      chk.addEventListener("change", () => {
        if (chk.checked) pipelineState.filterCategories.add(cat.id);
        else pipelineState.filterCategories.delete(cat.id);
        syncPipelineFilterUi();
        renderPipelinePalette({ resetScroll: true });
      });
      const dot = document.createElement("span");
      dot.className = "pipeline-filter-dot";
      dot.style.background = COLORS[cat.color] || COLORS.multi;
      const text = document.createElement("span");
      text.className = "pipeline-filter-option-label";
      text.textContent = cat.label;
      row.append(chk, dot, text);
      catsBox.append(row);
    }
  }
  if (filesBox) {
    filesBox.replaceChildren();
    const present = new Set();
    for (const op of pipelineState.catalog?.operations || []) {
      for (const id of opFileFilterIds(op)) present.add(id);
    }
    for (const grp of PIPELINE_FILE_FILTER_GROUPS) {
      if (!present.has(grp.id)) continue;
      const row = document.createElement("label");
      row.className = "pipeline-filter-option";
      const chk = document.createElement("input");
      chk.type = "checkbox";
      chk.checked = pipelineState.filterFileTypes.has(grp.id);
      chk.addEventListener("change", () => {
        if (chk.checked) pipelineState.filterFileTypes.add(grp.id);
        else pipelineState.filterFileTypes.delete(grp.id);
        syncPipelineFilterUi();
        renderPipelinePalette({ resetScroll: true });
      });
      const icon = document.createElement("span");
      icon.className = "fa pipeline-filter-file-icon";
      icon.style.color = COLORS[grp.color] || COLORS.multi;
      setIcon(icon, grp.icon);
      const text = document.createElement("span");
      text.className = "pipeline-filter-option-label";
      text.textContent = grp.label;
      row.append(chk, icon, text);
      filesBox.append(row);
    }
  }
  syncPipelineFilterUi();
}

function renderPipelinePalette({ resetScroll = false } = {}) {
  const list = $("pipeline-palette");
  list.replaceChildren();
  const allOps = pipelineState.catalog?.operations || [];
  const q = pipelineState.search.trim().toLowerCase();
  const cats = pipelineState.filterCategories;
  const fileTypes = pipelineState.filterFileTypes;
  const lastStep = pipelineState.steps[pipelineState.steps.length - 1];
  const tailOut = lastStep ? stepOutputTypeClient(lastStep) : "";
  const hideInvalid = Boolean(pipelineState.hideIncompatible);

  const filtered = allOps.filter((op) => {
    if (cats.size > 0 && !cats.has(op.category_id)) return false;
    if (fileTypes.size > 0) {
      const opTypes = opFileFilterIds(op);
      let matched = false;
      for (const ft of fileTypes) {
        if (opTypes.has(ft)) {
          matched = true;
          break;
        }
      }
      if (!matched) return false;
    }
    if (q && !op.label.toLowerCase().includes(q) && !op.category_label.toLowerCase().includes(q)) return false;
    if (hideInvalid && tailOut && !isNextStepCompatibleClient(tailOut, op.input_type)) return false;
    return true;
  });
  $("pipeline-palette-count").textContent = String(filtered.length);

  const clearBtn = $("pipeline-search-clear");
  if (clearBtn) clearBtn.classList.toggle("hidden", !pipelineState.search.length);
  syncPipelineFilterUi();

  if (!filtered.length) {
    const empty = document.createElement("div");
    empty.className = "pipeline-palette-empty";
    empty.textContent = tr("pipe_filter_empty", "Nenhuma função corresponde aos filtros.");
    list.append(empty);
    if (resetScroll) list.scrollTop = 0;
    return;
  }

  for (const op of filtered) {
    const ok = !tailOut || isNextStepCompatibleClient(tailOut, op.input_type);
    const item = document.createElement("div");
    item.className = "pipe-palette-item";
    item.draggable = true;
    item.setAttribute("role", "button");
    item.tabIndex = 0;
    item.style.setProperty("--c", COLORS[op.color] || COLORS.multi);
    item.dataset.opId = op.id;

    if (tailOut) {
      item.classList.toggle("compatible", ok);
      item.classList.toggle("dimmed", !ok);
      if (!ok) {
        item.title = tr("pipe_incompatible_tip", "Incompatível com a saída da etapa anterior");
      }
    }

    const icon = document.createElement("span");
    icon.className = "pipe-item-icon fa";
    setIcon(icon, op.icon);

    const meta = document.createElement("div");
    meta.className = "pipe-item-meta";
    const name = document.createElement("span");
    name.className = "pipe-item-name";
    name.textContent = op.label;
    const io = document.createElement("span");
    io.className = "pipe-item-io";
    io.textContent = `${op.input_label} → ${op.output_label}`;
    meta.append(name, io);

    item.append(icon, meta);

    item.addEventListener("dragstart", (event) => {
      pipelineState.dragPayload = { kind: "new", opId: op.id };
      if (event.dataTransfer) {
        event.dataTransfer.effectAllowed = "copy";
        event.dataTransfer.setData("text/plain", JSON.stringify(pipelineState.dragPayload));
      }
      $("pipeline-flow").classList.add("dragging");
    });
    item.addEventListener("dragend", () => {
      pipelineState.dragPayload = null;
      $("pipeline-flow").classList.remove("dragging", "drag-over");
    });
    item.addEventListener("click", () => {
      insertPipelineStep(op.id);
    });
    item.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        insertPipelineStep(op.id);
      }
    });

    list.append(item);
  }
  if (resetScroll) list.scrollTop = 0;
}

function makeDropSlot(insertIndex) {
  const slot = document.createElement("div");
  slot.className = "pipe-drop-slot";
  slot.dataset.insertIdx = String(insertIndex);
  slot.addEventListener("dragover", (event) => {
    if (!pipelineState.dragPayload) return;
    event.preventDefault();
    event.stopPropagation();
    slot.classList.add("active");
  });
  slot.addEventListener("dragleave", () => {
    slot.classList.remove("active");
  });
  slot.addEventListener("drop", (event) => {
    event.preventDefault();
    event.stopPropagation();
    slot.classList.remove("active");
    handlePipelineDropAt(insertIndex);
  });
  return slot;
}

function handlePipelineDropAt(insertIndex) {
  const payload = pipelineState.dragPayload;
  pipelineState.dragPayload = null;
  $("pipeline-flow").classList.remove("dragging", "drag-over");
  if (!payload) return;
  if (payload.kind === "new") {
    insertPipelineStep(payload.opId, insertIndex);
  } else if (payload.kind === "move") {
    movePipelineStepTo(payload.fromIndex, insertIndex);
  }
}

function insertPipelineStep(opId, index = null) {
  const meta = pipelineState.opById[opId];
  if (!meta) return;
  const step = {
    uid: pipelineState.nextUid++,
    op_id: opId,
    values: defaultStepValues(meta),
  };
  const targetIdx = index === null ? pipelineState.steps.length : Math.max(0, Math.min(pipelineState.steps.length, index));
  pipelineState.steps.splice(targetIdx, 0, step);
  if (pipelineState.selectedIdx !== null && targetIdx <= pipelineState.selectedIdx) {
    pipelineState.selectedIdx += 1;
  }
  $("pipeline-save-msg").classList.add("hidden");
  refreshPipelineState().then(renderPipelineEditor);
}

function movePipelineStepTo(fromIndex, targetSlot) {
  const len = pipelineState.steps.length;
  if (fromIndex < 0 || fromIndex >= len) return;
  const [moved] = pipelineState.steps.splice(fromIndex, 1);
  let insertAt = targetSlot > fromIndex ? targetSlot - 1 : targetSlot;
  insertAt = Math.max(0, Math.min(pipelineState.steps.length, insertAt));
  pipelineState.steps.splice(insertAt, 0, moved);
  if (pipelineState.selectedIdx === fromIndex) {
    pipelineState.selectedIdx = insertAt;
  }
  $("pipeline-save-msg").classList.add("hidden");
  refreshPipelineState().then(renderPipelineEditor);
}

function removePipelineStep(idx) {
  pipelineState.steps.splice(idx, 1);
  if (!pipelineState.steps.length || pipelineState.selectedIdx === idx) {
    pipelineState.selectedIdx = null;
  } else if (pipelineState.selectedIdx !== null && pipelineState.selectedIdx > idx) {
    pipelineState.selectedIdx -= 1;
  }
  $("pipeline-save-msg").classList.add("hidden");
  refreshPipelineState().then(renderPipelineEditor);
}

function renderPipelineFlow() {
  const flow = $("pipeline-flow");
  flow.replaceChildren();
  if (!pipelineState.steps.length) {
    const empty = document.createElement("div");
    empty.className = "pipeline-drop-empty";
    const pipeGraphic = document.createElement("span");
    setIcon(pipeGraphic, "pipe");
    const msg = document.createElement("span");
    msg.textContent = "Arraste funções da esquerda para cá (ou clique nelas) para construir o seu pipeline de arquivos.";
    empty.append(pipeGraphic, msg);
    flow.append(empty);
    return;
  }

  const issueSteps = new Set((pipelineState.validation?.issues || []).map((it) => it.step_index));
  const transitions = pipelineState.validation?.transitions || [];

  flow.append(makeDropSlot(0));
  pipelineState.steps.forEach((step, idx) => {
    const meta = pipelineState.opById[step.op_id];
    if (!meta) return;

    const node = document.createElement("div");
    node.className = "pipe-node";
    node.draggable = true;
    node.style.setProperty("--c", COLORS[meta.color] || COLORS.multi);
    node.classList.toggle("selected", pipelineState.selectedIdx === idx);
    node.classList.toggle("invalid", issueSteps.has(idx));

    const num = document.createElement("span");
    num.className = "pipe-node-num";
    num.textContent = String(idx + 1);

    const icon = document.createElement("span");
    icon.className = "pipe-item-icon fa";
    setIcon(icon, meta.icon);

    const body = document.createElement("div");
    body.className = "pipe-node-body";
    const title = document.createElement("span");
    title.className = "pipe-node-title";
    title.textContent = meta.label;
    const summary = document.createElement("span");
    summary.className = "pipe-node-summary";
    summary.textContent = summarizePipelineStep(step, meta);
    body.append(title, summary);

    const actions = document.createElement("div");
    actions.className = "pipe-node-actions";

    const upBtn = document.createElement("button");
    upBtn.type = "button";
    upBtn.className = "pipe-mini-btn fa pipe-move-btn";
    setIcon(upBtn, "caret-up");
    upBtn.title = "Mover etapa para cima";
    upBtn.setAttribute("aria-label", "Mover etapa para cima");
    upBtn.disabled = idx === 0;
    upBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      movePipelineStepTo(idx, idx - 1);
    });

    const downBtn = document.createElement("button");
    downBtn.type = "button";
    downBtn.className = "pipe-mini-btn fa pipe-move-btn";
    setIcon(downBtn, "caret-down");
    downBtn.title = "Mover etapa para baixo";
    downBtn.setAttribute("aria-label", "Mover etapa para baixo");
    downBtn.disabled = idx === pipelineState.steps.length - 1;
    downBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      movePipelineStepTo(idx, idx + 2);
    });

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "pipe-mini-btn fa danger pipe-del-btn";
    setIcon(delBtn, "trash-can");
    delBtn.title = "Remover etapa";
    delBtn.setAttribute("aria-label", "Remover etapa");
    delBtn.disabled = false;
    delBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      removePipelineStep(idx);
    });

    actions.append(upBtn, downBtn, delBtn);
    node.append(num, icon, body, actions);

    node.addEventListener("click", () => {
      pipelineState.selectedIdx = idx;
      renderPipelineFlow();
      renderPipelineEditor();
    });
    node.addEventListener("dragstart", (event) => {
      pipelineState.dragPayload = { kind: "move", fromIndex: idx };
      if (event.dataTransfer) {
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", JSON.stringify(pipelineState.dragPayload));
      }
      flow.classList.add("dragging");
    });
    node.addEventListener("dragend", () => {
      pipelineState.dragPayload = null;
      flow.classList.remove("dragging", "drag-over");
    });

    flow.append(node);

    if (idx < pipelineState.steps.length - 1) {
      const tr = transitions.find((t) => t.from_index === idx);
      const nextMeta = pipelineState.opById[pipelineState.steps[idx + 1].op_id];
      const conn = document.createElement("div");
      conn.className = "pipe-connector";
      conn.dataset.insertIdx = String(idx + 1);
      if (tr && !tr.compatible) conn.classList.add("invalid");
      else if (nextMeta) conn.style.setProperty("--conn-c", COLORS[nextMeta.color] || COLORS.multi);
      const pill = document.createElement("span");
      pill.className = "pipe-connector-pill";
      if (tr) {
        pill.textContent = tr.compatible
          ? `${tr.from_label} → ${tr.to_label}`
          : `${tr.from_label} ✕ ${tr.to_label}`;
        if (tr.message) conn.title = tr.message;
      } else {
        pill.textContent = "→";
      }
      conn.append(pill);
      conn.addEventListener("dragover", (event) => {
        if (!pipelineState.dragPayload) return;
        event.preventDefault();
        event.stopPropagation();
        conn.classList.add("drag-over");
      });
      conn.addEventListener("dragleave", () => {
        conn.classList.remove("drag-over");
      });
      conn.addEventListener("drop", (event) => {
        event.preventDefault();
        event.stopPropagation();
        conn.classList.remove("drag-over");
        handlePipelineDropAt(idx + 1);
      });
      flow.append(conn);
    } else {
      flow.append(makeDropSlot(idx + 1));
    }
  });
}

function updateSelectedNodeSummary() {
  const idx = pipelineState.selectedIdx;
  if (idx === null || !pipelineState.steps[idx]) return;
  const step = pipelineState.steps[idx];
  const meta = pipelineState.opById[step.op_id];
  const nodes = $("pipeline-flow").querySelectorAll(".pipe-node");
  if (nodes[idx] && meta) {
    const summaryEl = nodes[idx].querySelector(".pipe-node-summary");
    if (summaryEl) summaryEl.textContent = summarizePipelineStep(step, meta);
  }
}

function renderPipelineCropEditor(box, step, stepIdx) {
  const v = step.values;
  const mode = v.mode || "Automático";

  const parseMargins = (raw) => {
    const parts = String(raw || "10, 10, 10, 10").split(",").map((s) => Number.parseFloat(s.trim()));
    if (parts.length === 1 && Number.isFinite(parts[0])) return [parts[0], parts[0], parts[0], parts[0]];
    if (parts.length === 4 && parts.every((n) => Number.isFinite(n))) return parts;
    return [10, 10, 10, 10];
  };

  const autoWrap = document.createElement("div");
  autoWrap.className = "list";
  const manualWrap = document.createElement("div");
  manualWrap.className = "list";

  const syncCropMode = (nextMode) => {
    v.mode = nextMode;
    autoWrap.classList.toggle("hidden", nextMode === "Manual");
    manualWrap.classList.toggle("hidden", nextMode !== "Manual");
    updateSelectedNodeSummary();
    syncPipelineControls();
  };

  box.append(makeSegmented("Modo de corte", ["Automático", "Manual"], mode, syncCropMode));

  // Visual diagram of margins
  const diagram = document.createElement("div");
  diagram.className = "pipeline-crop-diagram";
  const outer = document.createElement("div");
  outer.className = "pipeline-crop-outer";
  const inner = document.createElement("div");
  inner.className = "pipeline-crop-inner";
  outer.append(inner);
  diagram.append(outer);

  const vals = parseMargins(v.margins);
  const paintDiagram = () => {
    const [l, r, t, b] = parseMargins(v.margins);
    const clampPct = (mm) => Math.max(0, Math.min(42, (Math.max(0, mm) / 210) * 100 * 2.2));
    const lp = clampPct(l);
    const rp = clampPct(r);
    const tp = clampPct(t);
    const bp = clampPct(b);
    inner.style.left = `${lp.toFixed(1)}%`;
    inner.style.right = `${rp.toFixed(1)}%`;
    inner.style.top = `${tp.toFixed(1)}%`;
    inner.style.bottom = `${bp.toFixed(1)}%`;
  };
  paintDiagram();

  const grid = document.createElement("div");
  grid.className = "pipeline-crop-grid";
  const sides = ["Esquerda (mm)", "Direita (mm)", "Superior (mm)", "Inferior (mm)"];
  const inputs = [];
  sides.forEach((labelText, sIdx) => {
    const cell = document.createElement("div");
    cell.className = "pipeline-crop-cell";
    const lbl = document.createElement("label");
    lbl.textContent = labelText;
    const inp = document.createElement("input");
    inp.type = "number";
    inp.min = "0";
    inp.step = "0.5";
    inp.value = String(vals[sIdx]);
    inp.addEventListener("input", () => {
      const nums = inputs.map((el) => {
        const parsed = Number.parseFloat(el.value);
        return Number.isFinite(parsed) && parsed >= 0 ? parsed : 0;
      });
      v.margins = nums.join(", ");
      paintDiagram();
      updateSelectedNodeSummary();
    });
    inputs.push(inp);
    cell.append(lbl, inp);
    grid.append(cell);
  });

  autoWrap.append(diagram, grid);

  // Manual mode pauses the pipeline at this exact step for user interaction.
  manualWrap.append(makePipelineManualNotice());

  box.append(autoWrap, manualWrap);
  syncCropMode(mode);

  const pagesMeta = pipelineState.opById.crop.fields.find((f) => f.key === "pages");
  if (pagesMeta) {
    const pagesEl = buildFieldElement({ ...pagesMeta, value: v.pages || "" });
    const pagesInp = pagesEl.querySelector("input");
    pagesInp.addEventListener("input", () => {
      v.pages = pagesInp.value;
      updateSelectedNodeSummary();
    });
    box.append(pagesEl);
  }
}

function renderPipelineRedactEditor(box, step, stepIdx) {
  const v = step.values;
  const mode = v.mode || "Automática";
  const catalogItems = anonymizeEntities.length
    ? anonymizeEntities
    : String(v.entities || "").split(",").filter(Boolean).map((key) => ({ key, label: key.toUpperCase() }));
  const selected = new Set(String(v.entities || "").split(",").map((s) => s.trim()).filter(Boolean));
  if (!selected.size && v.entities === undefined) {
    catalogItems.forEach((it) => selected.add(it.key));
    v.entities = Array.from(selected).join(",");
  }

  const autoWrap = document.createElement("div");
  const manualWrap = document.createElement("div");

  const syncMode = (next) => {
    v.mode = next;
    autoWrap.classList.toggle("hidden", next === "Manual");
    manualWrap.classList.toggle("hidden", next !== "Manual");
    updateSelectedNodeSummary();
  };

  box.append(makeSegmented("Modo de anonimização", ["Automático", "Manual"], mode === "Automática" ? "Automático" : mode, syncMode));

  const list = document.createElement("div");
  list.className = "entity-list";
  for (const item of catalogItems) {
    const row = document.createElement("label");
    row.className = "entity-item";
    const chk = document.createElement("input");
    chk.type = "checkbox";
    chk.checked = selected.has(item.key);
    chk.addEventListener("change", () => {
      if (chk.checked) selected.add(item.key);
      else selected.delete(item.key);
      v.entities = Array.from(selected).join(",");
      updateSelectedNodeSummary();
    });
    const lbl = document.createElement("span");
    lbl.textContent = item.label;
    row.append(chk, lbl);
    list.append(row);
  }
  autoWrap.append(list);

  manualWrap.append(makePipelineManualNotice());

  box.append(autoWrap, manualWrap);
  syncMode(mode);

  const pagesMeta = pipelineState.opById.redact.fields.find((f) => f.key === "pages");
  if (pagesMeta) {
    const pagesEl = buildFieldElement({ ...pagesMeta, value: v.pages || "" });
    pagesEl.querySelector("input").addEventListener("input", (e) => {
      v.pages = e.target.value;
      updateSelectedNodeSummary();
    });
    box.append(pagesEl);
  }
}

function renderPipelineSignEditor(box, step, stepIdx) {
  const v = step.values;
  const mode = v.mode || "Automática";
  const fieldsMap = Object.fromEntries(pipelineState.opById.sign.fields.map((f) => [f.key, f]));

  const autoWrap = document.createElement("div");
  const manualWrap = document.createElement("div");

  const syncMode = (next) => {
    v.mode = next;
    autoWrap.classList.toggle("hidden", next === "Manual");
    manualWrap.classList.toggle("hidden", next !== "Manual");
    updateSelectedNodeSummary();
  };

  box.append(makeSegmented("Modo da assinatura", ["Automático", "Manual"], mode === "Automática" ? "Automático" : mode, syncMode));

  const textField = buildFieldElement({ ...fieldsMap.text, value: v.text || "" });
  const fontField = buildFieldElement({ ...fieldsMap.font, value: v.font || fieldsMap.font.value });
  const posField = buildFieldElement({ ...fieldsMap.position, value: v.position || fieldsMap.position.value });

  textField.querySelector("input").addEventListener("input", (e) => {
    v.text = e.target.value;
    updateSelectedNodeSummary();
  });
  fontField.querySelector("select").addEventListener("change", (e) => {
    v.font = e.target.value;
  });
  posField.querySelector("select").addEventListener("change", (e) => {
    v.position = e.target.value;
  });

  const imgBtn = document.createElement("button");
  imgBtn.type = "button";
  imgBtn.className = "btn ghost btn-sm";
  imgBtn.textContent = v.image_name ? `PNG: ${v.image_name} (trocar)` : "Usar imagem PNG (opcional)";
  imgBtn.addEventListener("click", async () => {
    const baseDepth = pipelineState.returnView === "list" ? 3 : 2;
    const restorePipeline = async () => {
      card.classList.add("viewer-mode");
      await api.fit_viewer(1060, 620);
      setHeader(pipelineState.name || tr("pipe_create", "Criar pipeline"), "pink", { back: true, depth: baseDepth });
      showView("pipeline");
    };
    await pickSinglePngWithAppPicker({
      label: "Imagem PNG da assinatura",
      color: "pink",
      depth: baseDepth + 1,
      onRestore: restorePipeline,
      onPicked: (picked) => {
        v.image_path = picked.path;
        v.image_name = picked.name;
        imgBtn.textContent = `PNG: ${picked.name} (trocar)`;
        updateSelectedNodeSummary();
      },
    });
  });

  autoWrap.append(textField, fontField, posField, imgBtn);

  manualWrap.append(makePipelineManualNotice());

  box.append(autoWrap, manualWrap);
  syncMode(mode);

  const pagesEl = buildFieldElement({ ...fieldsMap.pages, value: v.pages || "" });
  pagesEl.querySelector("input").addEventListener("input", (e) => {
    v.pages = e.target.value;
    updateSelectedNodeSummary();
  });
  box.append(pagesEl);
}

function renderPipelineManualModeEditor(box, step, meta) {
  const v = step.values;
  const currentMode = v.mode === "Manual" ? "Manual" : "Automático";
  const autoWrap = document.createElement("div");
  autoWrap.className = "list";
  const manualWrap = document.createElement("div");
  manualWrap.className = "list";

  const syncMode = (next) => {
    v.mode = next;
    autoWrap.classList.toggle("hidden", next === "Manual");
    manualWrap.classList.toggle("hidden", next !== "Manual");
    updateSelectedNodeSummary();
  };

  box.append(makeSegmented("Modo", ["Automático", "Manual"], currentMode, syncMode));

  if (meta.id === "word_redact" || meta.id === "excel_redact") {
    const catalogItems = anonymizeEntities.length
      ? anonymizeEntities
      : String(v.entities || "").split(",").filter(Boolean).map((key) => ({ key, label: key.toUpperCase() }));
    const selected = new Set(String(v.entities || "").split(",").map((s) => s.trim()).filter(Boolean));
    if (!selected.size && v.entities === undefined) {
      catalogItems.forEach((it) => selected.add(it.key));
      v.entities = Array.from(selected).join(",");
    }
    const list = document.createElement("div");
    list.className = "entity-list";
    for (const item of catalogItems) {
      const row = document.createElement("label");
      row.className = "entity-item";
      const chk = document.createElement("input");
      chk.type = "checkbox";
      chk.checked = selected.has(item.key);
      chk.addEventListener("change", () => {
        if (chk.checked) selected.add(item.key);
        else selected.delete(item.key);
        v.entities = Array.from(selected).join(",");
        updateSelectedNodeSummary();
      });
      const lbl = document.createElement("span");
      lbl.textContent = item.label;
      row.append(chk, lbl);
      list.append(row);
    }
    autoWrap.append(list);
  } else {
    const skipKeys = new Set(["mode", "terms", "crop_boxes", "placements"]);
    for (const field of meta.fields || []) {
      if (skipKeys.has(field.key) || field.kind === "name" || field.kind === "folder") continue;
      const el = buildFieldElement({ ...field, value: v[field.key] ?? field.value });
      const control = el.querySelector(`[data-key="${field.key}"]`);
      const onFieldChange = () => {
        v[field.key] = control ? control.value : "";
        updateSelectedNodeSummary();
      };
      if (control) {
        if (control.tagName === "SELECT") control.addEventListener("change", onFieldChange);
        else if (control.type === "hidden") {
          for (const chipBtn of el.querySelectorAll(".format-chip")) {
            chipBtn.addEventListener("click", onFieldChange);
          }
          control.addEventListener("change", onFieldChange);
        } else {
          control.addEventListener("input", onFieldChange);
        }
      }
      autoWrap.append(el);
    }
  }

  manualWrap.append(makePipelineManualNotice());
  box.append(autoWrap, manualWrap);
  syncMode(currentMode);
}

function renderPipelineEditor() {
  const workspace = $("pipeline-workspace");
  const col = $("pipeline-editor-col");
  const box = $("pipeline-editor-body");
  box.replaceChildren();
  const idx = pipelineState.selectedIdx;
  const isOpen = idx !== null && Boolean(pipelineState.steps[idx]);
  if (workspace) workspace.classList.toggle("editor-open", isOpen);
  col.classList.toggle("open", isOpen);
  col.setAttribute("aria-hidden", String(!isOpen));
  if (!isOpen) {
    return;
  }

  const step = pipelineState.steps[idx];
  const meta = pipelineState.opById[step.op_id];
  if (!meta) return;

  const header = document.createElement("div");
  header.className = "pipeline-step-header";
  const icon = document.createElement("span");
  icon.className = "pipe-item-icon fa";
  icon.style.setProperty("--c", COLORS[meta.color] || COLORS.multi);
  setIcon(icon, meta.icon);
  const info = document.createElement("div");
  info.className = "pipe-item-meta";
  const title = document.createElement("span");
  title.className = "pipe-item-name";
  title.textContent = `Etapa ${idx + 1}: ${meta.label}`;
  const io = document.createElement("span");
  io.className = "pipe-item-io";
  io.textContent = `${meta.input_label} → ${type_label_client(stepOutputType(step), meta)}`;
  info.append(title, io);
  header.append(icon, info);
  box.append(header);

  if (step.op_id === "crop") {
    renderPipelineCropEditor(box, step, idx);
    return;
  }
  if (step.op_id === "redact") {
    renderPipelineRedactEditor(box, step, idx);
    return;
  }
  if (step.op_id === "sign") {
    renderPipelineSignEditor(box, step, idx);
    return;
  }
  if (INTERACTIVE_PIPELINE_OPS.has(step.op_id)) {
    renderPipelineManualModeEditor(box, step, meta);
    return;
  }

  const isFinal = idx === pipelineState.steps.length - 1;
  for (const field of meta.fields || []) {
    if ((field.kind === "name" || field.kind === "folder") && !isFinal) {
      continue;
    }
    const el = buildFieldElement({ ...field, value: step.values[field.key] ?? field.value });
    const control = el.querySelector(`[data-key="${field.key}"]`);
    const onFieldChange = () => {
      step.values[field.key] = control ? control.value : "";
      updateSelectedNodeSummary();
      if (field.key === "format") {
        io.textContent = `${meta.input_label} → ${type_label_client(stepOutputTypeClient(step), meta)}`;
        refreshPipelineState({ renderPalette: true, renderFlow: true });
      }
    };
    if (control) {
      if (control.tagName === "SELECT") {
        control.addEventListener("change", onFieldChange);
      } else if (control.type === "hidden") {
        for (const chipBtn of el.querySelectorAll(".format-chip")) {
          chipBtn.addEventListener("click", onFieldChange);
        }
        control.addEventListener("change", onFieldChange);
      } else {
        control.addEventListener("input", onFieldChange);
      }
    }
    box.append(el);
  }

  if (step.op_id === "watermark") {
    const imgBtn = document.createElement("button");
    imgBtn.type = "button";
    imgBtn.className = "btn ghost btn-sm";
    imgBtn.textContent = step.values.image_name
      ? `PNG: ${step.values.image_name} (trocar)`
      : "Ou escolher imagem PNG";
    imgBtn.addEventListener("click", async () => {
      const baseDepth = pipelineState.returnView === "list" ? 3 : 2;
      const restorePipeline = async () => {
        card.classList.add("viewer-mode");
        await api.fit_viewer(1060, 620);
        setHeader(pipelineState.name || tr("pipe_create", "Criar pipeline"), "pink", { back: true, depth: baseDepth });
        showView("pipeline");
      };
      await pickSinglePngWithAppPicker({
        label: "Imagem PNG da marca d'água",
        color: "pink",
        depth: baseDepth + 1,
        onRestore: restorePipeline,
        onPicked: (picked) => {
          step.values.image_path = picked.path;
          step.values.image_name = picked.name;
          imgBtn.textContent = `PNG: ${picked.name} (trocar)`;
          updateSelectedNodeSummary();
        },
      });
    });
    box.append(imgBtn);
  }
}

function stepOutputType(step) {
  return stepOutputTypeClient(step);
}

function type_label_client(ioType, meta) {
  const labels = {
    pdf: "PDF",
    docx: "Word (.docx)",
    pptx: "PowerPoint (.pptx)",
    xlsx: "Excel (.xlsx)",
    md: "Markdown (.md)",
    html: "HTML",
    txt: "TXT",
    json: "JSON",
    csv: "CSV",
    bib: "BibTeX (.bib)",
    ris: "RIS (.ris)",
    xml: "XML / MODS (.xml)",
    nbib: "NBIB (.nbib)",
    rdf: "RDF (.rdf)",
    enw: "EndNote (.enw)",
  };
  if (labels[ioType]) return labels[ioType];
  if (ioType && ioType.startsWith("folder(")) return `Pasta (${ioType.slice(7, -1).toUpperCase()})`;
  return meta ? meta.output_label : String(ioType || "").toUpperCase();
}

async function openPipeline(savedRecord = null, returnView = "hub", { keepDraft = false } = {}) {
  await ensurePipelineCatalog();
  pipelineState.existing = await api.list_pipelines();
  pipelineReturnPending = null;
  pipelineState.returnView = returnView;
  closePipelineUnsavedConfirm();
  $("pipeline-error").textContent = "";
  $("pipeline-save-msg").classList.add("hidden");
  $("pipeline-icon-popover").classList.add("hidden");

  if (savedRecord) {
    pipelineState.editingId = savedRecord.id || null;
    pipelineState.name = savedRecord.name || "";
    pipelineState.icon = savedRecord.icon || "pipe";
    pipelineState.steps = (savedRecord.steps || []).map((step) => {
      const meta = pipelineState.opById[step.op_id];
      const baseVals = meta ? defaultStepValues(meta) : {};
      return {
        uid: pipelineState.nextUid++,
        op_id: step.op_id,
        values: { ...baseVals, ...(step.values || {}) },
      };
    });
    pipelineState.selectedIdx = null;
    $("pipeline-output-name").value = savedRecord.output_name || "";
  } else if (!keepDraft) {
    pipelineState.editingId = null;
    pipelineState.name = "";
    pipelineState.icon = pickRandomPipelineIcon();
    pipelineState.steps = [];
    pipelineState.selectedIdx = null;
    $("pipeline-output-name").value = "";
  }

  const deleteBtn = $("pipeline-delete");
  if (deleteBtn) deleteBtn.classList.toggle("hidden", !pipelineState.editingId);
  closePipelineFilterPopover();
  renderPipelineFilters();
  renderPipelineIconPicker();
  syncPipelineIdentityUi();
  renderPipelinePalette();
  renderPipelineFlow();
  renderPipelineEditor();
  await refreshPipelineState({ renderPalette: true, renderFlow: true });
  if (!keepDraft) {
    pipelineState.initialSnapshot = pipelineSnapshot();
  }
  card.classList.add("viewer-mode");
  await api.fit_viewer(1060, 620);
  const titleText = pipelineState.name || tr("pipe_create", "Criar pipeline");
  setHeader(titleText, "pink", { back: true, depth: returnView === "list" ? 3 : 2 });
  showView("pipeline");
}

function exitPipeline({ force = false } = {}) {
  if (!force && isPipelineDirty()) {
    askPipelineUnsavedConfirm();
    return;
  }
  closePipelineDeleteConfirm();
  closePipelineUnsavedConfirm();
  closePipelineFilterPopover();
  pipelineReturnPending = null;
  pipelineState.initialSnapshot = "";
  $("pipeline-icon-popover").classList.add("hidden");
  card.classList.remove("viewer-mode");
  if (pipelineState.returnView === "list") {
    openPipelineList();
    return;
  }
  openPipelineHub();
}

function pipelineAllowsMultipleInputs(meta) {
  return Boolean(meta);
}

function renderPipelineUseFiles() {
  const box = $("pipeline-use-files");
  box.replaceChildren();
  const saved = pipelineUseState.record;
  const firstMeta = saved && saved.steps.length ? pipelineState.opById[saved.steps[0].op_id] : null;
  const multiple = pipelineAllowsMultipleInputs(firstMeta);

  if (!pipelineUseState.inputPaths.length) {
    const empty = document.createElement("div");
    empty.className = "pipeline-use-empty";
    empty.textContent = multiple ? "Adicione um ou mais arquivos" : "Selecione o arquivo de entrada";
    box.append(empty);
  } else {
    pipelineUseState.inputPaths.forEach((fullPath, idx) => {
      const chip = document.createElement("div");
      chip.className = "pipeline-use-file-chip";
      const lbl = document.createElement("span");
      lbl.className = "pipeline-use-file-name";
      lbl.textContent = fullPath.split(/[\\/]/).pop();
      lbl.title = fullPath;
      const rm = document.createElement("button");
      rm.type = "button";
      rm.className = "pipe-mini-btn danger";
      rm.textContent = "×";
      rm.title = "Remover arquivo";
      rm.addEventListener("click", () => {
        pipelineUseState.inputPaths.splice(idx, 1);
        renderPipelineUseFiles();
        validatePipelineUseUi();
      });
      chip.append(lbl, rm);
      box.append(chip);
    });
  }
  $("pipeline-use-add").textContent = multiple && pipelineUseState.inputPaths.length ? "Adicionar mais" : "Selecionar";
}

async function validatePipelineUseUi() {
  const saved = pipelineUseState.record;
  const errEl = $("pipeline-use-error");
  const runBtn = $("pipeline-use-run");
  if (!saved || !pipelineUseState.inputPaths.length) {
    errEl.textContent = "";
    runBtn.disabled = true;
    return;
  }
  const check = await api.validate_pipeline(saved.steps, pipelineUseState.inputPaths);
  if (!check.valid && check.issues.length) {
    errEl.textContent = check.issues[0].message;
    runBtn.disabled = true;
  } else {
    errEl.textContent = "";
    runBtn.disabled = false;
  }
}

async function openPipelineUse(savedRecord, { keepFiles = false } = {}) {
  await ensurePipelineCatalog();
  pipelineReturnPending = null;
  pipelineUseState.record = savedRecord;
  if (!keepFiles) {
    pipelineUseState.inputPaths = [];
  }

  const iconEl = $("pipeline-use-icon");
  iconEl.style.color = COLORS.pink;
  setIcon(iconEl, savedRecord.icon || "pipe");

  const chainLabels = (savedRecord.steps || []).map((s) => pipelineState.opById[s.op_id]?.label || s.op_id);
  $("pipeline-use-chain").textContent = chainLabels.join(" ➔ ");
  const firstMeta = savedRecord.steps.length ? pipelineState.opById[savedRecord.steps[0].op_id] : null;
  $("pipeline-use-req").textContent = firstMeta ? `Entrada: ${firstMeta.input_label}` : "";
  $("pipeline-use-output").value = savedRecord.output_name || "";
  $("pipeline-use-error").textContent = "";
  const manualNotice = $("pipeline-use-manual-notice");
  if (manualNotice) {
    const hasManual = pipelineHasManualSteps(savedRecord.steps);
    manualNotice.textContent = "Este pipeline possui etapa(s) manual(is): a execução será pausada para sua interação antes de concluir.";
    manualNotice.classList.toggle("hidden", !hasManual);
  }

  renderPipelineUseFiles();
  await validatePipelineUseUi();

  card.classList.remove("viewer-mode");
  setHeader(savedRecord.name, "pink", { back: true, depth: 3 });
  showView("pipeline-use");
  fit();
}

async function launchPipelineUseExecution(stepsOverride = null) {
  const saved = pipelineUseState.record;
  if (!saved) return;
  const stepsToRun = stepsOverride || saved.steps;
  const outName = $("pipeline-use-output").value.trim();
  const lastMeta = pipelineState.opById[stepsToRun[stepsToRun.length - 1].op_id];

  state.resultReturnView = "pipeline-use";
  state.op = {
    id: lastMeta ? lastMeta.id : stepsToRun[stepsToRun.length - 1].op_id,
    label: saved.name,
    color: "pink",
  };

  state.lastRun = {
    kind: "pipeline",
    inputPaths: [...pipelineUseState.inputPaths],
    steps: stepsToRun.map((s) => ({ op_id: s.op_id, values: { ...(s.values || {}) } })),
    outputName: outName,
  };
  const started = await api.start_pipeline(pipelineUseState.inputPaths, stepsToRun, outName);
  if (!started) {
    $("pipeline-use-error").textContent = "Já existe um processo em andamento.";
    return;
  }
  bumpLocalHomeUsage("pipeline");
  setHeader(saved.name, state.op.color, { depth: 3 });
  setProgressState("Iniciando pipeline…", 0);
  showView("progress");
  fit();
  pollJob();
}

async function openManualViewerForPipelineStep(stepIdx, fileIdx = 0) {
  const session = pipelineRunSession;
  if (!session) return;
  const step = session.steps[stepIdx];
  const meta = pipelineState.opById[step.op_id];
  const isPerFile = PER_FILE_MANUAL_OPS.has(step.op_id) && session.currentPaths.length > 1;
  if (isPerFile) {
    if (!session.manualQueue || session.manualQueue.stepIndex !== stepIdx) {
      session.manualQueue = {
        stepIndex: stepIdx,
        files: [...session.currentPaths],
        fileIndex: fileIdx,
        perFileValues: new Array(session.currentPaths.length),
      };
    } else {
      session.manualQueue.fileIndex = fileIdx;
    }
  } else {
    session.manualQueue = null;
  }
  const activeQueue = session.manualQueue;
  const totalFiles = activeQueue ? activeQueue.files.length : session.currentPaths.length;
  const targetPath = activeQueue ? activeQueue.files[fileIdx] : session.currentPaths[0];
  const baseName = targetPath.split(/[\\/]/).pop() || "arquivo";
  const isLastStep = stepIdx === session.steps.length - 1;
  const isLastFile = !activeQueue || fileIdx >= totalFiles - 1;
  const actionLabel = activeQueue
    ? (!isLastFile
      ? `Próximo arquivo (${fileIdx + 1}/${totalFiles})`
      : (isLastStep ? `Concluir pipeline (${fileIdx + 1}/${totalFiles})` : `Continuar pipeline (${fileIdx + 1}/${totalFiles})`))
    : (isLastStep ? "Concluir pipeline" : "Continuar pipeline");

  pipelineReturnPending = { mode: "session", stepIndex: stepIdx, fileIndex: fileIdx };
  const labelSuffix = activeQueue ? ` • ${baseName} (${fileIdx + 1}/${totalFiles})` : "";
  state.op = {
    id: step.op_id,
    label: `${session.record.name} (${stepIdx + 1}/${session.steps.length})${labelSuffix}`,
    color: meta?.color || "pink",
  };
  state.paths = [targetPath];
  state.fileItems = [{ path: targetPath, checked: true }];
  const v = step.values || {};
  const fallbackName = session.outputName || baseName || "saida";

  if (step.op_id === "crop") {
    cropState = {
      mode: "Manual",
      margins: v.margins || "10, 10, 10, 10",
      pages: v.pages || "",
      name: fallbackName,
      page: 1,
      pageCount: 1,
      pagesInfo: [],
      zoom: 1.0,
      applyAll: true,
      allBox: defaultCropBox(),
      perPage: {},
    };
    await openCropViewer();
    if (activeQueue) setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
    $("crop-viewer-apply").textContent = actionLabel;
    return;
  }
  if (step.op_id === "redact") {
    redactState = {
      mode: "Manual",
      entities: new Set(),
      pages: v.pages || "",
      name: fallbackName,
      tool: "text",
      page: 1,
      pageCount: 1,
      pagesInfo: [],
      zoom: 1.0,
      wordsByPage: {},
      placements: [],
      activeId: null,
      nextId: 1,
    };
    await openRedactViewer();
    if (activeQueue) setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
    $("redact-viewer-apply").textContent = actionLabel;
    return;
  }
  if (step.op_id === "sign") {
    const defaultFont = Object.keys(signatureFonts)[0] || "";
    const prefs = session.lastSignPrefs || {};
    const useImg = prefs.source ? prefs.source === "Imagem PNG" : Boolean(v.image_path);
    signState = {
      mode: "Manual",
      source: useImg ? "Imagem PNG" : "Texto",
      text: prefs.text !== undefined ? prefs.text : (v.text || ""),
      font: prefs.font || v.font || defaultFont,
      imagePath: prefs.image_path !== undefined ? prefs.image_path : (v.image_path || ""),
      imageName: prefs.image_name !== undefined ? prefs.image_name : (v.image_name || ""),
      imagePreview: prefs.image_preview || "",
      imageRatio: prefs.image_ratio || 2.6,
      position: v.position || "",
      pages: v.pages || "",
      name: fallbackName,
      page: 1,
      pageCount: 1,
      pagesInfo: [],
      zoom: 1.0,
      placements: [],
      activeId: null,
      nextId: 1,
    };
    await openSignViewer();
    if (activeQueue) {
      setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
    }
    $("viewer-apply").textContent = actionLabel;
    return;
  }
  if (ORGANIZE_VIEWER_OPS[step.op_id]) {
    const cfg = organizeOpCfg(step.op_id);
    organizeState = {
      opId: step.op_id,
      kind: cfg.kind,
      action: cfg.action,
      fieldKey: cfg.fieldKey,
      mode: "Manual",
      specValue: v[cfg.fieldKey] || "",
      splitMode: v.split_mode || "Automático",
      name: fallbackName,
      pages: [],
      activeIndex: 0,
      zoom: 1.0,
    };
    await openOrganizeViewer();
    $("organize-viewer-apply").textContent = actionLabel;
    return;
  }
  if (step.op_id === "word_redact") {
    wordRedactState = {
      mode: "Manual",
      entities: new Set(),
      name: fallbackName,
      terms: [],
      zoom: 1.0,
    };
    await openWordRedactViewer();
    $("word-redact-apply").textContent = actionLabel;
    return;
  }
  if (step.op_id === "excel_redact") {
    excelRedactState = {
      mode: "Manual",
      entities: new Set(),
      name: fallbackName,
      sheets: [],
      activeSheetIndex: 0,
      selections: [],
      zoom: 1.0,
    };
    await openExcelRedactViewer();
    $("excel-redact-apply").textContent = actionLabel;
    return;
  }
  if (step.op_id === "image_crop" || step.op_id === "image_resize" || step.op_id === "image_rotate") {
    state.paths = [...session.currentPaths];
    state.fileItems = session.currentPaths.map((p) => ({ path: p, checked: true }));
    const parsedDeg = Number.parseFloat(v.rotate_deg);
    const tf = String(v.transform || "");
    const initialDeg = Number.isFinite(parsedDeg)
      ? parsedDeg
      : tf.includes("270") ? 270
      : tf.includes("180") ? 180
      : step.op_id === "image_rotate" && !tf.toLowerCase().includes("espelhar") ? 90
      : 0;
    const initialFlipH = v.flip_h === "Sim" || tf.toLowerCase().includes("horizontal");
    const initialFlipV = v.flip_v === "Sim" || tf.toLowerCase().includes("vertical");
    imageEditState = {
      opId: step.op_id,
      mode: "Manual",
      index: 0,
      zoom: 1.0,
      cropEnabled: step.op_id === "image_crop",
      previewResult: false,
      cropRatio: "free",
      cropBox: defaultImageCropBox(step.op_id === "image_crop"),
      rotateDeg: initialDeg,
      flipH: initialFlipH,
      flipV: initialFlipV,
      width: v.width || "",
      height: v.height || "",
      keepAspect: (v.keep_aspect || "Sim") !== "Não",
      transform: v.transform || "90° horário",
      margins: v.margins || "10, 10, 10, 10",
      aspectRatio: v.aspect_ratio || "Livre",
      name: fallbackName,
      loaded: {},
    };
    await openImageEditor();
    $("img-edit-apply").textContent = actionLabel;
  }
}

async function runPipelineSegment(startIdx, endIdxExclusive, isFinal) {
  const session = pipelineRunSession;
  if (!session) return;
  const slice = session.steps.slice(startIdx, endIdxExclusive);
  const lastMeta = pipelineState.opById[slice[slice.length - 1].op_id];
  state.resultReturnView = "pipeline-use";
  state.op = {
    id: lastMeta ? lastMeta.id : slice[slice.length - 1].op_id,
    label: session.record.name,
    color: "pink",
  };
  state.lastPipelineSegment = {
    kind: "segment",
    paths: [...session.currentPaths],
    steps: slice,
    outputName: isFinal ? session.outputName : "",
    isFinal: Boolean(isFinal),
  };
  const started = await api.start_pipeline_segment(
    session.currentPaths,
    slice,
    isFinal ? session.outputName : "",
    isFinal,
  );
  if (!started) {
    $("pipeline-use-error").textContent = "Já existe um processo em andamento.";
    return;
  }
  if (isFinal) {
    bumpLocalHomeUsage("pipeline");
  }
  setHeader(session.record.name, "pink", { depth: 3 });
  setProgressState(isFinal ? "Processando pipeline…" : "Preparando próxima etapa manual…", 0);
  showView("progress");
  fit();
  pollJob();
}

async function advancePipelineSession() {
  const session = pipelineRunSession;
  if (!session) return;
  const nextManualIdx = findNextManualStep(session.steps, session.nextIndex);
  if (nextManualIdx === -1) {
    await runPipelineSegment(session.nextIndex, session.steps.length, true);
    return;
  }
  if (nextManualIdx === session.nextIndex) {
    await openManualViewerForPipelineStep(nextManualIdx);
    return;
  }
  session.pausedManualIndex = nextManualIdx;
  await runPipelineSegment(session.nextIndex, nextManualIdx, false);
}

async function resumePipelineFromManualStep(confirmedValues) {
  const pending = pipelineReturnPending;
  const session = pipelineRunSession;
  pipelineReturnPending = null;
  restoreViewerApplyLabels();
  if (!pending || !session) return;
  const idx = pending.stepIndex;
  const step = session.steps[idx];
  const mergedVals = { ...(step?.values || {}), ...(confirmedValues || {}), mode: "Manual" };
  if (step && step.op_id === "sign" && signState) {
    session.lastSignPrefs = {
      source: signState.source,
      text: signState.text || "",
      font: signState.font || "",
      image_path: signState.imagePath || "",
      image_name: signState.imageName || "",
      image_preview: signState.imagePreview || "",
      image_ratio: signState.imageRatio || 2.6,
    };
  }
  if (session.manualQueue && session.manualQueue.stepIndex === idx) {
    session.manualQueue.perFileValues[session.manualQueue.fileIndex] = mergedVals;
    const nextFileIdx = session.manualQueue.fileIndex + 1;
    if (nextFileIdx < session.manualQueue.files.length) {
      await openManualViewerForPipelineStep(idx, nextFileIdx);
      return;
    }
    if (step) {
      step.values = { ...mergedVals };
      step.per_file_values = [...session.manualQueue.perFileValues];
    }
    session.manualQueue = null;
  } else if (step) {
    step.values = mergedVals;
  }
  const followingManualIdx = findNextManualStep(session.steps, idx + 1);
  if (followingManualIdx === -1) {
    await runPipelineSegment(idx, session.steps.length, true);
  } else {
    session.pausedManualIndex = followingManualIdx;
    await runPipelineSegment(idx, followingManualIdx, false);
  }
}

function closePipelineErrorDialog() {
  pipelineErrorContext = null;
  const dlg = $("pipeline-error-dialog");
  if (dlg) dlg.classList.add("hidden");
}

function openPipelineErrorDialog(job) {
  const dlg = $("pipeline-error-dialog");
  if (!dlg) {
    showResult(job);
    return;
  }
  pipelineErrorContext = job;
  const canRepair = Boolean(job.can_repair_pdf);
  const canSkip = Boolean(job.can_skip);
  setIcon($("pipeline-err-icon"), canRepair ? "screwdriver-wrench" : "triangle-exclamation");
  $("pipeline-err-title").textContent = canRepair
    ? "Erro ao processar o PDF"
    : "Erro em uma etapa do pipeline";
  const parts = [];
  if (job.failed_step_label) parts.push(`Etapa: ${job.failed_step_label}`);
  if (job.failed_file_name) parts.push(`Arquivo: ${job.failed_file_name}`);
  if (job.message) parts.push(job.message);
  $("pipeline-err-detail").textContent = parts.join("\n");
  $("pipeline-err-question").textContent = canRepair
    ? (canSkip
      ? "Deseja tentar reparar o arquivo, pular este arquivo ou encerrar o pipeline?"
      : "Deseja tentar reparar o arquivo?")
    : (canSkip
      ? "Deseja continuar o pipeline ignorando este arquivo?"
      : "Não foi possível continuar o pipeline.");
  $("pipeline-err-repair").classList.toggle("hidden", !canRepair);
  $("pipeline-err-skip").classList.toggle("hidden", !canSkip);
  dlg.classList.remove("hidden");
}

async function handlePipelineErrorRepair() {
  const ctx = pipelineErrorContext;
  closePipelineErrorDialog();
  if (!ctx) return;
  const seg = state.lastPipelineSegment;
  if (seg && seg.kind === "segment" && api.start_repair_and_retry_pipeline_segment) {
    const started = await api.start_repair_and_retry_pipeline_segment(
      seg.paths, seg.steps, seg.outputName, seg.isFinal, ctx.failed_file || "",
    );
    if (started) {
      setProgressState("Reparando PDF e retomando pipeline…", 10);
      showView("progress");
      fit();
      pollJob();
    }
    return;
  }
  const last = state.lastRun;
  if (last && last.kind === "pipeline") {
    const started = await api.start_repair_and_retry_pipeline(
      last.paths, last.steps, last.outputName, ctx.failed_file || "",
    );
    if (started) {
      setProgressState("Reparando PDF e reexecutando pipeline…", 10);
      showView("progress");
      fit();
      pollJob();
    }
  }
}

async function handlePipelineErrorSkip() {
  const ctx = pipelineErrorContext;
  closePipelineErrorDialog();
  if (!ctx || !ctx.failed_file) return;
  const seg = state.lastPipelineSegment;
  const target = ctx.failed_file;
  if (seg && seg.kind === "segment") {
    const dropIdx = seg.paths.findIndex((p) => p === target);
    const nextPaths = seg.paths.filter((p) => p !== target);
    if (!nextPaths.length) {
      await handlePipelineErrorCancel();
      return;
    }
    const nextSteps = seg.steps.map((s, sIdx) => {
      if (sIdx === 0 && dropIdx >= 0 && Array.isArray(s.per_file_values)) {
        const pf = s.per_file_values.filter((_, idx) => idx !== dropIdx);
        return { ...s, per_file_values: pf };
      }
      return s;
    });
    state.lastPipelineSegment = { ...seg, paths: nextPaths, steps: nextSteps };
    if (pipelineRunSession) pipelineRunSession.currentPaths = [...nextPaths];
    const started = await api.start_pipeline_segment(nextPaths, nextSteps, seg.outputName, seg.isFinal);
    if (started) {
      setProgressState("Continuando pipeline sem o arquivo com erro…", 5);
      showView("progress");
      fit();
      pollJob();
    }
    return;
  }
  const last = state.lastRun;
  if (last && last.kind === "pipeline") {
    const nextPaths = last.paths.filter((p) => p !== target);
    if (!nextPaths.length) {
      await handlePipelineErrorCancel();
      return;
    }
    state.lastRun = { ...last, paths: nextPaths };
    const started = await api.start_pipeline(nextPaths, last.steps, last.outputName);
    if (started) {
      setProgressState("Continuando pipeline sem o arquivo com erro…", 5);
      showView("progress");
      fit();
      pollJob();
    }
  }
}

async function handlePipelineErrorCancel() {
  const ctx = pipelineErrorContext;
  closePipelineErrorDialog();
  pipelineRunSession = null;
  state.lastPipelineSegment = null;
  await api.cancel_pipeline_session?.();
  if (ctx) {
    showResult({ ...ctx, can_repair_pdf: false, can_skip: false });
  }
}

async function onPipelineSegmentPaused(job) {
  const session = pipelineRunSession;
  if (!session || (!job.path && !(Array.isArray(job.paths) && job.paths.length))) {
    showResult({ state: "error", message: "Não foi possível continuar o pipeline." });
    return;
  }
  session.currentPaths = Array.isArray(job.paths) && job.paths.length ? job.paths : [job.path];
  session.nextIndex = typeof session.pausedManualIndex === "number" ? session.pausedManualIndex : session.nextIndex;
  await openManualViewerForPipelineStep(session.nextIndex);
}

async function processPipelineUse() {
  const saved = pipelineUseState.record;
  if (!saved || !pipelineUseState.inputPaths.length) return;
  const steps = saved.steps.map((s) => ({ op_id: s.op_id, values: { ...(s.values || {}) } }));

  if (!pipelineHasManualSteps(steps)) {
    await launchPipelineUseExecution(steps);
    return;
  }

  pipelineRunSession = {
    record: saved,
    steps,
    nextIndex: 0,
    pausedManualIndex: null,
    manualQueue: null,
    lastSignPrefs: null,
    currentPaths: [...pipelineUseState.inputPaths],
    outputName: $("pipeline-use-output").value.trim(),
  };
  state.lastPipelineSegment = null;
  closePipelineErrorDialog();
  await advancePipelineSession();
}

async function returnFromPipelineViewer() {
  const pending = pipelineReturnPending;
  pipelineReturnPending = null;
  pipelineRunSession = null;
  restoreViewerApplyLabels();
  await api.cancel_pipeline_session?.();
  if (pending && (pending.mode === "use" || pending.mode === "session") && pipelineUseState.record) {
    await openPipelineUse(pipelineUseState.record, { keepFiles: true });
    return;
  }
  openPipelineList();
}

function shouldUseEasyFilesFor(typeKey) {
  if (viewerMode === "EasyFiles") return true;
  if (viewerMode === "Personalizado") {
    return customViewers[typeKey] === "EasyFiles";
  }
  return false;
}

async function openOutputFile(targetPath, { returnView = "result", opId = null, title = null, color = null, fromHistory = false, forceInternal = false } = {}) {
  const lower = (targetPath || "").toLowerCase();
  if (opId === "compare" || opId === "excel_compare") {
    await openCompareViewer(fromHistory ? targetPath : null, returnView, title, color);
    return;
  }
  if (lower.endsWith(".docx") && (forceInternal || shouldUseEasyFilesFor("docx") || !(await api.has_external_word_app()))) {
    await openWordViewer(targetPath, returnView, title, color);
    return;
  }
  if (lower.endsWith(".pptx") && (forceInternal || shouldUseEasyFilesFor("pptx") || !(await api.has_external_powerpoint_app()))) {
    await openPowerPointViewer(targetPath, returnView, title, color);
    return;
  }
  if ((lower.endsWith(".xlsx") || lower.endsWith(".xlsm")) && (forceInternal || shouldUseEasyFilesFor("xlsx") || !(await api.has_external_excel_app()))) {
    await openExcelViewer(targetPath, returnView, title, color);
    return;
  }
  if ((lower.endsWith(".md") || lower.endsWith(".markdown")) && (forceInternal || shouldUseEasyFilesFor("md") || !(await api.has_external_markdown_app()))) {
    await openMarkdownViewer(targetPath, returnView, title, color);
    return;
  }
  if (lower.endsWith(".pdf") && (forceInternal || shouldUseEasyFilesFor("pdf") || !(await api.has_external_pdf_app()))) {
    await openPdfViewer(targetPath, returnView, title, color);
    return;
  }
  if ((lower.endsWith(".html") || lower.endsWith(".htm")) && (forceInternal || shouldUseEasyFilesFor("html"))) {
    await openHtmlViewer(targetPath, returnView, title, color);
    return;
  }
  if (lower.endsWith(".eml") && (forceInternal || shouldUseEasyFilesFor("eml"))) {
    await openEmlViewer(targetPath, returnView, title, color);
    return;
  }
  const isKnownText = TEXT_VIEWER_EXTS.some((ext) => lower.endsWith(ext));
  if (isKnownText && (forceInternal || shouldUseEasyFilesFor("txt") || !(await api.has_external_text_app()))) {
    await openTextViewer(targetPath, returnView, title, color);
    return;
  }
  if (forceInternal) {
    await openTextViewer(targetPath, returnView, title, color);
    return;
  }
  if (fromHistory) {
    await api.open_history_item(targetPath);
  } else {
    await api.open_result();
  }
}

function applyUpdateUi(info) {
  updateStatus = info || { available: false, checked: false, download: { state: "idle" } };
  const hasUpdate = Boolean(updateStatus.available);
  const gearDot = $("gear-dot");
  const aboutDot = $("settings-about-dot");
  if (gearDot) gearDot.classList.toggle("hidden", !hasUpdate);
  if (aboutDot) aboutDot.classList.toggle("hidden", !hasUpdate);
  const gearBtn = $("gear");
  if (gearBtn) {
    gearBtn.title = hasUpdate
      ? `${tr("update_available", "Nova atualização")} v${updateStatus.latest_version}`
      : tr("settings", "Configurações");
  }

  const cardBox = $("about-update-card");
  if (!cardBox) return;
  cardBox.classList.toggle("hidden", !hasUpdate);
  if (!hasUpdate) return;

  $("about-update-title").textContent = `Nova atualização disponível: v${updateStatus.latest_version}`;
  $("about-update-sub").textContent = `Versão atual: v${updateStatus.current_version}`;
  const dl = updateStatus.download || { state: "idle" };
  const btn = $("about-update-btn");
  const errEl = $("about-update-error");
  btn.classList.toggle("hidden", !updateStatus.installer_url && dl.state === "idle");
  if (dl.state === "downloading") {
    btn.disabled = true;
    btn.textContent = dl.message || "Baixando…";
    errEl.textContent = "";
  } else if (dl.state === "launched") {
    btn.disabled = false;
    btn.textContent = "Instalador aberto";
    errEl.textContent = "";
  } else if (dl.state === "error") {
    btn.disabled = false;
    btn.textContent = "Tentar novamente";
    errEl.textContent = dl.message || "Não foi possível baixar a atualização.";
  } else {
    btn.disabled = false;
    btn.textContent = "Atualizar";
    errEl.textContent = "";
  }
}

window.refreshUpdateUi = async () => {
  if (!api || typeof api.get_update_status !== "function") return;
  applyUpdateUi(await api.get_update_status());
};

function pollUpdateDownload() {
  clearTimeout(updatePollTimer);
  updatePollTimer = setTimeout(async () => {
    const info = await api.get_update_status();
    applyUpdateUi(info);
    if (info.download && info.download.state === "downloading") {
      pollUpdateDownload();
    }
  }, 300);
}

async function openAbout() {
  closeMinimizeMenu();
  if (state.view === "settings" && warnUnsavedSettings()) return;
  const info = await api.get_app_info();
  const list = $("about-list");
  list.replaceChildren();
  const versionText = info.commit ? `${info.version} (${info.commit})` : info.version;
  const rows = [
    ["Versão", versionText],
    ["Última atualização", info.last_updated],
    ["Ferramentas disponíveis", `${info.operations_count} funções em ${info.categories_count} categorias`],
    ["Motor OCR", info.ocr_engine],
    ["Conversão Office", info.office_status],
    ["Abrir arquivos via", info.viewer_mode],
    ["Ambiente", info.runtime],
    ["Pasta de downloads", info.download_dir || "Padrão do sistema"],
  ];
  for (const [label, value] of rows) {
    const row = document.createElement("div");
    row.className = "about-row";
    const keyEl = document.createElement("span");
    keyEl.className = "about-key";
    keyEl.textContent = label;
    const valEl = document.createElement("span");
    valEl.className = "about-val";
    valEl.textContent = value;
    row.append(keyEl, valEl);
    list.append(row);
  }
  await window.refreshUpdateUi();
  if (!updateStatus.checked && typeof api.check_for_updates === "function") {
    api.check_for_updates().then((fresh) => applyUpdateUi(fresh)).catch(() => {});
  }
  card.classList.remove("viewer-mode");
  setHeader(tr("about", "Informações"), "multi", { back: true, depth: 2 });
  showView("about");
  fit();
}

function quitApplication() {
  closeMinimizeMenu();
  if (state.view === "settings" && warnUnsavedSettings()) return;
  api.quit();
}

async function openProcessedInPicker(targetPath, { returnView = "result", opId = null, title = null, color = null, fromHistory = false } = {}) {
  const raw = String(targetPath || "").trim();
  if (!raw) throw new Error("Não há resultado disponível para abrir.");
  const info = api.path_info ? await api.path_info(raw) : { exists: true, is_dir: false, path: raw, parent: "" };
  if (!info.exists) throw new Error("Arquivo ou pasta não encontrado no computador.");
  const isDir = Boolean(info.is_dir);
  const label = title || (isDir ? "Abrir pasta" : "Arquivo processado");
  await openFilePicker(
    { id: "__result__", label, color: color || "multi" },
    {
      initialDir: isDir ? info.path : info.parent,
      initialPaths: isDir ? [] : [info.path],
      autoPreview: !isDir,
      singleSelect: true,
      customExts: ["*"],
      title: label,
      color: color || "multi",
      depth: returnView === "history" ? 2 : operationDepth() + 1,
      onConfirm: async (paths) => {
        const chosen = paths[0];
        if (!chosen) return;
        await openOutputFile(chosen, {
          returnView,
          opId,
          title: chosen.split(/[\\/]/).pop() || label,
          color,
          fromHistory,
          forceInternal: true,
        });
      },
      onCancel: () => {
        if (state.view === "file-picker") {
          if (returnView === "history") openHistory();
          else {
            setHeader(state.op?.label || "Resultado", state.op?.color || "multi", { back: true, depth: operationDepth() });
            showView("result");
            fit();
          }
        }
      },
    },
  );
}

function isHistoryClearConfirmOpen() {
  const modal = $("history-clear-confirm");
  return Boolean(modal && !modal.classList.contains("hidden"));
}

function closeHistoryClearConfirm() {
  const modal = $("history-clear-confirm");
  if (modal) modal.classList.add("hidden");
}

function askHistoryClearConfirm() {
  setIcon($("history-clear-icon"), "triangle-exclamation");
  $("history-clear-confirm").classList.remove("hidden");
  $("history-clear-cancel").focus();
}

async function openHistory() {
  const items = await api.get_history();
  const list = $("history-list");
  list.replaceChildren();
  $("history-error").textContent = "";
  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "history-empty";
    empty.textContent = "Nenhum arquivo gerado ainda.";
    list.append(empty);
  } else {
    for (const item of items) {
      const row = document.createElement("div");
      row.className = "history-row";

      const icon = document.createElement("span");
      icon.className = "fa history-icon";
      icon.style.color = COLORS[item.color] || COLORS.multi;
      setIcon(icon, item.icon || "file-lines");

      const info = document.createElement("div");
      info.className = "history-info";
      const name = document.createElement("span");
      name.className = "history-name";
      name.textContent = item.name;
      name.title = item.path;
      const meta = document.createElement("span");
      meta.className = "history-meta";
      const when = item.date ? `${item.date} ${item.time}` : item.time;
      meta.textContent = `${item.op_label} • ${when}`;
      info.append(name, meta);

      const openBtn = document.createElement("button");
      openBtn.type = "button";
      openBtn.className = "btn ghost btn-sm";
      openBtn.textContent = "Abrir";
      openBtn.addEventListener("click", async () => {
        $("history-error").textContent = "";
        try {
          const info = api.path_info ? await api.path_info(item.path) : null;
          if (info && !info.exists) {
            throw new Error("Arquivo ou pasta não encontrado no computador.");
          }
          if (info && info.is_dir) {
            await openProcessedInPicker(item.path, {
              returnView: "history",
              opId: item.op_id,
              title: item.op_label,
              color: item.color,
              fromHistory: true,
            });
          } else {
            await openOutputFile(item.path, {
              returnView: "history",
              opId: item.op_id,
              title: item.op_label,
              color: item.color,
              fromHistory: true,
            });
          }
        } catch (error) {
          $("history-error").textContent = `Não foi possível abrir o resultado: ${error.message || error}`;
        }
      });

      row.append(icon, info, openBtn);
      list.append(row);
    }
  }
  setHeader("Histórico", "multi", { back: true, depth: 1 });
  showView("history");
  fit();
}

function setProgressState(message = "Processando…", percent = null, filesLabel = "") {
  $("progress-text").textContent = message || "Processando…";
  const filesEl = $("progress-files");
  if (filesEl) {
    filesEl.textContent = filesLabel || "";
    filesEl.classList.toggle("hidden", !filesLabel);
  }
  const fill = document.querySelector("#view-progress .progress-fill");
  if (!fill) return;
  if (typeof percent === "number" && Number.isFinite(percent)) {
    fill.classList.add("determinate");
    fill.style.width = `${Math.max(0, Math.min(100, percent))}%`;
  } else {
    fill.classList.remove("determinate");
    fill.style.width = "";
  }
}

async function runOperation(values) {
  syncCheckedPaths();
  if (!state.paths.length) {
    $("error").textContent = "Marque ao menos um arquivo.";
    return;
  }
  state.lastRun = {
    kind: "op",
    opId: state.op.id,
    paths: [...state.paths],
    values: { ...(values || {}) },
  };
  const started = await api.start(state.op.id, state.paths, values);
  if (!started) {
    $("error").textContent = "Já existe um processo em andamento.";
    return;
  }
  bumpLocalHomeUsage(categoryIdForOperation(state.op.id));
  setHeader(state.op.label, state.op.color, { depth: operationDepth() });
  setProgressState("Processando…", null);
  showView("progress");
  fit();
  pollJob();
}

// Waits for the background job; keeps the progress screen at least 800 ms so it never just flashes.
function pollJob() {
  clearInterval(state.poll);
  const started = Date.now();
  state.poll = setInterval(async () => {
    const job = await api.job_status();
    if (job.state === "running") {
      if (job.message || typeof job.percent === "number" || job.files_label) {
        setProgressState(job.message || "Processando…", job.percent, job.files_label || "");
      }
      return;
    }
    clearInterval(state.poll);
    if (job.state === "paused") {
      onPipelineSegmentPaused(job);
      return;
    }
    if (job.state === "error" && job.is_pipeline && (job.can_repair_pdf || job.can_skip)) {
      const wait = Math.max(0, 500 - (Date.now() - started));
      setTimeout(() => openPipelineErrorDialog(job), wait);
      return;
    }
    if (job.state === "done" || job.state === "error") {
      pipelineRunSession = null;
      state.lastPipelineSegment = null;
    }
    const wait = Math.max(0, 800 - (Date.now() - started));
    setTimeout(() => showResult(job), wait);
  }, 150);
}

async function repairAndRetryLastOperation() {
  const last = state.lastRun;
  if (!last) return;
  let started = false;
  if (last.kind === "pipeline") {
    started = await api.start_repair_and_retry_pipeline(last.inputPaths, last.steps, last.outputName);
  } else {
    started = await api.start_repair_and_retry(last.opId, last.paths, last.values);
  }
  if (!started) {
    $("open-error").textContent = "Já existe um processo em andamento.";
    return;
  }
  $("open-error").textContent = "";
  setHeader(state.op.label, state.op.color, { depth: operationDepth() });
  setProgressState("Reparando PDF…", 5);
  showView("progress");
  fit();
  pollJob();
}

function showResult(job) {
  const icon = $("result-icon");
  const text = $("result-text");
  const canOpen = job.state === "done" && Boolean(job.path);
  const canRepair = job.state === "error" && Boolean(job.can_repair_pdf) && Boolean(state.lastRun);
  state.lastResultPath = canOpen ? job.path : "";
  $("open-error").textContent = "";
  $("open-result").classList.toggle("hidden", !canOpen);
  const repairBtn = $("repair-retry-result");
  if (repairBtn) {
    setIcon($("repair-retry-icon"), "screwdriver-wrench");
    repairBtn.classList.toggle("hidden", !canRepair);
  }
  $("close-result").className = (canOpen || canRepair) ? "btn ghost" : "btn primary";
  if (job.state === "done") {
    setIcon(icon, "circle-check");
    icon.style.color = "#4ADE80";
    let msg = job.repaired
      ? `PDF reparado e salvo em:\n${job.path}`
      : `Arquivo salvo em:\n${job.path}`;
    if (Array.isArray(job.warnings) && job.warnings.length) {
      msg += `\n\nAvisos (${job.warnings.length}):\n` + job.warnings.slice(0, 4).join("\n");
    }
    text.textContent = msg;
  } else {
    setIcon(icon, "triangle-exclamation");
    icon.style.color = "#F87171";
    let msg = job.message || "Não foi possível concluir.";
    if (job.repair_attempted) {
      msg += "\n\n(A tentativa de reparo também não conseguiu corrigir o arquivo.)";
    }
    text.textContent = msg;
  }
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("result");
  fit();
}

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
    card.classList.toggle("compact", width < 220);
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
  setTxt("settings-home-mode-label", "home_mode");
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

function syncSettingsDirtyUi() {
  const dirty = hasSettingsChanges();
  $("settings-apply").disabled = !dirty;
  $("settings-discard").disabled = !dirty;
  if (!dirty) {
    $("settings-warning").textContent = "";
    $("settings-warning").classList.add("hidden");
  }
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

// ----- entry points -----

// Called by the tray menu (through WebApi.show): opens the operation, or the main screen when no operation is given.
window.openFrom = async (opId) => {
  await booted;
  homeEditMode = false;
  stopHomeDrag();
  clearTimeout(hidingTimer);
  card.classList.remove("rise", "sink");
  void card.offsetWidth; // restart the slide-up animation
  card.classList.add("rise");
  if (opId && operations[opId]) {
    beginOperation(operations[opId], []);
  } else {
    try {
      applySettings(await api.get_settings());
    } catch (_) {
      // keep cached settings if bridge fails
    }
    renderMain();
  }
};

function registerOperations(node) {
  for (const op of node.operations || []) operations[op.id] = op;
  for (const child of node.groups || []) registerOperations(child);
}

const ready = new Promise((resolve) => {
  if (window.pywebview && window.pywebview.api) {
    resolve(window.pywebview.api);
  } else {
    window.addEventListener("pywebviewready", () => resolve(window.pywebview.api));
  }
});

function bindViewerWindowDrag() {
  const bar = document.querySelector(".topbar");
  if (!bar) return;
  let dragState = null;
  let rafPending = false;
  let latestDx = 0;
  let latestDy = 0;

  const stopDrag = () => {
    if (!dragState) return;
    if (bar.hasPointerCapture?.(dragState.pointerId)) {
      try {
        bar.releasePointerCapture(dragState.pointerId);
      } catch (_) {
        // ignore if already released
      }
    }
    dragState = null;
    rafPending = false;
    bar.classList.remove("dragging");
  };

  bar.addEventListener("pointerdown", async (event) => {
    if (!card.classList.contains("viewer-mode") || event.button !== 0 || !api) return;
    if (event.target.closest("button, a, input, select, .icon-btn")) return;
    event.preventDefault();
    const state = {
      pointerId: event.pointerId,
      startX: event.screenX,
      startY: event.screenY,
      ready: false,
    };
    dragState = state;
    bar.classList.add("dragging");
    if (bar.setPointerCapture) {
      try {
        bar.setPointerCapture(event.pointerId);
      } catch (_) {
        // ignore on synthetic test events
      }
    }
    await api.start_window_drag();
    if (dragState === state) {
      state.ready = true;
    }
  });

  window.addEventListener("pointermove", (event) => {
    if (!dragState || !dragState.ready) return;
    latestDx = event.screenX - dragState.startX;
    latestDy = event.screenY - dragState.startY;
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(() => {
      rafPending = false;
      if (!dragState || !dragState.ready || !api) return;
      api.drag_window(latestDx, latestDy);
    });
  });

  window.addEventListener("pointerup", stopDrag);
  window.addEventListener("pointercancel", stopDrag);
}

function bindViewerWindowResize() {
  const handles = document.querySelectorAll(".win-resize[data-edge]");
  if (!handles.length) return;
  let resizeState = null;
  let rafPending = false;
  let latestDx = 0;
  let latestDy = 0;

  const stopResize = () => {
    if (!resizeState) return;
    if (resizeState.handle?.hasPointerCapture?.(resizeState.pointerId)) {
      try {
        resizeState.handle.releasePointerCapture(resizeState.pointerId);
      } catch (_) {
        // ignore if already released
      }
    }
    resizeState = null;
    rafPending = false;
    document.body.classList.remove("win-resizing");
  };

  for (const handle of handles) {
    handle.addEventListener("pointerdown", async (event) => {
      if (!card.classList.contains("viewer-mode") || event.button !== 0 || !api?.start_window_resize) return;
      event.preventDefault();
      event.stopPropagation();
      const state = {
        handle,
        pointerId: event.pointerId,
        startX: event.screenX,
        startY: event.screenY,
        ready: false,
      };
      resizeState = state;
      document.body.classList.add("win-resizing");
      if (handle.setPointerCapture) {
        try {
          handle.setPointerCapture(event.pointerId);
        } catch (_) {
          // ignore on synthetic test events
        }
      }
      await api.start_window_resize(handle.dataset.edge);
      if (resizeState === state) state.ready = true;
    });
  }

  window.addEventListener("pointermove", (event) => {
    if (!resizeState || !resizeState.ready) return;
    latestDx = event.screenX - resizeState.startX;
    latestDy = event.screenY - resizeState.startY;
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(() => {
      rafPending = false;
      if (!resizeState || !resizeState.ready || !api?.resize_window) return;
      api.resize_window(latestDx, latestDy);
    });
  });

  window.addEventListener("pointerup", stopResize);
  window.addEventListener("pointercancel", stopResize);
}

function bindPipelineSplitter(splitterId, side) {
  const splitter = $(splitterId);
  const workspace = $("pipeline-workspace");
  if (!splitter || !workspace) return;
  const cfg = {
    filters: { cssVar: "--pipeline-filter-width", defaultWidth: 268, minSelf: 190, dir: 1 },
    left: { cssVar: "--pipeline-palette-width", defaultWidth: 235, minSelf: 185, dir: 1 },
    right: { cssVar: "--pipeline-editor-width", defaultWidth: 265, minSelf: 215, dir: -1 },
  }[side];
  if (!cfg) return;
  const { cssVar, defaultWidth, minSelf, dir } = cfg;
  const minFlow = 300;

  const readPaneWidth = (varName, fallback) => {
    const raw = parseFloat(getComputedStyle(workspace).getPropertyValue(varName));
    return Number.isFinite(raw) && raw > 0 ? raw : fallback;
  };

  const currentWidth = () => readPaneWidth(cssVar, defaultWidth);

  const applyWidth = (desired) => {
    const filtersOpen = workspace.classList.contains("filters-open");
    const editorOpen = workspace.classList.contains("editor-open");
    const filtersW = filtersOpen ? readPaneWidth("--pipeline-filter-width", 268) : 0;
    const paletteW = readPaneWidth("--pipeline-palette-width", 235);
    const editorW = editorOpen ? readPaneWidth("--pipeline-editor-width", 265) : 0;
    const othersWidth =
      side === "filters" ? paletteW + editorW
      : side === "left" ? filtersW + editorW
      : filtersW + paletteW;
    const splittersWidth = 10 + (filtersOpen ? 10 : 0) + (editorOpen ? 10 : 0);
    const maxSelf = Math.max(minSelf, workspace.clientWidth - othersWidth - splittersWidth - minFlow);
    const clamped = Math.max(minSelf, Math.min(maxSelf, Math.round(desired)));
    workspace.style.setProperty(cssVar, `${clamped}px`);
  };

  splitter.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    if (side === "filters" && !workspace.classList.contains("filters-open")) return;
    if (side === "right" && !workspace.classList.contains("editor-open")) return;
    event.preventDefault();
    const startX = event.clientX;
    const startWidth = currentWidth();
    splitter.classList.add("dragging");
    workspace.classList.add("resizing");
    if (splitter.setPointerCapture) {
      try {
        splitter.setPointerCapture(event.pointerId);
      } catch (_) {
        // ignore synthetic events
      }
    }

    const onMove = (moveEvent) => {
      const dx = moveEvent.clientX - startX;
      applyWidth(startWidth + dx * dir);
    };

    const onEnd = () => {
      splitter.classList.remove("dragging");
      workspace.classList.remove("resizing");
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onEnd);
      window.removeEventListener("pointercancel", onEnd);
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onEnd);
    window.addEventListener("pointercancel", onEnd);
  });

  splitter.addEventListener("dblclick", () => {
    workspace.style.setProperty(cssVar, `${defaultWidth}px`);
  });

  splitter.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const step = event.key === "ArrowRight" ? 16 : -16;
    applyWidth(currentWidth() + step * dir);
  });
}

const booted = ready.then(async (bridge) => {
  api = bridge;
  catalog = await api.get_catalog();
  signatureFonts = await api.get_signature_fonts();
  textFonts = await api.get_text_fonts();
  anonymizeEntities = await api.get_anonymize_entities();
  for (const category of catalog) registerOperations(category);
  setIcon($("back"), "arrow-left");
  setIcon($("viewer-mode-help-btn"), "circle-question");
  setIcon($("home-mode-help-btn"), "circle-question");
  setIcon($("home-edit-icon"), "pen-to-square");
  setIcon($("history-btn"), "clock-rotate-left");
  setIcon($("gear-icon"), "gear");
  setIcon($("pipeline-filter-icon"), "filter");
  setIcon($("pipeline-hide-invalid-icon"), "eye-slash");
  setIcon($("pick-folder"), "folder-open");
  setIcon($("minimize-icon"), "minus");
  setIcon($("about-update-icon"), "download");
  setIcon($("menu-quit-icon"), "power-off");
  setIcon($("viewer-prev"), "chevron-left");
  setIcon($("viewer-next"), "chevron-right");
  setIcon($("redact-prev"), "chevron-left");
  setIcon($("redact-next"), "chevron-right");
  setIcon($("crop-prev"), "chevron-left");
  setIcon($("crop-next"), "chevron-right");
  setIcon($("img-edit-prev"), "chevron-left");
  setIcon($("img-edit-next"), "chevron-right");
  setIcon($("pdf-prev"), "chevron-left");
  setIcon($("pdf-next"), "chevron-right");
  bindZoomControls("viewer", () => (signState ? signState.zoom || 1 : 1), setSignZoom, "viewer-stage");
  bindZoomControls("redact", () => (redactState ? redactState.zoom || 1 : 1), setRedactZoom, "redact-stage");
  bindZoomControls("word-redact", () => (wordRedactState ? wordRedactState.zoom || 1 : 1), applyWordRedactZoom, "word-redact-stage");
  bindZoomControls("excel-redact", () => (excelRedactState ? excelRedactState.zoom || 1 : 1), applyExcelRedactZoom, "excel-redact-stage");
  bindZoomControls("crop", () => (cropState ? cropState.zoom || 1 : 1), setCropZoom, "crop-stage");
  bindZoomControls("organize", () => (organizeState ? organizeState.zoom || 1 : 1), setOrganizeZoom, "organize-stage");
  bindZoomControls("img-edit", () => (imageEditState ? imageEditState.zoom || 1 : 1), setImageEditorZoom, "img-edit-stage");
  bindZoomControls("compare", () => compareZoom, applyCompareZoom);
  bindZoomControls("word", () => wordZoom, applyWordZoom);
  bindZoomControls("eml-editor", () => (emlEditorState ? emlEditorState.zoom || 1 : 1), applyEmlEditorZoom);
  bindZoomControls("pdf", () => (pdfViewerState ? pdfViewerState.zoom || 1 : 1), setPdfViewerZoom, "pdf-stage");

  // Always intercept Ctrl+Scroll so WebView2 never zooms the UI chrome; zoom the active file instead.
  window.addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return;
    event.preventDefault();
    const spec = activeViewerZoomSpec();
    if (!spec) return;
    const delta = event.deltaY < 0 ? 0.15 : -0.15;
    spec.set(spec.get() + delta);
  }, { passive: false });

  // While holding Ctrl over sandboxed preview iframes (Word/PPTX/MD/HTML/Compare), capture Ctrl+Scroll for file zoom.
  const setCtrlZoomShield = (active) => {
    document.body.classList.toggle(
      "ctrl-zoom-active",
      Boolean(active && (state.view === "word-viewer" || state.view === "compare-viewer" || state.view === "eml-editor" || (state.view === "organize-viewer" && organizeState && organizeState.kind !== "pdf"))),
    );
  };
  window.addEventListener("keydown", (event) => {
    if (event.key === "Control") setCtrlZoomShield(true);
  });
  window.addEventListener("keyup", (event) => {
    if (event.key === "Control") setCtrlZoomShield(false);
  });
  window.addEventListener("blur", () => setCtrlZoomShield(false));
  bindStagePan("viewer-stage");
  bindStagePan("redact-stage");
  bindStagePan("crop-stage");
  bindStagePan("img-edit-stage");
  bindStagePan("pdf-stage");
  bindViewerWindowDrag();
  bindViewerWindowResize();
  bindEmlEditorSplitter();
  bindPipelineSplitter("pipeline-splitter-filters", "filters");
  bindPipelineSplitter("pipeline-splitter-left", "left");
  bindPipelineSplitter("pipeline-splitter-right", "right");
  $("back").addEventListener("click", goBack);
  $("history-btn").addEventListener("click", openHistory);
  $("history-btn").addEventListener("mouseenter", () => typeHint(tr("history", "Histórico")));
  $("history-btn").addEventListener("mouseleave", clearHint);
  $("gear").addEventListener("click", openSettingsHub);
  $("gear").addEventListener("mouseenter", () => typeHint(tr("settings", "Configurações")));
  $("gear").addEventListener("mouseleave", clearHint);
  for (const btn of document.querySelectorAll("#language-segmented .seg-btn")) {
    btn.addEventListener("click", () => {
      if (!draftSettings) return;
      draftSettings.language = btn.dataset.lang;
      paintLanguageButtons(draftSettings.language);
      syncSettingsDirtyUi();
    });
  }
  $("icon-size-slider").addEventListener("input", (event) => {
    const size = updateIconSizePreview(event.target.value);
    if (draftSettings) {
      draftSettings.icon_size = size;
      syncSettingsDirtyUi();
    }
  });
  $("text-size-slider").addEventListener("input", (event) => {
    const size = updateTextSizePreview(event.target.value);
    if (draftSettings) {
      draftSettings.text_size = size;
      syncSettingsDirtyUi();
    }
  });
  for (const btn of document.querySelectorAll("#viewer-mode-segmented .seg-btn")) {
    btn.addEventListener("click", () => {
      if (!draftSettings) return;
      draftSettings.viewer_mode = btn.dataset.viewerMode;
      paintViewerModeButtons(draftSettings.viewer_mode, draftSettings.custom_viewers);
      syncSettingsDirtyUi();
    });
  }
  const viewerHelpBtn = $("viewer-mode-help-btn");
  if (viewerHelpBtn) {
    viewerHelpBtn.addEventListener("click", () => {
      const panel = $("viewer-mode-help");
      const nextOpen = panel ? !panel.classList.contains("open") : false;
      setViewerModeHelpOpen(nextOpen);
      fit();
    });
  }
  for (const btn of document.querySelectorAll("#home-mode-segmented .seg-btn")) {
    btn.addEventListener("click", () => {
      if (!draftSettings) return;
      draftSettings.home_mode = btn.dataset.homeMode;
      paintHomeModeButtons(draftSettings.home_mode, draftSettings.home_hidden);
      syncSettingsDirtyUi();
    });
  }
  const homeHelpBtn = $("home-mode-help-btn");
  if (homeHelpBtn) {
    homeHelpBtn.addEventListener("click", () => {
      const panel = $("home-mode-help");
      const nextOpen = panel ? !panel.classList.contains("open") : false;
      setHomeModeHelpOpen(nextOpen);
      fit();
    });
  }
  if ($("home-edit-btn")) {
    $("home-edit-btn").addEventListener("click", startHomeReorder);
  }
  if ($("home-edit-reset")) {
    $("home-edit-reset").addEventListener("click", () => {
      homeEditOrder = [...DEFAULT_HOME_ORDER];
      homeEditHidden = [];
      renderMain();
    });
  }
  if ($("home-edit-cancel")) {
    $("home-edit-cancel").addEventListener("click", cancelHomeReorder);
  }
  if ($("home-edit-save")) {
    $("home-edit-save").addEventListener("click", saveHomeReorder);
  }
  $("settings-apply").addEventListener("click", applyDraftSettings);
  $("settings-discard").addEventListener("click", discardDraftSettings);
  $("minimize").addEventListener("click", () => {
    closeMinimizeMenu();
    if (BACK_ON_MINIMIZE_VIEWS.has(state.view)) {
      goBack();
      return;
    }
    minimizeWindow({ viewer: card.classList.contains("viewer-mode") });
  });
  $("minimize").addEventListener("contextmenu", (event) => {
    event.preventDefault();
    toggleMinimizeMenu();
  });
  $("menu-quit-btn").addEventListener("click", quitApplication);
  document.addEventListener("mousedown", (event) => {
    const menu = $("minimize-menu");
    if (menu.classList.contains("hidden")) return;
    if (!event.target.closest("#minimize-menu") && !event.target.closest("#minimize")) {
      closeMinimizeMenu();
    }
  });
  $("cancel").addEventListener("click", () => {
    if (externalPickerPending) {
      externalPickerPending = null;
      api.close_picker_window?.(false);
    }
    returnTo();
  });
  $("back-result").addEventListener("click", returnTo);
  $("close-result").addEventListener("click", () => minimizeWindow());
  $("pipeline-err-cancel")?.addEventListener("click", handlePipelineErrorCancel);
  $("pipeline-err-skip")?.addEventListener("click", handlePipelineErrorSkip);
  $("pipeline-err-repair")?.addEventListener("click", handlePipelineErrorRepair);
  $("repair-retry-result").addEventListener("click", repairAndRetryLastOperation);
  $("open-result").addEventListener("click", async () => {
    $("open-error").textContent = "";
    try {
      await openProcessedInPicker(state.lastResultPath, {
        returnView: "result",
        opId: state.op ? state.op.id : null,
        title: state.op ? state.op.label : null,
        color: state.op ? state.op.color : null,
        fromHistory: false,
      });
    } catch (error) {
      $("open-error").textContent = `Não foi possível abrir o resultado: ${error.message || error}`;
    }
  });
  $("compare-back").addEventListener("click", exitCompareViewer);
  $("compare-close").addEventListener("click", exitCompareViewer);
  $("word-back").addEventListener("click", exitWordViewer);
  $("word-close").addEventListener("click", exitWordViewer);
  for (const id of ["eml-ed-from", "eml-ed-to", "eml-ed-cc", "eml-ed-bcc", "eml-ed-date", "eml-ed-subject", "eml-ed-body"]) {
    $(id)?.addEventListener("input", scheduleEmlEditorPreview);
  }
  $("eml-ed-now")?.addEventListener("click", () => {
    const d = new Date();
    $("eml-ed-date").value = d.toUTCString();
    scheduleEmlEditorPreview();
  });
  $("eml-editor-preview-toggle")?.addEventListener("click", () => {
    if (!emlEditorState) return;
    emlEditorState.previewVisible = !emlEditorState.previewVisible;
    $("eml-editor-workspace").classList.toggle("preview-hidden", !emlEditorState.previewVisible);
    const btn = $("eml-editor-preview-toggle");
    btn.classList.toggle("active", emlEditorState.previewVisible);
    btn.setAttribute("aria-pressed", String(emlEditorState.previewVisible));
  });
  $("eml-editor-reset")?.addEventListener("click", () => {
    if (!emlEditorState || !emlEditorState.original) return;
    populateEmlEditorFields(emlEditorState.original);
    $("eml-editor-error").textContent = "";
  });
  $("eml-editor-back")?.addEventListener("click", exitEmlEditor);
  $("eml-editor-close")?.addEventListener("click", exitEmlEditor);
  $("eml-editor-save")?.addEventListener("click", submitEmlEditor);
  for (const btn of document.querySelectorAll("#md-mode-tabs .tool-btn")) {
    btn.addEventListener("click", () => setMarkdownTab(btn.dataset.mdTab));
  }
  $("pdf-prev").addEventListener("click", () => loadPdfViewerPage(pdfViewerState.page - 1));
  $("pdf-next").addEventListener("click", () => loadPdfViewerPage(pdfViewerState.page + 1));
  $("pdf-back").addEventListener("click", exitPdfViewer);
  $("pdf-close").addEventListener("click", exitPdfViewer);
  $("pick-folder").addEventListener("click", pickFolder);
  $("form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (externalPickerPending) {
      externalPickerPending = null;
      api.close_picker_window?.(false);
    }
    if (state.op && state.op.id === "sign") {
      submitSignForm();
      return;
    }
    if (state.op && state.op.id === "watermark") {
      submitWatermarkForm();
      return;
    }
    if (state.op && state.op.id === "redact") {
      submitRedactForm();
      return;
    }
    if (state.op && state.op.id === "word_redact") {
      submitWordRedactForm();
      return;
    }
    if (state.op && state.op.id === "excel_redact") {
      submitExcelRedactForm();
      return;
    }
    if (state.op && state.op.id === "crop") {
      submitCropForm();
      return;
    }
    if (state.op && ORGANIZE_VIEWER_OPS[state.op.id]) {
      submitOrganizeForm();
      return;
    }
    if (state.op && (state.op.id === "image_crop" || state.op.id === "image_resize" || state.op.id === "image_rotate")) {
      submitImageToolForm();
      return;
    }
    if (state.op && state.op.id === "eml_edit") {
      openEmlEditor();
      return;
    }
    syncCheckedPaths();
    if (!state.paths.length) {
      $("error").textContent = "Marque ao menos um arquivo.";
      return;
    }
    if (state.op && state.op.pair_only && state.paths.length !== 2) {
      $("error").textContent = "Marque exatamente 2 arquivos para comparar.";
      return;
    }
    const values = {};
    for (const control of event.target.querySelectorAll("[data-key]")) {
      values[control.dataset.key] = control.value;
    }
    runOperation(values);
  });

  $("viewer-prev").addEventListener("click", () => loadViewerPage(signState.page - 1));
  $("viewer-next").addEventListener("click", () => loadViewerPage(signState.page + 1));
  $("viewer-sig-src-text")?.addEventListener("click", () => {
    if (!signState) return;
    signState.source = "Texto";
    for (const p of signState.placements) clampPlacement(p);
    $("viewer-error").textContent = "";
    syncSignViewerEditor();
    renderViewerOverlays();
  });
  $("viewer-sig-src-png")?.addEventListener("click", () => {
    if (!signState) return;
    signState.source = "Imagem PNG";
    $("viewer-error").textContent = "";
    syncSignViewerEditor();
    renderViewerOverlays();
  });
  $("viewer-sig-text")?.addEventListener("input", (event) => {
    if (!signState) return;
    signState.text = event.target.value;
    $("viewer-error").textContent = "";
    renderViewerOverlays();
  });
  $("viewer-sig-font")?.addEventListener("change", (event) => {
    if (!signState) return;
    signState.font = event.target.value;
    syncSignViewerEditor();
    renderViewerOverlays();
  });
  $("viewer-sig-pick-png")?.addEventListener("click", async () => {
    if (!signState) return;
    const savedApply = $("viewer-apply").textContent;
    await pickSinglePngWithAppPicker({
      label: "Imagem PNG da assinatura",
      color: state.op?.color || "pdf",
      depth: operationDepth() + 1,
      onRestore: async () => {
        await openSignViewer({ preservePlacements: true });
        $("viewer-apply").textContent = savedApply;
      },
      onPicked: (picked) => {
        if (!signState) return;
        signState.source = "Imagem PNG";
        signState.imagePath = picked.path;
        signState.imageName = picked.name;
        signState.imagePreview = picked.preview;
        if (picked.width && picked.height) signState.imageRatio = picked.width / picked.height;
        $("viewer-error").textContent = "";
        syncSignViewerEditor();
        renderViewerOverlays();
      },
    });
  });
  $("viewer-remove").addEventListener("click", () => {
    if (signState && signState.activeId !== null) removeSignature(signState.activeId);
  });
  $("viewer-back").addEventListener("click", exitSignViewer);
  $("viewer-close").addEventListener("click", exitSignViewer);
  $("viewer-apply").addEventListener("click", () => {
    if (!signState) return;
    if (signState.source === "Texto" && !String(signState.text || "").trim()) {
      $("viewer-error").textContent = "Informe o texto da assinatura.";
      $("viewer-sig-text")?.focus();
      return;
    }
    if (signState.source === "Imagem PNG" && !signState.imagePath) {
      $("viewer-error").textContent = "Escolha uma imagem PNG da assinatura.";
      return;
    }
    if (!signState.placements.length) {
      $("viewer-error").textContent = "Clique no PDF para posicionar ao menos uma assinatura.";
      return;
    }
    if (pipelineReturnPending) {
      card.classList.remove("viewer-mode");
      resumePipelineFromManualStep(buildSignValues());
      return;
    }
    card.classList.remove("viewer-mode");
    runOperation(buildSignValues());
  });

  $("redact-prev").addEventListener("click", () => loadRedactPage(redactState.page - 1));
  $("redact-next").addEventListener("click", () => loadRedactPage(redactState.page + 1));
  for (const btn of document.querySelectorAll("#view-redact-viewer .tool-btn")) {
    btn.addEventListener("click", () => setRedactTool(btn.dataset.tool));
  }
  $("redact-remove").addEventListener("click", () => {
    if (redactState && redactState.activeId !== null) removeRedactItem(redactState.activeId);
  });
  $("redact-viewer-back").addEventListener("click", exitRedactViewer);
  $("redact-viewer-close").addEventListener("click", exitRedactViewer);
  $("redact-viewer-apply").addEventListener("click", () => {
    if (!redactState || !redactState.placements.length) {
      $("redact-error").textContent = "Selecione texto ou adicione ao menos uma forma para anonimizar.";
      return;
    }
    const serialized = JSON.stringify(
      redactState.placements.map(({ page, shape, x, y, width, height }) => ({
        page, shape, x, y, width, height,
      })),
    );
    if (pipelineReturnPending) {
      card.classList.remove("viewer-mode");
      resumePipelineFromManualStep({ mode: "Manual", placements: serialized });
      return;
    }
    card.classList.remove("viewer-mode");
    runOperation({
      mode: "Manual",
      name: redactState.name,
      placements: serialized,
    });
  });

  $("redact-page").addEventListener("mousedown", (event) => {
    if (!redactState || event.button !== 0) return;
    const removeBtn = event.target.closest(".sig-remove");
    if (removeBtn) {
      const overlay = removeBtn.closest(".redact-overlay");
      if (overlay) removeRedactItem(Number(overlay.dataset.id));
      return;
    }
    const pt = normalizedPointIn($("redact-page"), event);
    const resizeHandle = event.target.closest(".sig-resize");
    if (resizeHandle) {
      const overlay = resizeHandle.closest(".redact-overlay");
      const item = overlay && redactState.placements.find((p) => p.id === Number(overlay.dataset.id));
      if (!item) return;
      redactState.activeId = item.id;
      redactDrag = { kind: "resize", item, startX: pt.x, startY: pt.y, startW: item.width, startH: item.height };
      renderRedactOverlays();
      return;
    }
    const hit = event.target.closest(".redact-overlay");
    if (hit) {
      const item = redactState.placements.find((p) => p.id === Number(hit.dataset.id));
      if (!item) return;
      redactState.activeId = item.id;
      redactDrag = { kind: "move", item, offsetX: pt.x - item.x, offsetY: pt.y - item.y };
      renderRedactOverlays();
      return;
    }
    $("redact-error").textContent = "";
    if (redactState.tool === "text") {
      redactDrag = { kind: "select-text", startPt: pt, currentPt: pt, selectedWords: wordsInRedactSelection(pt, pt) };
    } else {
      redactDrag = { kind: "draw", shape: redactState.tool, startPt: pt, currentPt: pt };
    }
    renderRedactOverlays();
  });

  $("crop-prev").addEventListener("click", () => loadCropPage(cropState.page - 1));
  $("crop-next").addEventListener("click", () => loadCropPage(cropState.page + 1));
  $("crop-all-pages").addEventListener("change", (event) => {
    if (!cropState) return;
    cropState.applyAll = event.target.checked;
    renderCropOverlay();
  });
  $("crop-reset").addEventListener("click", () => {
    if (!cropState) return;
    const meta = cropState.pagesInfo[cropState.page - 1];
    const fresh = defaultCropBox(meta);
    if (cropState.applyAll) cropState.allBox = fresh;
    else cropState.perPage[cropState.page] = fresh;
    renderCropOverlay();
  });
  $("crop-viewer-back").addEventListener("click", exitCropViewer);
  $("crop-viewer-close").addEventListener("click", exitCropViewer);
  $("crop-viewer-apply").addEventListener("click", () => {
    if (!cropState) return;
    const payload = cropState.applyAll
      ? { all: cropState.allBox }
      : { all: cropState.allBox, pages: cropState.perPage };
    const serialized = JSON.stringify(payload);
    if (pipelineReturnPending) {
      card.classList.remove("viewer-mode");
      resumePipelineFromManualStep({ mode: "Manual", pages: cropState.pages, crop_boxes: serialized });
      return;
    }
    card.classList.remove("viewer-mode");
    runOperation({
      mode: "Manual",
      pages: cropState.pages,
      name: cropState.name,
      crop_boxes: serialized,
    });
  });

  $("crop-page").addEventListener("mousedown", (event) => {
    if (!cropState || event.button !== 0) return;
    const pt = normalizedPointIn($("crop-page"), event);
    const handle = event.target.closest("[data-dir]");
    const dir = handle ? handle.dataset.dir : (event.target.closest(".crop-box") ? "move" : null);
    if (!dir) return;
    event.preventDefault();
    cropDrag = { dir, startPt: pt, startBox: { ...activeCropBox() } };
  });

  $("img-edit-prev").addEventListener("click", () => loadImageEditorPreview(imageEditState.index - 1));
  $("img-edit-next").addEventListener("click", () => loadImageEditorPreview(imageEditState.index + 1));
  $("img-edit-crop-toggle").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.cropEnabled = !imageEditState.cropEnabled;
    if (imageEditState.cropEnabled && imageEditState.cropBox.width > 0.99 && imageEditState.cropBox.height > 0.99) {
      imageEditState.cropBox = defaultImageCropBox(true);
    }
    imageEditState.previewResult = false;
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-preview-toggle").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.previewResult = !imageEditState.previewResult;
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-reset").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.cropEnabled = imageEditState.opId === "image_crop";
    imageEditState.cropRatio = "free";
    imageEditState.cropBox = defaultImageCropBox(imageEditState.cropEnabled);
    imageEditState.rotateDeg = 0;
    imageEditState.flipH = false;
    imageEditState.flipV = false;
    imageEditState.width = "";
    imageEditState.height = "";
    imageEditState.keepAspect = true;
    imageEditState.previewResult = false;
    $("img-edit-width").value = "";
    $("img-edit-height").value = "";
    $("img-edit-error").textContent = "";
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-rot-left").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.rotateDeg = (((Number(imageEditState.rotateDeg) || 0) - 90) % 360 + 360) % 360;
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-rot-right").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.rotateDeg = ((Number(imageEditState.rotateDeg) || 0) + 90) % 360;
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-rot-180").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.rotateDeg = ((Number(imageEditState.rotateDeg) || 0) + 180) % 360;
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-flip-h").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.flipH = !imageEditState.flipH;
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-flip-v").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.flipV = !imageEditState.flipV;
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-angle").addEventListener("input", (event) => {
    if (!imageEditState) return;
    imageEditState.rotateDeg = Math.max(0, Math.min(360, Number(event.target.value) || 0));
    renderImageEditorCanvasAndOverlay();
  });
  for (const btn of document.querySelectorAll(".img-ratio-btn")) {
    btn.addEventListener("click", () => {
      if (!imageEditState) return;
      imageEditState.cropEnabled = true;
      imageEditState.previewResult = false;
      const meta = imageEditState.loaded[state.paths[imageEditState.index]];
      const { rotW, rotH } = currentRotatedImageDims(meta);
      applyImageCropAspectBox(btn.dataset.ratio, rotW, rotH);
      renderImageEditorCanvasAndOverlay();
    });
  }
  $("img-edit-width").addEventListener("input", (event) => {
    if (!imageEditState) return;
    imageEditState.width = event.target.value.trim();
    if (imageEditState.keepAspect && imageEditState.width) {
      const wVal = parseInt(imageEditState.width, 10);
      const meta = imageEditState.loaded[state.paths[imageEditState.index]];
      if (wVal > 0 && meta) {
        const { cropW, cropH } = currentCroppedImageDims(meta);
        const hVal = Math.max(1, Math.round(wVal * (cropH / cropW)));
        imageEditState.height = String(hVal);
        $("img-edit-height").value = String(hVal);
      }
    }
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-height").addEventListener("input", (event) => {
    if (!imageEditState) return;
    imageEditState.height = event.target.value.trim();
    if (imageEditState.keepAspect && imageEditState.height) {
      const hVal = parseInt(imageEditState.height, 10);
      const meta = imageEditState.loaded[state.paths[imageEditState.index]];
      if (hVal > 0 && meta) {
        const { cropW, cropH } = currentCroppedImageDims(meta);
        const wVal = Math.max(1, Math.round(hVal * (cropW / cropH)));
        imageEditState.width = String(wVal);
        $("img-edit-width").value = String(wVal);
      }
    }
    renderImageEditorCanvasAndOverlay();
  });
  $("img-edit-aspect-lock").addEventListener("click", () => {
    if (!imageEditState) return;
    imageEditState.keepAspect = !imageEditState.keepAspect;
    renderImageEditorCanvasAndOverlay();
  });
  for (const stepBtn of document.querySelectorAll(".img-step-btn")) {
    const dir = Number(stepBtn.dataset.step) || 1;
    setIcon(stepBtn, dir > 0 ? "caret-up" : "caret-down");
    stepBtn.addEventListener("click", (event) => {
      if (!imageEditState) return;
      const inputEl = $(stepBtn.dataset.dimTarget);
      if (!inputEl) return;
      const meta = imageEditState.loaded[state.paths[imageEditState.index]];
      const fallback = meta
        ? (inputEl.id === "img-edit-width" ? currentCroppedImageDims(meta).outW : currentCroppedImageDims(meta).outH)
        : 100;
      const current = parseInt(inputEl.value, 10);
      const base = Number.isFinite(current) && current > 0 ? current : fallback;
      const delta = dir * (event.shiftKey ? 10 : 1);
      inputEl.value = String(Math.max(1, base + delta));
      inputEl.dispatchEvent(new Event("input", { bubbles: true }));
    });
  }
  for (const btn of document.querySelectorAll(".img-scale-btn")) {
    btn.addEventListener("click", () => {
      if (!imageEditState) return;
      const scale = Number(btn.dataset.scale) || 1;
      const meta = imageEditState.loaded[state.paths[imageEditState.index]];
      if (!meta) return;
      const { rotW, rotH } = currentRotatedImageDims(meta);
      const box = imageEditState.cropEnabled ? imageEditState.cropBox : { width: 1, height: 1 };
      const baseW = Math.max(1, Math.round(box.width * rotW));
      const baseH = Math.max(1, Math.round(box.height * rotH));
      if (scale === 1) {
        imageEditState.width = "";
        imageEditState.height = "";
      } else {
        imageEditState.width = String(Math.max(1, Math.round(baseW * scale)));
        imageEditState.height = String(Math.max(1, Math.round(baseH * scale)));
      }
      $("img-edit-width").value = imageEditState.width;
      $("img-edit-height").value = imageEditState.height;
      renderImageEditorCanvasAndOverlay();
    });
  }
  $("img-edit-back").addEventListener("click", exitImageEditor);
  $("img-edit-close").addEventListener("click", exitImageEditor);
  $("img-edit-apply").addEventListener("click", submitImageEditorResult);

  $("word-redact-remove").addEventListener("click", () => {
    if (!wordRedactState || !wordRedactState.terms.length) return;
    wordRedactState.terms.pop();
    renderWordRedactChips();
    highlightWordRedactFrame();
  });
  $("word-redact-clear").addEventListener("click", () => {
    if (!wordRedactState) return;
    wordRedactState.terms = [];
    renderWordRedactChips();
    highlightWordRedactFrame();
  });
  $("word-redact-back").addEventListener("click", exitWordRedactViewer);
  $("word-redact-close").addEventListener("click", exitWordRedactViewer);
  $("word-redact-apply").addEventListener("click", () => {
    if (!wordRedactState || !wordRedactState.terms.length) {
      $("word-redact-error").textContent = "Selecione ao menos um trecho do texto para anonimizar.";
      return;
    }
    const vals = {
      mode: "Manual",
      terms: JSON.stringify(wordRedactState.terms),
      name: wordRedactState.name,
    };
    if (pipelineReturnPending) {
      card.classList.remove("viewer-mode");
      resumePipelineFromManualStep(vals);
      return;
    }
    card.classList.remove("viewer-mode");
    runOperation(vals);
  });

  $("excel-redact-remove").addEventListener("click", () => {
    if (!excelRedactState || !excelRedactState.selections.length) return;
    excelRedactState.selections.pop();
    renderExcelRedactChips();
    highlightExcelRedactFrame();
  });
  $("excel-redact-clear").addEventListener("click", () => {
    if (!excelRedactState) return;
    excelRedactState.selections = [];
    renderExcelRedactChips();
    highlightExcelRedactFrame();
  });
  $("excel-redact-back").addEventListener("click", exitExcelRedactViewer);
  $("excel-redact-close").addEventListener("click", exitExcelRedactViewer);
  $("excel-redact-apply").addEventListener("click", () => {
    if (!excelRedactState || !excelRedactState.selections.length) {
      $("excel-redact-error").textContent = "Clique em uma célula ou selecione um trecho do texto para anonimizar.";
      return;
    }
    const vals = {
      mode: "Manual",
      terms: JSON.stringify(excelRedactState.selections),
      name: excelRedactState.name,
    };
    if (pipelineReturnPending) {
      card.classList.remove("viewer-mode");
      resumePipelineFromManualStep(vals);
      return;
    }
    card.classList.remove("viewer-mode");
    runOperation(vals);
  });

  $("organize-prev").addEventListener("click", () => {
    if (organizeState) selectOrganizePage(organizeState.activeIndex - 1);
  });
  $("organize-next").addEventListener("click", () => {
    if (organizeState) selectOrganizePage(organizeState.activeIndex + 1);
  });
  $("organize-split-mode")?.addEventListener("change", async (e) => {
    if (!organizeState || organizeState.kind !== "docx") return;
    const nextMode = e.target.value || "Automático";
    organizeState.splitMode = nextMode;
    $("organize-error").textContent = "";
    try {
      const data = await api.docx_sections_preview(state.paths[0], nextMode);
      if (!data?.sections?.length) throw new Error("O documento Word está vazio.");
      organizeState.pages = data.sections.map((item) => ({
        page: item.index, title: item.title, summary: item.summary, html: item.html, included: true,
      }));
      organizeState.activeIndex = 0;
      renderOrganizeList();
      await selectOrganizePage(0);
    } catch (err) {
      $("organize-error").textContent = err.message || String(err);
    }
  });
  $("organize-all").addEventListener("click", () => {
    if (!organizeState) return;
    for (const p of organizeState.pages) p.included = true;
    $("organize-error").textContent = "";
    renderOrganizeList();
  });
  $("organize-none").addEventListener("click", () => {
    if (!organizeState) return;
    for (const p of organizeState.pages) p.included = false;
    renderOrganizeList();
  });
  $("organize-invert").addEventListener("click", () => {
    if (!organizeState) return;
    organizeState.pages.reverse();
    organizeState.activeIndex = organizeState.pages.length - 1 - organizeState.activeIndex;
    renderOrganizeList();
    selectOrganizePage(organizeState.activeIndex);
  });
  $("organize-viewer-back").addEventListener("click", exitOrganizeViewer);
  $("organize-viewer-close").addEventListener("click", exitOrganizeViewer);
  $("organize-viewer-apply").addEventListener("click", () => {
    if (!organizeState) return;
    const cfg = organizeOpCfg(organizeState.opId);
    const chosen = cfg.action === "remove"
      ? organizeState.pages.filter((p) => !p.included).map((p) => p.page)
      : organizeState.pages.filter((p) => p.included).map((p) => p.page);
    if (cfg.action === "remove") {
      if (!chosen.length) {
        $("organize-error").textContent = "Desmarque ao menos um item para remover.";
        return;
      }
      if (chosen.length >= organizeState.pages.length) {
        $("organize-error").textContent = cfg.emptyErr;
        return;
      }
    } else if (!chosen.length) {
      $("organize-error").textContent = cfg.emptyErr;
      return;
    }
    const vals = {
      mode: "Manual",
      name: organizeState.name.trim(),
    };
    vals[cfg.fieldKey] = chosen.join(", ");
    if (cfg.kind === "docx") vals.split_mode = organizeState.splitMode || "Automático";
    if (pipelineReturnPending) {
      card.classList.remove("viewer-mode");
      resumePipelineFromManualStep(vals);
      return;
    }
    card.classList.remove("viewer-mode");
    runOperation(vals);
  });

  // In-app file explorer with checkboxes
  $("picker-back").addEventListener("click", () => {
    if (!filePickerState || !filePickerState.history.length) return;
    const prev = filePickerState.history.pop();
    loadPickerDir(prev, false);
  });
  $("picker-up").addEventListener("click", () => {
    if (!filePickerState || !filePickerState.parent) return;
    loadPickerDir(filePickerState.parent, true);
  });
  $("picker-breadcrumbs").addEventListener("click", () => {
    $("picker-breadcrumbs").classList.add("hidden");
    const inp = $("picker-path-input");
    inp.classList.remove("hidden");
    inp.focus();
    inp.select();
  });
  $("picker-path-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      loadPickerDir($("picker-path-input").value.trim(), true);
    } else if (e.key === "Escape") {
      e.stopPropagation();
      $("picker-path-input").classList.add("hidden");
      $("picker-breadcrumbs").classList.remove("hidden");
    }
  });
  $("picker-path-input").addEventListener("blur", () => {
    $("picker-path-input").classList.add("hidden");
    $("picker-breadcrumbs").classList.remove("hidden");
  });
  $("picker-search").addEventListener("input", renderPickerRows);
  $("picker-types-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    const pop = $("picker-types-popover");
    const nextOpen = pop.classList.contains("hidden");
    pop.classList.toggle("hidden", !nextOpen);
    $("picker-types-btn").classList.toggle("open", nextOpen);
    $("picker-types-btn").setAttribute("aria-expanded", String(nextOpen));
  });
  $("picker-types-all").addEventListener("click", () => {
    if (!filePickerState) return;
    filePickerState.usingDefaultFilter = false;
    filePickerState.activeTypeIds = new Set((filePickerState.fileTypes || []).map((t) => t.id));
    renderPickerTypesPopover();
    loadPickerDir(filePickerState.current, false);
  });
  $("picker-types-default").addEventListener("click", () => {
    if (!filePickerState) return;
    filePickerState.usingDefaultFilter = true;
    filePickerState.activeTypeIds = new Set(filePickerState.defaultTypeIds);
    renderPickerTypesPopover();
    loadPickerDir(filePickerState.current, false);
  });
  document.addEventListener("mousedown", (e) => {
    const pop = $("picker-types-popover");
    if (!pop || pop.classList.contains("hidden")) return;
    if (!e.target.closest(".picker-types-wrap")) {
      pop.classList.add("hidden");
      $("picker-types-btn").classList.remove("open");
      $("picker-types-btn").setAttribute("aria-expanded", "false");
    }
  });
  for (const sortBtn of document.querySelectorAll(".picker-sort-btn")) {
    sortBtn.addEventListener("click", () => {
      if (!filePickerState) return;
      const key = sortBtn.dataset.sort;
      if (filePickerState.sortKey === key) {
        filePickerState.sortDir = filePickerState.sortDir === "asc" ? "desc" : "asc";
      } else {
        filePickerState.sortKey = key;
        filePickerState.sortDir = (key === "size" || key === "created") ? "desc" : "asc";
      }
      renderPickerRows();
    });
  }
  $("picker-preview-close").addEventListener("click", closePickerPreview);
  $("picker-preview-toggle").addEventListener("click", () => {
    if (!filePickerState || !filePickerState.previewPath) return;
    const p = filePickerState.previewPath;
    togglePickerFileSelection(p, !filePickerState.selectedSet.has(p));
  });
  // Resizable preview splitter (matching Pipeline Studio divider behavior)
  const pickerSplitter = $("picker-preview-splitter");
  pickerSplitter.addEventListener("pointerdown", (event) => {
    const body = $("picker-body");
    if (!body.classList.contains("preview-open")) return;
    event.preventDefault();
    const startX = event.clientX;
    const startW = $("picker-preview").getBoundingClientRect().width;
    body.classList.add("resizing");
    pickerSplitter.classList.add("dragging");
    pickerSplitter.setPointerCapture?.(event.pointerId);

    const onMove = (moveEvent) => {
      const dx = startX - moveEvent.clientX;
      const maxW = Math.max(240, Math.min(520, body.getBoundingClientRect().width - 360));
      const nextW = Math.max(190, Math.min(maxW, Math.round(startW + dx)));
      body.style.setProperty("--picker-preview-width", `${nextW}px`);
    };
    const onUp = () => {
      body.classList.remove("resizing");
      pickerSplitter.classList.remove("dragging");
      pickerSplitter.removeEventListener("pointermove", onMove);
      pickerSplitter.removeEventListener("pointerup", onUp);
      pickerSplitter.removeEventListener("pointercancel", onUp);
    };
    pickerSplitter.addEventListener("pointermove", onMove);
    pickerSplitter.addEventListener("pointerup", onUp);
    pickerSplitter.addEventListener("pointercancel", onUp);
  });

  // Toggleable explorer columns (right-click header menu)
  $("picker-list-head").addEventListener("contextmenu", (event) => {
    event.preventDefault();
    openPickerColMenu(event.clientX, event.clientY);
  });
  for (const cb of document.querySelectorAll("#picker-col-menu [data-col-toggle]")) {
    cb.addEventListener("change", () => {
      const key = cb.dataset.colToggle;
      if (!pickerCols[key]) return;
      pickerCols[key].visible = cb.checked;
      applyPickerColumnLayout();
    });
  }
  $("picker-col-reset").addEventListener("click", () => {
    pickerCols = {
      type: { ...PICKER_COL_DEFAULTS.type },
      size: { ...PICKER_COL_DEFAULTS.size },
      created: { ...PICKER_COL_DEFAULTS.created },
    };
    applyPickerColumnLayout();
    closePickerColMenu();
  });
  document.addEventListener("mousedown", (event) => {
    const menu = $("picker-col-menu");
    if (!menu || menu.classList.contains("hidden")) return;
    if (!event.target.closest("#picker-col-menu")) closePickerColMenu();
  });
  $("picker-check-all").addEventListener("change", (e) => {
    if (!filePickerState || filePickerState.singleSelect) return;
    const q = ($("picker-search").value || "").trim().toLowerCase();
    const visibleFiles = (filePickerState.listing?.files || []).filter(
      (f) => !q || f.name.toLowerCase().includes(q),
    );
    if (e.target.checked) {
      for (const f of visibleFiles) {
        if (!filePickerState.selectedSet.has(f.path)) {
          filePickerState.selectedSet.add(f.path);
          filePickerState.selected.push(f.path);
        }
      }
    } else {
      const rmSet = new Set(visibleFiles.map((f) => f.path));
      filePickerState.selected = filePickerState.selected.filter((p) => !rmSet.has(p));
      for (const p of rmSet) filePickerState.selectedSet.delete(p);
    }
    renderPickerSelectedTray();
    renderPickerRows();
  });
  $("picker-selected-clear").addEventListener("click", () => {
    if (!filePickerState) return;
    filePickerState.selected = [];
    filePickerState.selectedSet.clear();
    renderPickerSelectedTray();
    renderPickerRows();
  });
  $("picker-cancel").addEventListener("click", cancelFilePicker);
  $("picker-confirm").addEventListener("click", confirmFilePicker);

  $("img-edit-page").addEventListener("mousedown", (event) => {
    if (!imageEditState || !imageEditState.cropEnabled || imageEditState.previewResult || event.button !== 0 || event.ctrlKey) return;
    const pt = normalizedPointIn($("img-edit-page"), event);
    const handle = event.target.closest(".crop-handle, .crop-edge");
    const dir = handle ? handle.dataset.dir : (event.target.closest(".crop-box") ? "move" : null);
    if (!dir) return;
    event.preventDefault();
    imageEditDrag = { dir, startPt: pt, startBox: { ...imageEditState.cropBox } };
  });

  $("viewer-page").addEventListener("mousedown", (event) => {
    if (!signState || event.button !== 0) return;
    const removeBtn = event.target.closest(".sig-remove");
    if (removeBtn) {
      const overlay = removeBtn.closest(".sig-overlay");
      if (overlay) removeSignature(Number(overlay.dataset.id));
      return;
    }
    const pt = pageNormalizedPoint(event);
    const resizeHandle = event.target.closest(".sig-resize");
    if (resizeHandle) {
      const overlay = resizeHandle.closest(".sig-overlay");
      const item = overlay && signState.placements.find((p) => p.id === Number(overlay.dataset.id));
      if (!item) return;
      signState.activeId = item.id;
      viewerDrag = { kind: "resize", item, startX: pt.x, startY: pt.y, startW: item.width, startH: item.height };
      renderViewerOverlays();
      return;
    }
    const hit = event.target.closest(".sig-overlay");
    if (hit) {
      const item = signState.placements.find((p) => p.id === Number(hit.dataset.id));
      if (!item) return;
      signState.activeId = item.id;
      viewerDrag = { kind: "move", item, offsetX: pt.x - item.x, offsetY: pt.y - item.y };
      renderViewerOverlays();
      return;
    }
    let active = signState.placements.find((p) => p.id === signState.activeId);
    if (!active) {
      active = createPlacementAt(pt.x, pt.y);
    } else {
      active.page = signState.page;
      active.x = pt.x - active.width / 2;
      active.y = pt.y - active.height / 2;
      clampPlacement(active);
      $("viewer-error").textContent = "";
    }
    viewerDrag = { kind: "move", item: active, offsetX: pt.x - active.x, offsetY: pt.y - active.y };
    renderViewerOverlays();
  });

  $("viewer-page").addEventListener("contextmenu", (event) => {
    event.preventDefault();
    if (!signState) return;
    const pt = pageNormalizedPoint(event);
    createPlacementAt(pt.x, pt.y);
    renderViewerOverlays();
  });

  window.addEventListener("mousemove", (event) => {
    if (stagePan) {
      stagePan.stage.scrollLeft = stagePan.scrollLeft - (event.clientX - stagePan.startX);
      stagePan.stage.scrollTop = stagePan.scrollTop - (event.clientY - stagePan.startY);
      return;
    }
    if (cropDrag && cropState) {
      const pt = normalizedPointIn($("crop-page"), event);
      const updated = updateCropBoxFromDrag(
        cropDrag.dir,
        cropDrag.startBox,
        pt.x - cropDrag.startPt.x,
        pt.y - cropDrag.startPt.y,
      );
      if (cropState.applyAll) cropState.allBox = updated;
      else cropState.perPage[cropState.page] = updated;
      renderCropOverlay();
      return;
    }
    if (imageEditDrag && imageEditState) {
      const pt = normalizedPointIn($("img-edit-page"), event);
      const meta = imageEditState.loaded[state.paths[imageEditState.index]];
      const { rotW, rotH } = currentRotatedImageDims(meta);
      imageEditState.cropBox = updateImageBoxWithAspect(
        imageEditDrag.dir,
        imageEditDrag.startBox,
        pt.x - imageEditDrag.startPt.x,
        pt.y - imageEditDrag.startPt.y,
        rotW,
        rotH,
        imageEditState.cropRatio,
      );
      renderImageEditorCanvasAndOverlay();
      return;
    }
    if (redactDrag && redactState) {
      const pt = normalizedPointIn($("redact-page"), event);
      if (redactDrag.kind === "move") {
        const { item } = redactDrag;
        item.x = pt.x - redactDrag.offsetX;
        item.y = pt.y - redactDrag.offsetY;
        clampRedactItem(item);
        const el = $("redact-overlays").querySelector(`[data-id="${item.id}"]`);
        if (el) {
          el.style.left = `${item.x * 100}%`;
          el.style.top = `${item.y * 100}%`;
        }
      } else if (redactDrag.kind === "resize") {
        const { item } = redactDrag;
        item.width = Math.min(1 - item.x, Math.max(0.012, redactDrag.startW + (pt.x - redactDrag.startX)));
        item.height = Math.min(1 - item.y, Math.max(0.012, redactDrag.startH + (pt.y - redactDrag.startY)));
        renderRedactOverlays();
      } else if (redactDrag.kind === "draw") {
        redactDrag.currentPt = pt;
        renderRedactOverlays();
      } else if (redactDrag.kind === "select-text") {
        redactDrag.currentPt = pt;
        redactDrag.selectedWords = wordsInRedactSelection(redactDrag.startPt, pt);
        renderRedactOverlays();
      }
      return;
    }
    if (!viewerDrag || !signState) return;
    const pt = pageNormalizedPoint(event);
    const { item } = viewerDrag;
    if (viewerDrag.kind === "move") {
      item.x = pt.x - viewerDrag.offsetX;
      item.y = pt.y - viewerDrag.offsetY;
      clampPlacement(item);
      const el = $("viewer-overlays").querySelector(`[data-id="${item.id}"]`);
      if (el) {
        el.style.left = `${item.x * 100}%`;
        el.style.top = `${item.y * 100}%`;
      }
    } else if (viewerDrag.kind === "resize") {
      const { minW, minH } = minSignatureSize($("viewer-page"));
      item.width = Math.min(1 - item.x, Math.max(minW, viewerDrag.startW + (pt.x - viewerDrag.startX)));
      item.height = Math.min(1 - item.y, Math.max(minH, viewerDrag.startH + (pt.y - viewerDrag.startY)));
      renderViewerOverlays();
    }
  });

  window.addEventListener("mouseup", () => {
    if (stagePan) {
      stagePan.stage.classList.remove("panning");
      stagePan = null;
    }
    cropDrag = null;
    imageEditDrag = null;
    viewerDrag = null;
    if (redactDrag && redactState) {
      const pending = redactDrag;
      redactDrag = null;
      if (pending.kind === "select-text") {
        commitRedactTextSelection(pending.selectedWords);
      } else if (pending.kind === "draw") {
        commitRedactShapeDraw(pending.shape, pending.startPt, pending.currentPt);
      }
      renderRedactOverlays();
    }
  });

  window.addEventListener("resize", () => {
    if (state.view === "sign-viewer") {
      layoutViewerPage();
      renderViewerOverlays();
    } else if (state.view === "redact-viewer") {
      layoutRedactPage();
      renderRedactOverlays();
    } else if (state.view === "crop-viewer") {
      layoutCropPage();
      renderCropOverlay();
    } else if (state.view === "organize-viewer") {
      setOrganizeZoom(organizeState?.zoom || 1);
    } else if (state.view === "image-editor") {
      renderImageEditorCanvasAndOverlay();
    } else if (state.view === "pdf-viewer") {
      layoutPdfViewerPage();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (activeSelectMenu) {
        closeActiveSelectMenu();
        return;
      }
      if (pipelineErrorContext) {
        handlePipelineErrorCancel();
        return;
      }
      if (pendingDeletePipeline) {
        closePipelineDeleteConfirm();
        return;
      }
      if (isPipelineUnsavedConfirmOpen()) {
        closePipelineUnsavedConfirm();
        return;
      }
      if (isHistoryClearConfirmOpen()) {
        closeHistoryClearConfirm();
        return;
      }
      if (!$("minimize-menu").classList.contains("hidden")) {
        closeMinimizeMenu();
        return;
      }
      if (state.view === "file-picker") {
        const colMenu = $("picker-col-menu");
        if (colMenu && !colMenu.classList.contains("hidden")) {
          closePickerColMenu();
          return;
        }
        const typesPop = $("picker-types-popover");
        if (typesPop && !typesPop.classList.contains("hidden")) {
          typesPop.classList.add("hidden");
          $("picker-types-btn").classList.remove("open");
          $("picker-types-btn").setAttribute("aria-expanded", "false");
          return;
        }
      }
      if (state.view === "pipeline") {
        const filterPop = $("pipeline-filter-popover");
        if (filterPop && filterPop.classList.contains("open")) {
          closePipelineFilterPopover();
          return;
        }
        const iconPop = $("pipeline-icon-popover");
        if (iconPop && !iconPop.classList.contains("hidden")) {
          iconPop.classList.add("hidden");
          return;
        }
      }
      if (state.view === "main" && homeEditMode) {
        cancelHomeReorder();
        return;
      }
      if (BACK_ON_MINIMIZE_VIEWS.has(state.view)) {
        goBack();
        return;
      }
      minimizeWindow({ viewer: card.classList.contains("viewer-mode") });
    } else if (event.ctrlKey && card.classList.contains("viewer-mode")) {
      const applyZoom =
        state.view === "sign-viewer" ? setSignZoom
        : state.view === "redact-viewer" ? setRedactZoom
        : state.view === "word-redact-viewer" ? applyWordRedactZoom
        : state.view === "excel-redact-viewer" ? applyExcelRedactZoom
        : state.view === "crop-viewer" ? setCropZoom
        : state.view === "organize-viewer" ? setOrganizeZoom
        : state.view === "image-editor" ? setImageEditorZoom
        : state.view === "pdf-viewer" ? setPdfViewerZoom
        : state.view === "compare-viewer" ? applyCompareZoom
        : state.view === "word-viewer" ? applyWordZoom
        : state.view === "eml-editor" ? applyEmlEditorZoom
        : null;
      const current =
        state.view === "sign-viewer" ? (signState?.zoom || 1)
        : state.view === "redact-viewer" ? (redactState?.zoom || 1)
        : state.view === "word-redact-viewer" ? (wordRedactState?.zoom || 1)
        : state.view === "excel-redact-viewer" ? (excelRedactState?.zoom || 1)
        : state.view === "crop-viewer" ? (cropState?.zoom || 1)
        : state.view === "organize-viewer" ? (organizeState?.zoom || 1)
        : state.view === "image-editor" ? (imageEditState?.zoom || 1)
        : state.view === "pdf-viewer" ? (pdfViewerState?.zoom || 1)
        : state.view === "word-viewer" ? wordZoom
        : state.view === "eml-editor" ? (emlEditorState?.zoom || 1)
        : compareZoom;
      if (applyZoom && (event.key === "+" || event.key === "=")) {
        event.preventDefault();
        applyZoom(current + ZOOM_STEP);
      } else if (applyZoom && event.key === "-") {
        event.preventDefault();
        applyZoom(current - ZOOM_STEP);
      } else if (applyZoom && event.key === "0") {
        event.preventDefault();
        applyZoom(1.0);
      }
    } else if (state.view === "sign-viewer" && signState) {
      if ((event.key === "Delete" || event.key === "Backspace") && signState.activeId !== null) {
        removeSignature(signState.activeId);
      } else if (event.key === "ArrowLeft" && signState.page > 1) {
        loadViewerPage(signState.page - 1);
      } else if (event.key === "ArrowRight" && signState.page < signState.pageCount) {
        loadViewerPage(signState.page + 1);
      }
    } else if (state.view === "redact-viewer" && redactState) {
      if ((event.key === "Delete" || event.key === "Backspace") && redactState.activeId !== null) {
        removeRedactItem(redactState.activeId);
      } else if (event.key === "ArrowLeft" && redactState.page > 1) {
        loadRedactPage(redactState.page - 1);
      } else if (event.key === "ArrowRight" && redactState.page < redactState.pageCount) {
        loadRedactPage(redactState.page + 1);
      }
    } else if (state.view === "crop-viewer" && cropState) {
      if (event.key === "ArrowLeft" && cropState.page > 1) {
        loadCropPage(cropState.page - 1);
      } else if (event.key === "ArrowRight" && cropState.page < cropState.pageCount) {
        loadCropPage(cropState.page + 1);
      }
    } else if (state.view === "pdf-viewer" && pdfViewerState) {
      if (event.key === "ArrowLeft" && pdfViewerState.page > 1) {
        loadPdfViewerPage(pdfViewerState.page - 1);
      } else if (event.key === "ArrowRight" && pdfViewerState.page < pdfViewerState.pageCount) {
        loadPdfViewerPage(pdfViewerState.page + 1);
      }
    }
  });
  $("pipeline-search").addEventListener("input", (event) => {
    pipelineState.search = event.target.value;
    renderPipelinePalette({ resetScroll: true });
  });
  const pipeSearchClear = $("pipeline-search-clear");
  if (pipeSearchClear) {
    pipeSearchClear.addEventListener("click", () => {
      $("pipeline-search").value = "";
      pipelineState.search = "";
      renderPipelinePalette({ resetScroll: true });
      $("pipeline-search").focus();
    });
  }
  const pipeFilterBtn = $("pipeline-filter-btn");
  if (pipeFilterBtn) {
    pipeFilterBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      const pop = $("pipeline-filter-popover");
      if (pop && pop.classList.contains("open")) closePipelineFilterPopover();
      else openPipelineFilterPopover();
    });
  }
  const pipeFilterClose = $("pipeline-filter-close");
  if (pipeFilterClose) pipeFilterClose.addEventListener("click", closePipelineFilterPopover);
  const pipeFilterClear = $("pipeline-filter-clear");
  if (pipeFilterClear) pipeFilterClear.addEventListener("click", clearPipelineFilters);
  const pipeFilterReset = $("pipeline-filter-reset");
  if (pipeFilterReset) pipeFilterReset.addEventListener("click", clearPipelineFilters);
  const pipeHideChk = $("pipeline-hide-invalid");
  if (pipeHideChk) {
    pipeHideChk.addEventListener("change", () => {
      pipelineState.hideIncompatible = Boolean(pipeHideChk.checked);
      syncPipelineFilterUi();
      renderPipelinePalette({ resetScroll: true });
    });
  }
  $("pipeline-name-input").addEventListener("input", (event) => {
    pipelineState.name = event.target.value;
    $("pipeline-save-msg").classList.add("hidden");
    $("title").textContent = pipelineState.name.trim() || tr("pipe_create", "Criar pipeline");
    syncPipelineControls();
  });
  $("pipeline-icon-btn").addEventListener("click", (event) => {
    event.stopPropagation();
    const pop = $("pipeline-icon-popover");
    renderPipelineIconPicker();
    pop.classList.toggle("hidden");
  });
  $("pipeline-icon-random").addEventListener("click", () => {
    pipelineState.icon = pickRandomPipelineIcon(pipelineState.icon);
    syncPipelineControls();
    renderPipelineIconPicker();
  });
  document.addEventListener("mousedown", (event) => {
    if (activeSelectMenu && !activeSelectMenu.menu.contains(event.target) && !activeSelectMenu.trigger.contains(event.target)) {
      closeActiveSelectMenu();
    }
    const pop = $("pipeline-icon-popover");
    if (pop && !pop.classList.contains("hidden") && !event.target.closest(".pipeline-icon-wrap")) {
      pop.classList.add("hidden");
    }
  });
  $("pipeline-use").addEventListener("click", async () => {
    if (!pipelineState.steps.length || !pipelineState.validation.valid) {
      syncPipelineControls();
      return;
    }
    const tempName = $("pipeline-name-input").value.trim() || pipelineState.name || "Pipeline";
    const tempRecord = {
      id: "__quick__",
      name: tempName,
      icon: pipelineState.icon || "pipe",
      color: "pink",
      steps: pipelineState.steps.map(({ op_id, values }) => ({ op_id, values: { ...(values || {}) } })),
      output_name: $("pipeline-output-name").value.trim(),
      quick: true,
      returnView: pipelineState.returnView,
    };
    await openPipelineUse(tempRecord);
  });
  $("pipeline-save").addEventListener("click", async () => {
    if (hasDuplicatePipelineIdentity()) {
      syncPipelineControls();
      return;
    }
    $("pipeline-error").textContent = "";
    $("pipeline-save-msg").classList.add("hidden");
    try {
      const saved = await api.save_pipeline({
        id: pipelineState.editingId,
        name: $("pipeline-name-input").value.trim(),
        icon: pipelineState.icon,
        steps: pipelineState.steps.map(({ op_id, values }) => ({ op_id, values })),
        output_name: $("pipeline-output-name").value.trim(),
      });
      pipelineState.editingId = saved.id;
      pipelineState.name = saved.name;
      pipelineState.icon = saved.icon;
      exitPipeline({ force: true });
    } catch (error) {
      $("pipeline-error").textContent = error.message || String(error);
    }
  });
  $("pipeline-editor-close").addEventListener("click", () => {
    pipelineState.selectedIdx = null;
    renderPipelineFlow();
    renderPipelineEditor();
  });
  const flowEl = $("pipeline-flow");
  flowEl.addEventListener("dragover", (event) => {
    if (!pipelineState.dragPayload) return;
    event.preventDefault();
    flowEl.classList.add("drag-over");
  });
  flowEl.addEventListener("dragleave", (event) => {
    if (!flowEl.contains(event.relatedTarget)) {
      flowEl.classList.remove("drag-over");
    }
  });
  flowEl.addEventListener("drop", (event) => {
    if (!pipelineState.dragPayload) return;
    event.preventDefault();
    handlePipelineDropAt(pipelineState.steps.length);
  });
  $("pipeline-clear").addEventListener("click", () => {
    pipelineState.steps = [];
    pipelineState.selectedIdx = null;
    pipelineState.name = "";
    $("pipeline-name-input").value = "";
    $("pipeline-output-name").value = "";
    $("pipeline-save-msg").classList.add("hidden");
    $("pipeline-error").textContent = "";
    refreshPipelineState({ renderPalette: true, renderFlow: true }).then(renderPipelineEditor);
  });
  $("pipeline-use-add").addEventListener("click", async () => {
    const saved = pipelineUseState.record;
    if (!saved || !saved.steps.length) return;
    const firstId = saved.steps[0].op_id;
    const firstMeta = pipelineState.opById[firstId];
    const allowMultiple = pipelineAllowsMultipleInputs(firstMeta);
    const restorePipelineUse = async () => {
      card.classList.remove("viewer-mode");
      setHeader(saved.name, "pink", { back: true, depth: 3 });
      showView("pipeline-use");
      renderPipelineUseFiles();
      await validatePipelineUseUi();
      fit();
    };
    await openFilePicker(
      { id: firstMeta ? firstId : "__pipeline__", label: saved.name, color: "pink" },
      {
        initialPaths: [...pipelineUseState.inputPaths],
        singleSelect: !allowMultiple,
        customExts: firstMeta ? null : PIPELINE_DEFAULT_EXTS,
        title: saved.name,
        color: "pink",
        depth: 4,
        onConfirm: async (chosen) => {
          pipelineUseState.inputPaths = allowMultiple ? chosen : chosen.slice(0, 1);
          await restorePipelineUse();
        },
        onCancel: async () => {
          if (state.view === "file-picker") await restorePipelineUse();
        },
      },
    );
  });
  $("pipeline-use-run").addEventListener("click", processPipelineUse);
  $("about-update-btn").addEventListener("click", async () => {
    const started = await api.start_update_install();
    await window.refreshUpdateUi();
    if (started) pollUpdateDownload();
  });
  $("about-update-link").addEventListener("click", () => api.open_release_page());
  $("pipeline-delete").addEventListener("click", () => {
    if (!pipelineState.editingId) return;
    const name = $("pipeline-name-input").value.trim() || pipelineState.name || "Pipeline";
    askPipelineDeleteConfirm({ id: pipelineState.editingId, name });
  });
  $("pipeline-delete-cancel").addEventListener("click", closePipelineDeleteConfirm);
  $("pipeline-delete-confirm").addEventListener("click", (event) => {
    if (event.target === $("pipeline-delete-confirm")) {
      closePipelineDeleteConfirm();
    }
  });
  $("pipeline-unsaved-cancel").addEventListener("click", closePipelineUnsavedConfirm);
  $("pipeline-unsaved-confirm").addEventListener("click", (event) => {
    if (event.target === $("pipeline-unsaved-confirm")) {
      closePipelineUnsavedConfirm();
    }
  });
  $("pipeline-unsaved-ok").addEventListener("click", () => {
    closePipelineUnsavedConfirm();
    exitPipeline({ force: true });
  });
  $("settings-clear-history")?.addEventListener("click", askHistoryClearConfirm);
  $("history-clear-cancel")?.addEventListener("click", closeHistoryClearConfirm);
  $("history-clear-confirm")?.addEventListener("click", (event) => {
    if (event.target === $("history-clear-confirm")) {
      closeHistoryClearConfirm();
    }
  });
  $("history-clear-ok")?.addEventListener("click", async () => {
    await api.clear_history();
    closeHistoryClearConfirm();
  });
  $("pipeline-delete-ok").addEventListener("click", async () => {
    const target = pendingDeletePipeline;
    if (!target) return;
    $("pipeline-delete-ok").disabled = true;
    try {
      await api.delete_pipeline(target.id);
      closePipelineDeleteConfirm();
      await openPipelineList();
    } catch (error) {
      const targetErr = state.view === "pipeline" ? $("pipeline-error") : $("pipeline-list-error");
      closePipelineDeleteConfirm();
      if (targetErr) targetErr.textContent = error.message || String(error);
    }
  });

  applySettings(await api.get_settings());
  await window.refreshUpdateUi();
  bindExternalFileDrop();
  renderMain();
});

function fileExtLower(fullPath) {
  const base = String(fullPath || "").split(/[\\/]/).pop() || "";
  const dot = base.lastIndexOf(".");
  return dot > 0 ? base.slice(dot).toLowerCase() : "";
}

function partitionDroppedPaths(paths, allowedExts) {
  if (!Array.isArray(allowedExts)) {
    return { accepted: [...paths], rejected: [] };
  }
  const allowed = new Set(allowedExts.map((e) => {
    const s = String(e || "").trim().toLowerCase();
    return s.startsWith(".") ? s : `.${s}`;
  }).filter(Boolean));
  if (!allowed.size || allowed.has(".*") || allowed.has("*")) {
    return allowed.size ? { accepted: [...paths], rejected: [] } : { accepted: [], rejected: [...paths] };
  }
  const accepted = [];
  const rejected = [];
  for (const p of paths) {
    if (allowed.has(fileExtLower(p))) accepted.push(p);
    else rejected.push(p);
  }
  return { accepted, rejected };
}

function formatExtList(exts) {
  if (!Array.isArray(exts) || !exts.length) return "";
  return exts.slice(0, 6).join(", ") + (exts.length > 6 ? "…" : "");
}

function isExternalFileDrag(event) {
  const types = event?.dataTransfer?.types;
  if (!types) return false;
  return Array.from(types).includes("Files");
}

function currentViewAcceptsFileDrop() {
  return state.view === "file-picker"
    || state.view === "form"
    || state.view === "pipeline-use";
}

function bindExternalFileDrop() {
  let dragDepth = 0;
  const overlay = $("drop-overlay");
  const overlayIcon = $("drop-overlay-icon");
  const overlayText = $("drop-overlay-text");
  if (overlayIcon) setIcon(overlayIcon, "download");

  const hideOverlay = () => {
    dragDepth = 0;
    if (overlay) overlay.classList.add("hidden");
  };

  const showOverlay = () => {
    if (!overlay || !currentViewAcceptsFileDrop()) return;
    if (overlayText) {
      const isSingle = state.view === "file-picker" && filePickerState?.singleSelect;
      overlayText.textContent = isSingle ? "Solte o arquivo aqui" : "Solte os arquivos aqui";
    }
    overlay.classList.remove("hidden");
  };

  document.addEventListener("dragenter", (event) => {
    if (!isExternalFileDrag(event)) return;
    event.preventDefault();
    if (!currentViewAcceptsFileDrop()) return;
    dragDepth += 1;
    showOverlay();
  });

  document.addEventListener("dragover", (event) => {
    if (!isExternalFileDrag(event)) return;
    event.preventDefault();
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = currentViewAcceptsFileDrop() ? "copy" : "none";
    }
    if (currentViewAcceptsFileDrop()) {
      showOverlay();
    } else {
      hideOverlay();
    }
  });

  document.addEventListener("dragleave", (event) => {
    if (dragDepth <= 0) return;
    dragDepth -= 1;
    if (dragDepth === 0 || !event.relatedTarget) {
      hideOverlay();
    }
  });

  document.addEventListener("drop", (event) => {
    hideOverlay();
    if (isExternalFileDrag(event)) {
      event.preventDefault();
    }
  });

  window.addEventListener("blur", hideOverlay);

  window.onPickerWindowResult = async (payload) => {
    const pending = externalPickerPending;
    if (!pending) return;
    if (payload?.requestId && pending.requestId !== payload.requestId) return;
    externalPickerPending = null;
    if (payload?.action === "confirm") {
      const paths = Array.isArray(payload.paths) ? payload.paths : [];
      if (pending.onConfirm) await pending.onConfirm(paths);
    } else if (pending.onCancel) {
      await pending.onCancel();
    }
  };

  // Allow dragging file rows directly from the separate picker window (or docked explorer) onto #view-form / #view-pipeline-use
  const parseDraggedPickerPaths = async (event) => {
    let paths = [];
    try {
      const rawCustom = event.dataTransfer?.getData("application/x-easyfiles-path");
      if (rawCustom) {
        const parsed = JSON.parse(rawCustom);
        if (Array.isArray(parsed)) paths = parsed.map((p) => String(p || "").trim()).filter(Boolean);
      }
    } catch {
      // ignore
    }
    if (!paths.length) {
      try {
        const txt = event.dataTransfer?.getData("text/plain") || "";
        if (txt.startsWith("easyfiles-paths:")) {
          const parsed = JSON.parse(txt.slice("easyfiles-paths:".length));
          if (Array.isArray(parsed)) paths = parsed.map((p) => String(p || "").trim()).filter(Boolean);
        }
      } catch {
        // ignore
      }
    }
    if (!paths.length && api && typeof api.take_drag_paths === "function") {
      const shared = await api.take_drag_paths();
      if (Array.isArray(shared) && shared.length) paths = shared;
    }
    return paths;
  };

  const canAcceptPickerDrop = (event) => {
    const types = event?.dataTransfer?.types ? Array.from(event.dataTransfer.types) : [];
    if (types.includes("application/x-easyfiles-path")) return true;
    return Boolean(externalPickerPending && types.includes("text/plain"));
  };

  const showPickerDropOverlay = (multi = true) => {
    if (!overlay) return;
    if (overlayText) {
      overlayText.textContent = multi ? "Solte os arquivos aqui" : "Solte o arquivo aqui";
    }
    overlay.classList.remove("hidden");
  };

  const viewForm = $("view-form");
  if (viewForm) {
    const clearFormDrop = () => {
      viewForm.classList.remove("picker-drop-active");
      hideOverlay();
    };

    viewForm.addEventListener("dragover", (event) => {
      if (!canAcceptPickerDrop(event)) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
      viewForm.classList.add("picker-drop-active");
      showPickerDropOverlay(Boolean(state.op && (state.op.multiple || state.op.batch_capable)));
    });
    viewForm.addEventListener("dragleave", (event) => {
      if (!viewForm.contains(event.relatedTarget)) {
        clearFormDrop();
      }
    });
    viewForm.addEventListener("drop", async (event) => {
      clearFormDrop();
      if (!canAcceptPickerDrop(event) || !state.op) return;
      event.preventDefault();
      const droppedPaths = await parseDraggedPickerPaths(event);
      if (!droppedPaths.length) return;
      const allowedExts = Array.isArray(state.op.allowed_exts) && state.op.allowed_exts.length
        ? state.op.allowed_exts
        : null;
      const { accepted, rejected } = partitionDroppedPaths(droppedPaths, allowedExts);
      if (!accepted.length) {
        const suffix = allowedExts?.length ? ` Permitido: ${formatExtList(allowedExts)}` : "";
        $("error").textContent = `Arquivo incompatível.${suffix}`;
        return;
      }
      const ready = api.authorize_paths ? await api.authorize_paths(accepted) : accepted;
      const existing = new Set((state.fileItems || []).map((i) => i.path));
      for (const p of ready) {
        if (!existing.has(p)) {
          state.fileItems.push({ path: p, checked: true });
          existing.add(p);
        }
        if (filePickerState && !filePickerState.selectedSet.has(p)) {
          filePickerState.selectedSet.add(p);
          filePickerState.selected.push(p);
        }
      }
      syncCheckedPaths();
      if (typeof state.refreshFormFiles === "function") {
        state.refreshFormFiles();
      }
      if (externalPickerPending) {
        api.sync_picker_selection?.(state.fileItems.map((i) => i.path));
      }
      if (filePickerState) {
        renderPickerSelectedTray();
        renderPickerRows();
        syncPickerPreviewToggleBtn();
      }
      if (rejected.length) {
        const names = rejected.map((p) => p.split(/[\\/]/).pop()).slice(0, 3).join(", ");
        $("error").textContent = `Ignorado(s) por tipo incompatível: ${names}`;
      } else {
        $("error").textContent = "";
      }
    });
  }

  const viewPipeUse = $("view-pipeline-use");
  if (viewPipeUse) {
    const clearPipeDrop = () => {
      viewPipeUse.classList.remove("picker-drop-active");
      hideOverlay();
    };
    viewPipeUse.addEventListener("dragover", (event) => {
      if (!canAcceptPickerDrop(event)) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
      viewPipeUse.classList.add("picker-drop-active");
      const firstId = pipelineUseState.record?.steps[0]?.op_id;
      const firstMeta = firstId ? pipelineState.opById[firstId] : null;
      showPickerDropOverlay(pipelineAllowsMultipleInputs(firstMeta));
    });
    viewPipeUse.addEventListener("dragleave", (event) => {
      if (!viewPipeUse.contains(event.relatedTarget)) clearPipeDrop();
    });
    viewPipeUse.addEventListener("drop", async (event) => {
      clearPipeDrop();
      if (!canAcceptPickerDrop(event) || !pipelineUseState.record) return;
      event.preventDefault();
      const droppedPaths = await parseDraggedPickerPaths(event);
      if (!droppedPaths.length) return;
      const firstId = pipelineUseState.record.steps[0]?.op_id;
      const firstMeta = firstId ? pipelineState.opById[firstId] : null;
      const opInfo = firstId ? operations[firstId] : null;
      const allowedExts = Array.isArray(opInfo?.allowed_exts) && opInfo.allowed_exts.length
        ? opInfo.allowed_exts
        : PIPELINE_DEFAULT_EXTS;
      const { accepted, rejected } = partitionDroppedPaths(droppedPaths, allowedExts);
      const errEl = $("pipeline-use-error");
      if (!accepted.length) {
        errEl.textContent = `Arquivo incompatível. Permitido: ${formatExtList(allowedExts)}`;
        return;
      }
      const ready = api.authorize_paths ? await api.authorize_paths(accepted) : accepted;
      const allowMultiple = pipelineAllowsMultipleInputs(firstMeta);
      if (allowMultiple) {
        const seen = new Set(pipelineUseState.inputPaths);
        for (const p of ready) {
          if (!seen.has(p)) {
            pipelineUseState.inputPaths.push(p);
            seen.add(p);
          }
        }
      } else {
        pipelineUseState.inputPaths = [ready[0]];
      }
      renderPipelineUseFiles();
      await validatePipelineUseUi();
      if (externalPickerPending) {
        api.sync_picker_selection?.([...pipelineUseState.inputPaths]);
      }
      if (rejected.length) {
        const names = rejected.map((p) => p.split(/[\\/]/).pop()).slice(0, 3).join(", ");
        errEl.textContent = `Ignorado(s) por tipo incompatível: ${names}`;
      }
    });
  }

  window.onExternalFilesDropped = async (payload) => {
    hideOverlay();
    const paths = Array.isArray(payload)
      ? payload
      : (Array.isArray(payload?.paths) ? payload.paths : []);
    const droppedCount = Number(payload?.droppedCount ?? paths.length);
    if (!currentViewAcceptsFileDrop()) return;

    if (!paths.length) {
      const msg = droppedCount > 0
        ? "Apenas arquivos podem ser soltos aqui."
        : "Não foi possível ler o arquivo arrastado.";
      if (state.view === "file-picker") {
        $("picker-error").textContent = msg;
        $("picker-error").classList.remove("hidden");
      } else if (state.view === "form") {
        $("error").textContent = msg;
      } else if (state.view === "pipeline-use") {
        $("pipeline-use-error").textContent = msg;
      }
      return;
    }

    if (state.view === "file-picker" && filePickerState) {
      const opAllowed = Array.isArray(filePickerState.listing?.allowed_exts) && filePickerState.listing.allowed_exts.length
        ? filePickerState.listing.allowed_exts
        : null;
      const allowedExts = filePickerState.initialCustomExts
        ? filePickerState.initialCustomExts
        : opAllowed;
      const { accepted, rejected } = partitionDroppedPaths(paths, allowedExts);
      const errEl = $("picker-error");

      if (!accepted.length) {
        const suffix = allowedExts?.length ? ` Permitido: ${formatExtList(allowedExts)}` : "";
        errEl.textContent = `Arquivo incompatível.${suffix}`;
        errEl.classList.remove("hidden");
        return;
      }

      if (filePickerState.singleSelect) {
        filePickerState.selected = [accepted[0]];
        filePickerState.selectedSet = new Set([accepted[0]]);
      } else {
        for (const p of accepted) {
          if (!filePickerState.selectedSet.has(p)) {
            filePickerState.selectedSet.add(p);
            filePickerState.selected.push(p);
          }
        }
      }

      if (rejected.length) {
        const names = rejected.map((p) => p.split(/[\\/]/).pop()).slice(0, 3).join(", ");
        errEl.textContent = `Ignorado(s) por tipo incompatível: ${names}`;
        errEl.classList.remove("hidden");
      } else {
        errEl.textContent = "";
        errEl.classList.add("hidden");
      }

      renderPickerSelectedTray();
      renderPickerRows();
      syncPickerPreviewToggleBtn();

      const firstPath = accepted[0];
      const firstName = firstPath.split(/[\\/]/).pop() || firstPath;
      openPickerPreview({
        path: firstPath,
        name: firstName,
        ext: fileExtLower(firstPath),
        size: "",
        created: "",
      });
      return;
    }

    if (state.view === "form" && state.op) {
      const allowedExts = Array.isArray(state.op.allowed_exts) && state.op.allowed_exts.length
        ? state.op.allowed_exts
        : null;
      const { accepted, rejected } = partitionDroppedPaths(paths, allowedExts);
      if (!accepted.length) {
        const suffix = allowedExts?.length ? ` Permitido: ${formatExtList(allowedExts)}` : "";
        $("error").textContent = `Arquivo incompatível.${suffix}`;
        return;
      }
      const existing = new Set((state.fileItems || []).map((i) => i.path));
      for (const p of accepted) {
        if (!existing.has(p)) {
          state.fileItems.push({ path: p, checked: true });
          existing.add(p);
        }
      }
      syncCheckedPaths();
      if (typeof state.refreshFormFiles === "function") {
        state.refreshFormFiles();
      } else {
        fit();
      }
      if (rejected.length) {
        const names = rejected.map((p) => p.split(/[\\/]/).pop()).slice(0, 3).join(", ");
        $("error").textContent = `Ignorado(s) por tipo incompatível: ${names}`;
      } else {
        $("error").textContent = "";
      }
      return;
    }

    if (state.view === "pipeline-use" && pipelineUseState.record) {
      const firstId = pipelineUseState.record.steps[0]?.op_id;
      const firstMeta = firstId ? pipelineState.opById[firstId] : null;
      const opInfo = firstId ? operations[firstId] : null;
      const allowedExts = Array.isArray(opInfo?.allowed_exts) && opInfo.allowed_exts.length
        ? opInfo.allowed_exts
        : PIPELINE_DEFAULT_EXTS;
      const { accepted, rejected } = partitionDroppedPaths(paths, allowedExts);
      const errEl = $("pipeline-use-error");
      if (!accepted.length) {
        errEl.textContent = `Arquivo incompatível. Permitido: ${formatExtList(allowedExts)}`;
        return;
      }
      const allowMultiple = pipelineAllowsMultipleInputs(firstMeta);
      if (allowMultiple) {
        const seen = new Set(pipelineUseState.inputPaths);
        for (const p of accepted) {
          if (!seen.has(p)) {
            pipelineUseState.inputPaths.push(p);
            seen.add(p);
          }
        }
      } else {
        pipelineUseState.inputPaths = [accepted[0]];
      }
      renderPipelineUseFiles();
      await validatePipelineUseUi();
      if (rejected.length) {
        const names = rejected.map((p) => p.split(/[\\/]/).pop()).slice(0, 3).join(", ");
        errEl.textContent = `Ignorado(s) por tipo incompatível: ${names}`;
      }
    }
  };
}
