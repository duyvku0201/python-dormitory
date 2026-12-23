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
    const roomLabel = contract.room?.code || contract.current_room_id || "—";
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h2", `Phòng ${roomLabel}`, "record-title"),
      element("div", `Mã hợp đồng: ${contract.id}`, "record-sub mono")
    );
    head.append(left, statusBadge(contract.status, enumLabel(contract.status)));
    card.append(
      head,
      infoGrid([
        ["Mã đơn liên kết", contract.application_id],
        ["Kỳ nội trú", contract.stay_period_id],
        ["Ngày bắt đầu", formatDate(contract.starts_on)],
        ["Ngày kết thúc", formatDate(contract.ends_on)],
        ["Phiên bản", contract.version_id ?? "—"],
      ])
    );

    if (contract.status === "ACTIVE") {
      const box = element("details");
      box.append(element("summary", "Gửi yêu cầu chuyển phòng"));
      const form = element("form");
      const { items: rooms } = await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/transfer-room-options`);

      const roomLabelEl = element("label", "Phòng đích mong muốn");
      const roomSelect = element("select");
      roomSelect.name = "target_room_id";
      roomSelect.required = true;
      for (const r of rooms || []) {
        const occ = Number(r.occupancy ?? 0);
        const opt = element("option", `${r.code} (${occ}/${r.capacity} chỗ)`);
        opt.value = r.id;
        roomSelect.append(opt);
      }
      roomLabelEl.append(roomSelect);

      const reasonLabel = element("label", "Lý do chuyển phòng");
      const reasonInput = element("input");
      reasonInput.name = "reason";
      reasonInput.required = true;
      reasonInput.placeholder = "Trình bày ngắn gọn lý do";
      reasonLabel.append(reasonInput);

      const submit = element("button", "Gửi yêu cầu", "button");
      submit.type = "submit";
      const fb = feedback();
      form.append(roomLabelEl, reasonLabel, submit, fb.status, fb.error);
      box.append(form);

      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        fb.status.textContent = "";
        fb.error.textContent = "";
        submit.disabled = true;
        try {
          await context.api.request(`/contracts/${encodeURIComponent(contract.id)}/transfer-requests`, {
            method: "POST",
            body: {
              expected_version: contract.version_id,
              target_room_id: roomSelect.value,
              reason: reasonInput.value.trim(),
            },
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
