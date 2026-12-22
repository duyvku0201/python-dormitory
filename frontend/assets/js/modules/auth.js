import { errorLabel } from "../localization.js";

function field(form, name, label, type = "text", options = {}) {
  const wrapper = document.createElement("div");
  wrapper.className = "form-field";
  const caption = document.createElement("label");
  caption.htmlFor = name;
  caption.textContent = label;
  const input = document.createElement(options.choices ? "select" : "input");
  input.id = name;
  input.name = name;
  input.required = true;
  if (options.choices) {
    for (const [value, text] of options.choices) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = text;
      input.append(option);
    }
  } else {
    input.type = type;
    if (options.autocomplete) input.autocomplete = options.autocomplete;
  }
  wrapper.append(caption, input);
  form.append(wrapper);
}

function createForm(container, title) {
  container.replaceChildren();
  const section = document.createElement("section");
  section.className = "panel";
  const heading = document.createElement("h1");
  heading.textContent = title;
  const form = document.createElement("form");
  const error = document.createElement("p");
  error.className = "error";
  error.setAttribute("role", "alert");
  section.append(heading, form, error);
  container.append(section);
  return { form, error };
}

function submitButton(form, text) {
  const button = document.createElement("button");
  button.type = "submit";
  button.className = "button";
  button.textContent = text;
  form.append(button);
  return button;
}

export async function renderLogin(container, context) {
  const { form, error } = createForm(container, "Đăng nhập");
  field(form, "email", "Email", "email", { autocomplete: "email" });
  field(form, "password", "Mật khẩu", "password", { autocomplete: "current-password" });
  const button = submitButton(form, "Đăng nhập");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    button.disabled = true;
    try {
      const values = new FormData(form);
      const data = await context.api.request("/auth/login", {
        method: "POST",
        body: { email: values.get("email").trim(), password: values.get("password") }
      });
      context.auth.setSession(data);
      context.afterSession();
      context.navigate("/");
    } catch (failure) {
      error.textContent = errorLabel(failure);
    } finally {
      button.disabled = false;
    }
  });
}

export async function renderRegister(container, context) {
  const { form, error } = createForm(container, "Đăng ký sinh viên");
  field(form, "email", "Email", "email", { autocomplete: "email" });
  field(form, "password", "Mật khẩu", "password", { autocomplete: "new-password" });
  field(form, "student_code", "Mã sinh viên");
  field(form, "full_name", "Họ và tên");
  field(form, "cccd", "Số CCCD");
  field(form, "date_of_birth", "Ngày sinh", "date");
  field(form, "gender", "Giới tính", "text", {
    choices: [["", "Chọn giới tính"], ["MALE", "Nam"], ["FEMALE", "Nữ"]]
  });
  field(form, "phone_number", "Số điện thoại", "tel", { autocomplete: "tel" });
  field(form, "address", "Địa chỉ", "text", { autocomplete: "street-address" });
  field(form, "faculty", "Khoa");
  field(form, "class_name", "Lớp");
  field(form, "academic_year", "Khóa học");
  const button = submitButton(form, "Đăng ký");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    button.disabled = true;
    try {
      const values = new FormData(form);
      const profile = {};
      for (const key of ["student_code", "full_name", "cccd", "date_of_birth", "gender",
        "phone_number", "address", "faculty", "class_name", "academic_year"]) {
        profile[key] = values.get(key).trim();
      }
      const data = await context.api.request("/auth/register", {
        method: "POST",
        body: { email: values.get("email").trim(), password: values.get("password"), profile }
      });
      context.auth.setSession(data);
      context.afterSession();
      context.navigate("/");
    } catch (failure) {
      error.textContent = errorLabel(failure);
    } finally {
      button.disabled = false;
    }
  });
}

export async function logout(context) {
  await context.api.request("/auth/logout", { method: "POST" });
  context.auth.clear();
  context.afterSession();
  context.navigate("/");
}
