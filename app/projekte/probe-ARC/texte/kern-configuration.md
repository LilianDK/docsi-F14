Es gibt drei Orte für Einstellungen:

- Umgebungsvariablen: Adressen, Modelle und Grenzen. Bei Docker Compose stehen sie in der `.env`, im Cluster in den Helm-Werten.
- die Steering-Datei `charts/probe-arc/steering.toml`: Stellschrauben für den Chat
- die Admin-Sicht der Oberfläche: Kriterien, Prompts, Felder und KI-Verbindung

Nach einer Änderung an den Umgebungsvariablen oder der Steering-Datei muss die App neu starten.

[Tabelle 1]

[Tabelle 2]

[Tabelle 3]

**Steering-Datei**

Token sind geschätzt. Einen ungültigen Wert ersetzt die App durch den Standard und meldet ihn in der Statuszeile.

[Tabelle 4]

**Im Cluster**

[Tabelle 5]

Zugangsdaten gehören nicht in das Repository. Im Cluster gehören sie in ein Secret.
