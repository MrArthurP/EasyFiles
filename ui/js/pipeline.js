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

