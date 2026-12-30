**Das Modell ist nicht bereit**

Beim ersten Start lädt Ollama das Modell. Den Fortschritt zeigt `docker compose logs -f ollama-pull`.

**Das Sprachmodell auf dem Rechner ist nicht erreichbar**

In einem Container ist `localhost` der Container selbst. Tragen Sie `host.docker.internal` ein.

**Hochgeladene Dateien erscheinen nicht**

War die API aus, liegen die Dateien in `input/confluence/`. Rufen Sie `POST /confluence/process` auf, sobald sie wieder läuft.

**Links zu Originalen gehen nicht**

Setzen Sie `BLOODHOUND_API_PUBLIC_URL` auf die Adresse, unter der der Browser die API erreicht. Im Cluster heißt der Wert `publicApiUrl`.

**Ein langes Protokoll ist unvollständig ausgewertet**

Die App liest nur die ersten 20.000 Zeichen. Teilen Sie das Dokument auf.

**Ein Protokoll erscheint nicht auf der Zeitachse**

Steht in „Documents“ der Typ „other“, hat das Modell es nicht als Besprechung erkannt. Schreiben Sie Datum und Beschlüsse deutlich hinein und laden Sie es erneut hoch.

**Der Container startet auf einem ARM-Rechner nicht**

Das fertige Image gibt es nur für amd64. Bauen Sie es selbst.

**Es stehen fremde Besprechungen auf der Zeitachse**

Das sind Beispieldaten. Löschen Sie die Dokumente einzeln in „Documents“. Setzen Sie `SEED_DEMO=0`, bevor Sie mit leerem Datenordner starten.
