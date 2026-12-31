Die App schreibt ihr Protokoll in die Standardausgabe.

```bash
docker compose logs -f app
```

Nach jeder Änderung steht dort die Nummer des Eintrags im Änderungsprotokoll und seine Prüfsumme. Damit lässt sich das Änderungsprotokoll unabhängig prüfen.
