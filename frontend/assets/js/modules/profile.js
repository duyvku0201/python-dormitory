import { enumLabel, errorLabel } from "../localization.js";

export async function renderProfile(container, context) {
  container.replaceChildren();
  const loading = document.createElement("p");
  loading.setAttribute("role", "status");
  loading.textContent = "Đang tải hồ sơ...";
  container.append(loading);
  const { student } = await context.api.request("/students/me");
  const section = document.createElement("section");
  section.className = "panel";
  const heading = document.createElement("h1");
  heading.textContent = "Hồ sơ sinh viên";
  const details = document.createElement("dl");
  for (const [key, label] of [
    ["student_code", "Mã sinh viên"], ["full_name", "Họ và tên"], ["cccd", "CCCD"],
    ["date_of_birth", "Ngày sinh"], ["gender", "Giới tính"], ["faculty", "Khoa"],
    ["class_name", "Lớp"], ["academic_year", "Khóa học"]
  ]) {
    const term = document.createElement("dt");
    const description = document.createElement("dd");
    term.textContent = label;
    description.textContent = (key === "gender" ? enumLabel(student[key]) : student[key]) || "—";
    details.append(term, description);
  }
  const form = document.createElement("form");
  for (const [name, label] of [["phone_number", "Số điện thoại"], ["address", "Địa chỉ"]]) {
    const wrapper = document.createElement("div");
    wrapper.className = "form-field";
    const caption = document.createElement("label");
    caption.htmlFor = name;
    caption.textContent = label;
    const input = document.createElement("input");
    input.id = name;
    input.name = name;
    input.value = student[name] || "";
    input.required = true;
    wrapper.append(caption, input);
    form.append(wrapper);
  }
  const button = document.createElement("button");
  button.className = "button";
  button.type = "submit";
  button.textContent = "Lưu thay đổi";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  const error = document.createElement("p");
  error.className = "error";
  error.setAttribute("role", "alert");
  form.append(button, status, error);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    status.textContent = "";
    button.disabled = true;
    try {
      const values = new FormData(form);
      const result = await context.api.request("/students/me", {
        method: "PATCH",
        body: {
          phone_number: values.get("phone_number").trim(),
          address: values.get("address").trim(),
          expected_version: student.version_id
        }
      });
      student.version_id = result.student.version_id;
      status.textContent = "Đã lưu hồ sơ.";
    } catch (failure) {
      error.textContent = failure.status === 409
        ? "Hồ sơ đã thay đổi. Vui lòng tải lại trang trước khi lưu."
        : errorLabel(failure);
    } finally {
      button.disabled = false;
    }
  });
  section.append(heading, details, form);
  container.replaceChildren(section);
}
