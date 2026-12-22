import { allPages, element, startPage } from "./student-ui.js";
import { actionButton, makeForm, optional, reasonFor } from "./manager-ui.js";
import { enumLabel } from "../localization.js";

const genders = [["", "Không chỉ định"], ["MALE", "Nam"], ["FEMALE", "Nữ"]];
const statuses = [["ACTIVE", "Hoạt động"], ["INACTIVE", "Ngừng hoạt động"]];
const roomStatuses = [["ACTIVE", "Hoạt động"], ["MAINTENANCE", "Bảo trì"], ["INACTIVE", "Ngừng hoạt động"]];
const capacities = [["4", "4"], ["6", "6"], ["8", "8"]];

function details(title, form) {
  const wrapper = element("details");
  wrapper.append(element("summary", title), form);
  return wrapper;
}

function zoneFields(item = {}) {
  return [
    { name: "code", label: "Mã", value: item.code },
    { name: "name", label: "Tên", value: item.name },
    { name: "gender_designation", label: "Giới tính", choices: genders, value: item.gender_designation || "", required: false },
    { name: "status", label: "Trạng thái", choices: statuses, value: item.status || "ACTIVE" }
  ];
}

function roomFields(item = {}) {
  return [
    { name: "code", label: "Mã phòng", value: item.code },
    { name: "capacity", label: "Sức chứa", choices: capacities, value: item.capacity || 4 },
    { name: "gender_designation", label: "Giới tính", choices: genders, value: item.gender_designation || "", required: false },
    { name: "operational_status", label: "Trạng thái vận hành", choices: roomStatuses, value: item.operational_status || "ACTIVE" }
  ];
}

function convert(values, isRoom) {
  const result = { ...values, gender_designation: optional(values.gender_designation) };
  if (isRoom) result.capacity = Number(values.capacity);
  return result;
}

export async function renderFacilities(container, context, search = "", capacity = "", operationalStatus = "") {
  const { section, loading } = startPage(container, "Quản lý khu, tầng và phòng");
  const query = new URLSearchParams();
  if (search) query.set("search", search);
  if (capacity) query.set("capacity", capacity);
  if (operationalStatus) query.set("operational_status", operationalStatus);
  const [zones, floors, rooms] = await Promise.all([
    allPages(context.api, "/zones"),
    allPages(context.api, "/floors"),
    allPages(context.api, `/rooms?${query}`)
  ]);
  loading.remove();
  const refresh = () => renderFacilities(container, context, search, capacity, operationalStatus);
  section.append(makeForm([
    { name: "search", label: "Tìm mã hoặc tên", value: search, required: false },
    { name: "capacity", label: "Sức chứa", choices: [["", "Tất cả"], ...capacities], value: capacity, required: false },
    { name: "operational_status", label: "Trạng thái phòng", choices: [["", "Tất cả"], ...roomStatuses], value: operationalStatus, required: false }
  ], "Tìm kiếm", async (values) => renderFacilities(container, context, values.search.trim(), values.capacity, values.operational_status), context));
  const zoneOptions = zones.map((zone) => [zone.id, `${zone.code} – ${zone.name}`]);
  const zoneNames = new Map(zones.map((zone) => [zone.id, zone.code]));
  const floorOptions = floors.map((floor) => [floor.id, `${zoneNames.get(floor.zone_id)} / ${floor.code}`]);
  const floorNames = new Map(floorOptions);
  const matchesSearch = (record) => !search || `${record.code} ${record.name || ""}`.toLocaleLowerCase().includes(search.toLocaleLowerCase());
  const matchingZones = zones.filter(matchesSearch);
  const matchingFloors = floors.filter(matchesSearch);

  section.append(element("h2", "Thêm cơ sở vật chất"));
  section.append(details("Thêm khu", makeForm(zoneFields(), "Tạo khu", async (values) => {
    await context.api.request("/zones", { method: "POST", body: convert(values, false) });
    await refresh();
  }, context, "create-zone")));
  if (!zoneOptions.length) section.append(element("p", "Cần có khu để thêm tầng."));
  else section.append(details("Thêm tầng", makeForm([
    { name: "zone_id", label: "Khu", choices: zoneOptions }, ...zoneFields()
  ], "Tạo tầng", async (values) => {
    const { zone_id, ...data } = values;
    await context.api.request(`/zones/${encodeURIComponent(zone_id)}/floors`, { method: "POST", body: convert(data, false) });
    await refresh();
  }, context, "create-floor")));
  if (!floorOptions.length) section.append(element("p", "Cần có tầng để thêm phòng."));
  else section.append(details("Thêm phòng", makeForm([
    { name: "floor_id", label: "Tầng", choices: floorOptions }, ...roomFields()
  ], "Tạo phòng", async (values) => {
    const { floor_id, ...data } = values;
    await context.api.request(`/floors/${encodeURIComponent(floor_id)}/rooms`, { method: "POST", body: convert(data, true) });
    await refresh();
  }, context, "create-room")));

  section.append(element("h2", "Khu"));
  if (!matchingZones.length) section.append(element("p", "Không có khu phù hợp."));
  for (const zone of matchingZones) {
    const card = element("article", undefined, "record");
    card.append(element("h3", `${zone.code} – ${zone.name}`), element("p", `Trạng thái: ${enumLabel(zone.status)}`));
    card.append(details("Chỉnh sửa", makeForm([
      ...zoneFields(zone), { name: "reason", label: "Lý do thay đổi", type: "textarea" }
    ], "Lưu", async (values) => {
      if (!context.confirm("Cập nhật khu này?")) return;
      const { reason, ...data } = values;
      await context.api.request(`/zones/${encodeURIComponent(zone.id)}`, {
        method: "PATCH", body: { ...convert(data, false), reason: reason.trim() }
      });
      await refresh();
    }, context)));
    card.append(actionButton("Xóa mềm", async () => {
      const reason = reasonFor(context, "Lý do xóa khu:");
      if (!reason || !context.confirm("Xóa mềm khu này?")) return;
      await context.api.request(`/zones/${encodeURIComponent(zone.id)}`, { method: "DELETE", body: { reason } });
      await refresh();
    }, context));
    section.append(card);
  }

  section.append(element("h2", "Tầng"));
  if (!matchingFloors.length) section.append(element("p", "Không có tầng phù hợp."));
  for (const floor of matchingFloors) {
    const card = element("article", undefined, "record");
    card.append(element("h3", `${floor.code} – ${floor.name}`), element("p", `Khu: ${zoneNames.get(floor.zone_id)} · ${enumLabel(floor.status)}`));
    card.append(details("Chỉnh sửa", makeForm([
      ...zoneFields(floor), { name: "reason", label: "Lý do thay đổi", type: "textarea" }
    ], "Lưu", async (values) => {
      if (!context.confirm("Cập nhật tầng này?")) return;
      const { reason, ...data } = values;
      await context.api.request(`/floors/${encodeURIComponent(floor.id)}`, {
        method: "PATCH", body: { ...convert(data, false), reason: reason.trim() }
      });
      await refresh();
    }, context)));
    card.append(actionButton("Xóa mềm", async () => {
      const reason = reasonFor(context, "Lý do xóa tầng:");
      if (!reason || !context.confirm("Xóa mềm tầng này?")) return;
      await context.api.request(`/floors/${encodeURIComponent(floor.id)}`, { method: "DELETE", body: { reason } });
      await refresh();
    }, context));
    section.append(card);
  }

  section.append(element("h2", "Phòng"));
  if (!rooms.length) section.append(element("p", "Không có phòng phù hợp."));
  for (const room of rooms) {
    const card = element("article", undefined, "record");
    card.append(element("h3", `Phòng ${room.code}`), element("p", `${floorNames.get(room.floor_id)} · ${room.occupancy}/${room.capacity} · ${enumLabel(room.availability_status)}`));
    card.append(details("Chỉnh sửa", makeForm([
      ...roomFields(room), { name: "reason", label: "Lý do thay đổi", type: "textarea" }
    ], "Lưu", async (values) => {
      if (!context.confirm("Cập nhật phòng này?")) return;
      const { reason, ...data } = values;
      await context.api.request(`/rooms/${encodeURIComponent(room.id)}`, {
        method: "PATCH", body: { ...convert(data, true), expected_version: room.version_id, reason: reason.trim() }
      });
      await refresh();
    }, context)));
    card.append(actionButton("Xóa mềm", async () => {
      const reason = reasonFor(context, "Lý do xóa phòng:");
      if (!reason || !context.confirm("Xóa mềm phòng này?")) return;
      await context.api.request(`/rooms/${encodeURIComponent(room.id)}`, {
        method: "DELETE", body: { reason, expected_version: room.version_id }
      });
      await refresh();
    }, context));
    section.append(card);
  }
}
