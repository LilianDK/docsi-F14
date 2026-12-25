/* Sprache der Oberfläche, je Browser gemerkt. Muss vor allen Skripten stehen, die Texte einsetzen. Das Umschalten lädt die Seite neu.
   T.doc kennzeichnet Text der Dokumentation, damit Vorleseprogramme ihn auch bei englischer Oberfläche deutsch sprechen. */
{
  const KEY = "docsi-language", OTHER = { de: ["en", "English"], en: ["de", "Deutsch"] };
  let chosen = "de";
  try { if (localStorage.getItem(KEY) === "en") chosen = "en"; } catch {}
  if (chosen === "en") T.use("en", "en-GB", T.english);
  T.doc = chosen === "de" ? "" : ' lang="de"';
  for (const btn of document.querySelectorAll(".language")) {
    const [next, name] = OTHER[chosen];
    btn.lang = next; btn.textContent = name;
    btn.addEventListener("click", async () => {
      if (Store.me) try { await Store.flush(); } catch { return; }   // was noch nicht gespeichert ist, meldet die Kopfzeile
      try { localStorage.setItem(KEY, next); } catch {}
      location.reload();
    });
  }
}
