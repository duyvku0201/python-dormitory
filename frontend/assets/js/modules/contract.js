import { allPages, element, failureMessage, feedback, startPage } from "./student-ui.js";
import { enumLabel } from "../localization.js";

export async function renderContract(container, context) {
  const { section, loading } = startPage(container, "Hợp đồng và phòng");
  const contracts = await allPages(context.api, "/contracts");
  loading.remove();
  if (!contracts.length) section.append(element("p", "Chưa có hợp đồng."));
  for (const contract of contracts) {
    const card = element("article", undefined, "record");
    card.append(
      element("h2", `Hợp đồng ${contract.id}`),
      element("p", `Trạng thái: ${enumLabel(contract.status)}`),
      element("p", contract.room
        ? `Phòng: ${contract.room.zone} / ${contract.room.floor} / ${contract.room.code}`
        : `Phòng: ${contract.current_room_id}`),
      element("p", `Thời gian: ${contract.starts_on} – ${contract.ends_on}`)
    );
    section.append(card);
    if (contract.status !== "ACTIVE") continue;
    if (contract.has_pending_transfer) {
      card.append(element("p", "Yêu cầu chuyển phòng đang chờ xét duyệt."));
      continue;
    }
    const { items } = await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/transfer-room-options`);
    if (!items.length) {
      card.append(element("p", "Hiện không có phòng phù hợp để yêu cầu chuyển."));
      continue;
    }
    const form = element("form");
    const roomLabel = element("label", "Phòng muốn chuyển đến");
    const room = element("select");
    room.id = `room-${contract.id}`;
    room.name = "target_room_id";
    roomLabel.htmlFor = room.id;
    room.required = true;
    for (const item of items) {
      const option = element("option", `${item.zone} / ${item.floor} / ${item.code} (${item.capacity} người)`);
      option.value = item.id;
      room.append(option);
    }
    const reasonLabel = element("label", "Lý do chuyển");
    const reason = element("textarea");
    reason.id = `reason-${contract.id}`;
    reason.name = "reason";
    reason.required = true;
    reasonLabel.htmlFor = reason.id;
    const submit = element("button", "Gửi yêu cầu chuyển", "button");
    submit.type = "submit";
    const result = feedback();
    form.append(roomLabel, room, reasonLabel, reason, submit, result.status, result.error);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!context.confirm("Gửi yêu cầu chuyển phòng để quản lý xét duyệt?")) return;
      submit.disabled = true;
      result.error.textContent = "";
      try {
        await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/transfer-requests`, {
          method: "POST",
          body: { target_room_id: room.value, expected_version: contract.version_id, reason: reason.value.trim() }
        });
        result.status.textContent = "Đã gửi yêu cầu chuyển phòng.";
      } catch (failure) {
        result.error.textContent = failureMessage(failure);
        submit.disabled = false;
      }
    });
    card.append(form);
  }
}
