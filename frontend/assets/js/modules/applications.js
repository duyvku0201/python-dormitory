import { allPages, element, failureMessage, feedback, formatDate, formatVND, infoGrid, startPage, statusBadge } from "./student-ui.js";
import { enumLabel } from "../localization.js";

function splitPeriodInfo(period) {
  const name = String(period?.name || "");
  const yearMatch = name.match(/(\d{4}\s*[–-]\s*\d{4})/);
  const academicYear = period?.academic_year || (yearMatch ? yearMatch[1].replace(/\s+/g, "") : "2026–2027");
  const termName = period?.term_name || name.replace(/\s*\(\d{4}\s*[–-]\s*\d{4}\)\s*/, "").trim() || name;
  return { academicYear, termName };
}

export async function renderApplications(container, context) {
  const { section, loading } = startPage(container, "Đơn đăng ký nội trú");
  const [periods, applications, restrictions] = await Promise.all([
    allPages(context.api, "/periods/registration-open"),
    allPages(context.api, "/applications"),
    context.api.request("/restrictions?status=ACTIVE"),
  ]);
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
    const enriched = periods.map((p) => ({ ...p, ...splitPeriodInfo(p) }));

    const form = element("form");

    const termLabel = element("label", "Học kỳ");
    const termSelect = element("select");
    termSelect.name = "term_code";
    termSelect.required = true;
    for (const [val, text] of [
      ["HK1", "Học kỳ 1"],
      ["HK2", "Học kỳ 2"],
      ["HKH", "Học kỳ hè"],
    ]) {
      const opt = element("option", text);
      opt.value = val;
      termSelect.append(opt);
    }
    termLabel.append(termSelect);

    const yearLabel = element("label", "Năm học");
    const yearSelect = element("select");
    yearSelect.name = "academic_year";
    yearSelect.required = true;
    for (const y of ["2025–2026", "2026–2027", "2027–2028"]) {
      const opt = element("option", y);
      opt.value = y;
      if (y === "2026–2027") opt.selected = true;
      yearSelect.append(opt);
    }
    yearLabel.append(yearSelect);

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
    form.append(termLabel, yearLabel, capLabel, submit, status, error);
    formCard.append(form);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      status.textContent = "";
      error.textContent = "";
      submit.disabled = true;
      try {
        const termNeedle = termSelect.value === "HK1" ? "1" : termSelect.value === "HK2" ? "2" : "hè";
        const matched = enriched.find(
          (p) => p.academicYear === yearSelect.value && p.termName.toLowerCase().includes(termNeedle)
        );
        if (!matched) {
          throw new Error("Học kỳ và năm học bạn chọn hiện chưa mở đăng ký.");
        }
        await context.api.request("/applications", {
          method: "POST",
          body: {
            stay_period_id: matched.id,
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
  section.append(element("h2", "Danh sách đơn đã nộp"));
  if (!applications.length) {
    section.append(element("p", "Bạn chưa có đơn đăng ký nào."));
    return;
  }

  for (const app of applications) {
    const periodId = app.stay_period_id ?? app.period_id;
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
        ["Phòng được duyệt", app.assigned_room_id || "Chưa phân bổ"],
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
            body: { expected_version: app.version_id ?? app.version ?? 1 },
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
}
