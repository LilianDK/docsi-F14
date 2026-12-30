#!/usr/bin/env bash
# Startet das Image so streng wie im Cluster und prüft es: bash tools/image_pruefen.sh <Image>
set -euo pipefail
image=$1 name=docsi-pruefung-$$ port=${PORT:-18770}
trap 'docker rm -f "$name" "${name%-2}" >/dev/null 2>&1 || true' EXIT
hart=(--read-only --cap-drop ALL --security-opt no-new-privileges)
fehler() { echo "FEHLER: $1"; docker logs "$name" 2>&1 | tail -40 || true; exit 1; }

nutzer=$(docker image inspect -f '{{.Config.User}}' "$image")
case "$nutzer" in ""|0|0:*|root*) fehler "Das Image läuft als root." ;; esac
# pip bringt die gehärtete Grundlage selbst mit
for programm in "sh -c :" "bash -c :" "apt-get --version"; do
  read -r befehl argumente <<<"$programm"
  if docker run --rm --entrypoint "$befehl" "$image" $argumente >/dev/null 2>&1; then fehler "$befehl ist im Image."; fi
done

starten() {   # Name, Benutzer
  docker run -d --name "$1" "${hart[@]}" --user "$2" --tmpfs /tmp --tmpfs "/data:mode=1777" -p "$port:8000" "$image" >/dev/null
  for _ in $(seq 60); do curl -fsS "http://127.0.0.1:$port/healthz" && echo && return 0; sleep 1; done
  return 1
}
starten "$name" "$nutzer" || fehler "Keine Antwort als $nutzer."
curl -fsS "http://127.0.0.1:$port/" | grep -qi "<html" || fehler "Die Startseite fehlt."
docker exec -i "$name" python - <<'PY' || fehler "Mitgelieferte Projekte sind unvollständig."
import json, pathlib, sqlite3
soll = {json.loads(p.read_text(encoding="utf-8"))["name"] for p in pathlib.Path("/srv/projekte").glob("*/projekt.json")}
ist = {r[0] for r in sqlite3.connect("/data/docsi.db").execute("SELECT name FROM projects")}
print("Projekte:", ", ".join(sorted(ist)))
assert soll <= ist, soll - ist
PY
docker exec "$name" python backup.py /data/docsi.db /data/sicherung 2 || fehler "Die Sicherung schlägt fehl."
docker rm -f "$name" >/dev/null; name=$name-2
starten "$name" 10001:10001 || fehler "Keine Antwort als 10001 (Benutzer im Helm-Chart)."
echo "Das Image läuft als $nutzer und als 10001, ohne Shell und mit schreibgeschütztem Dateisystem."
