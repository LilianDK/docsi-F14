App und Extractor schreiben ihr Protokoll in die Standardausgabe.

```bash
docker compose logs -f app extractor reranker
```

Darin stehen Aufrufe, Warnungen und unerwartete Fehler. Fehler in der Steering-Datei beginnen mit `Steering-Datei:`.

Wie lange die Protokolle bleiben, legt die Umgebung fest. Die App löscht selbst keine.

**Langfuse**

Die Aufzeichnung der KI-Aufrufe ist aus, bis beide Schlüssel eingetragen sind.
