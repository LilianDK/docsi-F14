# docsi-F14

Software-Dokumentation als Bücher, mit On-Prem-LLM.

Links stehen die Bücher: eine vollständige Dokumentation und je Zielgruppe ein eigenes Buch. Geschrieben wird gemeinsam in der
Working Version, weitergegeben werden Releases.

```
Browser ──► app (FastAPI, :8770) ──► SQLite im Ordner data   Konten, Texte, Kommentare, Releases, Bilder
                     ├─────────────► On-Prem-LLM             Abschnitt entwerfen, Fragen zu einem Buch
                     └─────────────► Export                  PDF im Browser, Sphinx-Projekt (ZIP) für HTML und EPUB
```

## Start

```bash
docker login dhi.io          # einmalig, mit dem Docker-Hub-Konto (kostenlos)
cp .env.example .env        # optional: LLM_BASE_URL und LLM_MODEL vorbelegen
docker compose up -d --build
docker compose logs app     # zeigt beim ersten Start den Einrichtungscode
```

Dann http://localhost:8770/#einrichten-CODE öffnen und das erste Konto anlegen. Es verwaltet Projekte, Zielgruppen und Zugriff.

Das Image baut auf [Docker Hardened Images](https://docs.docker.com/dhi/) auf. Es enthält keine Shell und keine Paketverwaltung und läuft als
Benutzer `nonroot` (65532) mit schreibgeschütztem Dateisystem. Unter Linux muss der Ordner `data` diesem Benutzer gehören
(`sudo chown -R 65532:65532 data`), oder Sie setzen in der `.env` `APP_USER` auf Ihre eigene Kennung, zum Beispiel `1000:1000`.
`bash tools/image_pruefen.sh <Image>` prüft ein fertiges Image, im Ablauf auf GitHub geschieht das vor jedem Hochladen.

Beim ersten Start legt docsi die Projekte aus [`app/projekte`](app/projekte) an, jedes genau einmal. Vorhandene Projekte bleiben unverändert.
Die mitgelieferten Dokumentationen sind öffentliche Fassungen ohne Angaben zu Sicherheit und internem Betrieb.

Zum Ausprobieren auf dem eigenen Rechner geht es auch ohne Docker und ohne Anmeldung (Python ab 3.12):

```bash
cd app && pip install -r requirements.txt
LOCAL_ACCOUNT="Mein Name" DATA_DIR=../data uvicorn main:app --host 127.0.0.1 --port 8770
```

`LOCAL_ACCOUNT` schaltet die Anmeldung ab. Die App startet so nur auf 127.0.0.1 und antwortet nur über localhost.
`OPEN_ACCESS=true` schaltet sie auch im Netz ab. Dann darf jeder, der die Adresse erreicht, alles lesen, ändern und löschen.

Eine Beispiel-Dokumentation über die App selbst legt danach `python tools/beispiel.py http://localhost:8770` als eigenes Projekt an.

## Aussehen ändern

Farben, Schriften, Bilder, Name, Logo, Tiere und Dackel stehen in [`app/static/design`](app/static/design/ANLEITUNG.md).
Datei ändern, speichern, Seite neu laden. Mit Docker Compose ist kein neuer Build nötig.

## Bedienung

1. **Projekt anlegen**, auf Wunsch mit Code (ZIP oder `.py`-Dateien). Der Code wird nur gelesen, nie ausgeführt.
   Ein gelöschtes Projekt liegt 30 Tage im Papierkorb auf der Seite Projekte, danach ist es endgültig weg.
2. **Zielgruppen beschreiben**: für wen dokumentiert wird. Zu jeder Zielgruppe entsteht ein Buch.
3. **Zugriff vergeben**: je Konto und Buch nur Releases lesen, kommentieren oder bearbeiten.
4. **Initial befüllen**: Die KI schreibt die leeren Abschnitte eines Buchs einmal aus der vollständigen Dokumentation, als Entwurf mit Quellen.
   Ändert sich die vollständige Dokumentation später, stehen im Eingang Aufgaben für die anderen Bücher.
5. **Schreiben**: selbst oder mit einem Vorschlag der KI, mit Tabellen, Links und Kommentaren an Textstellen.
6. **Übersetzen**: Die KI überträgt ein Buch ins Englische. Ein Umschalter wechselt die Sprache an derselben Stelle.
7. **One-Pager und Produktblatt**: Zielgruppen können eine eigene, kurze Gliederung haben. Der Layout-Editor bestimmt, wie die Seiten im PDF aussehen.
7. **Release erstellen**: prüft zuerst das ganze Buch auf Doppeltes, Widersprüche, defekte Links und offene Punkte, zeigt dann den Vergleich mit dem letzten Release und friert das Buch mit Deckblatt und Liste der Änderungen ein. Weitergeben als PDF oder Sphinx-Projekt.

## Aufbau eines Buchs

Wer ein Buch bearbeiten darf, ändert seinen Aufbau auf der Seite **Aufbau** links im Buch: Kapitel und Abschnitte hinzufügen, umbenennen, verschieben und herausnehmen.
Mit der Maus am Griff ziehen, mit der Tastatur die Pfeiltasten auf dem Griff benutzen. Herausgenommenes behält Text und Kommentare und steht unten unter „Nicht im Buch“.
Weitere Kapitel aus Vorlagen wie „Konzepte“, „Produktangaben“ und „Softwarebestandteile (SBOM)“ lassen sich dort hinzufügen (`EXTRA_CHAPTERS`).
Die Vorlage aus `app/book_template.py` ist nur der Anfang, vorgeschrieben ist nichts.

## Softwarebestandteile (SBOM)

Im Kapitel „Softwarebestandteile (SBOM)“ liest **Datei einlesen** eine Stückliste ein: CycloneDX oder SPDX als JSON, als Ersatz `package-lock.json`, `composer.lock`, `uv.lock`,
`poetry.lock`, `Cargo.lock` oder `requirements.txt`. Lock-Dateien enthalten nicht alle Angaben, das steht dann über der Tabelle. Die Liste gilt für alle Bücher des Projekts mit diesem Kapitel.

## Website aus einem Release

Unter **Releases** lädt **Website** ein Release als ZIP. Nach dem Entpacken öffnet `index.html` das Buch im Browser, ohne Server und Internet. Das ZIP lässt sich auch auf einen
Webserver legen. Es entsteht im Browser (`app/static/js/website.js`), die Seiten gestaltet `app/static/website/`.

## Sprache der Oberfläche

Unter **Mehr** und auf der Anmeldeseite wechselt die Oberfläche zwischen Deutsch und Englisch, je Browser. Die Dokumentation selbst ändert sich dadurch nicht. Die englischen Texte stehen in
`app/static/js/en.js`.

## Begriffsmodell

Jedes Buch hat die Seite **Begriffsmodell** mit Begriffen, Arten und Beziehungen, als Tabelle und als Graph, auf Deutsch und Englisch. Pflegen darf es, wer die vollständige
Dokumentation bearbeitet. Eine JSON-Datei lässt sich dort einlesen, `tools/beispiel/begriffe.json` zeigt das Format. Eingelesenes ist ein Vorschlag, bis es jemand bestätigt.
In das Projekt „docsi-F14“ kommt das Beispiel mit `python tools/beispiel.py --begriffe`. Weitere Sprachen stehen in `app/languages.py`.

## Abgleich mit GitLab oder GitHub

Auf der Seite **Abgleich** (über die Seite Projekte) holt docsi den Stand eines Branches und legt dazu ein **Delta-Sheet** an: links die Änderung im Code,
daneben die Auswirkung auf die Dokumentation und ein Vorschlag. Was zu keinem Kapitel passt, steht auch da.

- **Verbinden**: Adresse, Branch und Zugriffsschlüssel eintragen, das dürfen nur Administratoren. GitLab: Projekt-Zugriffstoken mit der Rolle Reporter und dem Recht `read_api`.
  GitHub: Fine-grained Token nur für dieses Repository mit „Contents: Read“. Öffentliche Repositorys brauchen keinen.
- **Neuen Stand holen**: auf Klick. Ohne Verbindung geht es auch mit einem ZIP auf der Seite Projekte.
- **Was verglichen wird**: Einstellungen, Endpunkte, Ports, Abhängigkeiten, Datenbanktabellen, Schalter und Module, ohne KI. Sie lassen sich in Python am besten erkennen, in anderen
  Sprachen über gängige Schreibweisen. Andere Änderungen erklärt `LLM_MODEL` und sucht die betroffenen Stellen, dabei gehen die geänderten Zeilen an Ihren KI-Server.
- **Zähler**: „Dokumentiert“ gilt nur, wenn es wirklich im Text steht. Offenes bleibt offen, bis es drinsteht oder jemand es mit Begründung als nicht relevant vermerkt.
- **Archiv**: Ist nichts mehr offen, lässt sich das Blatt abschließen. Danach ist es unveränderlich. Export als PDF und Excel geht jederzeit.
- **Rechte**: Abgleichen darf, wer die vollständige Dokumentation bearbeitet. Delta-Sheets stehen nie in einem Release.
- **Sicherheit**: Der Code wird nur gelesen, nie ausgeführt. Dateien mit Zugangsdaten wie `.env` oder Schlüssel liest docsi nicht ein. Den Zugriffsschlüssel zeigt die App nie
  wieder an. Er steht mit dem zuletzt gelesenen Code in `data/docsi.db`, auch in jeder Sicherung. `REPO_HOSTS` begrenzt, von welchen Servern docsi holen darf.
- **Eigene Zertifizierungsstelle**: PEM-Datei in den Container einbinden und in `REPO_CA_FILE` angeben.

## Bestehende Dokumentation übernehmen

Auf der Seite **Abgleich** lässt sich eine Word-Datei (`.docx`), eine HTML-Seite oder ein ZIP mit HTML-Seiten und Bildern hochladen. Auch dazu entsteht ein Delta-Sheet, mit einer
Zeile je Abschnitt der Datei. docsi schlägt das passende Kapitel vor, bei gleichem Titel direkt, sonst mit `LLM_MODEL`. Einzeln oder gesammelt übernehmen Sie, was passt.

- **Wortlaut**: Text, Listen, Tabellen und Bilder bleiben, wie sie sind. Steht im Kapitel schon Text, kommt der neue dahinter.
- **Was fehlt**: Formeln werden einfacher Text, Fußnoten stehen am Ende des Abschnitts. Word-Kommentare, Kopf- und Fußzeilen, Word-Diagramme und Bilder im Format EMF, WMF oder GIF kommen
  nicht mit. Das Blatt nennt, was in Ihrer Datei betroffen ist.
- **Sicherheit**: Die Datei wird nur gelesen. Makros und Skripte laufen nicht, Bilder aus dem Internet lädt docsi nicht nach.

## Ergebnisse aus Besprechungen (bloodhound)

[bloodhound](https://github.com/LilianDK/bloodhound-f14) findet Entscheidungen, Anforderungen und Risiken in Protokollen und schickt ausgewählte an den **Eingang**.
docsi sucht dazu die betroffenen Stellen in allen Büchern, auch in Tabellen und Code, und ordnet sie ein: widerspricht, steht schon da, betrifft, neu.
Ändern, verweisen oder ablehnen entscheidet immer eine Person.

- **Verbinden**: Eingang (über die Seite Projekte), Schlüssel erstellen, in bloodhound als `DOCSI_API_KEY` eintragen, dazu `DOCSI_URL`. Der Schlüssel darf nur einliefern.
- **Rechte**: Den Eingang sieht, wer die vollständige Dokumentation bearbeitet, und nur Stellen aus Büchern, die das Konto lesen darf.
- **Releases**: Verweise auf Besprechungen gibt es nur in der Working Version, nie in Release, PDF, Export, Vergleich oder Chat. `app/tests/test_inbox.py` prüft das.
- **KI**: Das Embedding-Modell und der Vergleich der Wörter wählen wenige Stellen aus, `LLM_MODEL` beurteilt sie, je Buch ein Aufruf. Ohne KI zeigt
  der Eingang Stellen mit gleichen Wörtern und behauptet keinen Widerspruch.
- **Trefferqualität messen**: `python tools/treffer.py`, mit den eingestellten Modellen `python tools/treffer.py --ki`.

## Grenzen

- Die Referenz der Klassen und Funktionen gibt es nur für Python.
- Die KI sieht README, Signaturen und die erste Zeile der Docstrings, nicht den Quelltext. Ab `LLM_MAX_CHARS` Zeichen wird
  gekürzt, die App weist darauf hin.
- Die App läuft mit genau einem Prozess. Für die Sicherung die App kurz anhalten und den Ordner `data` kopieren.
- Über das Netz nur mit HTTPS davor betreiben, sonst gehen Passwörter im Klartext hinüber.

## LLM anschließen

Jeder Server mit OpenAI-kompatibler Schnittstelle, z. B. Ollama, LM Studio oder vLLM. Eingestellt wird über die `.env`
(`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_VERIFY_TLS`), im Cluster über die Helm-Werte `llm.*`.

Ollama als Container mitstarten:

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull gemma4
docker compose exec ollama ollama pull bge-m3     # Schreibhilfe
```

Ollama kürzt lange Anfragen von sich aus ohne Fehlermeldung. Deshalb gibt es unter Projekte › KI › „KI und Suche einstellen“ die
Token-Grenze (Vorschlag 16.384). docsi schickt sie über `/api/chat` mit jeder Anfrage mit und lehnt zu Langes sichtbar ab. Bei Servern
ohne diese Schnittstelle, z. B. vLLM, dort die Grenze des Servers eintragen, docsi teilt Texte danach auf. Ohne Angabe gilt bei Ollama
die Grenze des geladenen Modells, sonst `LLM_MAX_CHARS`.

Die Schreibhilfe meldet beim Bearbeiten doppelte Absätze und schlägt Links vor, immer nur innerhalb eines Buchs. Mit einem kleinen
Embedding-Modell (`LLM_EMBED_MODEL`, Standard `bge-m3`) findet sie dieselbe Aussage auch in anderen Worten, ohne vergleicht sie nur
Wörter. Läuft Ollama direkt auf dem Rechner, genügt `ollama pull bge-m3`. Was gerade gilt, steht auf der Seite Projekte unter KI.
„KI fragen“ an einem Hinweis nutzt das große Modell (`LLM_MODEL`): Es beurteilt den Treffer und schlägt eine Lösung vor.
Die Schwelle misst die App je Modell an den Beispielen in `app/similar_examples.json`.
Die Prüfung vor dem Release sucht mit denselben Mitteln im ganzen Buch. Über 1.500 Absätze vergleicht sie nur noch Wörter und sagt das auch.

**Buch fragen** sucht in großen Büchern die passenden Stellen (`app/rag.py`): nach Wörtern, nach Bedeutung (`LLM_EMBED_MODEL`) und über
das Begriffsmodell. Dort erkennt es Begriffe der Frage, auch Synonyme, und folgt ihren Beziehungen. Es zählt nur, was bestätigt ist und was
das Buch zeigen darf. Alles lässt sich unter Projekte › KI › „KI und Suche einstellen“ ändern und dort mit einem Testfeld prüfen, mit und ohne
Begriffsmodell nebeneinander. Bücher bis 8.000 Zeichen liest die KI ganz.

Neue Begriffe, die in der Dokumentation öfter vorkommen, schlägt docsi im Eingang vor (`app/new_terms.py`).

Ein Reranker ist ein eigenes kleines Modell, das die Treffer neu ordnet. Er braucht einen Server mit `/v1/rerank`, den Ollama nicht anbietet.
Zum Beispiel llama.cpp: `llama-server -m bge-reranker-v2-m3.gguf --reranking --port 8012`, dann `LLM_RERANK_BASE_URL=http://localhost:8012/v1`.
Mit vLLM geht es genauso. Ohne Server entfällt der Schritt, oder das Antwortmodell übernimmt ihn (langsamer).
`python tools/fragen.py --ki` misst an 26 Beispielfragen, wie oft die richtige Stelle gefunden wird.

Dazu achtet die Schreibhilfe auf klare Sprache, frei nach dem Tipp „80 % des Wegs zu ASD-STE100“: kurze Sätze, eine Anweisung je Satz, aktiv, ein Wort
für eine Sache. Gezählt wird ohne KI (`app/style.py`), „Umformulieren“ nutzt das große Modell. Entwürfe der KI folgen denselben Regeln
(`STYLE` in `app/llm/prompts.py`). Welche Wörter gelten, steht je Projekt auf der Seite Wortliste. Eine Prüfung nach der Norm ist das nicht.

Tracing mit Langfuse ist aus, bis `LANGFUSE_PUBLIC_KEY` und `LANGFUSE_SECRET_KEY` gesetzt sind. Es erfasst jeden Aufruf an die KI mit Dauer,
Tokens und Fehlern. Texte gehen nur mit `LANGFUSE_LOG_CONTENT=true` dorthin.

## Entwicklung

```bash
pip install -r app/requirements-dev.txt
(cd app && python -m pytest -q)
(cd app && DATA_DIR=../data uvicorn main:app --port 8770 --reload)
```

Ohne Modell testen: `uvicorn tools.mock_llm:app --port 11999`, dazu `LLM_BASE_URL=http://localhost:11999/v1` und `LLM_MODEL=mock`.

- **Kapitel und Abschnitte**: `app/book_template.py` ist die Vorlage für neue Bücher und für alle, deren Aufbau niemand geändert hat.
- **Version**: `app/VERSION` hochzählen und `app/RELEASE_NOTES.md` ergänzen.
- **Diagramme**: ein Codeblock ```` ```mermaid ```` im Text, gezeichnet im Browser (`static/js/diagrams.js`, `static/vendor/mermaid.min.js`). Titel und Beschreibung stehen in
  `accTitle` und `accDescr`. Beispiele setzt `python tools/beispiel.py --diagramme` in das Projekt „docsi-F14“ ein.
- **SBOM**: nach jeder neuen Version, jedem neuen Paket und jeder neuen Datei in `static/vendor` `python3.12 tools/sbom.py` ausführen und
  `app/sbom.cdx.json` und `app/constraints.txt` mit committen. Ein Test meldet, wenn sie veraltet ist.

## Betrieb im Cluster

`docker-hub.yml` baut bei jedem Push auf `main` das Image, lädt es auf Docker Hub und schreibt den Tag in
`charts/docsif14/values-prod.yaml`. Argo CD übernimmt den Rest ([`argocd/application.yaml`](argocd/application.yaml)).
Einrichtung, Langfuse, Sicherung und Zurückspielen: [`docs/cluster.md`](docs/cluster.md).

## Lizenz

MIT, siehe [LICENSE](LICENSE).
