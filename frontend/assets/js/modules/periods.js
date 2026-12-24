import { element, fetchPage, formatDate, formatVND, infoGrid, paginationControls, startPage, statusBadge } from "./student-ui.js";
import { makeForm } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const PAGE_SIZE = 20;

export async function renderPeriods(container, context, statusFilter = "", page = 1) {
  const { section, loading } = startPage(container, "Kỳ nội trú & biểu phí");
  const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  const { items: periods, total, page: currentPage, pageSize } = await fetchPage(
    context.api,
    `/periods${query}`,
    page,
    PAGE_SIZE
  );
  loading.remove();

  // Create period form with separated Học kỳ & Năm học dropdowns
  const createBox = element("details");
  createBox.append(element("summary", "Tạo kỳ nội trú mới"));
  createBox.append(
    makeForm(
      [
        {
          name: "term_name",
          label: "Học kỳ",
          choices: [
            ["Học kỳ 1", "Học kỳ 1"],
            ["Học kỳ 2", "Học kỳ 2"],
            ["Học kỳ hè", "Học kỳ hè"],
          ],
        },
        {
          name: "academic_year",
          label: "Năm học",
          value: "2026–2027",
          choices: [
            ["2025–2026", "2025–2026"],
            ["2026–2027", "2026–2027"],
            ["2027–2028", "2027–2028"],
          ],
        },
        { name: "starts_on", label: "Ngày bắt đầu", type: "date" },
        { name: "ends_on", label: "Ngày kết thúc", type: "date" },
        { name: "room_total_price", label: "Giá phòng/kỳ (VNĐ)", type: "number" },
        { name: "water_fee_per_student", label: "Phí nước/SV/kỳ (VNĐ)", type: "number" },
        {
          name: "status",
          label: "Trạng thái",
          value: "DRAFT",
          choices: [
            ["DRAFT", "Bản nháp"],
            ["OPEN", "Mở đăng ký"],
            ["CLOSED", "Đã đóng"],
          ],
        },
      ],
      "Tạo kỳ nội trú",
      async (values) => {
        await context.api.request("/periods", {
          method: "POST",
          body: {
            name: `${values.term_name} (${values.academic_year})`,
            starts_on: values.starts_on,
            ends_on: values.ends_on,
            room_total_price: values.room_total_price,
            water_fee_per_student: values.water_fee_per_student,
            status: values.status,
          },
        });
        await renderPeriods(container, context, statusFilter);
      },
      context
    )
  );
  section.append(createBox);

  section.append(element("h2", `Danh sách kỳ nội trú (${total})`));
  if (!periods.length) {
    section.append(element("p", "Chưa có kỳ nội trú nào."));
    return;
  }

  for (const period of periods) {
    const card = element("article", undefined, "record");
    const head = element("div", undefined, "record-head");
    const left = element("div");
    left.append(
      element("h3", period.name, "record-title"),
      element("div", `Mã kỳ: ${period.id}`, "record-sub mono")
    );
    head.append(left, statusBadge(period.status || "ACTIVE", enumLabel(period.status || "ACTIVE")));

    card.append(
      head,
      infoGrid([
        ["Bắt đầu", formatDate(period.starts_on)],
        ["Kết thúc", formatDate(period.ends_on)],
        ["Giá phòng / kỳ", formatVND(period.room_total_price)],
        ["Phí nước / SV / kỳ", formatVND(period.water_fee_per_student)],
      ])
    );

    // Merged single-row actions: Chỉnh sửa kỳ | Đơn giá điện
    const actionRow = element("div", undefined, "inline-action-row");
    const editBtn = element("button", "Chỉnh sửa kỳ", "action-tab-btn");
    editBtn.type = "button";
    const tariffBtn = element("button", "Đơn giá điện", "action-tab-btn");
    tariffBtn.type = "button";

    const editPanel = element("div", undefined, "action-tab-panel");
    editPanel.hidden = true;
    const statusChoices =
      period.status === "CLOSED"
        ? [["CLOSED", "Đã đóng"]]
        : period.status === "OPEN"
          ? [
              ["OPEN", "Mở đăng ký"],
              ["CLOSED", "Đã đóng"],
            ]
          : [
              ["DRAFT", "Bản nháp"],
              ["OPEN", "Mở đăng ký"],
              ["CLOSED", "Đã đóng"],
            ];

    editPanel.append(
      makeForm(
        [
          { name: "starts_on", label: "Ngày bắt đầu", type: "date", value: period.starts_on || "" },
          { name: "ends_on", label: "Ngày kết thúc", type: "date", value: period.ends_on || "" },
          { name: "room_total_price", label: "Giá phòng/kỳ (VNĐ)", type: "number", value: period.room_total_price || "" },
          { name: "water_fee_per_student", label: "Phí nước/SV/kỳ (VNĐ)", type: "number", value: period.water_fee_per_student || "" },
          { name: "status", label: "Trạng thái", value: period.status || "DRAFT", choices: statusChoices },
          { name: "reason", label: "Lý do chỉnh sửa" },
        ],
        "Lưu thay đổi",
        async (values) => {
          await context.api.request(`/periods/${encodeURIComponent(period.id)}`, {
            method: "PATCH",
            body: values,
          });
          await renderPeriods(container, context, statusFilter);
        },
        context
      )
    );

    const tariffPanel = element("div", undefined, "action-tab-panel");
    tariffPanel.hidden = true;
    const tariffList = element("div");
    tariffPanel.append(
      tariffList,
      makeForm(
        [
          { name: "effective_month", label: "Tháng áp dụng", type: "month" },
          { name: "unit_price", label: "Đơn giá (VNĐ/kWh)", type: "number" },
        ],
        "Thêm đơn giá điện",
        async (values) => {
          await context.api.request(`/periods/${encodeURIComponent(period.id)}/tariffs`, {
            method: "POST",
            body: {
              effective_month: `${values.effective_month}-01`,
              unit_price: values.unit_price,
            },
          });
          await renderPeriods(container, context, statusFilter);
        },
        context
      )
    );

    editBtn.addEventListener("click", () => {
      const open = editPanel.hidden;
      editPanel.hidden = !open;
      tariffPanel.hidden = true;
      editBtn.classList.toggle("active", open);
      tariffBtn.classList.remove("active");
    });

    tariffBtn.addEventListener("click", async () => {
      const open = tariffPanel.hidden;
      tariffPanel.hidden = !open;
      editPanel.hidden = true;
      tariffBtn.classList.toggle("active", open);
      editBtn.classList.remove("active");
      if (open && !tariffList.dataset.loaded) {
        tariffList.dataset.loaded = "1";
        const { items } = await context.api.request(`/periods/${encodeURIComponent(period.id)}/tariffs`);
        tariffList.replaceChildren();
        if (!items?.length) {
          tariffList.append(element("p", "Chưa có biểu giá điện nào."));
        } else {
          for (const t of items) {
            tariffList.append(element("p", `Tháng ${t.effective_month}: ${formatVND(t.unit_price)} / kWh`));
          }
        }
      }
    });

    actionRow.append(editBtn, tariffBtn);
    card.append(actionRow, editPanel, tariffPanel);
    section.append(card);
  }
  section.append(
    paginationControls({
      page: currentPage,
      pageSize,
      total,
      onPageChange: (nextPage) => renderPeriods(container, context, statusFilter, nextPage),
    })
  );
}
