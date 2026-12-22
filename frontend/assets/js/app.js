import { API_BASE } from "./config.js";
import { ApiClient } from "./api-client.js";
import { AuthState } from "./auth-state.js";
import { Router } from "./router.js";
import { logout, renderLogin, renderRegister } from "./modules/auth.js";
import { renderProfile } from "./modules/profile.js";
import { renderApplications } from "./modules/applications.js";
import { renderContract } from "./modules/contract.js";
import { renderInvoices } from "./modules/invoices.js";
import { renderStudentDashboard } from "./modules/student-dashboard.js";
import { renderStudents } from "./modules/students.js";
import { renderFacilities } from "./modules/facilities.js";
import { renderPeriods } from "./modules/periods.js";
import { renderApplicationReview } from "./modules/application-review.js";
import { renderTrash } from "./modules/trash.js";
import { renderManagerContracts } from "./modules/contracts.js";
import { renderBilling } from "./modules/billing.js";
import { renderIncidents } from "./modules/incidents.js";
import { renderAnnouncements } from "./modules/announcements.js";
import { renderDashboard } from "./modules/dashboard.js";
import { renderAudit, renderHistory } from "./modules/history.js";
import { errorLabel } from "./localization.js";

export const api = new ApiClient(API_BASE);
export const auth = new AuthState(api);

const main = document.querySelector("#main");
const nav = document.querySelector("#navigation");
const sessionLabel = document.querySelector("#session-label");
let router;

const localizedValidation = new WeakSet();
document.addEventListener("invalid", (event) => {
  const input = event.target;
  if (typeof input.setCustomValidity !== "function" || input.validity.customError) return;
  const validity = input.validity;
  const message = validity.valueMissing ? "Vui lòng điền thông tin này."
    : validity.typeMismatch && input.type === "email" ? "Vui lòng nhập email hợp lệ."
    : validity.typeMismatch ? "Vui lòng nhập giá trị hợp lệ."
    : validity.tooShort ? `Vui lòng nhập ít nhất ${input.minLength} ký tự.`
    : validity.tooLong ? `Vui lòng nhập không quá ${input.maxLength} ký tự.`
    : validity.rangeUnderflow ? `Giá trị phải lớn hơn hoặc bằng ${input.min}.`
    : validity.rangeOverflow ? `Giá trị phải nhỏ hơn hoặc bằng ${input.max}.`
    : validity.stepMismatch ? "Vui lòng nhập giá trị đúng bước."
    : validity.badInput ? "Vui lòng nhập giá trị hợp lệ."
    : "Vui lòng kiểm tra thông tin này.";
  input.setCustomValidity(message);
  localizedValidation.add(input);
}, true);
for (const eventName of ["input", "change"]) {
  document.addEventListener(eventName, (event) => {
    if (localizedValidation.has(event.target)) {
      event.target.setCustomValidity("");
      localizedValidation.delete(event.target);
    }
  });
}

document.querySelector(".skip-link").addEventListener("click", (event) => {
  event.preventDefault();
  main.focus();
});

function renderHome(container) {
  const section = document.createElement("section");
  section.className = "panel home-panel";

  const hero = document.createElement("div");
  hero.className = "home-hero";
  const copy = document.createElement("div");
  const eyebrow = document.createElement("span");
  eyebrow.className = "eyebrow";
  eyebrow.textContent = auth.user ? "HỆ THỐNG ĐANG HOẠT ĐỘNG" : "CỔNG THÔNG TIN KÝ TÚC XÁ";
  const title = document.createElement("h1");
  title.textContent = auth.user ? "Chào mừng trở lại" : "Quản lý ký túc xá";
  const text = document.createElement("p");
  text.textContent = auth.user
    ? `Bạn đang truy cập với vai trò ${auth.user.role === "STUDENT" ? "Sinh viên" : auth.user.role === "ADMIN" ? "Quản trị viên" : "Quản lý"}.`
    : "Đăng nhập để quản lý nội trú, hồ sơ, hợp đồng, thanh toán và thông báo trong một nơi.";
  copy.append(eyebrow, title, text);

  const actions = document.createElement("div");
  actions.className = "hero-actions";
  if (!auth.user) {
    const login = document.createElement("a");
    login.className = "button";
    login.href = "#/login";
    login.textContent = "Đăng nhập";
    const register = document.createElement("a");
    register.className = "button button-secondary";
    register.href = "#/register";
    register.textContent = "Đăng ký sinh viên";
    actions.append(login, register);
  } else {
    const primary = document.createElement("a");
    primary.className = "button";
    primary.href = auth.user.role === "STUDENT" ? "#/student" : "#/dashboard";
    primary.textContent = "Mở bảng điều khiển";
    actions.append(primary);
  }
  copy.append(actions);

  const visual = document.createElement("div");
  visual.className = "home-visual";
  visual.setAttribute("aria-hidden", "true");
  visual.innerHTML = '<div class="building-card"><span class="building-window"></span><span class="building-window"></span><span class="building-window"></span><span class="building-window"></span></div>';
  hero.append(copy, visual);
  section.append(hero);
  container.append(section);
}

function renderNavigation() {
  nav.replaceChildren();
  sessionLabel.textContent = auth.user
    ? auth.user.role === "STUDENT" ? "Sinh viên" : auth.user.role === "ADMIN" ? "Quản trị viên" : "Quản lý"
    : "Khách";
  const addLink = (path, text) => {
    const link = document.createElement("a");
    link.href = `#${path}`;
    link.textContent = text;
    if ((location.hash.slice(1) || "/") === path) link.setAttribute("aria-current", "page");
    nav.append(link);
  };
  addLink("/", "Trang chủ");
  if (!auth.user) {
    addLink("/login", "Đăng nhập");
    addLink("/register", "Đăng ký");
    return;
  }
  if (auth.user.role === "STUDENT") {
    addLink("/student", "Tổng quan");
    addLink("/profile", "Hồ sơ");
    addLink("/applications", "Đơn nội trú");
    addLink("/contract", "Hợp đồng");
    addLink("/invoices", "Hóa đơn");
    addLink("/incidents", "Sự cố");
    addLink("/announcements", "Thông báo");
  } else if (["ADMIN", "MANAGER"].includes(auth.user.role)) {
    addLink("/dashboard", "Tổng quan");
    addLink("/students", "Sinh viên");
    addLink("/facilities", "Cơ sở vật chất");
    addLink("/periods", "Kỳ nội trú");
    addLink("/applications", "Xét duyệt đơn");
    addLink("/contracts", "Hợp đồng");
    addLink("/billing", "Thu phí");
    addLink("/incidents", "Sự cố");
    addLink("/announcements", "Thông báo");
    addLink("/trash", "Thùng rác");
    addLink("/history", "Lịch sử");
    if (auth.user.role === "ADMIN") addLink("/audit", "Kiểm toán");
  }
  const button = document.createElement("button");
  button.className = "nav-button";
  button.type = "button";
  button.textContent = "Đăng xuất";
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await logout(context);
    } catch (error) {
      sessionLabel.textContent = `Không thể đăng xuất: ${errorLabel(error)}`;
      sessionLabel.setAttribute("role", "alert");
      button.disabled = false;
    }
  });
  nav.append(button);
}

const context = {
  api, auth,
  confirm: window.confirm.bind(window),
  prompt: window.prompt.bind(window),
  reload() { router.render(); },
  afterSession() {
    sessionLabel.removeAttribute("role");
    renderNavigation();
  },
  navigate(path) {
    if (location.hash === `#${path}`) router.render();
    else location.hash = path;
  }
};

async function start() {
  try {
    await auth.load();
    renderNavigation();
    router = new Router(main, auth, {
      "/": { render: renderHome },
      "/login": { render: (container) => renderLogin(container, context) },
      "/register": { render: (container) => renderRegister(container, context) },
      "/profile": { roles: ["STUDENT"], render: (container) => renderProfile(container, context) },
      "/student": { roles: ["STUDENT"], render: (container) => renderStudentDashboard(container, context) },
      "/applications": {
        roles: ["STUDENT", "MANAGER", "ADMIN"],
        render: (container) => auth.user.role === "STUDENT"
          ? renderApplications(container, context) : renderApplicationReview(container, context)
      },
      "/contract": { roles: ["STUDENT"], render: (container) => renderContract(container, context) },
      "/invoices": { roles: ["STUDENT"], render: (container) => renderInvoices(container, context) },
      "/students": { roles: ["MANAGER", "ADMIN"], render: (container) => renderStudents(container, context) },
      "/facilities": { roles: ["MANAGER", "ADMIN"], render: (container) => renderFacilities(container, context) },
      "/periods": { roles: ["MANAGER", "ADMIN"], render: (container) => renderPeriods(container, context) },
      "/trash": { roles: ["MANAGER", "ADMIN"], render: (container) => renderTrash(container, context) },
      "/contracts": { roles: ["MANAGER", "ADMIN"], render: (container) => renderManagerContracts(container, context) },
      "/billing": { roles: ["MANAGER", "ADMIN"], render: (container) => renderBilling(container, context) },
      "/incidents": { roles: ["STUDENT", "MANAGER", "ADMIN"], render: (container) => renderIncidents(container, context) },
      "/announcements": { roles: ["STUDENT", "MANAGER", "ADMIN"], render: (container) => renderAnnouncements(container, context) },
      "/dashboard": { roles: ["MANAGER", "ADMIN"], render: (container) => renderDashboard(container, context) },
      "/history": { roles: ["MANAGER", "ADMIN"], render: (container) => renderHistory(container, context) },
      "/audit": { roles: ["ADMIN"], render: (container) => renderAudit(container, context) }
    });
    router.start();
    window.addEventListener("hashchange", renderNavigation);
  } catch (error) {
    main.replaceChildren();
    const message = document.createElement("p");
    message.className = "error";
    message.setAttribute("role", "alert");
    message.textContent = errorLabel(error);
    main.append(message);
  }
}

start();
