# Release Notes

<!-- Aufbau: "## Abschnitt", "### Unterabschnitt", Stichpunkte mit "- ", sonst Absatz. Neue Versionen oben eintragen.
     Der Text erscheint in der App beim Klick auf das Info-Symbol neben der Versionsnummer. -->

## Zusammenfassung

docsi-F14 erfasst Python-Projekte vollständig und führt die Dokumentation als Bücher: eine vollständige Dokumentation und ein Buch je Zielgruppe. Beim Schreiben hilft ein KI-Modell auf der internen Infrastruktur, eine Anbindung an eine Public Cloud besteht nicht.

## Versionen

### 0.29.0

- Deutsch und Englisch sind jetzt gleichwertig: Wer auf der Seite „Übersetzen“ einen englischen Absatz ändert, ändert mit „Speichern, auch auf Deutsch“ auch das Original. Die KI überträgt die Änderung und ersetzt den deutschen Absatz. „Nur das Englische speichern“ lässt das Deutsche, wie es ist.
- Kommentare stehen in der Sprache der Oberfläche da. Das Original lässt sich darunter aufklappen.
- Zu jeder Übersetzung steht dabei, woher sie kommt: Ausgangstext, Richtung, Zeit, Modell, Fassung der Anweisung und Person.
- Korrektur: Ein Kapitel mit einem Kommentar zu einer markierten Textstelle ließ sich nicht öffnen („Die App konnte nicht starten“).

### 0.28.0

- Das Fenster „Was ist neu in docsi“ zeigt die Versionshinweise jetzt auch auf Englisch, wenn die Oberfläche auf Englisch steht.
- README und Anleitungen im Repository sind jetzt auf Englisch.

### 0.27.7

- **Dokumentation von KIMS-F14 auf dem Stand der Version 0.25.0.** Neu sind die Abschnitte „Auf Deutsch und Englisch arbeiten“ und „Folie und Zweiseiter“, die Bilder zeigen die neue Gestaltung. Wo es das Projekt KIMS-F14 schon gibt, bleibt es unverändert.

### 0.27.6

- **Dokumentation von KIMS-F14 ist dabei**, als vollständige Dokumentation und als Buch für Endnutzer, Stand Version 0.19.0. docsi legt sie beim nächsten Start mit Release 1 an. Gibt es ein Projekt mit dem Namen schon, bleibt es unverändert.

### 0.27.5

- An der Bedienung ändert sich nichts. Im Quellcode steht jetzt an jedem Datenfeld, was es bedeutet. Der Datenkatalog von KIMS-F14 liest das dort aus.

### 0.27.4

- Oben auf jeder Seite steht jetzt der Hinweis, dass docsi-F14 ein Prototyp ist und gerade nutzerzentrierte Tests laufen.

### 0.27.3

- Mitgelieferte Dokumentation von quackflow-F14: Sie nennt jetzt Version 1.16.2 mit den aktualisierten Paketen. Bereits angelegte Projekte bleiben unverändert. Wer die neue Fassung möchte, liest sie auf der Seite „Projekte“ als Projektdatei ein.

### 0.27.2

- **Sicherheit**: Die Pakete für Webserver und Datei-Uploads sind aktualisiert (FastAPI, Starlette, uvicorn, python-multipart). Damit sind 14 bekannte Schwachstellen behoben. An der Bedienung ändert sich nichts.

### 0.27.1

- Mitgelieferte Dokumentationen ergänzt: Versionen der Pakete in allen sieben, dazu die Ansicht „Alle Profile“ in firefly-ARC und das Bild „Datenpflege“ in hornet-ARC. Bereits angelegte Projekte bleiben unverändert. Wer die ergänzte Fassung möchte, liest sie auf der Seite „Projekte“ als Projektdatei ein.

### 0.27.0

- **Sieben Dokumentationen sind dabei**: bloodhound-F14, emunutes-F14, firefly-ARC, hornet-ARC, leaper-ARC, probe-ARC und quackflow-F14. docsi legt sie beim ersten Start mit Release 1 an. Es sind öffentliche Fassungen ohne Angaben zu Sicherheit und internem Betrieb. Gibt es ein Projekt mit dem Namen schon, bleibt es unverändert.
- **Gehärtetes Docker-Image**: Grundlage sind Docker Hardened Images, wie bei bloodhound-F14. Das Image enthält keine Shell und kein apt und läuft nicht mehr als root. Vor jedem Hochladen startet und prüft GitHub das Image.
- Mit Docker Compose läuft die App jetzt als Benutzer 65532 mit schreibgeschütztem Dateisystem. Unter Linux muss der Ordner `data` diesem Benutzer gehören, siehe README.

### 0.26.0

- **Projekt als Datei**: Administratoren sichern ein Projekt auf der Seite „Projekte“ als ZIP und lesen es in einer anderen docsi ein, zum Beispiel vom eigenen Rechner in den Cluster. Beim Einlesen entsteht immer ein neues Projekt, vorhandene bleiben unverändert.
- Die Datei enthält Texte als Markdown, Tabellen, Bilder, Deckblätter, Aufbau, Layout und Wortliste. Kommentare, Konten, Rechte, Releases, Übersetzungen, Begriffsmodell und eingelesener Code sind nicht dabei.
- **Mitgelieferte Projekte**: Was im Image unter `projekte/` liegt, legt docsi beim Start einmal an, mit Release 1 zum Herunterladen. Gibt es den Namen schon, passiert nichts. Spätere Updates ändern die Projekte nicht, und gelöschte kommen nicht zurück.

### 0.25.0

- **Zielgruppe „Interessenten“**: eine Vorlage auf der Seite „Zielgruppen“. Je Zielgruppe wählen Sie die Gliederung: Dokumentation nach der Norm, One-Pager mit einer Seite oder Produktblatt mit bis zu vier Seiten. Beim Wechsel bleiben alle Texte gespeichert.
- „Initial befüllen“, Aufgaben und Übersetzen gelten auch dafür. Die KI schreibt hier werbend und klar. Sie hat die Anweisung, Zahlen, Kundenstimmen und Zertifikate nur aus der Quelle zu nehmen und Fehlendes mit „Offen:“ zu kennzeichnen.
- **Layout-Editor**: Bausteine auf einem Raster hinzufügen, verschieben, vergrößern und ausblenden, mit Maus oder Tastatur. Es gibt Titel, Kernaussage, Text, Vorteile, Bild, Zahlen, Zitat, Eckdaten, Kontakt, Logo und QR-Code.
- Einstellbar sind Format, Ränder, Spalten, Abstände, Farben, Schriften, Größen, Kopf- und Fußzeile, Hintergrund und Logo. Drei Vorlagen sind dabei, eigene lassen sich für alle Projekte speichern.
- Die Vorschau zeigt dieselben Seiten wie das PDF. Passt der Inhalt nicht auf die vorgesehenen Seiten, steht das rot dabei, abgeschnitten wird nichts. Hinweise gibt es auch bei schwachem Kontrast und fehlenden Bildbeschreibungen.
- Ein Release hält das Layout mit fest.
- Die Bildbeschreibungen stehen im Release und auf der Website, aber noch nicht im PDF.
- Behoben: Der Download als Website brach ab, wenn das Buch ein Diagramm oder Bild enthielt.

### 0.24.0

- **Bücher übersetzen**: Die KI überträgt ein Buch Absatz für Absatz ins Englische, auch Überschriften, Tabellen, Beschriftungen und das Deckblatt. Code, Befehle und Linkziele bleiben gleich.
- Ein Umschalter im Buch und im Release wechselt zwischen Deutsch und Englisch und bleibt an derselben Stelle.
- Geschrieben wird weiter auf Deutsch. Ändert sich ein Absatz, übersetzt die KI nur diesen neu, und der Eingang nennt ihn. Was Sie von Hand verbessert haben, bleibt gespeichert und dient als Vorlage.
- Auf der Seite „Übersetzen“ steht jede Übersetzung neben dem Original. Fehlt darin eine Zahl, ein Code, ein Link oder eine Verneinung, sagt docsi das. Bis jemand eine Übersetzung bestätigt, gilt sie als maschinell.
- Ein Release enthält alle Sprachen, mit der Angabe, wie viel übersetzt und geprüft ist. PDF, Website und Sphinx-Projekt gibt es in jeder davon.
- Texte in Diagrammen und Bildern werden nicht übersetzt, ebenso wenig Kommentare.

### 0.23.0

- **Initial befüllen**: Die KI schreibt die leeren Abschnitte eines Buchs einmal aus der vollständigen Dokumentation, passend zur Zielgruppe. Sie wählen vorher aus, was sie schreiben soll. Vorhandener Text bleibt immer.
- Was die KI schreibt, ist als Entwurf gekennzeichnet und nennt seine Quellen, bis es jemand als geprüft markiert.
- **Aufgaben**: Ändert sich die vollständige Dokumentation, entstehen im Eingang Aufgaben für die anderen Bücher, einige Minuten nach der letzten Änderung. Sie übernehmen die Änderung, passen sie an oder begründen, warum sie das Buch nicht betrifft.
- Nur Format, Satzzeichen und Tippfehler lösen keine Aufgabe aus. Nehmen Sie eine Änderung zurück, verschwindet die Aufgabe wieder.
- Die Prüfung vor dem Release nennt ungeprüfte Entwürfe und offene Aufgaben. In ein Release kommen sie nie.

### 0.22.1

- Mit `OPEN_ACCESS=true` läuft die App auch im Netz ohne Anmeldung und ohne Einrichtungscode. Wer die Adresse erreicht, darf dann alles. Voreingestellt bleibt die Anmeldung an.

### 0.22.0

- Vor jedem Release prüft docsi das ganze Buch: ähnliche und doppelte Absätze, defekte Links, uneinheitliche Begriffe, „Offen:“-Stellen, offene Kommentare und Delta-Sheets, fehlende Produktangaben und ein abgelaufenes Supportdatum.
- Ähnliche Absätze beurteilt auf Klick die KI: doppelt, Widerspruch oder nur verwandt. Bei Doppeltem schlägt sie eine Fassung vor. Bei einem Widerspruch entscheiden Sie, welche Fassung bleibt.
- Jeden Punkt lösen Sie direkt auf der Seite oder lassen ihn mit Begründung so. Die Begründung steht am Release, sichtbar für alle, die auch die Working Version lesen dürfen.
- Leere Abschnitte, unklare Sätze und nicht erklärte Abkürzungen sind nur Hinweise. Danach folgt wie bisher der Vergleich mit dem letzten Release.

### 0.21.0

- Neues Kapitel „Softwarebestandteile (SBOM)“ aus Vorlagen, hinzuzufügen auf der Seite „Aufbau“. Beim Bearbeiten lesen Sie dort eine Datei ein: CycloneDX oder SPDX als JSON, als Ersatz Lock-Dateien.
- docsi stellt die Bestandteile als Tabelle mit Name, Version, Lizenz, Hersteller und Einbindung ins Buch. Was die Datei nicht sagt, steht als „unbekannt“ da. Ins Internet geht dafür nichts.
- Ein Release hält Tabelle und Datei fest. Der Vergleich zeigt neue, entfernte und geänderte Bestandteile. Die Liste steht auch in PDF, Website und Sphinx-Projekt, und „Buch fragen“ findet sie.
- Tabellen mit mehr als 40 Zeilen haben jetzt eine Suche und scrollen in sich.

### 0.20.0

- Der Dackel besteht jetzt aus feinen Punkten in einer Farbe. Beim Laufen lösen sich Rute und Rücken in Punkte auf, beim Liegen sammeln sie sich wieder.
- Form, Farbe und Größe stehen im Ordner `static/design`. „Dackel: Sitz!“ hält ihn wie bisher an, und wer im System weniger Bewegung eingestellt hat, sieht ihn liegen.

### 0.19.0

- Auf der Seite „Aufbau“ lassen sich weitere Kapitel aus Vorlagen hinzufügen, in jedem Buch einzeln.
- „Konzepte“ enthält Sicherheits-, Berechtigungs-, Datenschutz-, Lösch-, Backup-, Notfall- und Protokollierungskonzept, jeweils mit Leitfragen und einer passenden Tabelle zum Einfügen.
- „Produktangaben“ enthält Angaben für Produkte, die Sie an andere weitergeben. Die Themen orientieren sich an Anhang II der Verordnung (EU) 2024/2847. Eine rechtliche Prüfung ersetzt das nicht.
- Die KI erfindet auch hier keine Fristen oder Zuständigen. Was fehlt, soll sie mit „Offen:“ kennzeichnen.

### 0.18.0

- Der Aufbau eines Buchs lässt sich ändern, auf der Seite „Aufbau“ links im Buch: Kapitel und Abschnitte hinzufügen, umbenennen, verschieben und herausnehmen, mit Maus oder Tastatur.
- Abschnitte lassen sich zu Kapiteln machen und umgekehrt. Die Art, zum Beispiel Anleitung oder Erklärung, ist wählbar. Der letzte Schritt lässt sich rückgängig machen.
- Herausgenommenes behält Text und Kommentare und lässt sich wieder aufnehmen. In ein Release kommt es nicht. docsi zeigt an, wie viele Links dadurch ins Leere führen.
- Der Vergleich vor einem Release nennt verschobene, neue und entfallene Abschnitte und eine geänderte Art.

### 0.17.0

- Ein Release lässt sich als Website herunterladen, in der Liste der Releases und im Release selbst. Entpacken und `index.html` öffnen genügt, ohne Server und Internet.
- Die Website enthält Deckblatt, Änderungen, alle Kapitel, Bilder, Verzeichnisse, Suche und einen hellen und dunklen Modus. Kommentare und Namen von Bearbeitenden sind nicht enthalten.
- In PDF und Website steht bei geänderten Diagrammen jetzt die Abbildung mit Titel statt ihres Quelltexts.
- Neue Begriffe: Offene Vorschläge beurteilt die KI auch dann neu, wenn eine andere Form desselben Worts schon ausgesiebt war. „Version“ und „Versionen“ gelten jetzt als ein Wort.

### 0.16.0

- Die Oberfläche gibt es jetzt auch auf Englisch. Umschalten lässt sie sich unter „Mehr“ und auf der Anmeldeseite, je Browser. Bücher, PDF und Export bleiben in ihrer Sprache.
- Vorleseprogramme sprechen den Text der Dokumentation auch bei englischer Oberfläche deutsch.
- Bei neuen Begriffen fasst docsi Einzahl und Mehrzahl zusammen, auch mit Umlaut wie bei „Stand“ und „Stände“.
- Die KI bekommt für die Erklärung eines neuen Begriffs mehrere Textstellen. Abgeschriebene Sätze zählen nicht mehr als Erklärung. Offene Vorschläge beurteilt sie einmal neu.

### 0.15.1

- Die Token-Grenze der KI lässt sich in docsi einstellen, unter Projekte bei KI auf der Seite „KI und Suche einstellen“. Bei Ollama schickt docsi den Wert mit jeder Anfrage mit, am KI-Server ändert sich nichts.
- Eine Prüfung zeigt, ob der Wert auf dem Rechner funktioniert, wie lange die Antwort dauert und ob das Modell in den Grafikspeicher passt.
- docsi teilt Texte nach dieser Grenze auf. Was trotzdem nicht passt, wird gemeldet statt still gekürzt.
- Beim KI-Entwurf steht der Hinweis auf gekürztes Material jetzt auch, wenn nur die vollständige Dokumentation zu lang war.
- Bei anderen KI-Servern, zum Beispiel vLLM, dient der Wert als bekannte Grenze.

### 0.15.0

- Kommen in der Dokumentation neue Begriffe öfter vor, fragt docsi im Eingang nach: aufnehmen, einem vorhandenen Begriff zuordnen oder ignorieren. Ignorierte kommen nicht wieder.
- Die KI siebt Alltagswörter aus und schlägt eine Erklärung vor. Ohne KI erscheinen nur auffällige Wörter wie „Delta-Sheet“ oder „LLM_MODEL“.
- Ein Release enthält jetzt das Begriffsmodell seines Buchs, mit Erklärungen und Beziehungen, auch im PDF und im Sphinx-Projekt. Es steht nur darin, was bestätigt und nicht nur geplant ist.
- Der Vergleich nennt Begriffe, die neu sind, sich geändert haben oder entfallen sind.
- „Release fragen“ nutzt das Begriffsmodell, das mit dem Release eingefroren wurde.

### 0.14.1

- Die Seite „Releases“ ist jetzt eine einfache Liste über alle Projekte, die ein Konto lesen darf: Release, Projekt, Buch, Datum und Downloads, das neueste oben.
- Die Liste lässt sich nach Projekt und Buch filtern. PDF und Sphinx-Projekt gibt es direkt aus der Zeile.
- Der Name einer PDF-Datei beginnt mit dem Projekt.
- Notiz und Änderungen eines Release stehen im Release selbst.
- „Buch fragen“ liest nur noch Bücher bis 8.000 Zeichen ganz. Mehr passt oft nicht in das Kontextfenster kleiner Modelle.

### 0.14.0

- „Buch fragen“ sucht in großen Büchern jetzt nach Wörtern, nach Bedeutung und über das Begriffsmodell. Es erkennt Synonyme und folgt den bestätigten Beziehungen.
- Neue Seite „Suche einstellen“ für Administratoren, unter Projekte bei KI. Dort lassen sich alle Bestandteile ändern: Länge der Stellen, Modelle, Beziehungen, Reranker und wie viel an die KI geht.
- Ein Testfeld zeigt zu einer Frage jeden Schritt mit seinen Treffern, mit und ohne Begriffsmodell nebeneinander.
- Ein Reranker lässt sich anbinden (`LLM_RERANK_BASE_URL`). Ohne eigenen Server kann das Antwortmodell diese Aufgabe übernehmen.
- „Buch fragen“ lässt sich auf Kapitel eingrenzen und liest auf Wunsch auch die Kommentare oder nur sie. Kommentare gibt es nur in der Working Version.
- Unter der Antwort steht, aus welchen Abschnitten die gelesenen Stellen stammen.

### 0.13.0

- Bestehende Dokumentation lässt sich aus Word, HTML oder einem ZIP mit HTML-Seiten und Bildern hochladen. Daraus entsteht ein Delta-Sheet mit einer Zeile je Abschnitt.
- docsi schlägt je Abschnitt das passende Kapitel vor. Übernehmen lässt sich einzeln, geändert oder gesammelt. Wortlaut, Tabellen und Bilder bleiben, wie sie sind.
- Was sich nicht übernehmen ließ, nennt das Blatt unter „Hinweise zur Datei“.
- Die Seite „Code-Abgleich“ heißt jetzt „Abgleich“.

### 0.12.0

- Ein Projekt lässt sich mit einem Repository verbinden: GitLab, auch auf dem eigenen Server, oder GitHub. „Neuen Stand holen“ liest den Branch ein, ausgeführt wird nichts.
- Zu jedem Stand entsteht ein Delta-Sheet: Änderung im Code, Auswirkung auf die Dokumentation und ein Vorschlag, der sich auf Klick übernehmen lässt. Auch was zu keinem Kapitel passt, steht da.
- Ein Zähler zeigt, wie viele Änderungen dokumentiert, offen oder nicht relevant sind. Dokumentiert heißt: Es steht wirklich im Text.
- Delta-Sheets bleiben archiviert. Ein abgeschlossenes Blatt ist unveränderlich und hält fest, wer was entschieden hat. Export als PDF und Excel.
- Ein als ZIP eingelesener Stand ergibt ebenfalls ein Delta-Sheet. Einzelne Python-Dateien nicht, weil sie kein ganzer Stand sind.

### 0.11.0

- Jedes Buch hat die Seite „Begriffsmodell“: Begriffe, ihre Arten und Beziehungen, als Tabelle oder als Graph.
- Begriffe gelten im ganzen Projekt und haben je Sprache einen Namen, Synonyme und eine Erklärung. Angelegt sind Deutsch und Englisch.
- Ein Buch zeigt nur die Begriffe, die darin vorkommen. Es kann Begriffe ausblenden oder anders erklären.
- Arten, Beziehungsarten, Begriffe und Beziehungen lassen sich ändern oder aus einer Datei einlesen. Eingelesenes ist ein Vorschlag, bis es jemand bestätigt.
- Bestätigte Begriffe nutzen auch die Schreibhilfe, die KI und das Abkürzungsverzeichnis.
- Das Begriffsmodell gehört zur Working Version und steht noch nicht in Releases.

### 0.10.1

- Projekte löschen: Zur Bestätigung tippen Sie den Projektnamen ein. Das Projekt liegt danach 30 Tage im Papierkorb und lässt sich mit allen Texten, Kommentaren und Releases zurückholen.
- Aus dem Papierkorb lässt sich ein Projekt auch sofort endgültig löschen. Beides dürfen nur Administratoren.
- Hinter der Kommentarleiste liegt eine durchscheinende Fläche, damit sie sich vom Text abhebt. Auch eingeklappt ist der Griff dafür jetzt zu sehen.
- Eingang: Ein Änderungsvorschlag der KI lässt keine Zeilen mehr weg.

### 0.10.0

- Tabellen sind jetzt im ganzen Buch nummeriert, genau wie Abbildungen. Eine neue Tabelle bekommt sofort eine Beschriftung aus der Überschrift des Abschnitts, die sich ändern lässt.
- Jedes Buch hat die Seite „Verzeichnisse“ mit allen Abbildungen, Tabellen und Abkürzungen. Sie steht auch im Release, im PDF mit Seitenzahlen und im Export nach Sphinx.
- Abkürzungen pflegen Sie in der Wortliste: Kurzform, ausgeschriebenes Wort und eine Erklärung. Die Wortliste nennt auch Abkürzungen aus dem Text, die noch keinen Eintrag haben.
- Beim Lesen ist eine Abkürzung an der ersten Stelle in jedem Abschnitt gepunktet unterstrichen. Zeigen, Antippen oder die Tabulatortaste blendet die Erklärung ein, Escape blendet sie aus.
- Ein Release hält die Abkürzungen fest, wie sie damals galten.
- Eingang: Eine unlesbare Antwort der KI zu einem Buch verwirft nicht mehr die Ergebnisse der anderen Bücher.

### 0.9.1

- Die KI antwortet schneller und bricht nicht mehr mitten im Text ab. Sie denkt vor der Antwort nicht mehr lange nach. Wie viel sie nachdenkt, legt `LLM_REASONING_EFFORT` fest.

### 0.9.0

- Bilder im Text: beim Bearbeiten „Bild hinzufügen“ wählen, ein Bild in den Text ziehen oder mit Strg+V einfügen. Möglich sind PNG, JPG, WebP und SVG. Fotos verlieren dabei Aufnahmeort und andere versteckte Angaben.
- Selbst zeichnen mit draw.io, direkt in docsi. Es läuft vollständig auf dem eigenen Server und in einem abgeschotteten Rahmen, nichts geht ins Internet. Fertige Zeichnungen lassen sich jederzeit weiter ändern.
- Bilder und Diagramme sind schon beim Schreiben zu sehen, werden gemeinsam nummeriert und lassen sich nach oben und unten verschieben. Ein Doppelklick öffnet sie. Sie sind im Release, im PDF und im Export nach Sphinx enthalten.
- SVG-Dateien werden beim Hochladen gesäubert: ohne Skripte und ohne Verweise nach außen.
- draw.io selbst ist auf Maus und Bildschirm ausgelegt. Wer mit Tastatur oder Vorleseprogramm arbeitet, nimmt „Diagramm hinzufügen“ mit Mermaid als Text.

### 0.8.0

- Text lässt sich formatieren: fett, kursiv, unterstrichen, durchgestrichen, fünf Textfarben und fünf Hintergründe, dazu Zwischenüberschriften, Listen, Codeblöcke und Kästen für Hinweis, Tipp und Achtung. Text markieren, dann erscheint eine kleine Leiste.
- Beim Schreiben sieht der Text schon aus wie der fertige. Mit der Tastatur: Strg+B, Strg+I und Strg+U, die Leiste öffnet Alt+F10. Aus Word und Webseiten eingefügter Text behält Fett, Listen und Links, fremde Schriften und Farben fallen weg.
- Die Formatierung erscheint auch im Release, im PDF und im Export nach Sphinx. Beim Vergleich zweier Releases zählen die Wörter. Hat sich nur die Formatierung geändert, steht das dort.
- Die Farben stehen in `theme.css` bei `--ink-…` und `--wash-…`, in Hell und Dunkel gut lesbar.

### 0.7.9

- Diagramme mit Mermaid: Beim Bearbeiten „Diagramm hinzufügen“ wählen, eine Vorlage anpassen und sofort das Bild sehen. Es gibt Prozesse, Bausteine, Abläufe, Datenmodelle, Zustände und C4.
- Jedes Diagramm bekommt von selbst eine Nummer, dazu Titel und eine Beschreibung für Vorleseprogramme. Es passt sich an Hell und Dunkel an, lässt sich vergrößern und ist im Release und im PDF enthalten.
- Gezeichnet wird nur im Browser, nichts geht an einen fremden Dienst. Der Farbsatz steht in `theme.css` bei `--figure-…`.

### 0.7.8

- Unten im Menü steht die Version von docsi. Ein Klick darauf zeigt, was neu ist, und woraus docsi besteht: alle Bestandteile mit Version und Lizenz, dazu die SBOM zum Herunterladen. Nach einem Update erscheint dort ein Punkt.
- Neue Seite „Eingang“: bloodhound kann Ergebnisse aus Besprechungen schicken. docsi sucht die betroffenen Stellen und zeigt Widersprüche, Sie entscheiden. Verweise auf Besprechungen gibt es nur in der Working Version, nie in einem Release.

### 0.7.7

- Codeblöcke haben oben rechts ein Symbol zum Kopieren, in Texten, Releases und Antworten von „Buch fragen“. Sie heben sich deutlicher vom Hintergrund ab.
- SBOM im Format CycloneDX (erzeugt von `tools/sbom.py`) mit allen Python-Paketen, Bibliotheken und Schriften. Ein Test meldet, wenn sie veraltet ist. Das Container-Image bekommt genau diese Versionen (`constraints.txt`).
- Langfuse erfasst jetzt auch die Vektoren der Schreibhilfe und Fehler. Texte gehen nur noch mit, wenn `LANGFUSE_LOG_CONTENT=true` gesetzt ist.
- Chart für den Cluster: tägliche Sicherung in eigenen Speicher, mehr Arbeitsspeicher, Zugang zu privaten Images. Der Betrieb ohne Anmeldung ist dort fest ausgeschaltet.

### 0.7.6

- Der Text nutzt den Platz neben dem Menü. Wer kurze Zeilen lieber mag, wählt unter „Mehr“ „Text schmaler“.
- Aufgeräumt: Schreibhilfe und Stile sind auf kleinere Dateien verteilt. Ein Release enthält nur noch ausdrücklich aufgezählte Felder. Die Bedienung ist unverändert.

### 0.7.5

- „Endnutzer“ und „Auditor“ gibt es von Anfang an als Zielgruppen, mit fertiger Beschreibung für die KI. Bestehende Installationen bekommen „Endnutzer“ einmalig dazu. Beide lassen sich umbenennen, anpassen und entfernen.
- `tools/beispiel.py` legt ein Projekt „docsi-F14“ mit einer Beispiel-Dokumentation über die App selbst an.

### 0.7.4

- Kleinere Schrift und engere Abstände. Größen stehen in `theme.css` und folgen der Schriftgröße im Browser.
- Der Text steht in der Mitte des freien Platzes. Die Kommentare rechts erscheinen nur, wenn es offene gibt. Tabellen und Code dürfen breiter sein als der Text.
- Erledigte Kommentare sind im Text nicht mehr gelb. Beim Kommentieren rastet die Markierung auf ganze Wörter ein.
- Die Kommentarspalte lässt sich ganz einklappen und bleibt dann zu, auch beim Schreiben. Am Rand steht nur noch die Zahl der offenen Kommentare.
- Der Dackel ist halb so groß (`--dackel` in `theme.css`) und legt sich nicht mehr auf Text oder Knöpfe.

### 0.7.3

- Auf dem eigenen Rechner läuft die App auf Wunsch ohne Anmeldung (`LOCAL_ACCOUNT`), nur über localhost. Oben rechts lässt sich dann zwischen den Konten wechseln.
- Ein Buch als Symbol im Browser-Tab, austauschbar im Ordner `design`.
- Das aktive Kapitel in der Leiste ist ohne Strich am Rand markiert.

### 0.7.2
- Ein zu langer Abschnitt geht nicht mehr verloren: Der Text bleibt stehen, und die App sagt, wie lang er höchstens sein darf
- Der Code ist aufgeräumt und in kleinere Dateien geteilt. An der Bedienung ändert sich nichts

### 0.7.1
- Ruhigere Oberfläche: Der Text steht auf einer hellen, einfarbigen Fläche bis an den Fensterrand. Das Muster liegt nur noch unten und läuft nach oben aus
- Eine Kopfzeile statt zwei. Release erstellen, Konto, Hell und Dunkel und der Dackel stehen unter „Mehr“. Zu sehen ist nur das eigene Tier, ein Klick darauf zeigt die anderen
- DITA-Typ und letzte Änderung stehen beim Bearbeiten oder beim Zeigen auf die Überschrift. Die Kommentarspalte ist zu, solange nichts offen ist, die Suche darin öffnet die Lupe
- Die linke Leiste lässt sich einklappen, auch mit Strg+B
- Der Menüpunkt „User“ heißt jetzt „Zielgruppen“, die Bücher dazu „Dokumentation für …“. Fertige Releases behalten ihren Titel

### 0.7.0
- Klare Sprache beim Schreiben, nach dem Tipp „80 % des Wegs zu ASD-STE100“ von Andrej Karpathy: kurze Sätze, eine Anweisung je Satz, aktiv, Listen statt langer Absätze. In Anleitungen gelten 20 Wörter je Satz als Richtwert, sonst 25
- Die Schreibhilfe zeigt sofort, was davon abweicht, höchstens drei Hinweise je Abschnitt. „Umformulieren“ holt einen Vorschlag der KI, mit Vorher und Nachher. Fehlen danach Zahlen, Code, Links oder Warnungen, steht das dabei
- Entwürfe der KI folgen denselben Regeln
- Neue Seite „Wortliste“: welches Wort im Projekt gilt und welche dafür nicht

### 0.6.2
- Die linke Leiste schließt oben, links und unten bündig mit dem Fenster ab, ohne Rand und ohne Lücke
- Bücher haben ein schlichtes, einfarbiges Symbol. Form und Farben stehen im Ordner `design`
- Das Glas-Aussehen aus 0.6.0 ist wieder entfernt, die Flächen sind schlicht wie zuvor

### 0.5.0
- Schreibhilfe, „KI fragen“: Das große Modell sagt, ob ein Absatz wirklich doppelt ist, nur verwandt oder ob sich zwei Stellen widersprechen. Bei Doppeltem schlägt es eine kürzere Fassung mit Link vor, mit Vorher und Nachher

### 0.4.0
- Schreibhilfe beim Bearbeiten: Steht ein Absatz fast genauso schon woanders im Buch, erscheint ein Strich daneben und rechts der Hinweis. Vergleichen, durch Link ersetzen oder ausblenden
- Vorschläge für Links, wenn ein Begriff in einem anderen Abschnitt erklärt wird
- Neue Einstellung `LLM_EMBED_MODEL` (Standard `bge-m3`). Ohne das Modell vergleicht die Schreibhilfe nur Wörter

### 0.3.0
- Vor dem Release prüfen: Vergleich mit dem letzten Release, Entferntes rot, Neues grün, untereinander oder nebeneinander, Tabellen Zelle für Zelle
- Geprüfte Abschnitte abhaken. Eingefroren wird nur der Stand, der im Vergleich zu sehen war
- Änderungen in fertigen Releases sehen genauso aus

### 0.2.0
- Neue Oberfläche: Bücher mit nummerierten Kapiteln links, Einstiegsbild, heller und dunkler Modus, Dackel
- Anmeldung mit Konten. Rechte gelten je Projekt und Buch: nur Releases, kommentieren oder bearbeiten
- Unter „User“ Zielgruppen anlegen und beschreiben. Zu jeder gehört ein eigenes Buch, die Beschreibung geht in den Prompt ein
- Gemeinsam in der Working Version schreiben und Textstellen kommentieren
- Releases: eingefrorene Stände mit Deckblatt und Liste der Änderungen, als PDF oder Sphinx-Projekt
- Tabellen mit verbundenen Zellen, Farben und Spaltenbreiten, Einfügen aus Excel, LaTeX einlesen und ausgeben
- Chat je Buch, der nur dieses Buch kennt
- Kommentarspalte einklappbar, Suche über alle Kommentare eines Buchs mit Filter offen und erledigt
- Farben, Schriften, Bilder, Name und Logo an einer Stelle: app/static/design
- Gemustertes, leicht graues Türkisblau als Hintergrund, hell und dunkel, Dateien in design/bilder
- Alle Ecken höchstens 3 Pixel rund, einstellbar mit --radius in theme.css
- Projekte aus 0.1.0 werden nicht übernommen, der Code lässt sich neu einlesen

### 0.1.0
- Python-Projekt als ZIP oder einzelne Dateien hochladen, der Code wird nur gelesen und nie ausgeführt
- Vollständige Referenz und Übersicht, wo Beschreibungen fehlen
- Seiten für Anwender, Admin und Entwickler von der KI schreiben lassen und von Hand ändern
- Export als Sphinx-Projekt, nur mit den ausgewählten Zielgruppen
