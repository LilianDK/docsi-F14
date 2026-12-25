/* Alle Aufrufe an den Server. Fehler kommen als { status, text, current }: status 0 = Server nicht erreichbar,
   401 = abgemeldet, 409 = jemand anderes war schneller, current ist dann der Stand auf dem Server. */
const Api = {
  async send(method, path, body, more = {}) {
    const form = body instanceof FormData;
    let r;
    try {
      r = await fetch("api/" + path, { method, cache: "no-store", ...more, headers: { "X-Docsi": "1", ...(body && !form && { "Content-Type": "application/json" }), ...more.headers }, body: body && (form ? body : JSON.stringify(body)) });
    } catch (e) { throw { status: 0, stopped: e?.name === "AbortError", text: T("Der Server antwortet nicht.") }; }
    if (r.ok || r.status === 304) return r;
    const d = await r.json().catch(() => ({}));
    const text = Array.isArray(d.detail) ? T("Eine Eingabe ist ungültig oder zu lang.") : T.said(d.detail) || T("Fehler {a}.", { a: r.status });
    if (r.status === 401 && path !== "login") Session.lost();
    throw { status: r.status, text, current: d.current };
  },
  json: async (...a) => (await Api.send(...a)).json(),
  form(fields) { const f = new FormData(); for (const [k, v] of fields) f.append(k, v); return f; },
  // Datei vom Server speichern
  async save(path) {
    const r = await Api.send("GET", path), name = /filename="(.+)"/.exec(r.headers.get("Content-Disposition"))?.[1] || "docsi.zip";
    Api.keep(await r.blob(), name);
  },
  keep(blob, name) {
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  },
  // Zufällige Kennung. Nicht crypto.randomUUID(), das gibt es nur über https oder localhost
  id: bytes => [...crypto.getRandomValues(new Uint8Array(bytes))].map(b => b.toString(16).padStart(2, "0")).join("")
};
