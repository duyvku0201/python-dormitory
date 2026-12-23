import { element, failureMessage, feedback, formatDate, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

export async function renderIncidents(container, context) {
  const isStaff = ["ADMIN", "MANAGER"].includes(context.auth.user?.role);
  const { section, loading } = startPage(container, isStaff ? "Quản lý sự cố" : "Sự cố kỹ thuật");
  const { items } = await context.api.request("/incidents");
  loading.remove();

  if (!isStaff) {
    const createCard = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    head.append(element("h2", "Gửi báo cáo sự cố mới", "record-title"));
    createCard.append(head);

    const form = element("form");
    const descLabel = element("label", "Mô tả chi tiết sự cố");
    descLabel.style.gridColumn = "1 / -1";
    const desc = element("textarea");
    desc.name = "description";
    desc.required = true;
    desc.placeholder = "Mô tả vị trí (số phòng/tầng) và tình trạng sự cố cần sửa chữa...";
    descLabel.append(desc);

    const submit = element("button", "Gửi báo cáo", "button");
    submit.type = "submit";
    const fb = feedback();
    form.append(descLabel, submit, fb.status, fb.error);
    createCard.append(form);
    section.append(createCard);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      fb.status.textContent = "";
      fb.error.textContent = "";
      submit.disabled = true;
      try {
        await context.api.request("/incidents", {
          method: "POST",
          body: { description: desc.value.trim() },
        });
        fb.status.className = "success";
        fb.status.textContent = "Đã gửi báo cáo sự cố.";
        form.reset();
      } catch (err) {
        fb.error.textContent = failureMessage(err);
      } finally {
        submit.disabled = false;
      }
    });
  }

  section.append(element("h2", "Danh sách sự cố"));
  if (!items?.length) {
    section.append(element("p", "Chưa có sự cố nào được ghi nhận."));
    return;
  }

  for (const incident of items) {
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", `Sự cố #${incident.id}`, "record-title mono"),
      element("div", `Phòng: ${incident.room_id || "—"} · Ngày tạo: ${formatDate(incident.created_at)}`, "record-sub")
    );
    head.append(left, statusBadge(incident.status, enumLabel(incident.status)));

    const body = element("div", undefined, "record-body");
    body.append(element("p", incident.description || "Không có mô tả."));

    const actions = element("div", undefined, "record-actions");
    const fb = feedback();

    if (isStaff && incident.status !== "CLOSED") {
      const nextStatus = incident.status === "SUBMITTED" ? "RECEIVED" : incident.status === "RECEIVED" ? "IN_PROGRESS" : "RESOLVED";
      const nextLabel = nextStatus === "RECEIVED" ? "Tiếp nhận" : nextStatus === "IN_PROGRESS" ? "Đang xử lý" : "Đánh dấu đã sửa";
      const transBtn = element("button", nextLabel, "button");
      transBtn.type = "button";
      transBtn.addEventListener("click", async () => {
        try {
          await context.api.request(`/incidents/${encodeURIComponent(incident.id)}/transition`, {
            method: "POST",
            body: { to_status: nextStatus, note: nextLabel },
          });
          fb.status.className = "success";
          fb.status.textContent = `Đã chuyển trạng thái sang ${enumLabel(nextStatus)}.`;
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(transBtn);
    }

    if (incident.status !== "CLOSED") {
      const closeBtn = element("button", "Đóng sự cố", "button button-secondary");
      closeBtn.type = "button";
      closeBtn.addEventListener("click", async () => {
        if (!context.confirm("Xác nhận đóng sự cố này?")) return;
        try {
          await context.api.request(`/incidents/${encodeURIComponent(incident.id)}/close`, {
            method: "POST",
            body: { note: "Đã hoàn tất" },
          });
          fb.status.className = "success";
          fb.status.textContent = "Đã đóng sự cố.";
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(closeBtn);
    }

    card.append(head, body);
    if (actions.childNodes.length) {
      actions.append(fb.status, fb.error);
      card.append(actions);
    }
    section.append(card);
  }
}
