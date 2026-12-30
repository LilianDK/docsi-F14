**Voraussetzungen**

- Docker mit Compose
- etwa 5 GB Platz für das Standardmodell

**Mit Docker Compose**

1. Sind Ports belegt, tragen Sie andere in eine Kopie von `.env.example` mit dem Namen `.env` ein.
2. Bauen und starten Sie die Dienste.
3. Warten Sie, bis das Modell geladen ist.
4. Öffnen Sie `http://localhost:3000`.

```bash
docker compose up -d --build
docker compose logs -f ollama-pull
```

**Beispieldaten laden**

Der Befehl legt 15 erfundene Profile und 20 erfundene Referenzen an.

```bash
docker compose exec profile-service python -m app.demo laden
docker compose exec profile-service python -m app.demo entfernen
```

**Mit dem App-Portal verbinden**

1. Setzen Sie `PORTAL_URL` auf die interne Adresse des Portals.
2. Setzen Sie `PORTAL_LOGIN_URL` auf die Anmeldeseite, wie der Browser sie erreicht.
3. Stellen Sie sicher, dass Portal und firefly auf derselben Domain liegen.
4. Starten Sie den Profil-Service neu.

**Im Cluster mit Argo CD**

1. Legen Sie in Argo CD eine Anwendung mit dem Pfad `charts/firefly-arc` an.
2. Tragen Sie `values-prod.yaml` als Werte-Datei ein.
3. Setzen Sie den Parameter `auth.portalUrl`.
4. Richten Sie die Route auf den Service der Oberfläche.

Der Cluster braucht kein Internet. Das Modell kommt aus einem eigenen Image mit etwa 5 GB. Setzen Sie das Zeitlimit der Route großzügig, denn ein Import kann mehrere Minuten dauern.

**Prüfen, ob es geklappt hat**

1. Öffnen Sie die App.
2. Lesen Sie die Statuszeile. Dort muss „Bereit“ stehen.
3. Speichern Sie ein Testprofil.
4. Laden Sie die Seite neu.
5. Prüfen Sie das Profil.
