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

