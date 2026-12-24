// Export als Sphinx-Projekt mit Auswahl der Teile
import { $, errorHtml, esc } from "./dom.js";
import { api } from "./api.js";
import { onChange, state } from "./state.js";

const off = new Set();   // abgewählte Teile, bleiben beim Neuzeichnen erhalten

function render() {
  const parts = [...state.audiences.map((a) => ({ id: a.id, title: a.title, ready: Boolean(state.project?.pages[a.id]) })),
    { id: "reference", title: "Referenz (alle öffentlichen Klassen und Funktionen)", ready: Boolean(state.project) }];
  $("export-parts").innerHTML = parts.map((p) => `<label><input type="checkbox" value="${esc(p.id)}"
    ${p.ready ? "" : "disabled"} ${p.ready && !off.has(p.id) ? "checked" : ""}> ${esc(p.title)}${p.ready ? "" : " (noch kein Text)"}</label>`).join("");
  $("export").disabled = !state.project;
}

async function download() {
  $("export-msg").textContent = "";
  const chosen = [...$("export-parts").querySelectorAll("input:checked")].map((i) => i.value);
  try {
    const { blob, name } = await api.exportZip(state.project.id, chosen.filter((c) => c !== "reference"), chosen.includes("reference"));
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
  } catch (err) { $("export-msg").innerHTML = errorHtml(err.message); }
}

export function initExport() {
  onChange(render);
  $("export-parts").addEventListener("change", (e) => (e.target.checked ? off.delete(e.target.value) : off.add(e.target.value)));
  $("export").addEventListener("click", download);
}
