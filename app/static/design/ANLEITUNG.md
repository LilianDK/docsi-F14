# Aussehen von docsi-F14 ändern

Alles liegt in diesem Ordner. Datei ändern, speichern, Seite im Browser neu laden (F5). Mit Docker Compose geht das ohne neuen Build, weil der Ordner eingebunden ist.
Im Cluster gehört der Ordner zum Image: ändern, committen, neu ausrollen.

| Was | Wo |
| --- | --- |
| Farben, hell und dunkel | `theme.css`, Teil 3 |
| Schriftgrößen | `theme.css`, Teil 2 |
| Rundung aller Ecken | `theme.css`, Teil 4 (`--radius`) |
| Glas, Breite der Leiste | `theme.css`, Teil 3 (`--glass`, `--veil`) und Teil 4 |
| Farbglas: Farbtöne, Rand, Lichtreflex, Glassteine | `theme.css`, Teil 5, die letzte Zahl ist die Stärke |
| Bild beim Öffnen | `bilder/einstieg.jpg` ersetzen |
| Muster hinter der App | `bilder/hintergrund.jpg` und `bilder/hintergrund-dunkel.jpg` ersetzen |
| Wie stark das Muster unter dem Text zu sehen ist | `theme.css`, Teil 3 (`--veil` für die Seite, `--sheet` für die weiße Fläche hinter dem Lesetext), kleinere Zahl = mehr Muster |
| Schrift für Überschriften und Lesetext | `schriften/lesen.woff2` ersetzen |
| Schrift für Menüs und Knöpfe | `schriften/bedienung.woff2` ersetzen |
| Name, Untertitel, Logo | `marke.js` |
| Bildlaufleisten | `theme.css`, Teil 3 (`--scroll`) |
| Pixel-Tiere und Dackel | `zeichnungen.js` |

## Name und Logo

In `marke.js` den Namen ändern. Für ein Logo die Datei nach `bilder/` legen und den Dateinamen bei `logo` eintragen, am besten `.svg` oder `.png` mit durchsichtigem Hintergrund. Für den dunklen Modus geht mit `logoDunkel` ein zweites. Die Höhe in der Leiste steht in `theme.css` bei `--logo-height`.

## Farben

`--primary: light-dark(#316a81, #9bd0db);` heißt: links der Wert für hell, rechts der für dunkel.
Wichtigste Werte: `--primary` (Links), `--action` (gefüllter Knopf), `--surface` (Seite), `--heading` und `--text` (Schrift), `--glass` (Leiste links).
Bei `rgb(255 255 255 / .56)` ist die letzte Zahl die Deckkraft: kleiner ist durchsichtiger.

## Bilder

Neues Bild unter demselben Namen ablegen. Soll es anders heißen oder ein anderes Format haben:
`hintergrund.jpg` in `theme.css`, Teil 1, ändern, `einstieg.jpg` in `index.html`.
Bei einem hellen oder dunklen neuen Einstiegsbild auch `--intro-text` anpassen, damit der Name lesbar bleibt.

## Schriften

Als `.woff2` ablegen. Ohne eigene Datei geht auch eine installierte Schrift: in `theme.css`, Teil 2, zum Beispiel `--serif: Georgia, serif;`.
Vorher prüfen, ob die Lizenz der Schrift das Einbinden erlaubt.
Das PDF nutzt eine eigene feste Schrift, seine Farben heißen `--pdf-…`.
