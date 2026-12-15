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
  for (const [label, count, path] of [
    ["Đơn đăng ký", applications.length, "/applications"],
    ["Hợp đồng", contracts.length, "/contract"],
    ["Hóa đơn", invoices.length, "/invoices"],
    ["Hạn chế đang áp dụng", restrictions.items.length, "/invoices"]
  ]) {
    const paragraph = element("p");
    const link = element("a", `${label}: ${count}`);
    link.href = `#${path}`;
    paragraph.append(link);
    section.append(paragraph);
  }
}
