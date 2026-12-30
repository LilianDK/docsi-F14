**Die Statuszeile zeigt „Eingeschränkt“**

Die Zeile nennt den Dienst, der fehlt. Prüfen Sie die Einstellungen mit `LLM_` und starten Sie die App neu.

**Der Name des Modells stimmt nicht**

`GET /api/health` listet alle Modelle des Servers. Übernehmen Sie den Namen genau so.

**Werte am Ende langer Dokumente fehlen**

Text nach `LLM_MAX_CHARS` Zeichen wird abgeschnitten. Erhöhen Sie den Wert, wenn das Modell längere Texte verarbeiten kann.

**Auswertungen brechen nach fünf Minuten ab**

Das Modell braucht zu lange. Erhöhen Sie `LLM_TIMEOUT` oder wählen Sie ein kleineres Modell.

**Die eigenen Einstellungen sind weg**

Sie hängen am Browser. Ein anderer Browser oder gelöschte Browserdaten führen zu einem neuen Arbeitsbereich. Dauerhaft bleiben nur Profile.
