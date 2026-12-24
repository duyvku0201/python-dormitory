import { allPages, element, failureMessage, feedback, fetchPage, formatDate, formatVND, infoGrid, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

function splitPeriodInfo(period) {
  const name = String(period?.name || "");
  const yearMatch = name.match(/(\d{4}\s*[–-]\s*\d{4})/);
  const academicYear = yearMatch ? yearMatch[1].replace(/\s+/g, "") : "—";
  const termName = name.replace(/\s*\(\d{4}\s*[–-]\s*\d{4}\)\s*/, "").trim() || name;
  return { academicYear, termName };
}

export async function renderApplications(container, context, page = 1) {
  const { section, loading } = startPage(container, "Đơn đăng ký nội trú");
  const [periods, appPage, restrictions] = await Promise.all([
    allPages(context.api, "/periods/registration-open"),
    fetchPage(context.api, "/applications", page, PAGE_SIZE),
    context.api.request("/restrictions?status=ACTIVE"),
  ]);
  const { items: applications, total, page: currentPage, pageSize } = appPage;
  loading.remove();

  if (restrictions.items?.length) {
    const alertBox = element("article", undefined, "record");
    alertBox.style.borderColor = "#f2c8c8";
    alertBox.style.background = "var(--danger-bg)";
    alertBox.append(
      element("strong", "Tài khoản đang bị hạn chế đăng ký"),
      element("p", restrictions.items[0].reason || "Vui lòng thanh toán hóa đơn điện quá hạn và liên hệ Quản lý KTX.")
    );
    section.append(alertBox);
  }

  // New application card with separated Academic Year & Semester selectors
  const formCard = element("article", undefined, "record");
  const fHead = element("div", undefined, "record-head");
  fHead.append(element("h2", "Gửi đơn đăng ký kỳ mới", "record-title"));
  formCard.append(fHead);

  if (!periods.length) {
    formCard.append(element("p", "Hiện chưa có kỳ nội trú nào mở đăng ký."));
  } else {
    const form = element("form");

    const periodLabel = element("label", "Kỳ nội trú đang mở");
    const periodSelect = element("select");
    periodSelect.name = "stay_period_id";
    periodSelect.required = true;
    for (const p of periods) {
      const opt = element(
        "option",
        `${p.name} (${formatDate(p.starts_on)} – ${formatDate(p.ends_on)})`
      );
      opt.value = p.id;
      periodSelect.append(opt);
    }
    periodLabel.append(periodSelect);

    const capLabel = element("label", "Sức chứa mong muốn");
    const capSelect = element("select");
    capSelect.name = "desired_capacity";
    for (const c of ["4", "6", "8"]) {
      const opt = element("option", `Phòng ${c} người`);
      opt.value = c;
      capSelect.append(opt);
    }
    capLabel.append(capSelect);

    const submit = element("button", "Gửi đơn đăng ký", "button");
    submit.type = "submit";
    const { status, error } = feedback();
    form.append(periodLabel, capLabel, submit, status, error);
    formCard.append(form);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      status.textContent = "";
      error.textContent = "";
      submit.disabled = true;
      try {
        await context.api.request("/applications", {
          method: "POST",
          body: {
            stay_period_id: periodSelect.value,
            desired_capacity: Number(capSelect.value),
          },
        });
        status.className = "success";
        status.textContent = "Đã gửi đơn đăng ký thành công.";
        await renderApplications(container, context);
      } catch (failure) {
        error.textContent = failureMessage(failure);
      } finally {
        submit.disabled = false;
      }
    });
  }
  section.append(formCard);

  // List of submitted applications
  section.append(element("h2", `Danh sách đơn đã nộp (${total})`));
  if (!applications.length) {
    section.append(element("p", "Bạn chưa có đơn đăng ký nào."));
    return;
  }

  for (const app of applications) {
    const periodId = app.stay_period_id;
    const period = periods.find((p) => p.id === periodId);
    const { academicYear, termName } = splitPeriodInfo(period || { name: app.stay_period_name || periodId });
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", `${termName} · ${academicYear}`, "record-title"),
      element("div", `Mã đơn: ${app.id}`, "record-sub mono")
    );
    head.append(left, statusBadge(app.status, enumLabel(app.status)));
    card.append(
      head,
      infoGrid([
        ["Năm học", academicYear],
        ["Học kỳ", termName],
        ["Sức chứa mong muốn", `${app.desired_capacity || "—"} người`],
        ["Ngày nộp", formatDate(app.submitted_at)],
        ["Giá phòng tham khảo", period ? formatVND(period.room_total_price) : "—"],
      ])
    );

    if (["PENDING", "UNDER_REVIEW"].includes(app.status)) {
      const actions = element("div", undefined, "record-actions");
      const cancelBtn = element("button", "Hủy đơn", "button button-secondary");
      cancelBtn.type = "button";
      const fb = feedback();
      cancelBtn.addEventListener("click", async () => {
        if (!context.confirm("Xác nhận hủy đơn đăng ký này?")) return;
        try {
          await context.api.request(`/applications/${encodeURIComponent(app.id)}/cancel`, {
            method: "POST",
            body: { expected_version: app.version_id },
          });
          await renderApplications(container, context);
        } catch (err) {
          fb.error.textContent = failureMessage(err);
        }
      });
      actions.append(cancelBtn, fb.status, fb.error);
      card.append(actions);
    }
    section.append(card);
  }
  section.append(
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderApplications(container, context, nextPage),
    })
  );
}
