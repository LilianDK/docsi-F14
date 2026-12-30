**Mit Docker Compose**

1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Holen Sie die fertigen Images.
3. Starten Sie die Dienste neu.
4. Prüfen Sie die Statuszeile und ein Profil.

```bash
docker compose pull profile-service text-extractor frontend
docker compose up -d
```

**Im Cluster**

Ein Push auf `main` testet den Code, baut die Images und trägt die neuen Tags in `values-prod.yaml` ein. Argo CD übernimmt sie von selbst.

Zurück zur alten Version kommen Sie, indem Sie den Commit mit den Tags in Git rückgängig machen.

**Vom früheren hornet umsteigen**

1. Lassen Sie das alte hornet laufen.
2. Setzen Sie `HORNET_URL`.
3. Starten Sie den Profil-Service neu.
4. Prüfen Sie unter „Projektreferenzen“, ob alles da ist.
5. Schalten Sie das alte hornet ab.
6. Leeren Sie `HORNET_URL`.

Spätere Änderungen im alten hornet kommen nicht mehr an.
