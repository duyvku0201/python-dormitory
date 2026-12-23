import { allPages, element, formatDate, infoGrid, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderManagerContracts(container, context) {
  const { section, loading } = startPage(container, "Quản lý hợp đồng");
  const [contracts, transfers, rooms, students] = await Promise.all([
    allPages(context.api, "/contracts"),
    allPages(context.api, "/transfer-requests?status=PENDING"),
    allPages(context.api, "/rooms"),
    allPages(context.api, "/students"),
  ]);
  loading.remove();

  const roomMap = new Map(rooms.map((r) => [r.id, r.code]));
  const studentMap = new Map(students.map((s) => [s.id, `${s.student_code} – ${s.full_name}`]));
  const contractMap = new Map(contracts.map((c) => [c.id, c]));

  // Pending transfer requests
  section.append(element("h2", `Yêu cầu chuyển phòng chờ duyệt (${transfers.length})`));
  if (!transfers.length) {
    section.append(element("p", "Không có yêu cầu chuyển phòng nào đang chờ."));
  } else {
    for (const tr of transfers) {
      const ct = contractMap.get(tr.contract_id);
      const card = element("article", undefined, "record");
      const head = element("div", undefined, "record-head");
      const left = element("div");
      left.append(
        element("h3", studentMap.get(ct?.student_id) || `Hợp đồng ${tr.contract_id}`, "record-title"),
        element("div", `Chuyển phòng: ${roomMap.get(tr.from_room_id) || tr.from_room_id} → ${roomMap.get(tr.to_room_id) || tr.to_room_id}`, "record-sub")
      );
      head.append(left, statusBadge(tr.status || "PENDING", enumLabel(tr.status || "PENDING")));

      card.append(
        head,
        infoGrid([
          ["Mã yêu cầu", tr.id],
          ["Ngày gửi", formatDate(tr.requested_at)],
          ["Lý do sinh viên", tr.reason],
        ])
      );

      const actions = element("div", undefined, "record-actions");
      actions.append(
        actionButton("Duyệt chuyển phòng", async () => {
          const reason = reasonFor(context, "Nhập ghi chú duyệt chuyển phòng:");
          if (!reason) return;
          await context.api.request(`/transfer-requests/${encodeURIComponent(tr.id)}/approve`, {
            method: "POST",
            body: { expected_version: ct?.version_id ?? ct?.version ?? 1, reason },
          });
          await renderManagerContracts(container, context);
        }, context),
        actionButton("Từ chối", async () => {
          const reason = reasonFor(context, "Nhập lý do từ chối chuyển phòng:");
          if (!reason) return;
          await context.api.request(`/transfer-requests/${encodeURIComponent(tr.id)}/reject`, {
            method: "POST",
            body: { expected_version: ct?.version_id ?? ct?.version ?? 1, reason },
          });
          await renderManagerContracts(container, context);
        }, context)
      );
      card.append(actions);
      section.append(card);
    }
  }

  // Contracts list
  section.append(element("h2", `Danh sách hợp đồng (${contracts.length})`));
  if (!contracts.length) {
    section.append(element("p", "Chưa có hợp đồng lưu trú nào."));
    return;
  }

  for (const c of contracts) {
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", studentMap.get(c.student_id) || c.student_id, "record-title"),
      element("div", `Hợp đồng: ${c.id} · Phòng ${c.room_code || roomMap.get(c.room_id) || c.room_id}`, "record-sub mono")
    );
    head.append(left, statusBadge(c.status, enumLabel(c.status)));

    card.append(
      head,
      infoGrid([
        ["Kỳ nội trú", c.period_id],
        ["Ngày bắt đầu", formatDate(c.start_date)],
        ["Ngày kết thúc", formatDate(c.end_date)],
        ["Ngày duyệt", formatDate(c.approved_at)],
      ])
    );

    const actionsBox = element("details");
    actionsBox.append(element("summary", "Thao tác hợp đồng (Checkout / Chấm dứt / Hủy)"));
    actionsBox.append(
      makeForm(
        [
          {
            name: "action",
            label: "Chọn thao tác",
            choices: [
              ["checkout", "Xác nhận Checkout (Trả phòng)"],
              ["terminate", "Chấm dứt do vi phạm"],
              ["confirm-cancel", "Xác nhận hủy quá hạn 7 ngày"],
            ],
          },
          { name: "reason", label: "Lý do / Ghi chú" },
        ],
        "Thực hiện",
        async (values) => {
          await context.api.request(`/contracts/${encodeURIComponent(c.id)}/${values.action}`, {
            method: "POST",
            body: { expected_version: c.version_id ?? c.version ?? 1, reason: values.reason },
          });
          await renderManagerContracts(container, context);
        },
        context
      )
    );
    card.append(actionsBox);
    section.append(card);
  }
}
