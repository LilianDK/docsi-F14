/* Woher die Hinweise der Schreibhilfe kommen. Verglichen wird auf dem Server (app/similar.py), er prüft auch die Rechte. */
const HintSource = {
  ask: (topic, text) => Api.json("POST", Store.url(`/topics/${topic}/hints`), { text }),
  // Das große Modell beurteilt einen Hinweis: { verdict, reason, text, lost }
  check: (topic, text, h) => Api.json("POST", Store.url(`/topics/${topic}/hints/check`), { text, own: h.own, key: h.key }),
  // Einen Absatz klarer schreiben lassen: { text, lost }
  rephrase: (topic, h) => Api.json("POST", Store.url(`/topics/${topic}/rephrase`), { own: h.own }),
  hide: (topic, key) => Api.send("PUT", Store.url(`/topics/${topic}/hidden-hints/${key}`)),
  showAll: topic => Api.send("DELETE", Store.url(`/topics/${topic}/hidden-hints`))
};
