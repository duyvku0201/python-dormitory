import { element, fetchPage, infoGrid, paginationControls, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor } from "./manager-ui.js";

const PAGE_SIZE = 20;

export async function renderStudents(container, context, q = "", page = 1) {
  const { section, loading } = startPage(container, "Quản lý sinh viên");
  const query = q ? `?search=${encodeURIComponent(q)}` : "";
  const { items: students, total, page: currentPage, pageSize } = await fetchPage(
    context.api,
    `/students${query}`,
    page,
    PAGE_SIZE
  );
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
        { name: "user_id", label: "Mã tài khoản (user_id)" },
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

  section.append(element("h2", `Danh sách sinh viên (${total})`));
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
      element("div", s.student_code, "record-sub mono")
    );
    head.append(left);

    card.append(
      head,
      infoGrid([
        ["Số điện thoại", s.phone_number],
        ["CCCD (ẩn)", s.cccd || "—"],
        ["Địa chỉ", s.address],
      ])
    );

    // Single-row actions: Chỉnh sửa thông tin | Xóa mềm
    const actionRow = element("div", undefined, "inline-action-row");
    const editBtn = element("button", "Chỉnh sửa thông tin", "action-tab-btn");
    editBtn.type = "button";
    const editPanel = element("div", undefined, "action-tab-panel");
    editPanel.hidden = true;
    let editLoaded = false;
    editBtn.addEventListener("click", async () => {
      const open = editPanel.hidden;
      editPanel.hidden = !open;
      editBtn.classList.toggle("active", open);
      if (open && !editLoaded) {
        editLoaded = true;
        const { student: detail } = await context.api.request(`/students/${encodeURIComponent(s.id)}`);
        editPanel.replaceChildren(
          makeForm(
            [
              { name: "full_name", label: "Họ và tên", value: detail.full_name || "" },
              { name: "phone_number", label: "Số điện thoại", value: detail.phone_number || "" },
              { name: "address", label: "Địa chỉ", value: detail.address || "" },
              { name: "faculty", label: "Khoa", value: detail.faculty || "" },
              { name: "class_name", label: "Lớp", value: detail.class_name || "" },
              { name: "academic_year", label: "Khóa", value: detail.academic_year || "" },
              { name: "reason", label: "Lý do chỉnh sửa" },
            ],
            "Lưu thay đổi",
            async (values) => {
              await context.api.request(`/students/${encodeURIComponent(s.id)}`, {
                method: "PATCH",
                body: { ...values, expected_version: detail.version_id },
              });
              await renderStudents(container, context, q);
            },
            context
          )
        );
      }
    });

    const delBtn = actionButton(
      "Xóa mềm",
      async () => {
        const reason = reasonFor(context, `Lý do xóa mềm sinh viên ${s.student_code}:`);
        if (!reason || !context.confirm("Xác nhận xóa mềm hồ sơ sinh viên này?")) return;
        await context.api.request(`/students/${encodeURIComponent(s.id)}`, {
          method: "DELETE",
          body: { expected_version: s.version_id, reason },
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
  section.append(
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderStudents(container, context, q, nextPage),
    })
  );
}
