# docsi-F14 im Cluster

So kommt docsi-F14 mit Argo CD in den Cluster und an ein vorhandenes Langfuse. Legen Sie zuerst das
Repository bei Docker Hub an, denn GitHub baut und veröffentlicht das Image bei jedem Push auf `main`.

Ersetzen Sie in den Befehlen alles in `<…>`. Geben Sie Zugangsdaten nur in GitHub und in Ihrem eigenen Terminal ein, nie im Repository.

## 1. Image bei Docker Hub

1. Legen Sie bei Docker Hub das Repository `docsi-f14-app` an und stellen Sie es auf **privat**. Ohne diesen Schritt legt der erste
   Upload es je nach Kontoeinstellung öffentlich an.
2. Erstellen Sie bei Docker Hub zwei Zugriffstoken: einen mit „Read & Write“ für GitHub, einen mit „Read-only“ für den Cluster.
3. Öffnen Sie in GitHub **Settings > Secrets and variables > Actions**. Legen Sie die Secrets `DOCKERHUB_USERNAME` und
   `DOCKERHUB_TOKEN` an, mit dem Token für GitHub.
4. Starten Sie unter **Actions > Docker Hub** den Ablauf mit „Run workflow“.

Mit demselben Token holt der Ablauf die gehärteten Grundlagen (Docker Hardened Images) von `dhi.io`. Das ist kostenlos.

Der Ablauf baut das Image, startet und prüft es, lädt es hoch und trägt Name und Tag in `charts/docsif14/values-prod.yaml` ein. Danach läuft er bei jedem Push
auf `main` von selbst.

## 2. Zugangsdaten im Cluster

```bash
kubectl create namespace docsif14

# Image laden dürfen, mit dem Token „Read-only“
kubectl -n docsif14 create secret docker-registry dockerhub \
  --docker-server=https://index.docker.io/v1/ --docker-username=<Name> --docker-password=<Token>

# Schlüssel für Langfuse und, falls nötig, für den KI-Server
kubectl -n docsif14 create secret generic docsif14-secrets \
  --from-literal=LANGFUSE_PUBLIC_KEY=<pk-lf-…> \
  --from-literal=LANGFUSE_SECRET_KEY=<sk-lf-…> \
  --from-literal=LLM_API_KEY=<Schlüssel oder leer>
```

Die Schlüssel finden Sie in Langfuse unter **Project Settings > API Keys**. Ändern Sie das Secret später, starten Sie die App neu:
`kubectl -n docsif14 rollout restart deployment docsif14-app`.

## 3. Werte anpassen

Tragen Sie in `charts/docsif14/values-prod.yaml` ein:

| Wert | Bedeutung |
|---|---|
| `langfuse.baseUrl` | Adresse Ihres Langfuse, so wie der Cluster sie erreicht |
| `llm.baseUrl`, `llm.model` | KI-Server mit `/v1` am Ende und Name des Modells |
| `llm.embedModel` | kleines Modell der Schreibhilfe, leer schaltet es ab |
| `repo.hosts` | Git-Server, von denen docsi Code holen darf, zum Beispiel `gitlab.example.org` |
| `repo.caConfigMap` | ConfigMap mit dem Zertifikat Ihrer eigenen Zertifizierungsstelle unter `ca.crt`, falls der Git-Server es braucht |
| `persistence.storageClass`, `backup.storageClass` | leer heißt Standard des Clusters |

Texte aus den Büchern gehen nicht an Langfuse, nur Dauer, Tokens, Modell und Art eines Fehlers. Wollen Sie auch Prompts und Antworten
sehen, setzen Sie `langfuse.logContent: "true"`. Dann stehen Inhalte der Bücher in Langfuse.

## 4. Argo CD

1. Das GitHub-Repository ist öffentlich, Argo CD liest es ohne Zugang. Stellen Sie es später auf privat, tragen Sie es unter
   **Settings > Repositories** mit Leserecht ein.
2. Legen Sie die Anwendung an: `kubectl apply -n argocd -f argocd/application.yaml`, oder mit denselben Angaben in der Oberfläche.
3. Warten Sie, bis der Pod läuft. Der Speicher der Sicherung kann bis zur ersten Sicherung „Pending“ zeigen, das ist normal.

## 5. App öffnen

Öffnen Sie die App über die Route Ihrer Plattform. Sie zeigt auf den Service der App, Port 80. Oder zum Testen:
`kubectl -n docsif14 port-forward service/docsif14 8080:80`

In `values-prod.yaml` steht `openAccess: "true"`: Die App fragt nicht nach einer Anmeldung. Wer die Adresse erreicht, darf alles lesen,
ändern und löschen. Die Route darf deshalb nur intern erreichbar sein.

Für den Betrieb mit Anmeldung setzen Sie `openAccess: "false"`. Gibt es noch kein Konto, steht der Einrichtungscode dafür im Protokoll:
`kubectl -n docsif14 logs deployment/docsif14-app | grep Einrichtungscode`

## Sicherung und Zurückspielen

Jede Nacht um 2:15 Uhr kopiert ein Auftrag die Datenbank in den Speicher `docsif14-backup`, prüft die Kopie und behält 14 Stände. Beide
Speicher bleiben erhalten, auch wenn die Anwendung in Argo CD gelöscht wird. Liegen sie auf demselben System, schützt das nicht vor dessen
Ausfall: Sichern Sie `docsif14-backup` zusätzlich außerhalb.

```bash
# Sofort sichern
kubectl -n docsif14 create job --from=cronjob/docsif14-backup sicherung-jetzt
kubectl -n docsif14 logs job/sicherung-jetzt
```

Zurückspielen:

1. Schalten Sie in Argo CD „Self Heal“ und „Auto-Sync“ für die Anwendung aus.
2. Halten Sie die App an: `kubectl -n docsif14 scale deployment docsif14-app --replicas=0`
3. Kopieren Sie in einem Hilfs-Pod, der beide Speicher einbindet, die gewünschte Datei über `/data/docsi.db`. Heben Sie die alte vorher
   unter anderem Namen auf. Löschen Sie eine vorhandene `/data/docsi.db-journal`.
4. Schalten Sie „Auto-Sync“ wieder ein. Argo CD startet die App.

Die Datenbank enthält auch die Zugriffsschlüssel für GitLab und GitHub und den zuletzt gelesenen Code. Schützen Sie die Sicherungen entsprechend.

## Zurück zu einer alten Version

Setzen Sie in `values-prod.yaml` den vorherigen `image.tag` ein und spielen Sie bei Bedarf die Sicherung von vor dem Update zurück.
Es läuft immer genau ein Pod. Beim Update ist die App deshalb kurz nicht erreichbar.
