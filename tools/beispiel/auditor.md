## auditor-einleitung
Dieses Buch hilft bei der Prüfung von docsi-F14. Es nennt zu jeder Frage den Nachweis und wo er zu finden ist.

Es gilt für Version {version}. Eine Zertifizierung oder Konformität zu einer Norm behauptet dieses Buch nicht. Die Gliederung folgt ISO/IEC/IEEE 26514:2022.

## auditor-grundlagen
docsi-F14 trennt zwei Zustände:

- Die **Working Version** ist der Arbeitsstand. Berechtigte Personen ändern sie laufend.
- Ein **Release** ist ein eingefrorener Stand. Niemand kann ihn ändern, auch kein Administrator über die App.

Prüfen Sie immer ein Release. Nur dort bleibt der Inhalt gleich.

Jedes Buch hat eigene Rechte. Wer ein Buch nicht sehen darf, findet es auch nicht über Suche, Links oder „Buch fragen“.

## auditor-anleitungen
**Einen Stand prüfen**

1. Öffnen Sie links „Releases“.
2. Wählen Sie das Buch und die Nummer des Release.
3. Lesen Sie vorne die Liste der Änderungen.
4. Laden Sie bei Bedarf das PDF herunter.

**Rechte prüfen**

1. Bitten Sie die Administration um die Seite „Zugriff“ des Projekts.
2. Vergleichen Sie die Rechte mit den Aufgaben der Personen.
3. Halten Sie Abweichungen als Kommentar in diesem Abschnitt fest.

## auditor-referenz
[Tabelle 1]

Tabelle: Prüfpunkte und Nachweise | 34,40,26
| Prüfpunkt | Nachweis in der App | Fundstelle |
| Wer hat einen Stand freigegeben? | Name, Datum und Notiz am Release | Seite „Releases“ |
| Was hat sich geändert? | Liste der Änderungen zum vorherigen Release | Vorne im Release |
| Wer darf ein Buch lesen oder ändern? | Rechte je Konto und Buch | Seite „Zugriff“ |
| Sind offene Punkte sichtbar? | Offene und erledigte Kommentare mit Name und Zeit | Working Version |
| Sind Passwörter geschützt? | Gespeichert wird nur ein scrypt-Hash mit Salz | Quellcode `auth.py` |
| Bleibt ein Release unverändert? | Die Datenbank lehnt Änderungen ab | Quellcode `database.py` |

[Tabelle 2]

Tabelle: Was die App festhält und was nicht | 50,50
| Festgehalten | Nicht festgehalten |
| Letzte Änderung je Abschnitt mit Name und Zeit | Jede einzelne Zwischenfassung eines Abschnitts |
| Jedes Release mit Ersteller und Inhalt | Wer ein Release gelesen hat |
| Kommentare mit Name, Zeit und Status | Der Verlauf von „Buch fragen“ |

## auditor-befehle
[Tabelle 1]

Tabelle: Menüpunkte für die Prüfung | 32,68
| Menüpunkt | Wirkung |
| „Releases“ | Zeigt alle eingefrorenen Stände |
| „PDF herunterladen“ | Speichert das Release als PDF |
| „Sphinx-Projekt“ | Speichert das Release als ZIP für HTML und EPUB |
| „Release fragen“ | Beantwortet Fragen nur aus diesem Release |

## auditor-problemloesung
**Ein Buch fehlt in der Leiste**

Ihr Konto hat dafür kein Recht. Bitten Sie die Administration um das Recht „Releases lesen“ oder „Lesen und kommentieren“.

**Zwei Releases zeigen denselben Text**

Lesen Sie die Liste der Änderungen. Auch ein neues Deckblatt zählt als Änderung.

## auditor-fehlermeldungen
[Tabelle 1]

Tabelle: Meldungen | 50,50
| Meldung | Was zu tun ist |
| „Dieses Release gibt es nicht.“ | Prüfen Sie den Link oder fragen Sie nach Ihrem Zugriff |
| „Für Ihr Konto ist noch kein Projekt freigegeben. Bitte wenden Sie sich an die Verwaltung.“ | Bitten Sie die Administration um Zugriff |

## auditor-faq
**Gehen Inhalte an einen Dienst außerhalb des Hauses?**

Die App spricht nur mit den eingestellten Adressen. Prüfen Sie dazu `LLM_BASE_URL`, `LLM_EMBED_BASE_URL` und `LANGFUSE_BASE_URL`.

**Kann ein Administrator ein Release nachträglich ändern?**

Über die App nicht. Wer Zugriff auf den Server hat, könnte die Datenbankdatei austauschen. Der Schutz des Servers gehört deshalb zur Prüfung.

**Schreibt die KI von selbst in die Dokumentation?**

Nein. Die KI schlägt vor. Eine Person entscheidet, was gespeichert wird.

## auditor-glossar
[Tabelle 1]

Tabelle: Begriffe | 26,74
| Begriff | Erklärung |
| Release | Eingefrorener Stand eines Buchs mit Nummer, Datum und Notiz |
| Working Version | Arbeitsstand, der sich laufend ändert |
| Zielgruppe | Personen, für die ein Buch geschrieben ist |
| Einfrieren | Ein Release erstellen |
| scrypt | Rechenverfahren, das Passwörter in nicht umkehrbare Werte umwandelt |
