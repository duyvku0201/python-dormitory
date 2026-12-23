import { allPages, element, formatDate, formatVND, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderBilling(container, context) {
  const { section, loading } = startPage(container, "Thu phí & chỉ số điện");
  const [invoices, rooms, periods, restrictions] = await Promise.all([
    allPages(context.api, "/invoices"),
    allPages(context.api, "/rooms"),
    allPages(context.api, "/periods"),
    context.api.request("/restrictions?status=ACTIVE"),
  ]);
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
            { name: "period_id", label: "Kỳ nội trú", choices: periods.map((p) => [p.id, p.name]) },
            { name: "billing_month", label: "Tháng tính điện", type: "date" },
            { name: "start_reading", label: "Chỉ số đầu", type: "number" },
            { name: "end_reading", label: "Chỉ số cuối", type: "number" },
          ],
          "Lưu chỉ số điện",
          async (values) => {
            const { room_id, ...body } = values;
            await context.api.request(`/rooms/${encodeURIComponent(room_id)}/meter-readings`, {
              method: "POST",
              body: { ...body, start_reading: Number(body.start_reading), end_reading: Number(body.end_reading) },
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
            { name: "room_id", label: "Phòng", choices: rooms.map((r) => [r.id, `Phòng ${r.code}`]) },
            { name: "invoice_type", label: "Loại hóa đơn", choices: [["ROOM_RENT", "Tiền phòng"], ["WATER", "Tiền nước"], ["ELECTRICITY", "Tiền điện"]] },
            { name: "amount", label: "Số tiền (VNĐ)", type: "number" },
            { name: "due_date", label: "Hạn thanh toán", type: "date" },
          ],
          "Tạo hóa đơn",
          async (values) => {
            await context.api.request("/invoices", {
              method: "POST",
              body: { ...values, amount: Number(values.amount) },
            });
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
  const totalCollected = invoices.filter((i) => i.status === "PAID").reduce((s, i) => s + Number(i.amount ?? i.total_amount ?? 0), 0);
  const totalPending = invoices.filter((i) => ["UNPAID", "OVERDUE"].includes(i.status)).reduce((s, i) => s + Number(i.amount ?? i.total_amount ?? 0), 0);
  const metrics = element("div", undefined, "metric-grid");
  for (const [k, v] of [
    ["Tổng hóa đơn", String(invoices.length)],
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
    const tr = element("tr");
    const amt = element("td", formatVND(inv.amount ?? inv.total_amount));
    amt.style.fontWeight = "600";
    const stTd = element("td");
    stTd.append(statusBadge(inv.status, enumLabel(inv.status)));
    const actTd = element("td");
    const actRow = element("div", undefined, "actions");
    actRow.style.margin = "0";

    if (inv.status !== "PAID" && inv.status !== "VOID") {
      actRow.append(
        actionButton("Ghi nhận đã thu", async () => {
          const paidAt = context.prompt("Nhập ngày đã thu (YYYY-MM-DD):", new Date().toISOString().slice(0, 10));
          if (!paidAt) return;
          await context.api.request(`/invoices/${encodeURIComponent(inv.id)}/record-payment`, {
            method: "POST",
            body: { paid_at: paidAt },
          });
          await renderBilling(container, context);
        }, context)
      );
    } else if (inv.invoice_type === "ELECTRICITY") {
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
      element("td", enumLabel(inv.invoice_type || inv.type)),
      amt,
      element("td", formatDate(inv.due_date)),
      stTd,
      actTd
    );
    tbody.append(tr);
  }
  table.append(thead, tbody);
  wrap.append(table);
  section.append(wrap);
}
