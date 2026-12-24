import { allPages, element, fetchPage, formatDate, infoGrid, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const TYPE_PATHS = {
  student: "/students",
  room: "/rooms",
  application: "/applications",
  contract: "/contracts",
  invoice: "/invoices",
};

export async function renderHistory(container, context) {
  const { section, loading } = startPage(container, "Lịch sử phiên bản");
  loading.remove();

  const resultsBox = element("div");
  section.append(
    makeForm(
      [
        {
          name: "type",
          label: "Loại thực thể",
          choices: [
            ["student", "Sinh viên"],
            ["room", "Phòng"],
            ["application", "Đơn nội trú"],
            ["contract", "Hợp đồng"],
            ["invoice", "Hóa đơn"],
          ],
        },
        { name: "record_id", label: "Mã bản ghi (để trống xem gợi ý)", required: false },
      ],
      "Tra cứu lịch sử",
      async (values) => {
        resultsBox.replaceChildren();
        let targetId = values.record_id?.trim();
        if (!targetId) {
          const items = await allPages(context.api, TYPE_PATHS[values.type]);
          targetId = items[0]?.id;
        }
        if (!targetId) {
          resultsBox.append(element("p", "Không tìm thấy bản ghi để tra cứu."));
          return;
        }
        const path = `/history/${encodeURIComponent(values.type)}/${encodeURIComponent(targetId)}`;
        const { items: versions, current_version: currentVersion } = await context.api.request(`${path}/versions?page=1&page_size=100`);
        resultsBox.append(element("h2", `Các phiên bản của ${enumLabel(values.type)} · ${targetId}`));
        if (!versions?.length) {
          resultsBox.append(element("p", "Chưa có bản ghi phiên bản nào."));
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
              resultsBox.prepend(element("p", "Đã khôi phục thành phiên bản mới.", "success"));
            }, context)
          );
          card.append(actions);
          resultsBox.append(card);
        }
      },
      context
    ),
    resultsBox
  );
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
