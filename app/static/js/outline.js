/* Aufbau eines Buchs, Adresse #aufbau-<Buch>: Kapitel und Abschnitte hinzufügen, verschieben, umbenennen und herausnehmen.
   Gerechnet wird mit einer flachen Liste [{ id, type, level }], level 1 ist ein Kapitel, 2 ein Abschnitt darin. Der Server prüft und speichert (app/outline.py).
   Herausgenommenes behält Text und Kommentare und steht unten zum Wiederaufnehmen. */
const Outline = {
  current: null,   // Buch der offenen Seite
  parse: hash => /^aufbau-([\w-]+)$/.exec(hash)?.[1] || null,
  flat: chapters => chapters.flatMap(c => [{ id: c.id, type: c.type, level: 1 }, ...(c.sections || []).map(s => ({ id: s.id, type: s.type, level: 2 }))]),
  tree(list) { const out = []; for (const { level, ...x } of list) if (level === 1) out.push({ ...x, sections: [] }); else out.at(-1).sections.push(x); return out; },
  // Ein Kapitel mit seinen Abschnitten oder ein einzelner Abschnitt: [Anfang, Ende)
  block(list, id) { const from = list.findIndex(x => x.id === id); let to = from + 1; if (list[from].level === 1) while (list[to]?.level === 2) to++; return [from, to]; },
  // Block an eine Stelle der übrigen Liste setzen. Ein Kapitel landet nie mitten in einem anderen, ein Abschnitt nie vor dem ersten Kapitel
  place(list, id, at, level) {
    const [from, to] = this.block(list, id), part = list.slice(from, to), rest = [...list.slice(0, from), ...list.slice(to)];
    if (level === 1) while (rest[at]?.level === 2) at++; else at = Math.max(1, at);
    if (!rest.length || level === 2 && !rest.some(x => x.level === 1)) return list;
    part[0] = { ...part[0], level };
    return [...rest.slice(0, at), ...part, ...rest.slice(at)];
  },
  move(list, id, by) {
    const [from, to] = this.block(list, id), { level } = list[from];
    if (level === 2) return by < 0 ? from > 1 ? this.place(list, id, from - 1, 2) : list : to < list.length ? this.place(list, id, from + 1, 2) : list;
    if (by < 0) { if (!from) return list; let at = from - 1; while (list[at].level === 2) at--; return this.place(list, id, at, 1); }
    return to < list.length ? this.place(list, id, from + 1, 1) : list;
  },
  // Kapitel zum Abschnitt des vorigen Kapitels machen, Abschnitt zum eigenen Kapitel hinter seinem bisherigen
  shift(list, id, level) {
    const [from] = this.block(list, id);
    if (list[from].level === level || level === 2 && !from) return list;
    return this.place(list, id, from, level);
  }
};
{
  const { $, esc, books, bookIcon } = Book, box = $("outline-body");
  const TYPES = { concept: T("Erklärung"), task: T("Anleitung"), reference: T("Zum Nachschlagen"), troubleshooting: T("Fehlerbehebung"), glossentry: T("Begriffserklärung") };
  const GRIP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01"/></svg>';
  let list = [], rev = 0, out = [], extras = [], names = {}, chosen = null, undo = null, busy = 0, line = Promise.resolve(), html = "";

  const say = (text, bad) => { $("outline-state").textContent = text; $("outline-state").classList.toggle("bad", !!bad); };
  const book = () => Store.books.find(b => b.id === Outline.current);
  const numbers = l => { let c = 0, s = 0; return l.map(x => x.level === 1 ? (s = 0, `${++c}`) : `${c}.${++s}`); };
  const title = id => Store.data.edits[id]?.title?.trim() || names[id] || "";

  function take() {
    const b = book();
    if (!b || busy) return;
    if (b.outline.rev !== rev) undo = null;   // jemand anderes hat umgeordnet, das soll niemand versehentlich zurücknehmen
    list = Outline.flat(b.chapters); rev = b.outline.rev; out = b.outline.out; extras = b.outline.extras;
    names = Object.fromEntries([...b.chapters.flatMap(c => [c, ...(c.sections || [])]), ...extras.flatMap(t => [t, ...t.sections]), ...out].map(t => [t.id, t.title]));
  }

  const act = (what, label, off) => `<button type="button" class="link" data-act="${what}"${off ? " disabled" : ""}>${label}</button>`;
  const tools = (x, i) => {
    const [, to] = Outline.block(list, x.id), only = x.level === 1 && to - i === list.length;
    return `<div class="otools"><label>${T("Überschrift")}<input id="outline-name" maxlength="120" value="${esc(title(x.id))}"></label>
      <label>${T("Art")}<select id="outline-type">${Object.entries(TYPES).map(([k, name]) => `<option value="${k}"${k === x.type ? " selected" : ""}>${name}</option>`).join("")}</select></label>
      <p class="acts">${act("up", T("Nach oben"), x.level === 1 ? !i : i < 2)}${act("down", T("Nach unten"), to >= list.length)}${x.level === 1 ? act("in", T("Zum Abschnitt machen"), !i) : act("out", T("Zum Kapitel machen"))}${act("section", T("Abschnitt hinzufügen"))}${act("remove", T("Herausnehmen"), only)}</p></div>`;
  };
  function draw(focus) {
    const b = book();
    if (!b) return;
    const nr = numbers(list), rows = list.map((x, i) => `<li class="level${x.level}${x.id === chosen ? " on" : ""}" data-id="${x.id}"><div class="oline">
      <button type="button" class="grip" id="grip-${x.id}" aria-label="${T("Verschieben: {a}", { a: `${nr[i]} ${esc(title(x.id))}` })}" aria-describedby="outline-keys">${GRIP}</button>
      <button type="button" class="oname" id="oname-${x.id}" aria-expanded="${x.id === chosen}"><span class="num">${nr[i]}</span> <span${T.doc}>${esc(title(x.id))}</span></button></div>${x.id === chosen ? tools(x, i) : ""}</li>`).join("");
    const lost = t => [t.written && T("mit Text"), t.comments && (t.comments === 1 ? T("1 Kommentar") : T("{n} Kommentare", { n: t.comments })), !t.own && T("aus der Vorlage")].filter(Boolean).join(", ");
    const next = `<p class="from">${bookIcon({ color: Versions.color(b) })}<span${T.doc}>${esc(b.title)}</span></p><h1 id="outline-title" tabindex="-1">${T("Aufbau")}</h1>
      <p class="intro">${T("Kapitel und Abschnitte dieses Buchs. Ziehen Sie eine Zeile am Griff an ihre neue Stelle oder klicken Sie sie an, um sie zu ändern.")}</p>
      <ul class="outline" id="outline-list">${rows}</ul><p class="acts"><button type="button" class="add" data-act="chapter">${T("Kapitel hinzufügen")}</button>${undo ? act("undo", T("Rückgängig")) : ""}</p>
      ${out.length ? `<section class="oout"><h2>${T("Nicht im Buch")}</h2><p>${T("Text und Kommentare bleiben erhalten. In ein Release kommt davon nichts.")}</p>
        <ul>${out.map(t => `<li><span><b${T.doc}>${esc(title(t.id))}</b>${lost(t) ? ` <span class="meta">${lost(t)}</span>` : ""}</span><button type="button" class="link" data-back="${t.id}" aria-label="${T("Wieder aufnehmen: {a}", { a: esc(title(t.id)) })}">${T("Wieder aufnehmen")}</button></li>`).join("")}</ul></section>` : ""}
      ${extras.length ? `<section class="oout"><h2>${T("Weitere Kapitel aus Vorlagen")}</h2><p>${T("Mit Leitfragen je Abschnitt. Was Sie nicht brauchen, nehmen Sie danach wieder heraus.")}</p>
        <ul>${extras.map(t => `<li><span${T.doc}><b>${esc(names[t.id])}</b>${t.sections.length ? `<span class="meta">${t.sections.map(s => esc(names[s.id])).join(", ")}</span>` : ""}</span><button type="button" class="link" data-extra="${t.id}" aria-label="${T("Hinzufügen: {a}", { a: esc(names[t.id]) })}">${T("Hinzufügen")}</button></li>`).join("")}</ul></section>` : ""}`;
    const at = document.activeElement, held = box.contains(at) && at.id, typed = held === "outline-name" ? [at.value, at.selectionStart, at.selectionEnd] : null;
    if (next !== html || !box.firstChild) box.innerHTML = html = next;
    if (focus || held && document.activeElement !== at) $(focus || held)?.focus();
    if (typed && !focus && $(held) && $(held) !== at) { $(held).value = typed[0]; $(held).setSelectionRange(typed[1], typed[2]); }   // jemand tippt gerade
  }

  // Sofort zeigen, danach speichern. Mehrere Schritte hintereinander gehen der Reihe nach zum Server
  function set(next, told, focus, isUndo) {
    if (next === list) { say(T("Weiter geht es in diese Richtung nicht.")); return Promise.resolve(); }
    const before = list, id = Outline.current;
    undo = isUndo ? null : { list: before, book: id };
    const gone = before.filter(x => !next.some(y => y.id === x.id));
    out = [...out.filter(t => !next.some(x => x.id === t.id)), ...gone.map(x => ({ id: x.id, type: x.type, title: names[x.id], parent: "", own: /^a[0-9a-f]{16}$/.test(x.id), written: false, comments: 0 }))];
    list = next; busy++; draw(focus); say(T("Speichert …"));
    return line = line.then(async () => {
      try {
        const r = await Api.json("PUT", Store.url(`/books/${id}/outline`), { tree: Outline.tree(next).map(c => ({ ...c, title: names[c.id] || "", sections: c.sections.map(s => ({ ...s, title: names[s.id] || "" })) })), rev });
        rev = r.rev;
        if (busy === 1) { await Store.poll(); say(told); }
      } catch (e) { undo = null; await Store.poll(); say(e.text, true); }
      finally { busy--; if (!busy) { take(); draw(); } }
    });
  }
  const told = (id, l) => T("„{a}“ steht jetzt an Stelle {b}.", { a: title(id), b: numbers(l)[l.findIndex(x => x.id === id)] });
  const go = (id, next, focus) => set(next, told(id, next), focus);
  // Wie viele Links aus anderen Abschnitten dorthin zeigen
  const links = ids => { const b = books().find(b => b.id === Outline.current); return Links.topics(b).filter(t => !ids.includes(t.id)).flatMap(t => t.text.flatMap(p => Links.parse(p))).filter(p => p.to?.[0] === "#" && ids.includes(p.to.slice(1))).length; };
  async function create(level, after) {
    const id = "a" + Api.id(8), at = after ? Outline.block(list, after)[1] : list.length;
    names[id] = level === 1 ? "Neues Kapitel" : "Neuer Abschnitt"; chosen = id;
    const saved = set([...list.slice(0, at), { id, type: "concept", level }, ...list.slice(at)], T("Hinzugefügt. Geben Sie eine Überschrift ein."), "outline-name");
    $("outline-name")?.select(); $("outline-name")?.closest("li").scrollIntoView({ block: "nearest" });
    await saved;
  }

  box.addEventListener("click", e => {
    const back = e.target.closest("[data-back]")?.dataset.back, more = e.target.closest("[data-extra]")?.dataset.extra, what = e.target.closest("[data-act]")?.dataset.act, name = e.target.closest(".oname"), id = chosen;
    if (name) { const pick = name.closest("li").dataset.id; chosen = chosen === pick ? null : pick; return draw(name.id); }
    if (back) {
      const t = out.find(t => t.id === back), home = t.parent && list.some(x => x.id === t.parent && x.level === 1) ? Outline.block(list, t.parent)[1] : 0;
      chosen = back;
      return go(back, home ? [...list.slice(0, home), { id: back, type: t.type, level: 2 }, ...list.slice(home)] : [...list, { id: back, type: t.type, level: 1 }], `oname-${back}`);
    }
    if (more) {
      const t = extras.find(t => t.id === more), next = [...list, { id: t.id, type: t.type, level: 1 }, ...t.sections.map(s => ({ id: s.id, type: s.type, level: 2 }))];
      extras = extras.filter(x => x !== t); chosen = null;
      return go(more, next, `oname-${more}`);
    }
    if (what === "chapter") return create(1);
    if (what === "section") { const [from] = Outline.block(list, id); return create(2, list[from].id); }
    if (what === "undo") { const last = undo.list, seen = last.find((x, i) => list[i]?.id !== x.id) || last[0]; chosen = null; return set(last, T("Rückgängig gemacht."), `oname-${seen.id}`, true); }
    if (what === "up" || what === "down") return go(id, Outline.move(list, id, what === "up" ? -1 : 1), `oname-${id}`);
    if (what === "in" || what === "out") return go(id, Outline.shift(list, id, what === "in" ? 2 : 1), `oname-${id}`);
    if (what === "remove") {
      const [from, to] = Outline.block(list, id), gone = list.slice(from, to).map(x => x.id), n = links(gone), name = title(id);
      chosen = null;
      set([...list.slice(0, from), ...list.slice(to)], [T("„{a}“ ist nicht mehr im Buch.", { a: name }), n && T("Links dorthin, die jetzt defekt sind: {n}.", { n })].filter(Boolean).join(" "), `oname-${(list[from - 1] || list[to]).id}`);
    }
  });
  box.addEventListener("change", e => {
    const id = chosen;
    if (e.target.id === "outline-type") set(list.map(x => x.id === id ? { ...x, type: e.target.value } : x), T("Gespeichert."), "outline-type");
    if (e.target.id === "outline-name") {
      const name = e.target.value.trim();   // leer: wieder die Überschrift aus der Vorlage
      line = line.then(() => { Store.put("edits", id, { ...Store.data.edits[id], title: name, who: Team.who, at: new Date().toISOString() }); draw(); say(T("Gespeichert.")); });
    }
  });
  box.addEventListener("keydown", e => {
    if (e.key === "Enter" && e.target.id === "outline-name") { e.preventDefault(); const id = chosen; e.target.blur(); $(`oname-${id}`)?.focus(); }
    const id = e.target.closest?.(".grip")?.closest("li").dataset.id, next = id && { ArrowUp: () => Outline.move(list, id, -1), ArrowDown: () => Outline.move(list, id, 1), ArrowRight: () => Outline.shift(list, id, 2), ArrowLeft: () => Outline.shift(list, id, 1) }[e.key];
    if (next) { e.preventDefault(); go(id, next(), `grip-${id}`); }
  });

  // Ziehen am Griff. Dabei nach rechts wird ein Abschnitt daraus, nach links ein Kapitel
  box.addEventListener("pointerdown", e => {
    const grip = e.target.closest(".grip");
    if (!grip || e.button) return;
    const row = grip.closest("li"), id = row.dataset.id, ul = $("outline-list"), [from, to] = Outline.block(list, id), rest = [...ul.children].filter((_, i) => i < from || i >= to), mark = Object.assign(document.createElement("div"), { className: "omark" });
    let goal = null;
    const step = m => {
      if (!goal && Math.abs(m.clientY - e.clientY) + Math.abs(m.clientX - e.clientX) < 6) return;
      if (!goal) { ul.append(mark); ul.classList.add("dragging"); for (const x of [...ul.children].slice(from, to)) x.classList.add("lifted"); }
      const middle = x => { const r = x.firstElementChild.getBoundingClientRect(); return r.top + r.height / 2; };
      const at = rest.findIndex(x => m.clientY < middle(x)), aside = m.clientX - e.clientX;
      goal = { at: at < 0 ? rest.length : at, level: to - from > 1 || aside < -40 ? 1 : aside > 40 ? 2 : list[from].level };
      const top = Outline.place(list, id, goal.at, goal.level), i = top.findIndex(x => x.id === id), prev = ul.querySelector(`li[data-id="${top[i - 1]?.id}"]`), edge = ul.getBoundingClientRect();
      mark.style.top = `${(prev ? prev.getBoundingClientRect().bottom : edge.top) - edge.top}px`; mark.classList.toggle("deep", top[i].level === 2);
      if (m.clientY > innerHeight - 90) scrollBy(0, 12); else if (m.clientY < 90) scrollBy(0, -12);
    };
    const end = m => {
      removeEventListener("pointermove", step); removeEventListener("pointerup", end); removeEventListener("pointercancel", end); removeEventListener("keydown", stop, true);
      mark.remove(); ul.classList.remove("dragging"); for (const x of ul.children) x.classList.remove("lifted");
      if (goal && m?.type === "pointerup") { const next = Outline.place(list, id, goal.at, goal.level); if (JSON.stringify(next) !== JSON.stringify(list)) go(id, next, `grip-${id}`); }
    };
    const stop = k => { if (k.key === "Escape") { k.stopPropagation(); end(); } };
    addEventListener("pointermove", step); addEventListener("pointerup", end); addEventListener("pointercancel", end); addEventListener("keydown", stop, true);
  });

  Outline.show = () => { if (undo?.book !== Outline.current) undo = null; chosen = null; say(""); take(); draw(); };
  // Neues von anderen, solange hier niemand etwas eintippt oder zieht
  Outline.refresh = () => { if (busy || $("outline-list")?.classList.contains("dragging") || ["outline-name", "outline-type"].includes(document.activeElement?.id)) return; take(); draw(); };
}
