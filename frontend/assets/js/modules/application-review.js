import { allPages, element, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderApplicationReview(container, context, statusFilter = "") {
  const { section, loading } = startPage(container, "Xét duyệt đơn nội trú");
  const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  const applications = await allPages(context.api, `/applications${query}`);
  loading.remove();
  const filter = makeForm([{
    name: "status", label: "Trạng thái", required: false, value: statusFilter,
    choices: [["", "Tất cả"], ["PENDING", "Chờ xử lý"], ["UNDER_REVIEW", "Đang xét"],
      ["APPROVED", "Đã duyệt"], ["REJECTED", "Từ chối"], ["CANCELLED", "Đã hủy"]]
  }], "Lọc", async (values) => renderApplicationReview(container, context, values.status), context);
  section.append(filter);
  if (!applications.length) section.append(element("p", "Không có đơn phù hợp."));
  for (const application of applications) {
    const card = element("article", undefined, "record");
    card.dataset.entityId = application.id;
    card.append(element("h2", `Đơn ${application.id}`));
    card.append(element("p", `Trạng thái: ${enumLabel(application.status)} · Nguyện vọng: ${application.desired_capacity} người`));
    section.append(card);
    const { student } = await context.api.request(`/students/${encodeURIComponent(application.student_id)}`);
    card.append(element("p", `Sinh viên: ${student.student_code} – ${student.full_name} · Giới tính: ${enumLabel(student.gender)}`));
    if (!["PENDING", "UNDER_REVIEW"].includes(application.status)) continue;
    const options = await context.api.request(`/applications/${encodeURIComponent(application.id)}/room-options`);
    const rooms = [...options.items].sort((a, b) => a.code.localeCompare(b.code));
    if (!rooms.length) card.append(element("p", "Không có phòng phù hợp; có thể từ chối kèm lý do."));
    else card.append(element("p", "Các phòng dưới đây còn chỗ và phù hợp giới tính tại thời điểm tải; sức chứa là nguyện vọng, không bắt buộc."));
    const post = async (action, reason, extra = {}) => {
      await context.api.request(`/applications/${encodeURIComponent(application.id)}/${action}`, {
        method: "POST", body: { expected_version: application.version_id, reason, ...extra }
      });
      await renderApplicationReview(container, context, statusFilter);
    };
    if (application.status === "PENDING") {
      card.append(actionButton("Bắt đầu xét duyệt", async () => {
        const reason = reasonFor(context, "Lý do bắt đầu xét duyệt:");
        if (reason && context.confirm("Chuyển đơn sang trạng thái đang xét?")) await post("review", reason);
      }, context));
    }
    card.append(actionButton("Từ chối đơn", async () => {
      const reason = reasonFor(context, "Lý do từ chối:");
      if (reason && context.confirm("Xác nhận từ chối đơn?")) await post("reject", reason);
    }, context));
    if (application.status === "UNDER_REVIEW" && rooms.length) {
      card.append(makeForm([
        { name: "room_id", label: "Phòng đủ điều kiện", choices: [["", "Chọn phòng"], ...rooms.map((room) => [
          room.id, `${room.zone_code} / ${room.floor_code} / ${room.code} · ${room.occupancy}/${room.capacity} chỗ · ${enumLabel(room.effective_gender_designation) || "Không giới hạn"}`
        ])] },
        { name: "due_at", label: "Hạn thanh toán", type: "datetime-local" },
        { name: "reason", label: "Lý do duyệt", type: "textarea" }
      ], "Duyệt và phân phòng", async (values) => {
        if (!values.reason.trim()) throw new Error("Vui lòng nhập lý do duyệt.");
        const due = new Date(values.due_at);
        if (!values.due_at || Number.isNaN(due.getTime())) throw new Error("Hạn thanh toán không hợp lệ.");
        if (context.confirm("Duyệt đơn, giữ phòng và lập hóa đơn?")) {
          await post("approve", values.reason.trim(), { room_id: values.room_id, due_at: due.toISOString() });
        }
      }, context, "approve"));
    }
  }
}
