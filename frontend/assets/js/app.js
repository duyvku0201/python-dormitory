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

export const api = new ApiClient(API_BASE);
export const auth = new AuthState(api);

const main = document.querySelector("#main");
const nav = document.querySelector("#navigation");
const sessionLabel = document.querySelector("#session-label");
let router;

document.querySelector(".skip-link").addEventListener("click", (event) => {
  event.preventDefault();
  main.focus();
});

function renderHome(container) {
  const section = document.createElement("section");
  section.className = "panel";
  const title = document.createElement("h1");
  title.textContent = "Quản lý ký túc xá";
  const text = document.createElement("p");
  text.textContent = auth.user
    ? "Phiên đăng nhập đang hoạt động."
    : "Vui lòng đăng nhập để sử dụng các chức năng.";
  section.append(title, text);
  container.append(section);
}

function renderNavigation() {
  nav.replaceChildren();
  sessionLabel.textContent = auth.user ? `Vai trò: ${auth.user.role}` : "Chưa đăng nhập";
  const addLink = (path, text) => {
    const link = document.createElement("a");
    link.href = `#${path}`;
    link.textContent = text;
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
    addLink("/dashboard", "Dashboard");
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
      sessionLabel.textContent = `Không thể đăng xuất: ${error.message}`;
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
  } catch (error) {
    main.replaceChildren();
    const message = document.createElement("p");
    message.className = "error";
    message.setAttribute("role", "alert");
    message.textContent = error.message;
    main.append(message);
  }
}

start();
