**Die Statuszeile zeigt „Nicht bereit“**

Beim ersten Start lädt Ollama noch das Modell. Sonst nennt die Zeile den Dienst, der fehlt.

**Der Import dauert mehrere Minuten**

Ohne Grafikkarte ist das normal. Wählen Sie ein kleineres Modell oder einen Server mit Grafikkarte.

**Der Import endet mit einer Meldung über ein fehlendes Modell**

Warten Sie auf den Download. Haben Sie `OLLAMA_MODEL` geändert, starten Sie `docker compose up -d` erneut.

**Trotz Anmeldung am Portal kommt „Nicht angemeldet“**

Portal und firefly liegen auf verschiedenen Domains. Der Browser schickt das Cookie dann nicht mit.

**Referenzen aus dem alten hornet fehlen**

Der Service versucht die Übernahme jede Minute erneut. Prüfen Sie `HORNET_URL` und das Protokoll.
