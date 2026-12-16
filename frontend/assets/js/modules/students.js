import { allPages, element, startPage } from "./student-ui.js";
import { actionButton, makeForm, reasonFor, showError } from "./manager-ui.js";

const genders = [["FEMALE", "Nữ"], ["MALE", "Nam"]];

function studentFields(student = {}, includeCreation = false) {
  const fields = [
    { name: "student_code", label: "Mã sinh viên", value: student.student_code },
    { name: "full_name", label: "Họ và tên", value: student.full_name },
    { name: "cccd", label: "CCCD", value: student.cccd },
    { name: "gender", label: "Giới tính", choices: genders, value: student.gender || "FEMALE" },
    { name: "phone_number", label: "Số điện thoại", type: "tel", value: student.phone_number },
    { name: "address", label: "Địa chỉ", value: student.address },
    { name: "faculty", label: "Khoa", value: student.faculty },
    { name: "class_name", label: "Lớp", value: student.class_name }
  ];
  if (includeCreation) {
    fields.unshift({ name: "user_id", label: "ID tài khoản sinh viên" });
    fields.push(
      { name: "date_of_birth", label: "Ngày sinh", type: "date" },
      { name: "academic_year", label: "Khóa học" }
    );
  }
  return fields;
}

export async function renderStudents(container, context, search = "") {
  const { section, loading } = startPage(container, "Quản lý sinh viên");
  const query = search ? `?search=${encodeURIComponent(search)}` : "";
  const students = await allPages(context.api, `/students${query}`);
  loading.remove();
  const refresh = () => renderStudents(container, context, search);
  section.append(makeForm([{ name: "search", label: "Tìm theo tên hoặc mã", value: search, required: false }],
    "Tìm kiếm", async (values) => renderStudents(container, context, values.search.trim()), context));
  const create = element("details");
  create.append(element("summary", "Thêm hồ sơ cho tài khoản"), makeForm(studentFields({}, true),
    "Tạo hồ sơ", async (values) => {
      if (!context.confirm("Tạo hồ sơ sinh viên cho tài khoản đã chọn?")) return;
      await context.api.request("/students", { method: "POST", body: values });
      await refresh();
    }, context, "create-student"));
  section.append(create);
  if (!students.length) section.append(element("p", "Không có sinh viên phù hợp."));
  for (const student of students) {
    const card = element("article", undefined, "record");
    card.append(element("h2", `${student.student_code} – ${student.full_name}`));
    if (student.cccd) card.append(element("p", `CCCD: ${student.cccd}`));
    const edit = element("details");
    edit.append(element("summary", "Xem và chỉnh sửa"));
    let loaded = false;
    edit.addEventListener("toggle", async () => {
      if (!edit.open || loaded) return;
      loaded = true;
      const state = element("p", "Đang tải...");
      state.setAttribute("role", "status");
      edit.append(state);
      try {
        const result = await context.api.request(`/students/${encodeURIComponent(student.id)}`);
        const current = result.student;
        state.remove();
        edit.append(makeForm([
          ...studentFields(current), { name: "reason", label: "Lý do thay đổi", type: "textarea" }
        ], "Lưu hồ sơ", async (values) => {
          if (!values.reason.trim()) throw new Error("Vui lòng nhập lý do thay đổi.");
          if (!context.confirm("Cập nhật hồ sơ sinh viên?")) return;
          await context.api.request(`/students/${encodeURIComponent(student.id)}`, {
            method: "PATCH", body: { ...values, reason: values.reason.trim(), expected_version: current.version_id }
          });
          await refresh();
        }, context));
      } catch (error) {
        state.setAttribute("role", "alert");
        showError(state, error, context);
        loaded = false;
      }
    });
    card.append(edit);
    card.append(actionButton("Xóa mềm", async () => {
      const reason = reasonFor(context, "Lý do xóa hồ sơ sinh viên:");
      if (!reason || !context.confirm("Xóa mềm hồ sơ sinh viên?")) return;
      await context.api.request(`/students/${encodeURIComponent(student.id)}`, {
        method: "DELETE", body: { expected_version: student.version_id, reason }
      });
      await refresh();
    }, context));
    if (context.auth.user?.role === "ADMIN") {
      const roles = element("details");
      roles.append(element("summary", "Quản lý vai trò"), makeForm([
        { name: "role", label: "Vai trò", choices: [["STUDENT", "Sinh viên"], ["MANAGER", "Quản lý"]] },
        { name: "reason", label: "Lý do thay đổi", type: "textarea" }
      ], "Cập nhật vai trò", async (values) => {
        if (!values.reason.trim()) throw new Error("Vui lòng nhập lý do thay đổi.");
        if (!context.confirm("Thay đổi vai trò tài khoản?")) return;
        await context.api.request(`/auth/users/${encodeURIComponent(student.user_id)}/role`, {
          method: "PATCH", body: { role: values.role, reason: values.reason.trim() }
        });
        await refresh();
      }, context, "change-role"));
      card.append(roles);
    }
    section.append(card);
  }
}
