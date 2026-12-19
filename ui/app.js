/* EasyFiles interface: screens, navigation and calls to the Python bridge (window.pywebview.api). */

// Colors by file type: the card's top line and the icons take them.
const COLORS = {
  pdf: "#E5484D",
  word: "#3B82F6",
  powerpoint: "#F97316",
  excel: "#22C55E",
  pink: "#EC4899",
  multi: "#9CA3AF",
};

// Font Awesome 6 Free (solid) codepoints for the icon names used by main/catalog.py.
const ICONS = {
  "arrow-left": "f060",
  "arrow-right-arrow-left": "f0ec",
  "arrow-up-right-from-square": "f08e",
  "bolt": "f0e7",
  "bookmark": "f02e",
  "box-open": "f49e",
  "briefcase": "f0b1",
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
  "diagram-project": "f542",
  "display": "e163",
  "download": "f019",
  "droplet": "f043",
  "eraser": "f12d",
  "eye": "f06e",
  "eye-slash": "f070",
  "file-excel": "f1c3",
  "file-export": "f56e",
  "file-image": "f1c5",
  "file-lines": "f15c",
  "file-pdf": "f1c1",
  "file-powerpoint": "f1c4",
  "file-word": "f1c2",
  "filter": "f0b0",
  "fire": "f06d",
  "folder-open": "f07c",
  "gear": "f013",
  "gears": "f085",
  "gem": "f3a5",
  "hashtag": "f292",
  "image": "f03e",
  "images": "f302",
  "layer-group": "f5fd",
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
const state = { view: "main", op: null, paths: [], trail: [], poll: null, lastResultPath: "", resultReturnView: null };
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
let watermarkState = null;
let viewerDrag = null;
let redactDrag = null;
let cropDrag = null;
let stagePan = null;
let hidingTimer = null;
let viewerMode = "Apps locais";
let compareReturnView = "result";
let compareZoom = 1.0;
let wordReturnView = "result";
let wordZoom = 1.0;
let mdPreviewData = null;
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
  filterCategory: "all",
  search: "",
  steps: [],
  selectedIdx: null,
  validation: { valid: false, issues: [], transitions: [], final_output_type: "" },
  dragPayload: null,
  nextUid: 1,
};
let pipelineUseState = { record: null, inputPaths: [] };
let pipelineReturnPending = null;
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
  requestAnimationFrame(() => {
    if (api) api.fit(card.offsetWidth, card.offsetHeight);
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

function showView(view) {
  closeMinimizeMenu();
  if (view !== "sign-viewer" && view !== "compare-viewer" && view !== "word-viewer" && view !== "pdf-viewer" && view !== "redact-viewer" && view !== "crop-viewer" && view !== "pipeline") {
    card.classList.remove("viewer-mode");
  }
  for (const name of ["main", "category", "history", "about", "settings", "form", "sign-viewer", "redact-viewer", "crop-viewer", "compare-viewer", "word-viewer", "pdf-viewer", "pipeline-hub", "pipeline-list", "pipeline-use", "pipeline", "progress", "result"]) {
    $(`view-${name}`).classList.toggle("hidden", name !== view);
  }
  state.view = view;
  $(`view-${view}`).scrollTop = 0;
  clearHint();
}

async function minimizeWindow({ viewer = false } = {}) {
  if (state.view === "settings" && !viewer && warnUnsavedSettings()) {
    return;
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

function renderMain() {
  const grid = $("grid");
  grid.innerHTML = "";
  state.op = null;
  state.trail = [];
  catalog.forEach((category, index) => {
    grid.append(tile(category.label, category.icon, category.color, index, () => openCategory(category)));
  });
  grid.append(tile("Visualizar", "eye", "multi", catalog.length, openQuickViewer));
  grid.append(tile("Pipeline", "pipe", "pink", catalog.length + 1, openPipelineHub));
  $("view-main").classList.toggle("scrollable", grid.children.length > 6);
  setHeader("EasyFiles", "multi", { gear: true, history: true });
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

  // A group with a single operation and no nested groups goes straight to its file picker.
  if (!subgroups.length && ops.length === 1) {
    const parentTrail = trail.length > 2 ? trail.slice(0, -1) : (trail[0].groups.length > 1 ? trail.slice(0, 1) : []);
    beginOperation(ops[0], parentTrail);
    return;
  }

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
  } else if (state.view === "crop-viewer") {
    exitCropViewer();
  } else if (state.view === "compare-viewer") {
    exitCompareViewer();
  } else if (state.view === "word-viewer") {
    exitWordViewer();
  } else if (state.view === "pdf-viewer") {
    exitPdfViewer();
  } else if (state.view === "form" || state.view === "result") {
    returnTo();
  } else if (state.view === "category") {
    if (visibleDepth(state.trail) <= 1) {
      renderMain();
    } else {
      openTrail(state.trail.slice(0, -1));
    }
  } else if (state.view === "settings") {
    if (warnUnsavedSettings()) return;
    renderMain();
  } else if (state.view === "history" || state.view === "about") {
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
    openPipelineList();
  } else if (state.view === "pipeline") {
    exitPipeline();
  }
}

// ----- operations: file picker, form, progress and result -----

async function beginOperation(op, trail = []) {
  state.resultReturnView = null;
  state.op = op;
  state.trail = trail;
  const paths = await api.pick(op.id);
  if (!paths.length) {
    returnTo();
    return;
  }
  state.paths = paths;
  const fields = await api.form(op.id, paths);
  renderForm(op, paths, fields);
  setHeader(op.label, op.color, { back: true, depth: operationDepth() });
  showView("form");
  fit();
}

function renderForm(op, paths, fields) {
  const box = $("fields");
  box.innerHTML = "";
  $("error").textContent = "";
  $("form-submit").textContent = "Executar";

  const info = document.createElement("p");
  info.className = "files";
  info.textContent = paths.length === 1
    ? paths[0].split(/[\\/]/).pop()
    : `${paths.length} arquivos selecionados`;
  box.append(info);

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
  if (op.id === "crop") {
    renderCropForm(box, fields);
    return;
  }

  for (const field of fields) {
    box.append(buildFieldElement(field));
  }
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
  if (field.kind === "choice" && field.key === "format") {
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
      btn.textContent = option.toUpperCase();
      btn.classList.toggle("active", option === field.value);
      btn.addEventListener("click", () => {
        control.value = option;
        for (const other of buttons) other.classList.toggle("active", other === btn);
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
    const picked = await api.pick_png_image();
    if (!picked || !picked.path) return;
    pngName.textContent = picked.name;
    thumbImg.onload = () => {
      const ratio = thumbImg.naturalHeight > 0 ? thumbImg.naturalWidth / thumbImg.naturalHeight : 2.5;
      onPick(picked, ratio);
    };
    thumbImg.src = picked.preview;
    thumbWrap.classList.remove("hidden");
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
    makeSegmented("Modo de assinatura", ["Automática", "Manual"], signState.mode, (mode) => {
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

async function openSignViewer() {
  $("error").textContent = "";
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
  updateZoomUi("viewer", 1.0);

  card.classList.add("viewer-mode");
  await api.fit_viewer(null);
  setHeader("Assinar PDF", state.op.color, { back: true, depth: operationDepth() });
  showView("sign-viewer");
  $("viewer-error").textContent = "";
  await loadViewerPage(1);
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

function clampPlacement(item) {
  item.width = Math.max(0.08, Math.min(0.95, item.width));
  item.height = Math.max(0.035, Math.min(0.60, item.height));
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
    makeSegmented("Modo de anonimização", ["Automática", "Manual"], redactState.mode, (mode) => {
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
  labelRow.append(labelText, quickActions);

  const entityList = document.createElement("div");
  entityList.className = "entity-list";
  const checkboxes = [];
  for (const item of catalogItems) {
    const row = document.createElement("label");
    row.className = "entity-option";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = redactState.entities.has(item.key);
    cb.addEventListener("change", () => {
      if (cb.checked) redactState.entities.add(item.key);
      else redactState.entities.delete(item.key);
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
      redactState.entities.add(key);
    }
  });
  noneBtn.addEventListener("click", () => {
    redactState.entities.clear();
    for (const { cb } of checkboxes) cb.checked = false;
  });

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
    mode: "Automática",
    entities: [...redactState.entities].join(","),
    pages: redactState.pages,
    name: redactState.name,
  });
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
  return /<\/head>/i.test(rawHtml) ? rawHtml.replace(/<\/head>/i, `${theme}</head>`) : `${theme}${rawHtml}`;
}

function applyCompareZoom(nextZoom) {
  compareZoom = clampZoom(nextZoom);
  updateZoomUi("compare", compareZoom);
  const frame = $("compare-frame");
  frame.style.width = `${(100 / compareZoom).toFixed(4)}%`;
  frame.style.height = `${(100 / compareZoom).toFixed(4)}%`;
  frame.style.transform = `scale(${compareZoom})`;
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
  frame.style.width = `${(100 / wordZoom).toFixed(4)}%`;
  frame.style.height = `${(100 / wordZoom).toFixed(4)}%`;
  frame.style.transform = `scale(${wordZoom})`;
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
}) {
  wordReturnView = returnView;
  $("md-mode-tabs").classList.toggle("hidden", !showMdTabs);
  const frame = $("word-frame");
  frame.classList.toggle("html-mode", htmlMode);
  if (srcdoc !== undefined) frame.srcdoc = srcdoc;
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
  $("word-frame").srcdoc = isCode ? mdPreviewData.code_html : mdPreviewData.html;
}

async function openMarkdownViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const preview = targetPath ? await api.read_markdown_html(targetPath) : await api.read_markdown_html();
  mdPreviewData = { html: preview.html, code_html: preview.code_html || preview.html };
  setMarkdownTab("preview");
  await presentWordFrame({
    pageLabel: preview.name || "Markdown (.md)",
    title: title || preview.name || (state.op ? state.op.label : "Markdown"),
    accent: color || (state.op ? state.op.color : "multi"),
    returnView,
    viewerWidth: preview.viewer_width,
    showMdTabs: true,
  });
}

function exitWordViewer() {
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
    const pickedPath = await api.pick_viewer_file();
    if (!pickedPath) return;
    const name = pickedPath.split(/[\\/]/).pop() || "Visualizar";
    await openOutputFile(pickedPath, {
      returnView: "main",
      title: name,
      fromHistory: false,
      forceInternal: true,
    });
  } catch (error) {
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
    saveBtn.textContent = pipelineState.editingId ? "Atualizar" : "Salvar";
  }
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
  grid.append(tile("Criar pipeline", "plus", "pink", 0, () => openPipeline(null, "hub")));
  grid.append(tile("Pipelines", "pipe", "pink", 1, openPipelineList));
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
    empty.textContent = "Nenhum pipeline salvo ainda.";
    const createBtn = document.createElement("button");
    createBtn.type = "button";
    createBtn.className = "btn primary";
    createBtn.textContent = "Criar pipeline";
    createBtn.addEventListener("click", () => openPipeline(null, "list"));
    list.append(empty, createBtn);
  } else {
    for (const item of items) {
      const row = document.createElement("div");
      row.className = "pipeline-saved-row";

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

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "pipe-mini-btn danger";
      delBtn.title = `Excluir "${item.name}"`;
      delBtn.textContent = "×";
      delBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        askPipelineDeleteConfirm(item);
      });

      actions.append(useBtn, delBtn);
      row.append(iconWrap, info, actions);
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
  return meta.output_type;
}

function isNextStepCompatibleClient(prevOut, nextIn) {
  if (!prevOut) return true;
  if (prevOut === nextIn) return true;
  if (prevOut === "docx" && nextIn === "word_doc") return true;
  if (prevOut === "pptx" && nextIn === "powerpoint_doc") return true;
  if (prevOut === "xlsx" && nextIn === "excel_doc") return true;
  if (prevOut === "pdf" && nextIn === "pdf_multi") return true;
  if (prevOut === "folder(pdf)" && nextIn === "pdf_multi") return true;
  if (["png", "jpg", "webp", "tiff", "bmp", "ico"].includes(prevOut) && (nextIn === "image" || nextIn === "image_multi")) {
    return true;
  }
  if (prevOut.startsWith("folder(")) {
    const inner = prevOut.slice(7, -1);
    if (["png", "jpg", "webp", "tiff", "bmp", "ico"].includes(inner) && nextIn === "image_multi") return true;
  }
  return false;
}

function summarizePipelineStep(step, meta) {
  const v = step.values || {};
  if (meta.id === "crop") {
    if (v.mode === "Manual") {
      return v.crop_boxes ? "Manual • Área definida" : "Manual • Ajuste na régua";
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
      let count = 0;
      try { count = JSON.parse(v.placements || "[]").length; } catch {}
      return `Manual${count ? ` (${count} pos.)` : ""}`;
    }
    return `Automática • ${v.image_name ? `PNG: ${v.image_name}` : (v.text || "Texto")}`;
  }
  if (meta.id === "redact") {
    const mode = v.mode || "Automática";
    if (mode === "Manual") {
      let count = 0;
      try { count = JSON.parse(v.placements || "[]").length; } catch {}
      return `Manual${count ? ` (${count} áreas)` : ""}`;
    }
    const cnt = String(v.entities || "").split(",").filter(Boolean).length;
    return `Automática • ${cnt} tipos`;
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
  const saveBtn = $("pipeline-save");
  const errEl = $("pipeline-error");
  const duplicate = hasDuplicatePipelineIdentity();

  clearBtn.disabled = !pipelineState.steps.length && !pipelineState.name.trim();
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

function renderPipelineFilters() {
  const box = $("pipeline-filters");
  box.replaceChildren();
  const options = [{ id: "all", label: "Todos" }, ...(pipelineState.catalog?.categories || [])];
  for (const opt of options) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pipeline-filter-btn";
    btn.classList.toggle("active", pipelineState.filterCategory === opt.id);
    btn.textContent = opt.label;
    btn.addEventListener("click", () => {
      pipelineState.filterCategory = opt.id;
      renderPipelineFilters();
      renderPipelinePalette();
    });
    box.append(btn);
  }
}

function renderPipelinePalette() {
  const list = $("pipeline-palette");
  list.replaceChildren();
  const allOps = pipelineState.catalog?.operations || [];
  const q = pipelineState.search.trim().toLowerCase();
  const cat = pipelineState.filterCategory;
  const lastStep = pipelineState.steps[pipelineState.steps.length - 1];
  const tailOut = lastStep ? stepOutputTypeClient(lastStep) : "";

  const filtered = allOps.filter((op) => {
    if (cat !== "all" && op.category_id !== cat) return false;
    if (q && !op.label.toLowerCase().includes(q) && !op.category_label.toLowerCase().includes(q)) return false;
    return true;
  });
  $("pipeline-palette-count").textContent = String(filtered.length);

  for (const op of filtered) {
    const item = document.createElement("div");
    item.className = "pipe-palette-item";
    item.draggable = true;
    item.setAttribute("role", "button");
    item.tabIndex = 0;
    item.style.setProperty("--c", COLORS[op.color] || COLORS.multi);
    item.dataset.opId = op.id;

    if (tailOut) {
      const ok = isNextStepCompatibleClient(tailOut, op.input_type);
      item.classList.toggle("compatible", ok);
      item.classList.toggle("dimmed", !ok);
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

    const addBtn = document.createElement("button");
    addBtn.type = "button";
    addBtn.className = "pipe-item-add";
    addBtn.title = `Adicionar "${op.label}" ao pipeline`;
    addBtn.textContent = "+";
    addBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      insertPipelineStep(op.id);
    });

    item.append(icon, meta, addBtn);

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
    item.addEventListener("click", () => insertPipelineStep(op.id));
    item.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        insertPipelineStep(op.id);
      }
    });

    list.append(item);
  }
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
    msg.textContent = "Arraste funções da esquerda para cá (ou clique em +) para construir o seu pipeline de arquivos.";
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
    upBtn.className = "pipe-mini-btn";
    upBtn.textContent = "↑";
    upBtn.title = "Mover etapa para cima";
    upBtn.disabled = idx === 0;
    upBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      movePipelineStepTo(idx, idx - 1);
    });

    const downBtn = document.createElement("button");
    downBtn.type = "button";
    downBtn.className = "pipe-mini-btn";
    downBtn.textContent = "↓";
    downBtn.title = "Mover etapa para baixo";
    downBtn.disabled = idx === pipelineState.steps.length - 1;
    downBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      movePipelineStepTo(idx, idx + 2);
    });

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "pipe-mini-btn danger";
    delBtn.textContent = "×";
    delBtn.title = "Remover etapa";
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
      const conn = document.createElement("div");
      conn.className = "pipe-connector";
      if (tr && !tr.compatible) conn.classList.add("invalid");
      const pill = document.createElement("span");
      pill.className = "pipe-connector-pill";
      if (tr) {
        pill.textContent = tr.compatible
          ? `${tr.from_label} ➔ ${tr.to_label}`
          : `${tr.from_label} ✕ ${tr.to_label}`;
        if (tr.message) conn.title = tr.message;
      } else {
        pill.textContent = "➔";
      }
      conn.append(pill);
      flow.append(conn);
      flow.append(makeDropSlot(idx + 1));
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

  // Manual controls inside pipeline (only configured visually when running in "Usar")
  const warn = document.createElement("div");
  warn.className = "pipeline-note-box";
  warn.textContent = stepIdx === 0
    ? "No modo Manual, a régua visual abrirá com o PDF escolhido ao usar o pipeline."
    : "Para corte manual pela régua, esta etapa deve ser a 1ª do pipeline (ou use Automático).";
  manualWrap.append(warn);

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

  box.append(makeSegmented("Modo de anonimização", ["Automática", "Manual"], mode, syncMode));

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

  const info = document.createElement("div");
  info.className = "pipeline-note-box";
  info.textContent = stepIdx === 0
    ? "No modo Manual, a tela de seleção abrirá com o PDF escolhido ao usar o pipeline."
    : "Para seleção manual por clique, esta etapa deve ser a 1ª do pipeline (ou use Automática).";
  manualWrap.append(info);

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

  box.append(makeSegmented("Modo da assinatura", ["Automática", "Manual"], mode, syncMode));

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
    const picked = await api.pick_signature_image();
    if (!picked || !picked.path) return;
    v.image_path = picked.path;
    v.image_name = picked.name;
    imgBtn.textContent = `PNG: ${picked.name} (trocar)`;
    updateSelectedNodeSummary();
  });

  autoWrap.append(textField, fontField, posField, imgBtn);

  const info = document.createElement("div");
  info.className = "pipeline-note-box";
  info.textContent = stepIdx === 0
    ? "No modo Manual, a tela para posicionar a assinatura abrirá com o PDF escolhido ao usar o pipeline."
    : "Para posicionamento manual, esta etapa deve ser a 1ª do pipeline (ou use Automática).";
  manualWrap.append(info);

  box.append(autoWrap, manualWrap);
  syncMode(mode);

  const pagesEl = buildFieldElement({ ...fieldsMap.pages, value: v.pages || "" });
  pagesEl.querySelector("input").addEventListener("input", (e) => {
    v.pages = e.target.value;
    updateSelectedNodeSummary();
  });
  box.append(pagesEl);
}

function renderPipelineEditor() {
  const col = $("pipeline-editor-col");
  const box = $("pipeline-editor-body");
  box.replaceChildren();
  const idx = pipelineState.selectedIdx;
  const isOpen = idx !== null && Boolean(pipelineState.steps[idx]);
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
      const picked = await api.pick_png_image();
      if (!picked || !picked.path) return;
      step.values.image_path = picked.path;
      step.values.image_name = picked.name;
      imgBtn.textContent = `PNG: ${picked.name} (trocar)`;
      updateSelectedNodeSummary();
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
  };
  if (labels[ioType]) return labels[ioType];
  if (ioType && ioType.startsWith("folder(")) return `Pasta (${ioType.slice(7, -1).toUpperCase()})`;
  return meta ? meta.output_label : String(ioType || "").toUpperCase();
}

async function openPipeline(savedRecord = null, returnView = "hub") {
  await ensurePipelineCatalog();
  pipelineState.existing = await api.list_pipelines();
  pipelineReturnPending = null;
  pipelineState.returnView = returnView;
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
  } else {
    pipelineState.editingId = null;
    pipelineState.name = "";
    pipelineState.icon = pickRandomPipelineIcon();
    pipelineState.steps = [];
    pipelineState.selectedIdx = null;
    $("pipeline-output-name").value = "";
  }

  renderPipelineFilters();
  renderPipelineIconPicker();
  syncPipelineIdentityUi();
  renderPipelinePalette();
  renderPipelineFlow();
  renderPipelineEditor();
  await refreshPipelineState({ renderPalette: true, renderFlow: true });
  card.classList.add("viewer-mode");
  await api.fit_viewer(860);
  setHeader(pipelineState.name || "Criar pipeline", "pink", { back: true, depth: returnView === "list" ? 3 : 2 });
  showView("pipeline");
}

function exitPipeline() {
  pipelineReturnPending = null;
  $("pipeline-icon-popover").classList.add("hidden");
  card.classList.remove("viewer-mode");
  if (pipelineState.returnView === "list") {
    openPipelineList();
    return;
  }
  openPipelineHub();
}

function renderPipelineUseFiles() {
  const box = $("pipeline-use-files");
  box.replaceChildren();
  const saved = pipelineUseState.record;
  const firstMeta = saved && saved.steps.length ? pipelineState.opById[saved.steps[0].op_id] : null;
  const multiple = Boolean(firstMeta && firstMeta.multiple);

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

  const started = await api.start_pipeline(pipelineUseState.inputPaths, stepsToRun, outName);
  if (!started) {
    $("pipeline-use-error").textContent = "Já existe um processo em andamento.";
    return;
  }
  setHeader(saved.name, state.op.color, { depth: 3 });
  setProgressState("Iniciando pipeline…", 0);
  showView("progress");
  fit();
  pollJob();
}

async function processPipelineUse() {
  const saved = pipelineUseState.record;
  if (!saved || !pipelineUseState.inputPaths.length) return;
  const steps = saved.steps.map((s) => ({ op_id: s.op_id, values: { ...(s.values || {}) } }));
  const first = steps[0];
  const firstPath = pipelineUseState.inputPaths[0];

  if (first && firstPath.toLowerCase().endsWith(".pdf")) {
    if (first.op_id === "crop" && first.values.mode === "Manual" && !first.values.crop_boxes) {
      pipelineReturnPending = { mode: "use", steps };
      state.op = { id: "crop", label: saved.name, color: "pdf" };
      state.paths = [firstPath];
      cropState = {
        mode: "Manual",
        margins: first.values.margins || "10, 10, 10, 10",
        pages: first.values.pages || "",
        name: $("pipeline-use-output").value.trim() || "recortado.pdf",
        page: 1,
        pageCount: 1,
        pagesInfo: [],
        zoom: 1.0,
        applyAll: true,
        allBox: defaultCropBox(),
        perPage: {},
      };
      await openCropViewer();
      $("crop-viewer-apply").textContent = "Processar pipeline";
      return;
    }
    if (first.op_id === "redact" && first.values.mode === "Manual" && !first.values.placements) {
      pipelineReturnPending = { mode: "use", steps };
      state.op = { id: "redact", label: saved.name, color: "pdf" };
      state.paths = [firstPath];
      redactState = {
        mode: "Manual",
        entities: new Set(),
        pages: first.values.pages || "",
        name: $("pipeline-use-output").value.trim() || "anonimizado.pdf",
        tool: "text",
        page: 1,
        pageCount: 1,
        pagesInfo: [],
        wordsByPage: {},
        placements: [],
        activeId: null,
        nextId: 1,
      };
      await openRedactViewer();
      $("redact-viewer-apply").textContent = "Processar pipeline";
      return;
    }
    if (first.op_id === "sign" && first.values.mode === "Manual" && !first.values.placements) {
      pipelineReturnPending = { mode: "use", steps };
      state.op = { id: "sign", label: saved.name, color: "pdf" };
      state.paths = [firstPath];
      signState = {
        mode: "Manual",
        source: first.values.image_path ? "Imagem" : "Texto",
        text: first.values.text || "",
        font: first.values.font || "",
        imagePath: first.values.image_path || "",
        imageName: first.values.image_name || "",
        imagePreview: "",
        imageRatio: 2.6,
        position: first.values.position || "",
        pages: first.values.pages || "",
        name: $("pipeline-use-output").value.trim() || "assinado.pdf",
        page: 1,
        pageCount: 1,
        pagesInfo: [],
        zoom: 1.0,
        placements: [],
        activeId: null,
        nextId: 1,
      };
      await openSignViewer();
      $("viewer-apply").textContent = "Processar pipeline";
      return;
    }
  }
  await launchPipelineUseExecution(steps);
}

async function returnFromPipelineViewer() {
  const pending = pipelineReturnPending;
  pipelineReturnPending = null;
  $("crop-viewer-apply").textContent = "Recortar PDF";
  $("redact-viewer-apply").textContent = "Anonimizar PDF";
  $("viewer-apply").textContent = "Assinar PDF";
  if (pending && pending.mode === "use" && pipelineUseState.record) {
    await openPipelineUse(pipelineUseState.record, { keepFiles: true });
    return;
  }
  openPipelineList();
}

async function openOutputFile(targetPath, { returnView = "result", opId = null, title = null, color = null, fromHistory = false, forceInternal = false } = {}) {
  const lower = (targetPath || "").toLowerCase();
  const useEasyFiles = forceInternal || viewerMode === "EasyFiles";
  if (opId === "compare") {
    await openCompareViewer(fromHistory ? targetPath : null, returnView, title, color);
    return;
  }
  if (lower.endsWith(".docx") && (useEasyFiles || !(await api.has_external_word_app()))) {
    await openWordViewer(targetPath, returnView, title, color);
    return;
  }
  if (lower.endsWith(".pptx") && (useEasyFiles || !(await api.has_external_powerpoint_app()))) {
    await openPowerPointViewer(targetPath, returnView, title, color);
    return;
  }
  if ((lower.endsWith(".md") || lower.endsWith(".markdown")) && (useEasyFiles || !(await api.has_external_markdown_app()))) {
    await openMarkdownViewer(targetPath, returnView, title, color);
    return;
  }
  if (lower.endsWith(".pdf") && (useEasyFiles || !(await api.has_external_pdf_app()))) {
    await openPdfViewer(targetPath, returnView, title, color);
    return;
  }
  if ((lower.endsWith(".html") || lower.endsWith(".htm")) && useEasyFiles) {
    await openHtmlViewer(targetPath, returnView, title, color);
    return;
  }
  if (forceInternal) {
    throw new Error("Formato sem visualizador interno (use PDF, DOCX, PPTX, MD ou HTML).");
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
  const minDot = $("minimize-dot");
  const menuDot = $("menu-about-dot");
  if (minDot) minDot.classList.toggle("hidden", !hasUpdate);
  if (menuDot) menuDot.classList.toggle("hidden", !hasUpdate);
  const minBtn = $("minimize");
  if (minBtn) {
    minBtn.title = hasUpdate
      ? `Nova atualização v${updateStatus.latest_version} disponível (clique direito: Informações)`
      : "Minimizar (clique direito: opções)";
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
  setHeader("Informações", "multi", { back: true, depth: 1 });
  showView("about");
  fit();
}

function quitApplication() {
  closeMinimizeMenu();
  if (state.view === "settings" && warnUnsavedSettings()) return;
  api.quit();
}

async function openHistory() {
  const items = await api.get_history();
  const list = $("history-list");
  list.replaceChildren();
  $("history-error").textContent = "";
  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "history-empty";
    empty.textContent = "Nenhum arquivo gerado nesta sessão.";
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
      meta.textContent = `${item.op_label} • ${item.time}`;
      info.append(name, meta);

      const openBtn = document.createElement("button");
      openBtn.type = "button";
      openBtn.className = "btn ghost btn-sm";
      openBtn.textContent = "Abrir";
      openBtn.addEventListener("click", async () => {
        $("history-error").textContent = "";
        try {
          await openOutputFile(item.path, {
            returnView: "history",
            opId: item.op_id,
            title: item.op_label,
            color: item.color,
            fromHistory: true,
          });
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

function setProgressState(message = "Processando…", percent = null) {
  $("progress-text").textContent = message || "Processando…";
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
  const started = await api.start(state.op.id, state.paths, values);
  if (!started) {
    $("error").textContent = "Já existe um processo em andamento.";
    return;
  }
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
      if (job.message || typeof job.percent === "number") {
        setProgressState(job.message || "Processando…", job.percent);
      }
      return;
    }
    clearInterval(state.poll);
    const wait = Math.max(0, 800 - (Date.now() - started));
    setTimeout(() => showResult(job), wait);
  }, 150);
}

function showResult(job) {
  const icon = $("result-icon");
  const text = $("result-text");
  const canOpen = job.state === "done" && Boolean(job.path);
  state.lastResultPath = canOpen ? job.path : "";
  $("open-error").textContent = "";
  $("open-result").classList.toggle("hidden", !canOpen);
  $("close-result").className = canOpen ? "btn ghost" : "btn primary";
  if (job.state === "done") {
    setIcon(icon, "circle-check");
    icon.style.color = "#4ADE80";
    text.textContent = `Arquivo salvo em:\n${job.path}`;
  } else {
    setIcon(icon, "triangle-exclamation");
    icon.style.color = "#F87171";
    text.textContent = job.message || "Não foi possível concluir.";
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

function applyTextSize(size) {
  const clamped = updateTextSizePreview(size);
  document.documentElement.style.setProperty("--font-size", `${clamped}px`);
  return clamped;
}

function snapshotFromSettings(data) {
  return {
    window_animation: Boolean(data.settings.window_animation),
    icon_appear_animation: Boolean(data.settings.icon_appear_animation),
    icon_hover_animation: Boolean(data.settings.icon_hover_animation),
    tooltip_typing_animation: Boolean(data.settings.tooltip_typing_animation),
    icon_size: Number(data.settings.icon_size ?? iconSizeBounds.default),
    text_size: Number(data.settings.text_size ?? textSizeBounds.default),
    viewer_mode: data.settings.viewer_mode || "Apps locais",
    download_dir: data.download_dir || "",
  };
}

function hasSettingsChanges() {
  if (!savedSettingsSnapshot || !draftSettings) return false;
  return Object.keys(savedSettingsSnapshot).some((key) => draftSettings[key] !== savedSettingsSnapshot[key]);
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
  box.textContent = "As alterações não serão aplicadas se você sair sem confirmar. Clique em \"Aplicar\" para salvar ou em \"Descartar\" para desfazer.";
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
  paintViewerModeButtons(draftSettings.viewer_mode);
  $("folder-path").textContent = draftSettings.download_dir;
  syncSettingsDirtyUi();
}

function paintViewerModeButtons(mode) {
  for (const btn of document.querySelectorAll("#viewer-mode-segmented .seg-btn")) {
    const active = btn.dataset.viewerMode === mode;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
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
  viewerMode = data.settings.viewer_mode || "Apps locais";
  paintViewerModeButtons(viewerMode);
  applyIconSize(data.settings.icon_size);
  applyTextSize(data.settings.text_size);
}

async function openSettings() {
  const data = await api.get_settings();
  applySettings(data);
  savedSettingsSnapshot = snapshotFromSettings(data);
  draftSettings = { ...savedSettingsSnapshot };
  settingsControls = {};
  const list = $("setting-list");
  list.innerHTML = "";
  for (const [key, label] of SETTINGS) {
    const on = Boolean(draftSettings[key]);
    const row = document.createElement("div");
    row.className = "row";

    const name = document.createElement("span");
    name.className = "label";
    name.textContent = label;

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
      state_text.textContent = checked ? "Ligado" : "Desligado";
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
  paintDraftSettings();
  setHeader("Configurações", "multi", { back: true, depth: 1 });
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
  const updated = await api.set_settings(draftSettings);
  applySettings(updated);
  savedSettingsSnapshot = snapshotFromSettings(updated);
  draftSettings = { ...savedSettingsSnapshot };
  paintDraftSettings();
  fit();
}

function discardDraftSettings() {
  if (!savedSettingsSnapshot) return;
  draftSettings = { ...savedSettingsSnapshot };
  paintDraftSettings();
  fit();
}

// ----- entry points -----

// Called by the tray menu (through WebApi.show): opens the operation, or the main screen when no operation is given.
window.openFrom = async (opId) => {
  await booted;
  clearTimeout(hidingTimer);
  card.classList.remove("rise", "sink");
  void card.offsetWidth; // restart the slide-up animation
  card.classList.add("rise");
  if (opId && operations[opId]) {
    beginOperation(operations[opId], []);
  } else {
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

const booted = ready.then(async (bridge) => {
  api = bridge;
  catalog = await api.get_catalog();
  signatureFonts = await api.get_signature_fonts();
  textFonts = await api.get_text_fonts();
  anonymizeEntities = await api.get_anonymize_entities();
  for (const category of catalog) registerOperations(category);
  setIcon($("back"), "arrow-left");
  setIcon($("history-btn"), "clock-rotate-left");
  setIcon($("gear"), "gear");
  setIcon($("pick-folder"), "folder-open");
  setIcon($("minimize-icon"), "minus");
  setIcon($("menu-about-icon"), "circle-info");
  setIcon($("about-update-icon"), "download");
  setIcon($("menu-quit-icon"), "power-off");
  setIcon($("viewer-prev"), "chevron-left");
  setIcon($("viewer-next"), "chevron-right");
  setIcon($("redact-prev"), "chevron-left");
  setIcon($("redact-next"), "chevron-right");
  setIcon($("crop-prev"), "chevron-left");
  setIcon($("crop-next"), "chevron-right");
  setIcon($("pdf-prev"), "chevron-left");
  setIcon($("pdf-next"), "chevron-right");
  bindZoomControls("viewer", () => (signState ? signState.zoom || 1 : 1), setSignZoom, "viewer-stage");
  bindZoomControls("redact", () => (redactState ? redactState.zoom || 1 : 1), setRedactZoom, "redact-stage");
  bindZoomControls("crop", () => (cropState ? cropState.zoom || 1 : 1), setCropZoom, "crop-stage");
  bindZoomControls("compare", () => compareZoom, applyCompareZoom);
  bindZoomControls("word", () => wordZoom, applyWordZoom);
  bindZoomControls("pdf", () => (pdfViewerState ? pdfViewerState.zoom || 1 : 1), setPdfViewerZoom, "pdf-stage");
  bindStagePan("viewer-stage");
  bindStagePan("redact-stage");
  bindStagePan("crop-stage");
  bindStagePan("pdf-stage");
  $("back").addEventListener("click", goBack);
  $("history-btn").addEventListener("click", openHistory);
  $("history-btn").addEventListener("mouseenter", () => typeHint("Histórico"));
  $("history-btn").addEventListener("mouseleave", clearHint);
  $("gear").addEventListener("click", openSettings);
  $("gear").addEventListener("mouseenter", () => typeHint("Configurações"));
  $("gear").addEventListener("mouseleave", clearHint);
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
      paintViewerModeButtons(draftSettings.viewer_mode);
      syncSettingsDirtyUi();
    });
  }
  $("settings-apply").addEventListener("click", applyDraftSettings);
  $("settings-discard").addEventListener("click", discardDraftSettings);
  $("minimize").addEventListener("click", () => {
    closeMinimizeMenu();
    minimizeWindow({ viewer: card.classList.contains("viewer-mode") });
  });
  $("minimize").addEventListener("contextmenu", (event) => {
    event.preventDefault();
    toggleMinimizeMenu();
  });
  $("menu-about-btn").addEventListener("click", openAbout);
  $("menu-quit-btn").addEventListener("click", quitApplication);
  document.addEventListener("mousedown", (event) => {
    const menu = $("minimize-menu");
    if (menu.classList.contains("hidden")) return;
    if (!event.target.closest("#minimize-menu") && !event.target.closest("#minimize")) {
      closeMinimizeMenu();
    }
  });
  $("cancel").addEventListener("click", returnTo);
  $("back-result").addEventListener("click", returnTo);
  $("close-result").addEventListener("click", () => minimizeWindow());
  $("open-result").addEventListener("click", async () => {
    $("open-error").textContent = "";
    try {
      await openOutputFile(state.lastResultPath, {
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
  $("compare-close").addEventListener("click", () => minimizeWindow({ viewer: true }));
  $("word-back").addEventListener("click", exitWordViewer);
  $("word-close").addEventListener("click", () => minimizeWindow({ viewer: true }));
  for (const btn of document.querySelectorAll("#md-mode-tabs .tool-btn")) {
    btn.addEventListener("click", () => setMarkdownTab(btn.dataset.mdTab));
  }
  $("pdf-prev").addEventListener("click", () => loadPdfViewerPage(pdfViewerState.page - 1));
  $("pdf-next").addEventListener("click", () => loadPdfViewerPage(pdfViewerState.page + 1));
  $("pdf-back").addEventListener("click", exitPdfViewer);
  $("pdf-close").addEventListener("click", () => minimizeWindow({ viewer: true }));
  $("pick-folder").addEventListener("click", pickFolder);
  $("form").addEventListener("submit", (event) => {
    event.preventDefault();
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
    if (state.op && state.op.id === "crop") {
      submitCropForm();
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
  $("viewer-remove").addEventListener("click", () => {
    if (signState && signState.activeId !== null) removeSignature(signState.activeId);
  });
  $("viewer-back").addEventListener("click", exitSignViewer);
  $("viewer-close").addEventListener("click", () => minimizeWindow({ viewer: true }));
  $("viewer-apply").addEventListener("click", () => {
    if (!signState || !signState.placements.length) {
      $("viewer-error").textContent = "Clique no PDF para posicionar ao menos uma assinatura.";
      return;
    }
    if (pipelineReturnPending) {
      const steps = pipelineReturnPending.steps || [];
      if (steps[0]) {
        Object.assign(steps[0].values, buildSignValues());
      }
      pipelineReturnPending = null;
      $("viewer-apply").textContent = "Assinar PDF";
      card.classList.remove("viewer-mode");
      launchPipelineUseExecution(steps);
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
  $("redact-viewer-close").addEventListener("click", () => minimizeWindow({ viewer: true }));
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
      const steps = pipelineReturnPending.steps || [];
      if (steps[0]) {
        steps[0].values.mode = "Manual";
        steps[0].values.placements = serialized;
      }
      pipelineReturnPending = null;
      $("redact-viewer-apply").textContent = "Anonimizar PDF";
      card.classList.remove("viewer-mode");
      launchPipelineUseExecution(steps);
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
  $("crop-viewer-close").addEventListener("click", () => minimizeWindow({ viewer: true }));
  $("crop-viewer-apply").addEventListener("click", () => {
    if (!cropState) return;
    const payload = cropState.applyAll
      ? { all: cropState.allBox }
      : { all: cropState.allBox, pages: cropState.perPage };
    const serialized = JSON.stringify(payload);
    if (pipelineReturnPending) {
      const steps = pipelineReturnPending.steps || [];
      if (steps[0]) {
        steps[0].values.mode = "Manual";
        steps[0].values.pages = cropState.pages;
        steps[0].values.crop_boxes = serialized;
      }
      pipelineReturnPending = null;
      $("crop-viewer-apply").textContent = "Recortar PDF";
      card.classList.remove("viewer-mode");
      launchPipelineUseExecution(steps);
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
      item.width = Math.min(1 - item.x, Math.max(0.08, viewerDrag.startW + (pt.x - viewerDrag.startX)));
      item.height = Math.min(1 - item.y, Math.max(0.035, viewerDrag.startH + (pt.y - viewerDrag.startY)));
      renderViewerOverlays();
    }
  });

  window.addEventListener("mouseup", () => {
    if (stagePan) {
      stagePan.stage.classList.remove("panning");
      stagePan = null;
    }
    cropDrag = null;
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
    } else if (state.view === "pdf-viewer") {
      layoutPdfViewerPage();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!$("minimize-menu").classList.contains("hidden")) {
        closeMinimizeMenu();
        return;
      }
      minimizeWindow({ viewer: card.classList.contains("viewer-mode") });
    } else if (event.ctrlKey && card.classList.contains("viewer-mode")) {
      const applyZoom =
        state.view === "sign-viewer" ? setSignZoom
        : state.view === "redact-viewer" ? setRedactZoom
        : state.view === "crop-viewer" ? setCropZoom
        : state.view === "pdf-viewer" ? setPdfViewerZoom
        : state.view === "compare-viewer" ? applyCompareZoom
        : state.view === "word-viewer" ? applyWordZoom
        : null;
      const current =
        state.view === "sign-viewer" ? (signState?.zoom || 1)
        : state.view === "redact-viewer" ? (redactState?.zoom || 1)
        : state.view === "crop-viewer" ? (cropState?.zoom || 1)
        : state.view === "pdf-viewer" ? (pdfViewerState?.zoom || 1)
        : state.view === "word-viewer" ? wordZoom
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
    renderPipelinePalette();
  });
  $("pipeline-name-input").addEventListener("input", (event) => {
    pipelineState.name = event.target.value;
    $("pipeline-save-msg").classList.add("hidden");
    $("title").textContent = pipelineState.name.trim() || "Criar pipeline";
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
    const pop = $("pipeline-icon-popover");
    if (!pop || pop.classList.contains("hidden")) return;
    if (!event.target.closest(".pipeline-icon-wrap")) {
      pop.classList.add("hidden");
    }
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
      exitPipeline();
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
    const chosen = await api.pick_pipeline_inputs(firstId);
    if (!chosen || !chosen.length) return;
    if (firstMeta && firstMeta.multiple) {
      const seen = new Set(pipelineUseState.inputPaths);
      for (const path of chosen) {
        if (!seen.has(path)) {
          pipelineUseState.inputPaths.push(path);
          seen.add(path);
        }
      }
    } else {
      pipelineUseState.inputPaths = [chosen[0]];
    }
    renderPipelineUseFiles();
    await validatePipelineUseUi();
  });
  $("pipeline-use-run").addEventListener("click", processPipelineUse);
  $("about-update-btn").addEventListener("click", async () => {
    const started = await api.start_update_install();
    await window.refreshUpdateUi();
    if (started) pollUpdateDownload();
  });
  $("about-update-link").addEventListener("click", () => api.open_release_page());
  $("pipeline-delete-cancel").addEventListener("click", closePipelineDeleteConfirm);
  $("pipeline-delete-confirm").addEventListener("click", (event) => {
    if (event.target === $("pipeline-delete-confirm")) {
      closePipelineDeleteConfirm();
    }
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
      closePipelineDeleteConfirm();
      $("pipeline-list-error").textContent = error.message || String(error);
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && pendingDeletePipeline) {
      closePipelineDeleteConfirm();
    }
  });

  applySettings(await api.get_settings());
  await window.refreshUpdateUi();
  renderMain();
});
