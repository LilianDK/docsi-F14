/* Seite „Abgleich“: Verbindung zu GitLab oder GitHub, bestehende Dokumentation hochladen und je Stand oder Datei ein Delta-Sheet:
   links die Änderung im Code oder der Abschnitt der Datei, daneben die Auswirkung auf die Dokumentation und der Vorschlag. Geändert wird nur auf Klick. */
const Sheets = { current: null, parse: hash => /^abgleich-([0-9a-f]{32})$/.exec(hash)?.[1] || null };
{
  const { $, esc, books, when } = Book, box = $("sheets-body");
  const STATES = { open: T("Offen"), done: T("Dokumentiert"), ignored: T("Nicht relevant"), later: T("Im neueren Blatt") };
  const CHANGES = { new: T("Neu"), changed: T("Geändert"), gone: T("Entfallen"), stale: T("Nur in der Dokumentation") };
  const KINDS = { setting: T("Einstellungen"), endpoint: T("Endpunkte"), port: T("Ports"), dependency: T("Abhängigkeiten"), table: T("Datenbanktabellen"), option: T("Schalter"), module: T("Module"), code: T("Code"), stale: T("Nur in der Dokumentation"), section: T("Abschnitte") };
  const SERVERS = { gitlab: "GitLab", github: "GitHub", zip: T("Hochgeladen"), document: T("Dokument") }, PAGE = 100;
  let list = null, sheet = null, state = "open", kind = "", most = PAGE, form = null, connecting = false, busy = false, timer, shown = "";
  // form: { row, what: write|where|ignore, topic, text, cells, note, busy }, row "" gilt für alle angezeigten

  const say = (text, bad) => { $("sheets-state").textContent = text; $("sheets-state").classList.toggle("bad", !!bad); };
  const act = (what, label, more = "") => `<button type="button" class="link" data-act="${what}"${more}>${label}</button>`;
  const name = w => `${w.nr} ${w.title}`.trim(), link = (id, w) => `<a href="#${esc(id)}">${esc(name(w))}</a>`;
  const code = s => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");
  const url = more => Store.url(`/sheets/${sheet.id}${more}`);
  const counted = n => T("{done} von {total} dokumentiert, {open} offen, {ignored} nicht relevant", n) + (n.later ? T(", {later} im neueren Blatt", n) : "");
  const meter = n => { const p = n.total ? Math.floor((n.total - n.open) / n.total * 100) : 100; return `<p class="scount"><b>${counted(n)}</b></p><meter min="0" max="100" value="${p}" aria-label="${T("Entschieden")}">${p} %</meter>`; };

  // ---------- Übersicht ----------
  function connection() {
    const r = list.repo, can = list.can.connect;
    if (connecting || (!r && can)) return `<form class="user" id="repo-form" autocomplete="off"><h2>${T("Verbindung zum Repository")}</h2>
      <label>${T("Adresse")}<input id="repo-url" maxlength="500" required value="${esc(r?.url || "")}"></label><p class="edited">${T("Zum Beispiel https://gitlab.example.org/gruppe/projekt")}</p>
      <label>${T("Branch")}<input id="repo-branch" maxlength="200" required value="${esc(r?.branch || "main")}"></label>
      <label>${T("Zugriffsschlüssel")}<input id="repo-token" type="password" maxlength="500" autocomplete="new-password"></label>
      <p class="edited">${r?.token ? T("Ein Schlüssel ist gespeichert. Leer lassen, um ihn zu behalten.") : T("GitLab: Projekt-Zugriffstoken mit der Rolle Reporter und dem Recht read_api. GitHub: Fine-grained Token mit Contents: Read. Der Schlüssel wird gespeichert und nie wieder angezeigt.")}</p>
      <p class="acts"><button type="submit" class="add">${T("Speichern")}</button>${r ? act("noconnect", T("Abbrechen")) : ""}</p></form>`;
    if (!r) return `<section><h2>${T("Verbindung zum Repository")}</h2><p>${T("Das Projekt ist noch mit keinem Repository verbunden. Das kann die Verwaltung einrichten.")}</p></section>`;
    return `<section><h2>${esc(r.url.replace(/^https?:\/\//, ""))}</h2><p class="meta">${SERVERS[r.kind]}, ${T("Branch")} ${esc(r.branch)}${r.at ? `, ${T("zuletzt geholt am {at}", { at: esc(when(r.at)) })}` : `, ${T("noch nichts geholt")}`}</p>
      <p class="acts"><button type="button" class="add" data-act="fetch"${busy ? " disabled" : ""}>${busy ? T("Wird geholt …") : T("Neuen Stand holen")}</button>${can ? act("connect", T("Verbindung ändern")) + act("disconnect", T("Verbindung entfernen")) : ""}</p></section>`;
  }
  const overview = () => `<h1 id="sheets-title" tabindex="-1">${T("Abgleich")}</h1>
    <p class="intro">${T("Was sich im Code geändert hat oder in alten Dokumenten steht, was das für die Dokumentation heißt und wie es dort stehen kann. Jedes Mal entsteht ein Delta-Sheet, das hier archiviert bleibt.")}</p>
    ${connection()}
    <section><h2>${T("Bestehende Dokumentation")}</h2><p>${T("Word (.docx), HTML oder ein ZIP mit HTML-Seiten und Bildern. docsi schlägt je Abschnitt das passende Kapitel vor. Der Wortlaut bleibt, wie er ist, und nichts kommt ohne Ihren Klick in die Dokumentation.")}</p>
      <p class="acts"><label class="link">${T("Datei hochladen")}<input id="doc-file" type="file" accept=".docx,.html,.htm,.zip"></label></p></section>
    <section><h2>${T("Delta-Sheets")}</h2>${list.sheets.length ? `<ul class="plist slist">${list.sheets.map(s => `<li><span><a href="#abgleich-${s.id}">${T("Blatt {n}", { n: s.n })}</a> <span class="meta">${esc(when(s.at))}, ${esc(s.name)}</span><br>${counted(s.counts)}</span>
      <span class="meta">${s.closed ? `${T("Abgeschlossen")}${s.release ? `, Release ${s.release}` : ""}` : s.counts.open ? T("In Arbeit") : T("Bereit zum Abschließen")}</span></li>`).join("")}</ul>` : `<p>${T("Noch kein Blatt. Es entsteht, sobald ein Stand geholt, Code als ZIP unter Projekte eingelesen oder eine Datei hochgeladen wird.")}</p>`}</section>`;

  // ---------- Ein Blatt ----------
  const diff = text => text.split("\n").map(l => `<span class="${l[0] === "+" ? "ins" : l[0] === "-" ? "del" : l[0] === "@" ? "at" : ""}">${esc(l)}\n</span>`).join("");
  // Abschnitt einer hochgeladenen Datei, so wie er in der Dokumentation aussähe
  const preview = r => `<div class="spread">${Tables.flow({ ...r.data, text: Markdown.paras(r.data.text) }).map(x => x.table ? Chapter.sheet(x.table, Versions.working(Store.books.find(b => b.id === "kern"))) : Markdown.html(x.p, null)).join("")}</div>`;
  const effect = r => {
    if (r.data && r.state === "open" && r.where) return `<p>${T("Passt in")} ${link(r.topic, r.where)}</p>${r.note ? `<p class="why">${esc(T.said(r.note))}</p>` : ""}${r.filled ? `<p class="why">${T("Dort steht schon Text. Der neue kommt dahinter.")}</p>` : ""}`;
    const spots = r.spots.map(s => `<li>${link(s.topic, s.where)}${s.where.book !== "kern" ? ` <span class="meta">${esc(books().find(b => b.id === s.where.book)?.title || "")}</span>` : ""}
      ${s.verdict === "changed" ? `<span class="meta">${T("Hier angepasst")}</span>` : s.gone ? `<span class="meta">${T("Seitdem geändert")}</span>` : s.reason ? `<span class="why">${esc(T.said(s.reason))}</span>` : ""}</li>`).join("");
    if (r.found) return `<p>${T("Steht in")} ${link(r.found.id, r.found)}</p>${spots && r.change === "changed" ? `<ul>${spots}</ul>` : ""}`;
    if (r.state === "done" && ["gone", "stale"].includes(r.change)) return `<p>${T("Steht nicht mehr in der Dokumentation")}</p>`;
    if (spots) return `<ul>${spots}</ul>`;
    if (r.search === "waiting") return `<p class="meta">${T("Wird geprüft …")}</p>`;
    if (r.where) return `<p>${T("Fehlt in")} ${link(r.topic, r.where)}</p>`;
    return `${r.note ? `<p class="${r.search === "failed" ? "bad" : "meta"}">${esc(T.said(r.note))}</p>` : ""}${r.state === "open" && !r.note ? `<p><b>${T("Passt zu keinem Kapitel")}</b></p>` : ""}`;
  };
  const change = (a, b) => (Diff.words(a, b) || [{ op: "del", t: a }, { op: "ins", t: b }]).map(s => s.op ? `<${s.op}>${esc(Links.plain(s.t))}</${s.op}>` : esc(Links.plain(s.t))).join("").replace(/<\/del><ins>/g, "</del> <ins>");
  const topics = (id, chosen) => `<select id="${id}"><option value="">${T("Bitte wählen")}</option>${books().filter(b => Store.canEdit(b.id)).map(b => `<optgroup label="${esc(b.title)}">${b.chapters.flatMap((c, i) => [[c, `${i + 1}`], ...(c.sections || []).map((s, j) => [s, `${i + 1}.${j + 1}`])]).map(([t, nr]) => `<option value="${t.id}"${t.id === chosen ? " selected" : ""}>${nr} ${esc(t.title)}</option>`).join("")}</optgroup>`).join("")}</select>`;
  function taking(r) {
    const f = form, off = f.busy ? " disabled" : "", end = label => `<p class="acts"><button type="submit" class="add"${off}>${label}</button>${f.what === "write" && !f.cells && !r.data ? act("word", T("Von der KI formulieren lassen"), off) : ""}${act("cancel", T("Abbrechen"))}</p></form>`;
    const start = '<form class="take" data-form>';
    if (f.what === "ignore") return `${start}<label>${T("Warum gehört das nicht in die Dokumentation?")}<input id="f-reason" maxlength="300" required value="${esc(f.text)}"></label>${end(r ? T("Nicht relevant") : T("{n} Zeilen: nicht relevant", { n: rows().filter(x => x.state === "open").length }))}`;
    if (f.what === "where") return `${start}<label>${T("In diesem Abschnitt steht es schon")}${topics("f-topic", f.topic)}</label>${end(T("Als dokumentiert vermerken"))}`;
    if (f.cells) return `${start}<p class="edited">${T("Neue Zeile in der Tabelle „{t}“, {w}", { t: esc(r.slot.caption), w: esc(name(r.where)) })}</p>${f.cells.map((v, i) => `<label>${esc(r.slot.head[i] || T("Spalte {n}", { n: i + 1 }))}<textarea data-cell="${i}" id="f-cell-${i}" rows="1" maxlength="2000">${esc(v)}</textarea></label>`).join("")}${end(T("Übernehmen"))}`;
    return `${start}<label>${T("Abschnitt")}${topics("f-topic", f.topic)}</label><label>${T("Neuer Absatz am Ende des Abschnitts")}<textarea id="f-text" rows="3" maxlength="200000">${esc(f.text)}</textarea></label>
      <p class="edited" role="status">${f.busy ? T("Die KI schreibt …") : esc(f.note || "")}</p>${end(T("Übernehmen"))}`;
  }
  const proposal = r => {
    if (r.state === "ignored") return `<p>${esc(r.reason)}</p>`;
    if (r.state === "later") return `<p class="meta">${T("Weiter in {b}", { b: esc(T.said(r.reason)) })}</p>`;
    if (r.state === "done") return r.who ? `<p class="meta">${esc(r.who)}, ${esc(when(r.at))}</p>` : "";
    const swaps = r.spots.map(s => s.suggestion && !s.gone ? `<p class="proposal">${change(s.text, s.suggestion)}</p>${s.can && !sheet.closed ? act("apply", T("Vorschlag einsetzen"), ` data-spot="${s.index}"`) : ""}` : "").join("");
    if (swaps) return swaps;
    if (["gone", "stale"].includes(r.change)) return `<p>${T("Dort streichen oder anpassen.")}</p>`;
    if (r.data) return "";
    return r.slot ? `<p class="edited">${T("Neue Zeile in der Tabelle „{t}“", { t: esc(r.slot.caption) })}</p><p>${r.slot.cells.map(c => esc(c) || "…").join(' <span class="cellgap" aria-hidden="true">|</span> ')}</p>` : r.suggestion ? `<p>${code(r.suggestion)}</p>` : "";
  };
  const acts = r => sheet.closed || r.state === "later" ? "" : form?.row === r.id ? taking(r) : r.state === "open"
    ? `<p class="acts">${["gone", "stale"].includes(r.change) ? "" : r.data ? (r.where ? act("take", T("Übernehmen")) : "") + act("write", r.where ? T("Ändern …") : T("Übernehmen in …")) : act("write", T("Übernehmen …"))}${r.change === "gone" ? "" : act("where", T("Steht schon in …"))}${act("ignore", T("Nicht relevant"))}</p>`
    : r.who ? `<p class="acts">${act("open", T("Wieder öffnen"))}</p>` : "";
  const line = r => `<tr id="row-${r.id}" data-id="${r.id}" tabindex="-1"><td data-l="${r.data ? T("Abschnitt") : T("Änderung")}"><div>${r.data ? "" : `<span class="tag ${r.change}">${CHANGES[r.change]}</span>`}<b>${r.data ? esc(r.title) : code(r.title)}</b>
      ${r.data ? `<details><summary>${T("Text ansehen")}</summary>${preview(r)}</details>` : ""}
      ${r.kind !== "stale" && r.kind !== "endpoint" && (r.state !== "open" || r.says !== r.suggestion) ? `<p>${code(r.says)}</p>` : ""}${r.path ? `<p class="meta"><code>${esc(r.path)}</code>, ${T("Zeile {n}", { n: r.line })}</p>` : ""}
      ${r.detail ? `<details><summary>${T("Geänderte Zeilen")}</summary><pre class="hunk" tabindex="0">${diff(r.detail)}</pre></details>` : ""}</div></td>
    <td data-l="${T("Auswirkung")}"><div>${effect(r)}</div></td><td data-l="${T("Vorschlag")}"><div>${state ? "" : `<span class="tag ${r.state}">${STATES[r.state]}</span>`}${proposal(r)}${acts(r)}</div></td></tr>`;
  const rows = () => sheet.rows.filter(r => (state === "none" ? r.state === "open" && !r.where && !r.found && !r.spots.length && !r.note : !state || r.state === state) && (!kind || r.kind === kind));

  const ready = () => rows().filter(r => r.data && r.state === "open" && r.where);

  function page() {
    const s = sheet, all = rows(), kinds = Object.keys(KINDS).filter(k => s.rows.some(r => r.kind === k)), failed = s.rows.some(r => r.search === "failed" && r.state === "open");
    return `<p class="from"><a href="#abgleich">${T("Abgleich")}</a></p><h1 id="sheets-title" tabindex="-1">${T("Delta-Sheet {n}", { n: s.n })}</h1>
      <p class="meta">${SERVERS[s.source]}: ${esc(s.name)}, ${s.before ? `${esc(s.before)} → ` : ""}${esc(s.after)}${s.after ? ". " : ""}${esc(when(s.at))}, ${esc(s.who)}</p>
      ${s.closed ? `<p>${T("Abgeschlossen am {at} von {who}.", { at: esc(when(s.closed)), who: esc(s.closer) })}${s.release ? ` ${T("Enthalten in Release {n}.", { n: s.release })}` : ""}</p>` : ""}
      ${meter(s.counts)}
      ${s.first && !s.closed ? `<p class="edited">${T("Erster Stand: Verglichen wird der ganze Code mit der Dokumentation. Ab dem nächsten Stand stehen hier nur noch Änderungen.")}</p>` : ""}
      ${s.waiting ? `<p class="edited">${T("Die KI prüft noch {n} Zeilen.", { n: s.waiting })}</p>` : ""}
      ${s.commits.length ? `<details><summary>${T("Commits")}: ${s.commits.length}</summary><ul>${s.commits.map(c => `<li><code>${esc(c.sha)}</code> ${esc(c.title)}</li>`).join("")}</ul></details>` : ""}
      ${s.notes.length || s.skipped ? `<details><summary>${s.source === "document" ? T("Hinweise zur Datei") : T("Nicht verglichen")}</summary><ul>${s.skipped ? `<li>${T("{n} Test-Dateien", { n: s.skipped })}</li>` : ""}${s.notes.map(n => `<li>${esc(T.said(n))}</li>`).join("")}</ul></details>` : ""}
      <div class="cbar"><label class="field">${T("Stand")}<select id="s-state">${[["open", STATES.open], ["none", T("Offen, passt zu keinem Kapitel")], ["done", STATES.done], ["ignored", STATES.ignored], ...(s.counts.later ? [["later", STATES.later]] : []), ["", T("Alle")]].map(([k, l]) => `<option value="${k}"${k === state ? " selected" : ""}>${l}</option>`).join("")}</select></label>
        <label class="field">${T("Art")}<select id="s-kind"><option value="">${T("Alle")}</option>${kinds.map(k => `<option value="${k}"${k === kind ? " selected" : ""}>${KINDS[k]}</option>`).join("")}</select></label>
        <p class="acts">${s.closed ? "" : `${act("close", T("Blatt abschließen"), s.counts.open ? ` disabled title="${T("Erst, wenn nichts mehr offen ist")}"` : "")}`}${act("excel", "Excel")}${act("pdf", "PDF")}${failed && !s.closed ? act("again", T("Prüfung wiederholen")) : ""}</p></div>
      <p class="meta">${T("{n} Zeilen", { n: all.length })}</p>
      ${!s.closed && ["open", "none"].includes(state) && all.length > 1 ? form?.row === "" ? taking(null) : `<p class="acts">${ready().length ? act("takeall", T("Alle {n} mit Vorschlag übernehmen", { n: ready().length })) : ""}${act("ignoreall", T("Alle angezeigten: nicht relevant"))}</p>` : ""}
      ${all.length ? `<div class="scroll" tabindex="0" role="region" aria-label="${T("Delta-Sheet")}"><table class="sheet-table plain"><thead><tr><th scope="col">${s.source === "document" ? T("Abschnitt der Datei") : T("Änderung im Code")}</th><th scope="col">${T("Auswirkung auf die Dokumentation")}</th><th scope="col">${T("Vorschlag")}</th></tr></thead><tbody>${all.slice(0, most).map(line).join("")}</tbody></table></div>
        ${all.length > most ? `<p>${act("more", T("Weitere {n} zeigen", { n: Math.min(PAGE, all.length - most) }))}</p>` : ""}` : `<p>${state === "open" ? T("Nichts mehr offen.") : T("Keine Zeile passt.")}</p>`}`;
  }

  function draw(force) {
    const html = Sheets.current ? sheet ? page() : `<h1>${T("Delta-Sheet")}</h1><p>${T("Wird geladen …")}</p>` : list ? overview() : `<h1>${T("Abgleich")}</h1><p>${T("Wird geladen …")}</p>`;
    if (html === shown && !force) return;
    const now = document.activeElement, inside = box.contains(now), id = inside && now.id, row = inside && now.closest("tr")?.id, what = inside && now.dataset.act, at = now?.selectionStart, open = [...box.querySelectorAll("details[open]")].map(d => d.closest("tr")?.id + d.firstElementChild.textContent);
    box.innerHTML = shown = html;
    for (const d of box.querySelectorAll("details")) d.open = open.includes(d.closest("tr")?.id + d.firstElementChild.textContent);
    if (!inside) return;
    const el = id && $(id) || row && what && $(row)?.querySelector(`[data-act="${what}"]`) || row && $(row) || what && box.querySelector(`[data-act="${what}"]`) || $("sheets-title");
    el?.focus({ preventScroll: true });
    if (at != null && el?.matches("textarea, input:not([type])")) el.setSelectionRange(at, at);
  }

  async function load() {
    clearTimeout(timer);
    if (S.view !== "sheets") return;
    const id = Sheets.current;
    try {
      const got = await Api.json("GET", Store.url(id ? `/sheets/${id}` : "/sheets"));
      if (id !== Sheets.current || S.view !== "sheets") return;
      if (id) { sheet = got; if (form?.row && !sheet.rows.some(r => r.id === form.row)) form = null; } else list = got;
      draw();
    } catch (e) { say(e.text, true); }
    timer = setTimeout(load, id && sheet?.waiting ? 4000 : 30000);
  }
  Sheets.show = () => {
    if (sheet?.id !== Sheets.current) { sheet = null; form = null; state = "open"; kind = ""; most = PAGE; say(""); }
    if (!Sheets.current && !busy) say("");
    draw(true); load();
  };

  async function send(method, path, body, done) {
    say(T("Wird gespeichert …"));
    try { await Store.flush(); await Api.send(method, path, body); } catch (e) { say(e.text, true); return false; }
    form = null;
    await Promise.all([load(), Store.poll()]);
    say(done);
    if (document.activeElement === document.body) $("sheets-title").focus({ preventScroll: true });
    return true;
  }
  const start = (row, what, more) => { form = { row, what, topic: "", text: "", ...more }; draw(); (box.querySelector("[data-form] :is(input, select, textarea)"))?.focus(); };
  async function pdf() {
    await Releases.pdfLib();
    const s = sheet, small = { fontSize: 8, color: Releases.ink("muted") }, plain = t => String(t).replace(/`/g, "").replace(/→/g, "->"), cell = t => ({ text: plain(t) }), where = r => r.found ? `${T("Steht in")} ${name(r.found)}` : r.data && r.where ? `${T("Passt in")} ${name(r.where)}` : r.spots.length ? r.spots.map(x => name(x.where) + (x.reason ? `: ${x.reason}` : "")).join("\n") : r.where ? `${T("Fehlt in")} ${name(r.where)}` : r.note || (r.state === "open" ? T("Passt zu keinem Kapitel") : "");
    const how = r => r.data ? Links.plain(Markdown.bare(r.data.text)).replace(/^\[Tabelle \d+\]$/gm, T("(Tabelle)")).replace(/```bild\n[^`]*```/g, T("(Bild)")) : r.slot ? r.slot.cells.join(" | ") : r.spots.map(x => x.suggestion).filter(Boolean).join("\n") || r.suggestion;
    const doc = { info: { title: `Delta-Sheet ${s.n}` }, language: "de", pageSize: "A4", pageOrientation: "landscape", pageMargins: [36, 36, 36, 40], defaultStyle: { fontSize: 8, lineHeight: 1.2, color: Releases.ink("text") },
      footer: (p, n) => ({ text: `${Store.project.name}, ${T("Delta-Sheet {n}", { n: s.n })}   ${p} / ${n}`, alignment: "right", margin: [36, 12, 36, 0], ...small }),
      content: [{ text: `${T("Delta-Sheet {n}", { n: s.n })}, ${Store.project.name}`, fontSize: 16, bold: true, margin: [0, 0, 0, 6] },
        { text: `${SERVERS[s.source]}: ${s.name}, ${s.before ? `${s.before} bis ` : ""}${s.after}${s.after ? ". " : ""}${when(s.at)}, ${s.who}` }, { text: counted(s.counts) },
        { text: s.closed ? `${T("Abgeschlossen am {at} von {who}.", { at: when(s.closed), who: s.closer })}${s.release ? ` ${T("Enthalten in Release {n}.", { n: s.release })}` : ""}` : T("Noch nicht abgeschlossen."), margin: [0, 0, 0, 10] },
        { layout: "lightHorizontalLines", table: { headerRows: 1, widths: [18, "*", "*", "*", 110], body: [["Nr.", s.source === "document" ? T("Abschnitt der Datei") : T("Änderung im Code"), T("Auswirkung auf die Dokumentation"), T("Vorschlag"), T("Stand")].map(t => ({ text: t, bold: true })),
          ...s.rows.map(r => [cell(r.n), { stack: [{ text: plain(r.title), bold: true }, ...(r.path ? [{ text: `${r.path}:${r.line}`, ...small }] : [])] }, cell(where(r)), cell(how(r)), cell([STATES[r.state], r.who && `${r.who}, ${when(r.at)}`, r.reason].filter(Boolean).join("\n"))])] } }] };
    Api.keep(await new Promise((ok, no) => { try { pdfMake.createPdf(doc).getBlob(ok); } catch (e) { no(e); } }), `Delta-Sheet ${s.n} ${Store.project.name}.pdf`.replace(/[\\/:*?"<>|]/g, "-"));
  }

  box.addEventListener("click", async ev => {
    const hit = ev.target.closest("[data-act]");
    if (!hit || hit.disabled) return;
    const what = hit.dataset.act, r = sheet?.rows.find(r => r.id === hit.closest("tr")?.dataset.id);
    if (what === "connect" || what === "noconnect") { connecting = what === "connect"; draw(); return (connecting ? $("repo-url") : box.querySelector('[data-act="connect"]')).focus(); }
    if (what === "disconnect") return void await send("DELETE", Store.url("/repo"), undefined, T("Verbindung entfernt. Die Delta-Sheets bleiben."));
    if (what === "fetch") {
      busy = true; draw(); say(T("Der neue Stand wird geholt und verglichen …"));
      let got, problem = "";
      try { await Store.flush(); got = await Api.json("POST", Store.url("/repo/fetch")); await Store.poll(); } catch (e) { problem = e.text; }
      busy = false;
      if (got?.sheet && S.view === "sheets" && !Sheets.current) { say(""); location.hash = `abgleich-${got.sheet.id}`; return; }
      await load(); return say(problem || (got.same ? T("Es gibt nichts Neues.") : T("Neuer Stand geholt. Für die Dokumentation ändert sich nichts.")), !!problem);
    }
    if (what === "more") { most += PAGE; return draw(); }
    if (what === "excel" || what === "pdf") { say(T("Wird erstellt …")); try { await (what === "pdf" ? pdf() : Api.save(url("/excel"))); say(T("Gespeichert.")); } catch (e) { say(e.text || T("Die Datei konnte nicht erstellt werden."), true); } return; }
    if (what === "again") return void await send("POST", url("/again"), undefined, T("Die Prüfung läuft."));
    if (what === "close") return void await send("POST", url("/close"), undefined, T("Abgeschlossen. Das Blatt ist jetzt unveränderlich."));
    if (what === "ignoreall") return start("", "ignore");
    if (what === "cancel") { const id = form.row; form = null; draw(); return (id ? $(`row-${id}`)?.querySelector("[data-act]") : box.querySelector('[data-act="ignoreall"]'))?.focus(); }
    if (what === "ignore") return start(r.id, "ignore");
    if (what === "where") return start(r.id, "where", { topic: r.topic || r.spots[0]?.topic || "" });
    if (what === "write") return start(r.id, "write", { topic: r.topic, text: r.data ? (r.data.title && (r.filled || r.data.title.toLowerCase() !== (r.where?.title || "").toLowerCase()) ? `## ${r.data.title}\n\n` : "") + r.data.text : r.suggestion || r.says, cells: r.slot && [...r.slot.cells] });
    if (what === "take" || what === "takeall") return void await send("POST", url("/take"), { rows: what === "take" ? [r.id] : ready().map(r => r.id) }, T("Übernommen."));
    if (what === "open") return void await send("POST", url("/decide"), { rows: [r.id], status: "open" }, T("Wieder offen."));
    if (what === "apply") { const s = r.spots.find(s => s.index === +hit.dataset.spot); return void await send("POST", url(`/rows/${r.id}/replace`), { index: s.index, text: s.suggestion }, T("Geändert.")); }
    if (what === "word") {
      if (!form.topic) { say(T("Bitte zuerst den Abschnitt wählen."), true); return $("f-topic").focus(); }
      const f = form; f.busy = true; draw();
      try { const got = await Api.json("POST", url(`/rows/${r.id}/wording`), { topic: f.topic }); f.text = got.text; f.note = got.lost.length ? T("Bitte prüfen. Im Vorschlag fehlt: {w}", { w: got.lost.join(", ") }) : T("Vorschlag der KI. Bitte prüfen."); } catch (e) { f.note = e.text; }
      f.busy = false; if (form === f) draw();
    }
  });
  box.addEventListener("input", ev => {
    const t = ev.target;
    if (!form || !t.closest("[data-form]")) return;
    if (t.dataset.cell) form.cells[t.dataset.cell] = t.value; else if (t.id === "f-topic") form.topic = t.value; else form.text = t.value;
  });
  async function upload(file) {
    say(T("Die Datei wird gelesen …"));
    try {
      const { sheet: got } = await Api.json("POST", Store.url("/document"), Api.form([["file", file]]));
      await Store.poll(); say(""); if (S.view === "sheets") location.hash = `abgleich-${got.id}`;
    } catch (e) { say(e.text, true); }
  }
  box.addEventListener("change", ev => {
    if (ev.target.id === "doc-file") { if (ev.target.files[0]) upload(ev.target.files[0]); ev.target.value = ""; return; }
    if (ev.target.id === "s-state") state = ev.target.value; else if (ev.target.id === "s-kind") kind = ev.target.value; else return;
    most = PAGE; form = null; draw();
  });
  box.addEventListener("submit", async ev => {
    ev.preventDefault();
    if (ev.target.id === "repo-form") {
      const token = $("repo-token").value;
      say(T("Wird gespeichert …"));
      try { await Api.send("PUT", Store.url("/repo"), { url: $("repo-url").value, branch: $("repo-branch").value, ...(token && { token }) }); connecting = false; await Promise.all([load(), Store.poll()]); say(T("Gespeichert. Jetzt lässt sich der erste Stand holen.")); $("sheets-title").focus({ preventScroll: true }); } catch (e) { say(e.text, true); }
      return;
    }
    const f = form, ids = f.row ? [f.row] : rows().filter(r => r.state === "open").map(r => r.id);
    if (f.what !== "ignore" && !f.cells && !f.topic) { say(T("Bitte zuerst den Abschnitt wählen."), true); return $("f-topic").focus(); }
    if (f.what === "ignore") return void await send("POST", url("/decide"), { rows: ids, status: "ignored", reason: f.text }, T("Als nicht relevant vermerkt."));
    if (f.what === "where") return void await send("POST", url("/decide"), { rows: ids, status: "taken", topic: f.topic }, T("Als dokumentiert vermerkt."));
    if (sheet.rows.find(r => r.id === f.row)?.data) return void await send("POST", url("/take"), { rows: [f.row], topic: f.topic, text: f.text }, T("Übernommen."));
    await send("POST", url(`/rows/${f.row}/write`), { topic: f.topic, ...(f.cells ? { cells: f.cells } : { text: f.text }) }, T("Übernommen."));
  });
}
