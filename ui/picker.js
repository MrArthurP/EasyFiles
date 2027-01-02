/* EasyFiles standalone file picker window (keeps the main corner window visible). */

const COLORS = {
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
  indigo: "#818CF8",
  teal: "#2DD4BF",
  violet: "#A78BFA",
  gold: "#E2C08D",
  lime: "#A3D977",
  fuchsia: "#E879F9",
  pink: "#EC4899",
  silver: "#CBD5E1",
};

const ICONS = {
  "arrow-left": "f060",
  "arrow-up": "f062",
  "book-open": "f518",
  "code": "f121",
  "desktop": "f390",
  "download": "f019",
  "envelope": "f0e0",
  "file": "f15b",
  "file-code": "f1c9",
  "file-excel": "f1c3",
  "file-image": "f1c5",
  "file-lines": "f15c",
  "file-pdf": "f1c1",
  "file-powerpoint": "f1c4",
  "file-word": "f1c2",
  "filter": "f0b0",
  "folder": "f07b",
  "hard-drive": "f0a0",
  "hashtag": "f292",
  "house": "f015",
  "images": "f302",
  "minus": "f068",
  "table": "f0ce",
};

const PICKER_COL_DEFAULTS = {
  type: { visible: true, width: 58 },
  size: { visible: true, width: 78 },
  created: { visible: true, width: 118 },
};

const $ = (id) => document.getElementById(id);
const card = $("card");

let api = null;
let pickerState = null;
let pickerCols = {
  type: { ...PICKER_COL_DEFAULTS.type },
  size: { ...PICKER_COL_DEFAULTS.size },
  created: { ...PICKER_COL_DEFAULTS.created },
};

function setIcon(el, name) {
  if (!el) return;
  const code = ICONS[name] || ICONS.file;
  el.textContent = String.fromCodePoint(parseInt(code, 16));
}

function fileExtLower(fullPath) {
  const base = String(fullPath || "").split(/[\\/]/).pop() || "";
  const dot = base.lastIndexOf(".");
  return dot > 0 ? base.slice(dot).toLowerCase() : "";
}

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

function splitName(fullPath) {
  const s = String(fullPath || "");
  const sep = Math.max(s.lastIndexOf("\\"), s.lastIndexOf("/"));
  return sep < 0 ? s : s.slice(sep + 1);
}

function partitionDroppedPaths(paths, allowedExts) {
  if (!Array.isArray(allowedExts)) return { accepted: [...paths], rejected: [] };
  const allowed = new Set(
    allowedExts
      .map((e) => {
        const s = String(e || "").trim().toLowerCase();
        return s.startsWith(".") ? s : `.${s}`;
      })
      .filter(Boolean),
  );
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

function applyTheme(themeId) {
  const valid = new Set(["dark", "light", "cyber", "ocean", "forest", "sunset"]);
  const normalized = valid.has(themeId) ? themeId : "dark";
  if (normalized === "dark") {
    document.documentElement.removeAttribute("data-theme");
  } else {
    document.documentElement.setAttribute("data-theme", normalized);
  }
}

window.applyTheme = applyTheme;

function injectViewerTextScale(html, options = {}) {
  const scale = getComputedStyle(document.documentElement).getPropertyValue("--text-scale").trim() || "1";
  const thumb = getComputedStyle(document.documentElement).getPropertyValue("--scrollbar-thumb").trim() || "#3F4452";
  const thumbHover = getComputedStyle(document.documentElement).getPropertyValue("--scrollbar-thumb-hover").trim() || "#52586A";
  const whiteBg = Boolean(options.whiteBg);
  const scrollbarCss =
    `*{scrollbar-width:thin;scrollbar-color:${thumb} transparent;}` +
    "::-webkit-scrollbar{width:7px;height:7px;}" +
    "::-webkit-scrollbar-track{background:transparent;}" +
    `::-webkit-scrollbar-thumb{background:${thumb};border-radius:999px;}` +
    `::-webkit-scrollbar-thumb:hover{background:${thumbHover};}` +
    "::-webkit-scrollbar-corner{background:transparent;}";
  const responsiveCss = whiteBg
    ? "html,body{max-width:100%;overflow-wrap:anywhere;}img,svg,table{max-width:100%;height:auto;}"
    : "html,body{padding:6px !important;margin:0 !important;max-width:100% !important;box-sizing:border-box !important;}" +
      ".code-canvas,.md-canvas,.word-canvas{align-items:stretch !important;justify-content:flex-start !important;width:100% !important;}" +
      ".code-sheet,.code-banner,.md-page,.word-page,.eml-card{width:100% !important;max-width:100% !important;min-width:0 !important;min-height:0 !important;box-sizing:border-box !important;box-shadow:none !important;}" +
      ".code-sheet{padding:8px 0 !important;font-size:calc(11px * " + scale + ") !important;line-height:1.45 !important;}" +
      ".code-banner{padding:5px 8px !important;font-size:calc(10.5px * " + scale + ") !important;}" +
      ".code-row{padding:0 8px 0 0 !important;}" +
      ".line-no{width:30px !important;padding-right:6px !important;font-size:calc(10px * " + scale + ") !important;}" +
      ".line-code{white-space:pre-wrap !important;overflow-wrap:anywhere !important;word-break:break-word !important;}" +
      ".md-page,.word-page{padding:12px 14px !important;}" +
      ".csv-wrap,.xlsx-wrap{min-width:0 !important;width:100% !important;align-items:stretch !important;}" +
      ".csv-card,.xlsx-card{min-width:0 !important;width:100% !important;max-width:100% !important;overflow-x:auto !important;box-shadow:none !important;}" +
      ".csv-banner,.xlsx-banner{padding:5px 8px !important;font-size:calc(10.5px * " + scale + ") !important;}" +
      ".csv-card table,.xlsx-card table{width:max-content !important;min-width:100% !important;font-size:calc(10.5px * " + scale + ") !important;}" +
      ".csv-card th,.csv-card td,.xlsx-card th,.xlsx-card td{white-space:nowrap !important;overflow-wrap:normal !important;word-break:normal !important;padding:4px 6px !important;}" +
      ".csv-card th.row-num,.xlsx-card .row-hdr,.xlsx-card .corner{width:24px !important;min-width:24px !important;padding:4px !important;}" +
      ".eml-card > .eml-head,.eml-body{padding:10px 12px !important;}" +
      ".eml-card > .eml-head > .eml-subject{font-size:calc(14px * " + scale + ") !important;}";
  const css = `<style>${scrollbarCss}html,body{font-size:calc(12.5px * ${scale});}${responsiveCss}</style>`;
  if (typeof html !== "string") return "";
  if (/<\/head>/i.test(html)) return html.replace(/<\/head>/i, `${css}</head>`);
  return css + html;
}

function applyColumnLayout() {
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

function closeColMenu() {
  const menu = $("picker-col-menu");
  if (menu) menu.classList.add("hidden");
}

function openColMenu(x, y) {
  const menu = $("picker-col-menu");
  if (!menu) return;
  applyColumnLayout();
  menu.classList.remove("hidden");
  const maxX = Math.max(8, window.innerWidth - 168);
  const maxY = Math.max(8, window.innerHeight - 160);
  menu.style.left = `${Math.min(Math.max(8, x), maxX)}px`;
  menu.style.top = `${Math.min(Math.max(8, y), maxY)}px`;
}

function renderSelectedTray() {
  if (!pickerState) return;
  const sel = pickerState.selected;
  const bar = $("picker-selected-bar");
  const chips = $("picker-selected-chips");
  chips.replaceChildren();
  bar.classList.toggle("hidden", !sel.length);
  for (let i = 0; i < sel.length; i++) {
    const fullPath = sel[i];
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "picker-selected-chip";
    chip.title = fullPath;
    const label = document.createElement("span");
    label.textContent = splitName(fullPath);
    const x = document.createElement("span");
    x.textContent = "×";
    chip.append(label, x);
    chip.addEventListener("click", () => {
      pickerState.selected.splice(i, 1);
      pickerState.selectedSet.delete(fullPath);
      renderSelectedTray();
      renderRows();
      syncPreviewToggleBtn();
    });
    chips.append(chip);
  }
  const count = sel.length;
  const isSingle = Boolean(pickerState.singleSelect);
  const confirmBtn = $("picker-confirm");
  confirmBtn.disabled = count === 0;
  confirmBtn.textContent = (!isSingle && count > 0) ? `Selecionar (${count})` : "Selecionar";
  const summary = $("picker-summary");
  if (count === 0) {
    summary.textContent = isSingle
      ? "Clique em 1 arquivo para selecionar"
      : "Clique para selecionar ou arraste para a janela do processo";
  } else if (count === 1) {
    summary.textContent = "1 arquivo selecionado";
  } else {
    summary.textContent = `${count} arquivos selecionados`;
  }
}

function renderBreadcrumbs(crumbs) {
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
      loadDir(crumb.path, true);
    });
    box.append(btn);
  });
  box.scrollLeft = box.scrollWidth;
}

function renderPlaces() {
  if (!pickerState) return;
  const box = $("picker-places");
  box.replaceChildren();
  const curNorm = (pickerState.current || "").replace(/[\\/]+$/, "").toLowerCase();
  for (const place of pickerState.places) {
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
    btn.addEventListener("click", () => loadDir(place.path, true));
    box.append(btn);
  }
}

function renderTypesPopover() {
  if (!pickerState) return;
  const grid = $("picker-types-grid");
  grid.replaceChildren();
  const activeIds = pickerState.activeTypeIds;
  const types = pickerState.fileTypes || [];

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
      pickerState.usingDefaultFilter = false;
      renderTypesPopover();
      loadDir(pickerState.current, false);
    });

    const icon = document.createElement("span");
    icon.className = "fa";
    icon.style.color = t.color;
    setIcon(icon, t.icon);

    label.append(cb, icon);
    grid.append(label);
  }

  const badge = $("picker-types-badge");
  if (pickerState.usingDefaultFilter) badge.textContent = "";
  else if (activeIds.size === types.length) badge.textContent = "Todos";
  else badge.textContent = String(activeIds.size);
}

function activeCustomExts() {
  if (!pickerState) return null;
  if (pickerState.usingDefaultFilter) {
    return pickerState.initialCustomExts ? [...pickerState.initialCustomExts] : null;
  }
  const exts = [];
  for (const t of pickerState.fileTypes || []) {
    if (pickerState.activeTypeIds.has(t.id)) {
      for (const e of t.exts) exts.push(e);
    }
  }
  return exts;
}

function toggleFileSelection(filePath, nextChecked) {
  if (!pickerState || !filePath) return;
  if (nextChecked) {
    if (pickerState.singleSelect) {
      pickerState.selected = [filePath];
      pickerState.selectedSet = new Set([filePath]);
    } else if (!pickerState.selectedSet.has(filePath)) {
      pickerState.selectedSet.add(filePath);
      pickerState.selected.push(filePath);
    }
  } else {
    pickerState.selectedSet.delete(filePath);
    pickerState.selected = pickerState.selected.filter((p) => p !== filePath);
  }
  renderSelectedTray();
  renderRows();
  syncPreviewToggleBtn();
}

function syncSortHeaders() {
  if (!pickerState) return;
  for (const btn of document.querySelectorAll(".picker-sort-btn")) {
    const active = btn.dataset.sort === pickerState.sortKey;
    btn.classList.toggle("active", active);
    const ind = btn.querySelector(".sort-ind");
    if (ind) ind.textContent = active ? (pickerState.sortDir === "asc" ? "▲" : "▼") : "";
  }
}

function closePreview() {
  if (pickerState) {
    pickerState.previewPath = "";
    pickerState.previewToken += 1;
  }
  $("picker-body")?.classList.remove("preview-open");
  for (const row of document.querySelectorAll("#picker-list .picker-row.previewing")) {
    row.classList.remove("previewing");
  }
}

function syncPreviewToggleBtn() {
  if (!pickerState || !pickerState.previewPath) return;
  const btn = $("picker-preview-toggle");
  const isChecked = pickerState.selectedSet.has(pickerState.previewPath);
  btn.textContent = isChecked ? "Desmarcar" : "Marcar";
  btn.className = isChecked ? "btn ghost btn-sm" : "btn primary btn-sm";
}

async function openPreview(file) {
  if (!pickerState || !file) return;
  pickerState.previewPath = file.path;
  const token = ++pickerState.previewToken;

  $("picker-body").classList.add("preview-open");
  const vis = pickerFileVisual(file.ext);
  setIcon($("picker-preview-icon"), vis.icon);
  $("picker-preview-icon").style.color = vis.color;
  $("picker-preview-title").textContent = file.name;
  $("picker-preview-title").title = file.path;
  $("picker-preview-meta").textContent = `${file.size || "—"} • ${file.created || ""}`;
  $("picker-preview-meta").title = file.path;
  syncPreviewToggleBtn();

  for (const row of document.querySelectorAll("#picker-list .picker-row")) {
    row.classList.toggle("previewing", row.dataset.path === file.path);
  }

  const body = $("picker-preview-body");
  body.innerHTML = '<div class="picker-preview-msg">Carregando pré-visualização…</div>';
  try {
    const res = await api.preview_file(file.path);
    if (!pickerState || pickerState.previewToken !== token) return;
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
      frame.srcdoc = injectViewerTextScale(res.html, { whiteBg: Boolean(res.white_bg) });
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
    if (!pickerState || pickerState.previewToken !== token) return;
    body.replaceChildren();
    const msg = document.createElement("div");
    msg.className = "picker-preview-msg";
    msg.textContent = err.message || String(err);
    body.append(msg);
  }
}

function sortedFiles(files) {
  const key = pickerState?.sortKey || "name";
  const dir = pickerState?.sortDir === "desc" ? -1 : 1;
  return [...files].sort((a, b) => {
    let cmp = 0;
    if (key === "size") cmp = (a.size_bytes || 0) - (b.size_bytes || 0);
    else if (key === "created") cmp = (a.created_ts || 0) - (b.created_ts || 0);
    else if (key === "type") {
      cmp = String(a.ext || "").localeCompare(String(b.ext || ""), undefined, { sensitivity: "base" });
    }
    if (cmp === 0) {
      cmp = String(a.name || "").localeCompare(String(b.name || ""), undefined, { sensitivity: "base" });
    }
    return cmp * dir;
  });
}

function renderRows() {
  if (!pickerState) return;
  const list = $("picker-list");
  list.replaceChildren();
  const q = ($("picker-search").value || "").trim().toLowerCase();
  const folderDir = pickerState.sortKey === "name" && pickerState.sortDir === "desc" ? -1 : 1;
  const folders = (pickerState.listing?.folders || [])
    .filter((f) => !q || f.name.toLowerCase().includes(q))
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }) * folderDir);
  const rawFiles = (pickerState.listing?.files || []).filter(
    (f) => !q || f.name.toLowerCase().includes(q),
  );
  const files = sortedFiles(rawFiles);
  syncSortHeaders();

  const checkAll = $("picker-check-all");
  const isSingle = Boolean(pickerState.singleSelect);
  if (checkAll.parentElement) {
    checkAll.parentElement.style.visibility = isSingle ? "hidden" : "";
  }
  const visibleSelected = files.filter((f) => pickerState.selectedSet.has(f.path)).length;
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
    row.addEventListener("click", () => loadDir(folder.path, true));
    list.append(row);
  }

  for (const file of files) {
    const isChecked = pickerState.selectedSet.has(file.path);
    const isPreviewing = pickerState.previewPath === file.path;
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

    checkWrap.addEventListener("click", (e) => e.stopPropagation());
    cb.addEventListener("click", (e) => e.stopPropagation());
    cb.addEventListener("change", () => toggleFileSelection(file.path, cb.checked));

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
        !pickerState.singleSelect
        && pickerState.selectedSet.has(file.path)
        && pickerState.selected.length > 1
      )
        ? [...pickerState.selected]
        : [file.path];
      e.dataTransfer.setData("text/plain", `easyfiles-paths:${JSON.stringify(pathsToDrag)}`);
      e.dataTransfer.effectAllowed = "copy";

      // Clean compact drag preview chip instead of the full wide table row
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
      if (pathsToDrag.length > 1) {
        const gBadge = document.createElement("span");
        gBadge.className = "picker-drag-ghost-count";
        gBadge.textContent = String(pathsToDrag.length);
        ghost.append(gBadge);
      }
      document.body.append(ghost);
      e.dataTransfer.setDragImage?.(ghost, 20, 18);
      setTimeout(() => ghost.remove(), 0);

      row.classList.add("dragging");
      api.set_drag_paths?.(pathsToDrag);
    });
    row.addEventListener("dragend", () => {
      row.classList.remove("dragging");
      setTimeout(() => api.set_drag_paths?.([]), 250);
    });
    row.addEventListener("click", () => {
      const nextChecked = pickerState.singleSelect
        ? true
        : !pickerState.selectedSet.has(file.path);
      pickerState.previewPath = file.path;
      toggleFileSelection(file.path, nextChecked);
      openPreview(file);
    });
    list.append(row);
  }
}

async function loadDir(targetPath, pushHistory = false) {
  if (!pickerState) return;
  const errEl = $("picker-error");
  errEl.classList.add("hidden");
  errEl.textContent = "";
  try {
    const customExts = activeCustomExts();
    const data = await api.list_dir(
      targetPath || "",
      pickerState.opId,
      false,
      customExts,
    );
    if (pushHistory && pickerState.current && pickerState.current !== data.current) {
      pickerState.history.push(pickerState.current);
    }
    pickerState.current = data.current;
    pickerState.parent = data.parent || "";
    pickerState.listing = data;
    if (pickerState.usingDefaultFilter && !pickerState.initialCustomExts && Array.isArray(data.allowed_exts)) {
      const allowed = new Set(data.allowed_exts.map((e) => e.toLowerCase()));
      pickerState.defaultTypeIds = new Set(
        (pickerState.fileTypes || [])
          .filter((t) => t.exts.some((e) => allowed.has(e.toLowerCase())))
          .map((t) => t.id),
      );
      if (!pickerState.defaultTypeIds.size) {
        pickerState.defaultTypeIds = new Set((pickerState.fileTypes || []).map((t) => t.id));
      }
      pickerState.activeTypeIds = new Set(pickerState.defaultTypeIds);
      renderTypesPopover();
    }
    $("picker-back").disabled = pickerState.history.length === 0;
    $("picker-up").disabled = !pickerState.parent;
    $("picker-path-input").value = data.current;
    $("picker-path-input").classList.add("hidden");
    $("picker-breadcrumbs").classList.remove("hidden");
    renderBreadcrumbs(data.breadcrumbs);
    renderPlaces();
    renderRows();
    $("picker-list").scrollTop = 0;
  } catch (err) {
    errEl.textContent = err.message || String(err);
    errEl.classList.remove("hidden");
  }
}

async function applyInit(cfg) {
  if (!cfg) return;
  const textSize = Number(cfg.text_size) || 13;
  document.documentElement.style.setProperty("--text-size", `${textSize}px`);
  document.documentElement.style.setProperty("--text-scale", String(textSize / 13));
  applyTheme(cfg.theme);
  document.body.classList.toggle("no-window-anim", cfg.window_animation === false);

  const colorKey = cfg.color || "multi";
  card.dataset.color = colorKey;
  card.style.setProperty("--accent", COLORS[colorKey] || COLORS.multi);
  $("title").textContent = cfg.title || "Selecionar arquivos";

  const isSingle = Boolean(cfg.single_select);
  const deduped = [];
  const seen = new Set();
  for (const p of cfg.initial_paths || []) {
    if (p && !seen.has(p)) {
      deduped.push(p);
      seen.add(p);
      if (isSingle) break;
    }
  }
  const normalizedCustomExts = Array.isArray(cfg.custom_exts)
    ? cfg.custom_exts.map((e) => String(e).toLowerCase()).filter(Boolean)
    : null;
  const fileTypes = cfg.file_types || [];
  let initialTypeIds = new Set(fileTypes.map((t) => t.id));
  if (normalizedCustomExts && normalizedCustomExts.length) {
    const allowed = new Set(normalizedCustomExts);
    const matched = fileTypes
      .filter((t) => t.exts.some((e) => allowed.has(e.toLowerCase())))
      .map((t) => t.id);
    if (matched.length) initialTypeIds = new Set(matched);
  }

  pickerState = {
    requestId: cfg.request_id,
    opId: cfg.op_id || "",
    places: cfg.places || [],
    fileTypes,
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
  };

  $("picker-types-popover").classList.add("hidden");
  $("picker-types-btn").classList.remove("open");
  $("picker-types-btn").setAttribute("aria-expanded", "false");
  $("picker-search").value = "";
  closePreview();
  closeColMenu();
  applyColumnLayout();
  renderTypesPopover();
  renderSelectedTray();

  let startDir = String(cfg.initial_dir || "").trim();
  if (!startDir && deduped.length) {
    const sep = Math.max(deduped[0].lastIndexOf("\\"), deduped[0].lastIndexOf("/"));
    if (sep > 0) startDir = deduped[0].slice(0, sep);
  }
  await loadDir(startDir, false);
  if (cfg.auto_preview && deduped.length === 1) {
    const targetPath = deduped[0];
    const match = (pickerState?.listing?.files || []).find((f) => f.path === targetPath);
    openPreview(match || {
      path: targetPath,
      name: splitName(targetPath),
      ext: fileExtLower(targetPath),
      size: "",
      created: "",
    });
  }
}

window.resetPicker = (cfg) => {
  applyInit(cfg);
};

window.syncPickerSelection = (paths) => {
  if (!pickerState) return;
  const clean = Array.isArray(paths) ? paths : [];
  pickerState.selected = pickerState.singleSelect ? clean.slice(0, 1) : [...clean];
  pickerState.selectedSet = new Set(pickerState.selected);
  renderSelectedTray();
  renderRows();
  syncPreviewToggleBtn();
};

window.onExternalFilesDropped = (payload) => {
  $("drop-overlay")?.classList.add("hidden");
  if (!pickerState) return;
  const paths = Array.isArray(payload?.paths) ? payload.paths : [];
  const droppedCount = Number(payload?.droppedCount ?? paths.length);
  const errEl = $("picker-error");
  if (!paths.length) {
    errEl.textContent = droppedCount > 0
      ? "Apenas arquivos podem ser soltos aqui."
      : "Não foi possível ler o arquivo arrastado.";
    errEl.classList.remove("hidden");
    return;
  }
  const opAllowed = Array.isArray(pickerState.listing?.allowed_exts) && pickerState.listing.allowed_exts.length
    ? pickerState.listing.allowed_exts
    : null;
  const allowedExts = pickerState.initialCustomExts ? pickerState.initialCustomExts : opAllowed;
  const { accepted, rejected } = partitionDroppedPaths(paths, allowedExts);
  if (!accepted.length) {
    const suffix = allowedExts?.length ? ` Permitido: ${formatExtList(allowedExts)}` : "";
    errEl.textContent = `Arquivo incompatível.${suffix}`;
    errEl.classList.remove("hidden");
    return;
  }
  if (pickerState.singleSelect) {
    pickerState.selected = [accepted[0]];
    pickerState.selectedSet = new Set([accepted[0]]);
  } else {
    for (const p of accepted) {
      if (!pickerState.selectedSet.has(p)) {
        pickerState.selectedSet.add(p);
        pickerState.selected.push(p);
      }
    }
  }
  if (rejected.length) {
    const names = rejected.map((p) => splitName(p)).slice(0, 3).join(", ");
    errEl.textContent = `Ignorado(s) por tipo incompatível: ${names}`;
    errEl.classList.remove("hidden");
  } else {
    errEl.textContent = "";
    errEl.classList.add("hidden");
  }
  renderSelectedTray();
  renderRows();
  syncPreviewToggleBtn();
  openPreview({
    path: accepted[0],
    name: splitName(accepted[0]),
    ext: fileExtLower(accepted[0]),
    size: "",
    created: "",
  });
};

function bindWindowDrag() {
  const bar = document.querySelector(".topbar");
  if (!bar) return;
  let dragging = null;
  bar.addEventListener("pointerdown", async (event) => {
    if (event.button !== 0 || event.target.closest("button, input, a")) return;
    event.preventDefault();
    const startX = event.screenX;
    const startY = event.screenY;
    const origin = await api.start_window_drag();
    if (!origin) return;
    dragging = { startX, startY };
    bar.classList.add("dragging");
    const onMove = (moveEvent) => {
      if (!dragging) return;
      api.drag_window(moveEvent.screenX - dragging.startX, moveEvent.screenY - dragging.startY);
    };
    const onUp = () => {
      dragging = null;
      bar.classList.remove("dragging");
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
  });
}

function bindExternalDropOverlay() {
  let depth = 0;
  const overlay = $("drop-overlay");
  setIcon($("drop-overlay-icon"), "download");
  const isFiles = (e) => Boolean(e?.dataTransfer?.types && Array.from(e.dataTransfer.types).includes("Files"));
  const hide = () => { depth = 0; overlay?.classList.add("hidden"); };
  document.addEventListener("dragenter", (e) => {
    if (!isFiles(e)) return;
    e.preventDefault();
    depth += 1;
    overlay?.classList.remove("hidden");
  });
  document.addEventListener("dragover", (e) => {
    if (!isFiles(e)) return;
    e.preventDefault();
    overlay?.classList.remove("hidden");
  });
  document.addEventListener("dragleave", (e) => {
    if (depth <= 0) return;
    depth -= 1;
    if (depth === 0 || !e.relatedTarget) hide();
  });
  document.addEventListener("drop", (e) => {
    hide();
    if (isFiles(e)) e.preventDefault();
  });
  window.addEventListener("blur", hide);
}

window.addEventListener("pywebviewready", async () => {
  api = window.pywebview.api;
  setIcon($("minimize-icon"), "minus");
  setIcon($("picker-back"), "arrow-left");
  setIcon($("picker-up"), "arrow-up");
  setIcon($("picker-types-icon"), "filter");

  bindWindowDrag();
  bindExternalDropOverlay();

  $("minimize").addEventListener("click", () => api.cancel());
  $("picker-cancel").addEventListener("click", () => api.cancel());
  $("picker-confirm").addEventListener("click", () => {
    if (!pickerState || !pickerState.selected.length) return;
    const chosen = pickerState.singleSelect
      ? pickerState.selected.slice(0, 1)
      : [...pickerState.selected];
    api.confirm(chosen);
  });

  $("picker-back").addEventListener("click", () => {
    if (!pickerState || !pickerState.history.length) return;
    loadDir(pickerState.history.pop(), false);
  });
  $("picker-up").addEventListener("click", () => {
    if (!pickerState || !pickerState.parent) return;
    loadDir(pickerState.parent, true);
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
      loadDir($("picker-path-input").value.trim(), true);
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
  $("picker-search").addEventListener("input", renderRows);
  $("picker-types-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    const pop = $("picker-types-popover");
    const nextOpen = pop.classList.contains("hidden");
    pop.classList.toggle("hidden", !nextOpen);
    $("picker-types-btn").classList.toggle("open", nextOpen);
    $("picker-types-btn").setAttribute("aria-expanded", String(nextOpen));
  });
  $("picker-types-all").addEventListener("click", () => {
    if (!pickerState) return;
    pickerState.usingDefaultFilter = false;
    pickerState.activeTypeIds = new Set((pickerState.fileTypes || []).map((t) => t.id));
    renderTypesPopover();
    loadDir(pickerState.current, false);
  });
  $("picker-types-default").addEventListener("click", () => {
    if (!pickerState) return;
    pickerState.usingDefaultFilter = true;
    pickerState.activeTypeIds = new Set(pickerState.defaultTypeIds);
    renderTypesPopover();
    loadDir(pickerState.current, false);
  });
  document.addEventListener("mousedown", (e) => {
    const pop = $("picker-types-popover");
    if (pop && !pop.classList.contains("hidden") && !e.target.closest(".picker-types-wrap")) {
      pop.classList.add("hidden");
      $("picker-types-btn").classList.remove("open");
      $("picker-types-btn").setAttribute("aria-expanded", "false");
    }
    const menu = $("picker-col-menu");
    if (menu && !menu.classList.contains("hidden") && !e.target.closest("#picker-col-menu")) {
      closeColMenu();
    }
  });
  for (const sortBtn of document.querySelectorAll(".picker-sort-btn")) {
    sortBtn.addEventListener("click", () => {
      if (!pickerState) return;
      const key = sortBtn.dataset.sort;
      if (pickerState.sortKey === key) pickerState.sortDir = pickerState.sortDir === "asc" ? "desc" : "asc";
      else {
        pickerState.sortKey = key;
        pickerState.sortDir = (key === "size" || key === "created") ? "desc" : "asc";
      }
      renderRows();
    });
  }
  $("picker-preview-close").addEventListener("click", closePreview);
  $("picker-preview-toggle").addEventListener("click", () => {
    if (!pickerState || !pickerState.previewPath) return;
    const p = pickerState.previewPath;
    toggleFileSelection(p, !pickerState.selectedSet.has(p));
  });
  const splitter = $("picker-preview-splitter");
  splitter.addEventListener("pointerdown", (event) => {
    const body = $("picker-body");
    if (!body.classList.contains("preview-open")) return;
    event.preventDefault();
    const startX = event.clientX;
    const startW = $("picker-preview").getBoundingClientRect().width;
    body.classList.add("resizing");
    splitter.classList.add("dragging");
    splitter.setPointerCapture?.(event.pointerId);
    const onMove = (moveEvent) => {
      const next = Math.max(180, Math.min(Math.max(240, body.getBoundingClientRect().width - 340), startW + (startX - moveEvent.clientX)));
      body.style.setProperty("--picker-preview-width", `${Math.round(next)}px`);
    };
    const onUp = () => {
      body.classList.remove("resizing");
      splitter.classList.remove("dragging");
      splitter.removeEventListener("pointermove", onMove);
      splitter.removeEventListener("pointerup", onUp);
      splitter.removeEventListener("pointercancel", onUp);
    };
    splitter.addEventListener("pointermove", onMove);
    splitter.addEventListener("pointerup", onUp);
    splitter.addEventListener("pointercancel", onUp);
  });
  $("picker-list-head").addEventListener("contextmenu", (event) => {
    event.preventDefault();
    openColMenu(event.clientX, event.clientY);
  });
  for (const cb of document.querySelectorAll("#picker-col-menu [data-col-toggle]")) {
    cb.addEventListener("change", () => {
      const key = cb.dataset.colToggle;
      if (!pickerCols[key]) return;
      pickerCols[key].visible = cb.checked;
      applyColumnLayout();
    });
  }
  $("picker-col-reset").addEventListener("click", () => {
    pickerCols = {
      type: { ...PICKER_COL_DEFAULTS.type },
      size: { ...PICKER_COL_DEFAULTS.size },
      created: { ...PICKER_COL_DEFAULTS.created },
    };
    applyColumnLayout();
    closeColMenu();
  });
  $("picker-check-all").addEventListener("change", (e) => {
    if (!pickerState || pickerState.singleSelect) return;
    const q = ($("picker-search").value || "").trim().toLowerCase();
    const visibleFiles = (pickerState.listing?.files || []).filter(
      (f) => !q || f.name.toLowerCase().includes(q),
    );
    if (e.target.checked) {
      for (const f of visibleFiles) {
        if (!pickerState.selectedSet.has(f.path)) {
          pickerState.selectedSet.add(f.path);
          pickerState.selected.push(f.path);
        }
      }
    } else {
      const rmSet = new Set(visibleFiles.map((f) => f.path));
      pickerState.selected = pickerState.selected.filter((p) => !rmSet.has(p));
      for (const p of rmSet) pickerState.selectedSet.delete(p);
    }
    renderSelectedTray();
    renderRows();
    syncPreviewToggleBtn();
  });
  $("picker-selected-clear").addEventListener("click", () => {
    if (!pickerState) return;
    pickerState.selected = [];
    pickerState.selectedSet.clear();
    renderSelectedTray();
    renderRows();
    syncPreviewToggleBtn();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const colMenu = $("picker-col-menu");
    if (colMenu && !colMenu.classList.contains("hidden")) {
      closeColMenu();
      return;
    }
    const typesPop = $("picker-types-popover");
    if (typesPop && !typesPop.classList.contains("hidden")) {
      typesPop.classList.add("hidden");
      $("picker-types-btn").classList.remove("open");
      $("picker-types-btn").setAttribute("aria-expanded", "false");
      return;
    }
    api.cancel();
  });

  const bindPickerResize = () => {
    const handles = document.querySelectorAll(".win-resize[data-edge]");
    if (!handles.length) return;
    let resizeState = null;
    let rafPending = false;
    let latestDx = 0;
    let latestDy = 0;
    const stopResize = () => {
      if (!resizeState) return;
      if (resizeState.handle?.hasPointerCapture?.(resizeState.pointerId)) {
        try { resizeState.handle.releasePointerCapture(resizeState.pointerId); } catch (_) {}
      }
      resizeState = null;
      rafPending = false;
      document.body.classList.remove("win-resizing");
    };
    for (const handle of handles) {
      const edge = handle.dataset.edge || "";
      handle.addEventListener("pointerdown", async (event) => {
        if (event.button !== 0 || !api?.start_window_resize) return;
        event.preventDefault();
        event.stopPropagation();
        const st = {
          handle,
          pointerId: event.pointerId,
          startX: event.screenX,
          startY: event.screenY,
          ready: false,
        };
        resizeState = st;
        document.body.classList.add("win-resizing");
        if (handle.setPointerCapture) {
          try { handle.setPointerCapture(event.pointerId); } catch (_) {}
        }
        await api.start_window_resize(edge);
        if (resizeState === st) st.ready = true;
      });
      if (edge.length === 2) {
        handle.addEventListener("dblclick", async (event) => {
          event.preventDefault();
          event.stopPropagation();
          stopResize();
          if (api?.reset_window_size) await api.reset_window_size();
        });
      }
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
  };
  bindPickerResize();

  window.addEventListener("wheel", (event) => {
    if (event.ctrlKey) event.preventDefault();
  }, { passive: false });

  const cfg = await api.get_init();
  await applyInit(cfg);
});
