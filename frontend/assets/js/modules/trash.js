import { element, fetchPage, formatDate, infoGrid, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

export async function renderTrash(container, context, filterType = "", page = 1) {
  const { section, loading } = startPage(container, "Thùng rác dữ liệu");
  const query = filterType ? `?entity_type=${encodeURIComponent(filterType)}` : "";
  const { items, total, page: currentPage, pageSize } = await fetchPage(
    context.api,
    `/trash${query}`,
    page,
    PAGE_SIZE
  );
  loading.remove();

  section.append(
    makeForm(
      [
        {
          name: "entity_type",
          label: "Loại dữ liệu",
          value: filterType,
          required: false,
          choices: [
            ["", "Tất cả"],
            ["student", "Sinh viên"],
            ["zone", "Khu"],
            ["floor", "Tầng"],
            ["room", "Phòng"],
          ],
        },
      ],
      "Lọc thùng rác",
      async (values) => renderTrash(container, context, values.entity_type),
      context
    )
  );

  section.append(element("h2", `Bản ghi đã xóa mềm (${total})`));
  if (!items?.length) {
    section.append(element("p", "Thùng rác hiện đang trống."));
    return;
  }

  for (const item of items) {
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", item.label || item.id, "record-title"),
      element("div", `Mã: ${item.id}`, "record-sub mono")
    );
    head.append(left, statusBadge("CANCELLED", enumLabel(item.entity_type)));

    card.append(
      head,
      infoGrid([
        ["Ngày xóa", formatDate(item.deleted_at)],
      ])
    );

    const actions = element("div", undefined, "record-actions");
    actions.append(
      actionButton("Khôi phục dữ liệu", async () => {
        const reason = reasonFor(context, "Nhập lý do khôi phục:");
        if (!reason) return;
        const body = { reason };
        if (item.version_id !== null && item.version_id !== undefined) {
          body.expected_version = item.version_id;
        }
        await context.api.request(`/trash/${encodeURIComponent(item.entity_type)}/${encodeURIComponent(item.id)}/restore`, {
          method: "POST",
          body,
        });
        await renderTrash(container, context, filterType);
      }, context)
    );
    card.append(actions);
    section.append(card);
  }
  section.append(
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderTrash(container, context, filterType, nextPage),
    })
  );
}
