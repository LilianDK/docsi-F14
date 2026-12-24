// Projekte hochladen, öffnen und löschen, dazu die Vollständigkeit
import { $, errorHtml, esc, settings } from "./dom.js";
import { api } from "./api.js";
import { onChange, state, update } from "./state.js";
import { confirmDiscard } from "./pages.js";

const fail = (err) => { $("project-msg").innerHTML = errorHtml(err.message); };

export async function openProject(id) {
  const project = await api.project(id);
  settings.set("project", id);
  update({ project });
}

async function upload(files) {
  if (!files.length || !confirmDiscard()) return;
  $("project-msg").textContent = "Projekt wird erfasst …";
  try {
    const project = await api.createProject(files, $("project-name").value);
    settings.set("project", project.id);
    $("project-name").value = "";
    $("project-msg").textContent = `${project.modules.length} ${project.modules.length === 1 ? "Modul" : "Module"} erfasst.`
      + (project.notes.length ? ` Hinweise: ${project.notes.slice(0, 5).join("; ")}${project.notes.length > 5 ? ` und ${project.notes.length - 5} weitere` : ""}` : "");
    update({ project, projects: await api.projects() });
  } catch (err) { fail(err); }
}

async function remove(p) {
  if (!confirm(`Projekt „${p.name}“ mit allen Texten endgültig löschen?`)) return;
  try {
    await api.deleteProject(p.id);
    update({ projects: await api.projects(), project: state.project?.id === p.id ? null : state.project });
  } catch (err) { fail(err); }
}

function render() {
  $("project-count").textContent = state.projects.length;
  $("projects").replaceChildren(...state.projects.map((p) => {
    const li = document.createElement("li");
    li.className = p.id === state.project?.id ? "selected" : "";
    li.innerHTML = `<button class="open" type="button">${esc(p.name)}<span class="date">${esc(new Date(p.created).toLocaleString("de-DE"))}</span></button>
      <button class="icon" type="button" aria-label="${esc(p.name)} löschen">✕</button>`;
    const [open, del] = li.querySelectorAll("button");
    open.addEventListener("click", () => { if (p.id !== state.project?.id && confirmDiscard()) openProject(p.id).catch(fail); });
    del.addEventListener("click", () => remove(p));
    return li;
  }));

  const c = state.project?.coverage;
  const percent = c ? Math.floor((c.documented / c.total) * 100) : 0;
  $("coverage-value").textContent = c ? `${percent} %` : "–";
  $("coverage-box").innerHTML = c ? `<p class="hint">${c.documented} von ${c.total} Modulen, Klassen und Funktionen haben eine Beschreibung.</p>
    <div class="meter"><i style="width:${percent}%"></i></div>
    ${c.missing.length ? `<p class="hint">Hier fehlt sie:</p><ul class="gaps">${c.missing.map((m) => `<li><code>${esc(m.name)}</code> (${esc(m.path)}:${m.line})</li>`).join("")}</ul>` : ""}`
    : '<p class="hint">Öffne zuerst ein Projekt.</p>';
}

export function initProjects() {
  onChange(render);
  const input = $("file-input"), drop = $("drop");
  input.addEventListener("change", async () => { await upload([...input.files]); input.value = ""; });
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); upload([...e.dataTransfer.files]); });
}
