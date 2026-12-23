// Progressive enhancer for custom Select dropdowns and Vietnamese Date Pickers
// Mirrors the clean popover aesthetic of exam-bank-system without external libraries.

const CHEVRON_SVG = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline></svg>`;
const CHECK_SVG = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>`;
const CAL_SVG = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`;

const WEEKDAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
const MONTHS = [
  "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6",
  "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12",
];

let openPopover = null;

function closeOpenPopover() {
  if (openPopover) {
    openPopover.classList.remove("open");
    openPopover.closest(".cs-wrap, .cd-wrap")?.classList.remove("open");
    openPopover = null;
  }
}

document.addEventListener("click", (e) => {
  if (!e.target.closest(".cs-wrap, .cd-wrap")) closeOpenPopover();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeOpenPopover();
});

function enhanceSelect(select) {
  if (select.dataset.customized || select.multiple || select.size > 1) return;
  select.dataset.customized = "1";

  const wrap = document.createElement("div");
  wrap.className = "cs-wrap";
  select.parentNode.insertBefore(wrap, select);
  wrap.appendChild(select);
  select.classList.add("cs-native");

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "cs-trigger";
  trigger.setAttribute("aria-haspopup", "listbox");
  // Inherit accessible label from native select / associated label
  const assocLabel = select.id ? document.querySelector(`label[for="${CSS.escape(select.id)}"]`) : select.closest("label");
  if (select.getAttribute("aria-label")) {
    trigger.setAttribute("aria-label", select.getAttribute("aria-label"));
  } else if (assocLabel) {
    const clone = assocLabel.cloneNode(true);
    clone.querySelectorAll("select, input, textarea, button, .cs-wrap, .cd-wrap").forEach((el) => el.remove());
    const text = clone.textContent.trim();
    if (text) trigger.setAttribute("aria-label", text);
  }
  select.tabIndex = -1;
  select.setAttribute("aria-hidden", "true");
  const labelSpan = document.createElement("span");
  labelSpan.className = "cs-value";
  const iconSpan = document.createElement("span");
  iconSpan.className = "cs-icon";
  iconSpan.innerHTML = CHEVRON_SVG;
  trigger.append(labelSpan, iconSpan);

  const popover = document.createElement("div");
  popover.className = "cs-popover";
  popover.setAttribute("role", "listbox");

  wrap.append(trigger, popover);

  function syncLabel() {
    const opt = select.options[select.selectedIndex];
    labelSpan.textContent = opt ? opt.textContent : "Chọn một mục";
    labelSpan.classList.toggle("is-placeholder", !opt || opt.value === "");
    trigger.disabled = select.disabled;
  }

  function renderOptions() {
    popover.replaceChildren();
    Array.from(select.options).forEach((opt, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cs-option";
      btn.setAttribute("role", "option");
      const isSelected = idx === select.selectedIndex;
      if (isSelected) btn.classList.add("is-selected");
      btn.disabled = opt.disabled;

      const text = document.createElement("span");
      text.textContent = opt.textContent;
      btn.appendChild(text);

      if (isSelected) {
        const check = document.createElement("span");
        check.className = "cs-check";
        check.innerHTML = CHECK_SVG;
        btn.appendChild(check);
      }

      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (select.selectedIndex !== idx) {
          select.selectedIndex = idx;
          select.dispatchEvent(new Event("input", { bubbles: true }));
          select.dispatchEvent(new Event("change", { bubbles: true }));
        }
        syncLabel();
        closeOpenPopover();
      });
      popover.appendChild(btn);
    });
  }

  trigger.addEventListener("click", (e) => {
    e.stopPropagation();
    const wasOpen = popover.classList.contains("open");
    closeOpenPopover();
    if (!wasOpen && !select.disabled) {
      renderOptions();
      popover.classList.add("open");
      wrap.classList.add("open");
      openPopover = popover;
    }
  });

  select.addEventListener("change", syncLabel);
  if (select.form) {
    select.form.addEventListener("reset", () => queueMicrotask(syncLabel));
  }
  const optObserver = new MutationObserver(syncLabel);
  optObserver.observe(select, { childList: true, attributes: true, subtree: true });
  syncLabel();
}

function formatDisplayDate(iso) {
  if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return "";
  const [y, m, d] = iso.split("-");
  return `${d}/${m}/${y}`;
}

function toIsoDate(year, monthIdx, day) {
  const m = String(monthIdx + 1).padStart(2, "0");
  const d = String(day).padStart(2, "0");
  return `${year}-${m}-${d}`;
}

function enhanceDateInput(input) {
  if (input.dataset.customized) return;
  input.dataset.customized = "1";

  const wrap = document.createElement("div");
  wrap.className = "cd-wrap";
  input.parentNode.insertBefore(wrap, input);
  wrap.appendChild(input);
  input.classList.add("cd-native");

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "cd-trigger";
  const assocLabel = input.id ? document.querySelector(`label[for="${CSS.escape(input.id)}"]`) : input.closest("label");
  if (input.getAttribute("aria-label")) {
    trigger.setAttribute("aria-label", input.getAttribute("aria-label"));
  } else if (assocLabel) {
    const clone = assocLabel.cloneNode(true);
    clone.querySelectorAll("select, input, textarea, button, .cs-wrap, .cd-wrap").forEach((el) => el.remove());
    const text = clone.textContent.trim();
    if (text) trigger.setAttribute("aria-label", text);
  }
  input.tabIndex = -1;
  input.setAttribute("aria-hidden", "true");
  const valSpan = document.createElement("span");
  valSpan.className = "cd-value";
  const iconSpan = document.createElement("span");
  iconSpan.className = "cd-icon";
  iconSpan.innerHTML = CAL_SVG;
  trigger.append(valSpan, iconSpan);

  const popover = document.createElement("div");
  popover.className = "cd-popover";
  wrap.append(trigger, popover);

  let viewDate = input.value && /^\d{4}-\d{2}-\d{2}$/.test(input.value)
    ? new Date(`${input.value}T00:00:00`)
    : new Date();

  function syncLabel() {
    const formatted = formatDisplayDate(input.value);
    valSpan.textContent = formatted || "dd/mm/yyyy";
    valSpan.classList.toggle("is-placeholder", !formatted);
    trigger.disabled = input.disabled;
  }

  function setValue(iso) {
    input.value = iso;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    syncLabel();
    closeOpenPopover();
  }

  function renderCalendar() {
    popover.replaceChildren();
    const year = viewDate.getFullYear();
    const month = viewDate.getMonth();

    const head = document.createElement("div");
    head.className = "cd-head";
    const prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "cd-nav-btn";
    prevBtn.textContent = "‹";
    prevBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      viewDate = new Date(year, month - 1, 1);
      renderCalendar();
    });

    const title = document.createElement("span");
    title.className = "cd-month-label";
    title.textContent = `${MONTHS[month]} ${year}`;

    const nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "cd-nav-btn";
    nextBtn.textContent = "›";
    nextBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      viewDate = new Date(year, month + 1, 1);
      renderCalendar();
    });

    head.append(prevBtn, title, nextBtn);

    const grid = document.createElement("div");
    grid.className = "cd-grid";
    for (const wd of WEEKDAYS) {
      const cell = document.createElement("span");
      cell.className = "cd-weekday";
      cell.textContent = wd;
      grid.appendChild(cell);
    }

    const firstDay = new Date(year, month, 1).getDay();
    const startOffset = (firstDay + 6) % 7; // Monday first
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const todayIso = toIsoDate(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());

    for (let i = 0; i < startOffset; i++) {
      grid.appendChild(document.createElement("span"));
    }

    for (let d = 1; d <= daysInMonth; d++) {
      const iso = toIsoDate(year, month, d);
      const dayBtn = document.createElement("button");
      dayBtn.type = "button";
      dayBtn.className = "cd-day";
      dayBtn.textContent = String(d);
      if (iso === todayIso) dayBtn.classList.add("is-today");
      if (iso === input.value) dayBtn.classList.add("is-selected");
      dayBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        setValue(iso);
      });
      grid.appendChild(dayBtn);
    }

    const footer = document.createElement("div");
    footer.className = "cd-footer";
    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.className = "cd-action";
    clearBtn.textContent = "Xóa";
    clearBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      setValue("");
    });

    const todayBtn = document.createElement("button");
    todayBtn.type = "button";
    todayBtn.className = "cd-action is-primary";
    todayBtn.textContent = "Hôm nay";
    todayBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      setValue(todayIso);
    });

    footer.append(clearBtn, todayBtn);
    popover.append(head, grid, footer);
  }

  trigger.addEventListener("click", (e) => {
    e.stopPropagation();
    const wasOpen = popover.classList.contains("open");
    closeOpenPopover();
    if (!wasOpen && !input.disabled) {
      if (input.value && /^\d{4}-\d{2}-\d{2}$/.test(input.value)) {
        viewDate = new Date(`${input.value}T00:00:00`);
      }
      renderCalendar();
      popover.classList.add("open");
      wrap.classList.add("open");
      openPopover = popover;
    }
  });

  input.addEventListener("change", syncLabel);
  if (input.form) {
    input.form.addEventListener("reset", () => queueMicrotask(syncLabel));
  }
  syncLabel();
}

function scanAndEnhance(root = document) {
  root.querySelectorAll?.("select").forEach(enhanceSelect);
  root.querySelectorAll?.('input[type="date"]').forEach(enhanceDateInput);
}

export function initCustomControls() {
  scanAndEnhance(document);
  const observer = new MutationObserver((mutations) => {
    for (const m of mutations) {
      for (const node of m.addedNodes) {
        if (node.nodeType === 1) {
          if (node.matches("select")) enhanceSelect(node);
          else if (node.matches('input[type="date"]')) enhanceDateInput(node);
          scanAndEnhance(node);
        }
      }
    }
  });
  observer.observe(document.body, { childList: true, subtree: true });
}
