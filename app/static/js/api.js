// Alle Aufrufe an das Backend an einer Stelle
import { settings } from "./dom.js";

// Kennung dieses Browsers: trennt die Projekte, ist aber kein Zugriffsschutz.
// Nicht crypto.randomUUID(): Das gibt es nur über https oder localhost.
function workspaceId() {
  let id = settings.get("workspace");
  if (!/^[0-9a-f]{32}$/.test(id)) {
    id = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
    settings.set("workspace", id);
  }
  return String(id);
}
const WORKSPACE = workspaceId();

async function send(path, options = {}) {
  const r = await fetch(path, { ...options, headers: { ...options.headers, "X-Workspace": WORKSPACE } });
  if (!r.ok) {
    const { detail } = await r.json().catch(() => ({}));
    throw new Error((Array.isArray(detail) ? detail.map((d) => d.msg).join("; ") : detail) || `Fehler ${r.status}`);
  }
  return r;
}
const request = async (path, options) => (await send(path, options)).json();

export const api = {
  health: () => request("api/health"),
  releaseNotes: () => request("api/release-notes"),
  audiences: () => request("api/audiences"),
  projects: () => request("api/projects"),
  project: (id) => request(`api/projects/${id}`),
  deleteProject: (id) => request(`api/projects/${id}`, { method: "DELETE" }),
  createProject(files, name) {
    const body = new FormData();
    for (const file of files) body.append("files", file);
    body.append("name", name);
    return request("api/projects", { method: "POST", body });
  },
  writePage: (id, audience) => request(`api/projects/${id}/pages/${audience}`, { method: "POST" }),
  savePage: (id, audience, text) => request(`api/projects/${id}/pages/${audience}`,
    { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) }),
  async exportZip(id, audiences, reference) {
    const query = new URLSearchParams(audiences.map((a) => ["audience", a]));
    query.set("reference", reference);
    const r = await send(`api/projects/${id}/export?${query}`);
    const name = (r.headers.get("Content-Disposition") || "").match(/filename="(.+)"/)?.[1] || "docs.zip";
    return { blob: await r.blob(), name };
  },
};
