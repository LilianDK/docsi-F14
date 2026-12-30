Beide Dienste schreiben ihr Protokoll in die Standardausgabe.

```bash
docker compose logs -f app audio
```

Darin stehen Aufrufe, Warnungen und unerwartete Fehler. Störungen der Kodierung beginnen mit `Live-Kodierung:`.

Wie lange die Protokolle bleiben, legt die Umgebung fest, zum Beispiel Docker. Die App löscht selbst keine.

**Langfuse**

Die Aufzeichnung der KI-Aufrufe ist aus, bis beide Schlüssel eingetragen sind. Übertragen werden dann Dauer, Tokens und Status.
