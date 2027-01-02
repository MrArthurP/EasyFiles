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

