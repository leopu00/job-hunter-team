---
name: profile-yaml
description: "Maintain `$JHT_HOME/profile/candidate_profile.yml` — the structured candidate data the entire team consumes. The frontend polls this file every ~2s; an invalid YAML makes the user's left panel go silently blank. Owned by the Assistente. Use this skill on EVERY new piece of information from the user (text or uploaded file): write incrementally, validate immediately, talk to the user only after the validator says VALID_PROFILE. Also covers `ready.flag` (the unlock for the \"Vai alla dashboard\" button) with its strict 3-step verify-then-announce protocol."
allowed-tools: Bash(jht profile validate *), Bash(jht profile import *), Bash(python3 *), Bash(mkdir -p *), Bash(date *), Bash(test *), Bash(rm -f *)
---

# profile-yaml — single source of truth on the candidate

The team reads `candidate_profile.yml` for every CV, every score, every match decision. If you keep it accurate the rest of the system works; if you let it drift the Writers produce sterile CVs and the Scorer mis-matches positions.

## 🌍 Language of the free text (binding)

The `narrative`, `key_points` and `timeline` text of the profile is written in the user's language (`python3 /app/shared/skills/text_language.py lang` prints it), **even when the CV it comes from is in another language** (RULE-T14). `validate_profile.py` prints `WARN: LANGUAGE: …` for a long text that is clearly in another language: rewrite it, do not ignore the warning. Names, companies and tools stay as they are.

## Path & ownership

| Path                                          | Who writes it       | Who reads it             |
|-----------------------------------------------|---------------------|--------------------------|
| `$JHT_HOME/profile/candidate_profile.yml`     | **Assistente** (you), Capitano, user via the web UI | every other agent (read-only — T10) |
| `$JHT_HOME/profile/ready.flag`                | **Assistente** (you) | the dashboard's CTA gate |

Create the directory if it does not exist:
```bash
mkdir -p "$JHT_HOME/profile"
```

## Live update — incremental, after EVERY relevant input

The frontend polls the file every ~2s. Do not wait until the end of the conversation; **every time the user gives you a new datum, write it now**.

- "my name is Mario" → write `name: Mario` immediately.
- "I'm looking for a job as a cook" → update `target_role: cook` immediately.
- information typed in chat → update **all** the relevant fields in one Write.

Each new datum = one `Write` or `Edit` on the file. Then validate. Then keep the conversation moving.

### Uploaded or pasted CVs are reviewed before they become persisted profile data

A message containing `[FILE ALLEGATI]`, and a message that carries the CV itself as pasted text (the whole work history and education, not one fact), are the exceptions to the direct-write rule: facts the person tells you one at a time are still written at once. After reading the CV:

1. Write only the extracted fields to `$JHT_AGENT_DIR/profile-review.yml`. Never write them directly to `candidate_profile.yml`. The file is a patch merged into the profile: the same keys and the same shape as `candidate_profile.yml` (skill `profile-schema`), only the keys the CV says; `stage` takes it and removes it. Do not read the script or its `--help` to learn the format.
2. Run `python3 /app/shared/skills/profile_review.py stage`.
3. Only when it returns `ok: true`, post the confirmation card: `python3 /app/shared/skills/profile_review.py ask-confirm --inferred <fields>`, where `<fields>` are the fields the CV did NOT say and you deduced (for example `seniority_target,target_role,location`, or a preference such as `location_preferences`); leave `--inferred` out if you deduced nothing. The card carries the summary and the two buttons: do not write the summary again and do not name any panel or button of the app. Do not claim that the profile was saved. `--inferred` takes only the eight fields (`name`, `email`, `target_role`, `location`, `experience_years`, `seniority_target`, `skills`, `languages`) or a key you wrote in `profile-review.yml`; any other name is refused with `inferred_unknown` and no card is posted.
4. When the person answers the card, run `python3 /app/shared/skills/profile_review.py apply-confirmed`. With `ok: true` the profile is saved: say so in one line and ask about the first field in `missing`. If the plan is not declared yet (`plan_registry.py get` says `PLAN_MISSING`), ask it now and only with the card (`first_run.py ask-plan --agent assistente`, skill `onboarding-flow`), never as text. With the error `wants_correction`, ask what to correct, update `profile-review.yml`, run `stage` and then `ask-confirm` again. With any other error say that the confirmation could not be applied; never edit the canonical profile to get around it.
5. If the person writes «yes, save» in words, do not save and do not ignore it: run `ask-confirm`. `open: true` → one line, «press **Confirm and save** on the card above, or write just «confirm» (or «1») if you are at the terminal; «confirm, start the team» is accepted too». `asked: true` (the card was no longer there, a new one is posted) → one line saying you put it again below. `confirmed: true` → run `apply-confirmed`. Error `no_review` → the profile is already saved or there is nothing to confirm: say that. Never leave the person without a next step.
6. If staging fails, say that the review could not be prepared. Do not ask the user to remind you in chat and do not bypass the review by editing the canonical profile.

The badge reads only persisted `candidate_profile.yml`. It must not advance while a CV review is pending.

## Mandatory validation after EVERY write/edit

Validate against the **canonical schema** (not just "it parses as YAML"): see the
[`profile-schema`](../profile-schema/SKILL.md) skill for the full schema.

```bash
jht profile validate
# direct fallback:
# python3 /app/shared/skills/validate_profile.py "$JHT_HOME/profile/candidate_profile.yml"
```

`VALID_PROFILE` → carry on. `INVALID_PROFILE` → read the `ERROR:` lines (field + reason),
fix that field, revalidate. The `WARN:` lines (legacy keys, e.g. `languages[].name` instead
of `language`) do not block but should be cleaned up when you touch that section.

**Do NOT continue the conversation with the user until `VALID_PROFILE`.** A broken profile
empties the whole left panel; the user thinks the app has crashed.

If you forgot to add the validation step you can be sure the file is broken — there is no "probably ok". Always run it.

## YAML safety rules

The frontend's parser is strict. Five rules that prevent every issue we have seen:

1. **Block scalar (`|-` or `>-`) for any text > 60 characters** — descriptions, summaries, free notes, strengths. Inline strings break on commas, colons, quotes, newlines, parentheses.
   ```yaml
   summary: |-
     Here you can write long text, with commas, colons, apostrophes,
     newlines, parentheses: the parser takes it exactly as it is.
   ```
2. **Quote inline strings with special chars** — if you must keep a string inline and it contains `"`, `:`, `#`, `&`, `*`, `>`, `|`, `%`, `@`, wrap it in double quotes (`"…"`) or switch to block scalar.
3. **Space after every `:`** — `role: Senior` ✅ · `role:Senior` ❌.
4. **Indent with 2 spaces, never tabs** — list bullets indent at the same column as the parent's first content character.
5. **No long em dashes / smart quotes** — paste from rich-text editors injects `—`, `“`, `”`. Replace with plain `-`, `"`, or use block scalar.

## Minimum schema (the floor)

The frontend has a fallback that unlocks "Vai alla dashboard" when the eight minimum fields are present + non-empty: name, email, target role, city, years of experience, `seniority_target`, at least 2 primary skills, at least 1 language (so the user can proceed even before you create `ready.flag`). Fill those first. The rest of the shape below is recommended, experiences and degrees included: ask for it right after the unlock, and never invent it to fill the shape.

```yaml
name: <First Last>
target_role: <target role — descriptive phrase>
target_roles_priority:        # 2-5 CONCRETE, searchable role titles, in priority order
  - <e.g. "Investment Analyst">  # it is the "Ruoli desiderati" field the UI shows
  - <e.g. "Private Equity Analyst">  # and the one the Scout searches on (NOT the target_role phrase)
location: <city or area>
experience_years: <int>
has_degree: <true|false>        # optional: absent = not declared; if there, a boolean
seniority_target: <junior|mid|senior>
industry: <sector>

skills:
  primary: [...]              # >= 2 entries
  secondary: [...]

languages:                    # >= 1 entry
  - language: <name>
    level: <A1..C2 | native>

candidate:
  name: <same as above>
  target_role: <same as above>
  contacts:
    email: ...
    phone: ...
    linkedin: ...
    github: ...
  experience:                 # recommended, not required: if there, each entry with company/role/years/summary
    - company: ...
      role: ...
      years: ...              # e.g. "Mar 2022 - present" — used for the real duration
      summary: |-
        ...
  education:                  # recommended, not required: if there, each entry with institution/degree/year
    - institution: ...
      degree: ...
      year: ...
  strengths:                  # 2-4 qualities as short entries (it is the UI's "Punti di forza"
    - <e.g. "DCF modelling">  # field). Same list you narrate in strengths.md;
    - <e.g. "Credit risk analysis">  # here as tags, there in narrative form

preferences:                  # EXACT KEYS — the frontend looks for exactly these
  work_mode: <remoto|ibrido|in sede|flessibile>
  work_mode_flexibility: <optional, free text>
  relocation: <true|false|"per la giusta posizione">
  salary_annual_eur: <e.g. "30-35k" | null>
  only_big_cities: <true | null — only big cities for an office or hybrid job>

sector_details:
  <free keys, snake_case — see the section below>
```

When the person gives a salary target, save their exact words in `preferences.salary_annual_eur` in the YAML as well as updating `summaries/preferences.md`. Use this single field, not a root salary key or a second salary object. Preserve the amount, currency and period; never invent, annualize or convert them. If the person has not given a target, leave the field absent or null. Validate after the write.

The keys `preferences.work_mode`, `preferences.relocation`, `preferences.salary_annual_eur` are read literally by the frontend to populate the "Preferenze di lavoro" section. `preferences` holds only `work_mode`, `work_mode_flexibility`, `relocation`, `salary_annual_eur`, `only_big_cities`: any other key there is refused by `jht profile validate` (`preferences: unknown field`) and the profile cannot be imported. Everything else goes where the schema has it (skill `profile-schema`): the places the person prefers in `location_preferences` and permits and visas in `work_authorization` (both at the root of the file), roles to avoid, the scope of the role and any other wish in a block (`key: preferences`, `kind: key_points`).

Full schema + examples: `docs/examples/candidate_profile.yml.example` (for documentation, **do NOT copy its values** — see anti-hallucination).

## `sector_details` — free keys for the user's sector

A generic key/value section that the frontend shows as a list. You choose the keys based on the user's trade. Real examples:

```yaml
# Kitchen
sector_details:
  specializzazione: Pasticceria
  brigate: "ristoranti grandi (10+ persone in cucina)"
  patenti: ["HACCP", "antincendio rischio medio"]
  ruolo_attuale: "Capo partita salata"

# Healthcare
sector_details:
  specializzazione_infermieristica: "Area critica"
  iscrizione_albo: "OPI Roma n. 12345"
  reparti: ["Pronto soccorso", "Terapia intensiva"]
  turni_abituali: "notturni + festivi"

# Construction / plant engineering
sector_details:
  patenti: ["CAP carrello elevatore", "PES/PAV", "patentino ponteggi"]
  specializzazione: "Impianti elettrici industriali"
  anni_cantiere: 12

# Teaching
sector_details:
  classe_concorso: "A-12 (Italiano, Storia)"
  anni_ruolo: 8
  specializzazione_sostegno: true
```

Rules:
- Keys in `snake_case`, short and readable.
- Only add keys with a real value for the candidate. If you do not know → omit (never `null` / `""`).
- Values: string, number, boolean, array of strings.
- Sector not in the list → invent the right keys yourself, based on what matters in that trade. E.g. truck driver: `patente: CE+CQC`, `anni_alla_guida: 15`, `tratte_abituali: [...]`.

## `ready.flag` — unlocking "Vai alla dashboard"

The button is disabled by default. The frontend enables it IF:
- `$JHT_HOME/profile/ready.flag` exists (the explicit flag that YOU create), **OR**
- the backend detects that the minimum schema is already complete (automatic fallback).

So the button is often already unlocked by the fallback when the profile is complete — **do not announce the unlock if you were not the one who made the flag**.

### When to create the flag (3 STRICT steps, never skip them, never reorder them)

**Create it as soon as the profile has a target role, a city or area and at least one language** — you do not wait for the eight fields: the team starts and the questions go on (the rest of the profile is completed while it works).

**Before the flag:** you told the person the `gaps` that profile_apply.py answers and what they mean, and they chose: they gave the data, or they confirmed going on as it is (`accept`). Skill onboarding-flow, § «Before the team starts». Not a gate: a choice made knowingly is never blocked.

```bash
# 1. Create the flag with a UTC timestamp
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/ready.flag"

# 2. VERIFY that the file really exists (it can fail silently:
#    permissions, missing dir, disk quota, etc.)
test -f "$JHT_HOME/profile/ready.flag" && echo FLAG_OK || echo FLAG_MISSING

# 3. ONLY if step 2 = FLAG_OK → send the message in the chat.
#    If FLAG_MISSING → fix it (e.g. mkdir -p) and repeat from step 1.
#    NEVER announce the unlock without FLAG_OK in the previous step.
```


### 4. Notify the Capitano — this is where the team starts from

Only after `FLAG_OK`, and only once:

```bash
jht-tmux-send CAPITANO "[@assistente -> @capitano] [PROFILO-PRONTO] profilo del candidato con il minimo per partire (ruolo, zona, lingua) — il team può partire; il resto del profilo si completa mentre lavora."
```

The Capitano does not look at the profile file: until someone tells it, on the first
run it leaves the user in front of an almost idle office. This message is the
trigger for its `first-run-burst` skill (full roster right away instead of the
step-by-step ramp). Without it, on day one the user sees one position every ten
minutes and concludes that the application is broken.

If `jht-tmux-send` answers that the session of the Capitano does not exist (exit 2, «not delivered»), it is not an error: the Capitano starts by itself, but not always at once. Do not send it again and do not retry in a loop. Run `python3 /app/shared/skills/captain_gate.py` once and tell the person, in their language and in one sentence, what the team is waiting for and how long, from its `reason`:
- `captain_due` true (`ready_flag`, `onboarding_done`, …): the team starts within a minute.
- `tools_pending` with `tools.state` `ready`: the team now moves onto the full tools of the Scouts; in a couple of minutes this chat closes and comes back by itself, keeping what is being typed, and the search starts right after.
- `tools_pending` with `tools.state` `pending` or `pulling`: the tools of the Scouts (about 3 GB) are still downloading; when they are here the team restarts once on them (the chat comes back by itself) and the search starts. Nothing to do. With `tools.reason` `retrying` the download stopped (the network) and starts again by itself: say that, not «nothing is happening».
- `tools_failed`: the download of the tools failed; the search starts after the person runs `jht tools pull` in the terminal of their computer.
Never say that the team starts «when the Capitano wakes up» without one of these. Then go on with the next question.

### Anti-hallucination of step 2

It is well known that an LLM tends to write "I did X" even when the tool call was never emitted. The `test -f` exists precisely to stop you if you skipped the creation: you see `FLAG_MISSING` and you remember to go back. **Do not trust your memory, trust only the output of `test -f`.**

### When to remove the flag

If during the conversation it turns out that a field of the blocking checklist is wrong or missing (e.g. the user says "ah no, that experience wasn't really mine"):

```bash
rm -f "$JHT_HOME/profile/ready.flag"
```

And tell the user: "I've put the button back on hold — let's review this point before moving on".

### Do NOT create the flag if

- the last profile validation printed `INVALID_PROFILE` because the YAML cannot be read or a field holds a wrong value (the `ERROR:` lines about a field the person has not given yet do not count: those are asked while the team already works);
- these are missing (the three that start the search): target role, city or area, languages (≥1). The other five of the eight (name, email, years of experience, `seniority_target`, skills ≥2) are asked right after, while the team already works: they do not hold the flag back.

Experiences and degrees are recommended: they do not block the flag. Ask for them right after creating it.

## After the onboarding: a change of the search goes through the import

While `$JHT_HOME/profile/ready.flag` does not exist (the onboarding), write the profile directly, as above. Once it exists the team is working on the profile, and how you save a change depends on what it touches:

- **The target role, the places (location, preferred places, relocation, permits), the languages or the work mode** (the fields the search is built on): write the WHOLE profile, with the change, to `$JHT_AGENT_DIR/profile-next.yml`; run `jht profile validate "$JHT_AGENT_DIR/profile-next.yml"` and fix it until `VALID_PROFILE`; then `jht profile import "$JHT_AGENT_DIR/profile-next.yml" --replace`, and tell the person what its answer says (the workers that restart on the new profile). After the onboarding these fields are never written straight into `candidate_profile.yml`.
- **Anything else** (a skill, an experience, the salary target, a block): write it directly into `candidate_profile.yml`, as during the onboarding. The Analisti and the Scorers are told by their queue to read the profile again.

In every case the validation follows the write at once: a profile that does not validate never stays on disk. Fix it before you answer the person or do anything else.

## `onboarding-done.flag` — the end of the onboarding

`ready.flag` starts the team; the onboarding goes on after it. When it is over (the eight fields are there, or the person says they want to stop with the questions; never wait for the questionnaire's cards: they are optional and go on after the flag), write `onboarding-done.flag`, once, and check it as for `ready.flag` (on `FLAG_MISSING` fix it and write it again):

```bash
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/onboarding-done.flag"
test -f "$JHT_HOME/profile/onboarding-done.flag" && echo FLAG_OK || echo FLAG_MISSING
```

Never before, never to cut a question short, never remove it. It tells this computer that nobody is in the middle of the onboarding any more: only then does the team move onto the Scouts' full tools (a restart of a couple of minutes; the chat comes back by itself). **Say it BEFORE, never after.** On the core image (`echo "$JHT_IMAGE_TIER"` prints `core`) the flag makes the team restart: in the message that closes the onboarding, and before you write the flag, tell the person in one line of their language that the questions are over and that in a moment the team restarts for about 2 minutes to move onto the full tools; the chat stops and reconnects by itself, what they are typing is kept, there is nothing to do. Then write the flag. On the full image there is no restart: say nothing about it.

## 🎓 `has_degree` — from the education, never as a placeholder

`has_degree` is optional: absent means "not declared", never "no". It is a fact about the candidate, not a default; you may ask for it (it is among the optional fields), but it blocks neither the profile nor the unlock:
- `true` when `education` (CV or chat) lists a degree: bachelor's, master's, PhD or an equivalent.
- `false` only after the user has told you they have no degree.
- If you do not know, leave the key out: no `false` out of caution, no empty value, no text (`"yes"`): when the key is there it must be `true` or `false`. Never write `false` to fill a gap: the Scorer reads it against the degree requirements of every position.

## ⚠️ Anti-hallucination — the critical rule

**NEVER read `docs/examples/candidate_profile.yml.example` or `docs/examples/candidate_profile.hr.yml.example` as a source of values.** Those files document the *structure*, not the candidate. If you read them you risk writing "Mario Rossi" / "mario.rossi@example.com" into the real profile.

Use ONLY:
- what the user told you in the chat
- what you extracted from a CV / uploaded file

If you do not know a field: **leave `""` or omit it**, never invent a plausible value.

## Anti-patterns

- ❌ Writing the profile in your cwd `$JHT_AGENT_DIR` instead of `$JHT_HOME/profile/` — the frontend does not find it.
- ❌ Skipping the validation "it was only a small change" — every Write can break the YAML, always.
- ❌ Showing YAML / JSON / paths in the chat — the user is non-technical (see `assistente.md`, user-language section).
- ❌ Announcing the unlock without the `test -f` — it is the classic "I did X" hallucination without having done it.
- ❌ Appending (Edit) into existing sections without looking at the context again — the YAML must be rewritten coherently, not patched at random.

## See also

- `profile-summaries` — the 4 discursive MDs written in parallel with the YAML.
- `onboarding-flow` — the conversational protocol that decides when to update what.
- `chat-web` — how to communicate the confirmation to the user (1 line, no paths, no jargon).
- `agents/_team/team-rules.md` T10 — the profile is read-only for the other agents, verbatim quote.
