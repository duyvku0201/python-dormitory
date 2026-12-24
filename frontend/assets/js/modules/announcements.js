import { element, failureMessage, feedback, fetchPage, formatDate, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { makeForm } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

export async function renderAnnouncements(container, context, statusFilter = "", page = 1) {
  const isStaff = ["ADMIN", "MANAGER"].includes(context.auth.user?.role);
  const { section, loading } = startPage(container, "Thông báo");
  const query = isStaff && statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  const { items, total, page: currentPage, pageSize } = await fetchPage(
    context.api,
    `/announcements${query}`,
    page,
    PAGE_SIZE
  );
  loading.remove();

  if (isStaff) {
    section.append(
      makeForm(
        [
          {
            name: "status",
            label: "Lọc theo trạng thái",
            value: statusFilter,
            required: false,
            choices: [
              ["", "Tất cả"],
              ["DRAFT", "Bản nháp"],
              ["PUBLISHED", "Đã đăng"],
              ["ARCHIVED", "Lưu trữ"],
            ],
          },
        ],
        "Lọc thông báo",
        async (values) => renderAnnouncements(container, context, values.status, 1),
        context
      )
    );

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
        await renderAnnouncements(container, context, statusFilter, 1);
      } catch (err) {
        fb.error.textContent = failureMessage(err);
      } finally {
        submit.disabled = false;
      }
    });
  }

  section.append(element("h2", `Danh sách thông báo (${total})`));
  if (!items.length) {
    section.append(element("p", "Hiện chưa có thông báo nào."));
    return;
  }

  for (const notice of items) {
    const card = element("article", undefined, `record${notice.is_read === false && !isStaff ? " is-unread" : ""}`);
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", notice.title, "record-title"),
      element(
        "div",
        notice.published_at ? `Ngày đăng: ${formatDate(notice.published_at)}` : "Bản nháp chưa đăng",
        "record-sub"
      )
    );
    const right = element("div");
    right.append(statusBadge(notice.status, enumLabel(notice.status)));
    head.append(left, right);

    const details = element("details");
    details.append(element("summary", "Xem nội dung"));
    const body = element("div", undefined, "notice-body");
    body.append(element("p", notice.body || ""));
    details.append(body);

    const actions = element("div", undefined, "record-actions");
    const fb = feedback();

    if (!isStaff && !notice.is_read) {
      const readBtn = element("button", "Đánh dấu đã đọc", "button button-secondary");
      readBtn.type = "button";
      readBtn.addEventListener("click", async () => {
        try {
          await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/read`, { method: "POST", body: {} });
          card.classList.remove("is-unread");
          readBtn.remove();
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
          await renderAnnouncements(container, context, statusFilter, currentPage);
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(pubBtn);
    }

    if (isStaff && (notice.status === "DRAFT" || notice.status === "PUBLISHED")) {
      const arcBtn = element("button", "Lưu trữ", "button button-secondary");
      arcBtn.type = "button";
      arcBtn.addEventListener("click", async () => {
        try {
          await context.api.request(`/announcements/${encodeURIComponent(notice.id)}/archive`, { method: "POST", body: {} });
          await renderAnnouncements(container, context, statusFilter, currentPage);
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(arcBtn);
    }

    card.append(head, details);
    if (actions.childNodes.length) {
      actions.append(fb.status, fb.error);
      card.append(actions);
    }
    section.append(card);
  }
  section.append(
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderAnnouncements(container, context, statusFilter, nextPage),
    })
  );
}
