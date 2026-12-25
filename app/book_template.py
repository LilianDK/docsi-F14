"""Aufbau der Bücher: Kapitel, Abschnitte und was hineingehört. Nur hier ändern, Oberfläche, KI und Export folgen.

Aufbau nach DITA 1.3: Buch = Bookmap, Kapitel und Abschnitte = Topics mit einem Typ.
type:   concept | task | reference | troubleshooting | glossentry
id:     feste Kennung aus Kleinbuchstaben, Ziffern und Bindestrichen. Nie ändern, Texte, Links und Vergleiche hängen daran.
hint:   was in den Abschnitt gehört. Steht als Hilfe in der Oberfläche und als Auftrag im Prompt. Kein Normtext.
insert: Tabellenvorlage, die sich beim Bearbeiten einfügen lässt (Format siehe tables.py).
"""
CORE_ID = "kern"

MAPPING_SHEET = {
    "label": "Mapping Sheet einfügen",
    "table": {"caption": "Schnittstelle …, Quelle …, Ziel …", "head": 1, "widths": [], "wide": True, "rows": [
        [{"t": t} for t in ("Quellfeld", "Zielfeld", "Zieltyp", "Transformationsregel", "Pflichtfeld", "Bemerkung")],
        [{"t": "", "m": 1}, {"t": "", "m": 1}, *({"t": ""} for _ in range(4))]]},
}


def _topic(topic_id: str, kind: str, title: str, hint: str, sections: list | None = None, insert: dict | None = None) -> dict:
    return {"id": topic_id, "type": kind, "title": title, "hint": hint,
            **({"sections": sections} if sections else {}), **({"insert": insert} if insert else {})}


# Kern-Dokumentation. Architecture & Interfaces folgt den Bestandteilen einer Architekturbeschreibung nach ISO/IEC/IEEE 42010:2022.
CORE_CHAPTERS = [
    _topic("kern-architecture", "concept", "Architecture & Interfaces", "Architekturbeschreibung, gegliedert nach ISO/IEC/IEEE 42010:2022.", [
        _topic("kern-arch-ueberblick", "concept", "Überblick und Abgrenzung", "Welches System beschrieben wird, in welcher Version und in welcher Umgebung es steht."),
        _topic("kern-stakeholder", "reference", "Stakeholder und ihre Anliegen", "Wer ein Interesse am System hat, aus welcher Perspektive und mit welchen Anliegen und Aspekten."),
        _topic("kern-viewpoints", "reference", "Viewpoints", "Nach welchen Regeln die Sichten erstellt werden und welche Anliegen jede Sicht beantwortet."),
        _topic("kern-komponenten", "concept", "Sicht: Komponentenarchitektur", "Aus welchen Komponenten das System besteht, welche Aufgabe jede hat und wie sie zusammenspielen."),
        _topic("kern-schnittstellen", "reference", "Sicht: Schnittstellen", "Welche Schnittstellen es gibt, wer sie nutzt und welche Daten darüber laufen."),
        _topic("kern-abhaengigkeiten", "reference", "Sicht: Abhängigkeiten", "Welche Bibliotheken, Dienste und Versionen das System voraussetzt."),
        _topic("kern-korrespondenzen", "reference", "Beziehungen zwischen den Sichten", "Wie die Elemente der Sichten zusammenhängen und wo noch Widersprüche bestehen."),
        _topic("kern-entscheidungen", "concept", "Entscheidungen und Begründungen", "Welche Architekturentscheidungen getroffen wurden, warum, und welche Alternativen es gab."),
    ]),
    _topic("kern-datenmodell", "concept", "Datenmodell", "Welche Daten das System führt und wie sie über Datenschnittstellen ausgetauscht werden.", [
        _topic("kern-entitaeten", "reference", "Entitäten und Beziehungen", "Welche Datenobjekte es gibt, was sie bedeuten und wie sie zusammenhängen."),
        _topic("kern-datenfelder", "reference", "Datenfelder", "Alle Felder je Entität mit Bedeutung, Datentyp, Schlüssel und erlaubten Werten."),
        _topic("kern-datenschnittstellen", "reference", "Datenschnittstellen", "Welche Datenschnittstellen es gibt, mit Quelle, Ziel, Format und Häufigkeit."),
        _topic("kern-mapping", "reference", "Mapping Sheets", "Je Datenschnittstelle ein Blatt. Eine Zeile beschreibt, wie ein Zielfeld gefüllt wird.", insert=MAPPING_SHEET),
    ]),
    _topic("kern-installation", "task", "Installation", "Voraussetzungen, Ablauf der Installation und die Prüfung, ob sie geklappt hat."),
    _topic("kern-configuration", "reference", "Configuration", "Alle Einstellungen mit Bedeutung, Standardwert und erlaubten Werten."),
    _topic("kern-administration", "task", "Administration", "Laufende Verwaltungsaufgaben, zum Beispiel Benutzer und Rechte."),
    _topic("kern-operations", "concept", "Operations & Maintenance", "Alles, was das System im laufenden Betrieb braucht.", [
        _topic("kern-monitoring", "reference", "Monitoring", "Welche Werte überwacht werden und ab wann jemand eingreifen muss."),
        _topic("kern-logging", "reference", "Logging", "Wo Protokolle liegen, was darin steht und wie lange sie aufbewahrt werden."),
        _topic("kern-backup", "task", "Backup", "Was gesichert wird, wie oft, und wie das Zurückspielen funktioniert."),
        _topic("kern-updates", "task", "Updates", "Wie neue Versionen eingespielt werden und wie man bei Problemen zurückkehrt."),
        _topic("kern-wartung", "task", "Wartung", "Welche Arbeiten regelmäßig anfallen und wer dafür zuständig ist."),
    ]),
    _topic("kern-troubleshooting", "concept", "Troubleshooting", "Hilfe, wenn etwas nicht funktioniert.", [
        _topic("kern-fehlerdiagnose", "troubleshooting", "Fehlerdiagnose", "Wie man eine Störung eingrenzt und welche Informationen dafür nötig sind."),
        _topic("kern-fehlermeldungen", "reference", "Fehlermeldungen", "Welche Meldungen es gibt, was sie bedeuten und wodurch sie entstehen."),
        _topic("kern-problemloesung", "troubleshooting", "Problemlösung", "Bekannte Probleme mit Ursache und Lösung."),
    ]),
]

# Ein Buch je Zielgruppe, gegliedert nach den Informationsarten in ISO/IEC/IEEE 26514:2022.
# Die Einleitung ist ergänzt. Geprüft am öffentlichen Inhaltsverzeichnis, nicht am Volltext der Norm.
USER_CHAPTERS = [
    ("einleitung", "concept", "Einleitung", "Für wen die Dokumentation gedacht ist, was sie abdeckt und für welche Produktversion sie gilt."),
    ("grundlagen", "concept", "Grundlagen", "Die Begriffe und Abläufe, die man kennen muss, bevor man mit der Software arbeitet."),
    ("anleitungen", "task", "Anleitungen", "Die Aufgaben dieser Zielgruppe, Schritt für Schritt."),
    ("referenz", "reference", "Referenz", "Angaben zum Nachschlagen, zum Beispiel Felder, Einstellungen und Formate."),
    ("befehle", "reference", "Befehle", "Alle Befehle und Menüpunkte mit Wirkung und Eingaben."),
    ("problemloesung", "troubleshooting", "Problemlösung", "Typische Probleme, woran sie liegen und wie man sie behebt."),
    ("fehlermeldungen", "reference", "Fehlermeldungen", "Welche Meldungen erscheinen können, was sie bedeuten und was dann zu tun ist."),
    ("faq", "concept", "Häufige Fragen", "Kurze Antworten auf Fragen, die diese Zielgruppe oft stellt."),
    ("glossar", "glossentry", "Glossar", "Erklärung der Begriffe, die diese Zielgruppe nicht kennt."),
]


# Eigene Gliederung für Interessenten statt der aus USER_CHAPTERS. Wählbar je Zielgruppe (audiences.form), das Aussehen regelt layouts.py
_OPEN = " Was sich nicht belegen lässt, als „Offen:“ hinschreiben."
_FLYER = [
    ("kernaussage", "concept", "Kernaussage", "Ein bis zwei Sätze: für wen das Produkt ist und was damit besser geht."),
    ("problem", "concept", "Das Problem", "Welche Schwierigkeit die Leser heute haben, in ihren Worten. Höchstens drei Sätze."),
    ("loesung", "concept", "Die Lösung", "Wie das Produkt diese Schwierigkeit löst. Höchstens drei Sätze, ohne Technik."),
    ("vorteile", "reference", "Ihre Vorteile", "Drei bis fünf Listenpunkte, der Nutzen zuerst: „**Nutzen in wenigen Wörtern:** ein Satz, wie es dazu kommt“."),
    ("ansicht", "reference", "So sieht es aus", "Ein Bild oder Diagramm mit Titel und Beschreibung, dazu höchstens ein Satz."),
    ("belege", "reference", "Belege", "Zahlen, Kundenstimmen und Zertifikate, die es wirklich gibt, jeweils mit Herkunft und Datum." + _OPEN),
    ("eckdaten", "reference", "Eckdaten", "Vier bis acht Listenpunkte „**Angabe:** Wert“, zum Beispiel Einsatz, Voraussetzungen, Schnittstellen, Lizenz."),
    ("schritt", "task", "Nächster Schritt", "Was die Leser als Nächstes tun können und wen sie ansprechen. Ein bis zwei Sätze." + _OPEN),
]
_MORE = [
    ("funktionen", "reference", "Funktionen im Überblick", "Was es heute schon gibt, geordnet nach den Aufgaben der Leser. Geplantes gehört nicht hierher."),
    ("voraussetzungen", "reference", "Voraussetzungen", "Was man für den Einsatz braucht: Systeme, Vorwissen, Einrichtung."),
]
TITLES = {"onepager": "One-Pager", "sheet": "Produktblatt"}
FORMS = {"onepager": _FLYER, "sheet": [*_FLYER[:5], _MORE[0], *_FLYER[5:7], _MORE[1], _FLYER[7]]}


def _sheet(label: str, caption: str, columns: tuple[str, ...]) -> dict:
    """Leere Tabelle mit Spaltenköpfen zum Einfügen."""
    return {"label": label, "table": {"caption": caption, "head": 1, "widths": [], "wide": len(columns) > 5,
                                      "rows": [[{"t": t} for t in columns], [{"t": ""} for _ in columns]]}}


# Kapitel, die es nicht von selbst gibt. Auf der Seite „Aufbau“ lassen sie sich in jedes Buch holen, die ids beginnen mit dem Buch.
# Die Hinweise sind Leitfragen. Wer etwas noch nicht weiß, schreibt es als offen hin.
EXTRA_CHAPTERS = [
    ("konzepte", "concept", "Konzepte", "Übergreifende Konzepte für Sicherheit, Datenschutz und Betrieb.", [
        ("konzept-sicherheit", "concept", "Sicherheitskonzept", "Was geschützt werden muss, welche Bedrohungen es gibt, welche Maßnahmen dagegen wirken und welches Risiko bleibt.",
         _sheet("Tabelle für Maßnahmen einfügen", "Bedrohungen und Maßnahmen", ("Schutzobjekt", "Bedrohung", "Maßnahme", "Restrisiko", "Verantwortlich"))),
        ("konzept-berechtigung", "reference", "Berechtigungskonzept", "Welche Rollen es gibt, was jede darf, wer Rechte vergibt und entzieht und wie oft jemand sie prüft.",
         _sheet("Tabelle für Rollen einfügen", "Rollen und Rechte", ("Rolle", "Darf", "Darf nicht", "Vergeben durch", "Prüfung"))),
        ("konzept-datenschutz", "concept", "Datenschutzkonzept", "Welche personenbezogenen Daten das System verarbeitet, zu welchem Zweck, auf welcher Rechtsgrundlage und wer sie empfängt.",
         _sheet("Tabelle für personenbezogene Daten einfügen", "Personenbezogene Daten", ("Datenart", "Zweck", "Rechtsgrundlage", "Empfänger", "Speicherort"))),
        ("konzept-loeschung", "reference", "Löschkonzept", "Welche Daten wann und wie gelöscht werden, was die Löschung auslöst und wer dafür verantwortlich ist, auch in Sicherungen und Protokollen.",
         _sheet("Löschtabelle einfügen", "Löschfristen je Datenart", ("Datenart", "Zweck", "Frist", "Auslöser", "Löschweg", "Verantwortlich"))),
        ("konzept-backup", "concept", "Backupkonzept", "Was wie oft und wohin gesichert wird, wie viel Datenverlust und Ausfallzeit vertretbar sind und wann das Zurückspielen geübt wird.",
         _sheet("Tabelle für Sicherungen einfügen", "Sicherungen", ("Was", "Wie oft", "Wohin", "Aufbewahrung", "Letzte Übung"))),
        ("konzept-notfall", "task", "Notfallkonzept", "Welche Ausfälle vorbereitet sind, wer benachrichtigt wird, wie der Notbetrieb läuft und in welcher Reihenfolge das System wieder startet.",
         _sheet("Tabelle für Kontakte einfügen", "Kontakte im Notfall", ("Ausfall", "Zuerst benachrichtigen", "Vertretung", "Weg"))),
        ("konzept-protokollierung", "concept", "Protokollierungskonzept", "Welche Ereignisse protokolliert werden, wer die Protokolle liest, wie sie vor Änderung geschützt sind und wann sie gelöscht werden.",
         _sheet("Tabelle für Ereignisse einfügen", "Protokollierte Ereignisse", ("Ereignis", "Inhalt", "Aufbewahrung", "Zugriff"))),
    ]),
    # Die Tabelle dazu füllt sbom.py aus der hochgeladenen Datei
    ("sbom", "reference", "Softwarebestandteile (SBOM)", "Aus welcher fremden Software das System besteht, mit Version und Lizenz, woher die Liste stammt und wann sie zuletzt erneuert wurde.", []),
    # Themen abgeglichen mit Anhang II der Verordnung (EU) 2024/2847 (Cyber Resilience Act), eigene Worte. Ersetzt keine rechtliche Prüfung
    ("produktangaben", "reference", "Produktangaben", "Angaben zu einem Produkt, das Sie an andere weitergeben. Die Themen orientieren sich an Anhang II der Verordnung (EU) 2024/2847. Ob sie für Ihr Produkt gelten, prüfen Sie rechtlich.", [
        ("produkt-hersteller", "reference", "Hersteller und Produkt", "Name, Marke, Postadresse, digitaler Kontakt und Website des Herstellers, dazu Produktname, Typ und Version."),
        ("produkt-meldestelle", "reference", "Meldestelle für Sicherheitslücken", "An welche eine Stelle Sicherheitslücken gemeldet werden und wo steht, wie der Hersteller damit umgeht."),
        ("produkt-zweck", "concept", "Zweck und Einsatzumgebung", "Wofür das Produkt gedacht ist, in welcher Umgebung es sicher läuft, welche Hauptfunktionen und Sicherheitseigenschaften es hat."),
        ("produkt-risiken", "concept", "Risiken und Fehlnutzung", "Welche bekannten oder vorhersehbaren Umstände, auch falsche Nutzung, zu erheblichen Sicherheitsrisiken führen können."),
        ("produkt-support", "reference", "Support und Sicherheitsupdates", "Welche Unterstützung es bei Sicherheitsproblemen gibt, an welchem Datum sie endet, wie Updates installiert werden und wie sich automatische Updates abschalten lassen."),
        ("produkt-inbetriebnahme", "task", "Sichere Inbetriebnahme und Nutzung", "Welche Maßnahmen beim ersten Start und danach nötig sind und wie sich Änderungen am Produkt auf die Sicherheit der Daten auswirken."),
        ("produkt-ausserbetriebnahme", "task", "Sichere Außerbetriebnahme", "Wie das Produkt sicher stillgelegt wird und wie Nutzer ihre Daten vollständig entfernen."),
        ("produkt-voraussetzungen", "reference", "Voraussetzungen und unterstützte Versionen", "Welche Systeme, Browser und Versionen unterstützt werden, und was für den Einbau in andere Produkte wichtig ist."),
        ("produkt-einschraenkungen", "reference", "Bekannte Einschränkungen", "Was das Produkt nicht kann oder nur unter Bedingungen, und welche Umgehung es gibt."),
        ("produkt-lizenzen", "reference", "Lizenzen und Softwarebestandteile", "Unter welchen Lizenzen das Produkt und seine fremden Bestandteile stehen und wo die Stückliste der Software (SBOM) zu finden ist."),
        ("produkt-barrierefreiheit", "reference", "Barrierefreiheit", "Was geprüft wurde, nach welcher Vorgabe, was noch nicht zugänglich ist und wohin man Barrieren meldet."),
        ("produkt-ki", "concept", "Einsatz von KI", "Wofür das Produkt KI verwendet, wo ihre Grenzen liegen und wie Menschen Ergebnisse prüfen und eingreifen."),
        ("produkt-konformitaet", "reference", "EU-Konformitätserklärung", "Unter welcher Internetadresse die Erklärung zu finden ist, falls es eine gibt."),
    ]),
]


def extras(book: dict) -> list[dict]:
    """Kapitel aus EXTRA_CHAPTERS für dieses Buch."""
    audience = "Nur, was diese Zielgruppe wissen muss. " if book["audience"] else ""
    return [_topic(f"{book['id']}-{key}", kind, title, hint, [
        _topic(f"{book['id']}-{k}", form, name, audience + what, insert=more[0] if more else None) for k, form, name, what, *more in sections])
        for key, kind, title, hint, sections in EXTRA_CHAPTERS]


COLORS = 5   # so viele Buchfarben gibt es in static/design/theme.css (--book-1 bis --book-5)

# Zielgruppen, die es von Anfang an gibt. Die Beschreibungen sind Vorschläge und in der Oberfläche änderbar.
FIRST_AUDIENCES = [
    ("auditor", "Auditor", "Prüft, ob System und Dokumentation die Vorgaben erfüllen. Kennt Normen und Prüfverfahren, aber "
     "nicht dieses System. Braucht nachvollziehbare Nachweise: Versionen, Zuständigkeiten, Rechte, Protokolle, Änderungen "
     "und begründete Entscheidungen, jeweils mit Fundstelle."),
    ("endnutzer", "Endnutzer", "Arbeitet mit der Software und will eine Aufgabe erledigen. Kennt das eigene Fachgebiet, aber nicht die "
     "Technik dahinter. Braucht kurze Anleitungen in der Reihenfolge der Bedienung, mit den Namen, die auf dem Bildschirm stehen, "
     "dazu das erwartete Ergebnis und Hilfe bei Meldungen. Fachwörter werden erklärt, Technik und Code bleiben weg."),
]
SAME_AUDIENCE = {"endnutzer": ("endnutzer", "anwender", "nutzer", "benutzer")}   # heißt schon eine so, kommt keine zweite dazu


def core() -> dict:
    return {"id": CORE_ID, "title": "Vollständige Dokumentation", "color": "core", "icon": "layers", "audience": None,
            "chapters": CORE_CHAPTERS}


def user_book(audience: dict) -> dict:
    form = audience.get("form", "")
    return {"id": audience["id"], "title": f"{TITLES.get(form, 'Dokumentation')} für {audience['name'].strip() or 'Ohne Namen'}",
            "color": str(audience["position"] % COLORS + 1), "icon": "user",
            "audience": {"name": audience["name"], "description": audience["description"], **({"form": form} if form else {})},
            "chapters": [_topic(f"{audience['id']}-{key}", kind, title, hint) for key, kind, title, hint in FORMS.get(form, USER_CHAPTERS)]}
