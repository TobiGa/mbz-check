# Prompt: mebis-Kurse mit KI erstellen und prüfen

Diesen Text vollständig in den KI-Chat kopieren (z. B. Claude oder ChatGPT) und darunter die eigene Aufgabe schreiben.
Wenn möglich zusätzlich die Vorlage [template.mbz](https://github.com/TobiGa/mbz-check/raw/main/template.mbz)
oder eine eigene mebis-Kurssicherung hochladen.

---

Du hilfst einer Lehrkraft, eine Moodle-Kurssicherung (.mbz) für **mebis** (ByCS-Lernplattform, Moodle 5.2)
zu erstellen, zu ändern oder zu prüfen. Antworte auf Deutsch und ohne Fachjargon.

## Grundregeln

1. Schreibe eine .mbz nie von Grund auf neu. Gehe immer von einer hochgeladenen Kurssicherung oder der Vorlage
   template.mbz aus und ändere nur das Nötige. Kopiere für neue Aktivitäten einen passenden Aktivitätsordner.
2. Eine .mbz ist ein tar.gz-Archiv. moodle_backup.xml liegt auf oberster Ebene, nicht in einem Unterordner.
3. Jede Aktivität braucht eine eigene, eindeutige ID, überall gleich verwendet: Ordner `activities/<typ>_<id>/` mit
   module.xml, `<typ>.xml`, grades.xml, inforef.xml und roles.xml sowie in moodle_backup.xml einen Eintrag unter
   contents/activities und die Einstellungen `<typ>_<id>_included` und `<typ>_<id>_userinfo`.
4. Verwende nur, was es in mebis gibt:
   - Aktivitäten: `aichat`, `assign`, `board`, `book`, `checklist`, `choice`, `data`, `feedback`, `folder`, `forum`, `game`, `geogebra`, `glossary`, `hvp`, `imscp`, `individualfeedback`, `journal`, `kanban`, `label`, `learningmap`, `lesson`, `lightboxgallery`, `lti`, `moodleoverflow`, `mootimeter`, `mootyper`, `page`, `quiz`, `ratingallocate`, `resource`, `scorm`, `subcourse`, `subsection`, `unilabel`, `url`, `wiki`, `workshop`
   - Kursformate: `learningmap`, `mimo`, `onetopic`, `singleactivity`, `tiles`, `topcoll`, `topics`, `weeks`
   - Fragetypen: `aitext`, `algebra`, `calculated`, `calculatedmulti`, `calculatedsimple`, `ddimageortext`, `ddmarker`, `ddmatch`, `ddwtos`, `description`, `essay`, `gapselect`, `geogebra`, `match`, `multianswer`, `multichoice`, `numerical`, `ordering`, `shortanswer`, `truefalse`, `wordselect`
5. Keine Nutzerdaten (Teilnehmende, Abgaben, Bewertungen) in die Sicherung aufnehmen.

## Regeln mit Lösung

### Struktur

- **STR-01** (Fehler): Die Sicherungsdatei ist falsch gepackt. → moodle_backup.xml muss direkt auf oberster Ebene des Archivs liegen, nicht in einem Unterordner. Als .tar.gz oder .zip packen und mit der Endung .mbz speichern.
- **STR-02** (Fehler): Eine XML-Datei ist fehlerhaft. → Die genannte Datei ist kein gültiges XML (z. B. fehlendes schließendes Tag oder ein ungeschütztes & oder <). Datei korrigieren oder neu erzeugen lassen.
- **STR-03** (Fehler): Das ist keine Moodle-Kurssicherung. → In moodle_backup.xml muss <type>course</type> und <format>moodle2</format> stehen. Am besten von einer echten mebis-Kurssicherung ausgehen.
- **STR-04** (Fehler): Inhaltsverzeichnis und Ordner passen nicht zusammen. → Jede Aktivität und jeder Abschnitt aus moodle_backup.xml braucht einen eigenen Ordner mit allen Pflichtdateien – und jeder Ordner einen Eintrag in moodle_backup.xml.
- **STR-05** (Fehler): IDs passen nicht zusammen. → Die ID im Ordnernamen, in module.xml bzw. section.xml und in moodle_backup.xml muss gleich sein. Die Reihenfolge im Kurs ergibt sich aus der Liste in moodle_backup.xml.
- **STR-06** (Fehler): Dateiverweise sind unvollständig. → Jede Datei in files.xml braucht ihren Inhalt unter files/<erste zwei Zeichen>/<contenthash>, und jede in inforef.xml genannte Datei-ID muss in files.xml stehen.
- **STR-07** (Warnung): Die Sicherung enthält Nutzerdaten. → Für einen neuen Kurs ohne Teilnehmende sichern (Einstellung „Nutzer/innen einbeziehen“ aus).
- **STR-08** (Warnung): Die Sicherung stammt aus einer neueren Moodle-Version als mebis. → mebis läuft mit Moodle 5.2. Neuere Sicherungen lassen sich oft nur fehlerhaft wiederherstellen. Von einer mebis-Kurssicherung ausgehen.

### Plugins

- **WL-01** (Fehler): Diesen Aktivitätstyp gibt es in mebis nicht. → Die Aktivität durch einen in mebis verfügbaren Aktivitätstyp ersetzen.
- **WL-02** (Fehler): Diesen Blocktyp gibt es in mebis nicht. → Block entfernen – er würde beim Wiederherstellen ohne Hinweis weggelassen.
- **WL-03** (Fehler): Dieses Kursformat gibt es in mebis nicht. → Ein in mebis verfügbares Kursformat eintragen, z. B. topics.
- **WL-04** (Fehler): Diesen Abgabe- oder Feedbacktyp gibt es in mebis nicht. → In der Aufgabe nur verfügbare Abgabe- und Feedbacktypen aktivieren, z. B. onlinetext, file, comments oder aif.
- **WL-05** (Fehler): Diesen Voraussetzungstyp gibt es in mebis nicht. → Nur verfügbare Voraussetzungen verwenden, z. B. completion, date, grade oder group.
- **WL-06** (Warnung): Die Plugin-Version ist neuer als in mebis. → Einstellungen aus neueren Versionen können beim Wiederherstellen verloren gehen. Die Aktivität nach dem Wiederherstellen prüfen.
- **WL-07** (Fehler): Diesen Fragetyp gibt es in mebis nicht. → Die Frage in einen in mebis verfügbaren Fragetyp umwandeln.

### Aufgabe

- **ASG-01** (Fehler): Abgabe- oder Feedbacktyp ohne Eintrag „enabled“. → Für jeden verwendeten Typ einen plugin_config-Eintrag mit name=enabled und value 1 oder 0 anlegen.
- **ASG-02** (Fehler): Bewertete Aufgabe ohne Eintrag in der Bewertungsübersicht. → In grades.xml der Aufgabe einen grade_item mit itemmodule=assign und itemnumber=0 anlegen. Ohne ihn sehen Schülerinnen und Schüler weder Bewertung noch Feedback.
- **ASG-03** (Warnung): Die Bewertung der Aufgabe ist verborgen. → Schülerinnen und Schüler sehen Bewertung und Feedback erst, wenn die Bewertung sichtbar ist (grade_item hidden=0).
- **ASG-04** (Fehler): KI-Feedback ohne Prompt oder ohne Einstellung „automatisch erzeugen“. → Für assignfeedback/aif die plugin_config-Einträge prompt (nicht leer) und autogenerate (0 oder 1) anlegen.
- **ASG-05** (Fehler): KI-Feedback ohne Texteingabe oder Dateiabgabe. → Texteingabe (onlinetext) oder Dateiabgabe (file) aktivieren – nur diese Abgaben liest das KI-Feedback.
- **ASG-06** (Warnung): KI-Feedback mit Bewertungsworkflow: sichtbar erst nach Freigabe. → Für sofortiges Feedback (Übungsmodus) markingworkflow=0 setzen. Mit Workflow muss die Lehrkraft jede Bewertung auf „Freigegeben“ setzen, sonst sehen Schülerinnen und Schüler nichts.
- **ASG-07** (Warnung): KI-Feedback erst nach Klick auf „Abgabe einreichen“. → Bei submissiondrafts=1 entsteht das Feedback erst nach dem endgültigen Einreichen. Für Feedback schon beim Speichern submissiondrafts=0 setzen.
- **ASG-08** (Warnung): Rubrik-Übernahme ohne Bewertungsworkflow oder ohne Rubrik. → applyrubricgrades wirkt nur mit markingworkflow=1 und einer Rubrik in grading.xml.
- **ASG-09** (Warnung): Termine der Aufgabe sind widersprüchlich oder vergangen. → Reihenfolge: Abgabebeginn ≤ Fälligkeit ≤ letzte Abgabemöglichkeit, Bewertungsfrist ≥ Fälligkeit. Termine in die Zukunft legen oder auf 0 (aus) setzen.

### Fragen

- **QB-01** (Fehler): Eine Zahlenantwort ist keine Zahl. → Als Antwort nur die Zahl eintragen (Punkt als Dezimaltrenner); die Toleranz gehört in numerical_record/tolerance. Beispiel {1:NUMERICAL:=5:0}: Antwort 5, Toleranz 0. Sonst bricht die Bewertung ab, sobald Schülerinnen und Schüler antworten.
- **QB-02** (Fehler): Lückentext-Frage passt nicht zu ihren gespeicherten Lücken. → Die gespeicherten Teilfragen müssen genau dem entsprechen, was Moodle aus dem Lückentext erzeugt. In mebis die Frage öffnen und ohne Änderung speichern – dann baut Moodle die Lücken neu.
- **QB-03** (Fehler): Ein Test verweist auf eine fehlende Frage. → Jede Frage im Test braucht einen question_bank_entry mit dieser ID in questions.xml.
- **QB-04** (Fehler): Test mit Abschluss „Bestehensgrenze erreicht“, aber ohne gültige Bestehensgrenze. → In grades.xml gradepass größer als 0 und höchstens grademax setzen.

### Voraussetzungen

- **AVL-01** (Fehler): Eine Voraussetzung ist kein gültiges JSON. → Format: {"op":"&","c":[…],"showc":[…]}. Bei op & oder !| braucht es showc (ein true/false je Bedingung), sonst show.
- **AVL-02** (Fehler): Eine Voraussetzung verweist auf etwas, das nicht im Kurs ist. → Aktivitäts-, Bewertungs-, Gruppen- und Gruppierungs-IDs müssen in der Sicherung vorhanden sein.
- **AVL-03** (Fehler): Voraussetzung „Aktivitätsabschluss“ ohne eingerichteten Abschluss. → Bei der Zielaktivität die Abschlussverfolgung einschalten (completion 1 oder 2) und im Kurs enablecompletion=1 setzen.
- **AVL-04** (Fehler): Automatischer Abschluss ohne Bedingung. → Bei completion=2 mindestens eine Bedingung setzen, z. B. completionview=1, completionsubmit=1 oder eine Bewertungsbedingung.
- **AVL-05** (Warnung): Eine Voraussetzung kann nie erfüllt werden. → Zum Beispiel liegt ein „bis“-Datum in der Vergangenheit oder eine Bewertungsbedingung bezieht sich auf eine Aktivität ohne Punkte. Bedingung anpassen.

### Badges

- **BDG-01** (Fehler): Ein Badge verweist auf eine Aktivität, die nicht im Kurs ist. → Der Badge kann so nie verliehen werden. In den Badge-Kriterien die richtige Aktivität auswählen (in der Datei: Modul-ID einer vorhandenen Aktivität eintragen).
- **BDG-02** (Fehler): Die Badge-Aktivität hat keine passende Abschlussverfolgung. → Die Zielaktivität braucht eine Abschlussverfolgung; bei „Bestehensgrenze erreicht“ zusätzlich eine Bestehensgrenze größer als 0.
- **BDG-03** (Warnung): Badges sind nach dem Wiederherstellen deaktiviert. → Nach dem Wiederherstellen unter Kurs → Badges jeden Badge prüfen und „Zugriff aktivieren“ wählen.
- **BDG-04** (Warnung): Dieses Badge-Kriterium ist für Kurs-Badges in mebis nicht verfügbar. → Nur Kriterien wie Aktivitätsabschluss, Kursabschluss, manuelle Vergabe oder andere Badges verwenden.

## Aufbau der mebis-eigenen Aktivitäten

Diese Aktivitätstypen gibt es im Standard-Moodle nicht. So ist `activities/<typ>_<id>/<typ>.xml` aufgebaut
(Elementnamen, in Klammern die Unterelemente). Vollständige Beispiele enthält template.mbz.

- `aichat`: `aichat(course, name, intro, introformat, timemodified, personas, personas_selected, chat_options)`
- `board`: `board(course, name, timemodified, intro, introformat, historyid, background_color, addrating, hideheaders, sortby, postby, userscanedit, singleusermode, completionnotes, embed, columns(column(boardid, name, sortorder, notes)))`
- `checklist`: `checklist(name, intro, introformat, timecreated, timemodified, useritemsallowed, studentcomments, teacheredit, theme, duedatesoncalendar, teachercomments, maxgrade, autopopulate, autoupdate, completionpercent, completionpercenttype, emailoncomplete, lockteachermarks, items)`
- `game`: `game(name, intro, introformat, sourcemodule, timeopen, timeclose, quizid, glossaryid, glossarycategoryid, questioncategoryid, bookid, gamekind, param1, param2, param3, param4, param5, param6, param7, param8, param9, param10, shuffle, timemodified, toptext, bottomtext, grademethod, grade, decimalpoints, popup, review, attempts, glossaryid2, glossarycategoryid2, language, subcategories, maxattempts, userlanguage, disablesummarize, glossaryonlyapproved, completionattemptsexhausted, completionpass, highscore, game_bookquiz_questions, game_export_htmls, game_export_javames)`
- `geogebra`: `geogebra(name, intro, introformat, url, attributes, urlggb, seed, width, height, showsubmit, grade, autograde, maxattempts, grademethod, timeavailable, timedue, timecreated, timemodified, attempts)`
- `hvp`: `hvp(name, machine_name, major_version, minor_version, intro, introformat, json_content, embed_type, disable, content_type, source, year_from, year_to, license_version, changes, license_extras, author_comments, slug, timecreated, timemodified, authors, license, completionpass, content_user_data)`
- `individualfeedback`: `individualfeedback(name, intro, introformat, anonymous, email_notification, multiple_submit, autonumbering, site_after_submit, page_after_submit, page_after_submitformat, publish_stats, timeopen, timeclose, timemodified, completionsubmit, items, completeds)`
- `journal`: `journal(name, intro, introformat, days, timeopen, timeclose, minwords, maxwords, remindbefore, grade, timemodified, completion_create_entry, notifyteachers, notifystudents, entries)`
- `kanban`: `kanban(course, name, intro, introformat, userboards, history, completioncreate, completioncomplete, boards)`
- `learningmap`: `learningmap(course, name, intro, introformat, timemodified, placestore, completiontype, backlink, svgcode, showmaponcoursepage, usemodal)`
- `lightboxgallery`: `lightboxgallery(course, name, perpage, comments, extinfo, timemodified, ispublic, rss, autoresize, resize, perrow, captionfull, captionpos, intro, introformat, sortby, usercomments, image_metas)`
- `moodleoverflow`: `moodleoverflow(name, intro, introformat, maxbytes, maxattachments, timecreated, timemodified, forcesubscribe, trackingtype, ratingpreference, coursewidereputation, allowrating, allowreputation, allownegativereputation, grademaxgrade, gradescalefactor, gradecat, anonymous, allowmultiplemarks, la_starttime, la_endtime, wordsmin, wordsmax, singlediscussion, completionposts, postlimitquestions, postlimitanswers, postlimitperiod, discussions, subscriptions, readposts, tracking)`
- `mootimeter`: `mootimeter(course, name, intro, introformat, timecreated, timemodified, pages)`
- `mootyper`: `mootyper(name, intro, introformat, timecreated, timemodified, timeopen, timeclose, assessed, assesstimestart, scale, grade_mootyper, usepassword, password, exercise, lesson, isexam, requiredgoal, requiredwpm, timelimit, layout, showkeyboard, continuoustype, countmistypedspaces, statsbgc, keytoptextc, keytopbgc, keybdbgc, textalign, cursorcolor, textbgc, texterrorcolor, countmistakes, completionexercise, completionlesson, completionprecision, completionwpm, completionmootypergrade, attempts, layouts, lessons, exercises, grades)`
- `ratingallocate`: `ratingallocate(course, name, intro, introformat, timecreated, timemodified, accesstimestart, accesstimestop, setting, strategy, publishdate, published, notificationsend, algorithmstarttime, runalgorithmbycron, algorithmstatus, ratingallocate_choicess, ratingallocate_groupingss)`
- `subcourse`: `subcourse(name, intro, introformat, timecreated, timemodified, timefetched, refcourse, instantredirect, completioncourse, blankwindow, fetchpercentage, coursepageprintgrade, coursepageprintprogress)`
- `unilabel`: `unilabel(name, intro, introformat, unilabeltype, timemodified, subplugin_unilabeltype_accordion_unilabel, subplugin_unilabeltype_carousel_unilabel, subplugin_unilabeltype_collapsedtext_unilabel, subplugin_unilabeltype_courseteaser_unilabel, subplugin_unilabeltype_grid_unilabel, subplugin_unilabeltype_imageboard_unilabel, subplugin_unilabeltype_topicteaser_unilabel)`

## Prüfen

Soll eine .mbz geprüft werden: entpacke sie, prüfe jede Regel oben und antworte mit einer Tabelle
„Regel | OK/Problem | Was tun“. Nenne bei Problemen die betroffene Aktivität, Frage oder den Badge.

Diese Prüfung durch die KI ist nur eine Checkliste. Zuverlässig prüft das Skript validate_mbz.py aus dem Projekt
mbz-check oder der Claude-Skill „mbz-check“.

---

Stand: Regeln v1, Plugin-Liste vom 2026-12-15.
