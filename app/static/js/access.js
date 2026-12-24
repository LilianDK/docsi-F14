/* Seite „Zugriff“ (nur Administratoren): Konten, und je Konto und Buch, was es darf. Der Server setzt die Rechte durch. */
const Access = {};
{
  const $ = id => document.getElementById(id), esc = Links.esc, LEVELS = ["Kein Zugriff", "Releases lesen", "Lesen und kommentieren", "Bearbeiten"];
  const say = (s, bad) => { $("access-state").textContent = s; $("access-state").classList.toggle("bad", !!bad); };
  let accounts = [], rights = [];
  const draw = () => {
    const books = Store.books, level = (a, b) => rights.find(r => r.account === a && r.book === b)?.level || 0;
    $("access-body").innerHTML = `<div class="scroll"><table><thead><tr><th scope="col">Konto</th>${books.map(b => `<th scope="col">${esc(b.title)}</th>`).join("")}<th scope="col">Konto verwalten</th></tr></thead><tbody>
      ${accounts.map(a => { const t = TEAM.find(t => t.id === a.animal), me = a.id === Store.me.id; return `<tr data-id="${a.id}"${a.active ? "" : ' class="off"'}><th scope="row"><span class="person">${t ? Pixel.svg(t.px, t.pal) : ""}<span>${esc(a.name)}${a.active ? "" : " (gesperrt)"}</span></span></th>
        ${a.admin ? `<td colspan="${Math.max(1, books.length)}" class="meta">Verwaltung, darf überall alles</td>` : books.map(b => `<td><select data-book="${b.id}" aria-label="${esc(`${a.name}: ${b.title}`)}">${LEVELS.map((l, i) => `<option value="${i}"${i === level(a.id, b.id) ? " selected" : ""}>${l}</option>`).join("")}</select></td>`).join("")}
        <td>${me ? '<span class="meta">Ihr Konto</span>' : `<button type="button" class="link" data-do="admin">${a.admin ? "Verwaltung entziehen" : "Zur Verwaltung machen"}</button><button type="button" class="link" data-do="active">${a.active ? "Sperren" : "Entsperren"}</button><button type="button" class="link" data-do="password">Neues Passwort</button>`}</td></tr>`; }).join("")}</tbody></table></div>`;
  };
  Access.show = async () => {
    say(""); $("access-project").textContent = Store.project ? `Die Rechte gelten für das Projekt ${Store.project.name}.` : "Rechte vergeben Sie, sobald es ein Projekt gibt.";
    try { [accounts, rights] = await Promise.all([Api.json("GET", "accounts"), Store.project ? Api.json("GET", Store.url("/access")) : []]); draw(); } catch (e) { say(e.text, true); }
  };
  $("access").addEventListener("change", async e => {
    const { book } = e.target.dataset, row = e.target.closest("tr"), name = accounts.find(a => a.id === row?.dataset.id)?.name;
    if (!book) return;
    try { await Api.send("PUT", Store.url("/access"), { account: row.dataset.id, book, level: +e.target.value }); say(`Gespeichert: ${name}, ${LEVELS[e.target.value]}.`); } catch (e) { say(e.text, true); Access.show(); }
  });
  $("access").addEventListener("click", async e => {
    const what = e.target.dataset.do, a = accounts.find(a => a.id === e.target.closest("tr")?.dataset.id);
    if (!what || !a) return;
    if (what === "password") { $("password-box").dataset.id = a.id; $("password-who").textContent = `Neues Passwort für ${a.name}`; $("password-new").value = ""; $("password-error").textContent = ""; return $("password-box").showModal(); }
    try { await Api.send("PATCH", `accounts/${a.id}`, { [what]: !a[what] }); await Access.show(); say(`${a.name} ist geändert.`); } catch (e) { say(e.text, true); }
  });
  $("password-form").addEventListener("submit", async e => {
    e.preventDefault();
    try { await Api.send("PATCH", `accounts/${$("password-box").dataset.id}`, { password: $("password-new").value }); $("password-box").close(); say("Das Passwort ist gesetzt. Das Konto wurde überall abgemeldet."); } catch (e) { $("password-error").textContent = e.text; }
  });
  $("password-cancel").addEventListener("click", () => $("password-box").close());
  $("account-new").addEventListener("submit", async e => {
    e.preventDefault();
    const name = $("new-name").value;
    try { await Api.send("POST", "accounts", { name, password: $("new-password").value }); e.target.reset(); await Access.show(); say(`Konto ${name} ist angelegt. Wählen Sie jetzt, welche Bücher es sehen darf.`); } catch (e) { say(e.text, true); }
  });
}

/* Seite „Konto“: eigenes Passwort, abmelden, Version und Release Notes der App */
const Account = {};
{
  const $ = id => document.getElementById(id);
  Account.show = async () => {
    $("account-name").textContent = Store.me.name; $("account-state").textContent = "";
    try { const n = await Api.json("GET", "release-notes"); $("app-version").textContent = `Version ${n.version}`; $("app-notes").innerHTML = Markdown.paras(n.markdown.replace(/<!--[\s\S]*?-->/g, "").replace(/^# .*/m, "")).map(p => Markdown.html(p, null)).join(""); } catch {}
  };
  $("account-form").addEventListener("submit", async e => {
    e.preventDefault();
    try { await Api.send("PATCH", "me", { old_password: $("old-password").value, password: $("own-password").value }); e.target.reset(); $("account-state").textContent = "Das neue Passwort gilt. Andere Geräte sind abgemeldet."; } catch (e) { $("account-state").textContent = e.text; }
  });
  $("logout").addEventListener("click", async () => {
    try { await Store.flush(); } catch (e) { $("account-state").textContent = `${e.text} Bitte noch einmal versuchen.`; return; }
    try { await Api.send("POST", "logout"); } catch {}
    Chat.forget();   // Verläufe gehören dem Konto, nicht dem Browser
    location.hash = ""; location.reload();
  });
}
