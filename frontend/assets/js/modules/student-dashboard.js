import { allPages, element, startPage } from "./student-ui.js";

export async function renderStudentDashboard(container, context) {
  const { section, loading } = startPage(container, "Tổng quan sinh viên");
  const [applications, contracts, invoices, restrictions] = await Promise.all([
    allPages(context.api, "/applications"),
    allPages(context.api, "/contracts"),
    allPages(context.api, "/invoices"),
    context.api.request("/restrictions?status=ACTIVE")
  ]);
  loading.remove();
  const metrics = element("div", undefined, "metric-grid");
  for (const [label, count, path] of [
    ["Đơn đăng ký", applications.length, "/applications"],
    ["Hợp đồng", contracts.length, "/contract"],
    ["Hóa đơn", invoices.length, "/invoices"],
    ["Hạn chế đang áp dụng", restrictions.items.length, "/invoices"]
  ]) {
    const card = element("article", undefined, "metric-card");
    const link = element("a", label);
    link.href = `#${path}`;
    card.append(link, element("strong", String(count)));
    metrics.append(card);
  }
  section.append(metrics);
}
