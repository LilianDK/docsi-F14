Beide Dienste schreiben ihr Protokoll in die Standardausgabe.

```bash
docker compose logs -f api ui
```

Darin stehen Aufrufe und Fehler.

Die Antworten des Sprachmodells liegen je Dokument als JSON in `output/confluence/`. Damit lässt sich prüfen, was das Modell gefunden hat.

**Langfuse**

Die Aufzeichnung ist aus, bis alle drei Werte gesetzt sind. Übertragen werden Schritt, Modell, Dauer und Fehlerstatus.
