import { errorLabel } from "./localization.js";

export class Router {
  constructor(main, auth, routes) {
    this.main = main;
    this.auth = auth;
    this.routes = routes;
    this.render = this.render.bind(this);
  }

  start() {
    window.addEventListener("hashchange", this.render);
    this.render();
  }

  async render() {
    const path = location.hash.slice(1) || "/";
    const route = this.routes[path];
    this.main.replaceChildren();
    if (!route) {
      this.message("Không tìm thấy trang.");
      return;
    }
    if (route.roles && !route.roles.includes(this.auth.user?.role)) {
      this.message("Bạn không có quyền truy cập trang này.");
      return;
    }
    const page = document.createElement("div");
    this.main.append(page);
    try {
      await route.render(page);
    } catch (error) {
      if (this.main.contains(page)) {
        this.main.replaceChildren();
        this.message(errorLabel(error) || "Không thể tải trang.", true);
      }
    }
  }

  message(text, isError = false) {
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    paragraph.setAttribute("role", isError ? "alert" : "status");
    if (isError) paragraph.className = "error";
    this.main.append(paragraph);
  }
}
