# mbz-check – mebis-Kurse mit KI sicher erstellen

Viele Lehrkräfte lassen sich von einer KI (z. B. Claude oder ChatGPT) Moodle-Kurse als Kurssicherung (.mbz)
erstellen und stellen sie in mebis wieder her. Solche Dateien lassen sich oft ohne Fehlermeldung wiederherstellen
und sind trotzdem fehlerhaft: KI-Feedback kommt nie bei den Schülerinnen und Schülern an, Lückentextfragen lassen
sich nicht bewerten oder Badges können nie verliehen werden.

mbz-check hilft auf drei Wegen:

| Weg | Für wen | Was er leistet |
|---|---|---|
| 1. Prompt kopieren | alle | Die KI kennt mebis und die wichtigsten Regeln. Die Prüfung ist nur eine Checkliste. |
| 2. Claude-Skill | Claude Pro, Max, Team oder Enterprise | Claude prüft jede .mbz mit einem Prüfskript, repariert eindeutige Fehler und baut neue Kurse aus einer geprüften Vorlage. |
| 3. Selbst prüfen | wer Python installiert hat | `python3 validate_mbz.py kurs.mbz` |

## 1. Prompt kopieren

1. [prompt_kurz.md](prompt_kurz.md) öffnen und den Text zwischen den beiden Linien kopieren.
2. In den KI-Chat einfügen und darunter die eigene Aufgabe schreiben, z. B. „Erstelle einen Kurs zum Thema …“
   oder „Prüfe die angehängte .mbz“.
3. Wenn möglich zusätzlich [template.mbz](template.mbz) (Download-Knopf) oder eine eigene mebis-Kurssicherung
   hochladen.

## 2. Claude-Skill installieren

Voraussetzung: Claude Pro, Max, Team oder Enterprise mit eingeschalteter Code-Ausführung.

1. [mbz-check-skill.zip](mbz-check-skill.zip) herunterladen (nicht entpacken).
2. In Claude in den Einstellungen den Bereich für Skills öffnen, „Skill hochladen“ wählen, die Zip-Datei auswählen
   und den Skill einschalten.
3. Im Chat eine .mbz hochladen und „Bitte prüfen“ schreiben – oder den gewünschten Kurs beschreiben.

## 3. Selbst prüfen

Python 3.11 oder neuer genügt, weitere Pakete sind nicht nötig. Projekt herunterladen (Code → Download ZIP),
entpacken und im Ordner ausführen:

```
python3 validate_mbz.py meinkurs.mbz
```

Fehler müssen vor dem Wiederherstellen behoben werden, Warnungen bitte prüfen.
Exit-Code: 0 = keine Fehler, 1 = Fehler gefunden, 2 = Datei nicht lesbar.

## Was geprüft wird

| Bereich | Beispiele |
|---|---|
| Struktur (STR) | Archiv richtig gepackt, XML gültig, IDs und Dateien vollständig, keine Nutzerdaten |
| Plugins (WL) | nur Aktivitäten, Blöcke, Kursformate, Fragetypen und Voraussetzungen, die es in mebis gibt |
| Aufgabe (ASG) | KI-Feedback richtig eingerichtet und für Schülerinnen und Schüler sichtbar |
| Fragen (QB) | Zahlenantworten und Lückentexte bewertbar, Bestehensgrenze gesetzt |
| Voraussetzungen (AVL) | Bedingungen gültig und erfüllbar, Aktivitätsabschluss eingerichtet |
| Badges (BDG) | Badges verweisen auf vorhandene Aktivitäten; Hinweis zum Aktivieren nach dem Wiederherstellen |

Alle Regeln mit Lösung stehen in [prompt_kurz.md](prompt_kurz.md).

## Wichtig

- Die Prüfung findet bekannte Fehler, garantiert aber keinen fehlerfreien Kurs. Den wiederhergestellten Kurs bitte
  einmal aus Sicht einer Schülerin oder eines Schülers ansehen.
- Keine personenbezogenen Daten in KI-Chats hochladen: Kurssicherungen immer ohne Nutzerdaten erstellen.

## Für Entwicklerinnen und Entwickler

- Tests: `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/pytest`
- Plugin-Liste und Vorlage aus einer Moodle-5.2-Umgebung (docker_mbsmoodle_dev) neu erzeugen:
  `moodle/refresh.sh ~/docker_mbsmoodle_dev_502`, danach `python3 build.py` und die Tests.
- Regeln: `mbzcheck/rules.py`; Konzept: `docs/specs/`; Umsetzungspläne: `docs/plans/`.
