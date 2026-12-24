import { allPages, element, fetchPage, formatDate, infoGrid, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

function toIsoDateTime(value) {
  const date = new Date(value);
  if (!value || Number.isNaN(date.getTime())) throw new Error("Hạn thanh toán không hợp lệ.");
  return date.toISOString();
}

export async function renderApplicationReview(container, context, filter = "", page = 1) {
  const { section, loading } = startPage(container, "Xét duyệt đơn nội trú");
  const query = filter ? `?status=${encodeURIComponent(filter)}` : "";
  const [appPage, students] = await Promise.all([
    fetchPage(context.api, `/applications${query}`, page, PAGE_SIZE),
    allPages(context.api, "/students"),
  ]);
  const { items: applications, total, page: currentPage, pageSize } = appPage;
  loading.remove();

  const studentMap = new Map(students.map((s) => [s.id, s]));

  section.append(
    makeForm(
      [
        {
          name: "status",
          label: "Lọc theo trạng thái",
          value: filter,
          required: false,
          choices: [
            ["", "Tất cả đơn"],
            ["PENDING", "Chờ xử lý"],
            ["UNDER_REVIEW", "Đang xem xét"],
            ["APPROVED", "Đã duyệt"],
            ["REJECTED", "Từ chối"],
            ["CANCELLED", "Đã hủy"],
          ],
        },
      ],
      "Lọc danh sách",
      async (values) => renderApplicationReview(container, context, values.status),
      context
    )
  );

  section.append(element("h2", `Danh sách đơn (${total})`));
  if (!applications.length) {
    section.append(element("p", "Không có đơn đăng ký phù hợp."));
    return;
  }

  for (const app of applications) {
    const stu = studentMap.get(app.student_id);
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", stu ? `${stu.full_name} (${stu.student_code})` : app.student?.full_name || app.student_id, "record-title"),
      element("div", `Mã đơn: ${app.id}`, "record-sub mono")
    );
    head.append(left, statusBadge(app.status, enumLabel(app.status)));

    card.append(
      head,
      infoGrid([
        ["Kỳ nội trú", app.stay_period_name || app.stay_period_id || "—"],
        ["Sức chứa mong muốn", `${app.desired_capacity || "—"} người`],
        ["Ngày nộp", formatDate(app.submitted_at)],
      ])
    );

    if (app.status === "PENDING") {
      const actionRow = element("div", undefined, "inline-action-row");
      actionRow.append(
        actionButton("Bắt đầu xem xét", async () => {
          const reason = reasonFor(context, "Ghi chú tiếp nhận xem xét:") || "Tiếp nhận xem xét đơn";
          await context.api.request(`/applications/${encodeURIComponent(app.id)}/review`, {
            method: "POST",
            body: { expected_version: app.version_id, reason },
          });
          await renderApplicationReview(container, context, filter);
        }, context)
      );
      card.append(actionRow);
    } else if (app.status === "UNDER_REVIEW") {
      const options = await context.api.request(`/applications/${encodeURIComponent(app.id)}/room-options`);
      const rooms = options.items || [];

      const actionRow = element("div", undefined, "inline-action-row");
      const approveBtn = element("button", "Duyệt đơn và chọn phòng", "action-tab-btn");
      approveBtn.type = "button";
      const rejectBtn = element("button", "Từ chối đơn", "action-tab-btn btn-danger-ghost");
      rejectBtn.type = "button";

      const approvePanel = element("div", undefined, "action-tab-panel");
      approvePanel.hidden = true;
      approvePanel.append(
        makeForm(
          [
            { name: "room_id", label: "Phòng phân bổ", choices: rooms.map((r) => [r.id, `${r.code} (${r.occupancy ?? 0}/${r.capacity} chỗ)`]) },
            { name: "due_at", label: "Hạn thanh toán", type: "datetime-local" },
            { name: "reason", label: "Ghi chú / Lý do duyệt" },
          ],
          "Xác nhận duyệt",
          async (values) => {
            await context.api.request(`/applications/${encodeURIComponent(app.id)}/approve`, {
              method: "POST",
              body: {
                room_id: values.room_id,
                due_at: toIsoDateTime(values.due_at),
                reason: values.reason.trim(),
                expected_version: app.version_id,
              },
            });
            await renderApplicationReview(container, context, filter);
          },
          context
        )
      );

      const rejectPanel = element("div", undefined, "action-tab-panel");
      rejectPanel.hidden = true;
      rejectPanel.append(
        makeForm(
          [{ name: "reason", label: "Lý do từ chối" }],
          "Xác nhận từ chối",
          async (values) => {
            await context.api.request(`/applications/${encodeURIComponent(app.id)}/reject`, {
              method: "POST",
              body: { reason: values.reason.trim(), expected_version: app.version_id },
            });
            await renderApplicationReview(container, context, filter);
          },
          context
        )
      );

      approveBtn.addEventListener("click", () => {
        const open = approvePanel.hidden;
        approvePanel.hidden = !open;
        rejectPanel.hidden = true;
        approveBtn.classList.toggle("active", open);
        rejectBtn.classList.remove("active");
      });
      rejectBtn.addEventListener("click", () => {
        const open = rejectPanel.hidden;
        rejectPanel.hidden = !open;
        approvePanel.hidden = true;
        rejectBtn.classList.toggle("active", open);
        approveBtn.classList.remove("active");
      });

      actionRow.append(approveBtn, rejectBtn);
      card.append(actionRow, approvePanel, rejectPanel);
    }
    section.append(card);
  }
  section.append(
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderApplicationReview(container, context, filter, nextPage),
    })
  );
}
