import { allPages, element, fetchPage, formatDate, formatVND, infoGrid, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

function paymentSummary(invoices) {
  const active = (invoices || []).filter((i) => i.status !== "VOID");
  if (!active.length) return "Chưa có hóa đơn";
  const paid = active.filter((i) => i.status === "PAID");
  const paidTotal = paid.reduce((sum, i) => sum + Number(i.amount ?? 0), 0);
  if (paid.length === active.length) return `Đã thanh toán (${formatVND(paidTotal)})`;
  if (paid.length > 0) return `Thanh toán một phần (${paid.length}/${active.length} hóa đơn)`;
  return `Chưa thanh toán (0/${active.length} hóa đơn)`;
}

export async function renderManagerContracts(container, context, page = 1) {
  const { section, loading } = startPage(container, "Quản lý hợp đồng");
  const [contractPage, transfers, rooms, students, invoices] = await Promise.all([
    fetchPage(context.api, "/contracts", page, PAGE_SIZE),
    allPages(context.api, "/transfer-requests?status=PENDING"),
    allPages(context.api, "/rooms"),
    allPages(context.api, "/students"),
    allPages(context.api, "/invoices"),
  ]);
  const { items: contracts, total, page: currentPage, pageSize } = contractPage;
  loading.remove();

  const roomMap = new Map(rooms.map((r) => [r.id, r.code]));
  const studentMap = new Map(students.map((s) => [s.id, `${s.student_code} – ${s.full_name}`]));
  const contractMap = new Map(contracts.map((c) => [c.id, c]));
  const invoicesByContract = new Map();
  for (const inv of invoices) {
    if (!inv.contract_id) continue;
    const list = invoicesByContract.get(inv.contract_id) || [];
    list.push(inv);
    invoicesByContract.set(inv.contract_id, list);
  }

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
  section.append(element("h2", `Danh sách hợp đồng (${total})`));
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

    const contractInvoices = invoicesByContract.get(c.id) || [];
    const unpaidInvoices = contractInvoices.filter((i) => i.status === "UNPAID" || i.status === "OVERDUE");

    card.append(
      head,
      infoGrid([
        ["Kỳ nội trú", c.stay_period_id],
        ["Ngày bắt đầu", formatDate(c.starts_on)],
        ["Ngày kết thúc", formatDate(c.ends_on)],
        ["Thanh toán", paymentSummary(contractInvoices)],
        ["Phiên bản", c.version_id ?? "—"],
      ])
    );

    const actionRow = element("div", undefined, "inline-action-row");
    const payBtn = element("button", "Đánh dấu đã thanh toán", "action-tab-btn");
    payBtn.type = "button";
    const checkoutBtn = element("button", "Checkout (Trả phòng)", "action-tab-btn");
    checkoutBtn.type = "button";
    const termBtn = element("button", "Chấm dứt hợp đồng", "action-tab-btn btn-danger-ghost");
    termBtn.type = "button";
    const cancelBtn = element("button", "Hủy chưa thanh toán", "action-tab-btn");
    cancelBtn.type = "button";

    const payPanel = element("div", undefined, "action-tab-panel");
    payPanel.hidden = true;
    if (unpaidInvoices.length) {
      const list = element("ul");
      for (const inv of unpaidInvoices) {
        list.append(element("li", `${enumLabel(inv.type)}: ${formatVND(inv.amount)} (${enumLabel(inv.status)})`));
      }
      payPanel.append(
        element("p", `Hóa đơn chưa thanh toán (${unpaidInvoices.length}):`),
        list,
        makeForm(
          [
            {
              name: "paid_at",
              label: "Ngày giờ thanh toán",
              type: "datetime-local",
              value: new Date().toISOString().slice(0, 16),
            },
          ],
          "Xác nhận đã thanh toán",
          async (values) => {
            const paidDate = new Date(values.paid_at);
            if (!values.paid_at || Number.isNaN(paidDate.getTime())) {
              throw new Error("Ngày giờ thanh toán không hợp lệ.");
            }
            const paidAtIso = paidDate.toISOString();
            for (const inv of unpaidInvoices) {
              await context.api.request(`/invoices/${encodeURIComponent(inv.id)}/record-payment`, {
                method: "POST",
                body: { expected_version: inv.version_id, paid_at: paidAtIso },
              });
            }
            await renderManagerContracts(container, context);
          },
          context
        )
      );
    } else {
      payPanel.append(element("p", "Không có hóa đơn chưa thanh toán (UNPAID/OVERDUE) gắn với hợp đồng này."));
    }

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
        [{ name: "reason", label: "Lý do hủy hợp đồng chưa thanh toán" }],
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
      [payPanel, checkoutPanel, termPanel, cancelPanel].forEach((p) => { p.hidden = true; });
      [payBtn, checkoutBtn, termBtn, cancelBtn].forEach((b) => b.classList.remove("active"));
      if (open) {
        panel.hidden = false;
        btn.classList.add("active");
      }
    };

    payBtn.addEventListener("click", () => togglePanel(payBtn, payPanel));
    checkoutBtn.addEventListener("click", () => togglePanel(checkoutBtn, checkoutPanel));
    termBtn.addEventListener("click", () => togglePanel(termBtn, termPanel));
    cancelBtn.addEventListener("click", () => togglePanel(cancelBtn, cancelPanel));

    if (unpaidInvoices.length || c.status === "PENDING_PAYMENT") {
      actionRow.append(payBtn);
    }
    actionRow.append(checkoutBtn, termBtn, cancelBtn);
    card.append(actionRow, payPanel, checkoutPanel, termPanel, cancelPanel);
    section.append(card);
  }
  section.append(
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderManagerContracts(container, context, nextPage),
    })
  );
}
