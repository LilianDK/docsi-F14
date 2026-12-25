/* Seite „Zugriff“ (nur Administratoren): Konten, und je Konto und Buch, was es darf. Der Server setzt die Rechte durch. */
const Access = {};
{
  const $ = id => document.getElementById(id), esc = Links.esc, LEVELS = [T("Kein Zugriff"), T("Releases lesen"), T("Lesen und kommentieren"), T("Bearbeiten")];
  const say = (s, bad) => { $("access-state").textContent = s; $("access-state").classList.toggle("bad", !!bad); };
  let accounts = [], rights = [];
  const draw = () => {
    const books = Store.books, level = (a, b) => rights.find(r => r.account === a && r.book === b)?.level || 0;
    $("access-body").innerHTML = `<div class="scroll"><table><thead><tr><th scope="col">${T("Konto")}</th>${books.map(b => `<th scope="col">${esc(b.title)}</th>`).join("")}<th scope="col">${T("Konto verwalten")}</th></tr></thead><tbody>
      ${accounts.map(a => { const t = TEAM.find(t => t.id === a.animal), me = a.id === Store.me.id; return `<tr data-id="${a.id}"${a.active ? "" : ' class="off"'}><th scope="row"><span class="person">${t ? Pixel.svg(t.px, t.pal) : ""}<span>${esc(a.name)}${a.active ? "" : " (gesperrt)"}</span></span></th>
        ${a.admin ? `<td colspan="${Math.max(1, books.length)}" class="meta">${T("Verwaltung, darf überall alles")}</td>` : books.map(b => `<td><select data-book="${b.id}" aria-label="${esc(`${a.name}: ${b.title}`)}">${LEVELS.map((l, i) => `<option value="${i}"${i === level(a.id, b.id) ? " selected" : ""}>${l}</option>`).join("")}</select></td>`).join("")}
        <td>${me ? `<span class="meta">${T("Ihr Konto")}</span>` : `<button type="button" class="link" data-do="admin">${a.admin ? T("Verwaltung entziehen") : T("Zur Verwaltung machen")}</button><button type="button" class="link" data-do="active">${a.active ? T("Sperren") : T("Entsperren")}</button><button type="button" class="link" data-do="password">${T("Neues Passwort")}</button>`}</td></tr>`; }).join("")}</tbody></table></div>`;
  };
  Access.show = async () => {
    say(""); $("access-project").textContent = Store.project ? T("Die Rechte gelten für das Projekt {a}.", { a: Store.project.name }) : T("Rechte vergeben Sie, sobald es ein Projekt gibt.");
    try { [accounts, rights] = await Promise.all([Api.json("GET", "accounts"), Store.project ? Api.json("GET", Store.url("/access")) : []]); draw(); } catch (e) { say(e.text, true); }
  };
  $("access").addEventListener("change", async e => {
    const { book } = e.target.dataset, row = e.target.closest("tr"), name = accounts.find(a => a.id === row?.dataset.id)?.name;
    if (!book) return;
    try { await Api.send("PUT", Store.url("/access"), { account: row.dataset.id, book, level: +e.target.value }); say(T("Gespeichert: {a}, {b}.", { a: name, b: LEVELS[e.target.value] })); } catch (e) { say(e.text, true); Access.show(); }
  });
  $("access").addEventListener("click", async e => {
    const what = e.target.dataset.do, a = accounts.find(a => a.id === e.target.closest("tr")?.dataset.id);
    if (!what || !a) return;
    if (what === "password") { $("password-box").dataset.id = a.id; $("password-who").textContent = T("Neues Passwort für {a}", { a: a.name }); $("password-new").value = ""; $("password-error").textContent = ""; return $("password-box").showModal(); }
    try { await Api.send("PATCH", `accounts/${a.id}`, { [what]: !a[what] }); await Access.show(); say(T("{a} ist geändert.", { a: a.name })); } catch (e) { say(e.text, true); }
  });
  $("password-form").addEventListener("submit", async e => {
    e.preventDefault();
    try { await Api.send("PATCH", `accounts/${$("password-box").dataset.id}`, { password: $("password-new").value }); $("password-box").close(); say(T("Das Passwort ist gesetzt. Das Konto wurde überall abgemeldet.")); } catch (e) { $("password-error").textContent = e.text; }
  });
  $("password-cancel").addEventListener("click", () => $("password-box").close());
  $("account-new").addEventListener("submit", async e => {
    e.preventDefault();
    const name = $("new-name").value;
    try { await Api.send("POST", "accounts", { name, password: $("new-password").value }); e.target.reset(); await Access.show(); say(T("Konto {a} ist angelegt. Wählen Sie jetzt, welche Bücher es sehen darf.", { a: name })); } catch (e) { say(e.text, true); }
  });
}

/* Seite „Konto“: eigenes Passwort, abmelden */
const Account = {};
{
  const $ = id => document.getElementById(id);
  Account.show = () => {
    $("account-name").textContent = Store.me.name; $("account-state").textContent = "";
  };
  $("account-form").addEventListener("submit", async e => {
    e.preventDefault();
    try { await Api.send("PATCH", "me", { old_password: $("old-password").value, password: $("own-password").value }); e.target.reset(); $("account-state").textContent = T("Das neue Passwort gilt. Andere Geräte sind abgemeldet."); } catch (e) { $("account-state").textContent = e.text; }
  });
  $("logout").addEventListener("click", async () => {
    try { await Store.flush(); } catch (e) { $("account-state").textContent = T("{a} Bitte noch einmal versuchen.", { a: e.text }); return; }
    try { await Api.send("POST", "logout"); } catch {}
    Chat.forget();   // Verläufe gehören dem Konto, nicht dem Browser
    location.hash = ""; location.reload();
  });
}
