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
