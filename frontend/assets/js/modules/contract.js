import { allPages, element, failureMessage, feedback, formatDate, formatVND, infoGrid, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

function paymentSummary(invoices) {
  const active = (invoices || []).filter((i) => i.status !== "VOID");
  if (!active.length) return "Chưa có hóa đơn";
  const paid = active.filter((i) => i.status === "PAID");
  const paidTotal = paid.reduce((sum, i) => sum + Number(i.amount ?? 0), 0);
  if (paid.length === active.length) return `Đã thanh toán (${formatVND(paidTotal)})`;
  if (paid.length > 0) return `Thanh toán một phần (${paid.length}/${active.length} hóa đơn)`;
  return `Chưa thanh toán (0/${active.length} hóa đơn)`;
}

export async function renderContract(container, context) {
  const { section, loading } = startPage(container, "Hợp đồng và phòng");
  const [contracts, invoices] = await Promise.all([
    allPages(context.api, "/contracts"),
    allPages(context.api, "/invoices"),
  ]);
  loading.remove();

  const invoicesByContract = new Map();
  for (const inv of invoices) {
    if (!inv.contract_id) continue;
    const list = invoicesByContract.get(inv.contract_id) || [];
    list.push(inv);
    invoicesByContract.set(inv.contract_id, list);
  }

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
        ["Thanh toán", paymentSummary(invoicesByContract.get(contract.id))],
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
        const opt = element("option", `${r.code} (${r.capacity} chỗ)`);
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
