import { allPages, element, formatDate, infoGrid, startPage, statusBadge } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderStudents(container, context, q = "") {
  const { section, loading } = startPage(container, "Quản lý sinh viên");
  const query = q ? `?search=${encodeURIComponent(q)}` : "";
  const students = await allPages(context.api, `/students${query}`);
  loading.remove();

  // Search bar card
  const searchForm = makeForm(
    [{ name: "q", label: "Tìm kiếm sinh viên (tên, mã SV, email)", value: q, required: false }],
    "Tìm kiếm",
    async (values) => renderStudents(container, context, values.q.trim()),
    context
  );
  section.append(searchForm);

  // Add student collapsible card
  const addBox = element("details");
  addBox.append(element("summary", "Thêm sinh viên mới"));
  addBox.append(
    makeForm(
      [
        { name: "email", label: "Email", type: "email" },
        { name: "password", label: "Mật khẩu", type: "password" },
        { name: "student_code", label: "Mã sinh viên" },
        { name: "full_name", label: "Họ và tên" },
        { name: "cccd", label: "Số CCCD" },
        { name: "date_of_birth", label: "Ngày sinh", type: "date" },
        { name: "gender", label: "Giới tính", choices: [["MALE", "Nam"], ["FEMALE", "Nữ"]] },
        { name: "phone_number", label: "Số điện thoại" },
        { name: "address", label: "Địa chỉ" },
        { name: "faculty", label: "Khoa" },
        { name: "class_name", label: "Lớp" },
        { name: "academic_year", label: "Khóa" },
      ],
      "Tạo hồ sơ",
      async (values) => {
        await context.api.request("/students", { method: "POST", body: values });
        await renderStudents(container, context, q);
      },
      context
    )
  );
  section.append(addBox);

  section.append(element("h2", `Danh sách sinh viên (${students.length})`));
  if (!students.length) {
    section.append(element("p", "Không tìm thấy sinh viên phù hợp."));
    return;
  }

  for (const s of students) {
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", s.full_name, "record-title"),
      element("div", `${s.student_code} · ${s.email || "—"}`, "record-sub mono")
    );
    const right = element("div", undefined, "actions");
    right.style.margin = "0";
    right.append(statusBadge("ACTIVE", enumLabel(s.gender)));
    head.append(left, right);

    card.append(
      head,
      infoGrid([
        ["Ngày sinh", formatDate(s.date_of_birth)],
        ["Số điện thoại", s.phone_number || s.phone],
        ["CCCD (ẩn)", s.cccd_masked || "—"],
        ["Khoa / Lớp", `${s.faculty || "—"} · ${s.class_name || "—"}`],
        ["Khóa", s.academic_year],
        ["Địa chỉ", s.address],
      ])
    );

    // Single-row actions: Chỉnh sửa thông tin | Xóa mềm
    const actionRow = element("div", undefined, "inline-action-row");
    const editBtn = element("button", "Chỉnh sửa thông tin", "action-tab-btn");
    editBtn.type = "button";
    const editPanel = element("div", undefined, "action-tab-panel");
    editPanel.hidden = true;
    editPanel.append(
      makeForm(
        [
          { name: "full_name", label: "Họ và tên", value: s.full_name || "" },
          { name: "phone_number", label: "Số điện thoại", value: s.phone_number || s.phone || "" },
          { name: "address", label: "Địa chỉ", value: s.address || "" },
          { name: "faculty", label: "Khoa", value: s.faculty || "" },
          { name: "class_name", label: "Lớp", value: s.class_name || "" },
          { name: "academic_year", label: "Khóa", value: s.academic_year || "" },
          { name: "reason", label: "Lý do chỉnh sửa" },
        ],
        "Lưu thay đổi",
        async (values) => {
          await context.api.request(`/students/${encodeURIComponent(s.id)}`, {
            method: "PATCH",
            body: { ...values, expected_version: s.version_id ?? s.version ?? 1 },
          });
          await renderStudents(container, context, q);
        },
        context
      )
    );
    editBtn.addEventListener("click", () => {
      const open = editPanel.hidden;
      editPanel.hidden = !open;
      editBtn.classList.toggle("active", open);
    });

    const delBtn = actionButton(
      "Xóa mềm",
      async () => {
        const reason = reasonFor(context, `Lý do xóa mềm sinh viên ${s.student_code}:`);
        if (!reason || !context.confirm("Xác nhận xóa mềm hồ sơ sinh viên này?")) return;
        await context.api.request(`/students/${encodeURIComponent(s.id)}`, {
          method: "DELETE",
          body: { expected_version: s.version_id ?? s.version ?? 1, reason },
        });
        await renderStudents(container, context, q);
      },
      context
    );
    delBtn.classList.add("btn-danger-ghost");

    actionRow.append(editBtn, delBtn);
    card.append(actionRow, editPanel);
    section.append(card);
  }
}
