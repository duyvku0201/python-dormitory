import { element, failureMessage, feedback, formatDate, infoGrid, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

export async function renderProfile(container, context) {
  const { section, loading } = startPage(container, "Hồ sơ sinh viên");
  const { student } = await context.api.request("/students/me");
  loading.remove();

  // Identity summary card
  const identityCard = element("article", undefined, "record");
  const head = element("div", undefined, "record-head");
  const headLeft = element("div");
  headLeft.append(
    element("h2", student.full_name || "Sinh viên", "record-title"),
    element("div", `Mã sinh viên: ${student.student_code || "—"}`, "record-sub mono")
  );
  head.append(headLeft, statusBadge(student.status || "ACTIVE", enumLabel(student.status || "ACTIVE")));
  identityCard.append(
    head,
    infoGrid([
      ["Email", student.email],
      ["Giới tính", enumLabel(student.gender)],
      ["Ngày sinh", formatDate(student.date_of_birth)],
      ["Số CCCD", student.cccd_masked || "Đã ẩn"],
      ["Khoa", student.faculty],
      ["Lớp", student.class_name],
      ["Khóa học", student.academic_year],
    ])
  );
  section.append(identityCard);

  // Editable contact info card
  const editCard = element("article", undefined, "record");
  const editHead = element("div", undefined, "record-head");
  editHead.append(element("h2", "Thông tin liên hệ được phép cập nhật", "record-title"));
  editCard.append(editHead);

  const form = element("form");
  const phoneLabel = element("label", "Số điện thoại");
  const phoneInput = element("input");
  phoneInput.type = "tel";
  phoneInput.name = "phone_number";
  phoneInput.required = true;
  phoneInput.value = student.phone_number || student.phone || "";
  phoneLabel.append(phoneInput);

  const addrLabel = element("label", "Địa chỉ thường trú");
  const addrInput = element("input");
  addrInput.type = "text";
  addrInput.name = "address";
  addrInput.required = true;
  addrInput.value = student.address || "";
  addrLabel.append(addrInput);

  const submit = element("button", "Lưu thay đổi", "button");
  submit.type = "submit";
  const { status, error } = feedback();
  form.append(phoneLabel, addrLabel, submit, status, error);
  editCard.append(form);
  section.append(editCard);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    status.textContent = "";
    error.textContent = "";
    submit.disabled = true;
    try {
      const result = await context.api.request("/students/me", {
        method: "PATCH",
        body: {
          expected_version: student.version_id ?? student.version ?? 1,
          phone_number: phoneInput.value.trim(),
          address: addrInput.value.trim(),
        },
      });
      student.version = result.student?.version ?? (student.version || 1) + 1;
      status.className = "success";
      status.textContent = "Đã cập nhật thông tin liên hệ.";
    } catch (failure) {
      error.textContent = failureMessage(failure);
    } finally {
      submit.disabled = false;
    }
  });
}
