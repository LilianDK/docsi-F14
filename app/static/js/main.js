// Einstieg: alle Bereiche verdrahten und Daten laden
import { $, errorHtml, settings } from "./dom.js";
import { api } from "./api.js";
import { update } from "./state.js";
import { initAccordion } from "./accordion.js";
import { initExport } from "./export.js";
import { checkHealth } from "./health.js";
import { initNotes } from "./notes.js";
import { initPages } from "./pages.js";
import { initProjects, openProject } from "./projects.js";
import { initTheme } from "./theme.js";

initTheme();
initNotes();
initAccordion();
initProjects();
initPages();
initExport();
checkHealth();

try {
  const [audiences, projects] = await Promise.all([api.audiences(), api.projects()]);
  update({ audiences, projects, audience: audiences[0].id });
  const last = projects.find((p) => p.id === settings.get("project")) ?? projects[0];
  if (last) await openProject(last.id);
} catch (err) {
  $("project-msg").innerHTML = errorHtml(err.message);
}
