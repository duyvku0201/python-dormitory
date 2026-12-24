import { element, fetchPage, formatDate, formatVND, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

export async function renderInvoices(container, context, page = 1) {
  const { section, loading } = startPage(container, "Hóa đơn và hạn chế đăng ký");
  const [invoicePage, restrictions] = await Promise.all([
    fetchPage(context.api, "/invoices", page, PAGE_SIZE),
    context.api.request("/restrictions"),
  ]);
  const { items: invoices, total, page: currentPage, pageSize } = invoicePage;
  loading.remove();

  // Summary strip
  const totalUnpaid = invoices
    .filter((i) => i.status === "UNPAID" || i.status === "OVERDUE")
    .reduce((sum, i) => sum + Number(i.amount ?? 0), 0);
  const totalPaid = invoices
    .filter((i) => i.status === "PAID")
    .reduce((sum, i) => sum + Number(i.amount ?? 0), 0);

  const metrics = element("div", undefined, "metric-grid");
  for (const [label, value] of [
    ["Tổng hóa đơn", `${total}`],
    ["Đã thanh toán", formatVND(totalPaid)],
    ["Cần thanh toán", formatVND(totalUnpaid)],
    ["Hạn chế đang áp dụng", `${(restrictions.items || []).filter((r) => r.status === "ACTIVE").length}`],
  ]) {
    const card = element("article", undefined, "metric-card");
    card.append(element("span", label), element("strong", value));
    metrics.append(card);
  }
  section.append(metrics);

  // Unified invoice table
  section.append(element("h2", "Danh sách hóa đơn"));
  if (!invoices.length) {
    section.append(element("p", "Bạn chưa có hóa đơn nào."));
  } else {
    const wrap = element("div", undefined, "table-wrap");
    const table = element("table");
    const thead = element("thead");
    const hr = element("tr");
    for (const h of ["Mã hóa đơn", "Loại phí", "Số tiền", "Hạn thanh toán", "Ngày đã thu", "Trạng thái"]) {
      hr.append(element("th", h));
    }
    thead.append(hr);
    const tbody = element("tbody");
    for (const inv of invoices) {
      const tr = element("tr");
      const idTd = element("td", inv.id, "mono");
      const typeTd = element("td", enumLabel(inv.type || "—"));
      const amtTd = element("td", formatVND(inv.amount));
      amtTd.style.fontWeight = "600";
      const dueTd = element("td", formatDate(inv.due_at));
      const paidTd = element("td", formatDate(inv.paid_at));
      const statusTd = element("td");
      statusTd.append(statusBadge(inv.status, enumLabel(inv.status)));
      tr.append(idTd, typeTd, amtTd, dueTd, paidTd, statusTd);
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
        onPageChange: (nextPage) => renderInvoices(container, context, nextPage),
      })
    );
  }

  // Restrictions section
  section.append(element("h2", "Hạn chế đăng ký"));
  const items = restrictions.items || [];
  if (!items.length) {
    section.append(element("p", "Không có hạn chế đăng ký nào."));
    return;
  }
  for (const r of items) {
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    head.append(
      element("strong", `Hạn chế liên quan hóa đơn ${r.source_invoice_id || "—"}`),
      statusBadge(r.status, enumLabel(r.status))
    );
    card.append(head, element("p", `Ngày tạo: ${formatDate(r.created_at)}`));
    section.append(card);
  }
}
