import { allPages, element, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor, showError } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const types = [["STUDENT", "Sinh viên"], ["ROOM", "Phòng"], ["APPLICATION", "Đơn"],
  ["CONTRACT", "Hợp đồng"], ["INVOICE", "Hóa đơn"]];
const paths = { STUDENT: "/students", ROOM: "/rooms", APPLICATION: "/applications", CONTRACT: "/contracts", INVOICE: "/invoices" };

function description(type, item) {
  if (type === "STUDENT") return `${item.student_code} – ${item.full_name}`;
  if (type === "ROOM") return `Phòng ${item.code} (${item.floor_id})`;
  if (type === "CONTRACT") return `${item.room.zone} / ${item.room.floor} / ${item.room.code} · ${enumLabel(item.status)}`;
  if (type === "APPLICATION") return `${enumLabel(item.status)} · ${item.student_id}`;
  return `${enumLabel(item.type)} · ${enumLabel(item.status)} · ${item.amount}`;
}

function safeSnapshot(snapshot) {
  return JSON.stringify(snapshot, (key, value) => {
    if (key.toLowerCase() === "cccd" && typeof value === "string") {
      return `${"*".repeat(Math.max(0, value.length - 4))}${value.slice(-4)}`;
    }
    return value;
  }, 2);
}

export async function renderHistory(container, context) {
  const { section, loading } = startPage(container, "Lịch sử phiên bản");
  loading.remove();
  const form = makeForm([
    { name: "entity_type", label: "Loại dữ liệu", choices: types },
    { name: "entity_id", label: "ID bản ghi" }
  ], "Xem lịch sử", async (values) => {
    await loadVersions(values.entity_type, values.entity_id.trim());
  }, context, "history-search");
  const dataList = element("datalist");
  dataList.id = `records-${crypto.randomUUID()}`;
  form.elements.entity_id.setAttribute("list", dataList.id);
  const suggestionsState = element("p");
  suggestionsState.setAttribute("role", "status");
  const suggestionsError = element("p", undefined, "error");
  suggestionsError.setAttribute("role", "alert");
  section.append(form, dataList, suggestionsState, suggestionsError);
  const results = element("div");
  section.append(results);
  let latestRequest = 0;
  const updateSuggestions = async () => {
    const token = ++latestRequest;
    const type = form.elements.entity_type.value;
    suggestionsState.textContent = "Đang tải danh sách bản ghi...";
    suggestionsError.textContent = "";
    try {
      const items = await allPages(context.api, paths[type]);
      if (token !== latestRequest) return;
      dataList.replaceChildren();
      for (const item of items) {
        const option = element("option");
        option.value = item.id;
        option.label = description(type, item);
        dataList.append(option);
      }
      suggestionsState.textContent = items.length ? "Chọn bản ghi hoặc nhập ID." : "Không có bản ghi hiện tại; vẫn có thể nhập ID.";
    } catch (error) {
      if (token !== latestRequest) return;
      suggestionsState.textContent = "";
      showError(suggestionsError, error, context);
    }
  };
  form.elements.entity_type.addEventListener("change", updateSuggestions);
  await updateSuggestions();

  async function loadVersions(type, id, message = "") {
    if (!id) throw new Error("Vui lòng nhập ID bản ghi.");
    const status = element("p", "Đang tải lịch sử...");
    status.setAttribute("role", "status");
    results.replaceChildren(status);
    const path = `/history/${encodeURIComponent(type)}/${encodeURIComponent(id)}`;
    let response;
    try {
      response = await context.api.request(`${path}/versions`);
    } catch (error) {
      status.remove();
      throw error;
    }
    const { items } = response;
    results.replaceChildren();
    if (message) {
      const notice = element("p", message);
      notice.setAttribute("role", "status");
      results.append(notice);
    }
    results.append(element("p", `${enumLabel(type)} · ID: ${id}`));
    if (!items.length) {
      results.append(element("p", "Chưa có phiên bản."));
      return;
    }
    const currentVersion = Math.max(...items.map((item) => item.version_no));
    for (const entry of items) {
      const card = element("article", undefined, "record");
      card.dataset.version = String(entry.version_no);
      card.append(element("h2", `Phiên bản ${entry.version_no}`),
        element("p", `${entry.created_at || ""} · ${entry.reason || ""}`));
      const details = element("details");
      details.append(element("summary", "Xem dữ liệu phiên bản"), element("pre", safeSnapshot(entry.snapshot_json)));
      card.append(details);
      card.append(actionButton("Khôi phục phiên bản này", async () => {
        const reason = reasonFor(context, "Lý do khôi phục phiên bản:");
        if (!reason || !context.confirm(`Khôi phục phiên bản ${entry.version_no} thành phiên bản mới?`)) return;
        const restored = await context.api.request(`${path}/restore`, {
          method: "POST", body: { version_no: entry.version_no, expected_version: currentVersion, reason }
        });
        await loadVersions(type, id, `Phiên bản mới: ${restored.version_id}`);
      }, context));
      results.append(card);
    }
  }
}

export async function renderAudit(container, context, filters = {}) {
  const { section, loading } = startPage(container, "Nhật ký kiểm toán");
  if (context.auth.user.role !== "ADMIN") {
    loading.remove();
    section.append(element("p", "Bạn không có quyền truy cập trang này."));
    return;
  }
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));
  const events = await allPages(context.api, `/audit-events?${query}`);
  loading.remove();
  section.append(makeForm([
    { name: "entity_type", label: "Loại dữ liệu", value: filters.entity_type, required: false },
    { name: "record_id", label: "ID bản ghi", value: filters.record_id, required: false },
    { name: "actor_id", label: "ID người thực hiện", value: filters.actor_id, required: false },
    { name: "action", label: "Hành động", value: filters.action, required: false }
  ], "Lọc", async (values) => {
    const next = element("div");
    await renderAudit(next, context, values);
    container.replaceChildren(...next.childNodes);
  }, context));
  if (!events.length) section.append(element("p", "Không có sự kiện kiểm toán."));
  for (const event of events) {
    const card = element("article", undefined, "record");
    card.append(element("h2", `${enumLabel(event.action)} · ${enumLabel(event.entity_type)}`),
      element("p", `${event.occurred_at || ""} · Bản ghi: ${event.record_id} · Người thực hiện: ${event.actor_id || "Hệ thống"}`),
      element("p", `Phiên bản: ${event.previous_version ?? "—"} → ${event.new_version ?? "—"} · Lý do: ${event.reason || "—"}`));
    if (event.change_details) {
      const details = element("details");
      details.append(element("summary", "Chi tiết"), element("pre", safeSnapshot(event.change_details)));
      card.append(details);
    }
    section.append(card);
  }
}
