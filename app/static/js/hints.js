/* Schreibhilfe beim Bearbeiten: ein Strich neben dem Absatz, der Hinweis dazu in der rechten Spalte.
   Ändert nie von selbst etwas. Ein Hinweis gilt, solange sein Absatz unverändert im Eingabefeld steht. */
{
  const $ = id => document.getElementById(id), { esc } = Docs;
  const WAIT = 1200;          // Pause beim Tippen, bevor gefragt wird
  const states = new Map();   // Abschnitt -> { asked, hints, hidden, open, ai, timer }
  let active = null, shape = null;

  const area = id => $("edit-" + id);
  const alive = id => states.get(id).hints.filter(h => area(id).value.includes(h.own));
  const say = (h, id) => h.kind === "style" ? h.notes.map(esc).join("<br>") : h.kind === "link" ? `„${esc(h.word)}“ wird in <b>${esc(h.nr)} ${esc(h.title)}</b> erklärt.`
    : h.id === id ? "Das steht fast genauso <b>weiter oben in diesem Abschnitt</b>." : `Das steht fast genauso in <b>${esc(h.nr)} ${esc(h.title)}</b>.`;
  // Der andere Absatz. Markiert ist, was hier nicht vorkommt
  const other = h => {
    const mine = new Set(h.own.toLowerCase().match(/[\p{L}\p{N}]+/gu));
    return h.other.split(/([\p{L}\p{N}]+)/u).map((s, i) => i % 2 && !mine.has(s.toLowerCase()) ? `<ins>${esc(s)}</ins>` : esc(s)).join("");
  };
  // Urteil des großen Modells, mit Vorher und Nachher
  const VERDICT = { double: "Wirklich doppelt.", related: "Verwandt, beide haben ihren Platz.", conflict: "Das widerspricht sich." };
  const change = (a, b) => (Diff.words(a, b) || [{ op: "del", t: a }, { op: "ins", t: b }]).map(s => s.op ? `<${s.op}>${esc(Links.plain(s.t))}</${s.op}>` : esc(Links.plain(s.t))).join("").replace(/<\/del><ins>/g, "</del> <ins>");
  const verdict = (h, a) => !a ? "" : `<div class="hint-ai" role="status">${a.busy ? `<p>${h.kind === "style" ? "Die KI schreibt …" : "Die KI prüft …"}</p>` : a.error ? `<p>${esc(a.error)}</p>`
    : `${a.verdict ? `<p><b>${VERDICT[a.verdict]}</b> ${esc(a.reason)}</p>` : a.text ? "" : "<p>Die KI hat keinen besseren Vorschlag.</p>"}${a.text ? `<p class="edited">Vorschlag für diesen Absatz</p><p class="hint-other">${change(h.own, a.text)}</p>${a.lost.length ? `<p class="bad">Fehlt danach: ${esc(a.lost.join(", "))}</p>` : ""}<p><button type="button" class="link" data-hint="take">Übernehmen</button><button type="button" class="link" data-hint="drop">Verwerfen</button></p>` : ""}`}</div>`;
  const card = (h, id, open, ai) => `<li class="hint" data-key="${esc(h.key)}" tabindex="-1"><p>${say(h, id)}</p>
    ${open ? `<p class="hint-other">${other(h)}</p><p class="edited">Markiert ist, was nur dort steht.</p>` : ""}
    ${verdict(h, ai)}
    <p>${h.kind === "style" ? `<button type="button" class="link" data-hint="check"${ai?.busy ? " disabled" : ""}>Umformulieren</button>` : h.kind === "link" ? '<button type="button" class="link" data-hint="link">Verlinken</button>'
      : `<button type="button" class="link" data-hint="compare" aria-expanded="${open}">${open ? "Zuklappen" : "Vergleichen"}</button><button type="button" class="link" data-hint="check"${ai?.busy ? " disabled" : ""}>KI fragen</button>${h.id === id ? "" : '<button type="button" class="link" data-hint="replace">Durch Link ersetzen</button>'}`}<button type="button" class="link" data-hint="hide">Ausblenden</button></p></li>`;

  // Wo ein Absatz im Eingabefeld steht. Dafür liegt derselbe Text unsichtbar in einem gleich breiten Element
  function spots(el, list) {
    const css = getComputedStyle(el), m = shape ||= document.body.appendChild(Object.assign(document.createElement("div"), { className: "hint-shape", ariaHidden: "true" }));
    for (const p of ["font", "letterSpacing", "padding", "borderWidth", "borderStyle", "lineHeight", "tabSize"]) m.style[p] = css[p];
    m.style.width = el.offsetWidth + "px";
    return list.map(h => {
      const at = el.value.indexOf(h.own), part = document.createElement("span");
      part.textContent = h.own;
      m.replaceChildren(el.value.slice(0, at), part, el.value.slice(at + h.own.length));
      const box = part.getBoundingClientRect(), top = box.top - m.getBoundingClientRect().top - el.scrollTop;
      return { top, height: box.height };
    });
  }

  function draw(id) {
    const st = states.get(id), el = area(id), side = document.querySelector(`.thread[data-topic="${CSS.escape(id)}"] .hints`), bars = $("bars-" + id);
    if (!st || !el || !side || !bars) return;
    const list = alive(id), places = spots(el, list);
    const html = (list.length ? `<ul>${list.map(h => card(h, id, st.open.has(h.key), st.ai[h.key + h.own])).join("")}</ul>` : "")
      + (st.hidden ? `<p class="edited">${st.hidden} ${st.hidden === 1 ? "Hinweis" : "Hinweise"} ausgeblendet. <button type="button" class="link" data-hint="all">Wieder zeigen</button></p>` : "");
    if (side.dataset.html !== html) {
      const now = document.activeElement, back = side.contains(now) && [now.closest(".hint")?.dataset.key, now.dataset.hint];
      side.innerHTML = side.dataset.html = html;
      if (back) (side.querySelector(`[data-key="${back[0]}"] ${back[1] ? `[data-hint="${back[1]}"]` : ""}`) || el).focus({ preventScroll: true });
    }
    const lines = list.map((h, i) => `<button type="button" class="bar ${h.kind}" data-key="${esc(h.key)}" style="top:${places[i].top}px;height:${places[i].height}px" title="Hinweis zeigen" aria-label="Hinweis zeigen: ${h.kind === "style" ? "Klarer schreiben" : `${esc(h.nr)} ${esc(h.title)}`}"></button>`).join("");
    if (bars.dataset.html !== lines) bars.innerHTML = bars.dataset.html = lines;
    // Am breiten Bildschirm steht der Hinweis auf Höhe seines Absatzes
    const beside = getComputedStyle(el.closest(".topic")).display === "grid", from = bars.getBoundingClientRect().top;
    side.querySelectorAll(".hint").forEach((li, i) => {
      li.style.marginTop = "";
      if (beside) li.style.marginTop = Math.max(0, from + places[i].top - 12 - li.getBoundingClientRect().top) + "px";
    });
    mark();
  }
  const mark = () => { for (const x of document.querySelectorAll(".hint, .bar")) x.classList.toggle("on", x.dataset.key === active); };

  async function ask(id) {
    const st = states.get(id), el = area(id);
    if (!st || !el) return;
    const text = st.asked = el.value;
    let found;
    try { found = await HintSource.ask(id, text); } catch { return; }   // Schreiben geht vor: ohne Antwort eben kein Hinweis
    if (states.get(id) !== st || st.asked !== text) return;
    st.hints = found.hints; st.hidden = found.hidden;
    draw(id);
  }
  // Nach jedem Zeichnen: neue Eingabefelder und geänderte Texte erkennen
  function sync() {
    const open = [...document.querySelectorAll("#chapter .edit")];
    if (!open.length) { for (const st of states.values()) clearTimeout(st.timer); states.clear(); active = null; return; }
    for (const el of open) {
      const id = el.dataset.topic, fresh = !states.has(id);
      if (fresh) states.set(id, { asked: null, hints: [], hidden: 0, open: new Set(), ai: {} });
      const st = states.get(id);
      if (st.asked !== el.value && st.waiting !== el.value) {
        clearTimeout(st.timer); st.waiting = el.value;
        st.timer = setTimeout(() => { st.waiting = null; ask(id); }, fresh ? 200 : WAIT);
      }
      draw(id);
    }
  }
  // Text im Eingabefeld ersetzen. So bleibt „Rückgängig“ mit Strg+Z möglich
  function write(el, from, to, text) {
    el.focus(); el.setSelectionRange(from, to);
    if (!document.execCommand("insertText", false, text)) { el.setRangeText(text, from, to, "end"); el.dispatchEvent(new Event("input", { bubbles: true })); }
  }

  $("chapter").addEventListener("click", async e => {
    const bar = e.target.closest(".bar"), what = e.target.dataset.hint;
    if (bar) {
      active = bar.dataset.key; Docs.unfold(); mark();
      const li = document.querySelector(`.hint[data-key="${active}"]`);
      li?.focus({ preventScroll: true }); li?.scrollIntoView({ block: "nearest" });
      return;
    }
    const li = e.target.closest(".hint"), id = e.target.closest(".topic")?.dataset.topic, st = states.get(id);
    if (li) { active = li.dataset.key; mark(); }
    if (!what || !st) return;
    const el = area(id), h = st.hints.find(h => h.key === li?.dataset.key), at = h ? el.value.indexOf(h.own) : -1;
    if (what === "all") { try { await HintSource.showAll(id); } catch { return; } return ask(id); }
    if (at < 0) return;
    if (what === "compare") { if (!st.open.delete(h.key)) st.open.add(h.key); draw(id); }
    if (what === "replace") write(el, at, at + h.own.length, `Siehe [${h.title.replace(/[[\]]/g, "")}](#${h.id}).`);
    if (what === "link") { const from = at + h.own.indexOf(h.before + h.word) + h.before.length; write(el, from, from + h.word.length, `[${h.word}](#${h.id})`); }
    if (what === "take") write(el, at, at + h.own.length, st.ai[h.key + h.own].text);
    if (what === "drop") { delete st.ai[h.key + h.own]; draw(id); }
    if (what === "check") {
      const key = h.key + h.own;
      st.ai[key] = { busy: true }; draw(id);
      try { st.ai[key] = h.kind === "style" ? await HintSource.rephrase(id, h) : await HintSource.check(id, el.value, h); } catch (e) { st.ai[key] = { error: e.text || "Die Prüfung ist fehlgeschlagen." }; }
      draw(id);
    }
    if (what === "hide") {
      try { await HintSource.hide(id, h.key); } catch { return; }
      st.hints = st.hints.filter(x => x !== h); draw(id); ask(id);
    }
  });
  addEventListener("resize", () => { for (const id of states.keys()) draw(id); });
  Docs.onThreads = sync;
}
