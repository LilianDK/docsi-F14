## kern-komponenten
Das Diagramm zeigt, wie die Bausteine zusammenhängen. Gestrichelte Linien sind optional.

```mermaid
flowchart TB
    accTitle: Komponenten von docsi-F14
    accDescr: Eine Person arbeitet im Browser. Der Browser spricht mit dem Server von docsi-F14. Der Server speichert in einer SQLite-Datei und fragt ein internes Sprachmodell und ein Embedding-Modell. Optional schickt bloodhound Ergebnisse, und Langfuse bekommt Messwerte.
    person([Person]) --> browser[Browser<br/>Oberfläche ohne Framework]
    subgraph docsi [docsi-F14]
        server[Server<br/>FastAPI]
        rechte[Rechte je Konto<br/>und Buch]
        hilfe[Schreibhilfe<br/>und Eingang]
        daten[(SQLite-Datei)]
        server --> rechte
        rechte --> daten
        server --> hilfe
    end
    subgraph intern [Interne Infrastruktur]
        modell[Sprachmodell]
        vektor[Embedding-Modell]
    end
    browser --> server
    server --> modell
    hilfe --> vektor
    bloodhound[bloodhound] -. Ergebnisse .-> server
    server -. Messwerte .-> langfuse[Langfuse]
```

## kern-schnittstellen
So läuft eine Frage an ein Buch durch die Schnittstellen.

```mermaid
sequenceDiagram
    accTitle: Ablauf von „Buch fragen“
    accDescr: Eine Person stellt eine Frage. Der Browser schickt sie an den Server. Der Server prüft das Recht am Buch, liest nur dieses Buch und fragt damit das Sprachmodell. Die Antwort nennt die Abschnitte, auf die sie sich stützt.
    actor P as Person
    participant B as Browser
    participant S as Server
    participant D as SQLite
    participant K as Sprachmodell
    P->>B: Frage schreiben
    B->>S: Frage an ein Buch
    S->>D: Recht am Buch prüfen
    alt Kein Recht
        S-->>B: Nicht gefunden
    else Recht vorhanden
        S->>D: Nur dieses Buch lesen
        S->>K: Passende Abschnitte und Frage
        K-->>S: Antwort
        S-->>B: Antwort mit Abschnitten
        B-->>P: Antwort zum Prüfen
    end
```

## kern-datenschnittstellen
Ein Ergebnis aus bloodhound ändert nie von selbst einen Text. Am Ende entscheidet immer eine Person.

```mermaid
flowchart LR
    accTitle: Vom Ergebnis einer Besprechung zur Dokumentation
    accDescr: bloodhound schickt ein Ergebnis mit einem Schlüssel. docsi legt es im Eingang ab und sucht betroffene Stellen. Eine Person entscheidet: in den Text übernehmen oder ablehnen. Der Verweis auf die Besprechung bleibt in der Working Version und kommt nie in ein Release.
    b([bloodhound]) --> e[Eingang]
    e --> s[Betroffene<br/>Stellen suchen]
    s --> k{Person<br/>entscheidet}
    k -- übernehmen --> t[Text in der<br/>Working Version]
    k -- ablehnen --> a([Abgelehnt])
    t --> r([Release<br/>ohne Verweis])
```

## kern-entitaeten
Die wichtigsten Objekte und ihre Beziehungen:

```mermaid
erDiagram
    accTitle: Datenmodell von docsi-F14
    accDescr: Ein Projekt enthält Abschnitte, Releases und Rechte. Ein Abschnitt hat beliebig viele Kommentare, ein Kommentar kann Antworten haben. Ein Release friert ein Buch eines Projekts ein. Ein Konto schreibt Kommentare und hat Rechte an Büchern.
    PROJEKT ||--o{ ABSCHNITT : "enthält"
    PROJEKT ||--o{ RELEASE : "hat"
    PROJEKT ||--o{ ZUGRIFF : "regelt"
    ABSCHNITT ||--o{ KOMMENTAR : "hat"
    KOMMENTAR |o--o{ KOMMENTAR : "Antwort auf"
    KONTO ||--o{ KOMMENTAR : "schreibt"
    KONTO ||--o{ ZUGRIFF : "bekommt"
    ABSCHNITT {
        text id
        text title
        text text
        int rev
    }
    RELEASE {
        text id
        text book
        int n
        json content
    }
    KOMMENTAR {
        text id
        text topic
        text quote
    }
    ZUGRIFF {
        text book
        int level
    }
```

## kern-arch-ueberblick
Vom ersten Text bis zum Release:

```mermaid
flowchart LR
    accTitle: Vom Schreiben zum Release
    accDescr: In der Working Version schreiben und kommentieren mehrere Personen. Vor dem Release zeigt docsi den Vergleich mit dem letzten Release. Danach wird der Stand eingefroren und lässt sich als PDF weitergeben. Eine interne Prüfung auf Widersprüche vor dem Vergleich ist geplant.
    w[Working Version<br/>schreiben und<br/>kommentieren] --> v[Vergleich mit dem<br/>letzten Release]
    w -.-> p[Geplant: Prüfung<br/>auf Widersprüche]
    p -.-> v
    v --> f{In Ordnung?}
    f -- nein --> w
    f -- ja --> r[Release einfrieren]
    r --> d([Lesen oder<br/>als PDF weitergeben])
```

## endnutzer-grundlagen
So arbeiten Sie mit einem Buch:

```mermaid
flowchart LR
    accTitle: Arbeiten mit einem Buch
    accDescr: Sie öffnen ein Buch und lesen ein Kapitel. Bei einer Frage nutzen Sie „Buch fragen“. Fällt Ihnen etwas auf, markieren Sie die Stelle und kommentieren sie. Wer schreiben darf, ändert den Text oder antwortet.
    a([Buch öffnen]) --> l[Kapitel lesen]
    l --> q{Was brauchen Sie?}
    q -- eine Antwort --> f[Buch fragen]
    q -- eine Änderung --> m[Stelle markieren<br/>und kommentieren]
    f --> l
    m --> s[Autor ändert den Text<br/>oder antwortet]
    s --> l
```

## kern-installation
So ist docsi-F14 im Cluster aufgebaut. Das Chart dafür liegt im Projekt unter `charts/docsif14`. Gestrichelt ist, was freiwillig ist.

```bild
datei: cluster.svg
titel: Betrieb im Cluster
beschreibung: Der Browser erreicht über einen Ingress mit TLS den App-Pod von docsi-F14 im Namespace docsif14. Der Pod speichert in einer SQLite-Datei auf einem Volume. Eine tägliche Sicherung liest diese Datei und schreibt auf ein zweites Volume. Der Pod fragt das interne Sprachmodell und schickt optional Messwerte an Langfuse. Argo CD liest das Chart aus dem privaten GitHub-Repository und rollt die App aus. GitHub baut das Image für Docker Hub.
```
