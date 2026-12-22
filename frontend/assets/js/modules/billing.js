import { allPages, element, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

function isoDateTime(value) {
  const date = new Date(value);
  if (!value || Number.isNaN(date.getTime())) throw new Error("Ngày giờ không hợp lệ.");
  return date.toISOString();
}

export async function renderBilling(container, context) {
  const { section, loading } = startPage(container, "Điện, hóa đơn và thanh toán");
  const [invoices, rooms, periods, restrictions, floors, zones, students, contracts] = await Promise.all([
    allPages(context.api, "/invoices"), allPages(context.api, "/rooms"),
    allPages(context.api, "/periods"), context.api.request("/restrictions?status=ACTIVE"),
    allPages(context.api, "/floors"), allPages(context.api, "/zones"),
    allPages(context.api, "/students"), allPages(context.api, "/contracts")
  ]);
  loading.remove();
  const refresh = () => renderBilling(container, context);
  const zoneNames = new Map(zones.map((zone) => [zone.id, zone.code]));
  const floorNames = new Map(floors.map((floor) => [floor.id, `${zoneNames.get(floor.zone_id) || floor.zone_id} / ${floor.code}`]));
  if (context.auth.user.role === "MANAGER") {
    section.append(element("h2", "Tạo hóa đơn thủ công"));
    section.append(makeForm([
      { name: "type", label: "Loại hóa đơn", choices: [["ROOM_RENT", "Tiền phòng"], ["WATER", "Nước"], ["FEE", "Phí"], ["ELECTRICITY", "Điện"]] },
      { name: "student_id", label: "Sinh viên", choices: [["", "Chọn sinh viên"], ...students.map((student) => [student.id, `${student.student_code} – ${student.full_name}`])] },
      { name: "contract_id", label: "Hợp đồng", choices: [["", "Không gắn hợp đồng"], ...contracts.map((contract) => [contract.id, `${contract.id} · ${enumLabel(contract.status)}`])], required: false },
      { name: "period_start", label: "Từ ngày", type: "date" },
      { name: "period_end", label: "Đến ngày", type: "date" },
      { name: "amount", label: "Số tiền", type: "number", step: "0.01" },
      { name: "due_at", label: "Hạn thanh toán", type: "datetime-local" },
      { name: "reason", label: "Lý do", type: "textarea" }
    ], "Tạo hóa đơn", async (values) => {
      if (!values.reason.trim()) throw new Error("Vui lòng nhập lý do.");
      if (values.period_end < values.period_start) throw new Error("Ngày kết thúc phải sau ngày bắt đầu.");
      if (!context.confirm(`Tạo hóa đơn ${enumLabel(values.type)} với số tiền ${values.amount}?`)) return;
      const body = {
        type: values.type,
        student_id: values.student_id || null,
        contract_id: values.contract_id || null,
        period_start: values.period_start,
        period_end: values.period_end,
        amount: values.amount,
        due_at: isoDateTime(values.due_at),
        reason: values.reason.trim()
      };
      await context.api.request("/invoices", { method: "POST", body });
      await refresh();
    }, context, "create-invoice"));
  }
  section.append(element("h2", "Ghi chỉ số điện"));
  if (!rooms.length || !periods.length) section.append(element("p", "Cần có phòng và kỳ nội trú."));
  else section.append(makeForm([
    { name: "room_id", label: "Phòng", choices: [["", "Chọn phòng"], ...rooms.map((room) => [room.id, `${floorNames.get(room.floor_id) || room.floor_id} / ${room.code}`])] },
    { name: "stay_period_id", label: "Kỳ nội trú", choices: [["", "Chọn kỳ"], ...periods.map((period) => [period.id, period.name])] },
    { name: "billing_month", label: "Tháng tính phí (ngày đầu tháng)", type: "date" },
    { name: "start_kwh", label: "Chỉ số đầu", type: "number", step: "1" },
    { name: "end_kwh", label: "Chỉ số cuối", type: "number", step: "1" },
    { name: "due_at", label: "Hạn thanh toán", type: "datetime-local" }
  ], "Ghi chỉ số và lập hóa đơn", async (values) => {
    if (!context.confirm("Ghi chỉ số và lập hóa đơn theo tính toán của máy chủ?")) return;
    const { room_id, ...data } = values;
    await context.api.request(`/rooms/${encodeURIComponent(room_id)}/meter-readings`, {
      method: "POST", body: { ...data, start_kwh: Number(data.start_kwh), end_kwh: Number(data.end_kwh), due_at: isoDateTime(data.due_at) }
    });
    await refresh();
  }, context, "record-meter"));
  section.append(element("h2", "Hóa đơn"));
  if (!invoices.length) section.append(element("p", "Không có hóa đơn."));
  for (const invoice of invoices) {
    const card = element("article", undefined, "record");
    card.append(element("h3", `Hóa đơn ${invoice.id}`),
      element("p", `${enumLabel(invoice.type)} · ${enumLabel(invoice.status)} · Số tiền: ${invoice.amount} · Hạn: ${invoice.due_at || "—"}`));
    if (invoice.paid_at) card.append(element("p", `Đã thanh toán: ${invoice.paid_at}`));
    if (context.auth.user.role === "MANAGER" && ["UNPAID", "OVERDUE"].includes(invoice.status)) {
      card.append(makeForm([{ name: "paid_at", label: "Ngày giờ thanh toán đủ", type: "datetime-local" }],
        "Ghi nhận thanh toán đủ", async (values) => {
          if (!context.confirm(`Xác nhận đã thanh toán toàn bộ ${invoice.amount}?`)) return;
          await context.api.request(`/invoices/${encodeURIComponent(invoice.id)}/record-payment`, {
            method: "POST", body: { paid_at: isoDateTime(values.paid_at), expected_version: invoice.version_id }
          });
          await refresh();
        }, context, "record-payment"));
      card.append(makeForm([
        { name: "kind", label: "Loại điều chỉnh", choices: [["CHARGE", "Cộng phí"], ["REFUND", "Hoàn tiền"]] },
        { name: "amount", label: "Số tiền", type: "number", step: "0.01" },
        { name: "reason", label: "Lý do", type: "textarea" }
      ], "Điều chỉnh hóa đơn", async (values) => {
        if (!values.reason.trim()) throw new Error("Vui lòng nhập lý do.");
        if (!context.confirm("Điều chỉnh hóa đơn theo số tiền đã nhập?")) return;
        await context.api.request(`/invoices/${encodeURIComponent(invoice.id)}/adjust`, {
          method: "POST", body: { kind: values.kind, amount: values.amount, reason: values.reason.trim() }
        });
        await refresh();
      }, context, "adjust-invoice"));
      card.append(actionButton("Vô hiệu hóa đơn", async () => {
        const reason = reasonFor(context, "Lý do vô hiệu hóa hóa đơn:");
        if (!reason || !context.confirm("Vô hiệu hóa hóa đơn chưa thanh toán này?")) return;
        await context.api.request(`/invoices/${encodeURIComponent(invoice.id)}/void`, {
          method: "POST", body: { expected_version: invoice.version_id, reason }
        });
        await refresh();
      }, context, "void-invoice"));
    }
    if (context.auth.user.role === "MANAGER" && invoice.status === "PAID" && restrictions.items.some((restriction) => restriction.source_invoice_id === invoice.id)) {
      card.append(actionButton("Gỡ hạn chế", async () => {
        const reason = reasonFor(context, "Lý do gỡ hạn chế:");
        if (!reason || !context.confirm("Gỡ hạn chế liên quan đến hóa đơn này?")) return;
        await context.api.request(`/invoices/${encodeURIComponent(invoice.id)}/release-restrictions`, { method: "POST", body: { reason } });
        await refresh();
      }, context));
    }
    section.append(card);
  }
}
