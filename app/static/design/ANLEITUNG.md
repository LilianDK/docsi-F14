# Aussehen von docsi-F14 ändern

Alles liegt in diesem Ordner. Datei ändern, speichern, Seite im Browser neu laden (F5). Mit Docker Compose geht das ohne neuen Build, weil der Ordner eingebunden ist.
Im Cluster gehört der Ordner zum Image: ändern, committen, neu ausrollen.

| Was | Wo |
| --- | --- |
| Farben, hell und dunkel | `theme.css`, Teil 3 |
| Schriftgrößen | `theme.css`, Teil 2 |
| Rundung aller Ecken | `theme.css`, Teil 4 (`--radius`) |
| Textbreite, breit und schmal | `theme.css`, Teil 4 (`--column`, `--column-narrow`) |
| Größe und Farbe des Dackels | `theme.css`, Teil 4 (`--dackel`, `--dackel-ink`) |
| Farbe und Breite der Leiste | `theme.css`, Teil 3 (`--glass`) und Teil 4 (`--sidebar`) |
| Bild beim Öffnen | `bilder/einstieg.jpg` ersetzen |
| Symbol im Browser-Tab | `bilder/symbol.svg` ersetzen, dazu `bilder/symbol.png` (64 × 64) für ältere Browser |
| Muster am unteren Rand | `bilder/hintergrund.jpg` und `bilder/hintergrund-dunkel.jpg` ersetzen |
| Wie hoch das Muster reicht | `theme.css`, Teil 4 (`--pattern-height`), `0px` schaltet es aus |
| Fläche hinter dem Text | `theme.css`, Teil 3 (`--page`) |
| Schrift für Überschriften und Lesetext | `schriften/lesen.woff2` ersetzen |
| Schrift für Menüs und Knöpfe | `schriften/bedienung.woff2` ersetzen |
| Name, Untertitel, Logo | `marke.js` |
| Bildlaufleisten | `theme.css`, Teil 3 (`--scroll`) |
| Tiere und Form des Dackels | `zeichnungen.js` |
| Buch-Symbol | Form: `zeichnungen.js` (`BUCH`), Farben: `theme.css`, Teil 3 (`--book-…`) |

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
One-Pager und Produktblatt setzen auch die beiden eigenen Schriften. Dafür liegen sie zusätzlich als `pdf-lesen.ttf`, `pdf-lesen-fett.ttf`, `pdf-bedienung.ttf` und `pdf-bedienung-fett.ttf` daneben, denn ein PDF kann `.woff2` nicht einbetten. Beim Tausch einer Schrift beide Fassungen ersetzen.
