const results = document.querySelector("#results");
const failures = [];

function assert(condition, message) {
  if (!condition) failures.push(message);
}

try {
  const { ApiClient, ApiError } = await import("../assets/js/api-client.js");
  try {
    const realClient = new ApiClient(location.origin);
    const fixture = await realClient.request("/tests/api-response.json");
    assert(fixture.ok === true, "Browser fetch must reach the server");
  } catch (error) {
    failures.push(`Browser fetch failed: ${error.message}`);
  }
  const requests = [];
  const responses = [
    new Response(JSON.stringify({ items: [] }), {
      status: 200, headers: { "Content-Type": "application/json" }
    }),
    new Response(JSON.stringify({ ok: true }), {
      status: 200, headers: { "Content-Type": "application/json" }
    }),
    new Response(JSON.stringify({ error: { code: "conflict", message: "Reload required", details: {} } }), {
      status: 409, headers: { "Content-Type": "application/json" }
    })
  ];
  const client = new ApiClient("http://api.example.test/api/v1", async (url, options) => {
    requests.push({ url, options });
    return responses.shift();
  });
  client.setCsrfToken("test-token");
  const list = await client.request("/items");
  assert(Array.isArray(list.items) && list.items.length === 0, "Empty JSON data must be returned");
  assert(requests[0].options.credentials === "include", "Cookies must be included");
  await client.request("/items/1", { method: "PATCH", body: { expected_version: 2 } });
  assert(requests[1].options.headers["X-CSRF-Token"] === "test-token", "Mutations must send CSRF token");
  assert(JSON.parse(requests[1].options.body).expected_version === 2, "Mutation must send JSON");
  try {
    await client.request("/items/1");
    failures.push("HTTP errors must reject");
  } catch (error) {
    assert(error instanceof ApiError && error.status === 409 && error.code === "conflict",
      "JSON errors must preserve status and code");
  }
  const { AuthState } = await import("../assets/js/auth-state.js");
  const state = new AuthState(client);
  client.request = async () => ({ user: { id: "1", role: "STUDENT" }, csrf_token: "resumed" });
  await state.load();
  assert(state.user.role === "STUDENT" && client.csrfToken === "resumed",
    "Existing sessions must restore the user and CSRF token");

  const { Router } = await import("../assets/js/router.js");
  const target = document.createElement("main");
  const router = new Router(target, state, {
    "/protected-test": {
      roles: ["MANAGER"],
      render: (element) => { element.textContent = "Manager content"; }
    }
  });
  location.hash = "/protected-test";
  await router.render();
  assert(!target.textContent.includes("Manager content") && target.textContent.length > 0,
    "Protected routes must not render for the wrong role");
  state.user.role = "MANAGER";
  await router.render();
  assert(target.textContent === "Manager content", "Protected routes must render for an allowed role");
  let release;
  const wait = new Promise((resolve) => { release = resolve; });
  const raceRouter = new Router(target, state, {
    "/slow": { async render(element) { await wait; element.replaceChildren("Stale page"); } },
    "/fast": { render(element) { element.textContent = "Current page"; } }
  });
  location.hash = "/slow";
  const slow = raceRouter.render();
  location.hash = "/fast";
  await raceRouter.render();
  release();
  await slow;
  assert(target.textContent === "Current page", "A slow old route must not replace the current page");
  history.replaceState(null, "", location.pathname + location.search);
} catch (error) {
  failures.push(`Test setup or execution failed: ${error.message}`);
}

results.textContent = failures.length ? `FAIL\n${failures.join("\n")}` : "PASS";
document.title = failures.length ? "FAIL" : "PASS";
