import { element, failureMessage, feedback, formatDate, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

export async function renderAnnouncements(container, context) {
  const isStaff = ["ADMIN", "MANAGER"].includes(context.auth.user?.role);
  const { section, loading } = startPage(container, "Thông báo");
  const { items } = await context.api.request("/announcements");
  loading.remove();

  if (isStaff) {
    const createCard = element("details");
    createCard.append(element("summary", "Soạn thông báo mới"));
    const form = element("form");

    const titleLabel = element("label", "Tiêu đề");
    titleLabel.style.gridColumn = "1 / -1";
    const titleInput = element("input");
    titleInput.name = "title";
    titleInput.required = true;
    titleInput.placeholder = "Nhập tiêu đề thông báo...";
    titleLabel.append(titleInput);

    const bodyLabel = element("label", "Nội dung");
    bodyLabel.style.gridColumn = "1 / -1";
    const bodyInput = element("textarea");
    bodyInput.name = "body";
    bodyInput.required = true;
    bodyInput.placeholder = "Nhập nội dung chi tiết...";
    bodyLabel.append(bodyInput);

    const submit = element("button", "Lưu bản nháp", "button");
    submit.type = "submit";
    const fb = feedback();
    form.append(titleLabel, bodyLabel, submit, fb.status, fb.error);
    createCard.append(form);
    section.append(createCard);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      fb.status.textContent = "";
      fb.error.textContent = "";
      submit.disabled = true;
      try {
        await context.api.request("/announcements", {
          method: "POST",
          body: { title: titleInput.value.trim(), body: bodyInput.value.trim() },
        });
        fb.status.className = "success";
        fb.status.textContent = "Đã tạo bản nháp thông báo.";
        form.reset();
      } catch (err) {
        fb.error.textContent = failureMessage(err);
      } finally {
        submit.disabled = false;
      }
    });
  }

  section.append(element("h2", "Danh sách thông báo"));
  if (!items?.length) {
    section.append(element("p", "Hiện chưa có thông báo nào."));
    return;
  }

  for (const notice of items) {
    const details = element("details", undefined, `notice-card${notice.is_read === false && !isStaff ? " is-unread" : ""}`);
    const summary = element("summary");
    const left = element("div");
    left.append(
      element("div", notice.title),
      element("div", notice.published_at ? `Ngày đăng: ${formatDate(notice.published_at)}` : "Bản nháp chưa đăng", "record-sub")
    );
    const right = element("div");
    right.append(statusBadge(notice.status, enumLabel(notice.status)));
    summary.append(left, right);

    const body = element("div", undefined, "notice-body");
    body.append(element("p", notice.body || notice.content || ""));

    const actions = element("div", undefined, "record-actions");
    const fb = feedback();

    if (!isStaff && !notice.is_read) {
      const readBtn = element("button", "Đánh dấu đã đọc", "button button-secondary");
      readBtn.type = "button";
      readBtn.addEventListener("click", async () => {
        try {
          await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/read`, { method: "POST", body: {} });
          details.classList.remove("is-unread");
          fb.status.className = "success";
          fb.status.textContent = "Đã đánh dấu đã đọc.";
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(readBtn);
    }

    if (isStaff && notice.status === "DRAFT") {
      const pubBtn = element("button", "Đăng thông báo", "button");
      pubBtn.type = "button";
      pubBtn.addEventListener("click", async () => {
        try {
          await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/publish`, { method: "POST", body: {} });
          fb.status.className = "success";
          fb.status.textContent = "Đã đăng thông báo.";
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(pubBtn);
    }

    if (isStaff && notice.status === "PUBLISHED") {
      const arcBtn = element("button", "Lưu trữ", "button button-secondary");
      arcBtn.type = "button";
      arcBtn.addEventListener("click", async () => {
        try {
          await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/archive`, { method: "POST", body: {} });
          fb.status.className = "success";
          fb.status.textContent = "Đã lưu trữ thông báo.";
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(arcBtn);
    }

    if (actions.childNodes.length) {
      actions.append(fb.status, fb.error);
      body.append(actions);
    }
    details.append(summary, body);
    section.append(details);
  }
}
