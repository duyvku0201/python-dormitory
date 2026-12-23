import { allPages, element, failureMessage, feedback, formatDate, infoGrid, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

export async function renderContract(container, context) {
  const { section, loading } = startPage(container, "Hợp đồng và phòng");
  const contracts = await allPages(context.api, "/contracts");
  loading.remove();

  if (!contracts.length) {
    section.append(element("p", "Bạn chưa có hợp đồng lưu trú nào."));
    return;
  }

  for (const contract of contracts) {
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h2", `Phòng ${contract.room_code || contract.room_id || "—"}`, "record-title"),
      element("div", `Mã hợp đồng: ${contract.id}`, "record-sub mono")
    );
    head.append(headLeftWrap(left), statusBadge(contract.status, enumLabel(contract.status)));
    card.append(
      head,
      infoGrid([
        ["Mã đơn liên kết", contract.application_id],
        ["Kỳ nội trú", contract.period_id],
        ["Ngày bắt đầu", formatDate(contract.start_date)],
        ["Ngày kết thúc", formatDate(contract.end_date)],
        ["Ngày duyệt", formatDate(contract.approved_at)],
      ])
    );

    if (["ACTIVE", "PENDING_PAYMENT"].includes(contract.status)) {
      const box = element("details");
      box.append(element("summary", "Gửi yêu cầu chuyển phòng"));
      const form = element("form");
      const { items: rooms } = await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/transfer-room-options`);

      const roomLabel = element("label", "Phòng đích mong muốn");
      const roomSelect = element("select");
      roomSelect.name = "to_room_id";
      roomSelect.required = true;
      for (const r of rooms || []) {
        const opt = element("option", `${r.code} (${r.capacity} chỗ · còn ${Math.max(0, r.capacity - (r.occupied_beds || 0) - (r.reserved_beds || 0))})`);
        opt.value = r.id;
        roomSelect.append(opt);
      }
      roomLabel.append(roomSelect);

      const reasonLabel = element("label", "Lý do chuyển phòng");
      const reasonInput = element("input");
      reasonInput.name = "reason";
      reasonInput.required = true;
      reasonInput.placeholder = "Trình bày ngắn gọn lý do";
      reasonLabel.append(reasonInput);

      const submit = element("button", "Gửi yêu cầu", "button");
      submit.type = "submit";
      const fb = feedback();
      form.append(roomLabel, reasonLabel, submit, fb.status, fb.error);
      box.append(form);

      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        fb.status.textContent = "";
        fb.error.textContent = "";
        submit.disabled = true;
        try {
          await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/transfer-requests`, {
            method: "POST",
            body: { to_room_id: roomSelect.value, reason: reasonInput.value.trim() },
          });
          fb.status.className = "success";
          fb.status.textContent = "Đã gửi yêu cầu chuyển phòng, vui lòng chờ Quản lý xét duyệt.";
          form.reset();
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        } finally {
          submit.disabled = false;
        }
      });

      card.append(box);
    }
    section.append(card);
  }
}

function headLeftWrap(node) { return node; }
