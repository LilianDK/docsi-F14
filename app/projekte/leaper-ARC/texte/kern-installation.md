**Voraussetzungen**

- ein laufendes App-Portal
- Docker mit Compose

**Mit Docker Compose**

1. Starten Sie das App-Portal.
2. Kopieren Sie `.env.example` nach `.env`.
3. Prüfen Sie dort `PORTAL_URL` und `PORTAL_PUBLIC_URL`.
4. Starten Sie leaper-ARC.
5. Melden Sie sich im Portal an.
6. Öffnen Sie `http://localhost:8766`.

```bash
cp .env.example .env
docker compose up -d --build
```

**Im Cluster mit Argo CD**

1. Legen Sie in Argo CD eine Anwendung mit dem Pfad `charts/leaper-arc` an.
2. Tragen Sie `values-prod.yaml` als Werte-Datei ein.
3. Prüfen Sie `portal.url`.
4. Richten Sie die Route auf den Service der App.
5. Ergänzen Sie im App-Portal eine Kachel.

Portal und App brauchen denselben Hostnamen, zum Beispiel `https://apps.example.com/` und `https://apps.example.com/leaper/`.

**Prüfen, ob es geklappt hat**

1. Melden Sie sich im Portal an.
2. Öffnen Sie leaper-ARC. Oben rechts stehen Name und Rolle.
3. Legen Sie einen Testpartner an.
4. Laden Sie die Seite neu.
5. Prüfen Sie, ob der Partner noch da ist.
