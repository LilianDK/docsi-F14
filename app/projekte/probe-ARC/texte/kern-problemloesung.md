**Die KI ist nicht erreichbar**

Prüfen Sie die Adresse, sie endet meist mit `/v1`. In einem Container ist `localhost` der Container selbst. Tragen Sie dort `host.docker.internal` ein.

**Die Auswertung bricht mit „Fehler 504“ ab**

Erhöhen Sie das Zeitlimit der HTTPRoute oder des Gateways. Ein schnelleres Modell hilft ebenfalls.

**Das Sprachmodell übersieht Teile langer Unterlagen**

Setzen Sie bei Ollama `OLLAMA_CONTEXT_LENGTH` auf mindestens 16384 oder verkleinern Sie `LLM_CHUNK_CHARS`.

**Der Chat findet wenig**

Lesen Sie die Statuszeile. Fehlt das Embedding-Modell, führen Sie `ollama pull bge-m3` aus. Prüfen Sie danach die Werte in der Steering-Datei.

**Der Reranker startet nicht**

Er lädt beim Start sein Modell von `huggingface.co`. Ohne diesen Zugang tragen Sie einen eigenen Server ein oder lassen `RERANK_BASE_URL` leer.

**Der Link zum Bericht funktioniert nur auf einem Rechner**

Setzen Sie `PUBLIC_URL` auf die Adresse, unter der andere die App erreichen.

**Kommentare aus Word fehlen**

Sprechblasen in Word liest die App nicht. Speichern Sie die Datei vorher mit Kommentaren als PDF.

**Eine Ausschreibung lässt sich nicht neu auswerten**

Das geht nur, solange sie in der Tabelle der Hauptseite steht. Laden Sie die Unterlagen sonst erneut hoch. Es entsteht ein neues Opportunity File.
