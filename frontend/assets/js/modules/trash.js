import { element, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderTrash(container, context, entityType = "") {
  const { section, loading } = startPage(container, "Thùng rác");
  const query = entityType ? `?entity_type=${encodeURIComponent(entityType)}` : "";
  const { items } = await context.api.request(`/trash${query}`);
  loading.remove();
  section.append(makeForm([{
    name: "entity_type", label: "Loại dữ liệu", required: false, value: entityType,
    choices: [["", "Tất cả"], ["STUDENT", "Sinh viên"], ["ZONE", "Khu"],
      ["FLOOR", "Tầng"], ["ROOM", "Phòng"]]
  }], "Lọc", async (values) => renderTrash(container, context, values.entity_type), context));
  if (!items.length) section.append(element("p", "Thùng rác trống."));
  for (const item of items) {
    const card = element("article", undefined, "record");
    card.append(element("p", `${enumLabel(item.entity_type)}: ${item.label}`));
    card.append(actionButton("Khôi phục", async () => {
      const reason = reasonFor(context, "Lý do khôi phục:");
      if (!reason || !context.confirm("Khôi phục bản ghi này?")) return;
      const body = { reason };
      if (item.version_id !== null && item.version_id !== undefined) body.expected_version = item.version_id;
      await context.api.request(`/trash/${encodeURIComponent(item.entity_type)}/${encodeURIComponent(item.id)}/restore`, {
        method: "POST", body
      });
      await renderTrash(container, context, entityType);
    }, context));
    section.append(card);
  }
}
