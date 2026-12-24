import { allPages, element, fetchPage, formatDate, formatVND, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

function toIsoDateTime(value) {
  const date = new Date(value);
  if (!value || Number.isNaN(date.getTime())) throw new Error("Ngày giờ không hợp lệ.");
  return date.toISOString();
}

export async function renderBilling(container, context, page = 1) {
  const { section, loading } = startPage(container, "Thu phí & chỉ số điện");
  const [invoicePage, rooms, periods, students, contracts, restrictions] = await Promise.all([
    fetchPage(context.api, "/invoices", page, PAGE_SIZE),
    allPages(context.api, "/rooms"),
    allPages(context.api, "/periods"),
    allPages(context.api, "/students"),
    allPages(context.api, "/contracts"),
    context.api.request("/restrictions?status=ACTIVE"),
  ]);
  const { items: invoices, total, page: currentPage, pageSize } = invoicePage;
  loading.remove();

  // Horizontal action tabs for Ghi chỉ số điện / Tạo hóa đơn thủ công
  const tabBar = element("div", undefined, "action-tab-bar");
  const panelContainer = element("div");
  const tabs = [
    {
      id: "meter",
      label: "Ghi chỉ số điện",
      build: () =>
        makeForm(
          [
            { name: "room_id", label: "Phòng", choices: rooms.map((r) => [r.id, `Phòng ${r.code}`]) },
            { name: "stay_period_id", label: "Kỳ nội trú", choices: periods.map((p) => [p.id, p.name]) },
            { name: "billing_month", label: "Tháng tính điện", type: "date" },
            { name: "start_kwh", label: "Chỉ số đầu (kWh)", type: "number" },
            { name: "end_kwh", label: "Chỉ số cuối (kWh)", type: "number" },
            { name: "due_at", label: "Hạn thanh toán", type: "datetime-local" },
          ],
          "Lưu chỉ số điện",
          async (values) => {
            const { room_id, ...rest } = values;
            await context.api.request(`/rooms/${encodeURIComponent(room_id)}/meter-readings`, {
              method: "POST",
              body: {
                stay_period_id: rest.stay_period_id,
                billing_month: rest.billing_month,
                start_kwh: Number(rest.start_kwh),
                end_kwh: Number(rest.end_kwh),
                due_at: toIsoDateTime(rest.due_at),
              },
            });
            await renderBilling(container, context);
          },
          context
        ),
    },
    {
      id: "invoice",
      label: "Tạo hóa đơn mới",
      build: () =>
        makeForm(
          [
            { name: "type", label: "Loại hóa đơn", choices: [["ROOM_RENT", "Tiền phòng"], ["WATER", "Tiền nước"], ["FEE", "Phí khác"], ["ELECTRICITY", "Tiền điện"]] },
            { name: "room_id", label: "Phòng (chỉ cho hóa đơn tiền điện)", required: false, choices: [["", "—"], ...rooms.map((r) => [r.id, `Phòng ${r.code}`])] },
            { name: "student_id", label: "Sinh viên (cho hóa đơn cá nhân)", required: false, choices: [["", "—"], ...students.map((s) => [s.id, `${s.student_code} – ${s.full_name}`])] },
            { name: "contract_id", label: "Hợp đồng (nếu có)", required: false, choices: [["", "—"], ...contracts.map((c) => [c.id, `${c.id}`])] },
            { name: "amount", label: "Số tiền (VNĐ)", type: "number" },
            { name: "period_start", label: "Từ ngày", type: "date" },
            { name: "period_end", label: "Đến ngày", type: "date" },
            { name: "due_at", label: "Hạn thanh toán", type: "datetime-local" },
            { name: "reason", label: "Lý do tạo hóa đơn" },
          ],
          "Tạo hóa đơn",
          async (values) => {
            if (values.period_end < values.period_start) {
              throw new Error("Ngày kết thúc phải sau ngày bắt đầu.");
            }
            const body = {
              type: values.type,
              amount: Number(values.amount),
              period_start: values.period_start,
              period_end: values.period_end,
              due_at: toIsoDateTime(values.due_at),
              reason: values.reason.trim(),
            };
            if (values.type === "ELECTRICITY") {
              if (!values.room_id) throw new Error("Hóa đơn tiền điện phải chọn phòng.");
              body.room_id = values.room_id;
            } else {
              if (!values.student_id) throw new Error("Hóa đơn cá nhân phải chọn sinh viên.");
              body.student_id = values.student_id;
            }
            if (values.contract_id) body.contract_id = values.contract_id;
            await context.api.request("/invoices", { method: "POST", body });
            await renderBilling(container, context);
          },
          context
        ),
    },
  ];

  let active = null;
  const btns = new Map();
  const panels = new Map();
  for (const t of tabs) {
    const b = element("button", t.label, "action-tab-btn");
    b.type = "button";
    const p = element("div", undefined, "action-tab-panel");
    p.hidden = true;
    p.append(t.build());
    b.addEventListener("click", () => {
      active = active === t.id ? null : t.id;
      for (const [id, x] of btns) x.classList.toggle("active", id === active);
      for (const [id, x] of panels) x.hidden = id !== active;
    });
    btns.set(t.id, b);
    panels.set(t.id, p);
    tabBar.append(b);
    panelContainer.append(p);
  }
  section.append(tabBar, panelContainer);

  // Metrics summary
  const totalCollected = invoices.filter((i) => i.status === "PAID").reduce((s, i) => s + Number(i.amount ?? 0), 0);
  const totalPending = invoices.filter((i) => ["UNPAID", "OVERDUE"].includes(i.status)).reduce((s, i) => s + Number(i.amount ?? 0), 0);
  const metrics = element("div", undefined, "metric-grid");
  for (const [k, v] of [
    ["Tổng hóa đơn", String(total)],
    ["Đã thu đủ", formatVND(totalCollected)],
    ["Còn phải thu", formatVND(totalPending)],
    ["Hạn chế đang mở", String((restrictions.items || []).length)],
  ]) {
    const c = element("article", undefined, "metric-card");
    c.append(element("span", k), element("strong", v));
    metrics.append(c);
  }
  section.append(metrics);

  // Invoices table
  section.append(element("h2", "Danh sách hóa đơn"));
  const wrap = element("div", undefined, "table-wrap");
  const table = element("table");
  const thead = element("thead");
  const hr = element("tr");
  for (const h of ["Mã", "Loại", "Số tiền", "Hạn thu", "Trạng thái", "Thao tác"]) hr.append(element("th", h));
  thead.append(hr);
  const tbody = element("tbody");

  for (const inv of invoices) {
    const invType = inv.type;
    const dueVal = inv.due_at;
    const tr = element("tr");
    const amt = element("td", formatVND(inv.amount));
    amt.style.fontWeight = "600";
    const stTd = element("td");
    stTd.append(statusBadge(inv.status, enumLabel(inv.status)));
    const actTd = element("td");
    const actRow = element("div", undefined, "actions");
    actRow.style.margin = "0";

    if (inv.status !== "PAID" && inv.status !== "VOID") {
      actRow.append(
        actionButton("Ghi nhận đã thu", async () => {
          const paidAt = context.prompt("Nhập ngày giờ đã thu (YYYY-MM-DDTHH:mm):", new Date().toISOString().slice(0, 16));
          if (!paidAt) return;
          await context.api.request(`/invoices/${encodeURIComponent(inv.id)}/record-payment`, {
            method: "POST",
            body: { expected_version: inv.version_id, paid_at: toIsoDateTime(paidAt) },
          });
          await renderBilling(container, context);
        }, context),
        actionButton("Điều chỉnh", async () => {
          const kindRaw = context.prompt("Loại điều chỉnh (CHARGE hoặc REFUND):", "CHARGE");
          if (!kindRaw) return;
          const amountRaw = context.prompt("Nhập số tiền điều chỉnh (VNĐ):", String(inv.amount ?? ""));
          if (amountRaw === null) return;
          const reason = reasonFor(context, "Lý do điều chỉnh hóa đơn:");
          if (!reason) return;
          await context.api.request(`/invoices/${encodeURIComponent(inv.id)}/adjust`, {
            method: "POST",
            body: { kind: kindRaw.trim().toUpperCase(), amount: Number(amountRaw), reason },
          });
          await renderBilling(container, context);
        }, context),
        actionButton("Hủy hóa đơn", async () => {
          const reason = reasonFor(context, "Lý do hủy hóa đơn:");
          if (!reason) return;
          await context.api.request(`/invoices/${encodeURIComponent(inv.id)}/void`, {
            method: "POST",
            body: { expected_version: inv.version_id, reason },
          });
          await renderBilling(container, context);
        }, context)
      );
    } else if (inv.status === "PAID" && invType === "ELECTRICITY") {
      actRow.append(
        actionButton("Gỡ hạn chế", async () => {
          const reason = reasonFor(context, "Lý do gỡ hạn chế đăng ký:");
          if (!reason) return;
          await context.api.request(`/invoices/${encodeURIComponent(inv.id)}/release-restrictions`, {
            method: "POST",
            body: { reason },
          });
          await renderBilling(container, context);
        }, context)
      );
    }
    actTd.append(actRow);
    tr.append(
      element("td", inv.id, "mono"),
      element("td", enumLabel(invType)),
      amt,
      element("td", formatDate(dueVal)),
      stTd,
      actTd
    );
    tbody.append(tr);
  }
  table.append(thead, tbody);
  wrap.append(table);
  section.append(
    wrap,
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderBilling(container, context, nextPage),
    })
  );
}
