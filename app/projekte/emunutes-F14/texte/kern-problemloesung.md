**„Aufnahme starten“ ist grau**

Browser geben das Mikrofon nur auf `localhost` oder über HTTPS frei. Stellen Sie HTTPS bereit oder nutzen Sie die App auf dem Rechner selbst.

**Whisper oder LLM ist nicht erreichbar**

Prüfen Sie die Adresse, sie endet mit `/v1`. In einem Container ist `localhost` der Container selbst. Tragen Sie dort `host.docker.internal` ein.

**Die Live-Kodierung bleibt leer**

Die mittlere Spalte nennt den Grund. Häufig sind eine falsche `LLM_BASE_URL` oder ein falscher Name des Modells. Die Aufnahme läuft weiter, Fehlendes holt die App später nach.

**Whisper ist im Rückstand**

Der Server ist zu langsam für die Echtzeit. Lassen Sie die Aufnahme laufen, die App holt den Rückstand nach dem Ende auf. Schneller geht es mit Grafikkarte oder kleinerem Modell.

**Im Protokoll fehlt ein Teil des Gesprächs**

Ollama kürzt zu lange Prompts ohne Fehlermeldung. Setzen Sie am Server `OLLAMA_CONTEXT_LENGTH=16384` oder verkleinern Sie `LLM_MAX_CHARS`. Klicken Sie danach auf „Neu auswerten“.

**Die Verarbeitung ist mit einem Fehler abgebrochen**

Beheben Sie die Ursache und klicken Sie auf „Erneut versuchen“. Die App macht dort weiter, wo sie aufgehört hat. Fehlt die Schaltfläche, laden Sie die Datei erneut hoch.

**Die Liste zeigt „Aufnahme unterbrochen“**

Der Tab wurde geschlossen oder ist abgestürzt. Öffnen Sie die Besprechung und klicken Sie auf „Protokoll erstellen“. Ausgewertet wird, was bis dahin angekommen ist.
