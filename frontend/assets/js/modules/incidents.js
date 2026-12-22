import { element, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel, errorLabel } from "../localization.js";

const nextStates = {
  SUBMITTED: ["RECEIVED", "Tiếp nhận"], RECEIVED: ["IN_PROGRESS", "Bắt đầu xử lý"],
  IN_PROGRESS: ["RESOLVED", "Đã xử lý"], RESOLVED: ["CLOSED", "Đóng sự cố"]
};

export async function renderIncidents(container, context) {
  const { section, loading } = startPage(container, "Sự cố");
  const { items } = await context.api.request("/incidents");
  loading.remove();
  const student = context.auth.user.role === "STUDENT";
  const refresh = () => renderIncidents(container, context);
  if (student) section.append(makeForm([{ name: "description", label: "Mô tả sự cố", type: "textarea" }],
    "Gửi sự cố", async (values) => {
      await context.api.request("/incidents", { method: "POST", body: { description: values.description.trim() } });
      await refresh();
    }, context, "create-incident"));
  if (!items.length) section.append(element("p", "Không có sự cố."));
  for (const incident of items) {
    const card = element("article", undefined, "record");
    card.append(element("h2", `Sự cố ${incident.id}`), element("p", incident.description), element("p", `Trạng thái: ${enumLabel(incident.status)}`));
    const details = element("details");
    details.append(element("summary", "Lịch sử xử lý"));
    let loaded = false;
    details.addEventListener("toggle", async () => {
      if (!details.open || loaded) return;
      loaded = true;
      const state = element("p", "Đang tải...");
      details.append(state);
      try {
        const { events } = await context.api.request(`/incidents/${encodeURIComponent(incident.id)}`);
        state.remove();
        if (!events.length) details.append(element("p", "Chưa có sự kiện."));
        for (const event of events) details.append(element("p", `${event.created_at || ""} · ${enumLabel(event.to_status)} · ${event.note || ""}`));
      } catch (error) {
        state.textContent = errorLabel(error);
        state.setAttribute("role", "alert");
        loaded = false;
      }
    });
    card.append(details);
    if (student && incident.status !== "CLOSED") {
      card.append(actionButton("Đóng sự cố", async () => {
        const note = reasonFor(context, "Ghi chú khi đóng sự cố:");
        if (!note || !context.confirm("Đóng sự cố này?")) return;
        await context.api.request(`/incidents/${encodeURIComponent(incident.id)}/close`, { method: "POST", body: { note } });
        await refresh();
      }, context));
    } else if (!student && nextStates[incident.status]) {
      const [toStatus, label] = nextStates[incident.status];
      card.append(actionButton(label, async () => {
        const note = reasonFor(context, "Ghi chú xử lý:");
        if (!note || !context.confirm(`${label}?`)) return;
        await context.api.request(`/incidents/${encodeURIComponent(incident.id)}/transition`, { method: "POST", body: { to_status: toStatus, note } });
        await refresh();
      }, context));
    }
    section.append(card);
  }
}
