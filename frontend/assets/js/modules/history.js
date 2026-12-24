import { element, fetchPage, formatDate, formatVND, infoGrid, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const TYPE_PATHS = {
  student: "/students",
  room: "/rooms",
  application: "/applications",
  contract: "/contracts",
  invoice: "/invoices",
};

const TYPE_CHOICES = [
  ["student", "Sinh viên"],
  ["room", "Phòng"],
  ["application", "Đơn nội trú"],
  ["contract", "Hợp đồng"],
  ["invoice", "Hóa đơn"],
];

function recordLabel(type, item) {
  if (type === "student") return `${item.student_code} – ${item.full_name}`;
  if (type === "room") return `Phòng ${item.code}`;
  if (type === "application") return `Đơn · ${item.student?.full_name || item.stay_period_name || item.id}`;
  if (type === "invoice") return `${enumLabel(item.type)} · ${formatVND(item.amount)}`;
  return `Hợp đồng · ${item.id}`;
}

export async function renderHistory(container, context, selectedType = "student", page = 1) {
  const { section, loading } = startPage(container, "Lịch sử phiên bản");
  const { items: records, total, page: currentPage, pageSize } = await fetchPage(
    context.api,
    TYPE_PATHS[selectedType],
    page,
    20
  );
  loading.remove();

  const versionsBox = element("div");

  async function loadVersions(type, targetId, versionPage = 1) {
    versionsBox.replaceChildren(element("p", "Đang tải lịch sử phiên bản..."));
    const path = `/history/${encodeURIComponent(type)}/${encodeURIComponent(targetId)}`;
    const result = await context.api.request(`${path}/versions?page=${versionPage}&page_size=20`);
    const versions = Array.isArray(result.items) ? result.items : [];
    const vTotal = Number.isInteger(result.total) ? result.total : versions.length;
    const currentVersion = result.current_version;

    versionsBox.replaceChildren(element("h2", `Các phiên bản của ${enumLabel(type)} · ${targetId}`));
    if (!versions.length) {
      versionsBox.append(element("p", "Chưa có bản ghi phiên bản nào."));
      return;
    }
    for (const v of versions) {
      const versionNo = v.version_no;
      const card = element("article", undefined, "record");
      const head = element("div", undefined, "record-head");
      head.append(
        element("h3", `Phiên bản v${versionNo}`, "record-title"),
        statusBadge("INFO", formatDate(v.created_at))
      );
      card.append(
        head,
        infoGrid([
          ["Người thực hiện", v.actor_id || "—"],
          ["Lý do thay đổi", v.reason || "—"],
        ])
      );
      const actions = element("div", undefined, "record-actions");
      actions.append(
        actionButton("Khôi phục phiên bản này", async () => {
          const reason = reasonFor(context, "Nhập lý do khôi phục phiên bản:");
          if (!reason) return;
          await context.api.request(`${path}/restore`, {
            method: "POST",
            body: {
              version_no: versionNo,
              expected_version: currentVersion ?? versionNo,
              reason,
            },
          });
          await loadVersions(type, targetId, 1);
          versionsBox.prepend(element("p", "Đã khôi phục thành phiên bản mới.", "success"));
        }, context)
      );
      card.append(actions);
      versionsBox.append(card);
    }
    versionsBox.append(
      paginationControls({
        page: versionPage,
        pageSize: 20,
        total: vTotal,
        onPageChange: (nextPage) => loadVersions(type, targetId, nextPage),
      })
    );
    versionsBox.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  section.append(
    makeForm(
      [
        { name: "type", label: "Loại thực thể", value: selectedType, choices: TYPE_CHOICES },
        { name: "record_id", label: "Mã bản ghi (tùy chọn)", required: false },
      ],
      "Lọc / Tra cứu",
      async (values) => {
        const directId = values.record_id?.trim();
        if (directId) {
          await loadVersions(values.type, directId, 1);
          return;
        }
        await renderHistory(container, context, values.type, 1);
      },
      context
    )
  );

  section.append(element("h2", `Danh sách ${enumLabel(selectedType)} (${total})`));
  if (!records.length) {
    section.append(element("p", "Chưa có bản ghi nào."));
  } else {
    for (const item of records) {
      const card = element("article", undefined, "record");
      const head = element("div", undefined, "record-head");
      const left = element("div");
      left.append(
        element("h3", recordLabel(selectedType, item), "record-title"),
        element("div", `Mã: ${item.id}`, "record-sub mono")
      );
      const right = element("div");
      if (item.status) {
        right.append(statusBadge(item.status, enumLabel(item.status)));
      }
      head.append(left, right);

      const actions = element("div", undefined, "record-actions");
      const viewBtn = element("button", "Xem lịch sử", "button button-secondary");
      viewBtn.type = "button";
      viewBtn.addEventListener("click", () => loadVersions(selectedType, item.id, 1));
      actions.append(viewBtn);

      card.append(head, actions);
      section.append(card);
    }
    section.append(
      paginationControls({
        page: currentPage,
        pageSize,
        total,
        onPageChange: (nextPage) => renderHistory(container, context, selectedType, nextPage),
      })
    );
  }

  section.append(versionsBox);
}

export async function renderAudit(container, context, actionFilter = "", page = 1) {
  const { section, loading } = startPage(container, "Nhật ký kiểm toán");
  const query = actionFilter ? `action=${encodeURIComponent(actionFilter)}` : "";
  const { items: events, total, page: currentPage, pageSize } = await fetchPage(
    context.api,
    `/audit-events${query ? `?${query}` : ""}`,
    page,
    20
  );
  loading.remove();

  section.append(
    makeForm(
      [{ name: "action", label: "Lọc theo mã hành động", value: actionFilter, required: false }],
      "Lọc nhật ký",
      async (values) => renderAudit(container, context, values.action.trim()),
      context
    )
  );

  section.append(element("h2", `Sự kiện kiểm toán (${total})`));
  if (!events.length) {
    section.append(element("p", "Chưa có sự kiện kiểm toán nào."));
    return;
  }

  const wrap = element("div", undefined, "table-wrap");
  const table = element("table");
  const thead = element("thead");
  const hr = element("tr");
  for (const h of ["Hành động", "Thực thể", "Mã", "Người thực hiện", "Lý do", "Thời gian"]) {
    hr.append(element("th", h));
  }
  thead.append(hr);
  const tbody = element("tbody");

  for (const ev of events) {
    const tr = element("tr");
    const actTd = element("td");
    actTd.append(statusBadge("INFO", ev.action));
    tr.append(
      actTd,
      element("td", enumLabel(ev.entity_type || "—")),
      element("td", ev.record_id || "—", "mono"),
      element("td", ev.actor_id || "—", "mono"),
      element("td", ev.reason || "—"),
      element("td", formatDate(ev.occurred_at))
    );
    tbody.append(tr);
  }
  table.append(thead, tbody);
  wrap.append(table);
  section.append(
    wrap,
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderAudit(container, context, actionFilter, nextPage),
    })
  );
}
