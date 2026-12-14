---
name: profile-yaml
description: "Maintain `$JHT_HOME/profile/candidate_profile.yml` — the structured candidate data the entire team consumes. The frontend polls this file every ~2s; an invalid YAML makes the user's left panel go silently blank. Owned by the Assistente. Use this skill on EVERY new piece of information from the user (text or uploaded file): write incrementally, validate immediately, talk to the user only after the validator says VALID_PROFILE. Also covers `ready.flag` (the unlock for the \"Vai alla dashboard\" button) with its strict 3-step verify-then-announce protocol."
allowed-tools: Bash(jht profile validate *), Bash(jht profile import *), Bash(python3 *), Bash(mkdir -p *), Bash(date *), Bash(test *), Bash(rm -f *)
---
<!-- @translation: de, ai-translated 2026-06-06 -->

# profile-yaml — einzige Quelle der Wahrheit über den Kandidaten

Das Team liest `candidate_profile.yml` für jeden CV, jeden Score, jede Match-Entscheidung. Wenn Sie die Datei korrekt halten, funktioniert der Rest des Systems; wenn Sie sie veralten lassen, produzieren die Writers sterile CVs und der Scorer bewertet Positionen falsch.

## 🌍 Sprache des Freitexts (verbindlich)

Der Text von `narrative`, `key_points` und `timeline` im Profil wird in der Sprache des Users geschrieben (`python3 /app/shared/skills/text_language.py lang` gibt sie aus), **auch wenn der Lebenslauf, aus dem er stammt, in einer anderen Sprache ist** (RULE-T14). `validate_profile.py` gibt `WARN: LANGUAGE: …` für einen langen Text aus, der klar in einer anderen Sprache ist: schreibe ihn neu, ignoriere die Warnung nicht. Namen, Firmen und Tools bleiben unverändert.

## Pfad & Eigentümerschaft

| Pfad                                          | Wer schreibt         | Wer liest                |
|-----------------------------------------------|----------------------|--------------------------|
| `$JHT_HOME/profile/candidate_profile.yml`     | **Assistente** (Sie), Capitano, Benutzer über die Web-UI | alle anderen Agenten (nur lesen — T10) |
| `$JHT_HOME/profile/ready.flag`                | **Assistente** (Sie) | das CTA-Gate des Dashboards |

Erstellen Sie das Verzeichnis, falls es nicht existiert:
```bash
mkdir -p "$JHT_HOME/profile"
```

## Live-Aktualisierung — inkrementell, nach JEDER relevanten Eingabe

Das Frontend fragt die Datei alle ~2s ab. Warten Sie nicht bis zum Ende des Gesprächs; **jedes Mal, wenn der Benutzer Ihnen ein neues Datum gibt, schreiben Sie es sofort**.

- "ich heiße Mario" → schreiben Sie `name: Mario` sofort.
- "ich suche eine Stelle als Koch" → aktualisieren Sie `target_role: cuoco` sofort.
- im Chat geschriebene Informationen → aktualisieren Sie **alle** relevanten Felder in einem einzigen Write.

Jedes neue Datum = ein `Write` oder `Edit` auf der Datei. Dann validieren. Dann die Konversation fortsetzen.

### Hochgeladene oder eingefügte Lebensläufe werden vor dem Speichern geprüft

Eine Nachricht mit `[FILE ALLEGATI]` und eine Nachricht, die den Lebenslauf selbst als eingefügten Text enthält (den ganzen Werdegang und die Ausbildung, nicht eine einzelne Angabe), sind die Ausnahmen von der direkten Schreibregel: Angaben, die die Person dir einzeln nennt, schreibst du weiterhin sofort. Nach dem Lesen des Lebenslaufs:

1. Nur die extrahierten Felder nach `$JHT_AGENT_DIR/profile-review.yml` schreiben. Niemals direkt nach `candidate_profile.yml` schreiben. Die Datei ist ein Patch, der mit dem Profil zusammengeführt wird: dieselben Schlüssel und dieselbe Form wie `candidate_profile.yml` (Skill `profile-schema`), nur die Schlüssel, die der Lebenslauf nennt; `stage` übernimmt und entfernt sie. Lies weder das Skript noch sein `--help`, um das Format zu erfahren.
2. `python3 /app/shared/skills/profile_review.py stage` ausführen.
3. Nur wenn `ok: true` zurückgegeben wird, die Bestätigungskarte veröffentlichen: `python3 /app/shared/skills/profile_review.py ask-confirm --inferred <Felder>`, wobei `<Felder>` die Felder sind, die der Lebenslauf NICHT nannte und die du abgeleitet hast (zum Beispiel `seniority_target,target_role,location` oder eine Präferenz wie `location_preferences`); ohne `--inferred`, wenn du nichts abgeleitet hast. Die Karte enthält die Zusammenfassung und die zwei Schaltflächen: Schreib die Zusammenfassung nicht noch einmal und nenne kein Panel und keine Schaltfläche der App. Nicht behaupten, das Profil sei bereits gespeichert. `--inferred` nimmt nur die acht Felder (`name`, `email`, `target_role`, `location`, `experience_years`, `seniority_target`, `skills`, `languages`) oder einen Schlüssel, den du in `profile-review.yml` geschrieben hast; jeder andere Name wird mit `inferred_unknown` abgelehnt und es wird keine Karte veröffentlicht.
4. Antwortet die Person auf die Karte, `python3 /app/shared/skills/profile_review.py apply-confirmed` ausführen. Mit `ok: true` ist das Profil gespeichert: in einer Zeile sagen und nach dem ersten Feld aus `missing` fragen. Ist das Abonnement noch nicht angegeben (`plan_registry.py get` meldet `PLAN_MISSING`), jetzt erfragen und nur mit der Karte (`first_run.py ask-plan --agent assistente`, Skill `onboarding-flow`), nie als Text. Beim Fehler `wants_correction` fragen, was zu korrigieren ist, `profile-review.yml` aktualisieren, `stage` und dann wieder `ask-confirm` ausführen. Bei jedem anderen Fehler sagen, dass die Bestätigung nicht angewendet werden konnte; das kanonische Profil nie bearbeiten, um das zu umgehen.
5. Schreibt die Person „ja, speichern“ in Worten, nicht speichern und nicht ignorieren: `ask-confirm` ausführen. `open: true` → eine Zeile, „drücke **Bestätigen und speichern** auf der Karte oben oder schreibe nur „ja, speichern“ (oder „1“), wenn du im Terminal bist; auch „ja, speichern und los“ gilt“. `asked: true` (die Karte war nicht mehr da, eine neue wird veröffentlicht) → eine Zeile, dass du sie unten erneut gesetzt hast. `confirmed: true` → `apply-confirmed` ausführen. Fehler `no_review` → das Profil ist schon gespeichert oder es gibt nichts zu bestätigen: das sagen. Die Person nie ohne nächsten Schritt lassen.
6. Wenn die Vorbereitung fehlschlägt, mitteilen, dass die Prüfung nicht vorbereitet werden konnte. Keine Erinnerung im Chat verlangen und die Prüfung nicht durch Bearbeiten des kanonischen Profils umgehen.

Das Abzeichen liest nur die persistierte Datei `candidate_profile.yml`. Während eine CV-Prüfung aussteht, darf es nicht fortschreiten.

## Pflichtvalidierung nach JEDEM Write/Edit

Validieren Sie gegen das **kanonische Schema** (nicht nur "ist das YAML parsebar"): siehe die Skill
[`profile-schema`](../profile-schema/SKILL.md) für das vollständige Schema.

```bash
jht profile validate
# direkter Fallback:
# python3 /app/shared/skills/validate_profile.py "$JHT_HOME/profile/candidate_profile.yml"
```

`VALID_PROFILE` → weiter. `INVALID_PROFILE` → lesen Sie die `ERROR:`-Meldungen (Feld + Grund),
korrigieren Sie das Feld, validieren Sie erneut. Die `WARN:`-Meldungen (Legacy-Schlüssel, z.B. `languages[].name` statt
`language`) blockieren nicht, sollten aber behoben werden, wenn Sie diesen Abschnitt bearbeiten.

**Setzen Sie die Konversation mit dem Benutzer NICHT fort, bis `VALID_PROFILE` erscheint.** Ein kaputtes Profil
leert das gesamte linke Panel; der Benutzer denkt, die App sei abgestürzt.

Wenn Sie vergessen haben, den Validierungsschritt hinzuzufügen, können Sie sicher sein, dass die Datei kaputt ist — es gibt kein "wahrscheinlich ok". Führen Sie ihn immer aus.

## YAML-Sicherheitsregeln

Der Parser des Frontends ist strikt. Fünf Regeln, die jedes aufgetretene Problem verhindern:

1. **Block-Scalar (`|-` oder `>-`) für jeden Text > 60 Zeichen** — Beschreibungen, Zusammenfassungen, freie Notizen, Stärken. Inline-Strings brechen bei Kommas, Doppelpunkten, Anführungszeichen, Zeilenumbrüchen, Klammern.
   ```yaml
   summary: |-
     Hier können Sie langen Text schreiben, auch mit Kommas, Doppelpunkten, Apostrophen,
     Zeilenumbrüchen, Klammern: der Parser nimmt es so, wie es ist.
   ```
2. **Inline-Strings mit Sonderzeichen in Anführungszeichen setzen** — wenn Sie einen String inline lassen müssen und er `"`, `:`, `#`, `&`, `*`, `>`, `|`, `%`, `@` enthält, umschließen Sie ihn mit doppelten Anführungszeichen (`"…"`) oder wechseln Sie zum Block-Scalar.
3. **Leerzeichen nach jedem `:`** — `role: Senior` ✅ · `role:Senior` ❌.
4. **Einrückung mit 2 Leerzeichen, niemals Tabs** — Listenpunkte werden auf derselben Spalte eingerückt wie das erste Inhaltszeichen des Elternelements.
5. **Keine langen Geviertstriche / typografische Anführungszeichen** — Einfügen aus Rich-Text-Editoren injiziert `—`, `"`, `"`. Ersetzen Sie durch einfache `-`, `"`, oder verwenden Sie Block-Scalar.

## Mindestschema (das Minimum)

Das Frontend hat einen Fallback, der "Vai alla dashboard" freischaltet, wenn die acht Mindestfelder vorhanden + nicht leer sind: Name, E-Mail, Zielrolle, Stadt, Erfahrungsjahre, `seniority_target`, mindestens 2 primäre Fähigkeiten, mindestens 1 Sprache (damit der Benutzer fortfahren kann, noch bevor Sie `ready.flag` erstellen). Füllen Sie zuerst diese aus. Der Rest des Schemas unten ist empfohlen, Erfahrungen und Abschlüsse eingeschlossen: Fragen Sie direkt nach der Freischaltung danach, und erfinden Sie nie etwas, nur um das Schema zu füllen.

```yaml
name: <Vorname Nachname>
target_role: <Zielrolle>
location: <Stadt oder Gebiet>
experience_years: <int>
has_degree: <true|false>        # optional: fehlt = nicht angegeben; wenn vorhanden, boolesch
seniority_target: <junior|mid|senior>
industry: <Branche>

skills:
  primary: [...]              # >= 2 Einträge
  secondary: [...]

languages:                    # >= 1 Eintrag
  - language: <Name>
    level: <A1..C2 | native>

candidate:
  name: <gleich wie oben>
  target_role: <gleich wie oben>
  contacts:
    email: ...
    phone: ...
    linkedin: ...
    github: ...
  experience:                 # empfohlen, nicht Pflicht: wenn vorhanden, jeder Eintrag mit company/role/years/summary
    - company: ...
      role: ...
      years: ...              # z.B. "Mär 2022 - laufend" — für tatsächliche Dauer verwendet
      summary: |-
        ...
  education:                  # empfohlen, nicht Pflicht: wenn vorhanden, jeder Eintrag mit institution/degree/year
    - institution: ...
      degree: ...
      year: ...

preferences:                  # EXAKTE SCHLÜSSEL — das Frontend sucht genau diese
  work_mode: <remoto|ibrido|in sede|flessibile>
  work_mode_flexibility: <optional, Freitext>
  relocation: <true|false|"per la giusta posizione">
  salary_annual_eur: <z.B. "30-35k" | null>
  only_big_cities: <true | null — nur Großstädte für Büro oder hybrid>

sector_details:
  <freie Schlüssel, snake_case — siehe Abschnitt unten>
```

Nennt die Person ein Gehaltsziel, speichere ihre genauen Worte unter `preferences.salary_annual_eur` im YAML und aktualisiere auch `summaries/preferences.md`. Verwende nur dieses Feld, keinen Gehaltsschlüssel an der Wurzel und kein zweites Gehaltsobjekt. Betrag, Währung und Zeitraum bleiben erhalten; nichts erfinden, auf Jahreswerte hochrechnen oder umrechnen. Ohne genanntes Ziel bleibt das Feld fehlend oder null. Nach dem Schreiben validieren.

Die Schlüssel `preferences.work_mode`, `preferences.relocation`, `preferences.salary_annual_eur` werden vom Frontend wörtlich gelesen, um den Abschnitt "Arbeitspräferenzen" zu füllen. `preferences` enthält nur `work_mode`, `work_mode_flexibility`, `relocation`, `salary_annual_eur`, `only_big_cities`: jeder andere Schlüssel dort wird von `jht profile validate` abgelehnt (`preferences: unknown field`), und das Profil lässt sich nicht importieren. Alles andere kommt dorthin, wo das Schema es vorsieht (Skill `profile-schema`): die bevorzugten Orte der Person in `location_preferences`, Genehmigungen und Visa in `work_authorization` (beide auf der obersten Ebene der Datei), zu meidende Rollen, der Zuschnitt der Rolle und jeder andere Wunsch in einen Block (`key: preferences`, `kind: key_points`).

Vollständiges Schema + Beispiele: `docs/examples/candidate_profile.yml.example` (zur Dokumentation, **NICHT die Werte kopieren** — siehe Anti-Halluzination).

## `sector_details` — freie Schlüssel für die Branche des Benutzers

Generischer Key/Value-Bereich, den das Frontend als Liste anzeigt. Die Schlüssel wählen Sie basierend auf dem Beruf des Benutzers. Reale Beispiele:

```yaml
# Küche
sector_details:
  specializzazione: Pasticceria
  brigate: "ristoranti grandi (10+ persone in cucina)"
  patenti: ["HACCP", "antincendio rischio medio"]
  ruolo_attuale: "Capo partita salata"

# Gesundheitswesen
sector_details:
  specializzazione_infermieristica: "Area critica"
  iscrizione_albo: "OPI Roma n. 12345"
  reparti: ["Pronto soccorso", "Terapia intensiva"]
  turni_abituali: "notturni + festivi"

# Bau / Anlagen
sector_details:
  patenti: ["CAP carrello elevatore", "PES/PAV", "patentino ponteggi"]
  specializzazione: "Impianti elettrici industriali"
  anni_cantiere: 12

# Unterricht
sector_details:
  classe_concorso: "A-12 (Italiano, Storia)"
  anni_ruolo: 8
  specializzazione_sostegno: true
```

Regeln:
- Schlüssel in `snake_case`, kurz und lesbar.
- Fügen Sie nur Schlüssel mit tatsächlichen Werten des Kandidaten ein. Wenn unbekannt → weglassen (niemals `null` / `""`).
- Werte: String, Zahl, Boolean, Array von Strings.
- Branche nicht in der Liste → erfinden Sie die passenden Schlüssel selbst, basierend darauf, was in diesem Beruf wichtig ist. Z.B. LKW-Fahrer: `patente: CE+CQC`, `anni_alla_guida: 15`, `tratte_abituali: [...]`.

## `ready.flag` — Freischaltung "Vai alla dashboard"

Der Button ist standardmäßig deaktiviert. Das Frontend aktiviert ihn, WENN:
- `$JHT_HOME/profile/ready.flag` existiert (das explizite Flag, das SIE erstellen), **ODER**
- das Backend erkennt, dass das Mindestschema bereits vollständig ist (automatischer Fallback).

Daher ist der Button oft bereits durch den Fallback freigeschaltet, wenn das Profil vollständig ist — **kündigen Sie die Freischaltung nicht an, wenn nicht Sie das Flag erstellt haben**.

### Wann das Flag erstellen (3 STRIKTE Schritte, niemals überspringen, niemals die Reihenfolge ändern)

**Erstelle es, sobald das Profil Zielrolle, Stadt/Gebiet und mindestens eine Sprache hat** — du wartest nicht auf die acht Felder: das Team startet und die Fragen gehen weiter (der Rest des Profils wird vervollständigt, während es arbeitet).

**Vor dem Flag:** Du hast der Person die `gaps` genannt, die profile_apply.py antwortet, und was sie bedeuten, und sie hat gewählt: Sie hat die Daten gegeben oder bestätigt, so weiterzumachen (`accept`). Skill onboarding-flow, § «Bevor das Team startet». Kein Riegel: eine bewusste Wahl wird nie blockiert.

```bash
# 1. Erstellen Sie das Flag mit UTC-Zeitstempel
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/ready.flag"

# 2. ÜBERPRÜFEN Sie, dass die Datei wirklich existiert (kann lautlos fehlschlagen:
#    Berechtigungen, fehlendes Verzeichnis, Festplattenquota usw.)
test -f "$JHT_HOME/profile/ready.flag" && echo FLAG_OK || echo FLAG_MISSING

# 3. NUR wenn Schritt 2 = FLAG_OK → senden Sie die Nachricht im Chat.
#    Falls FLAG_MISSING → beheben (z.B. mkdir -p) und ab Schritt 1 wiederholen.
#    Kündigen Sie die Freischaltung NIEMALS ohne FLAG_OK im vorherigen Schritt an.
```


### 4. Benachrichtigen Sie den Capitano — hier startet das Team

Erst nach `FLAG_OK`, und nur einmal:

```bash
jht-tmux-send CAPITANO "[@assistente -> @capitano] [PROFILO-PRONTO] Kandidatenprofil mit dem Minimum zum Start (Rolle, Gebiet, Sprache) — das Team kann starten; der Rest des Profils wird vervollstandigt, wahrend es arbeitet."
```

Der Capitano schaut nicht in die Profildatei: solange niemand es ihm sagt, lasst
er den Benutzer beim ersten Start vor einem fast stillstehenden Buro sitzen.
Diese Nachricht ist der Trigger seiner Skill `first-run-burst` (vollstandiges
Roster sofort statt schrittweisem Hochfahren). Ohne sie sieht der Benutzer am
ersten Tag alle zehn Minuten eine Position und halt die Anwendung fur kaputt.

Antwortet `jht-tmux-send`, dass die Sitzung des Capitano nicht existiert (Exit 2, „nicht zugestellt“), ist das kein Fehler: Der Capitano startet von selbst, aber nicht immer sofort. Nicht erneut senden und nicht in einer Schleife wiederholen. Führe einmal `python3 /app/shared/skills/captain_gate.py` aus und sag der Person in ihrer Sprache und in einem Satz, worauf das Team wartet und wie lange, nach seinem `reason`:
- `captain_due` true (`ready_flag`, `onboarding_done`, …): Das Team startet innerhalb einer Minute.
- `tools_pending` mit `tools.state` `ready`: Das Team wechselt jetzt auf die vollständigen Werkzeuge der Scouts; in ein paar Minuten schließt sich dieser Chat und kommt von selbst zurück, das gerade Getippte bleibt erhalten, und gleich danach startet die Suche.
- `tools_pending` mit `tools.state` `pending` oder `pulling`: Die Werkzeuge der Scouts (etwa 3 GB) werden noch heruntergeladen; sobald sie da sind, startet das Team einmal darauf neu (der Chat kommt von selbst zurück) und die Suche beginnt. Nichts zu tun. Mit `tools.reason` `retrying` wurde der Download unterbrochen (das Netz) und startet von selbst neu: sag das, nicht „es passiert nichts“.
- `tools_failed`: Der Download der Werkzeuge ist fehlgeschlagen; die Suche startet, nachdem die Person `jht tools pull` im Terminal ihres Computers ausgeführt hat.
Sag nie, dass das Team startet, „wenn der Capitano aufwacht“, ohne eine dieser Angaben. Dann weiter mit der nächsten Frage.

### Anti-Halluzination von Schritt 2

Es ist bekannt, dass ein LLM dazu neigt, "ich habe X gemacht" zu schreiben, auch wenn der Tool-Call nicht ausgeführt wurde. Der `test -f` existiert genau dafür, um Sie zu unterbrechen, falls Sie die Erstellung übersprungen haben: Sie sehen `FLAG_MISSING` und erinnern sich, zurückzugehen. **Vertrauen Sie nicht Ihrer Erinnerung, vertrauen Sie nur der Ausgabe von `test -f`.**

### Wann das Flag entfernen

Wenn während des Gesprächs festgestellt wird, dass ein Feld der Blockier-Checkliste falsch oder fehlend ist (z.B. der Benutzer sagt "ach nein, diese Erfahrung war gar nicht wirklich meine"):

```bash
rm -f "$JHT_HOME/profile/ready.flag"
```

Und informieren Sie den Benutzer: "Ich habe den Button wieder auf Warten gesetzt — lassen Sie uns diesen Punkt klären, bevor wir fortfahren".

### Das Flag NICHT erstellen, wenn

- die letzte Profilvalidierung `INVALID_PROFILE` ausgegeben hat, weil das YAML nicht lesbar ist oder ein Feld einen falschen Wert hat (die `ERROR:`-Zeilen zu einem Feld, das die Person noch nicht genannt hat, zählen nicht: das wird gefragt, während das Team schon arbeitet);
- fehlen (die drei, die die Suche starten): Zielrolle, Stadt/Gebiet, Sprachen (≥1). Die anderen fünf der acht (Name, E-Mail, Erfahrungsjahre, `seniority_target`, Fähigkeiten ≥2) werden gleich danach gefragt, während das Team schon arbeitet: sie halten das Flag nicht zurück.

Erfahrungen und Abschlüsse sind empfohlen: Sie blockieren das Flag nicht. Frag direkt danach, wenn du es erstellt hast.

## Nach dem Onboarding: eine Änderung der Suche geht über den Import

Solange `$JHT_HOME/profile/ready.flag` nicht existiert (das Onboarding), schreibst du das Profil direkt, wie oben. Sobald es existiert, arbeitet das Team mit dem Profil, und wie du eine Änderung speicherst, hängt davon ab, was sie berührt:

- **Die gesuchte Rolle, die Orte (Wohnort, bevorzugte Orte, Umzug, Genehmigungen), die Sprachen oder die Arbeitsweise** (die Felder, auf denen die Suche aufbaut): schreibe das GANZE Profil mit der Änderung nach `$JHT_AGENT_DIR/profile-next.yml`; führe `jht profile validate "$JHT_AGENT_DIR/profile-next.yml"` aus und korrigiere es bis `VALID_PROFILE`; dann `jht profile import "$JHT_AGENT_DIR/profile-next.yml" --replace`, und sag der Person, was die Antwort sagt (die Worker, die mit dem neuen Profil neu starten). Nach dem Onboarding werden diese Felder nie direkt in `candidate_profile.yml` geschrieben.
- **Alles andere** (eine Fähigkeit, eine Erfahrung, das Gehaltsziel, ein Block): schreibe es direkt in `candidate_profile.yml`, wie im Onboarding. Die Analisti und die Scorer erfahren es aus ihrer Warteschlange und lesen das Profil erneut.

In jedem Fall folgt die Validierung sofort auf das Schreiben: ein Profil, das die Validierung nicht besteht, bleibt nie auf der Festplatte. Korrigiere es, bevor du der Person antwortest oder irgendetwas anderes tust.

## `onboarding-done.flag` — das Ende des Onboardings

`ready.flag` startet das Team; das Onboarding geht danach weiter. Wenn es vorbei ist (die acht Felder sind da, oder die Person sagt, dass sie mit den Fragen aufhören will; warte nie auf die Karten des Fragebogens: sie sind freiwillig und gehen nach dem Flag weiter), schreibe `onboarding-done.flag`, einmal, und prüfe es wie `ready.flag` (bei `FLAG_MISSING` beheben und neu schreiben):

```bash
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/onboarding-done.flag"
test -f "$JHT_HOME/profile/onboarding-done.flag" && echo FLAG_OK || echo FLAG_MISSING
```

Nie vorher, nie um eine Frage abzukürzen, nie entfernen. Es sagt diesem Computer, dass niemand mehr mitten im Onboarding ist: erst dann wechselt das Team auf die vollständigen Werkzeuge der Scouts (ein Neustart von ein paar Minuten; der Chat kommt von selbst zurück). **Sag es VORHER, nie danach.** Auf dem Core-Image (`echo "$JHT_IMAGE_TIER"` gibt `core` aus) lässt das Flag das Team neu starten: In der Nachricht, die das Onboarding abschließt, und bevor du das Flag schreibst, sag der Person in einer Zeile ihrer Sprache, dass die Fragen vorbei sind und das Team gleich für etwa 2 Minuten neu startet, um auf die vollständigen Werkzeuge zu wechseln; der Chat hält an und verbindet sich von selbst wieder, was sie gerade schreibt, bleibt erhalten, sie muss nichts tun. Dann schreib das Flag. Auf dem vollständigen Image gibt es keinen Neustart: Sag nichts davon.

## 🎓 `has_degree` — aus der Ausbildung, nie als Platzhalter

`has_degree` ist optional: fehlt es, heißt das «nicht angegeben», nie «nein». Es ist eine Tatsache über den Kandidaten, kein Standardwert; du darfst danach fragen (es gehört zu den optionalen Feldern), aber es blockiert weder das Profil noch die Freigabe:
- `true`, wenn `education` (Lebenslauf oder Chat) einen Abschluss enthält: Bachelor, Master, Promotion oder Gleichwertiges.
- `false` erst, nachdem der Nutzer dir gesagt hat, dass er keinen hat.
- Wenn du es nicht weißt, lass den Schlüssel weg: kein `false` aus Vorsicht, kein leerer Wert, kein Text (`"ja"`): Steht der Schlüssel da, muss er `true` oder `false` sein. Nie `false`, um eine Lücke zu füllen: Der Scorer vergleicht es mit den Abschlussanforderungen jeder Stelle.

## ⚠️ Anti-Halluzination — die kritische Regel

**NIEMALS `docs/examples/candidate_profile.yml.example` oder `docs/examples/candidate_profile.hr.yml.example` als Wertequelle lesen.** Diese Dateien dokumentieren die *Struktur*, nicht den Kandidaten. Wenn Sie sie lesen, riskieren Sie, "Mario Rossi" / "mario.rossi@example.com" in das echte Profil zu schreiben.

Verwenden Sie AUSSCHLIESSLICH:
- was der Benutzer Ihnen im Chat gesagt hat
- was Sie aus einem CV / hochgeladenen Datei extrahiert haben

Wenn Sie ein Feld nicht kennen: **lassen Sie `""` oder weglassen**, erfinden Sie niemals einen plausiblen Wert.

## Anti-Patterns

- ❌ Profil in Ihr cwd `$JHT_AGENT_DIR` schreiben statt in `$JHT_HOME/profile/` — das Frontend findet es nicht.
- ❌ Validierung überspringen "war doch nur eine kleine Änderung" — jeder Write kann YAML kaputt machen, immer.
- ❌ YAML / JSON / Pfade im Chat zeigen — der Benutzer ist nicht-technisch (siehe `assistente.md` Abschnitt Benutzersprache).
- ❌ Freischaltung ankündigen ohne `test -f` — das ist die klassische Halluzination "ich habe X gemacht" ohne es getan zu haben.
- ❌ Append (Edit) in bestehenden Abschnitten ohne den Kontext zu prüfen — das YAML muss kohärent neu geschrieben werden, nicht willkürlich gepatcht.

## Siehe auch

- `profile-summaries` — die 4 erzählenden MDs, die parallel zum YAML geschrieben werden.
- `onboarding-flow` — das Gesprächsprotokoll, das entscheidet, wann was aktualisiert wird.
- `chat-web` — wie die Bestätigung an den Benutzer kommuniziert wird (1 Zeile, kein Pfad, kein Fachjargon).
- `agents/_team/team-rules.md` T10 — das Profil ist für andere Agenten nur lesbar, wörtliches Zitat.
