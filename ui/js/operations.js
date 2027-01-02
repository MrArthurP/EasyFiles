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

