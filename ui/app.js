/* EasyFiles interface: screens, navigation and calls to the Python bridge (window.pywebview.api). */

// Colors by file type: the card's top line and the icons take them.
const COLORS = {
  pdf: "#E5484D",
  word: "#3B82F6",
  powerpoint: "#F97316",
  excel: "#22C55E",
  multi: "#9CA3AF",
};

// Font Awesome 6 Free (solid) codepoints for the icon names used by main/catalog.py.
const ICONS = {
  "arrow-left": "f060",
  "arrow-right-arrow-left": "f0ec",
  "arrow-up-right-from-square": "f08e",
  "box-open": "f49e",
  "chevron-down": "f078",
  "chevron-left": "f053",
  "chevron-right": "f054",
  "circle-check": "f058",
  "circle-question": "f059",
  "clock-rotate-left": "f1da",
  "code": "f121",
  "code-compare": "e13a",
  "compress": "f066",
  "crop-simple": "f565",
  "display": "e163",
  "droplet": "f043",
  "eraser": "f12d",
  "eye-slash": "f070",
  "file-excel": "f1c3",
  "file-export": "f56e",
  "file-image": "f1c5",
  "file-lines": "f15c",
  "file-pdf": "f1c1",
  "file-powerpoint": "f1c4",
  "file-word": "f1c2",
  "folder-open": "f07c",
  "gear": "f013",
  "hashtag": "f292",
  "image": "f03e",
  "layer-group": "f5fd",
  "list-ol": "f0cb",
  "lock": "f023",
  "magnifying-glass": "f002",
  "minus": "f068",
  "images": "f302",
  "object-group": "f247",
  "pen-to-square": "f044",
  "rotate-right": "f2f9",
  "scissors": "f0c4",
  "screwdriver-wrench": "f7d9",
  "shield-halved": "f3ed",
  "signature": "f5b7",
  "sort": "f0dc",
  "table": "f0ce",
  "trash-can": "f2ed",
  "triangle-exclamation": "f071",
  "unlock": "f09c",
};

// Settings shown in the Configurações screen, with the body class that turns each animation off.
const SETTINGS = [
  ["window_animation", "Subir a janela", "no-window-anim"],
  ["icon_appear_animation", "Ícones pulando ao abrir", "no-appear-anim"],
  ["icon_hover_animation", "Ícones ao passar o mouse", "no-hover-anim"],
  ["tooltip_typing_animation", "Texto digitando", "no-typing-anim"],
];

const $ = (id) => document.getElementById(id);
const card = $("card");
const state = { view: "main", op: null, paths: [], parent: "main", category: null, group: null, poll: null };
const DEFAULT_ICON_SIZE = 88;
let api = null;
let catalog = [];
let operations = {};
let typeTimer = null;
let iconSizeTimer = null;
let iconSizeBounds = { min: 48, max: 96, default: DEFAULT_ICON_SIZE };
let signatureFonts = {};
let textFonts = {};
let signState = null;
let watermarkState = null;
let viewerDrag = null;
let compareReturnView = "result";

function setIcon(element, name) {
  element.textContent = String.fromCodePoint(parseInt(ICONS[name], 16));
}

function fit() {
  requestAnimationFrame(() => {
    if (api) api.fit(card.offsetWidth, card.offsetHeight);
  });
}

function showView(view) {
  if (view !== "sign-viewer" && view !== "compare-viewer") {
    card.classList.remove("viewer-mode");
  }
  for (const name of ["main", "category", "history", "settings", "form", "sign-viewer", "compare-viewer", "progress", "result"]) {
    $(`view-${name}`).classList.toggle("hidden", name !== view);
  }
  state.view = view;
  $(`view-${view}`).scrollTop = 0;
  clearHint();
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

function operationDepth() {
  if (state.parent !== "category" || !state.category) return 1;
  return state.category.groups.length > 1 ? 3 : 2;
}

function tile(label, icon, color, index, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "tile pop";
  button.style.setProperty("--c", COLORS[color] || COLORS.multi);
  button.style.setProperty("--i", index);
  button.setAttribute("aria-label", label);
  setIcon(button, icon);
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
  catalog.forEach((category, index) => {
    grid.append(tile(category.label, category.icon, category.color, index, () => openCategory(category)));
  });
  setHeader("EasyFiles", "multi", { gear: true, history: true });
  showView("main");
  fit();
}

function openCategory(category) {
  // A category with one group skips the group screen.
  if (category.groups.length === 1) {
    openGroup(category, category.groups[0]);
    return;
  }
  const grid = $("cat-grid");
  grid.innerHTML = "";
  category.groups.forEach((group, index) => {
    grid.append(tile(group.label, group.icon, category.color, index, () => openGroup(category, group)));
  });
  state.category = category;
  state.group = null;
  setHeader(category.label, category.color, { back: true, depth: 1 });
  showView("category");
  fit();
}

function openGroup(category, group) {
  // A group with a single operation goes straight to its file picker.
  if (group.operations.length === 1) {
    beginOperation(group.operations[0], "main", null, null);
    return;
  }
  const grid = $("cat-grid");
  grid.innerHTML = "";
  group.operations.forEach((op, index) => {
    grid.append(tile(op.label, op.icon, op.color, index, () => beginOperation(op, "category", category, group)));
  });
  state.category = category;
  state.group = group;
  setHeader(category.groups.length > 1 ? group.label : category.label, category.color, {
    back: true, depth: category.groups.length > 1 ? 2 : 1,
  });
  showView("category");
  fit();
}

function returnTo() {
  if (state.parent === "category" && state.category && state.group) {
    openGroup(state.category, state.group);
  } else {
    renderMain();
  }
}

function goBack() {
  if (state.view === "sign-viewer") {
    exitSignViewer();
  } else if (state.view === "compare-viewer") {
    exitCompareViewer();
  } else if (state.view === "form" || state.view === "result") {
    returnTo();
  } else if (state.view === "category" && state.group && state.category.groups.length > 1) {
    openCategory(state.category);
  } else if (state.view === "category" || state.view === "settings" || state.view === "history") {
    renderMain();
  }
}

// ----- operations: file picker, form, progress and result -----

async function beginOperation(op, parent, category, group) {
  state.op = op;
  state.parent = parent;
  state.category = category;
  state.group = group;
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

  let helpBox = null;
  if (field.help) {
    const helpButton = document.createElement("button");
    helpButton.type = "button";
    helpButton.className = "help-btn";
    helpButton.setAttribute("aria-label", "Como preencher");
    setIcon(helpButton, "circle-question");
    helpButton.addEventListener("click", () => {
      helpBox.classList.toggle("open");
      fit();
    });
    labelRow.append(helpButton);
    helpBox = document.createElement("div");
    helpBox.className = "help-box";
    helpBox.textContent = field.help;
    wrapper.append(helpBox);
  }

  let control;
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
    if (field.kind === "pages") control.placeholder = "1, 2-3, 6";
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
  signState.placements = [];
  signState.activeId = null;
  signState.nextId = 1;

  card.classList.add("viewer-mode");
  await api.fit_viewer();
  setHeader("Assinar PDF", state.op.color, { back: true, depth: operationDepth() });
  showView("sign-viewer");
  $("viewer-error").textContent = "";
  await loadViewerPage(1);
}

function exitSignViewer() {
  viewerDrag = null;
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

  const pageData = await api.pdf_page_image(state.paths[0], clamped);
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
  const stage = $("viewer-stage");
  const availW = Math.max(100, stage.clientWidth - 16);
  const availH = Math.max(100, stage.clientHeight - 16);
  const scale = Math.min(availW / meta.width, availH / meta.height);
  const pageEl = $("viewer-page");
  pageEl.style.width = `${Math.floor(meta.width * scale)}px`;
  pageEl.style.height = `${Math.floor(meta.height * scale)}px`;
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

function pageNormalizedPoint(event) {
  const rect = $("viewer-page").getBoundingClientRect();
  return {
    x: Math.max(0, Math.min(1, (event.clientX - rect.left) / Math.max(1, rect.width))),
    y: Math.max(0, Math.min(1, (event.clientY - rect.top) / Math.max(1, rect.height))),
  };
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

async function openCompareViewer(targetPath = null, returnView = "result", title = null, color = null) {
  const html = targetPath ? await api.read_result_html(targetPath) : await api.read_result_html();
  compareReturnView = returnView;
  $("compare-frame").srcdoc = styledCompareHtml(html);
  card.classList.add("viewer-mode");
  await api.fit_viewer();
  const label = title || (state.op ? state.op.label : "Comparar PDFs");
  const accent = color || (state.op ? state.op.color : "multi");
  setHeader(label, accent, { back: true, depth: returnView === "history" ? 2 : operationDepth() });
  showView("compare-viewer");
}

function exitCompareViewer() {
  card.classList.remove("viewer-mode");
  if (compareReturnView === "history") {
    openHistory();
    return;
  }
  setHeader(state.op.label, state.op.color, { back: true, depth: operationDepth() });
  showView("result");
  fit();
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
          if (item.op_id === "compare") {
            await openCompareViewer(item.path, "history", item.op_label, item.color);
          } else {
            await api.open_history_item(item.path);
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

async function runOperation(values) {
  const started = await api.start(state.op.id, state.paths, values);
  if (!started) {
    $("error").textContent = "Já existe um processo em andamento.";
    return;
  }
  setHeader(state.op.label, state.op.color, { depth: operationDepth() });
  $("progress-text").textContent = "Processando…";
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
    if (job.state === "running") return;
    clearInterval(state.poll);
    const wait = Math.max(0, 800 - (Date.now() - started));
    setTimeout(() => showResult(job), wait);
  }, 150);
}

function showResult(job) {
  const icon = $("result-icon");
  const text = $("result-text");
  const canOpen = job.state === "done" && Boolean(job.path);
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

function applyIconSize(size, { resize = true } = {}) {
  const parsed = Number.isFinite(Number(size)) ? Math.round(Number(size)) : iconSizeBounds.default;
  const clamped = Math.max(iconSizeBounds.min, Math.min(iconSizeBounds.max, parsed));
  const { width, height, rowGap, colGap } = cardDimensions(clamped);
  card.style.setProperty("--tile-size", `${clamped}px`);
  card.style.setProperty("--grid-row-gap", `${rowGap}px`);
  card.style.setProperty("--grid-col-gap", `${colGap}px`);
  card.classList.toggle("large-icons", clamped > iconSizeBounds.max);
  $("icon-size-value").textContent = `${clamped} px`;
  $("icon-size-slider").value = String(clamped);
  if (resize) {
    card.style.setProperty("--card-width", `${width}px`);
    card.style.setProperty("--card-height", `${height}px`);
    card.classList.toggle("compact", width < 220);
  }
  return clamped;
}

function applySettings(data) {
  if (data.icon_size_bounds) iconSizeBounds = data.icon_size_bounds;
  const slider = $("icon-size-slider");
  slider.min = String(iconSizeBounds.min);
  slider.max = String(iconSizeBounds.max);
  $("icon-size-min").textContent = `${iconSizeBounds.min} px`;
  $("icon-size-max").textContent = `${iconSizeBounds.max} px`;
  for (const [key, , bodyClass] of SETTINGS) {
    document.body.classList.toggle(bodyClass, !Boolean(data.settings[key]));
  }
  applyIconSize(data.settings.icon_size);
}

function setIconSizePanelOpen(open) {
  $("icon-size-toggle").setAttribute("aria-expanded", String(open));
  $("icon-size-panel").classList.toggle("open", open);
  $("icon-size-panel").setAttribute("aria-hidden", String(!open));
  if (open) {
    setTimeout(() => {
      $("icon-size-panel").scrollIntoView({ block: "nearest", behavior: "smooth" });
    }, 180);
  }
}

async function openSettings() {
  const data = await api.get_settings();
  applySettings(data);
  setIconSizePanelOpen(false);
  const list = $("setting-list");
  list.innerHTML = "";
  for (const [key, label, bodyClass] of SETTINGS) {
    const on = Boolean(data.settings[key]);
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
    input.addEventListener("change", async () => {
      paint(input.checked);
      document.body.classList.toggle(bodyClass, !input.checked);
      await api.set_setting(key, input.checked);
    });

    right.append(state_text, switchLabel);
    row.append(name, right);
    list.append(row);
  }
  $("folder-path").textContent = data.download_dir;
  setHeader("Configurações", "multi", { back: true, depth: 1 });
  showView("settings");
  fit();
}

async function pickFolder() {
  const folder = await api.pick_download_dir();
  if (folder) {
    $("folder-path").textContent = folder;
    fit();
  }
}

// ----- entry points -----

// Called by the tray menu (through WebApi.show): opens the operation, or the main screen when no operation is given.
window.openFrom = async (opId) => {
  await booted;
  card.classList.remove("rise");
  void card.offsetWidth; // restart the slide-up animation
  card.classList.add("rise");
  if (opId && operations[opId]) {
    beginOperation(operations[opId], "main", null, null);
  } else {
    renderMain();
  }
};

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
  for (const category of catalog) {
    for (const group of category.groups) {
      for (const op of group.operations) operations[op.id] = op;
    }
  }
  setIcon($("back"), "arrow-left");
  setIcon($("history-btn"), "clock-rotate-left");
  setIcon($("gear"), "gear");
  setIcon($("icon-size-chevron"), "chevron-down");
  setIcon($("pick-folder"), "folder-open");
  setIcon($("minimize"), "minus");
  setIcon($("viewer-prev"), "chevron-left");
  setIcon($("viewer-next"), "chevron-right");
  $("back").addEventListener("click", goBack);
  $("history-btn").addEventListener("click", openHistory);
  $("history-btn").addEventListener("mouseenter", () => typeHint("Histórico"));
  $("history-btn").addEventListener("mouseleave", clearHint);
  $("gear").addEventListener("click", openSettings);
  $("gear").addEventListener("mouseenter", () => typeHint("Configurações"));
  $("gear").addEventListener("mouseleave", clearHint);
  $("icon-size-toggle").addEventListener("click", () => {
    const isOpen = $("icon-size-toggle").getAttribute("aria-expanded") === "true";
    setIconSizePanelOpen(!isOpen);
  });
  $("icon-size-slider").addEventListener("input", (event) => {
    const size = applyIconSize(event.target.value, { resize: false });
    clearTimeout(iconSizeTimer);
    iconSizeTimer = setTimeout(() => api.set_setting("icon_size", size), 150);
  });
  $("icon-size-slider").addEventListener("change", async (event) => {
    clearTimeout(iconSizeTimer);
    const size = applyIconSize(event.target.value, { resize: true });
    fit();
    await api.set_setting("icon_size", size);
  });
  $("minimize").addEventListener("click", () => api.hide_window());
  $("cancel").addEventListener("click", returnTo);
  $("back-result").addEventListener("click", returnTo);
  $("close-result").addEventListener("click", () => api.hide_window());
  $("open-result").addEventListener("click", async () => {
    $("open-error").textContent = "";
    try {
      if (state.op && state.op.id === "compare") {
        await openCompareViewer();
      } else {
        await api.open_result();
      }
    } catch (error) {
      $("open-error").textContent = `Não foi possível abrir o resultado: ${error.message || error}`;
    }
  });
  $("compare-back").addEventListener("click", exitCompareViewer);
  $("compare-close").addEventListener("click", () => {
    card.classList.remove("viewer-mode");
    api.hide_window();
  });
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
  $("viewer-close").addEventListener("click", () => {
    card.classList.remove("viewer-mode");
    api.hide_window();
  });
  $("viewer-apply").addEventListener("click", () => {
    if (!signState || !signState.placements.length) {
      $("viewer-error").textContent = "Clique no PDF para posicionar ao menos uma assinatura.";
      return;
    }
    card.classList.remove("viewer-mode");
    runOperation(buildSignValues());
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
    viewerDrag = null;
  });

  window.addEventListener("resize", () => {
    if (state.view === "sign-viewer") {
      layoutViewerPage();
      renderViewerOverlays();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      api.hide_window();
    } else if (state.view === "sign-viewer" && signState) {
      if ((event.key === "Delete" || event.key === "Backspace") && signState.activeId !== null) {
        removeSignature(signState.activeId);
      } else if (event.key === "ArrowLeft" && signState.page > 1) {
        loadViewerPage(signState.page - 1);
      } else if (event.key === "ArrowRight" && signState.page < signState.pageCount) {
        loadViewerPage(signState.page + 1);
      }
    }
  });
  applySettings(await api.get_settings());
  renderMain();
});
