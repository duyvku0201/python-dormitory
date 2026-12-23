import { allPages, element, startPage, statusBadge } from "./student-ui.js";
import { makeForm } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

export async function renderFacilities(container, context) {
  const { section, loading } = startPage(container, "Cơ sở vật chất");
  const [zones, floors, rooms] = await Promise.all([
    allPages(context.api, "/zones"),
    allPages(context.api, "/floors"),
    allPages(context.api, "/rooms"),
  ]);
  loading.remove();

  // Horizontal tab row for Thêm khu / Thêm tầng / Thêm phòng
  const tabBar = element("div", undefined, "action-tab-bar");
  const panelContainer = element("div");
  const tabs = [
    {
      id: "zone",
      label: "Thêm khu",
      build: () =>
        makeForm(
          [
            { name: "code", label: "Mã khu (VD: D)" },
            { name: "name", label: "Tên khu" },
            { name: "gender_designation", label: "Giới tính", choices: [["", "Hỗn hợp"], ["MALE", "Nam"], ["FEMALE", "Nữ"]], required: false },
          ],
          "Tạo khu",
          async (values) => {
            await context.api.request("/zones", { method: "POST", body: values });
            await renderFacilities(container, context);
          },
          context
        ),
    },
    {
      id: "floor",
      label: "Thêm tầng",
      build: () =>
        makeForm(
          [
            { name: "zone_id", label: "Thuộc khu", choices: zones.map((z) => [z.id, `${z.code} — ${z.name}`]) },
            { name: "code", label: "Mã tầng (VD: A3)" },
            { name: "name", label: "Tên tầng" },
          ],
          "Tạo tầng",
          async (values) => {
            const { zone_id, ...body } = values;
            await context.api.request(`/zones/${encodeURIComponent(zone_id)}/floors`, { method: "POST", body });
            await renderFacilities(container, context);
          },
          context
        ),
    },
    {
      id: "room",
      label: "Thêm phòng",
      build: () =>
        makeForm(
          [
            { name: "floor_id", label: "Thuộc tầng", choices: floors.map((f) => [f.id, `${f.code} — ${f.name}`]) },
            { name: "code", label: "Mã phòng (VD: A301)" },
            { name: "capacity", label: "Sức chứa", choices: [["4", "4 người"], ["6", "6 người"], ["8", "8 người"]] },
          ],
          "Tạo phòng",
          async (values) => {
            const { floor_id, ...body } = values;
            await context.api.request(`/floors/${encodeURIComponent(floor_id)}/rooms`, {
              method: "POST",
              body: { ...body, capacity: Number(body.capacity) },
            });
            await renderFacilities(container, context);
          },
          context
        ),
    },
  ];

  let activeTab = null;
  const tabButtons = new Map();
  const tabPanels = new Map();

  for (const t of tabs) {
    const btn = element("button", t.label, "action-tab-btn");
    btn.type = "button";
    const panel = element("div", undefined, "action-tab-panel");
    panel.hidden = true;
    panel.append(t.build());

    btn.addEventListener("click", () => {
      const closing = activeTab === t.id;
      activeTab = closing ? null : t.id;
      for (const [id, b] of tabButtons) b.classList.toggle("active", id === activeTab);
      for (const [id, p] of tabPanels) p.hidden = id !== activeTab;
    });

    tabButtons.set(t.id, btn);
    tabPanels.set(t.id, panel);
    tabBar.append(btn);
    panelContainer.append(panel);
  }
  section.append(tabBar, panelContainer);

  // Structured Zone -> Floor -> Room hierarchy
  section.append(element("h2", `Sơ đồ Khu / Tầng / Phòng (${zones.length} khu · ${floors.length} tầng · ${rooms.length} phòng)`));

  for (const zone of zones) {
    const zoneBlock = element("section", undefined, "facility-zone-block");
    const zHead = element("div", undefined, "facility-zone-head");
    const zLeft = element("div");
    zLeft.append(
      element("h3", `${zone.name}`, "record-title"),
      element("div", `Mã khu: ${zone.code}`, "record-sub mono")
    );
    zHead.append(zLeft, statusBadge(zone.status || "ACTIVE", zone.gender_designation ? `Khu ${enumLabel(zone.gender_designation)}` : "Hỗn hợp"));
    zoneBlock.append(zHead);

    const zFloors = floors.filter((f) => f.zone_id === zone.id);
    if (!zFloors.length) {
      zoneBlock.append(element("p", "Chưa có tầng nào trong khu này."));
    }
    for (const floor of zFloors) {
      const fBlock = element("div", undefined, "facility-floor-block");
      fBlock.append(element("strong", `${floor.name} (${floor.code})`));
      const fRooms = rooms.filter((r) => r.floor_id === floor.id);
      if (!fRooms.length) {
        fBlock.append(element("p", "Chưa có phòng nào."));
      } else {
        const grid = element("div", undefined, "facility-room-grid");
        for (const r of fRooms) {
          const rCard = element("div", undefined, "facility-room-card");
          const rHead = element("div");
          rHead.style.display = "flex";
          rHead.style.justifyContent = "space-between";
          rHead.style.alignItems = "center";
          rHead.append(
            element("strong", `Phòng ${r.code}`),
            statusBadge(r.availability_status || r.operational_status, enumLabel(r.availability_status || r.operational_status))
          );
          const used = (r.occupied_beds || 0) + (r.reserved_beds || 0);
          rCard.append(
            rHead,
            element("div", `Sức chứa: ${used} / ${r.capacity} chỗ`, "record-sub"),
            element("div", `Đang ở: ${r.occupied_beds || 0} · Giữ chỗ: ${r.reserved_beds || 0}`, "record-sub")
          );
          grid.append(rCard);
        }
        fBlock.append(grid);
      }
      zoneBlock.append(fBlock);
    }
    section.append(zoneBlock);
  }
}
