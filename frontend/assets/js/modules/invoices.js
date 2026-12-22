import { allPages, element, startPage } from "./student-ui.js";
import { enumLabel } from "../localization.js";

export async function renderInvoices(container, context) {
  const { section, loading } = startPage(container, "Hóa đơn và hạn chế đăng ký");
  const [invoices, restrictions] = await Promise.all([
    allPages(context.api, "/invoices"),
    context.api.request("/restrictions")
  ]);
  loading.remove();
  section.append(element("h2", "Hóa đơn"));
  if (!invoices.length) section.append(element("p", "Chưa có hóa đơn."));
  for (const invoice of invoices) {
    const card = element("article", undefined, "record");
    card.append(
      element("p", `Loại: ${enumLabel(invoice.type)} · Số tiền: ${invoice.amount} · Trạng thái: ${enumLabel(invoice.status)}`),
      element("p", `Hạn thanh toán: ${invoice.due_at}`),
      element("p", invoice.paid_at ? `Đã thanh toán: ${invoice.paid_at}` : "Chưa ghi nhận thanh toán")
    );
    section.append(card);
  }
  section.append(element("h2", "Hạn chế đăng ký"));
  if (!restrictions.items.length) section.append(element("p", "Không có hạn chế đăng ký."));
  for (const restriction of restrictions.items) {
    section.append(element("p", `${enumLabel(restriction.status)} · Hóa đơn: ${restriction.source_invoice_id}`));
  }
}
