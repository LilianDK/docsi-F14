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
    return {"id": audience["id"], "title": f"Dokumentation für {audience['name'].strip() or 'Ohne Namen'}",
            "color": str(audience["position"] % COLORS + 1), "icon": "user",
            "audience": {"name": audience["name"], "description": audience["description"]},
            "chapters": [_topic(f"{audience['id']}-{key}", kind, title, hint) for key, kind, title, hint in USER_CHAPTERS]}
