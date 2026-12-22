const results = document.querySelector("#results");
const failures = [];
const check = (condition, message) => { if (!condition) failures.push(message); };
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

try {
  const { renderLogin, renderRegister, logout } = await import("../assets/js/modules/auth.js");
  const { renderProfile } = await import("../assets/js/modules/profile.js");
  const requests = [];
  const student = {
    id: "s1", student_code: "SV1", full_name: "Synthetic Student",
    cccd: "000000000001", date_of_birth: "2004-01-02", gender: "FEMALE",
    phone_number: "0000000000", address: "Old", faculty: "IT",
    class_name: "A", academic_year: "2023", version_id: 3
  };
  let fail = false;
  const context = {
    auth: { user: null, setSession(data) { this.user = data.user; }, clear() { this.user = null; } },
    api: { async request(path, options = {}) {
      requests.push({ path, ...options });
      if (fail) throw new Error("Invalid email or password");
      if (path === "/students/me" && !options.method) return { student };
      if (path === "/students/me") return { student: { ...student, ...options.body, version_id: 4 } };
      if (path === "/auth/logout") return { ok: true };
      return { user: { id: "u1", role: "STUDENT" }, csrf_token: "token" };
    } },
    afterSession() {},
    navigate(path) { this.path = path; }
  };
  const target = document.createElement("main");
  await renderRegister(target, context);
  const form = target.querySelector("form");
  const values = {
    email: "student@example.test", password: "Password123!",
    student_code: "SV1", full_name: "Synthetic Student", cccd: "000000000001",
    date_of_birth: "2004-01-02", gender: "FEMALE", phone_number: "0000000000",
    address: "Old", faculty: "IT", class_name: "A", academic_year: "2023"
  };
  for (const [name, value] of Object.entries(values)) form.elements[name].value = value;
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await settle();
  check(requests[0].path === "/auth/register" && requests[0].body.profile.student_code === "SV1",
    "Registration must send a complete profile with credentials");
  check(context.auth.user?.role === "STUDENT", "Registration must establish the returned session");

  await renderLogin(target, context);
  target.querySelector('[name="email"]').value = "student@example.test";
  target.querySelector('[name="password"]').value = "Password123!";
  fail = true;
  target.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await settle();
  check(target.querySelector('[role="alert"]').textContent.includes("Email hoặc mật khẩu không đúng"),
    "Login errors must be visible and accessible");
  fail = false;

  await renderProfile(target, context);
  const profileForm = target.querySelector("form");
  profileForm.elements.phone_number.value = "0000000001";
  profileForm.elements.address.value = "New";
  profileForm.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await settle();
  const patch = requests.find((request) => request.method === "PATCH");
  check(patch?.path === "/students/me" && patch.body.expected_version === 3 &&
    Object.keys(patch.body).sort().join(",") === "address,expected_version,phone_number",
    "Profile edits must send only contact fields and expected version");
  await logout(context);
  check(context.auth.user === null && requests.at(-1).path === "/auth/logout",
    "Logout must end the session");
} catch (error) {
  failures.push(`Test setup or execution failed: ${error.message}`);
}
results.textContent = failures.length ? `FAIL\n${failures.join("\n")}` : "PASS";
document.title = failures.length ? "FAIL" : "PASS";
