// Statusmeldung oben: KI-Server und Modell
import { $, esc } from "./dom.js";
import { api } from "./api.js";

const code = (s) => `<code>${esc(s)}</code>`;

function message(h) {
  if (h.llm === "ok") return `Bereit: LLM ${code(h.llm_model)} erreichbar${h.tracing ? " · Tracing: Langfuse" : ""}.`;
  if (h.llm === "model_missing") {
    return `Das Modell ${code(h.llm_model)} fehlt im LLM-Server. Bitte ${code(`ollama pull ${h.llm_model}`)} ausführen`
      + ` oder in der .env (LLM_MODEL) ein vorhandenes eintragen. Verfügbar: ${(h.llm_models || []).map(code).join(", ")}.`;
  }
  return `LLM ${code(h.llm_model)} ${esc(h.llm)}. Referenz, Vollständigkeit und Export funktionieren trotzdem.`;
}

export async function checkHealth() {
  const box = $("health");
  try {
    const h = await api.health();
    $("version").textContent = "v" + h.version;
    box.className = "notice" + (h.llm === "ok" ? "" : " warn");
    box.innerHTML = message(h);
  } catch {
    box.className = "notice warn";
    box.textContent = "Backend nicht erreichbar.";
  }
}
