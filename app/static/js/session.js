/* Start der App: anmelden oder einrichten, Projekt öffnen, dann erst die Bücher zeigen. Muss als letztes Skript geladen werden. */
const Session = {
  key: () => `docsi-project-${Store.me.id}`,
  open(id, hash = "") { try { localStorage.setItem(Session.key(), id); } catch {} location.hash = hash; location.reload(); },
  lost() { if (!document.getElementById("login").hidden) return; Session.show(false); },
  gone() { try { localStorage.removeItem(Session.key()); } catch {} location.reload(); }
};
{
  const $ = id => document.getElementById(id), box = $("login"), form = $("login-form"), layout = document.querySelector(".layout");
  let setup = false, before = null;

  Session.show = first => {
    setup = first; before = Store.me?.id || null;
    box.hidden = false; layout.hidden = true; $("chat").hidden = true;
    const code = first && /^#einrichten-(\w+)$/.exec(location.hash)?.[1];   // fertiger Link aus der Startausgabe
    if (code) { $("login-code").value = code; history.replaceState(null, "", location.pathname); }
    $("login-what").textContent = first ? T("Willkommen") : T("Anmelden");
    $("login-help").textContent = first ? T("Legen Sie Ihr Konto an. Damit sieht das Team, wer was geschrieben hat. Das erste Konto darf alles verwalten.") : "";
    $("login-code").closest("label").hidden = $("login-where").hidden = !first || !!code; $("login-code").required = first;
    $("login-password").autocomplete = first ? "new-password" : "current-password"; $("login-password").minLength = first ? 10 : 0;
    $("login-rule").hidden = !first;
    $("login-go").textContent = first ? T("Konto anlegen") : T("Anmelden");
    $("login-error").textContent = "";
    if ($("intro").hidden) $(first && !code ? "login-code" : "login-name").focus();
  };
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const name = $("login-name").value, password = $("login-password").value;
    $("login-go").disabled = true; $("login-error").textContent = "";
    try {
      const me = await Api.json("POST", setup ? "setup" : "login", { name, password, ...(setup && { code: $("login-code").value }) });
      $("login-password").value = "";
      if (before && before !== me.id) return location.reload();
      box.hidden = true; layout.hidden = false;
      if (before) { Store.me = me; Store.error = ""; await Store.poll(); } else await start(me);
    } catch (e) { $("login-error").textContent = e.text || T("Das hat nicht geklappt."); if (setup) $("login-code").closest("label").hidden = $("login-where").hidden = false; $("login-password").focus(); }
    finally { $("login-go").disabled = false; }
  });

  async function start(me) {
    Store.me = me;
    document.body.classList.toggle("admin", me.admin);
    Team.draw();
    const list = Projects.list = await Api.json("GET", "projects");
    let last; try { last = localStorage.getItem(Session.key()); } catch {}
    const project = list.find(p => p.id === last) || list[0];
    if (project) await Store.open(project);
    layout.hidden = false;
    Docs.start();
  }
  // Ohne Anmeldung auf dem eigenen Rechner: kein Passwort, kein Abmelden, dafür zwischen den Konten wechseln
  function local(people, me) {
    const list = $("local-people");
    $("account-form").hidden = $("logout").hidden = true;
    list.hidden = people.length < 2;
    list.innerHTML = `<p>${T("Als wer arbeiten?")}</p>${people.map(p => `<button type="button" data-id="${p.id}" aria-pressed="${p.id === me.id}">${Links.esc(p.name)}</button>`).join("")}`;
    list.addEventListener("click", async e => {
      const id = e.target.closest("button")?.dataset.id;
      if (!id || id === me.id) return;
      try { await Store.flush(); await Api.send("POST", "local/switch", { account: id }); location.reload(); } catch (e) { Store.error = e.text; Store.emit(); }
    });
  }
  (async () => {
    layout.hidden = true;
    try {
      const s = await Api.json("GET", "session");
      Session.version = s.version; About.show(s.version);
      if (s.local) local(s.local, s.account);
      if (s.account) await start(s.account); else Session.show(s.setup);
    } catch (e) { layout.hidden = true; box.hidden = false; form.hidden = true; $("login-off").hidden = false; $("login-off").firstChild.textContent = e.text || T("Die App konnte nicht starten.") + " "; }
  })();
}
