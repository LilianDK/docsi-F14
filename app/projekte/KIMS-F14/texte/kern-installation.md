**Voraussetzungen**

- Docker mit Compose, oder unter Windows Python ab 3.12
- der freie Port 8780
- das Portal, außer beim Ausprobieren auf dem eigenen Rechner

**Mit Docker Compose**

1. Melden Sie sich einmalig mit `docker login dhi.io` an.
2. Kopieren Sie `.env.example` nach `.env`.
3. Tragen Sie die Adressen des Portals ein. Zum Ausprobieren reicht ein Name bei `LOCAL_USER`.
4. Starten Sie die App.
5. Öffnen Sie `http://localhost:8780`.

```bash
cp .env.example .env
docker compose up -d --build
```

**Unter Windows ohne Docker**

1. Öffnen Sie den Ordner der App.
2. Klicken Sie doppelt auf `start-windows.bat`.
3. Lassen Sie das schwarze Fenster offen, solange Sie arbeiten.

**Im Cluster mit Argo CD**

1. Legen Sie in Argo CD eine Anwendung mit dem Pfad `charts/kims-f14` an.
2. Tragen Sie `values-prod.yaml` als Werte-Datei ein.
3. Richten Sie die Route der Plattform auf den Service der App.

**Prüfen, ob es geklappt hat**

1. Öffnen Sie die App.
2. Prüfen Sie, ob die Liste zwölf mitgelieferte Anwendungen zeigt.
3. Öffnen Sie die Verwaltung. Unter „Änderungsprotokoll“ muss stehen, dass alle Einträge lückenlos verkettet sind.
