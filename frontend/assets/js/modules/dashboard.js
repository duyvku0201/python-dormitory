import { element, formatVND, startPage, statusBadge } from "./student-ui.js";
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

  section.append(
    makeForm(
      [
        { name: "from", label: "Từ ngày", type: "date", value: from, required: false },
        { name: "to", label: "Đến ngày", type: "date", value: to, required: false },
      ],
      "Áp dụng bộ lọc",
      async (values) => {
        if (values.from && values.to && values.from > values.to) {
          throw new Error("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.");
        }
        const next = element("div");
        await renderDashboard(next, context, values.from, values.to);
        container.replaceChildren(...next.childNodes);
      },
      context
    )
  );
  section.append(element("p", "Khoảng ngày áp dụng cho tổng tiền đã thu theo ngày thanh toán; các chỉ số khác phản ánh hiện tại."));

  const metrics = element("div", undefined, "metric-grid");
  for (const [label, value] of [
    ["Sinh viên nội trú", String(summary.student_count ?? 0)],
    ["Giường đã sử dụng", `${summary.occupied_beds ?? 0} / ${summary.total_capacity ?? 0}`],
    ["Phòng còn chỗ", String(summary.available_rooms ?? 0)],
    ["Tổng đã thu", formatVND(summary.total_collected ?? 0)],
  ]) {
    const card = element("article", undefined, "metric-card");
    card.append(element("span", label), element("strong", value));
    metrics.append(card);
  }
  section.append(metrics);

  // Occupancy bar
  const rate = Math.round((summary.occupancy_rate || 0) * 10000) / 100;
  const occCard = element("article", undefined, "record");
  const occHead = element("div", undefined, "record-head");
  occHead.append(element("h2", "Tỷ lệ lấp đầy toàn ký túc xá", "record-title"), element("strong", `${rate.toFixed(2)}%`));
  const occBar = element("progress");
  occBar.max = 100;
  occBar.value = rate;
  occBar.setAttribute("aria-label", "Tỷ lệ lấp đầy");
  occCard.append(occHead, element("div", undefined, "record-body"));
  occCard.lastChild.append(occBar);
  section.append(occCard);

  // Invoice status breakdown table + progress bars
  section.append(element("h2", "Tổng hợp trạng thái hóa đơn"));
  const wrap = element("div", undefined, "table-wrap");
  const table = element("table");
  const thead = element("thead");
  const hr = element("tr");
  for (const h of ["Trạng thái", "Số hóa đơn", "Tổng giá trị", "Tỷ trọng"]) {
    hr.append(element("th", h));
  }
  thead.append(hr);
  const tbody = element("tbody");

  const entries = Object.entries(summary.payment_status || {});
  const totalCount = Math.max(1, entries.reduce((sum, [, b]) => sum + Number(b.count || 0), 0));

  for (const [status, bucket] of entries) {
    const tr = element("tr");
    const stTd = element("td");
    stTd.append(statusBadge(status, enumLabel(status)));
    const cntTd = element("td", `${bucket.count} hóa đơn`);
    const amtTd = element("td", formatVND(bucket.amount));
    amtTd.style.fontWeight = "600";
    const barTd = element("td");
    const bar = element("progress");
    bar.max = totalCount;
    bar.value = bucket.count;
    bar.style.margin = "0";
    bar.style.minWidth = "120px";
    barTd.append(bar);
    tr.append(stTd, cntTd, amtTd, barTd);
    tbody.append(tr);
  }
  table.append(thead, tbody);
  wrap.append(table);
  section.append(wrap);
}
