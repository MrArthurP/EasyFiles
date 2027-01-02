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
    if (resizeState.compact && resizeState.moved) {
      mainCustomSize = {
        width: Math.max(192, Math.round(window.innerWidth)),
        height: Math.max(220, Math.round(window.innerHeight)),
      };
    }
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
    const edge = handle.dataset.edge || "";
    handle.addEventListener("pointerdown", async (event) => {
      if (event.button !== 0 || !api?.start_window_resize) return;
      event.preventDefault();
      event.stopPropagation();
      const compact = !card.classList.contains("viewer-mode");
      const state = {
        handle,
        compact,
        moved: false,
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
      await api.start_window_resize(edge, compact);
      if (resizeState === state) state.ready = true;
    });

    if (edge.length === 2) {
      handle.addEventListener("dblclick", async (event) => {
        event.preventDefault();
        event.stopPropagation();
        stopResize();
        if (!api) return;
        if (card.classList.contains("viewer-mode")) {
          if (api.reset_viewer_size) await api.reset_viewer_size();
          return;
        }
        mainUserResized = false;
        mainCustomSize = null;
        card.classList.remove("user-resized");
        const baseWidth = parseFloat(card.style.getPropertyValue("--card-width")) || cardDimensions(iconSizeBounds.default).width;
        card.classList.toggle("compact", baseWidth < 220);
        fit();
      });
    }
  }

  window.addEventListener("pointermove", (event) => {
    if (!resizeState || !resizeState.ready) return;
    latestDx = event.screenX - resizeState.startX;
    latestDy = event.screenY - resizeState.startY;
    if (!resizeState.moved && (Math.abs(latestDx) > 1 || Math.abs(latestDy) > 1)) {
      resizeState.moved = true;
      if (resizeState.compact) {
        mainUserResized = true;
        card.classList.add("user-resized");
        card.classList.remove("compact");
      }
    }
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
  bindSettingsAccordions();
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
