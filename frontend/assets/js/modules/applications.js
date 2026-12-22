import { allPages, element, failureMessage, feedback, startPage } from "./student-ui.js";
import { enumLabel } from "../localization.js";

export async function renderApplications(container, context) {
  const { section, loading } = startPage(container, "Đơn đăng ký nội trú");
  const [periods, applications, restrictions] = await Promise.all([
    allPages(context.api, "/periods/registration-open"),
    allPages(context.api, "/applications"),
    context.api.request("/restrictions?status=ACTIVE")
  ]);
  if (!Array.isArray(restrictions.items)) throw new Error("Dữ liệu hạn chế không hợp lệ.");
  const activePeriods = new Set(applications
    .filter((item) => ["PENDING", "UNDER_REVIEW", "APPROVED"].includes(item.status))
    .map((item) => item.stay_period_id));
  const availablePeriods = periods.filter((item) => !activePeriods.has(item.id));
  const periodNames = new Map(periods.map((item) => [item.id, item.name]));
  const restricted = restrictions.items.some((item) => item.status === "ACTIVE");
  loading.remove();
  const form = element("form");
  const periodLabel = element("label", "Kỳ đăng ký");
  periodLabel.htmlFor = "stay_period_id";
  const period = element("select");
  period.id = period.name = "stay_period_id";
  period.required = true;
  for (const item of availablePeriods) {
    const option = element("option", `${item.name} (${item.starts_on || ""} – ${item.ends_on || ""})`);
    option.value = item.id;
    period.append(option);
  }
  const capacityLabel = element("label", "Sức chứa mong muốn");
  capacityLabel.htmlFor = "desired_capacity";
  const capacity = element("select");
  capacity.id = capacity.name = "desired_capacity";
  for (const value of [4, 6, 8]) {
    const option = element("option", `${value} người`);
    option.value = String(value);
    capacity.append(option);
  }
  const submit = element("button", "Gửi đơn", "button");
  submit.type = "submit";
  submit.disabled = availablePeriods.length === 0 || restricted;
  const { status, error } = feedback();
  form.append(periodLabel, period, capacityLabel, capacity, submit, status, error);
  if (restricted) section.append(element("p", "Bạn đang bị hạn chế đăng ký. Liên hệ quản lý để được hỗ trợ."));
  else if (!availablePeriods.length) section.append(element("p", "Hiện không có kỳ đủ điều kiện đăng ký."));
  section.append(form);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    status.textContent = "";
    submit.disabled = true;
    try {
      await context.api.request("/applications", {
        method: "POST",
        body: { stay_period_id: period.value, desired_capacity: Number(capacity.value) }
      });
      await renderApplications(container, context);
      container.querySelector('[role="status"]').textContent = "Đã gửi đơn.";
    } catch (failure) {
      error.textContent = failureMessage(failure);
      submit.disabled = availablePeriods.length === 0 || restricted;
    }
  });
  section.append(element("h2", "Đơn của bạn"));
  if (!applications.length) section.append(element("p", "Chưa có đơn đăng ký."));
  for (const application of applications) {
    const card = element("article", undefined, "record");
    card.append(element("p", `Kỳ: ${periodNames.get(application.stay_period_id) || application.stay_period_id} · Sức chứa: ${application.desired_capacity} · Trạng thái: ${enumLabel(application.status)}`));
    if (application.rejection_reason) card.append(element("p", `Lý do: ${application.rejection_reason}`));
    if (["PENDING", "UNDER_REVIEW"].includes(application.status)) {
      const cancel = element("button", "Hủy đơn", "button");
      cancel.type = "button";
      const result = feedback();
      cancel.addEventListener("click", async () => {
        if (!context.confirm("Bạn có chắc muốn hủy đơn này?")) return;
        cancel.disabled = true;
        result.error.textContent = "";
        try {
          await context.api.request(`/applications/${encodeURIComponent(application.id)}/cancel`, {
            method: "POST", body: { expected_version: application.version_id }
          });
          await renderApplications(container, context);
          container.querySelector('[role="status"]').textContent = "Đã hủy đơn.";
        } catch (failure) {
          result.error.textContent = failureMessage(failure);
          cancel.disabled = false;
        }
      });
      card.append(cancel, result.status, result.error);
    }
    section.append(card);
  }
}
