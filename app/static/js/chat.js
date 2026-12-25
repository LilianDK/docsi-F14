/* Chat je Buch. Der Browser schickt nur Frage, Verlauf und Buch oder Release. Den Inhalt liest der Server selbst, nach der Prüfung
   der Rechte und nur aus diesem einen Buch. Der Verlauf bleibt in diesem Browser, je Konto und Projekt getrennt. */
const Chat = {};
{
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const KEY = () => `docsi-chat-${Store.me.id}-${Store.project.id}`;
  let log = null, open = false, shownId = "";
  const running = {};   // Buch-id -> { ctl, text } der laufenden Antwort
  const load = () => { if (!log) { log = {}; try { log = JSON.parse(localStorage.getItem(KEY())) || {}; } catch {} } return log; };
  const save = () => { try { localStorage.setItem(KEY(), JSON.stringify(log)); } catch {} };
  Chat.forget = () => { try { for (const k of Object.keys(localStorage)) if (k.startsWith("docsi-chat-")) localStorage.removeItem(k); } catch {} };
  const key = b => b.key || b.id;   // jedes Buch und jedes Release hat seinen eigenen Verlauf
  const link = (b, id) => b.release ? `release-${b.release.id}-${id}` : id;
  const turns = id => load()[id] ||= [];
  const version = b => b.release ? T("Release {a}", { a: b.release.n }) : T("Working Version");

  // Alle Abschnitte dieses einen Buchs mit Nummer
  const topics = b => b.chapters.flatMap((c, i) => [c, ...(c.sections || [])].map((t, j) => ({
    id: t.id, nr: j ? `${i + 1}.${j}` : `${i + 1}`, title: t.title,
    text: [...t.text.filter(p => !Tables.spot(p)).map(p => Links.plain(Markdown.bare(p), b, g => !g ? T("Link defekt") : g.web ? g.href : `siehe [${g.nr}]`)), ...Tables.of(t).flatMap(x => Tables.lines(x)).map(p => Links.plain(p, b, g => !g ? T("Link defekt") : g.web ? g.href : `siehe [${g.nr}]`))].join("\n")
  })));
  const STOP = new Set("aber alle auch auf aus bei das dass dem den der des die ein eine einem einen einer für gibt hat ich ihr ist kann man mit nach nicht oder sich sie sind steht über und uns unter von was welche welcher welches wann warum wer werden wie wir wird worum zum zur".split(" "));
  const words = q => [...new Set(q.toLowerCase().match(/[\p{L}\p{N}_-]{3,}/gu) || [])].filter(w => !STOP.has(w));
  // Treffer nach Stichworten; Wortstamm grob über die ersten Buchstaben
  function rank(b, q) {
    const keys = words(q).map(w => w.length > 6 ? w.slice(0, -2) : w);
    return topics(b).map(t => ({ ...t, score: keys.reduce((n, k) => n + (t.title.toLowerCase().includes(k) ? 3 : 0) + (t.text.toLowerCase().includes(k) ? 1 : 0), 0) })).sort((a, z) => z.score - a.score);
  }
  // Abschnittsnummern werden Links, wenn es sie im Buch gab
  const answer = (m, b) => Markdown.paras(m.text).map(p => Markdown.html(p, b)).join("").replace(/\[(\d+(?:\.\d+)?)\]/g, (all, nr) => m.refs?.[nr] ? `<a href="#${esc(m.refs[nr].id)}" title="${esc(m.refs[nr].title)}">${nr}</a>` : all);
  // Eingrenzen: Kapitel und Kommentare, gilt je Buch, bis die Seite neu geladen wird
  const limits = {};
  const limit = k => limits[k] ||= { chapters: [], comments: "no" };
  const COMMENTS = { no: T("Ohne Kommentare"), with: T("Mit Kommentaren"), only: T("Nur Kommentare") };
  function drawLimit(b) {
    const now = limit(key(b)), box = $("chat-limit"), names = b.chapters.flatMap((c, i) => now.chapters.includes(c.id) ? [`${i + 1}`] : []);
    box.querySelector("summary").textContent = [names.length ? T("Kapitel {n}", { n: names.join(", ") }) : T("Alle Kapitel"), ...(b.release ? [] : [COMMENTS[now.comments].replace(/^./, a => a.toLowerCase())])].join(", ");
    if (box.dataset.book === key(b)) return;
    box.dataset.book = key(b);
    box.querySelector("div").innerHTML = `${b.release ? "" : `<label>${T("Kommentare")}<select id="chat-comments">${Object.entries(COMMENTS).map(([v, l]) => `<option value="${v}"${v === now.comments ? " selected" : ""}>${l}</option>`).join("")}</select></label>`}
      <div role="group" aria-label="${T("Nur in diesen Kapiteln suchen")}">${b.chapters.map((c, i) => `<label><input type="checkbox" value="${esc(c.id)}"${now.chapters.includes(c.id) ? " checked" : ""}>${i + 1} ${esc(c.title)}</label>`).join("")}</div>`;
  }
  function draw() {
    const b = Docs.book();
    if (!b) return;
    const id = key(b), run = running[id], list = turns(id);
    if (shownId && shownId !== id) $("ask").value = "";
    shownId = id;
    $("chat-title").textContent = b.title;
    drawLimit(b);
    $("chat-scope").textContent = `${T("Durchsucht nur dieses Buch, gerade")} ${b.release ? "" : `${T("die")} `}${T("{a}. Den Verlauf sehen nur Sie.", { a: version(b) })}`;
    $("chat-log").innerHTML = list.map(m => m.role === "user" ? `<p class="q">${esc(m.text)}</p>`
      : m.hits ? `<div class="a"><p>${esc(m.text)}</p>${m.hits.length ? `<ul>${m.hits.map(h => `<li><a href="#${esc(h.id)}">${esc(h.nr)} ${esc(h.title)}</a></li>`).join("")}</ul>` : ""}</div>`
      : `<div class="a${m.error ? " err" : ""}">${m.error ? `<p>${esc(m.text)}</p>` : answer(m, b)}</div>`).join("")
      + (run ? `<div class="a"><p id="chat-live">${esc(run.text || T("Die KI liest das Buch …"))}</p></div>` : "");
    $("chat-send").textContent = run ? T("Stopp") : T("Fragen");
    $("chat-clear").hidden = !list.length || !!run;
    $("chat-log").scrollTop = $("chat-log").scrollHeight;
  }
  async function ask(q) {
    const b = Docs.book(), k = key(b), list = turns(k);
    // Nur echte Fragen und Antworten aus diesem Buch, höchstens die letzten 12
    const history = list.filter(m => !m.hits && !m.error).slice(-12).map(m => ({ role: m.role, content: m.text }));
    list.push({ role: "user", text: q });
    const run = running[k] = { ctl: new AbortController(), text: "" };
    draw();
    try {
      if (!b.release) await Store.flush();
      const { text, part, read, cut_off } = await Api.json("POST", Store.url(`/books/${b.id}/chat`), { question: q, history, release: b.release?.id, topics: limit(k).chapters.filter(id => b.chapters.some(c => c.id === id)), comments: b.release ? "no" : limit(k).comments }, { signal: run.ctl.signal });
      const more = [cut_off && T("Antwort gekürzt"), part && read.length && T("Gelesen: Stellen aus {list}", { list: read.map(n => `[${n}]`).join(", ") })].filter(Boolean).join(". ");
      list.push({ role: "assistant", text: text + (more && `\n\n(${more})`), refs: Object.fromEntries(topics(b).map(t => [t.nr, { id: link(b, t.id), title: t.title }]).filter(([nr]) => (text + more).includes(`[${nr}]`))) });
    } catch (e) {
      // Ohne KI hilft wenigstens die Stichwortsuche in diesem Buch
      const hits = e.status === 502 ? rank(b, q).filter(t => t.score).slice(0, 5).map(({ id, nr, title }) => ({ id: link(b, id), nr, title })) : [];
      if (hits.length) list.push({ role: "assistant", hits, text: `${e.text}\n\n${T("Die Stichwortsuche in diesem Buch findet:")}` });
      else list.push({ role: "assistant", error: true, text: e.stopped ? T("Angehalten.") : e.text || T("Die Antwort ist fehlgeschlagen. Bitte noch einmal fragen.") });
    }
    delete running[k];
    log[k] = list.slice(-60); save(); draw();
  }

  function toggle(on) {
    open = on; $("chat").hidden = !on; document.body.classList.toggle("asking", on);
    for (const b of document.querySelectorAll(".ask-open")) b.setAttribute("aria-expanded", on);
    Notes.align();
    if (on) { draw(); $("ask").focus(); } else [...document.querySelectorAll(".ask-open")].find(b => b.offsetParent)?.focus();
  }
  Docs.onShow = () => { if (open) Docs.book() ? draw() : toggle(false); };
  document.addEventListener("click", e => { if (e.target.matches(".ask-open") && Docs.book()) toggle(!open); });
  $("chat-limit").addEventListener("change", () => {
    const now = limit(shownId);
    now.chapters = [...$("chat-limit").querySelectorAll("input:checked")].map(i => i.value);
    now.comments = $("chat-comments")?.value || "no";
    drawLimit(Docs.book());
  });
  $("chat-close").addEventListener("click", () => toggle(false));
  $("chat").addEventListener("keydown", e => { if (e.key === "Escape") toggle(false); });
  $("chat-clear").addEventListener("click", () => { delete load()[shownId]; save(); draw(); $("ask").focus(); });
  $("chat-log").addEventListener("click", e => { if (e.target.closest("a") && matchMedia("(max-width: 640px)").matches) toggle(false); });
  $("ask").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("chat-form").requestSubmit(); } });
  $("chat-form").addEventListener("submit", e => {
    e.preventDefault();
    if (running[shownId]) return running[shownId].ctl.abort();
    const q = $("ask").value.trim();
    if (q) { $("ask").value = ""; ask(q); }
  });
}
