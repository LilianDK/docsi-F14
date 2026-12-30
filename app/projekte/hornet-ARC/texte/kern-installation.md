**Mit Docker Compose**

1. Kopieren Sie bei Bedarf `.env.example` nach `.env`.
2. Setzen Sie `HORNET_DEMO=0`, wenn Sie ohne Beispieldaten starten wollen.
3. Starten Sie die App.
4. Öffnen Sie `http://localhost:38471`.

```bash
docker compose up -d --build
```

**Ohne Docker unter Windows**

1. Öffnen Sie PowerShell im Projektordner.
2. Legen Sie eine Python-Umgebung an.
3. Installieren Sie die Pakete.
4. Starten Sie die App. Der Browser öffnet sich von selbst.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Ist Port 38471 belegt, sucht die App den nächsten freien. Die Adresse steht im Fenster.

**Im Cluster mit Argo CD**

1. Legen Sie in Argo CD eine Anwendung mit dem Pfad `charts/hornet-arc` an.
2. Tragen Sie `values-prod.yaml` als Werte-Datei ein.
3. Setzen Sie `llm.baseUrl` und `llm.model`.
4. Setzen Sie bei einem Unterpfad `basePath`, zum Beispiel `/hornet`.

**Prüfen, ob es geklappt hat**

1. Öffnen Sie `/api/health`. Dort steht der Status ok.
2. Öffnen Sie `/api/llm-status`. Dort steht, ob das Modell erreichbar ist.
3. Legen Sie eine Testreferenz an.
4. Laden Sie die Seite neu.
5. Prüfen Sie, ob die Referenz noch da ist.
