## kern-architecture
Dieses Kapitel beschreibt, wie docsi-F14 aufgebaut ist. Es ist nach ISO/IEC/IEEE 42010:2022 gegliedert.

Wer die App nur betreiben will, beginnt mit der [Installation](#kern-installation).

## kern-arch-ueberblick
docsi-F14 ist eine Web-App für Software-Dokumentation. Sie führt die Dokumentation eines Projekts als Bücher: eine vollständige Dokumentation und ein Buch je Zielgruppe.

Geschrieben wird in der Working Version. Weitergegeben werden Releases, das sind eingefrorene Stände.

**Zum System gehören**

- die Oberfläche im Browser
- der Server mit den Regeln, Rechten und der Datenbank
- die Anbindung an ein Sprachmodell im eigenen Netz

**Nicht zum System gehören**

- das Sprachmodell selbst und sein Server
- die Verschlüsselung der Verbindung (HTTPS), dafür sorgt ein vorgeschalteter Dienst
- der Quellcode der dokumentierten Projekte, die App liest ihn nur ein

> Geplant und noch nicht enthalten: Anmeldung über Keycloak, eine Ontologie für die Suche und Verweise auf Entscheidungen aus bloodhound.

## kern-stakeholder
[Tabelle 1]

Tabelle: Wer ein Interesse an docsi-F14 hat | 22,38,40
| Stakeholder | Anliegen | Antwort steht in |
| Endnutzer | Schreiben, kommentieren und nachlesen, ohne die Technik zu kennen | Eigenes Buch für Endnutzer |
| Auditor | Nachvollziehen, wer was wann geändert hat und wer worauf zugreift | Eigenes Buch für Auditor |
| Betrieb | Installieren, sichern, aktualisieren, Störungen beheben | Installation, Operations & Maintenance |
| Entwicklung | Aufbau verstehen und die App erweitern | Architecture & Interfaces, Datenmodell |
| Informationssicherheit | Wissen, wohin Daten fließen | Schnittstellen, Logging |

## kern-viewpoints
Jede Sicht beantwortet bestimmte Fragen.

[Tabelle 1]

Tabelle: Sichten und ihre Fragen | 30,40,30
| Sicht | Beantwortet | Darstellung |
| [Komponentenarchitektur](#kern-komponenten) | Woraus besteht das System? | Tabelle der Bausteine |
| [Schnittstellen](#kern-schnittstellen) | Wer spricht mit wem, und worüber? | Tabelle je Verbindung |
| [Abhängigkeiten](#kern-abhaengigkeiten) | Was muss vorhanden sein? | Tabelle mit Versionen |
| [Datenmodell](#kern-datenmodell) | Welche Daten werden gespeichert? | Entitäten, Felder, Mapping Sheets |

## kern-komponenten
Die App ist ein einzelner Prozess. Er liefert die Oberfläche aus und beantwortet alle Anfragen.

```
Browser ──► docsi-F14 (FastAPI) ──► SQLite im Datenordner
                   └──────────────► Sprachmodell im eigenen Netz
```

[Tabelle 1]

Tabelle: Bausteine des Servers | 26,74
| Baustein | Aufgabe |
| `book_template.py` | Vorlage: Kapitel und Abschnitte, mit denen ein Buch beginnt |
| `outline.py` | Eigener Aufbau eines Buchs, hält Herausgenommenes fest |
| `books.py` | Bücher, Rechte, Working Version und Releases |
| `auth.py` | Konten, Passwörter und Sitzungen |
| `concepts.py` | Begriffsmodell: Begriffe, Arten und Beziehungen je Sprache |
| `inventory.py` | Liest Python-Code ein, ohne ihn auszuführen |
| `code_facts.py` | Findet Einstellungen, Endpunkte und mehr im Code und vergleicht zwei Stände |
| `sbom.py` | Liest Softwarebestandteile aus CycloneDX, SPDX oder Lock-Dateien |
| `sheets.py` | Delta-Sheets: Änderung im Code, Auswirkung, Vorschlag, Archiv |
| `documents.py` | Liest bestehende Dokumentation aus Word und HTML |
| `repos.py` | Holt den Stand eines Branches von GitLab oder GitHub |
| `changes.py` | Vergleicht zwei Fassungen eines Buchs |
| `similar.py`, `style.py` | Schreibhilfe: Doppeltes, passende Links, klare Sprache |
| `new_terms.py` | Schlägt neue Begriffe aus der Dokumentation im Eingang vor |
| `rag.py` | Sucht für „Buch fragen“ nach Wörtern, Bedeutung und Begriffsmodell |
| `tables.py`, `links.py` | Regeln für Tabellen und Links |
| `sphinx_export.py` | Gibt ein Buch als Sphinx-Projekt aus |
| `llm/` | Prompts und Anbindung an das Sprachmodell |

Die Oberfläche besteht aus HTML, CSS und JavaScript ohne Build-Schritt. Farben, Schriften und Bilder stehen gesammelt im Ordner `static/design`, die englischen Texte in `static/js/en.js`.

## kern-schnittstellen
[Tabelle 1]

Tabelle: Verbindungen von docsi-F14 | 22,20,34,24
| Von | Nach | Zweck | Protokoll |
| Browser | App | Oberfläche und alle Aktionen | HTTP mit JSON, Port 8770 |
| App | Datenbank | Lesen und speichern | SQLite-Datei `docsi.db` |
| App | Sprachmodell | Entwürfe, Fragen, Schreibhilfe | HTTP, OpenAI-kompatibel |
| App | GitLab oder GitHub (nur wenn verbunden) | Stand des Codes holen, auf Klick | HTTPS |
| App | Langfuse (nur wenn eingerichtet) | Aufzeichnung der KI-Aufrufe | HTTP |

Die App baut keine Verbindung zu einer Public Cloud auf, solange die eingestellten Adressen im eigenen Netz liegen.

Schreibende Aufrufe nimmt der Server nur mit dem Header `X-Docsi: 1` an. Eine fremde Webseite kann diesen Header nicht setzen.

[Tabelle 2]

Tabelle: Die wichtigsten Endpunkte | 46,54
| Endpunkt | Zweck |
| `GET /api/projects/{id}` | Stand eines Projekts, nur mit den Büchern, die das Konto sehen darf |
| `PUT /api/projects/{id}/topics/{abschnitt}` | Text und Tabellen eines Abschnitts speichern |
| `POST /api/projects/{id}/comments` | Kommentar anlegen |
| `POST /api/projects/{id}/books/{buch}/chat` | Frage zu einem Buch |
| `GET /api/projects/{id}/books/{buch}/concepts` | Begriffsmodell, wie das Buch es zeigt |
| `POST /api/projects/{id}/repo/fetch` | Neuen Stand des Codes holen, ergibt ein Delta-Sheet |
| `GET /api/projects/{id}/sheets/{blatt}` | Ein Delta-Sheet |
| `GET /api/projects/{id}/books/{buch}/changes` | Vergleich mit dem letzten Release |
| `POST /api/projects/{id}/books/{buch}/releases` | Release einfrieren |
| `GET /api/projects/{id}/books/{buch}/export` | Buch als Sphinx-Projekt |

## kern-abhaengigkeiten
[Tabelle 1]

Tabelle: Was docsi-F14 voraussetzt | 30,20,50
| Bestandteil | Version | Wofür |
| Python | ab 3.12 | Laufzeit des Servers |
| fastapi | 0.115.6 | Endpunkte und Prüfung der Eingaben |
| uvicorn | 0.34.0 | Webserver |
| python-multipart | 0.0.20 | Hochladen von Code und Bildern |
| httpx | 0.28.1 | Aufrufe an das Sprachmodell |
| langfuse | 5.3.0 | Aufzeichnung der KI-Aufrufe, nur wenn eingerichtet |

Die Datenbank SQLite bringt Python mit. Ein Sprachmodell ist empfohlen, aber nicht nötig: Schreiben, Kommentieren und Releases gehen auch ohne.

## kern-korrespondenzen
Jeder Baustein kommt in mehreren Sichten vor. Diese Tabelle verbindet sie.

[Tabelle 1]

Tabelle: Wo ein Baustein in den Sichten vorkommt | 25,25,25,25
| Baustein | Schnittstelle | Daten | Einstellung |
| `books.py` | Projekte, Releases | `topics`, `releases`, `access` | `DATA_DIR` |
| `auth.py` | Anmeldung | `accounts`, `sessions` | `LOCAL_ACCOUNT` |
| `similar.py` | Schreibhilfe | `vectors`, `hidden_hints` | `LLM_EMBED_MODEL` |
| `llm/` | Sprachmodell | keine | `LLM_BASE_URL`, `LLM_MODEL` |

Offene Widersprüche zwischen den Sichten sind keine bekannt.

## kern-entscheidungen
[Tabelle 1]

Tabelle: Architekturentscheidungen | 26,42,32
| Entscheidung | Begründung | Verworfen |
| Ein Buch je Zielgruppe | Das Buch ist zugleich die Grenze für Rechte, Suche und Fragen an die KI | Ein Buch mit umschaltbarer Ansicht |
| Releases sind unveränderlich | Weitergegebene Stände müssen nachvollziehbar bleiben, deshalb lehnt die Datenbank Änderungen ab | Nachträgliche Korrektur im Release |
| SQLite und ein Prozess | Einfach zu betreiben und zu sichern | Eigener Datenbankserver |
| Sprachmodell im eigenen Netz | Die Texte verlassen das Haus nicht | KI-Dienst in der Public Cloud |
| Oberfläche ohne Build-Schritt | Aussehen lässt sich ohne Werkzeuge ändern | Framework mit Paketbau |

## kern-datenmodell
Alle Daten liegen in einer SQLite-Datei. Dieses Kapitel beschreibt die Objekte, ihre Felder und den Austausch mit anderen Systemen.

## kern-entitaeten
[Tabelle 1]

Tabelle: Datenobjekte | 20,46,34
| Entität | Bedeutung | Gehört zu |
| Projekt | Ein dokumentiertes System mit eingelesenem Code | steht für sich |
| Zielgruppe | Für wen ein Buch geschrieben ist | gilt für alle Projekte |
| Abschnitt | Text, Tabellen und Überschrift eines Kapitels oder Abschnitts | Projekt |
| Aufbau | Reihenfolge der Kapitel und Abschnitte, wenn sie von der Vorlage abweicht | Projekt und Buch |
| Kommentar | Anmerkung zu einem Abschnitt oder einer Textstelle, auch als Antwort | Projekt und Abschnitt |
| Release | Eingefrorener Stand eines Buchs mit seinen Änderungen | Projekt und Buch |
| Konto | Person mit Name, Tier und Passwort-Hash | steht für sich |
| Zugriff | Recht eines Kontos an einem Buch | Projekt, Konto und Buch |

Wird ein Projekt gelöscht, löscht die Datenbank auch seine Texte, Kommentare, Releases und Rechte.

## kern-datenfelder
Die Tabellen zeigen die wichtigsten Felder. Zeiten stehen in UTC.

[Tabelle 1]

Tabelle: Abschnitt (topics) | 20,18,16,46
| Feld | Datentyp | Schlüssel | Bedeutung |
| `project` | TEXT | ja | Projekt |
| `id` | TEXT | ja | Feste Kennung des Abschnitts, zum Beispiel `kern-backup` |
| `title` | TEXT | nein | Eigene Überschrift, leer heißt Standard |
| `text` | TEXT | nein | Inhalt |
| `tables` | TEXT (JSON) | nein | Tabellen des Abschnitts |
| `who` | TEXT | nein | Konto der letzten Änderung |
| `at` | TEXT | nein | Zeitpunkt der letzten Änderung |
| `rev` | INTEGER | nein | Zähler, verhindert gegenseitiges Überschreiben |

[Tabelle 2]

Tabelle: Release (releases) | 20,18,16,46
| Feld | Datentyp | Schlüssel | Bedeutung |
| `id` | TEXT | ja | Kennung des Release |
| `book` | TEXT | nein | Buch |
| `n` | INTEGER | nein | Laufende Nummer je Buch |
| `at` | TEXT | nein | Zeitpunkt des Einfrierens |
| `who` | TEXT | nein | Wer eingefroren hat |
| `content` | TEXT (JSON) | nein | Vollständiger Inhalt |
| `changes` | TEXT (JSON) | nein | Änderungen zum vorherigen Release |

## kern-datenschnittstellen
[Tabelle 1]

Tabelle: Datenschnittstellen | 24,20,20,36
| Schnittstelle | Quelle | Ziel | Format und Häufigkeit |
| Code einlesen | ZIP oder `.py`-Dateien | Projekt | Hochladen, beim Anlegen oder bei neuem Stand |
| Code abgleichen | GitLab oder GitHub | Delta-Sheet | ZIP-Archiv eines Branches, auf Klick |
| Dokument übernehmen | Word oder HTML | Delta-Sheet | Hochladen, auf Klick |
| Sphinx-Export | Buch | ZIP-Datei | Markdown für Sphinx, auf Klick |
| Frage an das Sprachmodell | Buch | Sprachmodell | JSON, bei jeder Frage |

Wie die Felder beim Einlesen gefüllt werden, zeigt das [Mapping Sheet](#kern-mapping).

## kern-mapping
[Tabelle 1]

Tabelle: Schnittstelle Code einlesen, Quelle Python-Datei, Ziel Projekt | 16,16,12,28,10,18 | quer
| Quellfeld | Zielfeld | Zieltyp | Transformationsregel | Pflichtfeld | Bemerkung |
| `Dateipfad` | `name` | Text | Pfad ohne Endung, Schrägstrich wird Punkt | ja | |
| `Dateipfad` | `path` | Text | Unverändert | ja | |
| `Docstring` | `doc` | Text | Unverändert, sonst leer | nein | Fremder Inhalt, wird nie ausgeführt |
| `class`, `def` | `kind` | Text | Klasse, Methode oder Funktion | ja | |
| `class`, `def` | `signature` | Text | Kopfzeile ohne Rumpf | ja | Der Rumpf wird nicht gespeichert |
| `Zeilennummer` | `line` | Zahl | Erste Zeile der Definition | ja | |
| `README` | `readme` | Text | Oberste gefundene README, gekürzt | nein | Hilft der KI beim Entwurf |

## kern-installation
**Voraussetzungen**

- Python ab Version 3.12 oder Docker mit Compose
- ein freier Port, Standard ist 8770
- für die KI ein Server mit OpenAI-kompatibler Schnittstelle, zum Beispiel Ollama

**Mit Docker Compose**

1. Kopieren Sie `.env.example` nach `.env`.
2. Tragen Sie in `.env` die Adresse und den Namen Ihres Sprachmodells ein.
3. Starten Sie die App.
4. Lesen Sie im Protokoll den Einrichtungscode ab.
5. Öffnen Sie die App im Browser und legen Sie das erste Konto an.

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs app
```

**Zum Ausprobieren ohne Docker und ohne Anmeldung**

```bash
cd app
pip install -r requirements.txt
LOCAL_ACCOUNT="Mein Name" DATA_DIR=../data uvicorn main:app --host 127.0.0.1 --port 8770
```

Achtung: Ohne Anmeldung darf jede Person am Rechner alles ändern. Die App antwortet in dieser Betriebsart deshalb nur über localhost.

**Prüfen**

Öffnen Sie `/healthz`. Die App antwortet mit `{"status": "ok"}`. Alle Einstellungen stehen unter [Configuration](#kern-configuration).

## kern-configuration
Eingestellt wird über Umgebungsvariablen. Bei Docker Compose stehen sie in der Datei `.env`, im Cluster in den Helm-Werten.

[Tabelle 1]

Tabelle: Einstellungen | 28,24,48
| Einstellung | Standard | Bedeutung |
| `APP_PORT` | 8770 | Port auf dem Rechner, nur Docker Compose |
| `DATA_DIR` | `./data` | Ordner der Datenbank |
| `MAX_UPLOAD_MB` | 50 | Größter Upload in MB |
| `LLM_BASE_URL` | `http://localhost:11434/v1` | Adresse des Sprachmodells |
| `LLM_MODEL` | gemma4 | Name des Sprachmodells |
| `LLM_TEMPERATURE` | 0.2 | Streuung der Antworten |
| `LLM_TIMEOUT` | 300 | Wartezeit in Sekunden |
| `LLM_REASONING_EFFORT` | none | Wie lange das Modell vor der Antwort nachdenkt. Leer: der KI-Server entscheidet |
| `LLM_MAX_CHARS` | 60000 | So viele Zeichen gehen höchstens an die KI, solange keine Token-Grenze bekannt ist |
| `LLM_VERIFY_TLS` | true | Zertifikat des KI-Servers prüfen |
| `LLM_EMBED_MODEL` | bge-m3 | Kleines Modell für Schreibhilfe und Suche, leer heißt nur Wörter vergleichen |
| `LLM_RERANK_BASE_URL` | leer | Server des Rerankers für „Buch fragen“, leer heißt ohne diesen Schritt |
| `LLM_RERANK_MODEL` | bge-reranker-v2-m3 | Name des Rerankers |
| `REPO_HOSTS` | leer | Freigegebene Git-Server, leer heißt jeder, den ein Administrator einträgt |
| `REPO_VERIFY_TLS` | true | Zertifikat des Git-Servers prüfen |
| `REPO_CA_FILE` | leer | Zertifikat der eigenen Zertifizierungsstelle für den Git-Server |
| `LOCAL_ACCOUNT` | leer | Betrieb ohne Anmeldung, nur auf dem eigenen Rechner |
| `OPEN_ACCESS` | `false` | Betrieb ohne Anmeldung auch im Netz. Wer die Adresse erreicht, darf alles |

Zugangsdaten gehören nicht in das Repository. Im Cluster stehen sie in einem Secret.

[Tabelle 2]

Tabelle: Ports | 20,40,40
| Port | Dienst | Bemerkung |
| 8770 | docsi-F14 | Auf dem Rechner |
| 8000 | docsi-F14 | Im Container |
| 11434 | Ollama | Standard von Ollama |

## kern-administration
Diese Aufgaben kann nur ein Administrator-Konto ausführen.

**Projekt anlegen**

1. Öffnen Sie links oben die Seite „Projekte“.
2. Geben Sie unter „Neues Projekt“ einen Namen ein.
3. Wählen Sie auf Wunsch den Code als ZIP oder als Python-Dateien.
4. Klicken Sie auf „Projekt anlegen“.

**Mit GitLab verbinden**

1. Erstellen Sie in GitLab ein Projekt-Zugriffstoken mit der Rolle Reporter und dem Recht `read_api`.
2. Öffnen Sie auf der Seite „Projekte“ den Punkt „Abgleich mit Code und Dokumenten“.
3. Tragen Sie Adresse, Branch und Zugriffsschlüssel ein.
4. Klicken Sie auf „Neuen Stand holen“.

**Bestehende Dokumentation übernehmen**

1. Öffnen Sie auf der Seite „Projekte“ den Punkt „Abgleich mit Code und Dokumenten“.
2. Laden Sie die Word- oder HTML-Datei hoch.
3. Prüfen Sie im Delta-Sheet je Abschnitt das vorgeschlagene Kapitel.
4. Übernehmen Sie die Abschnitte einzeln oder alle mit Vorschlag.

**Zugriff vergeben**

1. Öffnen Sie auf der Seite „Projekte“ den Punkt „Zugriff verwalten“.
2. Wählen Sie je Konto und Buch ein Recht.

[Tabelle 1]

Tabelle: Rechte je Buch | 30,17,17,18,18
| Recht | Releases lesen | Working Version lesen | Kommentieren | Schreiben |
| Kein Zugriff | nein | nein | nein | nein |
| Releases lesen | ja | nein | nein | nein |
| Lesen und kommentieren | ja | ja | ja | nein |
| Bearbeiten | ja | ja | ja | ja |

**Aufbau eines Buchs ändern**

1. Klicken Sie links im Buch auf „Aufbau“.
2. Ziehen Sie eine Zeile am Griff an ihre neue Stelle. Für alles andere klicken Sie die Zeile an.
3. Herausgenommenes steht unten unter „Nicht im Buch“. Mit „Wieder aufnehmen“ holen Sie es zurück.
4. Kapitel wie „Konzepte“ und „Produktangaben“ fügen Sie ganz unten aus Vorlagen hinzu.

**Zielgruppen pflegen**

„Auditor“ und „Endnutzer“ sind von Anfang an da. Weitere legen Sie auf der Seite „Zielgruppen“ an. Die Beschreibung bestimmt, wie die KI für diese Zielgruppe schreibt.

## kern-operations
docsi-F14 läuft als ein einziger Prozess mit einer Datenbankdatei. Starten Sie nie zwei Prozesse mit demselben Datenordner.

## kern-monitoring
[Tabelle 1]

Tabelle: Was überwacht wird | 26,40,34
| Prüfung | Bedeutung | Eingreifen, wenn |
| `GET /healthz` | Der Prozess antwortet | keine Antwort kommt |
| Seite „Projekte“, Abschnitt KI | Sprachmodell und Embedding-Modell sind erreichbar | dort eine Fehlermeldung steht |
| Größe des Datenordners | Texte, Bilder und Releases wachsen mit der Zeit | der Speicherplatz knapp wird |

`/healthz` prüft das Sprachmodell nicht. So startet der Cluster die App nicht neu, nur weil die KI fehlt.

## kern-logging
Die App schreibt ihr Protokoll in die Standardausgabe. Bei Docker zeigt es dieser Befehl:

```bash
docker compose logs -f app
```

Im Protokoll stehen Aufrufe mit Zeit und Statuscode, Warnungen und beim ersten Start der Einrichtungscode. Zugangsdaten schreibt die App nicht hinein.

Wie lange die Protokolle bleiben, legt die Umgebung fest, zum Beispiel Docker. Die App löscht selbst keine.

Die Aufzeichnung der KI-Aufrufe mit Langfuse ist aus, bis Sie sie einrichten. Mit `LANGFUSE_LOG_CONTENT=false` überträgt die App dorthin nur Metadaten.

## kern-backup
Gesichert wird der Ordner mit der Datenbank. Darin steht alles: Texte, Bilder, Kommentare, Konten und Releases.

**Sichern**

1. Halten Sie die App an.
2. Kopieren Sie den Datenordner an einen anderen Ort.
3. Starten Sie die App wieder.

```bash
docker compose stop app
cp -r data "data-$(date +%F)"
docker compose start app
```

**Zurückspielen**

1. Halten Sie die App an.
2. Benennen Sie den aktuellen Datenordner um.
3. Kopieren Sie die Sicherung an seine Stelle.
4. Starten Sie die App und öffnen Sie ein Buch zur Kontrolle.

Sichern Sie mindestens einmal am Tag und vor jedem [Update](#kern-updates).

## kern-updates
1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Klicken Sie unten im Menü auf die Versionsnummer und lesen Sie, was neu ist.
3. Holen Sie den neuen Stand.
4. Bauen und starten Sie die App neu.
5. Laden Sie die Seite im Browser neu und prüfen Sie die Versionsnummer.

```bash
docker compose up -d --build
```

**Zurück zur alten Version**

Spielen Sie den alten Stand der App und die Sicherung von vor dem Update zusammen zurück.

## kern-wartung
[Tabelle 1]

Tabelle: Regelmäßige Arbeiten | 40,24,36
| Arbeit | Wie oft | Wer |
| Sicherung prüfen und einmal zurückspielen | jeden Monat | Betrieb |
| Konten und Rechte durchsehen | jedes Quartal | Administration |
| Speicherplatz prüfen | jeden Monat | Betrieb |
| Abhängigkeiten aktualisieren | bei jeder neuen Version | Entwicklung |

## kern-troubleshooting
Beginnen Sie mit der [Fehlerdiagnose](#kern-fehlerdiagnose). Bekannte Fälle stehen unter [Problemlösung](#kern-problemloesung).

## kern-fehlerdiagnose
1. Öffnen Sie `/healthz`. Kommt keine Antwort, läuft die App nicht.
2. Lesen Sie die letzten Zeilen im [Protokoll](#kern-logging).
3. Öffnen Sie die Seite „Projekte“. Unter KI steht, ob das Sprachmodell antwortet.
4. Notieren Sie Versionsnummer, Uhrzeit und den Text der Meldung.

## kern-fehlermeldungen
[Tabelle 1]

Tabelle: Meldungen des Servers | 44,12,44
| Meldung | Code | Ursache |
| „Bitte anmelden.“ | 401 | Die Sitzung ist abgelaufen oder fehlt |
| „Das dürfen nur Administratoren.“ | 403 | Dem Konto fehlt das Recht |
| „Nicht gefunden, oder Sie haben dafür keine Rechte.“ | 404 | Buch oder Abschnitt ist für das Konto nicht sichtbar |
| „Jemand anderes hat diesen Abschnitt inzwischen geändert.“ | 409 | Zwei Personen haben gleichzeitig gespeichert |
| „Seit dem letzten Release hat sich nichts geändert.“ | 409 | Es gibt nichts einzufrieren |
| „Upload größer als 50 MB.“ | 413 | `MAX_UPLOAD_MB` ist überschritten |
| „Zu viele falsche Versuche. Bitte in einer Minute noch einmal.“ | 429 | Fünf falsche Passwörter für diesen Namen |

## kern-problemloesung
**Die KI antwortet nicht**

Prüfen Sie `LLM_BASE_URL` und ob der KI-Server läuft. In einem Container ist `localhost` der Container selbst. Tragen Sie dort die Adresse des Rechners ein.

**Antworten der KI übersehen Teile des Buchs**

Bei langen Büchern liest die KI nur die Stellen, die am besten zur Frage passen. Unter der Antwort steht, aus welchen Abschnitten sie stammen. Ein Administrator kann das auf der Seite „Projekte“ unter „KI und Suche einstellen“ ändern und testen. Dort steht auch die Token-Grenze der KI. Ist ein Text zu lang, meldet die App das.

**Der Port ist belegt**

Tragen Sie bei `APP_PORT` einen anderen Port ein und starten Sie die App neu.

**Der Einrichtungscode stimmt nicht**

Der Code gilt nur, bis die App neu startet. Lesen Sie den neuesten Code im Protokoll ab.
