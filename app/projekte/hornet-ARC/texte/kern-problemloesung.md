**Das Sprachmodell ist im Container nicht erreichbar**

Im Container zeigt `localhost` auf den Container selbst. Nutzen Sie `host.docker.internal`.

**Das Modell fehlt**

`/api/llm-status` nennt die verfügbaren Modelle. Tragen Sie einen dieser Namen bei `HORNET_LLM_MODEL` ein.

**Lange Dokumente werden nur teilweise ausgelesen**

Das Kontextfenster ist zu klein. Setzen Sie bei Ollama `OLLAMA_CONTEXT_LENGTH=16384`.

**Die erste Korrektur dauert lange**

Das Modell wird erst geladen. Mit `OLLAMA_KEEP_ALIVE=30m` bleibt es länger im Speicher.

**Unter einem Unterpfad fehlen Bilder und Stile**

Setzen Sie `HORNET_ROOT_PATH` oder im Cluster `basePath`.

**Langfuse zeigt keine Aufrufe**

Alle drei Werte müssen gesetzt sein.

**Im Container fehlen Referenzen aus dem Start ohne Docker**

Beide Wege nutzen eigene Datenbanken. Übertragen Sie die Referenzen mit Export und Import.
