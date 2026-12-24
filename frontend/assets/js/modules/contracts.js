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
          ["Ngày gửi", formatDate(tr.created_at)],
          ["Lý do sinh viên", tr.reason],
        ])
      );

      if (ct) {
        const actions = element("div", undefined, "record-actions");
        actions.append(
          actionButton("Duyệt chuyển phòng", async () => {
            const reason = reasonFor(context, "Nhập ghi chú duyệt chuyển phòng:");
            if (!reason) return;
            await context.api.request(`/transfer-requests/${encodeURIComponent(tr.id)}/approve`, {
              method: "POST",
              body: { expected_version: ct.version_id, reason },
            });
            await renderManagerContracts(container, context);
          }, context),
          actionButton("Từ chối", async () => {
            const reason = reasonFor(context, "Nhập lý do từ chối chuyển phòng:");
            if (!reason) return;
            await context.api.request(`/transfer-requests/${encodeURIComponent(tr.id)}/reject`, {
              method: "POST",
              body: { expected_version: ct.version_id, reason },
            });
            await renderManagerContracts(container, context);
          }, context)
        );
        card.append(actions);
      }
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
    const roomName = c.room?.code || roomMap.get(c.current_room_id) || c.current_room_id || "—";
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", studentMap.get(c.student_id) || c.student_id, "record-title"),
      element("div", `Hợp đồng: ${c.id} · Phòng ${roomName}`, "record-sub mono")
    );
    head.append(left, statusBadge(c.status, enumLabel(c.status)));

    card.append(
      head,
      infoGrid([
        ["Kỳ nội trú", c.stay_period_id],
        ["Ngày bắt đầu", formatDate(c.starts_on)],
        ["Ngày kết thúc", formatDate(c.ends_on)],
        ["Phiên bản", c.version_id ?? "—"],
      ])
    );

    const actionRow = element("div", undefined, "inline-action-row");
    const checkoutBtn = element("button", "Checkout (Trả phòng)", "action-tab-btn");
    checkoutBtn.type = "button";
    const termBtn = element("button", "Chấm dứt hợp đồng", "action-tab-btn btn-danger-ghost");
    termBtn.type = "button";
    const cancelBtn = element("button", "Hủy quá hạn 7 ngày", "action-tab-btn");
    cancelBtn.type = "button";

    const checkoutPanel = element("div", undefined, "action-tab-panel");
    checkoutPanel.hidden = true;
    checkoutPanel.append(
      makeForm(
        [
          { name: "effective_on", label: "Ngày hiệu lực", type: "date" },
          { name: "closing_meter_kwh", label: "Chỉ số điện chốt", type: "number" },
          { name: "reason", label: "Lý do / Ghi chú" },
        ],
        "Xác nhận Checkout",
        async (values) => {
          await context.api.request(`/contracts/${encodeURIComponent(c.id)}/checkout`, {
            method: "POST",
            body: {
              expected_version: c.version_id,
              effective_on: values.effective_on,
              closing_meter_kwh: Number(values.closing_meter_kwh),
              reason: values.reason.trim(),
            },
          });
          await renderManagerContracts(container, context);
        },
        context
      )
    );

    const termPanel = element("div", undefined, "action-tab-panel");
    termPanel.hidden = true;
    termPanel.append(
      makeForm(
        [
          { name: "effective_on", label: "Ngày hiệu lực", type: "date" },
          {
            name: "termination_type",
            label: "Loại chấm dứt",
            choices: [
              ["EXPIRED", "Hết hạn"],
              ["VIOLATION", "Vi phạm"],
            ],
          },
          { name: "reason", label: "Lý do chấm dứt" },
        ],
        "Xác nhận chấm dứt",
        async (values) => {
          await context.api.request(`/contracts/${encodeURIComponent(c.id)}/terminate`, {
            method: "POST",
            body: {
              expected_version: c.version_id,
              effective_on: values.effective_on,
              termination_type: values.termination_type,
              reason: values.reason.trim(),
            },
          });
          await renderManagerContracts(container, context);
        },
        context
      )
    );

    const cancelPanel = element("div", undefined, "action-tab-panel");
    cancelPanel.hidden = true;
    cancelPanel.append(
      makeForm(
        [{ name: "reason", label: "Lý do hủy quá hạn 7 ngày" }],
        "Xác nhận hủy",
        async (values) => {
          const { application } = await context.api.request(`/applications/${encodeURIComponent(c.application_id)}`);
          await context.api.request(`/contracts/${encodeURIComponent(c.id)}/confirm-cancel`, {
            method: "POST",
            body: {
              expected_version: c.version_id,
              application_expected_version: application.version_id,
              reason: values.reason.trim(),
            },
          });
          await renderManagerContracts(container, context);
        },
        context
      )
    );

    const togglePanel = (btn, panel) => {
      const open = panel.hidden;
      [checkoutPanel, termPanel, cancelPanel].forEach((p) => { p.hidden = true; });
      [checkoutBtn, termBtn, cancelBtn].forEach((b) => b.classList.remove("active"));
      if (open) {
        panel.hidden = false;
        btn.classList.add("active");
      }
    };

    checkoutBtn.addEventListener("click", () => togglePanel(checkoutBtn, checkoutPanel));
    termBtn.addEventListener("click", () => togglePanel(termBtn, termPanel));
    cancelBtn.addEventListener("click", () => togglePanel(cancelBtn, cancelPanel));

    actionRow.append(checkoutBtn, termBtn, cancelBtn);
    card.append(actionRow, checkoutPanel, termPanel, cancelPanel);
    section.append(card);
  }
}
