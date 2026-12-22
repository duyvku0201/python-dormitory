import { element, startPage } from "./student-ui.js";
import { makeForm } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderDashboard(container, context, from = "", to = "") {
  const { section, loading } = startPage(container, "Tổng quan quản lý");
  const query = new URLSearchParams();
  if (from) query.set("from", from);
  if (to) query.set("to", to);
  const search = query.toString();
  const summary = await context.api.request(`/dashboard/summary${search ? `?${search}` : ""}`);
  loading.remove();
  section.append(makeForm([
    { name: "from", label: "Từ ngày", type: "date", value: from, required: false },
    { name: "to", label: "Đến ngày", type: "date", value: to, required: false }
  ], "Áp dụng", async (values) => {
    if (values.from && values.to && values.from > values.to) throw new Error("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.");
    const next = element("div");
    await renderDashboard(next, context, values.from, values.to);
    container.replaceChildren(...next.childNodes);
  }, context));
  section.append(element("p", "Khoảng ngày áp dụng cho tổng đã thu theo ngày thanh toán; các chỉ số còn lại là trạng thái hiện tại."));
  const metrics = element("div", undefined, "metric-grid");
  for (const [label, value] of [
    ["Sinh viên nội trú", summary.student_count],
    ["Giường đã dùng", `${summary.occupied_beds} / ${summary.total_capacity}`],
    ["Phòng còn chỗ", summary.available_rooms],
    ["Tổng đã thu", summary.total_collected]
  ]) {
    const card = element("article", undefined, "metric-card");
    card.append(element("span", label), element("strong", String(value)));
    metrics.append(card);
  }
  section.append(metrics);
  const rate = Math.round(summary.occupancy_rate * 10000) / 100;
  section.append(element("h2", `Tỷ lệ lấp đầy: ${rate.toFixed(2)}%`));
  const occupancy = element("progress");
  occupancy.max = 100;
  occupancy.value = rate;
  occupancy.setAttribute("aria-label", "Tỷ lệ lấp đầy");
  section.append(occupancy, element("h2", "Trạng thái hóa đơn"));
  const counts = Object.values(summary.payment_status).map((bucket) => bucket.count);
  const maxCount = Math.max(1, ...counts);
  for (const [status, bucket] of Object.entries(summary.payment_status)) {
    section.append(element("p", `${enumLabel(status)}: ${bucket.count} hóa đơn · ${bucket.amount}`));
    const bar = element("progress");
    bar.max = maxCount;
    bar.value = bucket.count;
    bar.setAttribute("aria-label", `${enumLabel(status)}: ${bucket.count} hóa đơn`);
    section.append(bar);
  }
}
