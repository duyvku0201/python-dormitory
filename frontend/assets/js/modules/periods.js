import { allPages, element, startPage } from "./student-ui.js";
import { makeForm } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const periodStatuses = [["DRAFT", "Nháp"], ["OPEN", "Mở đăng ký"], ["CLOSED", "Đã đóng"]];

function periodFields(period = {}) {
  return [
    { name: "name", label: "Tên kỳ", value: period.name },
    { name: "starts_on", label: "Ngày bắt đầu", type: "date", value: period.starts_on },
    { name: "ends_on", label: "Ngày kết thúc", type: "date", value: period.ends_on },
    { name: "room_total_price", label: "Giá phòng mỗi kỳ", type: "number", step: "0.01", value: period.room_total_price },
    { name: "water_fee_per_student", label: "Phí nước mỗi sinh viên", type: "number", step: "0.01", value: period.water_fee_per_student },
    { name: "status", label: "Trạng thái", choices: periodStatuses, value: period.status || "DRAFT" }
  ];
}

export async function renderPeriods(container, context, search = "", status = "") {
  const { section, loading } = startPage(container, "Quản lý kỳ nội trú");
  const query = new URLSearchParams();
  if (search) query.set("search", search);
  if (status) query.set("status", status);
  const periods = await allPages(context.api, `/periods?${query}`);
  loading.remove();
  const refresh = () => renderPeriods(container, context, search, status);
  section.append(makeForm([
    { name: "search", label: "Tìm kỳ", required: false, value: search },
    { name: "status", label: "Trạng thái", choices: [["", "Tất cả"], ...periodStatuses], value: status, required: false }
  ], "Tìm kiếm", async (values) => renderPeriods(container, context, values.search.trim(), values.status), context));
  const create = element("details");
  create.append(element("summary", "Thêm kỳ"), makeForm(periodFields(), "Tạo kỳ", async (values) => {
    await context.api.request("/periods", { method: "POST", body: values });
    await refresh();
  }, context, "create-period"));
  section.append(create);
  if (!periods.length) section.append(element("p", "Không có kỳ phù hợp."));
  for (const period of periods) {
    const card = element("article", undefined, "record");
    card.append(element("h2", period.name), element("p", `${period.starts_on} – ${period.ends_on} · ${enumLabel(period.status)}`));
    const edit = element("details");
    edit.append(element("summary", "Chỉnh sửa kỳ"), makeForm([
      ...periodFields(period), { name: "reason", label: "Lý do thay đổi", type: "textarea" }
    ], "Lưu kỳ", async (values) => {
      if (!context.confirm("Cập nhật kỳ nội trú?")) return;
      await context.api.request(`/periods/${encodeURIComponent(period.id)}`, { method: "PATCH", body: values });
      await refresh();
    }, context));
    card.append(edit);
    const tariffs = await context.api.request(`/periods/${encodeURIComponent(period.id)}/tariffs`);
    const tariffDetails = element("details");
    tariffDetails.append(element("summary", "Đơn giá điện"));
    if (!tariffs.items.length) tariffDetails.append(element("p", "Chưa có đơn giá điện."));
    for (const tariff of tariffs.items) {
      tariffDetails.append(element("p", `${tariff.effective_month}: ${tariff.unit_price}`));
    }
    tariffDetails.append(makeForm([
      { name: "effective_month", label: "Tháng hiệu lực (ngày đầu tháng)", type: "date" },
      { name: "unit_price", label: "Đơn giá điện", type: "number", step: "0.01" }
    ], "Thêm đơn giá", async (values) => {
      if (!context.confirm("Thêm đơn giá điện mới?")) return;
      await context.api.request(`/periods/${encodeURIComponent(period.id)}/tariffs`, { method: "POST", body: values });
      await refresh();
    }, context));
    card.append(tariffDetails);
    section.append(card);
  }
}
