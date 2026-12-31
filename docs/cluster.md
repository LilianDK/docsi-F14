# docsi-F14 in the cluster

This is how docsi-F14 gets into the cluster with Argo CD and connects to an existing Langfuse. First create the
repository on Docker Hub, because GitHub builds and publishes the image on every push to `main`.

Replace everything in `<…>` in the commands. Enter credentials only in GitHub and in your own terminal, never in the repository.

## 1. Image on Docker Hub

1. Create the repository `docsi-f14-app` on Docker Hub and set it to **private**. Without this step, the first
   upload may create it as public, depending on the account settings.
2. Create two access tokens on Docker Hub: one with “Read & Write” for GitHub, one with “Read-only” for the cluster.
3. Open **Settings > Secrets and variables > Actions** in GitHub. Create the secrets `DOCKERHUB_USERNAME` and
   `DOCKERHUB_TOKEN`, with the token for GitHub.
4. Start the workflow under **Actions > Docker Hub** with “Run workflow”.

With the same token, the workflow gets the hardened base images (Docker Hardened Images) from `dhi.io`. This is free of charge.

The workflow builds the image, starts and checks it, uploads it and enters name and tag in `charts/docsif14/values-prod.yaml`. After that it runs by itself on every push
to `main`.

## 2. Credentials in the cluster

```bash
kubectl create namespace docsif14

# Permission to load the image, with the “Read-only” token
kubectl -n docsif14 create secret docker-registry dockerhub \
  --docker-server=https://index.docker.io/v1/ --docker-username=<name> --docker-password=<token>

# Keys for Langfuse and, if needed, for the AI server
kubectl -n docsif14 create secret generic docsif14-secrets \
  --from-literal=LANGFUSE_PUBLIC_KEY=<pk-lf-…> \
  --from-literal=LANGFUSE_SECRET_KEY=<sk-lf-…> \
  --from-literal=LLM_API_KEY=<key or empty>
```

You find the keys in Langfuse under **Project Settings > API Keys**. If you change the secret later, restart the app:
`kubectl -n docsif14 rollout restart deployment docsif14-app`.

## 3. Adjust the values

Enter in `charts/docsif14/values-prod.yaml`:

| Value | Meaning |
|---|---|
| `langfuse.baseUrl` | address of your Langfuse as the cluster reaches it |
| `llm.baseUrl`, `llm.model` | AI server with `/v1` at the end and name of the model |
| `llm.embedModel` | small model of the writing aid, empty switches it off |
| `repo.hosts` | Git servers from which docsi may fetch code, for example `gitlab.example.org` |
| `repo.caConfigMap` | ConfigMap with the certificate of your own certificate authority under `ca.crt`, if the Git server needs it |
| `persistence.storageClass`, `backup.storageClass` | empty means the default of the cluster |

Texts from the books do not go to Langfuse, only duration, tokens, model and kind of an error. If you also want to see prompts and answers,
set `langfuse.logContent: "true"`. Contents of the books are then in Langfuse.

## 4. Argo CD

1. The GitHub repository is public, and Argo CD reads it without credentials. If you set it to private later, enter it under
   **Settings > Repositories** with read permission.
2. Create the application: `kubectl apply -n argocd -f argocd/application.yaml`, or with the same information in the interface.
3. Wait until the pod is running. The backup storage may show “Pending” until the first backup, which is normal.

## 5. Open the app

Open the app through the route of your platform. It points to the service of the app, port 80. Or for testing:
`kubectl -n docsif14 port-forward service/docsif14 8080:80`

`values-prod.yaml` contains `openAccess: "true"`: the app does not ask for a sign-in. Anyone who can reach the address may read,
change and delete everything. The route must therefore only be reachable internally.

For operation with a sign-in, set `openAccess: "false"`. If there is no account yet, the setup code for it is in the log:
`kubectl -n docsif14 logs deployment/docsif14-app | grep Einrichtungscode`

## Backup and restore

Every night at 2:15 a job copies the database to the storage `docsif14-backup`, checks the copy and keeps 14 states. Both
storages are kept even if the application is deleted in Argo CD. If they are on the same system, this does not protect against its
failure: back up `docsif14-backup` outside as well.

```bash
# Back up immediately
kubectl -n docsif14 create job --from=cronjob/docsif14-backup sicherung-jetzt
kubectl -n docsif14 logs job/sicherung-jetzt
```

Restore:

1. Switch off “Self Heal” and “Auto-Sync” for the application in Argo CD.
2. Stop the app: `kubectl -n docsif14 scale deployment docsif14-app --replicas=0`
3. In a helper pod that mounts both storages, copy the desired file over `/data/docsi.db`. Keep the old one under a
   different name first. Delete an existing `/data/docsi.db-journal`.
4. Switch “Auto-Sync” on again. Argo CD starts the app.

The database also contains the access keys for GitLab and GitHub and the code read last. Protect the backups accordingly.

## Back to an older version

Enter the previous `image.tag` in `values-prod.yaml` and, if needed, restore the backup from before the update.
Exactly one pod runs at any time. The app is therefore briefly not reachable during an update.
