/* Eigene Wahl von Hell oder Dunkel, noch bevor die Seite erscheint */
try { const mode = localStorage.getItem("docsi-website-mode"); if (mode) document.documentElement.dataset.mode = mode; } catch {}
