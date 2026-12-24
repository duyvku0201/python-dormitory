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
import { initCustomControls } from "./custom-controls.js";

export const api = new ApiClient(API_BASE);
export const auth = new AuthState(api);

const main = document.querySelector("#main");
const nav = document.querySelector("#navigation");
const sessionLabel = document.querySelector("#session-label");
const sessionActions = document.querySelector("#session-actions");
const topbarTitle = document.querySelector("#topbar-title");
const topbarMeta = document.querySelector(".topbar-meta");
const sidebar = document.querySelector("#sidebar");
const sidebarBackdrop = document.querySelector("#sidebar-backdrop");
let router;

const ROUTE_TITLES = {
  "/": "Trang chủ",
  "/login": "Đăng nhập",
  "/register": "Đăng ký sinh viên",
  "/student": "Tổng quan sinh viên",
  "/profile": "Hồ sơ cá nhân",
  "/applications": "Đơn đăng ký nội trú",
  "/contract": "Hợp đồng lưu trú",
  "/invoices": "Hóa đơn & thanh toán",
  "/dashboard": "Tổng quan quản lý",
  "/students": "Quản lý sinh viên",
  "/facilities": "Cơ sở vật chất",
  "/periods": "Kỳ nội trú & biểu phí",
  "/contracts": "Hợp đồng & chuyển phòng",
  "/billing": "Thu phí & chỉ số điện",
  "/incidents": "Sự cố kỹ thuật",
  "/announcements": "Thông báo",
  "/trash": "Thùng rác",
  "/history": "Lịch sử phiên bản",
  "/audit": "Nhật ký kiểm toán",
};

const localizedValidation = new WeakSet();
document.addEventListener("invalid", (event) => {
  const input = event.target;
  if (typeof input.setCustomValidity !== "function" || input.validity.customError) return;
  const v = input.validity;
  const message = v.valueMissing ? "Vui lòng điền thông tin này."
    : v.typeMismatch && input.type === "email" ? "Vui lòng nhập email hợp lệ."
    : v.typeMismatch ? "Vui lòng nhập giá trị hợp lệ."
    : v.tooShort ? `Vui lòng nhập ít nhất ${input.minLength} ký tự.`
    : v.tooLong ? `Vui lòng nhập không quá ${input.maxLength} ký tự.`
    : v.rangeUnderflow ? `Giá trị phải lớn hơn hoặc bằng ${input.min}.`
    : v.rangeOverflow ? `Giá trị phải nhỏ hơn hoặc bằng ${input.max}.`
    : v.stepMismatch ? "Vui lòng nhập giá trị đúng bước."
    : v.badInput ? "Vui lòng nhập giá trị hợp lệ."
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

function closeSidebar() {
  sidebar?.classList.remove("open");
  sidebarBackdrop?.classList.remove("open");
}

document.querySelector("#sidebar-toggle")?.addEventListener("click", () => {
  sidebar?.classList.add("open");
  sidebarBackdrop?.classList.add("open");
});
document.querySelector("#sidebar-close")?.addEventListener("click", closeSidebar);
sidebarBackdrop?.addEventListener("click", closeSidebar);

document.querySelector(".skip-link")?.addEventListener("click", (event) => {
  event.preventDefault();
  main.focus();
});

function renderHome(container) {
  if (auth.user) {
    context.navigate(auth.user.role === "STUDENT" ? "/student" : "/dashboard");
    return;
  }
  renderLogin(container, context);
}

function getNavGroups() {
  if (!auth.user) {
    return [
      {
        label: "Chính",
        items: [
          { path: "/", text: "Trang chủ" },
          { path: "/login", text: "Đăng nhập" },
          { path: "/register", text: "Đăng ký sinh viên" },
        ],
      },
    ];
  }

  if (auth.user.role === "STUDENT") {
    return [
      {
        label: "Cá nhân",
        items: [
          { path: "/student", text: "Tổng quan" },
          { path: "/profile", text: "Hồ sơ cá nhân" },
        ],
      },
      {
        label: "Lưu trú",
        items: [
          { path: "/applications", text: "Đơn nội trú" },
          { path: "/contract", text: "Hợp đồng" },
          { path: "/invoices", text: "Hóa đơn" },
        ],
      },
      {
        label: "Hỗ trợ",
        items: [
          { path: "/incidents", text: "Sự cố" },
          { path: "/announcements", text: "Thông báo" },
        ],
      },
    ];
  }

  const groups = [
    {
      label: "Chính",
      items: [
        { path: "/dashboard", text: "Tổng quan" },
        { path: "/students", text: "Sinh viên" },
        { path: "/facilities", text: "Cơ sở vật chất" },
        { path: "/periods", text: "Kỳ nội trú" },
      ],
    },
    {
      label: "Nghiệp vụ",
      items: [
        { path: "/applications", text: "Xét duyệt đơn" },
        { path: "/contracts", text: "Hợp đồng" },
        { path: "/billing", text: "Thu phí & điện" },
      ],
    },
    {
      label: "Vận hành",
      items: [
        { path: "/incidents", text: "Sự cố" },
        { path: "/announcements", text: "Thông báo" },
      ],
    },
    {
      label: "Hệ thống",
      items: [
        { path: "/trash", text: "Thùng rác" },
        { path: "/history", text: "Lịch sử phiên bản" },
        ...(auth.user.role === "ADMIN" ? [{ path: "/audit", text: "Kiểm toán" }] : []),
      ],
    },
  ];
  return groups;
}

const USER_CHEVRON_SVG = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline></svg>`;

function closeUserDropdown() {
  document.querySelector(".user-menu.open")?.classList.remove("open");
  const trigger = document.querySelector(".user-menu-trigger");
  if (trigger) trigger.setAttribute("aria-expanded", "false");
}

document.addEventListener("click", (event) => {
  if (!event.target.closest(".user-menu")) closeUserDropdown();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeUserDropdown();
});

function renderTopbarMeta(roleText) {
  if (!topbarMeta) return;
  topbarMeta.hidden = false;
  topbarMeta.replaceChildren();

  if (!auth.user) {
    const login = document.createElement("a");
    login.className = "topbar-link";
    login.href = "#/login";
    login.textContent = "Đăng nhập";
    const reg = document.createElement("a");
    reg.className = "topbar-link";
    reg.href = "#/register";
    reg.textContent = "Đăng ký";
    topbarMeta.append(login, reg);
    return;
  }

  const displayName = auth.user.full_name || auth.user.email || roleText;
  const menu = document.createElement("div");
  menu.className = "user-menu";

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "user-menu-trigger";
  trigger.setAttribute("aria-haspopup", "menu");
  trigger.setAttribute("aria-expanded", "false");
  const nameSpan = document.createElement("span");
  nameSpan.className = "user-menu-name";
  nameSpan.textContent = displayName;
  const iconSpan = document.createElement("span");
  iconSpan.className = "user-menu-icon";
  iconSpan.innerHTML = USER_CHEVRON_SVG;
  trigger.append(nameSpan, iconSpan);

  const dropdown = document.createElement("div");
  dropdown.className = "user-dropdown";
  dropdown.setAttribute("role", "menu");

  const info = document.createElement("div");
  info.className = "user-dropdown-info";
  const strong = document.createElement("strong");
  strong.textContent = displayName;
  const sub = document.createElement("span");
  sub.textContent = auth.user.email ? `${auth.user.email} · ${roleText}` : roleText;
  info.append(strong, sub);
  dropdown.append(info);

  if (auth.user.role === "STUDENT") {
    const profileLink = document.createElement("a");
    profileLink.className = "user-dropdown-item";
    profileLink.href = "#/profile";
    profileLink.textContent = "Hồ sơ cá nhân";
    profileLink.addEventListener("click", closeUserDropdown);
    dropdown.append(profileLink);
  }

  const logoutBtn = document.createElement("button");
  logoutBtn.type = "button";
  logoutBtn.className = "user-dropdown-item is-danger";
  logoutBtn.setAttribute("role", "menuitem");
  logoutBtn.textContent = "Đăng xuất";
  logoutBtn.addEventListener("click", async () => {
    logoutBtn.disabled = true;
    try {
      await logout(context);
      closeUserDropdown();
    } catch (error) {
      sessionLabel.textContent = `Không thể đăng xuất: ${errorLabel(error)}`;
      sessionLabel.setAttribute("role", "alert");
      logoutBtn.disabled = false;
    }
  });
  dropdown.append(logoutBtn);

  trigger.addEventListener("click", (event) => {
    event.stopPropagation();
    const open = menu.classList.toggle("open");
    trigger.setAttribute("aria-expanded", String(open));
  });

  menu.append(trigger, dropdown);
  topbarMeta.append(menu);
}

function syncLayout() {
  const current = (location.hash.slice(1) || "/").split("?")[0];
  const isAuthPage = ["/login", "/register"].includes(current) || (current === "/" && !auth.user);
  document.body.classList.toggle("auth-layout", isAuthPage);
  if (topbarTitle) {
    topbarTitle.textContent = ROUTE_TITLES[current] || "Quản lý ký túc xá";
  }
}

function renderNavigation() {
  const current = (location.hash.slice(1) || "/").split("?")[0];
  nav.replaceChildren();
  sessionActions.replaceChildren();

  const roleText = auth.user
    ? auth.user.role === "STUDENT" ? "Sinh viên" : auth.user.role === "ADMIN" ? "Quản trị viên" : "Quản lý"
    : "Khách";
  sessionLabel.textContent = roleText;

  for (const group of getNavGroups()) {
    const section = document.createElement("div");
    section.className = "nav-group";

    const heading = document.createElement("div");
    heading.className = "nav-group-label";
    heading.textContent = group.label;
    section.append(heading);

    for (const item of group.items) {
      const link = document.createElement("a");
      link.className = "nav-link-item";
      link.href = `#${item.path}`;
      link.textContent = item.text;
      if (current === item.path) link.setAttribute("aria-current", "page");
      link.addEventListener("click", closeSidebar);
      section.append(link);
    }
    nav.append(section);
  }

  renderTopbarMeta(roleText);
  syncLayout();
}

const context = {
  api,
  auth,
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
  },
};

async function start() {
  initCustomControls();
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
          ? renderApplications(container, context) : renderApplicationReview(container, context),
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
      "/audit": { roles: ["ADMIN"], render: (container) => renderAudit(container, context) },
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
