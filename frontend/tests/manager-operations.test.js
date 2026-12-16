const results = document.querySelector("#results");
const failures = [];
const check = (condition, message) => { if (!condition) failures.push(message); };
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
try {
  const { renderApplicationReview } = await import("../assets/js/modules/application-review.js");
  const { renderTrash } = await import("../assets/js/modules/trash.js");
  const { renderFacilities } = await import("../assets/js/modules/facilities.js");
  const { renderPeriods } = await import("../assets/js/modules/periods.js");
  const { renderStudents } = await import("../assets/js/modules/students.js");
  const requests = [];
  let roomAvailable = true;
  let conflict = false;
  let reloads = 0;
  const context = {
    auth: { user: { role: "MANAGER" } }, confirm: () => true, prompt: () => "Synthetic reason",
    reload: () => { reloads += 1; },
    api: { async request(path, options = {}) {
      requests.push({ path, ...options });
      if (options.method && conflict) throw Object.assign(new Error("Phiên bản đã thay đổi"), { status: 409 });
      if (options.method) return {};
      if (path.startsWith("/applications/app1/room-options")) return {items:roomAvailable ? [{id:"room1",zone_code:"A",floor_code:"1",code:"101",capacity:4,occupancy:1,effective_gender_designation:"FEMALE",availability_status:"AVAILABLE"}] : []};
      if (path.startsWith("/applications")) return {items:[{id:"app1",student_id:"student1",stay_period_id:"period1",status:"UNDER_REVIEW",desired_capacity:4,version_id:2}],total:1};
      if (path === "/students/student1") return {student:{id:"student1",user_id:"user1",full_name:"Synthetic User",student_code:"S1",gender:"FEMALE",version_id:2}};
      if (path.startsWith("/students")) return {items:[{id:"student1",user_id:"user1",full_name:"Synthetic User",student_code:"S1",version_id:2}],total:1};
      if (path.startsWith("/trash")) return {items:[{entity_type:"ROOM",id:"deleted1",label:"102",version_id:3}]};
      if (path.startsWith("/zones")) return {items:[{id:"zone1",code:"A",name:"Zone A",status:"ACTIVE"}],total:1};
      if (path.startsWith("/floors")) return {items:[{id:"floor1",zone_id:"zone1",code:"1",name:"Floor",status:"ACTIVE"}],total:1};
      if (path.startsWith("/rooms")) return {items:[{id:"room1",floor_id:"floor1",code:"101",capacity:4,occupancy:1,operational_status:"ACTIVE",availability_status:"AVAILABLE",version_id:1}],total:1};
      if (path.startsWith("/periods/period1/tariffs")) return {items:[]};
      if (path.startsWith("/periods")) return {items:[{id:"period1",name:"Kỳ 1",starts_on:"2026-01-01",ends_on:"2026-12-31",status:"OPEN",room_total_price:"1000.00",water_fee_per_student:"50.00"}],total:1};
      throw new Error(`Unexpected request: ${path}`);
    } }
  };
  const target = document.createElement("main");
  await renderApplicationReview(target, context);
  const approval = target.querySelector('[data-action="approve"]');
  check(approval.elements.room_id.value === "", "A room must not be preselected");
  check(approval.elements.room_id.options[1].textContent.includes("A / 1 / 101"), "Room choices must identify their hierarchy");
  approval.elements.room_id.value = "room1";
  approval.elements.reason.value = "Synthetic approval";
  approval.elements.due_at.value = "2026-12-20T12:00";
  approval.dispatchEvent(new Event("submit", { bubbles:true, cancelable:true }));
  await settle();
  check(requests.some((r) => r.path === "/applications/app1/approve" && r.body.expected_version === 2 && r.body.room_id === "room1" && r.body.reason === "Synthetic approval"),
    "Approval must use the selected eligible room, reason and current version");

  conflict = true;
  await renderApplicationReview(target, context);
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Từ chối đơn").click();
  await settle();
  const reload = [...target.querySelectorAll("button")].find((button) => button.textContent === "Tải lại dữ liệu");
  check(Boolean(reload), "A version conflict must offer a reload");
  if (reload) reload.click();
  check(reloads === 1, "Reload must refresh current data");
  conflict = false;
  roomAvailable = false;
  await renderApplicationReview(target, context);
  check(!target.querySelector('[data-action="approve"]') && target.textContent.includes("Không có phòng phù hợp"), "No-room applications cannot be approved");
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Từ chối đơn").click();
  await settle();
  check(requests.some((r) => r.path === "/applications/app1/reject" && r.body.reason === "Synthetic reason"), "No-room applications can be rejected with a reason");
  roomAvailable = true;

  await renderTrash(target, context);
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Khôi phục").click();
  await settle();
  check(requests.some((r) => r.path === "/trash/ROOM/deleted1/restore" && r.body.expected_version === 3 && r.body.reason === "Synthetic reason"),
    "Restore must send the reason and current version");

  await renderFacilities(target, context);
  const zone = target.querySelector('[data-action="create-zone"]');
  zone.elements.code.value = "B"; zone.elements.name.value = "Zone B";
  zone.dispatchEvent(new Event("submit", { bubbles:true, cancelable:true }));
  await settle();
  check(requests.some((r) => r.path === "/zones" && r.method === "POST" && r.body.code === "B"),
    "Facility creation must send form data");
  await renderFacilities(target, context, "101", "4", "MAINTENANCE");
  check(requests.some((r) => r.path.includes("/rooms?search=101&capacity=4&operational_status=MAINTENANCE")), "Room filters must reach the API");
  check(Boolean(target.querySelector('[data-action="create-room"]')), "Searching rooms must not hide parent options");

  await renderPeriods(target, context);
  const period = target.querySelector('[data-action="create-period"]');
  for (const [name,value] of Object.entries({name:"New",starts_on:"2026-01-01",ends_on:"2026-12-31",room_total_price:"1000",water_fee_per_student:"50"})) period.elements[name].value=value;
  period.dispatchEvent(new Event("submit", { bubbles:true, cancelable:true }));
  await settle();
  check(requests.some((r) => r.path === "/periods" && r.method === "POST" && r.body.name === "New"),
    "Period creation must send configured dates and rates");
  await renderPeriods(target, context, "", "OPEN");
  check(requests.some((r) => r.path.startsWith("/periods?status=OPEN")), "Period status filter must reach the API");

  await renderStudents(target, context);
  check(!target.querySelector('[data-action="change-role"]'), "Manager must not see role management");
  context.auth.user.role = "ADMIN";
  await renderStudents(target, context);
  check(Boolean(target.querySelector('[data-action="change-role"]')), "Admin must see role management");
} catch (error) {
  failures.push(`Test setup or execution failed: ${error.message}`);
}
results.textContent = failures.length ? `FAIL\n${failures.join("\n")}` : "PASS";
document.title = failures.length ? "FAIL" : "PASS";
