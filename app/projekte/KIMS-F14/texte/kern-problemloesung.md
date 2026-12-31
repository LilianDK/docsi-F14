**Die Anmeldung klappt nicht**

Portal und KIMS müssen auf derselben Domain liegen, sonst kommt das Cookie nicht an. Prüfen Sie `PORTAL_URL` und `PORTAL_PUBLIC_URL`.

**Die Knöpfe zum Erzeugen sind gesperrt**

`LLM_BASE_URL` ist leer. Tragen Sie die Adresse des Servers ein und starten Sie die App neu.

**Ein Admin kann nicht exportieren**

Das Recht „Exportieren“ hat auch der Admin erst nach Freigabe. Setzen Sie es in der Verwaltung unter „Rollen und Rechte“ und laden Sie die Seite neu.

**Eine Änderung wird nicht gespeichert**

Lässt sich das Änderungsprotokoll nicht schreiben, speichert KIMS die Änderung nicht. Prüfen Sie freien Platz und Rechte am Ordner der Log-Datenbank.

**Ein Paket zeigt keine Sicherheitslücken**

Ohne SBOM oder ohne genaue Version kann KIMS nichts abgleichen. Die Seite „Pakete“ nennt die betroffenen Anwendungen.
