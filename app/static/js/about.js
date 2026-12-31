/* Version von docsi unten in der Leiste. Ein Klick zeigt, was in jeder Version neu ist, und die Bestandteile mit Lizenz.
   Ein Punkt erscheint nach einem Update, bis jemand das Fenster geöffnet hat (gemerkt im Browser). Dokumentations-Releases: js/releases.js */
const About = {};
{
  const KEY = "docsi-gelesen", $ = id => document.getElementById(id), { esc } = Links, button = $("about-open"), box = $("about");
  let version = "", loaded = false;

  function draw(isNew) {
    $("about-version").textContent = T("docsi {a}", { a: version });
    button.classList.toggle("new", isNew);
    button.title = T("Was ist neu in docsi");
    button.setAttribute("aria-label", `${T("docsi {a}, was ist neu", { a: version })}${isNew ? " " + T("(noch nicht gelesen)") : ""}`);
  }
  About.show = now => {
    let seen; try { seen = localStorage.getItem(KEY); } catch {}
    version = now;
    draw(seen !== now);
  };

  async function load() {
    if (loaded) return;
    $("about-notes").textContent = T("Wird geladen …");
    try {
      const { versions, parts } = await Api.json("GET", "about");
      const list = versions.map((v, i) =>
        `<details${i ? "" : " open"}><summary>${T("Version {a}", { a: esc(v.version) })}</summary><div${v.text_en ? "" : T.doc}>${Markdown.paras(T.language === "en" && v.text_en || v.text).map(p => Markdown.html(p, null)).join("")}</div></details>`);
      $("about-notes").innerHTML = list.slice(0, 4).join("") + (list.length > 4 ? `<details><summary>${T("Ältere Versionen")}</summary><div class="older">${list.slice(4).join("")}</div></details>` : "");
      $("about-parts").innerHTML = `<p>${T("docsi selbst steht unter der MIT-Lizenz und nutzt diese Bestandteile.")} <a href="api/sbom" download>${T("Als SBOM herunterladen (CycloneDX)")}</a></p>
        <table><thead><tr><th scope="col">${T("Name")}</th><th scope="col">${T("Version")}</th><th scope="col">${T("Lizenz")}</th></tr></thead><tbody>${parts.map(p => `<tr><td>${esc(p.name)}</td><td>${esc(p.version)}</td><td>${esc(p.license)}</td></tr>`).join("")}</tbody></table>`;
      loaded = true;
    } catch (e) { $("about-notes").textContent = e.text || T("Das ließ sich nicht laden."); }
  }
  button.addEventListener("click", () => {
    box.showModal(); load();
    try { localStorage.setItem(KEY, version); } catch {}
    draw(false);
  });
  $("about-close").addEventListener("click", () => box.close());
  box.addEventListener("click", e => { if (e.target === box) box.close(); });
}
