const configuredBase = document.querySelector('meta[name="api-base"]')?.content;
if (!configuredBase) throw new Error("Thiếu cấu hình địa chỉ API.");

export const API_BASE = configuredBase.replace(/\/+$/, "");
