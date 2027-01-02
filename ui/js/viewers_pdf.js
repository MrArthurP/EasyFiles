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

