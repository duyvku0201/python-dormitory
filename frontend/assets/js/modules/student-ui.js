import { errorLabel } from "../localization.js";

export function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function startPage(container, heading) {
  container.replaceChildren();
  const section = element("section", undefined, "panel");
  section.append(element("h1", heading));
  const loading = element("p", "Đang tải...");
  loading.setAttribute("role", "status");
  section.append(loading);
  container.append(section);
  return { section, loading };
}

export async function allPages(api, path) {
  const items = [];
  let page = 1;
  let total;
  do {
    const separator = path.includes("?") ? "&" : "?";
    const result = await api.request(`${path}${separator}page=${page}&page_size=100`);
    if (!Array.isArray(result.items) || !Number.isInteger(result.total)) {
      throw new Error("Dữ liệu danh sách không hợp lệ.");
    }
    if (!result.items.length && items.length < result.total) {
      throw new Error("Không thể tải đầy đủ danh sách.");
    }
    items.push(...result.items);
    total = result.total;
    page += 1;
  } while (items.length < total);
  return items;
}

export async function fetchPage(api, path, page = 1, pageSize = 20) {
  const separator = path.includes("?") ? "&" : "?";
  const result = await api.request(`${path}${separator}page=${page}&page_size=${pageSize}`);
  const items = Array.isArray(result.items) ? result.items : [];
  return {
    items,
    total: Number.isInteger(result.total) ? result.total : items.length,
    page: Number.isInteger(result.page) ? result.page : page,
    pageSize: Number.isInteger(result.page_size) ? result.page_size : pageSize,
  };
}

export function paginationControls({ page, pageSize, total, onPageChange }) {
  const totalPages = Math.max(1, Math.ceil(total / Math.max(1, pageSize)));
  const bar = element("nav", undefined, "pagination-bar");
  bar.setAttribute("aria-label", "Phân trang");

  const prevBtn = element("button", "← Trang trước", "button button-secondary");
  prevBtn.type = "button";
  prevBtn.disabled = page <= 1;
  prevBtn.addEventListener("click", () => {
    if (page > 1) onPageChange(page - 1);
  });

  const info = element("span", `Trang ${page} / ${totalPages} (${total} bản ghi)`, "pagination-info");

  const nextBtn = element("button", "Trang sau →", "button button-secondary");
  nextBtn.type = "button";
  nextBtn.disabled = page >= totalPages;
  nextBtn.addEventListener("click", () => {
    if (page < totalPages) onPageChange(page + 1);
  });

  bar.append(prevBtn, info, nextBtn);
  return bar;
}

export function feedback() {
  const status = element("p");
  status.setAttribute("role", "status");
  const error = element("p", undefined, "error");
  error.setAttribute("role", "alert");
  return { status, error };
}

export function failureMessage(error) {
  return error.status === 409
    ? `${errorLabel(error)} Vui lòng tải lại dữ liệu trước khi thử lại.`
    : errorLabel(error);
}

export function formatVND(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) return String(value ?? "—");
  return `${new Intl.NumberFormat("vi-VN").format(Math.round(num))} ₫`;
}

export function formatDate(value) {
  if (!value) return "—";
  const str = String(value);
  if (/^\d{4}-\d{2}-\d{2}/.test(str)) {
    const [y, m, d] = str.slice(0, 10).split("-");
    return `${d}/${m}/${y}`;
  }
  return str;
}

const BADGE_TONES = {
  ACTIVE: "success",
  APPROVED: "success",
  PAID: "success",
  PUBLISHED: "success",
  RESOLVED: "success",
  AVAILABLE: "success",
  PENDING: "warning",
  PENDING_PAYMENT: "warning",
  UNDER_REVIEW: "info",
  IN_PROGRESS: "info",
  SUBMITTED: "info",
  RECEIVED: "info",
  UPCOMING: "info",
  OVERDUE: "danger",
  REJECTED: "danger",
  TERMINATED: "danger",
  VOID: "danger",
  UNPAID: "warning",
  CANCELLED: "neutral",
  CLOSED: "neutral",
  DRAFT: "neutral",
  ARCHIVED: "neutral",
  FULL: "neutral",
  MAINTENANCE: "warning",
};

export function statusBadge(status, labelText) {
  const tone = BADGE_TONES[String(status || "").toUpperCase()] || "neutral";
  const span = element("span", labelText || String(status || "—"), `status-badge is-${tone}`);
  return span;
}

export function infoGrid(pairs) {
  const dl = element("dl", undefined, "info-grid");
  for (const [label, value] of pairs) {
    const item = element("div", undefined, "info-item");
    item.append(element("dt", label), element("dd", value == null || value === "" ? "—" : String(value)));
    dl.append(item);
  }
  return dl;
}
