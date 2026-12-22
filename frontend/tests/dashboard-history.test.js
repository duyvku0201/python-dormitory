const output = document.querySelector("#results");
const failures = [];
const check = (condition, message) => { if (!condition) failures.push(message); };
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
try {
  const { renderDashboard } = await import("../assets/js/modules/dashboard.js");
  const { renderHistory, renderAudit } = await import("../assets/js/modules/history.js");
  const requests = [];
  let version = 2;
  let dashboardFailure = false;
  let historyEmpty = false;
  let restoreConflict = false;
  const context = {
    auth: { user: { role: "MANAGER" } }, prompt: () => "Restore reason", confirm: () => true, reload: () => {},
    api: { async request(path, options = {}) {
      requests.push({path, ...options});
      if (options.method === "POST") {
        if (restoreConflict) throw Object.assign(new Error("Phiên bản đã thay đổi"), {status:409});
        version = 3; return {entity_type:"ROOM",entity_id:"room",version_id:3};
      }
      if (path.startsWith("/dashboard/summary") && dashboardFailure) throw new Error("Không thể tải tổng quan.");
      if (path.startsWith("/dashboard/summary")) return {
        student_count:6, occupied_beds:6, total_capacity:14, occupancy_rate:0.4286,
        available_rooms:2, maintenance_rooms:1, total_collected:"1250000.50",
        payment_status:{PAID:{count:3,amount:"1750000.50"},UNPAID:{count:2,amount:"50.00"},OVERDUE:{count:1,amount:"10.00"}},
        period:{from:null,to:null}
      };
      if (path.startsWith("/history/ROOM/room/versions")) return {items:historyEmpty ? [] : [
        {id:"v2",entity_type:"ROOM",entity_id:"room",version_no:version,snapshot_schema_version:1,snapshot_json:{code:"101",operational_status:"MAINTENANCE"},reason:"Edit",created_at:"2026-12-10"},
        {id:"v1",entity_type:"ROOM",entity_id:"room",version_no:1,snapshot_schema_version:1,snapshot_json:{code:"101",operational_status:"ACTIVE"},reason:"Create",created_at:"2026-12-01"}
      ]};
      if (path.startsWith("/audit-events")) return {items:[{id:"event",action:"UPDATE",entity_type:"ROOM",record_id:"room",occurred_at:"2026-12-10",reason:"Edit"}],total:1};
      if (path.startsWith("/rooms")) return {items:[{id:"room",code:"101",floor_id:"floor",version_id:2}],total:1};
      if (path.startsWith("/students")) return {items:[],total:0};
      throw new Error(`Unexpected request: ${path}`);
    } }
  };
  const target = document.createElement("main");
  await renderDashboard(target, context);
  check(target.textContent.includes("42.86%") && target.textContent.includes("1250000.50") && target.textContent.includes("6 / 14"), "Dashboard must display server metrics exactly");
  check(target.querySelector("progress")?.value === 42.86, "Occupancy chart must use server occupancy rate");
  const filter = target.querySelector("form");
  filter.elements.from.value = "2026-10-01"; filter.elements.to.value = "2026-10-31";
  filter.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(requests.some((request) => request.path.includes("from=2026-10-01") && request.path.includes("to=2026-10-31")), "Date filter must reach dashboard API");
  dashboardFailure = true;
  target.querySelector("form").dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(target.textContent.includes("Không thể tải tổng quan"), "Filter failures must stay visible");
  dashboardFailure = false;

  await renderHistory(target, context);
  const lookup = target.querySelector('[data-action="history-search"]');
  lookup.elements.entity_type.value = "ROOM"; lookup.elements.entity_id.value = "room";
  lookup.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  const restore = target.querySelector('[data-version="1"] button');
  restore.click(); await settle();
  check(requests.some((request) => request.path === "/history/ROOM/room/restore" && request.body.version_no === 1 && request.body.expected_version === 2 && request.body.reason === "Restore reason"), "Restore must send source, latest version and reason");
  check(target.textContent.includes("Phiên bản mới: 3"), "Restore must display the new version");
  restoreConflict = true;
  target.querySelector('[data-version="1"] button').click();
  await settle();
  check([...target.querySelectorAll("button")].some((button) => button.textContent === "Tải lại dữ liệu"), "Conflicts must offer reload");
  historyEmpty = true;
  target.querySelector('[data-action="history-search"]').dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(target.textContent.includes("Chưa có phiên bản."), "Empty history must be visible");

  await renderAudit(target, context);
  check(!requests.some((request) => request.path.startsWith("/audit-events")), "Manager must not query audit events");
  context.auth.user.role = "ADMIN";
  await renderAudit(target, context);
  check(target.textContent.includes("Cập nhật") && requests.some((request) => request.path.startsWith("/audit-events")), "Admin must see audit events");
} catch (error) {
  failures.push(`Test setup or execution failed: ${error.message}`);
}
output.textContent = failures.length ? `FAIL\n${failures.join("\n")}` : "PASS";
document.title = failures.length ? "FAIL" : "PASS";
