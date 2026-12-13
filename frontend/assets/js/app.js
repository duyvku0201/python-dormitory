import { API_BASE } from "./config.js";
import { ApiClient } from "./api-client.js";
import { AuthState } from "./auth-state.js";
import { Router } from "./router.js";

export const api = new ApiClient(API_BASE);
export const auth = new AuthState(api);

const main = document.querySelector("#main");
const nav = document.querySelector("#navigation");
const sessionLabel = document.querySelector("#session-label");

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

async function start() {
  try {
    await auth.load();
    sessionLabel.textContent = auth.user ? `Vai trò: ${auth.user.role}` : "Chưa đăng nhập";
    const home = document.createElement("a");
    home.href = "#/";
    home.textContent = "Trang chủ";
    nav.append(home);
    new Router(main, auth, { "/": { render: renderHome } }).start();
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
