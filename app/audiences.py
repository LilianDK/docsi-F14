"""Zielgruppen: Jede bekommt eine eigene Seite, die Referenz bleibt für alle vollständig.

Neue Zielgruppe: hier einen Eintrag ergänzen, Oberfläche und Export übernehmen ihn automatisch.
"""

AUDIENCES = {
    "anwender": {
        "title": "Anwender",
        "description": "Aufgaben erledigen, ohne den Code zu kennen",
        "focus": "Beschreibe, wofür die Software da ist und wie man typische Aufgaben Schritt für Schritt erledigt. "
                 "Keine Klassen- oder Funktionsnamen, keine internen Abläufe.",
    },
    "admin": {
        "title": "Admin",
        "description": "Installieren, konfigurieren, betreiben",
        "focus": "Beschreibe Installation, Konfiguration, Abhängigkeiten, Betrieb und mögliche Fehlerquellen.",
    },
    "entwickler": {
        "title": "Entwickler",
        "description": "Aufbau verstehen und mitarbeiten",
        "focus": "Beschreibe Aufbau, Zusammenspiel der Module und die wichtigsten Einstiegspunkte im Code. "
                 "Verweise bei Einzelheiten auf die Referenz.",
    },
}


def public() -> list[dict]:
    return [{"id": key, "title": a["title"], "description": a["description"]} for key, a in AUDIENCES.items()]
