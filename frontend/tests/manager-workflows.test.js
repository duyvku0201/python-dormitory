const output = document.querySelector("#results");
const failures = [];
const check = (condition, message) => { if (!condition) failures.push(message); };
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
try {
  const { renderManagerContracts } = await import("../assets/js/modules/contracts.js");
  const { renderBilling } = await import("../assets/js/modules/billing.js");
  const { renderIncidents } = await import("../assets/js/modules/incidents.js");
  const { renderAnnouncements } = await import("../assets/js/modules/announcements.js");
  const calls = [];
  let contractStatus = "ACTIVE";
  let invoiceStatus = "UNPAID";
  let activeRestriction = false;
  const context = {
    auth: { user: { role: "MANAGER" } }, confirm: () => true, prompt: () => "Reason", reload: () => {},
    api: { async request(path, options = {}) {
      calls.push({ path, ...options });
      if (options.method) return { invoice: { amount: "375.00" }, adjustment: { kind:"REFUND", amount:"125.00", status:"OPEN" } };
      if (path.startsWith("/transfer-requests")) return {items:[{id:"transfer",contract_id:"contract",from_room_id:"room",to_room_id:"room2",reason:"Move",status:"PENDING"}],total:1};
      if (path.startsWith("/applications/application")) return {application:{id:"application",version_id:8,status:"APPROVED"}};
      if (path.startsWith("/contracts")) return {items:[{id:"contract",application_id:"application",student_id:"student",stay_period_id:"period",current_room_id:"room",status:contractStatus,starts_on:"2026-01-01",ends_on:"2027-01-01",version_id:4,room:{zone:"A",floor:"1",code:"101"}}],total:1};
      if (path.startsWith("/invoices")) return {items:[{id:"invoice",type:"ELECTRICITY",status:invoiceStatus,amount:"375.00",version_id:2,room_id:"room",due_at:"2026-12-30T00:00:00Z",paid_at:invoiceStatus === "PAID" ? "2026-12-20T05:00:00Z" : null}],total:1};
      if (path.startsWith("/rooms")) return {items:[{id:"room",code:"101",floor_id:"floor",capacity:4}],total:1};
      if (path.startsWith("/floors")) return {items:[{id:"floor",code:"1",zone_id:"zone"}],total:1};
      if (path.startsWith("/zones")) return {items:[{id:"zone",code:"A"}],total:1};
      if (path.startsWith("/students")) return {items:[{id:"student",student_code:"S01",full_name:"Synthetic Student"}],total:1};
      if (path.startsWith("/periods")) return {items:[{id:"period",name:"Period"}],total:1};
      if (path.startsWith("/restrictions")) return {items:activeRestriction ? [{id:"restriction",student_id:"student",source_invoice_id:"invoice",status:"ACTIVE"}] : []};
      if (path.startsWith("/incidents/incident")) return {incident:{id:"incident",student_id:"student",description:"Broken door",status:"SUBMITTED"},events:[]};
      if (path.startsWith("/incidents")) return {items:[{id:"incident",student_id:"student",description:"Broken door",status:"SUBMITTED"}]};
      if (path.startsWith("/announcements")) return {items:[{id:"notice",title:"Test notice",body:"Content",status:"DRAFT"}]};
      throw new Error(`Unexpected request: ${path}`);
    } }
  };
  const target = document.createElement("main");
  await renderManagerContracts(target, context);
  check(target.textContent.includes("S01") && target.textContent.includes("A / 1 / 101"), "Manager must see the student and room names");
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Duyệt chuyển phòng").click();
  await settle();
  check(calls.some((call) => call.path === "/transfer-requests/transfer/approve" && call.body.expected_version === 4 && call.body.reason === "Reason"), "Transfer decision must send contract version and reason");
  check(target.textContent.includes("125.00"), "Transfer approval must show the server-calculated adjustment");
  let form = [...target.querySelectorAll("details")].find((item) => item.querySelector("summary").textContent === "Trả phòng sớm").querySelector("form");
  form.elements.effective_on.value = "2026-12-20"; form.elements.closing_meter_kwh.value = "100"; form.elements.reason.value = "Checkout";
  form.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(calls.some((call) => call.path === "/contracts/contract/checkout" && call.body.expected_version === 4 && call.body.closing_meter_kwh === 100 && call.body.reason === "Checkout"), "Checkout must send date, meter, version and reason");
  form = [...target.querySelectorAll("details")].find((item) => item.querySelector("summary").textContent === "Chấm dứt hợp đồng").querySelector("form");
  form.elements.effective_on.value = "2026-12-20"; form.elements.termination_type.value = "VIOLATION"; form.elements.reason.value = "Violation";
  form.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(calls.some((call) => call.path === "/contracts/contract/terminate" && call.body.termination_type === "VIOLATION" && call.body.reason === "Violation"), "Termination must send type, date and reason");
  contractStatus = "PENDING_PAYMENT";
  await renderManagerContracts(target, context);
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Xác nhận hủy chưa thanh toán").click();
  await settle();
  check(calls.some((call) => call.path === "/contracts/contract/confirm-cancel" && call.body.expected_version === 4 && call.body.application_expected_version === 8), "Unpaid cancellation must use current contract and application versions");
  contractStatus = "ACTIVE";

  await renderBilling(target, context);
  const createInvoice = target.querySelector('[data-action="create-invoice"]');
  check(Boolean(createInvoice), "Manager billing must provide manual invoice creation");
  for (const [name,value] of Object.entries({
    type:"FEE", student_id:"student", period_start:"2026-12-01", period_end:"2026-12-31",
    amount:"125.50", due_at:"2026-12-30T12:00", reason:"Admin fee"
  })) createInvoice.elements[name].value=value;
  createInvoice.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(calls.some((call) =>
    call.path === "/invoices" && call.method === "POST" &&
    call.body.type === "FEE" && call.body.student_id === "student" &&
    call.body.amount === "125.50" && call.body.reason === "Admin fee"
  ), "Manual fee invoice must send the student, amount and reason");

  const adjust = target.querySelector('[data-action="adjust-invoice"]');
  check(Boolean(adjust), "Unpaid invoice must support financial adjustment");
  adjust.elements.kind.value = "CHARGE"; adjust.elements.amount.value = "25.00"; adjust.elements.reason.value = "Late charge";
  adjust.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(calls.some((call) => call.path === "/invoices/invoice/adjust" && call.body.kind === "CHARGE" && call.body.amount === "25.00"), "Invoice adjustment must send kind and amount");

  const voidInvoice = target.querySelector('[data-action="void-invoice"]');
  if (voidInvoice) {
    voidInvoice.click();
    await settle();
  }
  check(calls.some((call) => call.path === "/invoices/invoice/void" && call.body.expected_version === 2), "Unpaid invoice void must send current version and reason");

  const payment = target.querySelector('[data-action="record-payment"]');
  check(!payment.elements.amount, "Payment must not allow partial amounts");
  payment.elements.paid_at.value = "2026-12-20T12:00";
  payment.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(calls.some((call) => call.path === "/invoices/invoice/record-payment" && call.body.expected_version === 2 && !("amount" in call.body)), "Payment must send full-payment date and version only");
  const meter = target.querySelector('[data-action="record-meter"]');
  for (const [name,value] of Object.entries({room_id:"room",stay_period_id:"period",billing_month:"2026-12-01",start_kwh:"10",end_kwh:"15",due_at:"2026-12-30T12:00"})) meter.elements[name].value=value;
  meter.dispatchEvent(new Event("submit", {bubbles:true,cancelable:true}));
  await settle();
  check(calls.some((call) => call.path === "/rooms/room/meter-readings" && call.body.end_kwh === 15 && !("amount" in call.body)), "Meter input must leave invoice calculation to server");
  context.auth.user.role = "ADMIN";
  await renderBilling(target, context);
  check(!target.querySelector('[data-action="record-payment"]'), "Admin must not see Manager-only payment actions");
  context.auth.user.role = "MANAGER";
  invoiceStatus = "PAID";
  activeRestriction = true;
  await renderBilling(target, context);
  check(target.textContent.includes("2026-12-20"), "Paid invoice must display its recorded payment date");
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Gỡ hạn chế").click();
  await settle();
  check(calls.some((call) => call.path === "/invoices/invoice/release-restrictions" && call.body.reason === "Reason"), "Restriction release requires confirmation and reason");

  await renderIncidents(target, context);
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Tiếp nhận").click();
  await settle();
  check(calls.some((call) => call.path === "/incidents/incident/transition" && call.body.to_status === "RECEIVED"), "Manager must be able to advance an incident");
  context.auth.user.role = "STUDENT";
  await renderIncidents(target, context);
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Đóng sự cố").click();
  await settle();
  check(calls.some((call) => call.path === "/incidents/incident/close"), "Student must be able to close own incident");
  await renderAnnouncements(target, context);
  check(!target.querySelector('[data-action="create-announcement"]'), "Students must not see notice editing");
  context.auth.user.role = "MANAGER";
  await renderAnnouncements(target, context);
  [...target.querySelectorAll("button")].find((button) => button.textContent === "Công bố").click();
  await settle();
  check(calls.some((call) => call.path === "/announcements/notice/publish"), "Manager must be able to publish notices");
} catch (error) {
  failures.push(`Test setup or execution failed: ${error.message}`);
}
output.textContent = failures.length ? `FAIL\n${failures.join("\n")}` : "PASS";
document.title = failures.length ? "FAIL" : "PASS";
