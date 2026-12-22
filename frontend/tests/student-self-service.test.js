const results = document.querySelector("#results");
const failures = [];
const check = (condition, message) => { if (!condition) failures.push(message); };
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

try {
  const { renderApplications } = await import("../assets/js/modules/applications.js");
  const { renderContract } = await import("../assets/js/modules/contract.js");
  const { renderInvoices } = await import("../assets/js/modules/invoices.js");
  const requests = [];
  const applications = [
    { id: "pending", status: "PENDING", stay_period_id: "period1", desired_capacity: 4, version_id: 1 },
    { id: "approved", status: "APPROVED", stay_period_id: "period1", desired_capacity: 6, version_id: 2 }
  ];
  let pendingTransfer = false;
  let restricted = false;
  const context = {
    confirm: () => true,
    api: { async request(path, options = {}) {
      requests.push({ path, ...options });
      if (options.method) {
        if (path === "/contracts/contract1/transfer-requests") pendingTransfer = true;
        return {};
      }
      if (path.startsWith("/periods/registration-open")) return { items: [{ id: "period1", name: "Kỳ 1" }, { id: "period2", name: "Kỳ 2" }], total: 2 };
      if (path.startsWith("/applications")) return { items: applications, total: applications.length };
      if (path.startsWith("/contracts/contract1/transfer-room-options")) return { items: [{ id: "room2", code: "102", floor: "1", zone: "A", capacity: 4 }] };
      if (path.startsWith("/contracts")) return { items: [{ id: "contract1", current_room_id: "room1", status: "ACTIVE", version_id: 3, starts_on: "2026-01-01", ends_on: "2026-12-31", has_pending_transfer: pendingTransfer }], total: 1 };
      if (path.startsWith("/invoices")) return { items: [{ id: "invoice1", type: "WATER", amount: "20.00", status: "PAID", due_at: "2026-01-01", paid_at: "2026-01-02" }], total: 1 };
      if (path.startsWith("/restrictions")) return { items: restricted ? [{ status: "ACTIVE", source_invoice_id: "invoice2" }] : [] };
      throw new Error(`Unexpected request: ${path}`);
    } }
  };
  const target = document.createElement("main");
  await renderApplications(target, context);
  const form = target.querySelector("form");
  check([...form.elements.stay_period_id.options].map((option) => option.value).join(",") === "period2",
    "Periods with active applications must not be selectable again");
  form.elements.desired_capacity.value = "6";
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await settle();
  check(requests.some((r) => r.path === "/applications" && r.method === "POST" &&
    r.body.stay_period_id === "period2" && r.body.desired_capacity === 6),
    "Submitting an application must send the chosen period and capacity");
  const cancelButtons = [...target.querySelectorAll("button")].filter((b) => b.textContent === "Hủy đơn");
  check(cancelButtons.length === 1, "Only preapproval applications may be cancelled");
  cancelButtons[0].click();
  await settle();
  check(requests.some((r) => r.path === "/applications/pending/cancel" && r.body.expected_version === 1),
    "Cancellation must use the current application version");

  await renderContract(target, context);
  const transfer = target.querySelector("form");
  transfer.elements.target_room_id.value = "room2";
  transfer.elements.reason.value = "Synthetic reason";
  transfer.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await settle();
  check(requests.some((r) => r.path === "/contracts/contract1/transfer-requests" &&
    r.body.target_room_id === "room2" && r.body.expected_version === 3),
    "Transfer request must use the selected room and current contract version");
  await renderContract(target, context);
  check(!target.querySelector("form") && target.textContent.includes("chờ xét duyệt"),
    "A pending transfer must remain visible and cannot be submitted again");

  restricted = true;
  await renderApplications(target, context);
  check(target.querySelector('button[type="submit"]').disabled,
    "An active registration restriction must disable application submission");
  await renderInvoices(target, context);
  check(target.textContent.includes("20.00") && target.textContent.includes("2026-01-02"),
    "Invoice view must show recorded payment details");
  check(target.textContent.includes("Đang hoạt động"), "Invoice view must show registration restrictions");
  check(!target.querySelector("form, button"), "Student invoice view must remain read-only");
} catch (error) {
  failures.push(`Test setup or execution failed: ${error.message}`);
}
results.textContent = failures.length ? `FAIL\n${failures.join("\n")}` : "PASS";
document.title = failures.length ? "FAIL" : "PASS";
