import { element, startPage } from "./student-ui.js";
import { actionButton, makeForm } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderAnnouncements(container, context) {
  const { section, loading } = startPage(container, "Thông báo");
  const { items } = await context.api.request("/announcements");
  loading.remove();
  const student = context.auth.user.role === "STUDENT";
  const refresh = () => renderAnnouncements(container, context);
  if (!student) section.append(makeForm([
    { name: "title", label: "Tiêu đề" }, { name: "body", label: "Nội dung", type: "textarea" }
  ], "Tạo bản nháp", async (values) => {
    await context.api.request("/announcements", { method: "POST", body: { title: values.title.trim(), body: values.body.trim() } });
    await refresh();
  }, context, "create-announcement"));
  if (!items.length) section.append(element("p", "Không có thông báo."));
  for (const notice of items) {
    const card = element("article", undefined, "record");
    card.append(element("h2", notice.title), element("p", notice.body), element("p", `Trạng thái: ${enumLabel(notice.status)}`));
    if (student && !notice.is_read) {
      card.append(actionButton("Đánh dấu đã đọc", async () => {
        await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/read`, { method: "POST", body: {} });
        await refresh();
      }, context));
    } else if (!student && notice.status === "DRAFT") {
      card.append(actionButton("Công bố", async () => {
        if (!context.confirm("Công bố thông báo cho sinh viên?")) return;
        await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/publish`, { method: "POST", body: {} });
        await refresh();
      }, context));
    }
    if (!student && notice.status !== "ARCHIVED") {
      card.append(actionButton("Lưu trữ", async () => {
        if (!context.confirm("Lưu trữ thông báo này?")) return;
        await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/archive`, { method: "POST", body: {} });
        await refresh();
      }, context));
    }
    section.append(card);
  }
}
