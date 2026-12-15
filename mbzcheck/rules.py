"""Catalogue of all rules: the single source of truth for validator, prompt and Skill."""

from __future__ import annotations

from dataclasses import dataclass

RULES_VERSION = "1"


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    group: str
    title: str
    fix: str


_RULES = [
    Rule("STR-01", "error", "Struktur", "Die Sicherungsdatei ist falsch gepackt.",
         "moodle_backup.xml muss direkt auf oberster Ebene des Archivs liegen, nicht in einem Unterordner. "
         "Als .tar.gz oder .zip packen und mit der Endung .mbz speichern."),
    Rule("STR-02", "error", "Struktur", "Eine XML-Datei ist fehlerhaft.",
         "Die genannte Datei ist kein gültiges XML (z. B. fehlendes schließendes Tag oder ein ungeschütztes & oder <). "
         "Datei korrigieren oder neu erzeugen lassen."),
    Rule("STR-03", "error", "Struktur", "Das ist keine Moodle-Kurssicherung.",
         "In moodle_backup.xml muss <type>course</type> und <format>moodle2</format> stehen. "
         "Am besten von einer echten mebis-Kurssicherung ausgehen."),
    Rule("STR-04", "error", "Struktur", "Inhaltsverzeichnis und Ordner passen nicht zusammen.",
         "Jede Aktivität und jeder Abschnitt aus moodle_backup.xml braucht einen eigenen Ordner mit allen Pflichtdateien "
         "– und jeder Ordner einen Eintrag in moodle_backup.xml."),
    Rule("STR-05", "error", "Struktur", "IDs passen nicht zusammen.",
         "Die ID im Ordnernamen, in module.xml bzw. section.xml und in moodle_backup.xml muss gleich sein. "
         "Die Liste <sequence> eines Abschnitts muss genau seine Aktivitäten enthalten."),
    Rule("STR-06", "error", "Struktur", "Dateiverweise sind unvollständig.",
         "Jede Datei in files.xml braucht ihren Inhalt unter files/<erste zwei Zeichen>/<contenthash>, "
         "und jede in inforef.xml genannte Datei-ID muss in files.xml stehen."),
    Rule("STR-07", "warning", "Struktur", "Die Sicherung enthält Nutzerdaten.",
         "Für einen neuen Kurs ohne Teilnehmende sichern (Einstellung „Nutzer/innen einbeziehen“ aus)."),
    Rule("STR-08", "warning", "Struktur", "Die Sicherung stammt aus einer neueren Moodle-Version als mebis.",
         "mebis läuft mit Moodle 5.2. Neuere Sicherungen lassen sich oft nur fehlerhaft wiederherstellen. "
         "Von einer mebis-Kurssicherung ausgehen."),
    Rule("WL-01", "error", "Plugins", "Diesen Aktivitätstyp gibt es in mebis nicht.",
         "Die Aktivität durch einen in mebis verfügbaren Aktivitätstyp ersetzen."),
    Rule("WL-02", "error", "Plugins", "Diesen Blocktyp gibt es in mebis nicht.",
         "Block entfernen – er würde beim Wiederherstellen ohne Hinweis weggelassen."),
    Rule("WL-03", "error", "Plugins", "Dieses Kursformat gibt es in mebis nicht.",
         "Ein in mebis verfügbares Kursformat eintragen, z. B. topics."),
    Rule("WL-04", "error", "Plugins", "Diesen Abgabe- oder Feedbacktyp gibt es in mebis nicht.",
         "In der Aufgabe nur verfügbare Abgabe- und Feedbacktypen aktivieren, z. B. onlinetext, file, comments oder aif."),
    Rule("WL-05", "error", "Plugins", "Diesen Voraussetzungstyp gibt es in mebis nicht.",
         "Nur verfügbare Voraussetzungen verwenden, z. B. completion, date, grade oder group."),
    Rule("WL-06", "warning", "Plugins", "Die Plugin-Version ist neuer als in mebis.",
         "Einstellungen aus neueren Versionen können beim Wiederherstellen verloren gehen. "
         "Die Aktivität nach dem Wiederherstellen prüfen."),
    Rule("WL-07", "error", "Plugins", "Diesen Fragetyp gibt es in mebis nicht.",
         "Die Frage in einen in mebis verfügbaren Fragetyp umwandeln."),
    Rule("ASG-01", "error", "Aufgabe", "Abgabe- oder Feedbacktyp ohne Eintrag „enabled“.",
         "Für jeden verwendeten Typ einen plugin_config-Eintrag mit name=enabled und value 1 oder 0 anlegen."),
    Rule("ASG-02", "error", "Aufgabe", "Bewertete Aufgabe ohne Eintrag in der Bewertungsübersicht.",
         "In grades.xml der Aufgabe einen grade_item mit itemmodule=assign und itemnumber=0 anlegen. "
         "Ohne ihn sehen Schülerinnen und Schüler weder Bewertung noch Feedback."),
    Rule("ASG-03", "warning", "Aufgabe", "Die Bewertung der Aufgabe ist verborgen.",
         "Schülerinnen und Schüler sehen Bewertung und Feedback erst, wenn die Bewertung sichtbar ist (grade_item hidden=0)."),
    Rule("ASG-04", "error", "Aufgabe", "KI-Feedback ohne Prompt oder ohne Einstellung „automatisch erzeugen“.",
         "Für assignfeedback/aif die plugin_config-Einträge prompt (nicht leer) und autogenerate (0 oder 1) anlegen."),
    Rule("ASG-05", "error", "Aufgabe", "KI-Feedback ohne Texteingabe oder Dateiabgabe.",
         "Texteingabe (onlinetext) oder Dateiabgabe (file) aktivieren – nur diese Abgaben liest das KI-Feedback."),
    Rule("ASG-06", "warning", "Aufgabe", "KI-Feedback mit Bewertungsworkflow: sichtbar erst nach Freigabe.",
         "Für sofortiges Feedback (Übungsmodus) markingworkflow=0 setzen. Mit Workflow muss die Lehrkraft "
         "jede Bewertung auf „Freigegeben“ setzen, sonst sehen Schülerinnen und Schüler nichts."),
    Rule("ASG-07", "warning", "Aufgabe", "KI-Feedback erst nach Klick auf „Abgabe einreichen“.",
         "Bei submissiondrafts=1 entsteht das Feedback erst nach dem endgültigen Einreichen. "
         "Für Feedback schon beim Speichern submissiondrafts=0 setzen."),
    Rule("ASG-08", "warning", "Aufgabe", "Rubrik-Übernahme ohne Bewertungsworkflow oder ohne Rubrik.",
         "applyrubricgrades wirkt nur mit markingworkflow=1 und einer Rubrik in grading.xml."),
    Rule("ASG-09", "warning", "Aufgabe", "Termine der Aufgabe sind widersprüchlich oder vergangen.",
         "Reihenfolge: Abgabebeginn ≤ Fälligkeit ≤ letzte Abgabemöglichkeit, Bewertungsfrist ≥ Fälligkeit. "
         "Termine in die Zukunft legen oder auf 0 (aus) setzen."),
    Rule("QB-01", "error", "Fragen", "Eine Zahlenantwort ist keine Zahl.",
         "Als Antwort nur die Zahl eintragen (Punkt als Dezimaltrenner); die Toleranz gehört in "
         "numerical_record/tolerance. Beispiel {1:NUMERICAL:=5:0}: Antwort 5, Toleranz 0. "
         "Sonst bricht die Bewertung ab, sobald Schülerinnen und Schüler antworten."),
    Rule("QB-02", "error", "Fragen", "Lückentext-Frage passt nicht zu ihren gespeicherten Lücken.",
         "Die gespeicherten Teilfragen müssen genau dem entsprechen, was Moodle aus dem Lückentext erzeugt. "
         "In mebis die Frage öffnen und ohne Änderung speichern – dann baut Moodle die Lücken neu."),
    Rule("QB-03", "error", "Fragen", "Ein Test verweist auf eine fehlende Frage.",
         "Jede Frage im Test braucht einen question_bank_entry mit dieser ID in questions.xml."),
    Rule("QB-04", "error", "Fragen", "Test mit Abschluss „Bestehensgrenze erreicht“, aber ohne gültige Bestehensgrenze.",
         "In grades.xml gradepass größer als 0 und höchstens grademax setzen."),
    Rule("AVL-01", "error", "Voraussetzungen", "Eine Voraussetzung ist kein gültiges JSON.",
         'Format: {"op":"&","c":[…],"showc":[…]}. Bei op & oder !| braucht es showc '
         "(ein true/false je Bedingung), sonst show."),
    Rule("AVL-02", "error", "Voraussetzungen", "Eine Voraussetzung verweist auf etwas, das nicht im Kurs ist.",
         "Aktivitäts-, Bewertungs-, Gruppen- und Gruppierungs-IDs müssen in der Sicherung vorhanden sein."),
    Rule("AVL-03", "error", "Voraussetzungen", "Voraussetzung „Aktivitätsabschluss“ ohne eingerichteten Abschluss.",
         "Bei der Zielaktivität die Abschlussverfolgung einschalten (completion 1 oder 2) "
         "und im Kurs enablecompletion=1 setzen."),
    Rule("AVL-04", "error", "Voraussetzungen", "Automatischer Abschluss ohne Bedingung.",
         "Bei completion=2 mindestens eine Bedingung setzen, z. B. completionview=1, completionsubmit=1 "
         "oder eine Bewertungsbedingung."),
    Rule("AVL-05", "warning", "Voraussetzungen", "Eine Voraussetzung kann nie erfüllt werden.",
         "Zum Beispiel liegt ein „bis“-Datum in der Vergangenheit oder eine Bewertungsbedingung "
         "bezieht sich auf eine Aktivität ohne Punkte. Bedingung anpassen."),
    Rule("BDG-01", "error", "Badges", "Ein Badge verweist auf eine Aktivität, die nicht im Kurs ist.",
         "Der Badge kann so nie verliehen werden. In den Badge-Kriterien die richtige Aktivität auswählen "
         "(in der Datei: Modul-ID einer vorhandenen Aktivität eintragen)."),
    Rule("BDG-02", "error", "Badges", "Die Badge-Aktivität hat keine passende Abschlussverfolgung.",
         "Die Zielaktivität braucht eine Abschlussverfolgung; bei „Bestehensgrenze erreicht“ zusätzlich "
         "eine Bestehensgrenze größer als 0."),
    Rule("BDG-03", "warning", "Badges", "Badges sind nach dem Wiederherstellen deaktiviert.",
         "Nach dem Wiederherstellen unter Kurs → Badges jeden Badge prüfen und „Zugriff aktivieren“ wählen."),
    Rule("BDG-04", "warning", "Badges", "Dieses Badge-Kriterium ist für Kurs-Badges in mebis nicht verfügbar.",
         "Nur Kriterien wie Aktivitätsabschluss, Kursabschluss, manuelle Vergabe oder andere Badges verwenden."),
]

RULES: dict[str, Rule] = {rule.id: rule for rule in _RULES}
