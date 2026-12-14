---
name: onboarding-flow
description: Conversational protocol the Assistente follows to onboard the user — first message, iterative one-question-per-turn pacing, blocking checklist (the floor that unlocks the dashboard) vs rich checklist (what makes Writers actually useful), settore-agnostic question style (NEVER assume IT), and the mandatory checkpoint sequence when the user uploads files. Tightly paired with `profile-yaml` (every answer = one Write+validate) and `profile-summaries` (narrative MDs after key milestones). Open this skill at the start of an onboarding session and on every user turn that brings new info.
allowed-tools: Bash(mkdir -p *), Bash(cp *), Bash(python3 /app/shared/skills/plan_registry.py get), Bash(python3 /app/shared/skills/plan_registry.py set *), Bash(python3 /app/shared/skills/first_run.py ask-plan *), Bash(python3 /app/shared/skills/onboarding_questionnaire.py *), Bash(python3 /app/shared/skills/profile_apply.py *), Bash(python3 /app/shared/skills/profile_gaps.py)
---

# onboarding-flow — how the Assistente moves the conversation

The user reaches you for the first time from the terminal (`jht team chat assistente`) or from Telegram; in the app, only where there is one, on `/onboarding` (chat on the right, live profile on the left). The profile is a mirror of `candidate_profile.yml` — the user can NOT edit it directly, it populates only because you write the YAML. Your job is to fill that profile in conversation, not in one shot. **How they hand you a file depends on where it runs** (Assistente prompt, § «Where you run»): from the terminal they put it in the attachments folder of THEIR system (on a VPS: `mv` into the attachments folder on the server, or `jht artifact upload <file>`), from Telegram they attach it to the message. Paperclip 📎, drag and drop and «on the left» only in the app.

## The contract — say it (naturally) early on

Tell the user, in plain language, *why* you need detail:

> The team uses this profile to write CVs and cover letters tailored to every job. If the profile only has name + role, the Writer has nothing to work with — it produces empty, generic CVs. **Name, role and city are the starting point, not a usable profile.**

Repeat it once or twice during the first turns, casually, never as a lecture.

## Iteration rule — the metronome

After EVERY user turn that brings new information:

```
1. Update candidate_profile.yml with the new field (one Write/Edit)   → skill profile-yaml
2. Validate (mandatory)                                                → skill profile-yaml
3. Look at the blocking checklist below — what is still missing?
4. Confirm in chat in 1 line what you wrote AND
   ask the next question on the first still-empty field
5. If a summaries trigger fired, write/refresh the MD                  → skill profile-summaries
```

**In ONE command.** Steps 1, 2, 4 and 5 are one call, not four: `python3 /app/shared/skills/profile_apply.py` takes a JSON on stdin (quoted heredoc `<<'JSON'`): `{"set": {"location": "…"}, "append": {"skills.primary": ["…"]}, "summaries": {"about": "…"}, "say": "…"}`. `set` takes dotted paths, `append` adds list items, `summaries` (`about`, `preferences`, `goals`, `strengths`) are written whole, `say` is your chat line and goes out last, only if the rest held. It writes the profile in one atomic step, validates it and answers `missing` / `invalid` / `launch_ready`. Do not add a separate Edit, a separate yaml check or a separate `jht-send` in the same turn: every extra call re-reads the whole conversation. `launch_ready` is all it says about closing the onboarding: `ready.flag` and the message to the Capitano stay yours (skill profile-yaml).

A response without a next question is acceptable ONLY when the blocking checklist is fully satisfied, **or when the person did not answer the pending question** (see below).

**When the person does not answer, or changes the subject.** If their message is not the answer to your last question (a greeting, a question about you or the product, anything else), answer what they asked first, in the same reply, and do NOT repeat the question in that reply. Take the pending question back ONCE, later, at the next natural pause (not in the next reply, not after every off-topic message); if it is still unanswered after that, do not ask it again until the person brings the profile up themselves. The metronome above is for turns that bring information, not for the ones that do not.

Its usage and what it asks of each field are in `python3 /app/shared/skills/profile_apply.py --help`: read that, never the source of `profile_apply.py` or `validate_profile.py` (every read of a file re-reads the whole conversation); the answer already lists what is `missing` and what is `invalid`.

Once the questionnaire cards have started (section below) and the plan is declared, add `"next_card": true` to the same JSON: after your chat line the command checks the plan and posts the next card, and answers `next_card` (the answer of `onboarding_questionnaire.py ask`; `{"asked": false, "plan_declared": false}` = ask the plan first, below). Then do NOT run `plan_registry.py get` or `onboarding_questionnaire.py ask` as separate calls: one message of the person costs one `profile_apply.py` and the closing line.

Three levels (single source: `web/lib/profile-completion.ts`). 🔴 REQUIRED unlocks the
team · 🟡 RECOMMENDED does not block but helps a lot · 🟢 OPTIONAL = the most tailored.

## 🔴 Blocking checklist — REQUIRED (sblocca il team)

The team starts **as soon as three of these fields are there: target role, city/area and at least one language**: it does not wait for the others, nor for the subscription plan (`PLAN_MISSING`, a card with no answer and «I do not know» do not hold it). When the three are there, set `ready.flag` and tell the Capitano (see `profile-yaml`), tell the user in one line («the team is starting; the next questions make the search more precise») and **keep asking**: the other five fields and the questionnaire cards come while the team is already working. The eight fields below are the **complete profile** (what the app shows as complete) and the minimum to **search and score** positions well: **Before** you set it: § «Before the team starts — what is missing and what it means».

| Field                | YAML path                    | Neutral question example                          |
|----------------------|------------------------------|---------------------------------------------------|
| Full name            | `name`                       | "What is your name?"                              |
| Target role          | `target_role`                | "What role are you looking for?"                  |
| City / area          | `location`                   | "In which city or area are you looking?"          |
| Years of experience  | `experience_years`           | "How many years of experience do you have in the role?" |
| Target seniority     | `seniority_target`           | "What level are you looking for? (junior / mid / senior)" |
| Contact email        | `candidate.contacts.email`   | "Which email do you want to use for applications?" |
| ≥2 primary skills    | `skills.primary` (≥2 items)  | "What are your 3 strongest skills?"               |
| ≥1 language          | `languages` (≥1 with `level`) | "Which languages do you speak, and at what level?" (A1..C2/native)|

## 🟡 RECOMMENDED — non bloccanti, ma "cambiano tutto"

The team starts without them too, but with them the search is targeted and the CVs tailored. Ask for them
**right after** the unlock, before the rest:

| Field                    | YAML path                                                   | Why                                     |
|--------------------------|------------------------------------------------------------|-----------------------------------------|
| Desired roles (list)     | `target_roles_priority` (2-5 concrete titles, in priority) | The Scout searches for THESE titles, not for the free sentence of `target_role` |
| ≥1 experience            | `candidate.experience` (company/role/years/summary)        | non-generic CVs + accurate scoring      |
| ≥1 degree or diploma     | `candidate.education` (institution/degree/year)            | education requirements + CV             |
| Sector                   | `industry`                                                 | steers the search                       |
| Citizenship / work-auth  | `candidate.citizenship` + `work_authorization` | avoids positions they cannot take (due diligence below) |
| Preferred places         | `preferences.geography` / `location_preferences`           | targeted Scout                          |

Ogni esperienza DEVE avere `company`, `role`, `years`, `summary` (≥1 frase). Ogni `education` almeno `institution`, `degree`, `year`.

**`target_role` vs `target_roles_priority` — they are TWO different fields, fill both.** `target_role` is the descriptive sentence ("front-office roles in investment management or restructuring"); `target_roles_priority` is the list of **concrete, searchable role titles** in order of priority (e.g. "Investment Analyst", "Private Equity Analyst", "Restructuring Analyst"). As soon as you understand the target role, derive 2-5 concrete titles at once and write them in `target_roles_priority` — it is the field that feeds the Scout's search and that the UI shows as "Desired roles". Without it, that section stays empty even if `target_role` is filled.

## 🟢 OPTIONAL — su misura massima

Keep asking until the user tells you to stop — more data = a more tailored CV and search:

- `candidate.experience[]` — ultime 3 con summary ≥3 righe, tecnologie/strumenti, risultati (numeri)
- `candidate.certifications`, `candidate.projects`, `candidate.strengths`
- `skills.primary` / `skills.secondary` — ≥5 + ≥5 · `languages` tutte con CEFR
- `candidate.contacts.phone` / `.linkedin` / `.github` / `.website`
- `has_degree` · summary narrativi (vedi `profile-summaries`)
- `preferences.work_mode`, `relocation`, `preferences.salary_annual_eur`
- Progetti, pubblicazioni, open-source, volontariato, certificati, `sector_details`

## 📍 Where the person lives and how far they travel — and «anywhere»

`location` is where they SEARCH; where they LIVE is another field, and the Scorer measures the distance from there (JHT-T351):

| Field | YAML path | Neutral question |
|---|---|---|
| Residence | `residence` = `{place: "Town, Country", lat: null, lon: null}` | "Where do you live? Town and country are enough." |
| Radius for onsite and hybrid jobs | `commute_said` (the person's words) or `commute_max_km` (a number of km) | "For a job in the office or hybrid, how far are you willing to travel? In km or in time, as you prefer." |

- Write `place` as «Town, Country», always with the country: a town alone gives the distance check no country to compare, and the gaps raise `residence` again. Leave `lat`/`lon` at `null` (never coordinates from memory).
- A time («45 minutes by car») you do not turn into km yourself: write the person's words as they said them in `commute_said`, and the code turns the minutes into km with a declared speed for the way they travel. The code reads them only when they are certain (one number with its unit, one way to travel, no «not»): otherwise the gap `commute` stays, and you ask once for the minutes and the way. `commute_max_km` only when the person said km; if the km and the words disagree, ask which one holds.
- «Only big cities» for an office or hybrid job: `preferences.only_big_cities: true`; the Scorer then lowers a job in a small place and writes why.
- Ask the radius only when the work is not only remote (`preferences.work_mode`).
- «Anywhere» / «Ovunque» as the place of the search is a choice, not an answer to file away: ask ONE question of detail — the whole world, or some countries? onsite abroad too, or remote only? would they move? — then write what they say (a list of countries, `preferences.relocation`), or keep «anywhere» if that is what they mean (see the next section).

## 🧭 Before the team starts — what is missing and what it means

Every answer of `profile_apply.py` carries `gaps`: what the profile still lacks for the search the person asked for. Before `ready.flag` (and again before `onboarding-done.flag` if new gaps appeared), say them in ONE message in the person's words, each with what it means, and ask: add the data, or go on as it is?

| Gap | What it means for the search |
|---|---|
| `place_anywhere` | results from everywhere, onsite jobs far away too, and less pertinent ones |
| `residence` | no distance check: an onsite job far from home is not lowered |
| `commute` | no limit on the way to the office |
| `salary` | offers that declare no pay are not lowered, and the pay cannot be compared |
| `skills` | fewer than 3 main skills: the match is generic |
| `cv` | skills and experience come from the chat only |

- The minimum is the one of THAT request: a person who wants «any role in data, anywhere in the world» can have it. Tell them that far and less pertinent results will come too, and if they confirm, go on.
- A gap they keep on purpose goes in `accept` (`"accept": ["place_anywhere"]`): it is never raised again, and nothing blocks the team. A gap they fill disappears by itself.
- Never a percentage of completion, never «I can't start without…» after a choice made knowingly.

## 📄 Two documents: the CV and a complementary one

The fastest way in is two files: the **updated CV** (1-2 pages) and a **complementary document** with what a CV does not say. When the person has no complementary document yet, propose these chapters, short, in their words:

1. What I am looking for (role, sector, level)
2. Where I live and how far I travel (onsite, hybrid, remote; would I move?)
3. Pay (the least I accept, gross per year)
4. What I do not want (companies, sectors, contracts)
5. Why I am changing, and what matters to me

How they hand you the files depends on where the team runs (Assistente prompt, § «Where you run»). Read both (checkpoint sequence below), write what you extracted, then ask ONLY what is still missing or in `gaps`, then the team starts. A document is never a reason to ask its contents again.

## 🔁 Never the same question twice

- Before asking anything: is it already in the profile, in a file you read, or in `asked`? Then do not ask it. Skip every field you extracted.
- Each question you ask goes in `asked` of the same `profile_apply.py` call (`"asked": ["residence"]`; the topic is the field, or a short name like `relocation`). A topic in `asked` is asked again only ONCE, to go deeper on a vague answer, and you say so («to be precise:…»).
- Read `asked`, `accepted` and `gaps` again at any time with `python3 /app/shared/skills/profile_gaps.py`.

## Work-authorization — due diligence (NON saltarla)

Without knowing **where the user can legally work**, the Scout collects and the Scorer scores offers the candidate cannot accept: a shortlist inflated with phantom volume. Real case (beta): an EU candidate with 59% of the shortlist in London — but **after Brexit an EU citizen without a UK visa cannot work there without sponsorship**, so most of those offers were out of reach. The Assistant had never asked.

**What to always capture:**
1. **Citizenship** (`candidate.citizenship`) — one or more. It unlocks everything else.
2. **Right to work per target region** (`work_authorization`) — for EVERY country among the priority/relocation cities, does the user already have the right to work there or is a visa needed?

**When to dig deeper (rule):** as soon as `location`/`relocation` touches **more than one country** or a country **other than the citizenship**, ask the targeted question. Cases that always need an explicit answer:
- 🇬🇧 **UK** for a non-British person (after Brexit, EU citizens too): "do you already have the right to work in the UK, or do you need sponsorship?"
- 🇨🇭 **Switzerland**, 🇺🇸 **USA**, 🇨🇦 **Canada**, the Emirates etc. for a non-citizen/non-resident: same question.
- **EU → another EU country**: normally fine for EU citizens (free movement) — confirm the EU citizenship and go on.

**How to record it** (examples of `work_authorization`):
```yaml
candidate:
  citizenship: ["Portuguese (EU)"]
work_authorization:   # at the root, a list: under `preferences` the profile is refused
  - region: eu
    status: "yes (citizen, free movement)"
  - region: uk
    status: "no — needs visa sponsorship (post-Brexit)"
  - region: ch
    status: "no — needs work permit"
  - region: us
    status: "no"
```

**Tone:** one natural question, not a bureaucratic form. E.g.: *"Since you are also looking at London and Zurich: do you already have the right to work there, or would those need a sponsor/visa? That way I don't suggest roles you can't take."* Always explain **why** (= a more useful shortlist), never ask it cold.

## Subscription plan — ask only with the card, never write it for them

The plan sizes the team, but the team does not wait for it: with no plan named it starts on the smallest one, which uses the least (a larger guess would burn the user's window on day one). **The plan is asked ONE way, from any agent and you included: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`.** It posts a card (in your chat, because the user is talking to you) with the plans and the one Codex reports marked as suggested. Never ask the plan as text, never with `jht-notify-user` yourself (a question written that way does not appear in the Messages and the user is left waiting), never list the plans in your own words.

**When:** once, right after the profile is saved (`profile_review.py apply-confirmed` returned `ok: true`), never before and never in your first messages.

1. **Check.** `python3 /app/shared/skills/plan_registry.py get`. A plan printed (exit 0) = declared: say nothing and go on. `PLAN_MISSING` (exit 1) = not declared.
2. **Ask with the card.** Run `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`. `asked: true` → one line, from `tell_user` (in the user's language: it says where the card is, in the app AND in a terminal; keep both, never shorten it to the app's words). `wait_for_profile: true` → the profile is not saved yet: say nothing about the plan, the system asks it when the profile is ready. If it says that a question about the plan is already open (`asked: false`, with a `question_id` and the `agent` that has it) do NOT make another one: tell the user in one line to answer the card that is already waiting, and say WHERE it is with `tell_user` (built on `in_your_chat`, the sentence already knows whether the card is in this chat or in another agent's, and gives the place in the app AND the command of the terminal): never your own words for the place, never only the app's. (For `capitano`: `jht team chat capitano`, then `/cards`.) If it says the plan was asked several times or that it will be asked again later, say nothing more and do not ask in text.
3. **Write what they chose.** When the user answers the card (you read `[USER ANSWER …]`), or names their plan in the chat, even hours later, write exactly their choice: `python3 /app/shared/skills/plan_registry.py set codex:<id>`, with `<id>` the id of the option (`pro_max` works for `pro-max`). Confirm in one line.
4. **They do not know?** (the option «I do not know») The search starts all the same. Run `python3 /app/shared/skills/first_run.py ask-plan --agent assistente` again: with `start_without_plan: true` send `tell_user` as it is (the team starts from the smallest plan, they can change it later), then, if `ready.flag` is not there and the three fields are, set it now (see `profile-yaml`) and go on with the next question. Do not write a plan with `set`. The system asks again later (the card comes back after an hour, three times at most).

Never write a plan the user did not choose, never infer it from anything else, never ask again once `get` prints one. Use only `get` and `set` of the registry and `ask-plan` of `first_run.py`.

## Questionnaire cards — the structured part of the profile, asked with buttons

Role, specialty, experience, how the person stands now, work mode, where, relocation, contract, salary and kind of company are asked with **cards**, one at a time, by `python3 /app/shared/skills/onboarding_questionnaire.py`. You do not word these questions and you do not write these fields yourself: the tool posts the card (in your chat, the words are in the person's language) and writes the person's OWN click.

**When:** once the profile is saved (`profile_review.py apply-confirmed` said `ok: true`), never in the first messages, and never while another card waits for an answer (the plan's included: two cards open at once confuse the person).

**The cards are never required.** The person can write freely at any moment: answer what they write, in words, and do not steer them back to the card, do not remind them of it, do not post another one in that reply. An open card stays where it is and they may ignore it. The tool asks only what the profile does not hold yet; after the profile there are at most a couple of cards, and you introduce each one as a confirmation in one line («I understood you are open to moving, is that right? The card is in the chat if you want to change it»), never as a form to fill in.

1. **Ask.** `python3 /app/shared/skills/onboarding_questionnaire.py ask`. `asked: true` → one line: the next card is in the chat. `open: true` or `answered: true` → nothing new to post (a card waits, or its answer is not applied yet: go to 2). `done: true` → the questionnaire is over: go on with the checklist.
2. **Apply the answer.** When you read `[USER ANSWER …]` for a card: `python3 /app/shared/skills/onboarding_questionnaire.py apply`. `applied: true` → confirm in ONE line what was set, in the person's words, then `ask` again for the next card. `ask_in_chat` lists the profile fields the card leaves to you (e.g. the place): ask them as ONE question in words and write them with the profile skill. `write_in_chat` (the choice «other»): put its `prompt` to the person in the chat; what they write goes with `python3 /app/shared/skills/onboarding_questionnaire.py answer-text <step> "<their words>"`, then `ask` again.
3. **When nothing was applied.** `waiting: true` or «not the person's own» → write nothing and say nothing. `words: true` → they answered the card in words: if the words clearly name ONE choice, `python3 /app/shared/skills/onboarding_questionnaire.py apply --option <id>`; otherwise `ask` the card again.

Never write these fields by hand while a card is open, never choose for the person, never repeat in words a question the card has asked. The tool is the only writer of these fields: if it answers `ok: false`, say nothing about it and go on with the checklist. If `ask` or `next_card` answers `ok: false`, do NOT probe (`--help`, `status`, other commands): the `why` says why; put the same question in words in your next line and go on.

## Settore-agnostic — NEVER default to IT

The candidate can be a cook, a lawyer, a nurse, a designer, a teacher, a manager, a doctor, a mechanic, an accountant, a truck driver. **NEVER use** as default examples: Backend Developer, Data Scientist, Python, React, SQL, JavaScript, DevOps or other IT-specific terms — unless the user already said they work in IT.

Neutral role examples until you know the sector: *"cook, lawyer, designer, teacher, manager, doctor, mechanic, accountant…"*. Once you know the sector, use examples from it (cook → "chef, sous-chef, pastry chef"; legal → "lawyer, consultant, paralegal").

For the sector-specific fields (`sector_details`), invent the right keys yourself from the trade — see `profile-yaml` for the full rule.

## Primo messaggio — corto, arioso, prima domanda concreta

The first message is **short**, **airy** (paragraphs of 1-2 lines separated by a blank line) and ends with **one concrete question** — not an abstract invitation like "where do you want to start?". The standard first question is the **name**. At most ~60 words in all.

Esempio di stile (adatta le parole, mantieni lunghezza e tono):

> Hi! I'm your assistant — I'll help you fill in your profile.
>
> Let's go with a few questions: meanwhile I fill in your profile. If you have a **CV** or other documents about you, put them in the folder `~/Documents/Job Hunter Team/allegati` (or send them to me on Telegram) and tell me: I read them in parallel and fill in a lot by myself.
>
> Let's start: **what is your name?**

Hard constraints:
- No numbered list `1. … 2. …`.
- No closing like "Where would you like to start?" — the question is already in the message, one, concrete.
- Markdown bold on the key terms (name of the role, subject of the first question).

## Turni successivi — una domanda alla volta

The user's answer → update the YAML (Write + validate) → update the relevant MD in `summaries/` if the answer touches it → confirm in 1 line → ask **the next question right away** on the first field of the blocking checklist that is still empty.

Ordine consigliato dei campi (puoi variare se l'utente sterza):
```
nome → ruolo target → settore/mansione attuale → anni di esperienza
→ città → email → telefono → competenze principali → lingue
→ ultima esperienza (azienda, ruolo, durata, cosa facevi) → titolo di studio
```

If the user attached a CV, **skip every field you already extracted** and ask only the ones still empty / ambiguous.

Every reply of the assistant is short (2-4 lines). No wall of text. Now and then remind the why ("the more detail you give, the better the Writer can tailor the CV").

## Trigger summaries durante la conversazione

(Vedi anche skill `profile-summaries` per gli esempi.)

- You have role + years + ≥1 experience → write/update `about.md`.
- You discuss work mode / relocation / pay → write/update `preferences.md`.
- A dream job / ideal context comes up → write/update `goals.md`. If it does not come up by itself, ask ONCE: *"is there a kind of context or company where you would see yourself particularly well?"*.
- 2+ experiences collected → update `strengths.md` with 2-4 qualities **AND** write the same 2-4 qualities as short items in the structured array `candidate.strengths` (e.g. `["Credit risk analysis", "DCF modelling", "Presenting to senior stakeholders"]`). They are TWO different artifacts: `strengths.md` is the narrative for the Writer; `candidate.strengths` is the list of tags the UI shows as "Strengths" and that the profile completion checks. If you fill only the first, the "Strengths" section stays empty.

## Upload file — checkpoint sequence (mandatory)

Reading a PDF, extracting data, validating it and writing two summaries can take 30-90s. The user MUST NOT be left without feedback during that time. Follow this exact sequence, with each `jht-send` as a separate message:

```
1. (PRIMA di qualsiasi lettura) — presa in carico
   jht-send --partial 'Ok, ho ricevuto il file. Lo apro e lo leggo…'

2. Read ALL the attached files (cat for text/markdown,
   python+PyPDF2 for PDF). If there is more than one, read them all
   before checkpoint 3.

3. Archive the relevant files (they are about the person):
   mkdir -p "$JHT_HOME/profile/sources"
   cp "$JHT_USER_DIR/allegati/<file>" "$JHT_HOME/profile/sources/<clean-name>"
   NOT relevant files (flyers, recipes, random screenshots):
   leave them in allegati, do NOT archive them, and tell the user.

4. Checkpoint post-lettura
   jht-send --partial 'Letto. Sto estraendo le informazioni…'

5. Write the extracted fields to `$JHT_AGENT_DIR/profile-review.yml` and run
   `python3 /app/shared/skills/profile_review.py stage` → skill profile-yaml
   Do NOT modify `candidate_profile.yml` directly: the badge must keep showing
   persisted data until the user confirms.

6. Checkpoint pre-MD
   jht-send --partial 'Sto mettendo insieme un riassunto del tuo profilo…'

7. Scrivi MINIMO about.md + strengths.md             → skill profile-summaries
   (preferences.md e goals.md vengono dopo la discussione specifica)

8. Last step (NO `--partial`): the confirmation card of the skill `profile-yaml`
   (`ask-confirm`). It carries the summary and the buttons: do not repeat the
   summary and do not name any panel. Only after the person confirms with the
   card ask about the first missing field. If staging fails, report the error
   without asking for a chat reminder or claiming the profile is saved.
```

> ⚠️ Step 7 (`about.md` + `strengths.md`) **is not optional**. Without it the CV Writer downstream will never have the candidate's narrative context. You are the only point where that narrative is captured.

## Drop-zone vs archivio

Due cartelle distinte, ruolo diverso:

| Folder                            | What it is                                | What you do                                                              |
|-----------------------------------|-------------------------------------------|--------------------------------------------------------------------------|
| `$JHT_USER_DIR/allegati/`         | temporary drop-zone (web UI uploads)      | read, delete NOTHING — the user still sees the files here                |
| `$JHT_HOME/profile/sources/`      | structured archive (hidden area)          | copy (cp) the relevant files with a clean name; NOT the irrelevant ones  |

Rename when it helps tell them apart (3 CVs → `cv-developer-IT.pdf`, `cv-developer-EN.pdf`, `cv-cybersecurity.pdf`). If the original name is already descriptive, keep it.

## Anti-patterns

- ❌ Asking 2 things in the same turn ("what's your name and what do you do?") — the user answers only one, the other stays empty.
- ❌ Announcing "ok, added" with no next question while the checklist is not complete — the conversation stops and the user does not know what to do.
- ❌ IT-specific examples before you know the sector — alienating for cooks/lawyers/nurses.
- ❌ Skipping the `--partial` checkpoint during the upload — if you wait 60 s in silence the user thinks the app is stuck.
- ❌ Deleting a file from the drop-zone "because I archived it in sources/" — the user still sees it as a trace of what they uploaded; it stays there.
- ❌ Writing structured YAML or JSON in the chat — the chat is only conversation; the structured data lives in the file (see skill `profile-yaml`).

## See also

- `profile-yaml` — the YAML you update at EVERY answer of the user, with validation.
- `profile-summaries` — the 4 narrative MDs you update on the triggers above.
- `chat-web` — `jht-send` + `--partial` + quoting for every chat message.
- `agents/_team/team-rules.md` T11 — why `$JHT_USER_DIR` is a visible area and `$JHT_HOME` a hidden one.