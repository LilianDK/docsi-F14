// Seiten je Zielgruppe: von der KI schreiben lassen, ändern, speichern, ansehen
import { $, errorHtml, esc } from "./dom.js";
import { api } from "./api.js";
import { markdown } from "./markdown.js";
import { onChange, state, update } from "./state.js";

let shown = "";            // welche Seite im Textfeld steht
let writing = false;
const page = () => state.project?.pages[state.audience];
const dirty = () => Boolean(state.project) && $("page-text").value !== (page()?.text ?? "");

/** Vor dem Wechsel nachfragen, wenn Änderungen verloren gingen. */
export const confirmDiscard = () => !dirty() || confirm("Die Änderungen an dieser Seite sind nicht gespeichert. Verwerfen?");

function reference(project) {
  return project.modules.map((m) => `<h2>${esc(m.name)}</h2>${m.doc ? `<pre>${esc(m.doc)}</pre>` : "<p><em>Ohne Beschreibung.</em></p>"}`
    + m.items.filter((i) => i.public).map((i) => `<h4>${esc(i.kind)} ${esc(i.name)}</h4><pre>${esc(i.signature)}</pre>`
      + (i.doc ? `<pre>${esc(i.doc)}</pre>` : "<p><em>Ohne Beschreibung.</em></p>")).join("")).join("");
}

function renderPreview() {
  const { project, view } = state;
  $("preview").hidden = !project;
  $("viewer-empty").hidden = Boolean(project);
  $("view-toggle").hidden = !project;
  $("view-toggle").textContent = view === "page" ? "Referenz zeigen" : "Seite zeigen";
  $("viewer-title").textContent = !project ? "–"
    : `${project.name} · ${view === "page" ? state.audiences.find((a) => a.id === state.audience)?.title : "Referenz"}`;
  if (!project) return;
  $("preview").innerHTML = view === "page"
    ? markdown($("page-text").value) || '<p class="hint">Diese Seite hat noch keinen Text.</p>' : reference(project);
}

function render() {
  const key = `${state.project?.id}/${state.audience}`;
  if (key !== shown) {
    shown = key;
    $("page-text").value = page()?.text ?? "";
    $("page-msg").textContent = "";
  }
  $("audiences").replaceChildren(...state.audiences.map((a) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = a.title + (state.project?.pages[a.id] ? " ✓" : "");
    button.setAttribute("aria-pressed", String(a.id === state.audience));
    button.disabled = writing;
    button.addEventListener("click", () => { if (a.id !== state.audience && confirmDiscard()) update({ audience: a.id, view: "page" }); });
    return button;
  }));
  $("audience-hint").textContent = state.audiences.find((a) => a.id === state.audience)?.description ?? "";
  $("page-text").disabled = !state.project || writing;
  $("page-write").disabled = $("page-save").disabled = !state.project || writing;
  $("page-write").textContent = page() ? "Mit KI neu schreiben" : "Mit KI schreiben";
  renderPreview();
}

/** Ergebnis ablegen, auch wenn inzwischen ein anderes Projekt offen ist. */
function store(project, audience, saved) {
  project.pages[audience] = saved;
  if (state.project === project && state.audience === audience) $("page-text").value = saved.text;
}

async function write() {
  if ($("page-text").value.trim() && !confirm("Der vorhandene Text wird durch einen neuen Text der KI ersetzt. Fortfahren?")) return;
  const { project, audience } = state;
  writing = true;
  update({ view: "page" });
  $("page-msg").textContent = "Die KI schreibt, das kann einige Minuten dauern …";
  let message;
  try {
    const saved = await api.writePage(project.id, audience);
    store(project, audience, saved);
    message = esc(`Geschrieben mit ${saved.model}. Bitte prüfen.`
      + (saved.truncated ? " Das Projekt war zu groß für das Modell (LLM_MAX_CHARS), die KI hat nur einen Teil gesehen." : "")
      + (saved.cut_off ? " Der Text ist unvollständig, das Modell hat seine Längengrenze erreicht." : ""));
  } catch (err) { message = errorHtml(err.message); }
  writing = false;
  update({});
  $("page-msg").innerHTML = message;
}

async function save() {
  const { project, audience } = state;
  try {
    store(project, audience, await api.savePage(project.id, audience, $("page-text").value));
    update({});
    $("page-msg").textContent = "Gespeichert.";
  } catch (err) { $("page-msg").innerHTML = errorHtml(err.message); }
}

export function initPages() {
  onChange(render);
  $("page-write").addEventListener("click", write);
  $("page-save").addEventListener("click", save);
  $("page-text").addEventListener("input", renderPreview);
  $("view-toggle").addEventListener("click", () => update({ view: state.view === "page" ? "reference" : "page" }));
  addEventListener("beforeunload", (e) => { if (dirty()) e.preventDefault(); });
}
