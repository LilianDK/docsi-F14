/* Woher die Hinweise der Schreibhilfe kommen. Verglichen wird auf dem Server (app/similar.py), er prüft auch die Rechte. */
const HintSource = {
  ask: (topic, text) => Api.json("POST", Store.url(`/topics/${topic}/hints`), { text }),
  hide: (topic, key) => Api.send("PUT", Store.url(`/topics/${topic}/hidden-hints/${key}`)),
  showAll: topic => Api.send("DELETE", Store.url(`/topics/${topic}/hidden-hints`))
};
