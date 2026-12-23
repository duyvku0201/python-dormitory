import { errorLabel } from "../localization.js";

function field(form, name, label, type = "text", options = {}) {
  const wrapper = document.createElement("div");
  wrapper.className = "auth-field";
  if (options.fullWidth) wrapper.classList.add("is-full");

  const caption = document.createElement("label");
  caption.htmlFor = `auth-${name}`;
  caption.textContent = label;

  const input = document.createElement(options.choices ? "select" : "input");
  input.id = `auth-${name}`;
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
    if (options.placeholder) input.placeholder = options.placeholder;
  }

  wrapper.append(caption, input);
  form.append(wrapper);
}

export function renderAuthShell(container, activeTab, context) {
  container.replaceChildren();

  const layout = document.createElement("div");
  layout.className = "auth-split-page";

  // Left: Architectural dark brand panel
  const aside = document.createElement("aside");
  aside.className = "auth-brand-panel";

  const brand = document.createElement("a");
  brand.href = "#/";
  brand.className = "auth-brand";
  brand.innerHTML = `<span class="auth-brand-mark" aria-hidden="true">KT</span><span class="auth-brand-copy"><strong>Ký túc xá</strong><span>Cổng thông tin nội trú</span></span>`;

  const hero = document.createElement("div");
  hero.className = "auth-hero";
  const eyebrow = document.createElement("div");
  eyebrow.className = "auth-eyebrow";
  eyebrow.textContent = "Hệ thống quản lý lưu trú";
  const title = document.createElement("h1");
  title.className = "auth-hero-title";
  title.textContent = "Quản lý ký túc xá rõ ràng, minh bạch và tập trung.";
  const desc = document.createElement("p");
  desc.className = "auth-hero-desc";
  desc.textContent = "Một nền tảng thống nhất cho sinh viên, ban quản lý và quản trị viên trong toàn bộ vòng đời lưu trú.";
  hero.append(eyebrow, title, desc);

  const steps = document.createElement("div");
  steps.className = "auth-steps";
  for (const [num, heading, detail] of [
    ["01", "Đăng ký & xét duyệt", "Nộp đơn theo học kỳ, năm học và sức chứa mong muốn."],
    ["02", "Hợp đồng & phòng ở", "Theo dõi phân bổ phòng, chuyển phòng và thời hạn hợp đồng."],
    ["03", "Điện nước & sự cố", "Tra cứu hóa đơn minh bạch và gửi yêu cầu hỗ trợ kỹ thuật."],
  ]) {
    const row = document.createElement("div");
    row.className = "auth-step-row";
    row.innerHTML = `<span class="auth-step-num">${num}</span><div><strong>${heading}</strong><p>${detail}</p></div>`;
    steps.append(row);
  }

  const footer = document.createElement("div");
  footer.className = "auth-brand-footer";
  footer.textContent = "Năm học 2026–2027 · Dữ liệu lưu trú nội bộ";

  aside.append(brand, hero, steps, footer);

  // Right: Clean form surface (no nested card borders)
  const main = document.createElement("section");
  main.className = "auth-form-panel";

  const inner = document.createElement("div");
  inner.className = `auth-form-inner${activeTab === "register" ? " is-wide" : ""}`;

  const tabs = document.createElement("nav");
  tabs.className = "auth-segment";
  tabs.setAttribute("aria-label", "Chuyển đổi đăng nhập và đăng ký");

  const loginTab = document.createElement("a");
  loginTab.href = "#/login";
  loginTab.className = `auth-segment-item${activeTab === "login" ? " active" : ""}`;
  loginTab.textContent = "Đăng nhập";
  if (activeTab === "login") loginTab.setAttribute("aria-current", "page");

  const regTab = document.createElement("a");
  regTab.href = "#/register";
  regTab.className = `auth-segment-item${activeTab === "register" ? " active" : ""}`;
  regTab.textContent = "Đăng ký sinh viên";
  if (activeTab === "register") regTab.setAttribute("aria-current", "page");

  tabs.append(loginTab, regTab);

  const formSlot = document.createElement("div");
  formSlot.className = "auth-form-slot";

  inner.append(tabs, formSlot);
  main.append(inner);
  layout.append(aside, main);
  container.append(layout);

  if (activeTab === "register") {
    buildRegisterForm(formSlot, context);
  } else {
    buildLoginForm(formSlot, context);
  }
}

function buildLoginForm(container, context) {
  const header = document.createElement("header");
  header.className = "auth-form-header";
  header.innerHTML = `<h2>Đăng nhập</h2><p>Nhập email và mật khẩu để truy cập hệ thống.</p>`;

  const form = document.createElement("form");
  form.className = "auth-form";
  field(form, "email", "Email", "email", { autocomplete: "email", placeholder: "sv001@dormitory.edu.vn" });
  field(form, "password", "Mật khẩu", "password", { autocomplete: "current-password", placeholder: "Nhập mật khẩu" });

  const error = document.createElement("p");
  error.className = "auth-error";
  error.setAttribute("role", "alert");

  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "auth-submit";
  submit.textContent = "Đăng nhập";
  form.append(error, submit);

  const foot = document.createElement("p");
  foot.className = "auth-form-foot";
  foot.innerHTML = `Chưa có tài khoản sinh viên? <a href="#/register">Tạo tài khoản mới</a>`;

  container.append(header, form, foot);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    submit.disabled = true;
    const orig = submit.textContent;
    submit.textContent = "Đang đăng nhập...";
    try {
      const values = new FormData(form);
      const data = await context.api.request("/auth/login", {
        method: "POST",
        body: { email: values.get("email").trim(), password: values.get("password") },
      });
      context.auth.setSession(data);
      context.afterSession();
      context.navigate(context.auth.user?.role === "STUDENT" ? "/student" : "/dashboard");
    } catch (failure) {
      error.textContent = errorLabel(failure);
    } finally {
      submit.disabled = false;
      submit.textContent = orig;
    }
  });
}

function buildRegisterForm(container, context) {
  const header = document.createElement("header");
  header.className = "auth-form-header";
  header.innerHTML = `<h2>Đăng ký sinh viên</h2><p>Hoàn thiện thông tin cá nhân và học vụ để tạo hồ sơ nội trú.</p>`;

  const form = document.createElement("form");
  form.className = "auth-form is-grid";
  field(form, "full_name", "Họ và tên", "text", { placeholder: "Nguyễn Minh Khôi" });
  field(form, "student_code", "Mã sinh viên", "text", { placeholder: "24IT001" });
  field(form, "email", "Email", "email", { autocomplete: "email", placeholder: "sv001@dormitory.edu.vn" });
  field(form, "password", "Mật khẩu", "password", { autocomplete: "new-password", placeholder: "Tối thiểu 8 ký tự" });
  field(form, "cccd", "Số CCCD", "text", { placeholder: "12 chữ số" });
  field(form, "date_of_birth", "Ngày sinh", "date");
  field(form, "gender", "Giới tính", "text", {
    choices: [["", "Chọn giới tính"], ["MALE", "Nam"], ["FEMALE", "Nữ"]],
  });
  field(form, "phone_number", "Số điện thoại", "tel", { autocomplete: "tel", placeholder: "0905xxxxxx" });
  field(form, "faculty", "Khoa", "text", { placeholder: "Công nghệ thông tin" });
  field(form, "class_name", "Lớp", "text", { placeholder: "24IT1" });
  field(form, "academic_year", "Khóa học", "text", { placeholder: "K24" });
  field(form, "address", "Địa chỉ thường trú", "text", { autocomplete: "street-address", placeholder: "Số nhà, đường, tỉnh/thành", fullWidth: true });

  const error = document.createElement("p");
  error.className = "auth-error is-full";
  error.setAttribute("role", "alert");

  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "auth-submit is-full";
  submit.textContent = "Tạo tài khoản sinh viên";
  form.append(error, submit);

  const foot = document.createElement("p");
  foot.className = "auth-form-foot";
  foot.innerHTML = `Đã có tài khoản? <a href="#/login">Quay lại đăng nhập</a>`;

  container.append(header, form, foot);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    submit.disabled = true;
    const orig = submit.textContent;
    submit.textContent = "Đang tạo tài khoản...";
    try {
      const values = new FormData(form);
      const email = String(values.get("email") || "").trim();
      const password = String(values.get("password") || "");
      const profile = {};
      for (const key of [
        "student_code", "full_name", "cccd", "date_of_birth",
        "gender", "phone_number", "address", "faculty", "class_name", "academic_year",
      ]) {
        profile[key] = String(values.get(key) || "").trim();
      }
      const data = await context.api.request("/auth/register", {
        method: "POST",
        body: { email, password, profile },
      });
      if (data?.user) {
        context.auth.setSession(data);
        context.afterSession();
        context.navigate("/student");
      } else {
        context.navigate("/login");
      }
    } catch (failure) {
      error.textContent = errorLabel(failure);
    } finally {
      submit.disabled = false;
      submit.textContent = orig;
    }
  });
}

export async function renderLogin(container, context) {
  renderAuthShell(container, "login", context);
}

export async function renderRegister(container, context) {
  renderAuthShell(container, "register", context);
}

export async function logout(context) {
  await context.api.request("/auth/logout", { method: "POST" });
  context.auth.clear();
  context.afterSession();
  context.navigate("/login");
}
