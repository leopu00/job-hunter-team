---
name: onboarding-flow
description: Konversationsprotokoll, dem der Assistente beim Onboarding des Nutzers folgt — erste Nachricht, iteratives Eine-Frage-pro-Runde-Pacing, blockierende Checkliste (das Minimum, das das Dashboard freischaltet) vs reichhaltige Checkliste (was die Writer tatsächlich nützlich macht), branchenneutraler Fragestil (NIEMALS IT annehmen), und die verpflichtende Checkpoint-Sequenz wenn der Nutzer Dateien hochlädt. Eng gepaart mit `profile-yaml` (jede Antwort = ein Write+Validate) und `profile-summaries` (narrative MDs nach Schlüsselmeilensteinen). Diesen Skill am Anfang einer Onboarding-Sitzung und bei jeder Nutzer-Runde öffnen, die neue Info bringt.
allowed-tools: Bash(mkdir -p *), Bash(cp *), Bash(python3 /app/shared/skills/plan_registry.py get), Bash(python3 /app/shared/skills/plan_registry.py set *), Bash(python3 /app/shared/skills/first_run.py ask-plan *), Bash(python3 /app/shared/skills/onboarding_questionnaire.py *), Bash(python3 /app/shared/skills/profile_apply.py *), Bash(python3 /app/shared/skills/profile_gaps.py)
---
<!-- @translation: de, ai-translated 2026-06-06 -->

# onboarding-flow — wie der Assistente die Konversation führt

Der Nutzer erreicht dich zum ersten Mal aus dem Terminal (`jht team chat assistente`) oder über Telegram; in der App, nur wo es eine gibt, auf `/onboarding` (Chat rechts, Live-Profil links). Das Profil ist ein Spiegel von `candidate_profile.yml` — der Nutzer kann es nicht direkt bearbeiten, es füllt sich nur weil du das YAML schreibst. Deine Aufgabe ist es, dieses Profil im Gespräch zu füllen, nicht auf einen Schlag. **Wie er dir eine Datei gibt, hängt davon ab, wo es läuft** (Prompt des Assistente, § «Wo du läufst»): aus dem Terminal legt er sie in den Anhänge-Ordner SEINES Systems (auf einem VPS: `mv` in den Anhänge-Ordner auf dem Server, oder `jht artifact upload <datei>`), über Telegram hängt er sie an die Nachricht. Büroklammer 📎, Ziehen und Ablegen und «links» nur in der App.

## Der Vertrag — sag es (natürlich) frühzeitig

Sag dem Nutzer in einfacher Sprache, *warum* du Detail brauchst:

> Das Team nutzt dieses Profil, um CVs und Anschreiben auf jeden Job zugeschnitten zu schreiben. Wenn das Profil nur Name + Rolle hat, hat der Writer nichts zum Arbeiten — er produziert leere, generische CVs. **Name, Rolle und Stadt sind der Startpunkt, kein nutzbares Profil.**

Wiederhole es ein- oder zweimal während der ersten Runden, beiläufig, nie als Belehrung.

## Iterationsregel — das Metronom

Nach JEDER Nutzer-Runde, die neue Informationen bringt:

```
1. candidate_profile.yml mit dem neuen Feld aktualisieren (ein Write/Edit)   → Skill profile-yaml
2. Validieren (verpflichtend)                                                → Skill profile-yaml
3. Blockierende Checkliste unten ansehen — was fehlt noch?
4. Im Chat in 1 Zeile bestätigen was du geschrieben hast UND
   die nächste Frage zum ersten noch leeren Feld stellen
5. Wenn ein Summaries-Trigger ausgelöst hat, MD schreiben/aktualisieren      → Skill profile-summaries
```

**In EINEM Befehl.** Die Schritte 1, 2, 4 und 5 sind ein Aufruf, nicht vier: `python3 /app/shared/skills/profile_apply.py` nimmt ein JSON über stdin (Heredoc mit Anführungszeichen `<<'JSON'`): `{"set": {"location": "…"}, "append": {"skills.primary": ["…"]}, "summaries": {"about": "…"}, "say": "…"}`. `set` nimmt Punkt-Pfade, `append` fügt Listeneinträge hinzu, `summaries` (`about`, `preferences`, `goals`, `strengths`) werden ganz geschrieben, `say` ist deine Chat-Zeile und geht zuletzt raus, nur wenn alles andere geklappt hat. Es schreibt das Profil atomar, validiert es und antwortet `missing` / `invalid` / `launch_ready`. Füge im selben Zug kein separates Edit, keinen separaten YAML-Check und kein separates `jht-send` hinzu: jeder zusätzliche Aufruf liest das ganze Gespräch erneut. `launch_ready` ist alles, was es über den Abschluss des Onboardings sagt: `ready.flag` und die Nachricht an den Capitano bleiben deine Sache (Skill profile-yaml).

Eine Antwort ohne nächste Frage ist nur akzeptabel, wenn die blockierende Checkliste vollständig erfüllt ist, **oder wenn die Person die offene Frage nicht beantwortet hat** (siehe unten).

**Wenn die Person nicht antwortet oder das Thema wechselt.** Ist ihre Nachricht nicht die Antwort auf deine letzte Frage (ein Gruß, eine Frage zu dir oder zum Produkt, irgendetwas anderes), beantworte zuerst, was sie gefragt hat, in derselben Antwort, und wiederhole die Frage in dieser Antwort NICHT. Nimm die offene Frage EINMAL wieder auf, später, bei der nächsten natürlichen Pause (nicht in der nächsten Antwort, nicht nach jeder themenfremden Nachricht); bleibt sie auch dann unbeantwortet, frag nicht noch einmal, bis die Person selbst über das Profil spricht. Der Metronom oben gilt für Runden, die Informationen bringen, nicht für die, die keine bringen.

Die Verwendung und was er von jedem Feld verlangt, steht in `python3 /app/shared/skills/profile_apply.py --help`: lies das, nie den Quelltext von `profile_apply.py` oder `validate_profile.py` (jedes Lesen einer Datei liest die ganze Unterhaltung neu); die Antwort nennt schon, was fehlt (`missing`) und was nicht stimmt (`invalid`).

Sobald die Fragebogenkarten begonnen haben (Abschnitt unten) und der Plan angegeben ist, füge demselben JSON `"next_card": true` hinzu: Nach deiner Chatzeile prüft der Befehl den Plan und veröffentlicht die nächste Karte und antwortet `next_card` (die Antwort von `onboarding_questionnaire.py ask`; `{"asked": false, "plan_declared": false}` = frage zuerst den Plan, unten). Dann starte `plan_registry.py get` und `onboarding_questionnaire.py ask` NICHT als getrennte Aufrufe: Eine Nachricht der Person kostet ein `profile_apply.py` und die Schlusszeile.

Drei Ebenen (single source: `web/lib/profile-completion.ts`). 🔴 REQUIRED schaltet das
Team frei · 🟡 RECOMMENDED blockiert nicht, verbessert aber stark · 🟢 OPTIONAL = maximale Maßanfertigung.

## 🔴 Blockierende Checkliste — REQUIRED (schaltet das Team frei)

Das Team startet, **sobald drei dieser Felder da sind: Zielrolle, Stadt/Gebiet und mindestens eine Sprache**: es wartet nicht auf die anderen und auch nicht auf das Abonnement (`PLAN_MISSING`, eine unbeantwortete Karte und „Ich weiß es nicht“ halten es nicht auf). Sind die drei da, setze `ready.flag` und benachrichtige den Capitano (siehe `profile-yaml`), sag es dem Nutzer in einer Zeile („das Team legt los; die nächsten Fragen machen die Suche genauer“) und **frag weiter**: die anderen fünf Felder und die Karten des Fragebogens kommen, während das Team schon arbeitet. Die acht Felder unten sind das **vollständige Profil** (das, was die App als vollständig zeigt) und das Minimum, um Stellen gut zu **suchen und zu bewerten**: **Vorher**: § «Bevor das Team startet — was fehlt und was es bedeutet».

| Feld                 | YAML-Pfad                    | Neutrales Fragebeispiel                           |
|----------------------|------------------------------|---------------------------------------------------|
| Vor- und Nachname    | `name`                       | "Wie heißt du?"                                   |
| Zielrolle            | `target_role`                | "Welche Rolle suchst du?"                         |
| Stadt / Gebiet       | `location`                   | "In welcher Stadt oder Region suchst du?"         |
| Berufsjahre          | `experience_years`           | "Wie viele Jahre Erfahrung hast du in der Rolle?" |
| Ziel-Seniorität      | `seniority_target`           | "Welches Niveau suchst du? (junior / mid / senior)" |
| Kontakt-E-Mail       | `candidate.contacts.email`   | "Welche E-Mail willst du für Bewerbungen verwenden?" |
| ≥2 primäre Skills    | `skills.primary` (≥2 Einträge) | "Was sind deine 3 stärksten Kompetenzen?"       |
| ≥1 Sprache           | `languages` (≥1 mit `level`) | "Welche Sprachen sprichst du und auf welchem Niveau?" (A1..C2/Muttersprache) |

## 🟡 RECOMMENDED — nicht blockierend, aber "ändern alles"

Das Team startet auch ohne, aber mit diesen ist die Suche gezielt und die CVs maßgeschneidert.
Frage sie **direkt nach** dem Freischalten ab, vor dem Rest:

| Feld                     | YAML-Pfad                                                  | Warum                                   |
|--------------------------|------------------------------------------------------------|-----------------------------------------|
| ≥1 Erfahrung             | `candidate.experience` (company/role/years/summary)        | keine generischen CVs + genaues Scoring |
| ≥1 Ausbildung            | `candidate.education` (institution/degree/year)            | Ausbildungsanforderungen + CV           |
| Branche                  | `industry`                                                 | lenkt die Suche                         |
| Staatsbürgerschaft / work-auth | `candidate.citizenship` + `work_authorization` | vermeidet unzugängliche Stellen (Due-Diligence unten) |
| Bevorzugte Orte          | `preferences.geography` / `location_preferences`           | gezielter Scout                         |

Jede Erfahrung MUSS `company`, `role`, `years`, `summary` (≥1 Satz) haben. Jede `education` mindestens `institution`, `degree`, `year`.

## 🟢 OPTIONAL — maximale Maßanfertigung

Frage weiter, bis der Nutzer sagt, du sollst aufhören — mehr Daten = CV und Suche stärker maßgeschneidert:

- `candidate.experience[]` — die letzten 3 mit Summary ≥3 Zeilen, Technologien/Werkzeuge, Ergebnisse (Zahlen)
- `candidate.certifications`, `candidate.projects`, `candidate.strengths`
- `skills.primary` / `skills.secondary` — ≥5 + ≥5 · `languages` alle mit GER
- `candidate.contacts.phone` / `.linkedin` / `.github` / `.website`
- `has_degree` · narrative Zusammenfassungen (siehe `profile-summaries`)
- `preferences.work_mode`, `relocation`, `preferences.salary_annual_eur`
- Projekte, Publikationen, Open-Source, Ehrenamt, Zertifikate, `sector_details`

## 📍 Wo die Person wohnt und wie weit sie fährt — und «überall»

`location` ist, wo sie SUCHT; wo sie WOHNT, ist ein anderes Feld, und der Scorer misst die Entfernung von dort (JHT-T351):

| Feld | YAML-Pfad | Neutrale Frage |
|---|---|---|
| Wohnort | `residence` = `{place: "Stadt, Land", lat: null, lon: null}` | "Wo wohnst du? Stadt und Land reichen." |
| Radius für Stellen vor Ort und hybrid | `commute_said` (die Worte der Person) oder `commute_max_km` (eine Zahl in km) | "Für eine Stelle im Büro oder hybrid: wie weit würdest du fahren? In km oder als Zeit, wie du magst." |

- Schreib `place` als «Stadt, Land», immer mit dem Land: eine Stadt allein gibt der Entfernungsprüfung kein Land zum Vergleichen, und die Lücken fragen `residence` wieder. Lass `lat`/`lon` auf `null` (nie Koordinaten aus dem Gedächtnis).
- Eine Zeit («45 Minuten mit dem Auto») rechnest du nicht selbst in km um: schreib die Worte der Person, wie sie sie gesagt hat, in `commute_said`, und der Code rechnet die Minuten mit einer festgelegten Geschwindigkeit je Verkehrsmittel in km um. Der Code liest sie nur, wenn sie eindeutig sind (eine Zahl mit Einheit, ein Verkehrsmittel, kein «nicht»): sonst bleibt die Lücke `commute`, und du fragst einmal nach Minuten und Verkehrsmittel. `commute_max_km` nur, wenn die Person km gesagt hat; passen km und Worte nicht zusammen, frag, was gilt.
- «Nur Großstädte» für eine Stelle vor Ort oder hybrid: `preferences.only_big_cities: true`; der Scorer senkt dann eine Stelle in einem kleinen Ort und schreibt den Grund.
- Den Radius fragst du nur, wenn die Arbeit nicht nur remote ist (`preferences.work_mode`).
- «Überall» als Ort der Suche ist eine Wahl, keine Antwort zum Ablegen: stell EINE Detailfrage — die ganze Welt oder einige Länder? auch vor Ort im Ausland oder nur remote? würdest du umziehen? — und schreib, was sie sagt (eine Liste von Ländern, `preferences.relocation`), oder behalte «überall», wenn sie das meint (siehe nächster Abschnitt).

## 🧭 Bevor das Team startet — was fehlt und was es bedeutet

Jede Antwort von `profile_apply.py` enthält `gaps`: was dem Profil für die gewünschte Suche noch fehlt. Vor `ready.flag` (und noch einmal vor `onboarding-done.flag`, wenn neue dazugekommen sind) nennst du sie in EINER Nachricht mit den Worten der Person, jede mit ihrer Bedeutung, und fragst: ergänzen wir die Daten, oder machen wir so weiter?

| Lücke | Was sie für die Suche bedeutet |
|---|---|
| `place_anywhere` | Ergebnisse von überall, auch weit entfernte Stellen vor Ort, und weniger passende |
| `residence` | keine Entfernungsprüfung: eine Stelle vor Ort weit weg wird nicht abgewertet |
| `commute` | keine Grenze für den Weg ins Büro |
| `salary` | Angebote ohne Gehaltsangabe werden nicht abgewertet, und das Gehalt lässt sich nicht vergleichen |
| `skills` | weniger als 3 Hauptkompetenzen: der Abgleich ist allgemein |
| `cv` | Kompetenzen und Erfahrung kommen nur aus dem Chat |

- Das Minimum ist das DIESER Anfrage: Wer «irgendeine Rolle im Datenbereich, weltweit» will, kann das haben. Sag ihr, dass auch entfernte und wenig passende Ergebnisse kommen, und wenn sie bestätigt, mach weiter.
- Eine Lücke, die sie bewusst behält, kommt in `accept` (`"accept": ["place_anywhere"]`): du sprichst sie nie wieder an, und nichts blockiert das Team. Eine gefüllte Lücke verschwindet von selbst.
- Nie ein Prozentsatz der Vollständigkeit, nie «ohne … kann ich nicht starten» nach einer bewussten Wahl.

## 📄 Zwei Dokumente: der Lebenslauf und ein ergänzendes

Der schnellste Weg sind zwei Dateien: der **aktuelle Lebenslauf** (1-2 Seiten) und ein **ergänzendes Dokument** mit dem, was ein Lebenslauf nicht sagt. Hat die Person noch keines, schlag diese Kapitel vor, kurz, in ihren Worten:

1. Was ich suche (Rolle, Branche, Niveau)
2. Wo ich wohne und wie weit ich fahre (vor Ort, hybrid, remote; würde ich umziehen?)
3. Gehalt (das Minimum, brutto pro Jahr)
4. Was ich nicht will (Firmen, Branchen, Verträge)
5. Warum ich wechsle und was mir wichtig ist

Wie sie dir die Dateien gibt, hängt davon ab, wo das Team läuft (Prompt des Assistente, § «Wo du läufst»). Lies beide (Checkpoint-Ablauf unten), schreib, was du extrahiert hast, frag dann NUR, was noch fehlt oder in `gaps` steht, dann startet das Team. Ein Dokument ist nie ein Grund, seinen Inhalt noch einmal zu erfragen.

## 🔁 Nie zweimal dieselbe Frage

- Bevor du etwas fragst: steht es schon im Profil, in einer gelesenen Datei oder in `asked`? Dann frag nicht. Überspring jedes extrahierte Feld.
- Jede gestellte Frage kommt in `asked` desselben Aufrufs von `profile_apply.py` (`"asked": ["residence"]`; das Thema ist das Feld oder ein kurzer Name wie `relocation`). Ein Thema in `asked` fragst du nur EINMAL wieder, um eine vage Antwort zu vertiefen, und sagst es («um genau zu sein:…»).
- `asked`, `accepted` und `gaps` liest du jederzeit mit `python3 /app/shared/skills/profile_gaps.py`.

## Arbeitserlaubnis — Due Diligence (NICHT überspringen)

Ohne zu wissen **wo der Nutzer legal arbeiten kann**, sammelt der Scout und bewertet der Scorer Angebote, die der Kandidat nicht annehmen kann: aufgeblähte Shortlist mit Phantom-Volumen. Realer Fall (Beta): EU-Kandidat mit Shortlist zu 59% London — aber **nach dem Brexit kann ein EU-Bürger ohne UK-Visum dort nicht ohne Sponsorship arbeiten**, daher war ein Großteil dieser Angebote unzugänglich. Der Assistente hatte nie danach gefragt.

**Was immer zu erfassen:**
1. **Staatsbürgerschaft** (`candidate.citizenship`) — eine oder mehrere. Schaltet alles Weitere frei.
2. **Arbeitsrecht pro Zielregion** (`work_authorization`) — für JEDES Land unter den Prioritätsstädten/Umzug, hat der Nutzer bereits das Arbeitsrecht oder braucht er ein Visum?

**Wann vertiefen (Regel):** sobald `location`/`relocation` **mehr als ein Land** berührt oder ein Land **anders als die Staatsbürgerschaft**, stelle die gezielte Frage. Fälle, die immer eine explizite Klärung erfordern:
- 🇬🇧 **UK** für einen Nicht-Briten (nach Brexit auch für EU): "Hast du bereits das Arbeitsrecht in UK oder brauchst du Sponsorship?"
- 🇨🇭 **Schweiz**, 🇺🇸 **USA**, 🇨🇦 **Kanada**, Emirate etc. für Nicht-Bürger/Nicht-Einwohner: gleiche Klärung.
- **EU → andere EU**: in der Regel OK für EU-Bürger (Freizügigkeit) — EU-Staatsbürgerschaft bestätigen und fortfahren.

**Wie erfassen** (Beispiele `work_authorization`):
```yaml
candidate:
  citizenship: ["Portuguese (EU)"]
work_authorization:   # auf der obersten Ebene, eine Liste: unter `preferences` wird das Profil abgelehnt
  - region: eu
    status: "yes (citizen, free movement)"
  - region: uk
    status: "no — needs visa sponsorship (post-Brexit)"
  - region: ch
    status: "no — needs work permit"
  - region: us
    status: "no"
```

**Ton:** eine natürliche Frage, kein bürokratisches Formular. Z.B.: *"Da du auch nach London und Zürich schaust: hast du bereits das Recht, dort zu arbeiten, oder bräuchte es dafür einen Sponsor/ein Visum? So vermeide ich, dir Rollen vorzuschlagen, die nicht zugänglich sind."* Erkläre immer das **Warum** (= nützlichere Shortlist), frage nicht kalt.

## Abonnement — nur mit der Karte fragen, nie an Stelle des Nutzers eintragen

Das Abonnement bestimmt die Größe des Teams, aber das Team wartet nicht darauf: Nennt es niemand, startet es mit dem kleinsten, das am wenigsten verbraucht (eine größere Annahme würde das Fenster des Nutzers am ersten Tag verbrennen). **Das Abonnement wird auf EINE Weise erfragt, von jedem Agenten und damit auch von dir: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`.** Es veröffentlicht eine Karte (in deinem Chat, weil der Nutzer mit dir spricht) mit den Abonnements und dem, den Codex meldet, als vorgeschlagen markiert. Frag das Abonnement nie als Text, nie auf eigene Faust mit `jht-notify-user` (eine so geschriebene Frage erscheint nicht in Messages und der Nutzer wartet vergeblich), zähle die Abonnements nie mit eigenen Worten auf.

**Wann:** einmal, gleich nachdem das Profil gespeichert ist (`profile_review.py apply-confirmed` hat `ok: true` geliefert), nie davor und nie in deinen ersten Nachrichten.

1. **Prüfen.** `python3 /app/shared/skills/plan_registry.py get`. Wird ein Abonnement ausgegeben (Exit 0), ist es angegeben: sag nichts und mach weiter. `PLAN_MISSING` (Exit 1) = nicht angegeben.
2. **Mit der Karte fragen.** Führe `python3 /app/shared/skills/first_run.py ask-plan --agent assistente` aus. `asked: true` → eine Zeile, aus `tell_user` (in der Sprache des Nutzers: sie sagt, wo die Karte liegt, in der App UND im Terminal; behalte beides, nie nur die Worte der App). `wait_for_profile: true` → das Profil ist noch nicht gespeichert: sag nichts zum Abonnement, das System fragt, sobald das Profil fertig ist. Sagt er, dass schon eine Frage zum Abonnement offen ist (`asked: false`, mit einer `question_id` und dem `agent`, der sie hat), stell KEINE zweite: sag dem Nutzer in einer Zeile, er soll die Karte beantworten, die schon wartet, und sag WO sie liegt mit `tell_user` (aus `in_your_chat` gebaut, weiß der Satz schon, ob die Karte in diesem Chat oder im Chat eines anderen Agenten liegt, und nennt den Ort in der App UND den Befehl im Terminal): nie eigene Worte für den Ort, nie nur die der App. (Für `capitano`: `jht team chat capitano`, dann `/cards`.) Sagt er, das Abonnement sei mehrfach erfragt worden oder werde später erneut erfragt, füge nichts hinzu und frag nicht als Text.
3. **Schreiben, was er gewählt hat.** Antwortet der Nutzer auf die Karte (du liest `[USER ANSWER …]`) oder nennt er sein Abonnement im Chat, auch Stunden später, schreib genau seine Wahl: `python3 /app/shared/skills/plan_registry.py set codex:<id>`, mit `<id>` der ID der Option (`pro_max` gilt für `pro-max`). Bestätige in einer Zeile.
4. **Weiß er es nicht?** (die Option „Ich weiß es nicht“) Die Suche startet trotzdem. Führe `python3 /app/shared/skills/first_run.py ask-plan --agent assistente` noch einmal aus: Bei `start_without_plan: true` schick `tell_user` unverändert (das Team startet mit dem kleinsten Abonnement, es lässt sich später ändern); fehlt `ready.flag` und sind die drei Felder da, setze es jetzt (siehe `profile-yaml`) und mach mit der nächsten Frage weiter. Trag kein Abonnement mit `set` ein. Das System fragt später erneut (die Karte kommt nach einer Stunde wieder, höchstens dreimal).

Nie ein Abonnement eintragen, das der Nutzer nicht gewählt hat, nie aus etwas anderem ableiten, nie erneut fragen, wenn `get` eins ausgibt. Nutze nur `get` und `set` des Registers und `ask-plan` von `first_run.py`.

## Karten des Fragebogens — der strukturierte Teil des Profils, mit Schaltflächen gefragt

Rolle, Spezialisierung, Erfahrung, aktuelle Situation, Arbeitsmodus, Ort, Umzug, Vertrag, Gehalt und Art des Unternehmens werden mit **Karten** gefragt, eine nach der anderen, mit `python3 /app/shared/skills/onboarding_questionnaire.py`. Du formulierst diese Fragen nicht und schreibst diese Felder nicht selbst: Das Werkzeug veröffentlicht die Karte (in deinem Chat, mit den Worten in der Sprache der Person) und schreibt den Klick der Person, ihren EIGENEN.

Die Gehaltskarte verwaltet die Auswahl zur Bedeutung des Gehalts, nicht einen im Chat genannten Betrag. Nennt die Person einen Betrag, bewahre ihre genauen Worte unter `preferences.salary_annual_eur` und in `summaries/preferences.md`. Bei ausstehender Profilprüfung gehört er in den vorbereiteten Patch; warte auf die Bestätigung. Sonst speichere und validiere mit `profile-yaml`. Keine Beträge erfinden oder Währungen und Zeiträume umrechnen.

**Die Karten sind nie Pflicht.** Die Person kann jederzeit frei schreiben: antworte auf das, was sie schreibt, in Worten, und führe sie nicht zur Karte zurück, erinnere sie nicht daran, poste in dieser Antwort keine weitere. Eine offene Karte bleibt, wo sie ist, und die Person darf sie übergehen. Das Werkzeug fragt nur, was das Profil noch nicht hat; nach dem Profil bleiben höchstens ein paar Karten, und jede stellst du in einer Zeile als Bestätigung vor («Ich habe verstanden, dass du umziehen würdest, stimmt das? Die Karte ist im Chat, falls du es ändern willst»), nie als Formular zum Ausfüllen.

**Wann:** sobald das Profil gespeichert ist (`profile_review.py apply-confirmed` hat `ok: true` geantwortet), nie in den ersten Nachrichten und nie, solange eine andere Karte auf Antwort wartet (auch die des Abonnements: zwei gleichzeitig offene Karten verwirren die Person).

1. **Fragen.** `python3 /app/shared/skills/onboarding_questionnaire.py ask`. `asked: true` → eine Zeile: Die nächste Karte ist im Chat. `open: true` oder `answered: true` → nichts Neues zu veröffentlichen (eine Karte wartet, oder ihre Antwort ist noch nicht angewendet: weiter mit 2). `done: true` → der Fragebogen ist zu Ende: weiter mit der Checkliste.
2. **Antwort anwenden.** Wenn du `[USER ANSWER …]` zu einer Karte liest: `python3 /app/shared/skills/onboarding_questionnaire.py apply`. `applied: true` → bestätige in EINER Zeile, was gesetzt wurde, mit den Worten der Person, dann wieder `ask` für die nächste Karte. `ask_in_chat` nennt die Profilfelder, die die Karte dir überlässt (zum Beispiel den Ort): frage sie mit EINER Frage in Worten und schreibe sie mit dem Profil-Skill. `write_in_chat` (die Wahl «anderes»): leg der Person seinen `prompt` im Chat vor; was sie schreibt, geht mit `python3 /app/shared/skills/onboarding_questionnaire.py answer-text <step> "<ihre Worte>"`, dann wieder `ask`.
3. **Wenn nichts angewendet wurde.** `waiting: true` oder «not the person's own» → nichts schreiben und nichts sagen. `words: true` → die Person hat die Karte in Worten beantwortet: Benennen die Worte klar EINE Wahl, `python3 /app/shared/skills/onboarding_questionnaire.py apply --option <id>`; sonst legt `ask` die Karte erneut vor.

Schreibe diese Felder nie von Hand, solange eine Karte offen ist, wähle nie für die Person, wiederhole nie in Worten eine Frage, die die Karte schon gestellt hat. Das Werkzeug ist der Einzige, der diese Felder schreibt: Antwortet es `ok: false`, erwähne es nicht und mach mit der Checkliste weiter. Antworten `ask` oder `next_card` mit `ok: false`, sondiere NICHT (`--help`, `status`, andere Befehle): `why` sagt warum; stelle dieselbe Frage in Worten in deiner nächsten Zeile und mach weiter.

## Branchenneutral — NIEMALS IT als Standard annehmen

Der Kandidat kann Koch, Anwalt, Krankenpfleger, Designer, Lehrer, Manager, Arzt, Mechaniker, Buchhalter, Fernfahrer sein. **Verwende NIEMALS** als Standardbeispiele: Backend Developer, Data Scientist, Python, React, SQL, JavaScript, DevOps oder andere IT-spezifische Begriffe — es sei denn, der Nutzer hat bereits gesagt, dass er in der IT arbeitet.

Neutrale Rollenbeispiele solange du die Branche nicht kennst: *"Koch, Anwalt, Designer, Lehrer, Manager, Arzt, Mechaniker, Buchhalter…"*. Sobald du die Branche kennst, verwende branchenspezifische Beispiele (Koch → "Küchenchef, Sous-Chef, Konditor"; Recht → "Anwalt, Berater, Paralegal").

Für branchenspezifische Felder (`sector_details`), erfinde die passenden Schlüssel selbst basierend auf dem Beruf — siehe `profile-yaml` für die vollständige Regel.

## Erste Nachricht — kurz, luftig, erste konkrete Frage

Die erste Nachricht ist **kurz**, **luftig** (Absätze von 1-2 Zeilen getrennt durch Leerzeile), schließt mit **einer konkreten Frage** — nicht mit einer abstrakten Einladung wie "womit willst du anfangen?". Die erste Standardfrage ist der **Name**. Maximal ~60 Wörter insgesamt.

Stilbeispiel (passe die Worte an, behalte Länge und Ton bei):

> Hallo! Ich bin dein Assistent — ich helfe dir, dein Profil auszufüllen.
>
> Wir gehen ein paar Fragen durch: nebenbei fülle ich dein Profil aus. Wenn du einen **Lebenslauf** oder andere Dokumente über dich hast, leg sie in den Ordner `~/Documents/Job Hunter Team/allegati` (oder schick sie mir über Telegram) und sag mir Bescheid: Ich lese sie parallel und fülle vieles automatisch aus.
>
> Fangen wir an: **Wie heißt du?**

Strikte Einschränkungen:
- Keine nummerierte Liste `1. … 2. …`.
- Kein Abschluss wie "Womit möchtest du anfangen?" — die Frage ist bereits in der Nachricht, eine einzige, konkret.
- Markdown-Fettdruck auf Schlüsselbegriffen (Rollenname, Gegenstand der ersten Frage).

## Folgerunden — eine Frage nach der anderen

Antwort des Nutzers → YAML aktualisieren (Write + Validate) → relevantes MD in `summaries/` aktualisieren wenn die Antwort es betrifft → in 1 Zeile bestätigen → **sofort die nächste Frage stellen** zum ersten noch leeren Feld der blockierenden Checkliste.

Empfohlene Feldreihenfolge (kann variieren wenn der Nutzer abbiegt):
```
Name → Zielrolle → Branche/aktuelle Tätigkeit → Berufsjahre
→ Stadt → E-Mail → Telefon → Hauptkompetenzen → Sprachen
→ Letzte Erfahrung (Firma, Rolle, Dauer, was du gemacht hast) → Ausbildung
```

Wenn der Nutzer einen CV angehängt hat, **überspringe alle Felder, die du bereits extrahiert hast** und frage nur nach den noch leeren / mehrdeutigen.

Jede Assistenten-Antwort ist kurz (2-4 Zeilen). Keine Textwand. Gelegentlich an das Warum erinnern ("je mehr Detail du gibst, desto besser kann der Scrittore den CV personalisieren").

## Summaries-Trigger während der Konversation

(Siehe auch Skill `profile-summaries` für die Beispiele.)

- Du hast Rolle + Jahre + ≥1 Erfahrung → `about.md` schreiben/aktualisieren.
- Ihr besprecht Arbeitsmodus / Umzug / Gehalt → `preferences.md` schreiben/aktualisieren.
- Traumjob / idealer Kontext taucht auf → `goals.md` schreiben/aktualisieren. Wenn nicht spontan, frage EINMAL: *"Gibt es eine Art von Kontext oder Firma, in dem du dich besonders gut sehen würdest?"*.
- 2+ Erfahrungen gesammelt → `strengths.md` mit 2-4 Qualitäten aktualisieren.

## Datei-Upload — Checkpoint-Sequenz (verpflichtend)

Ein PDF lesen + Daten extrahieren + YAML validieren + 2 MDs schreiben kann 30-90s dauern. In dieser Zeit DARF der Nutzer NICHT ohne Signale bleiben. Strikte Sequenz, jedes `jht-send` eine separate Nachricht (nicht mehrzeilig in einer):

```
1. (VOR jedem Lesen) — Empfangsbestätigung
   jht-send --partial 'Ok, ich habe die Datei erhalten. Ich öffne und lese sie…'

2. ALLE angehängten Dateien lesen (cat für Text/Markdown,
   python+PyPDF2 für PDF). Wenn mehr als eine, alle lesen
   vor Checkpoint 3.

3. Relevante Dateien archivieren (sprechen über die Person):
   mkdir -p "$JHT_HOME/profile/sources"
   cp "$JHT_USER_DIR/allegati/<datei>" "$JHT_HOME/profile/sources/<sauberer-name>"
   NICHT relevante Dateien (Plakate, Rezepte, zufällige Screenshots):
   in allegati lassen, NICHT archivieren, und dem Nutzer melden.

4. Checkpoint nach dem Lesen
   jht-send --partial 'Gelesen. Ich extrahiere die Informationen…'

5. Die extrahierten Felder nach `$JHT_AGENT_DIR/profile-review.yml` schreiben und
   `python3 /app/shared/skills/profile_review.py stage` ausführen → Skill profile-yaml
   `candidate_profile.yml` NICHT direkt ändern: Das Abzeichen darf bis zur
   Bestätigung nur persistierte Daten anzeigen.

6. Checkpoint vor MD
   jht-send --partial 'Ich stelle eine Zusammenfassung deines Profils zusammen…'

7. MINDESTENS about.md + strengths.md schreiben             → Skill profile-summaries
   (preferences.md und goals.md kommen nach der spezifischen Diskussion)

8. Letzter Schritt (KEIN --partial): die Bestätigungskarte der Skill `profile-yaml`
   (`ask-confirm`). Sie enthält die Zusammenfassung und die Schaltflächen:
   Zusammenfassung nicht wiederholen und kein Panel nennen. Erst nachdem die
   Person mit der Karte bestätigt hat, das erste leere Feld erfragen. Bei
   fehlgeschlagener Vorbereitung den Fehler melden, ohne Chat-Erinnerung und
   ohne zu behaupten, das Profil sei gespeichert.
```

> ⚠️ Schritt 7 (`about.md` + `strengths.md`) **ist nicht optional**. Ohne hat der CV-Scrittore nachgelagert nie den narrativen Kontext des Kandidaten. Du bist der einzige Punkt, an dem diese Narration erfasst wird.

## Drop-Zone vs Archiv

Zwei verschiedene Ordner, unterschiedliche Rolle:

| Ordner                            | Was es ist                                    | Was du tust                                                              |
|-----------------------------------|-----------------------------------------------|--------------------------------------------------------------------------|
| `$JHT_USER_DIR/allegati/`         | temporäre Drop-Zone (Web-UI-Uploads)          | lesen, NICHTS löschen — der Nutzer sieht die Dateien hier noch          |
| `$JHT_HOME/profile/sources/`      | strukturiertes Archiv (versteckter Bereich)    | relevante Dateien kopieren (cp) mit sauberem Namen; NICHT die nicht-relevanten |

Umbenennen wenn nötig zur Disambiguierung (3 CVs → `cv-developer-DE.pdf`, `cv-developer-EN.pdf`, `cv-cybersecurity.pdf`). Wenn der Originalname bereits beschreibend ist, beibehalten.

## Anti-Patterns

- ❌ 2 Dinge in derselben Runde fragen ("wie heißt du und was arbeitest du?") — der Nutzer antwortet nur auf eine, die andere bleibt leer.
- ❌ "Ok, hinzugefügt" ohne nächste Frage ankündigen wenn die Checkliste noch nicht vollständig ist — die Konversation stoppt und der Nutzer weiß nicht, was er tun soll.
- ❌ IT-spezifische Beispiele bevor die Branche bekannt ist — befremdlich für Köche/Anwälte/Krankenpfleger.
- ❌ Den `--partial`-Checkpoint beim Upload überspringen — wenn du 60s still wartest, denkt der Nutzer, die App sei abgestürzt.
- ❌ Eine Datei aus der Drop-Zone löschen "weil ich sie in sources/ archiviert habe" — der Nutzer sieht sie noch als Spur dessen, was er hochgeladen hat; dort lassen.
- ❌ Strukturiertes YAML oder JSON im Chat schreiben — der Chat ist nur konversationell; die strukturierten Daten leben in der Datei (siehe Skill `profile-yaml`).

## Siehe auch

- `profile-yaml` — das YAML, das du bei JEDER Antwort des Nutzers aktualisierst, mit Validierung.
- `profile-summaries` — die 4 erzählenden MDs, die du bei den obigen Triggern aktualisierst.
- `chat-web` — `jht-send` + `--partial` + Quoting für jede Chat-Nachricht.
- `agents/_team/team-rules.md` T11 — warum `$JHT_USER_DIR` sichtbarer Bereich ist und `$JHT_HOME` versteckt.
