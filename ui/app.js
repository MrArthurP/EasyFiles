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
  "circle-check": "f058",
  "circle-question": "f059",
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

function setIcon(element, name) {
  element.textContent = String.fromCodePoint(parseInt(ICONS[name], 16));
}

function fit() {
  requestAnimationFrame(() => {
    if (api) api.fit(card.offsetWidth, card.offsetHeight);
  });
}

function showView(view) {
  for (const name of ["main", "category", "settings", "form", "progress", "result"]) {
    $(`view-${name}`).classList.toggle("hidden", name !== view);
  }
  state.view = view;
  $(`view-${view}`).scrollTop = 0;
  clearHint();
}

function setHeader(title, color, { back = false, gear = false, depth = 0 } = {}) {
  $("title").textContent = title;
  card.dataset.color = color;
  card.style.setProperty("--accent", COLORS[color] || COLORS.multi);
  $("back").disabled = !back;
  $("gear").disabled = !gear;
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
  setHeader("EasyFiles", "multi", { gear: true });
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
  if (state.view === "form") {
    returnTo();
  } else if (state.view === "category" && state.group && state.category.groups.length > 1) {
    openCategory(state.category);
  } else if (state.view === "category" || state.view === "settings") {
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

  const info = document.createElement("p");
  info.className = "files";
  info.textContent = paths.length === 1
    ? paths[0].split(/[\\/]/).pop()
    : `${paths.length} arquivos selecionados`;
  box.append(info);

  for (const field of fields) {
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
    box.append(wrapper);
  }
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
  setHeader(state.op.label, state.op.color, { depth: operationDepth() });
  showView("result");
  fit();
}

// ----- settings -----

function applyIconSize(size) {
  const parsed = Number.isFinite(Number(size)) ? Math.round(Number(size)) : iconSizeBounds.default;
  const clamped = Math.max(iconSizeBounds.min, Math.min(iconSizeBounds.max, parsed));
  card.style.setProperty("--tile-size", `${clamped}px`);
  card.classList.toggle("large-icons", clamped > DEFAULT_ICON_SIZE);
  $("icon-size-value").textContent = `${clamped} px`;
  $("icon-size-slider").value = String(clamped);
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
  for (const category of catalog) {
    for (const group of category.groups) {
      for (const op of group.operations) operations[op.id] = op;
    }
  }
  setIcon($("back"), "arrow-left");
  setIcon($("gear"), "gear");
  setIcon($("icon-size-chevron"), "chevron-down");
  setIcon($("pick-folder"), "folder-open");
  setIcon($("minimize"), "minus");
  $("back").addEventListener("click", goBack);
  $("gear").addEventListener("click", openSettings);
  $("icon-size-toggle").addEventListener("click", () => {
    const isOpen = $("icon-size-toggle").getAttribute("aria-expanded") === "true";
    setIconSizePanelOpen(!isOpen);
  });
  $("icon-size-slider").addEventListener("input", (event) => {
    const size = applyIconSize(event.target.value);
    clearTimeout(iconSizeTimer);
    iconSizeTimer = setTimeout(() => api.set_setting("icon_size", size), 150);
  });
  $("icon-size-slider").addEventListener("change", async (event) => {
    clearTimeout(iconSizeTimer);
    const size = applyIconSize(event.target.value);
    await api.set_setting("icon_size", size);
  });
  $("minimize").addEventListener("click", () => api.hide_window());
  $("cancel").addEventListener("click", returnTo);
  $("close-result").addEventListener("click", () => api.hide_window());
  $("open-result").addEventListener("click", async () => {
    $("open-error").textContent = "";
    try {
      await api.open_result();
    } catch (error) {
      $("open-error").textContent = `Não foi possível abrir o resultado: ${error.message || error}`;
    }
  });
  $("pick-folder").addEventListener("click", pickFolder);
  $("form").addEventListener("submit", (event) => {
    event.preventDefault();
    const values = {};
    for (const control of event.target.querySelectorAll("[data-key]")) {
      values[control.dataset.key] = control.value;
    }
    runOperation(values);
  });
  window.addEventListener("blur", () => api.on_blur());
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") api.hide_window();
  });
  applySettings(await api.get_settings());
  renderMain();
});
