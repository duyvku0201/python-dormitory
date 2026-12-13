const configuredBase = document.querySelector('meta[name="api-base"]')?.content;
if (!configuredBase) throw new Error("Missing API base configuration");

export const API_BASE = configuredBase.replace(/\/+$/, "");
