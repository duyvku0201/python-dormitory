import { allPages, element, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

function details(title, form) {
  const wrapper = element("details");
  wrapper.append(element("summary", title), form);
  return wrapper;
}

export async function renderManagerContracts(container, context) {
  const { section, loading } = startPage(container, "Quản lý hợp đồng");
  const [contracts, transfers, rooms, floors, zones, students] = await Promise.all([
    allPages(context.api, "/contracts"), allPages(context.api, "/transfer-requests?status=PENDING"),
    allPages(context.api, "/rooms"), allPages(context.api, "/floors"),
    allPages(context.api, "/zones"), allPages(context.api, "/students")
  ]);
  loading.remove();
  const refresh = () => renderManagerContracts(container, context);
  const refreshWithAdjustment = async (adjustment) => {
    await refresh();
    const message = element("p", adjustment
      ? `Điều chỉnh từ máy chủ: ${enumLabel(adjustment.kind)} · ${adjustment.amount} · ${enumLabel(adjustment.status)}`
      : "Không phát sinh điều chỉnh tài chính.");
    message.setAttribute("role", "status");
    container.prepend(message);
  };
  const byId = new Map(contracts.map((contract) => [contract.id, contract]));
  const zoneNames = new Map(zones.map((zone) => [zone.id, zone.code]));
  const floorNames = new Map(floors.map((floor) => [floor.id, `${zoneNames.get(floor.zone_id) || floor.zone_id} / ${floor.code}`]));
  const roomNames = new Map(rooms.map((room) => [room.id, `${floorNames.get(room.floor_id) || room.floor_id} / ${room.code}`]));
  const studentNames = new Map(students.map((student) => [student.id, `${student.student_code} – ${student.full_name}`]));
  section.append(element("h2", "Yêu cầu chuyển phòng"));
  if (!transfers.length) section.append(element("p", "Không có yêu cầu đang chờ."));
  for (const transfer of transfers) {
    const card = element("article", undefined, "record");
    const contract = byId.get(transfer.contract_id);
    card.append(element("p", `Hợp đồng ${transfer.contract_id} · Sinh viên: ${studentNames.get(contract?.student_id) || "Không tìm thấy hồ sơ"} · Phòng ${roomNames.get(transfer.from_room_id) || transfer.from_room_id} → ${roomNames.get(transfer.to_room_id) || transfer.to_room_id}`),
      element("p", `Lý do sinh viên: ${transfer.reason}`));
    if (!contract) {
      card.append(element("p", "Không tìm thấy hợp đồng; hãy tải lại dữ liệu."));
    } else {
      for (const [action, label] of [["approve", "Duyệt chuyển phòng"], ["reject", "Từ chối chuyển phòng"]]) {
        card.append(actionButton(label, async () => {
          const reason = reasonFor(context, "Lý do quyết định:");
          if (!reason || !context.confirm(`${label}?`)) return;
          const result = await context.api.request(`/transfer-requests/${encodeURIComponent(transfer.id)}/${action}`, {
            method: "POST", body: { expected_version: contract.version_id, reason }
          });
          if (action === "approve") await refreshWithAdjustment(result.adjustment);
          else await refresh();
        }, context));
      }
    }
    section.append(card);
  }
  section.append(element("h2", "Hợp đồng"));
  if (!contracts.length) section.append(element("p", "Không có hợp đồng."));
  for (const contract of contracts) {
    const card = element("article", undefined, "record");
    card.append(element("h3", `Hợp đồng ${contract.id}`), element("p", `Sinh viên: ${studentNames.get(contract.student_id) || contract.student_id}`),
      element("p", `${enumLabel(contract.status)} · ${contract.room.zone} / ${contract.room.floor} / ${contract.room.code} · ${contract.starts_on} – ${contract.ends_on}`));
    if (contract.status === "PENDING_PAYMENT") {
      card.append(element("p", "Chỉ xác nhận hủy khi quá hạn bảy ngày; hệ thống sẽ kiểm tra điều kiện."));
      card.append(actionButton("Xác nhận hủy chưa thanh toán", async () => {
        const reason = reasonFor(context, "Lý do xác nhận hủy:");
        if (!reason || !context.confirm("Xác nhận hủy hợp đồng chưa thanh toán sau bảy ngày?")) return;
        const { application } = await context.api.request(`/applications/${encodeURIComponent(contract.application_id)}`);
        await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/confirm-cancel`, {
          method: "POST", body: { expected_version: contract.version_id, application_expected_version: application.version_id, reason }
        });
        await refresh();
      }, context));
    }
    if (contract.status === "ACTIVE") {
      card.append(details("Trả phòng sớm", makeForm([
        { name: "effective_on", label: "Ngày trả phòng", type: "date" },
        { name: "closing_meter_kwh", label: "Chỉ số điện cuối", type: "number", step: "1" },
        { name: "reason", label: "Lý do", type: "textarea" }
      ], "Xác nhận trả phòng", async (values) => {
        if (!values.reason.trim()) throw new Error("Vui lòng nhập lý do.");
        if (!context.confirm("Xác nhận trả phòng và lập điều chỉnh theo kết quả máy chủ?")) return;
        const result = await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/checkout`, {
          method: "POST", body: { ...values, reason: values.reason.trim(), closing_meter_kwh: Number(values.closing_meter_kwh), expected_version: contract.version_id }
        });
        await refreshWithAdjustment(result.adjustment);
      }, context)));
      card.append(details("Chấm dứt hợp đồng", makeForm([
        { name: "effective_on", label: "Ngày chấm dứt", type: "date" },
        { name: "termination_type", label: "Loại", choices: [["EXPIRED", "Hết hạn"], ["VIOLATION", "Vi phạm"]] },
        { name: "reason", label: "Lý do", type: "textarea" }
      ], "Xác nhận chấm dứt", async (values) => {
        if (!values.reason.trim()) throw new Error("Vui lòng nhập lý do.");
        if (!context.confirm("Xác nhận chấm dứt hợp đồng?")) return;
        await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/terminate`, {
          method: "POST", body: { ...values, reason: values.reason.trim(), expected_version: contract.version_id }
        });
        await refresh();
      }, context)));
    }
    section.append(card);
  }
}
