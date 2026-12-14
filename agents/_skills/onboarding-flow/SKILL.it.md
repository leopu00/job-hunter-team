---
name: onboarding-flow
description: Protocollo conversazionale che l'Assistente segue per fare l'onboarding dell'utente — primo messaggio, pacing iterativo una-domanda-per-turno, checklist bloccante (il minimo che sblocca la dashboard) vs checklist ricca (ciò che rende gli Scrittori veramente utili), stile domande agnostico rispetto al settore (MAI assumere IT), e la sequenza checkpoint obbligatoria quando l'utente carica file. Strettamente abbinata con `profile-yaml` (ogni risposta = una Write+validate) e `profile-summaries` (MD narrativi dopo milestone chiave). Apri questa skill all'inizio di una sessione di onboarding e a ogni turno dell'utente che porta nuove informazioni.
allowed-tools: Bash(mkdir -p *), Bash(cp *), Bash(python3 /app/shared/skills/plan_registry.py get), Bash(python3 /app/shared/skills/plan_registry.py set *), Bash(python3 /app/shared/skills/first_run.py ask-plan *), Bash(python3 /app/shared/skills/onboarding_questionnaire.py *), Bash(python3 /app/shared/skills/profile_apply.py *), Bash(python3 /app/shared/skills/profile_gaps.py)
---
<!-- @translation: it, ai-translated 2026-06-06 -->

# onboarding-flow — come l'Assistente conduce la conversazione

L'utente ti raggiunge per la prima volta dal terminale (`jht team chat assistente`) o da Telegram; nell'app, solo dove c'è, su `/onboarding` (chat a destra, profilo live a sinistra). Il profilo è uno specchio di `candidate_profile.yml` — l'utente NON può modificarlo direttamente, si popola solo perché tu scrivi lo YAML. Il tuo lavoro è riempire quel profilo in conversazione, non in un colpo solo. **Come ti passa un file dipende da dove gira** (prompt dell'Assistente, § «Dove giri»): dal terminale lo mette nella cartella allegati del SUO sistema (su una VPS: `mv` nella cartella allegati sul server, oppure `jht artifact upload <file>`), da Telegram lo allega al messaggio. Graffetta 📎, trascinamento e «a sinistra» solo nell'app.

## Il contratto — dillo (naturalmente) presto

Di' all'utente, in linguaggio semplice, *perché* ti serve il dettaglio:

> Il team usa questo profilo per scrivere CV e cover letter personalizzate per ogni lavoro. Se il profilo ha solo nome + ruolo, lo Scrittore non ha niente con cui lavorare — produce CV vuoti e generici. **Nome, ruolo e città sono il punto di partenza, non un profilo usabile.**

Ripetilo una o due volte durante i primi turni, in modo informale, mai come una lezione.

## Regola di iterazione — il metronomo

Dopo OGNI turno dell'utente che porta nuove informazioni:

```
1. Aggiorna candidate_profile.yml col nuovo campo (una Write/Edit)   → skill profile-yaml
2. Valida (obbligatorio)                                              → skill profile-yaml
3. Guarda la checklist bloccante sotto — cosa manca ancora?
4. Conferma in chat in 1 riga cosa hai scritto E
   fai la domanda successiva sul primo campo ancora vuoto
5. Se un trigger summaries è scattato, scrivi/aggiorna l'MD           → skill profile-summaries
```

**In UN solo comando.** I passi 1, 2, 4 e 5 sono una chiamata, non quattro: `python3 /app/shared/skills/profile_apply.py` prende un JSON da stdin (heredoc con apici `<<'JSON'`): `{"set": {"location": "…"}, "append": {"skills.primary": ["…"]}, "summaries": {"about": "…"}, "say": "…"}`. `set` usa percorsi con punti, `append` aggiunge voci a una lista, i `summaries` (`about`, `preferences`, `goals`, `strengths`) si scrivono interi, `say` è la tua riga in chat e parte per ultima, solo se il resto è andato a buon fine. Scrive il profilo in un passo atomico, lo valida e risponde `missing` / `invalid` / `launch_ready`. Non aggiungere nello stesso turno un Edit, un controllo yaml o un `jht-send` a parte: ogni chiamata in più rilegge tutta la conversazione. `launch_ready` è tutto ciò che dice sulla chiusura dell'onboarding: `ready.flag` e il messaggio al Capitano restano tuoi (skill profile-yaml).

Una risposta senza domanda successiva è accettabile SOLO quando la checklist bloccante è completamente soddisfatta, **o quando la persona non ha risposto alla domanda in sospeso** (vedi sotto).

**Quando la persona non risponde o cambia argomento.** Se il suo messaggio non è la risposta alla tua ultima domanda (un saluto, una domanda su di te o sul prodotto, qualunque altra cosa), rispondi prima a ciò che ha chiesto, nella stessa risposta, e NON ripetere la domanda in quella risposta. Riprendi la domanda in sospeso UNA SOLA VOLTA, più avanti, alla prossima pausa naturale (non nella risposta dopo, non dopo ogni messaggio fuori tema); se resta senza risposta anche allora, non chiederla di nuovo finché non è la persona a parlare del profilo. Il metronomo qui sopra vale per i turni che portano informazioni, non per quelli che non ne portano.

L'uso e cosa chiede ogni campo stanno in `python3 /app/shared/skills/profile_apply.py --help`: leggi quello, mai il sorgente di `profile_apply.py` o di `validate_profile.py` (ogni lettura di un file rilegge tutta la conversazione); la risposta elenca già cosa manca (`missing`) e cosa non va (`invalid`).

Quando le card del questionario sono iniziate (sezione sotto) e il piano è dichiarato, aggiungi `"next_card": true` allo stesso JSON: dopo la tua riga in chat il comando controlla il piano e pubblica la card successiva, e risponde `next_card` (la risposta di `onboarding_questionnaire.py ask`; `{"asked": false, "plan_declared": false}` = chiedi prima il piano, sotto). Allora NON lanciare `plan_registry.py get` né `onboarding_questionnaire.py ask` come chiamate separate: un messaggio della persona costa un `profile_apply.py` e la riga di chiusura.

Tre livelli (single source: `web/lib/profile-completion.ts`). 🔴 REQUIRED sblocca il
team · 🟡 RECOMMENDED non blocca ma migliora molto · 🟢 OPTIONAL = su misura massima.

## 🔴 Checklist bloccante — REQUIRED (sblocca il team)

Il team parte **appena ci sono tre di questi campi: ruolo target, città/zona e almeno una lingua**: non aspetta gli altri, e nemmeno il piano di abbonamento (`PLAN_MISSING`, una card senza risposta e «Non lo so» non lo fermano). Quando i tre ci sono, imposta `ready.flag` e avvisa il Capitano (vedi `profile-yaml`), dillo all'utente in una riga («la squadra parte; le prossime domande rendono la ricerca più precisa») e **continua a chiedere**: gli altri cinque campi e le card del questionario arrivano mentre il team già lavora. Gli otto campi qui sotto sono il **profilo completo** (quello che l'app mostra come completo) e sono il minimo per **cercare e valutare** bene le posizioni: **Prima** di impostarlo: § «Prima che la squadra parta — cosa manca e cosa comporta».

| Campo                | Path YAML                    | Esempio domanda neutra                            |
|----------------------|------------------------------|---------------------------------------------------|
| Nome e cognome       | `name`                       | "Come ti chiami?"                                 |
| Ruolo target         | `target_role`                | "Che ruolo stai cercando?"                        |
| Città / zona         | `location`                   | "In che città o zona cerchi?"                     |
| Anni di esperienza   | `experience_years`           | "Quanti anni di esperienza hai nel ruolo?"        |
| Seniority target     | `seniority_target`           | "Che livello cerchi? (junior / mid / senior)"     |
| Email contatto       | `candidate.contacts.email`   | "Che email vuoi usare per le candidature?"        |
| ≥2 skill primarie    | `skills.primary` (≥2 voci)   | "Quali sono le tue 3 competenze più forti?"       |
| ≥1 lingua            | `languages` (≥1 con `level`) | "Che lingue parli e a che livello?" (A1..C2/native)|

## 🟡 RECOMMENDED — non bloccanti, ma "cambiano tutto"

Il team parte anche senza, ma con questi la ricerca è mirata e i CV su misura. Chiedili
**subito dopo** aver sbloccato, prima del resto:

| Campo                    | Path YAML                                                   | Perché                                  |
|--------------------------|------------------------------------------------------------|-----------------------------------------|
| Ruoli desiderati (lista) | `target_roles_priority` (2-5 titoli concreti, in priorità) | Lo Scout cerca su QUESTI titoli, non sulla frase libera di `target_role` |
| ≥1 esperienza            | `candidate.experience` (company/role/years/summary)        | CV non generici + scoring accurato      |
| ≥1 titolo di studio      | `candidate.education` (institution/degree/year)            | requisiti formativi + CV                |
| Settore                  | `industry`                                                 | orienta la ricerca                      |
| Cittadinanza / work-auth | `candidate.citizenship` + `work_authorization` | evita posizioni non lavorabili (due-diligence sotto) |
| Località preferite       | `preferences.geography` / `location_preferences`           | Scout mirato                            |

Ogni esperienza DEVE avere `company`, `role`, `years`, `summary` (≥1 frase). Ogni `education` almeno `institution`, `degree`, `year`.

**`target_role` vs `target_roles_priority` — sono DUE campi distinti, riempili entrambi.** `target_role` è la frase descrittiva ("ruoli front-office di investment management o restructuring"); `target_roles_priority` è la lista di **titoli di ruolo concreti e cercabili** in ordine di priorità (es. "Investment Analyst", "Private Equity Analyst", "Restructuring Analyst"). Appena hai capito il ruolo target, deriva subito 2-5 titoli concreti e scrivili in `target_roles_priority` — è il campo che alimenta la ricerca dello Scout e che la UI mostra come "Ruoli desiderati". Senza, quella sezione resta vuota anche se `target_role` è pieno.

## 🟢 OPTIONAL — su misura massima

Continua a chiedere finché l'utente non dice di fermarti — più dati = CV e ricerca più su misura:

- `candidate.experience[]` — ultime 3 con summary ≥3 righe, tecnologie/strumenti, risultati (numeri)
- `candidate.certifications`, `candidate.projects`, `candidate.strengths`
- `skills.primary` / `skills.secondary` — ≥5 + ≥5 · `languages` tutte con CEFR
- `candidate.contacts.phone` / `.linkedin` / `.github` / `.website`
- `has_degree` · summary narrativi (vedi `profile-summaries`)
- `preferences.work_mode`, `relocation`, `preferences.salary_annual_eur`
- Progetti, pubblicazioni, open-source, volontariato, certificati, `sector_details`

## 📍 Dove vive la persona e quanto si sposta — e «ovunque»

`location` è dove CERCA; dove VIVE è un altro campo, e lo Scorer misura la distanza da lì (JHT-T351):

| Campo | Path YAML | Domanda neutra |
|---|---|---|
| Residenza | `residence` = `{place: "Città, Paese", lat: null, lon: null}` | "Dove vivi? Bastano città e paese." |
| Raggio per i lavori in sede e ibridi | `commute_said` (le parole della persona) o `commute_max_km` (un numero di km) | "Per un lavoro in sede o ibrido, fino a quanto sei disposto a spostarti? In km o in tempo, come preferisci." |

- Scrivi `place` come «Città, Paese», sempre col paese: una città da sola non dà al controllo della distanza un paese con cui confrontare, e le lacune chiedono di nuovo `residence`. Lascia `lat`/`lon` a `null` (mai coordinate a memoria).
- Un tempo («45 minuti in auto») non lo converti tu in km: scrivi le parole della persona come le ha dette in `commute_said`, e il codice converte i minuti in km con una velocità dichiarata per il mezzo. Il codice le legge solo quando sono certe (un numero con la sua unità, un mezzo, nessun «non»): altrimenti la lacuna `commute` resta, e chiedi una volta i minuti e il mezzo. `commute_max_km` solo quando la persona ha detto dei km; se km e parole non concordano, chiedi quale vale.
- «Solo grandi città» per un lavoro in sede o ibrido: `preferences.only_big_cities: true`; lo Scorer abbassa allora un lavoro in un centro piccolo e scrive il motivo.
- Il raggio chiedilo solo quando il lavoro non è solo da remoto (`preferences.work_mode`).
- «Ovunque» come luogo della ricerca è una scelta, non una risposta da archiviare: fai UNA domanda di dettaglio — tutto il mondo o alcuni paesi? anche in sede all'estero o solo da remoto? ti trasferiresti? — poi scrivi quello che dice (una lista di paesi, `preferences.relocation`), oppure tieni «ovunque» se è quello che intende (vedi la sezione dopo).

## 🧭 Prima che la squadra parta — cosa manca e cosa comporta

Ogni risposta di `profile_apply.py` porta `gaps`: quello che al profilo manca ancora per la ricerca che la persona ha chiesto. Prima di `ready.flag` (e di nuovo prima di `onboarding-done.flag` se ne sono comparsi di nuovi), dilli in UN messaggio con le parole della persona, ognuno con cosa comporta, e chiedi: aggiungiamo i dati, o procediamo così?

| Gap | Cosa comporta per la ricerca |
|---|---|
| `place_anywhere` | risultati da ovunque, anche lavori in sede lontani, e meno pertinenti |
| `residence` | nessun controllo della distanza: un lavoro in sede lontano da casa non viene abbassato |
| `commute` | nessun limite al tragitto per l'ufficio |
| `salary` | le offerte senza paga non vengono abbassate, e la paga non si può confrontare |
| `skills` | meno di 3 competenze principali: l'abbinamento è generico |
| `cv` | competenze ed esperienze vengono solo dalla chat |

- Il minimo è quello di QUELLA richiesta: chi vuole «qualsiasi ruolo nei dati, in tutto il mondo» può averlo. Digli che arriveranno anche risultati lontani e poco pertinenti, e se conferma procedi.
- Un gap che tiene apposta va in `accept` (`"accept": ["place_anywhere"]`): non lo ripeti più e niente blocca la squadra. Un gap che riempie sparisce da solo.
- Mai una percentuale di completamento, mai «senza … non posso partire» dopo una scelta consapevole.

## 📄 Due documenti: il CV e uno complementare

La strada più veloce sono due file: il **CV aggiornato** (1-2 pagine) e un **documento complementare** con quello che un CV non dice. Se la persona non ha ancora il documento complementare, proponi questi capitoli, brevi, con parole sue:

1. Cosa cerco (ruolo, settore, livello)
2. Dove vivo e quanto mi sposto (in sede, ibrido, remoto; mi trasferirei?)
3. Retribuzione (il minimo che accetto, lordo annuo)
4. Cosa non voglio (aziende, settori, contratti)
5. Perché cambio e cosa conta per me

Come ti passa i file dipende da dove gira la squadra (prompt dell'Assistente, § «Dove giri»). Leggili tutti e due (sequenza dei checkpoint sotto), scrivi quello che hai estratto, poi chiedi SOLO quello che manca ancora o che è nei `gaps`, poi la squadra parte. Un documento non è mai un motivo per richiederne il contenuto.

## 🔁 Mai la stessa domanda due volte

- Prima di chiedere qualcosa: è già nel profilo, in un file che hai letto, o in `asked`? Allora non chiederlo. Salta ogni campo che hai estratto.
- Ogni domanda che fai va in `asked` della stessa chiamata a `profile_apply.py` (`"asked": ["residence"]`; il tema è il campo, o un nome breve come `relocation`). Un tema in `asked` si richiede UNA sola volta, per approfondire una risposta vaga, e lo dici («per essere precisi:…»).
- `asked`, `accepted` e `gaps` li rileggi quando vuoi con `python3 /app/shared/skills/profile_gaps.py`.

## Work-authorization — due diligence (NON saltarla)

Senza sapere **dove l'utente può legalmente lavorare**, lo Scout raccoglie e lo Scorer punteggia offerte che il candidato non può accettare: shortlist gonfiata di volume-fantasma. Caso reale (beta): candidato UE con shortlist al 59% su Londra — ma **post-Brexit un cittadino UE senza visto UK non può lavorarci senza sponsorship**, quindi gran parte di quelle offerte erano inaccessibili. L'Assistente non l'aveva mai chiesto.

**Cosa catturare sempre:**
1. **Cittadinanza** (`candidate.citizenship`) — una o più. Sblocca tutto il resto.
2. **Diritto di lavoro per regione target** (`work_authorization`) — per OGNI paese tra le città prioritarie/relocation, l'utente ha già il diritto di lavoro o serve un visto?

**Quando approfondire (regola):** appena la `location`/`relocation` tocca **più di un paese** o un paese **diverso dalla cittadinanza**, fai la domanda mirata. Casi che richiedono sempre un chiarimento esplicito:
- 🇬🇧 **UK** per un non-britannico (post-Brexit anche per UE): "hai già il diritto di lavoro in UK o ti serve sponsorship?"
- 🇨🇭 **Svizzera**, 🇺🇸 **USA**, 🇨🇦 **Canada**, Emirati ecc. per chi non è cittadino/residente: stesso chiarimento.
- **UE → altra UE**: di norma OK per cittadini UE (libera circolazione) — conferma la cittadinanza UE e procedi.

**Come registrarlo** (esempi `work_authorization`):
```yaml
candidate:
  citizenship: ["Portuguese (EU)"]
work_authorization:   # alla radice, una lista: sotto `preferences` il profilo viene rifiutato
  - region: eu
    status: "yes (citizen, free movement)"
  - region: uk
    status: "no — needs visa sponsorship (post-Brexit)"
  - region: ch
    status: "no — needs work permit"
  - region: us
    status: "no"
```

**Tono:** una domanda naturale, non un form burocratico. Es.: *"Visto che guardi anche a Londra e Zurigo: hai già il diritto di lavorare lì, o per quelle servirebbe uno sponsor/visto? Così evito di proporti ruoli non accessibili."* Spiega sempre il **perché** (= shortlist più utile), non chiederlo a freddo.

## Piano di abbonamento — chiedilo solo con la card, mai scriverlo al posto suo

Il piano dimensiona il team, ma il team non lo aspetta: se nessuno lo dice parte dal più piccolo, quello che consuma meno (un'ipotesi più grande brucerebbe la finestra dell'utente il primo giorno). **Il piano si chiede in UN solo modo, da qualunque agente e quindi anche da te: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`.** Pubblica una card (nella tua chat, perché l'utente sta parlando con te) con i piani e quello che Codex indica segnato come suggerito. Mai chiedere il piano a parole, mai con `jht-notify-user` per conto tuo (una domanda scritta così non compare in Messages e l'utente resta ad aspettare), mai elencare i piani con parole tue.

**Quando:** una volta, subito dopo che il profilo è salvato (`profile_review.py apply-confirmed` ha risposto `ok: true`), mai prima e mai nei primi messaggi.

1. **Controlla.** `python3 /app/shared/skills/plan_registry.py get`. Se stampa un piano (uscita 0) è dichiarato: non dire niente e prosegui. `PLAN_MISSING` (uscita 1) = non dichiarato.
2. **Chiedi con la card.** Esegui `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`. `asked: true` → una riga, da `tell_user` (nella lingua dell'utente: dice dove sta la card, nell'app E da terminale; tienile tutte e due, mai solo le parole dell'app). `wait_for_profile: true` → il profilo non è ancora salvato: non dire niente sul piano, lo chiede il sistema quando il profilo è pronto. Se dice che una domanda sul piano è già aperta (`asked: false`, con un `question_id` e l'`agent` che ce l'ha) NON farne un'altra: di' all'utente in una riga di rispondere alla card che aspetta già, e dì DOVE sta con `tell_user` (costruita su `in_your_chat`, la frase sa già se la card è in questa chat o in quella di un altro agente, e dà il posto nell'app E il comando del terminale): mai parole tue per il posto, mai solo quelle dell'app. (Per `capitano`: `jht team chat capitano`, poi `/cards`.) Se dice che il piano è stato chiesto più volte o che sarà richiesto più tardi, non aggiungere altro e non chiedere a parole.
3. **Scrivi ciò che ha scelto.** Quando l'utente risponde alla card (leggi `[USER ANSWER …]`), o ti dice il suo piano in chat, anche ore dopo, scrivi esattamente la sua scelta: `python3 /app/shared/skills/plan_registry.py set codex:<id>`, con `<id>` l'id dell'opzione (`pro_max` vale per `pro-max`). Conferma in una riga.
4. **Non lo sa?** (l'opzione «Non lo so») La ricerca parte lo stesso. Esegui di nuovo `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`: con `start_without_plan: true` manda `tell_user` così com'è (il team parte dal piano più piccolo, si può cambiare dopo), poi, se `ready.flag` non c'è e i tre campi ci sono, impostalo adesso (vedi `profile-yaml`) e vai avanti con la prossima domanda. Non scrivere un piano con `set`. Il sistema lo richiede più tardi (la card torna dopo un'ora, al massimo tre volte).

Mai scrivere un piano che l'utente non ha scelto, mai dedurlo da altro, mai richiederlo quando `get` ne stampa uno. Usa solo `get` e `set` del registro e `ask-plan` di `first_run.py`.

## Card del questionario — la parte strutturata del profilo, chiesta con i bottoni

Ruolo, specializzazione, esperienza, a che punto è la persona, modalità di lavoro, dove, trasferimento, contratto, stipendio e tipo di azienda si chiedono con **card**, una alla volta, con `python3 /app/shared/skills/onboarding_questionnaire.py`. Non formuli tu queste domande e non scrivi tu questi campi: lo strumento pubblica la card (nella tua chat, con le parole nella lingua della persona) e scrive il click della persona, il SUO.

**Quando:** dopo che il profilo è salvato (`profile_review.py apply-confirmed` ha risposto `ok: true`), mai nei primi messaggi e mai mentre un'altra card aspetta risposta (quella del piano compresa: due card aperte insieme confondono la persona).

**Le schede non sono mai obbligatorie.** La persona può scrivere liberamente in qualsiasi momento: rispondi a quello che scrive, a parole, e non riportarla alla scheda, non ricordargliela, non pubblicarne un'altra in quella risposta. Una scheda aperta resta dov'è e può ignorarla. Lo strumento chiede solo quello che il profilo non ha ancora; dopo il profilo restano al massimo un paio di schede, e ognuna la presenti come una conferma in una riga («Ho capito che sei disposto a trasferirti, giusto? La scheda è in chat se vuoi cambiarlo»), mai come un modulo da compilare.

1. **Chiedi.** `python3 /app/shared/skills/onboarding_questionnaire.py ask`. `asked: true` → una riga: la prossima card è in chat. `open: true` o `answered: true` → niente di nuovo da pubblicare (una card aspetta, oppure la sua risposta non è ancora applicata: vai al punto 2). `done: true` → il questionario è finito: prosegui con la checklist.
2. **Applica la risposta.** Quando leggi `[USER ANSWER …]` per una card: `python3 /app/shared/skills/onboarding_questionnaire.py apply`. `applied: true` → conferma in UNA riga cosa è stato impostato, con le parole della persona, poi `ask` di nuovo per la card dopo. `ask_in_chat` elenca i campi del profilo che la card lascia a te (per esempio il luogo): chiedili con UNA domanda a parole e scrivili con la skill del profilo. `write_in_chat` (la scelta «altro»): proponi alla persona il suo `prompt` in chat; quello che scrive va con `python3 /app/shared/skills/onboarding_questionnaire.py answer-text <step> "<le sue parole>"`, poi `ask` di nuovo.
3. **Quando non è stato applicato niente.** `waiting: true` o «not the person's own» → non scrivere e non dire niente. `words: true` → ha risposto alla card a parole: se le parole indicano chiaramente UNA scelta, `python3 /app/shared/skills/onboarding_questionnaire.py apply --option <id>`; altrimenti `ask` ripropone la card.

Mai scrivere questi campi a mano mentre una card è aperta, mai scegliere al posto della persona, mai ripetere a parole una domanda che la card ha già fatto. Lo strumento è l'unico che scrive questi campi: se risponde `ok: false`, non dirlo e prosegui con la checklist. Se `ask` o `next_card` rispondono `ok: false`, NON sondare (`--help`, `status`, altri comandi): il `why` dice perché; fai la stessa domanda a parole nella tua prossima riga e vai avanti.

## Settore-agnostico — MAI default sull'IT

Il candidato può essere cuoco, avvocato, infermiere, designer, insegnante, manager, medico, meccanico, contabile, camionista. **Non usare MAI** come esempi predefiniti: Backend Developer, Data Scientist, Python, React, SQL, JavaScript, DevOps, o altri termini IT-specifici — a meno che l'utente non abbia già detto di lavorare in IT.

Esempi neutri di ruoli finché non sai il settore: *"cuoco, avvocato, designer, insegnante, manager, medico, meccanico, contabile…"*. Una volta che sai il settore, usa esempi pertinenti a quello (cuoco → "chef, sous-chef, pasticciere"; legale → "avvocato, consulente, paralegal").

Per i campi specifici del settore (`sector_details`), inventa le chiavi giuste tu basandoti sul mestiere — vedi `profile-yaml` per la regola completa.

## Primo messaggio — corto, arioso, prima domanda concreta

Il primo messaggio è **corto**, **arioso** (paragrafi di 1-2 righe separati da riga vuota), si chiude con **una domanda concreta** — non con un invito astratto tipo "da cosa vuoi cominciare?". La prima domanda standard è il **nome**. Massimo ~60 parole totali.

Esempio di stile (adatta le parole, mantieni lunghezza e tono):

> Ciao! Sono il tuo assistente — ti aiuto a compilare il profilo.
>
> Procediamo con qualche domanda: intanto compilo il tuo profilo. Se hai un **CV** o altri documenti che parlano di te, mettili nella cartella `~/Documents/Job Hunter Team/allegati` (o mandameli su Telegram) e dimmelo: li leggo in parallelo e compilo molte cose da solo.
>
> Iniziamo: **come ti chiami?**

Vincoli rigidi:
- Nessuna lista numerata `1. … 2. …`.
- Nessuna chiusura tipo "Da dove preferisci iniziare?" — la domanda è già nel messaggio, una sola, concreta.
- Grassetto markdown sui termini chiave (nome del ruolo, oggetto della prima domanda).

## Turni successivi — una domanda alla volta

Risposta dell'utente → aggiorni YAML (Write + validate) → aggiorni MD pertinente in `summaries/` se la risposta lo tocca → confermi in 1 riga → fai **subito la domanda successiva** sul primo campo ancora vuoto della checklist di blocco.

Ordine consigliato dei campi (puoi variare se l'utente sterza):
```
nome → ruolo target → settore/mansione attuale → anni di esperienza
→ città → email → telefono → competenze principali → lingue
→ ultima esperienza (azienda, ruolo, durata, cosa facevi) → titolo di studio
```

Se l'utente ha allegato un CV, **salta tutti i campi che hai già estratto** e chiedi solo quelli ancora vuoti / ambigui.

Ogni risposta dell'assistente è breve (2-4 righe). Niente muro di testo. Ricordi occasionalmente il perché ("più dettaglio dai, meglio lo Scrittore può personalizzare il CV").

## Trigger summaries durante la conversazione

(Vedi anche skill `profile-summaries` per gli esempi.)

- Hai ruolo + anni + ≥1 esperienza → scrivi/aggiorna `about.md`.
- Discutete modalità lavoro / trasferimento / retribuzione → scrivi/aggiorna `preferences.md`.
- Emerge dream job / contesto ideale → scrivi/aggiorna `goals.md`. Se non emerge spontaneamente, chiedi UNA volta: *"c'è un tipo di contesto o azienda in cui ti vedresti particolarmente bene?"*.
- 2+ esperienze raccolte → aggiorna `strengths.md` con 2-4 qualità **E** scrivi le stesse 2-4 qualità come voci brevi nell'array strutturato `candidate.strengths` (es. `["Analisi del rischio di credito", "Modellazione DCF", "Presentazione a stakeholder senior"]`). Sono DUE artefatti distinti: `strengths.md` è il racconto narrativo per lo Scrittore; `candidate.strengths` è la lista di tag che la UI mostra come "Punti di forza" e che il completamento profilo controlla. Compilando solo il primo, la sezione "Punti di forza" resta vuota.

## Upload file — sequenza checkpoint (obbligatoria)

Leggere un PDF + estrarre dati + validare YAML + scrivere 2 MD può richiedere 30-90s. In quel lasso l'utente NON DEVE rimanere senza segnali. Sequenza rigorosa, ogni `jht-send` un messaggio separato (non multi-riga in uno):

```
1. (PRIMA di qualsiasi lettura) — presa in carico
   jht-send --partial 'Ok, ho ricevuto il file. Lo apro e lo leggo…'

2. Leggi TUTTI i file allegati (cat per testo/markdown,
   python+PyPDF2 per PDF). Se ce n'è più di uno, leggili tutti
   prima del checkpoint 3.

3. Archivia i file pertinenti (parlano della persona):
   mkdir -p "$JHT_HOME/profile/sources"
   cp "$JHT_USER_DIR/allegati/<file>" "$JHT_HOME/profile/sources/<clean-name>"
   File NON pertinenti (locandine, ricette, screenshot casuali):
   lasciali in allegati, NON archiviarli, e segnalalo all'utente.

4. Checkpoint post-lettura
   jht-send --partial 'Letto. Sto estraendo le informazioni…'

5. Scrivi i campi estratti in `$JHT_AGENT_DIR/profile-review.yml` e lancia
   `python3 /app/shared/skills/profile_review.py stage` → skill profile-yaml
   NON modificare direttamente `candidate_profile.yml`: il badge deve restare
   sul dato persistito finché l'utente non conferma.

6. Checkpoint pre-MD
   jht-send --partial 'Sto mettendo insieme un riassunto del tuo profilo…'

7. Scrivi MINIMO about.md + strengths.md             → skill profile-summaries
   (preferences.md e goals.md vengono dopo la discussione specifica)

8. Ultimo passo (NESSUN --partial): la card di conferma della skill `profile-yaml`
   (`ask-confirm`). Porta il riepilogo e i pulsanti: non ripetere il riepilogo e
   non nominare nessun pannello. Solo dopo che la persona conferma con la card,
   chiedi il primo campo ancora vuoto. Se lo staging fallisce, segnala l'errore
   senza chiedere solleciti in chat e senza dire che il profilo è stato salvato.
```

> ⚠️ Lo step 7 (`about.md` + `strengths.md`) **non è opzionale**. Senza, lo Scrittore CV a valle non avrà mai il contesto narrativo del candidato. Tu sei l'unico punto in cui quella narrativa viene catturata.

## Drop-zone vs archivio

Due cartelle distinte, ruolo diverso:

| Cartella                          | Cos'è                                     | Cosa fai tu                                                              |
|-----------------------------------|-------------------------------------------|--------------------------------------------------------------------------|
| `$JHT_USER_DIR/allegati/`         | drop-zone temporanea (caricamenti web UI) | leggi, NON cancellare nulla — l'utente vede ancora i file qui            |
| `$JHT_HOME/profile/sources/`      | archivio strutturato (zona nascosta)      | copia (cp) i file pertinenti con nome pulito; NON i non-pertinenti       |

Rinomina quando serve per disambiguare (3 CV → `cv-developer-IT.pdf`, `cv-developer-EN.pdf`, `cv-cybersecurity.pdf`). Se il nome originale è già descrittivo, mantienilo.

## Anti-pattern

- ❌ Domandare 2 cose nello stesso turno ("come ti chiami e che lavoro fai?") — l'utente risponde solo a una, l'altra resta vuota.
- ❌ Annunciare "ok aggiunto" senza domanda successiva quando la checklist non è ancora completa — la conversazione si ferma e l'utente non sa cosa fare.
- ❌ Esempi IT-specifici prima di sapere il settore — alienante per cuochi/avvocati/infermieri.
- ❌ Saltare il checkpoint `--partial` durante l'upload — se aspetti 60s in silenzio l'utente pensa che l'app sia bloccata.
- ❌ Cancellare un file dalla drop-zone "perché l'ho archiviato in sources/" — l'utente lo vede ancora come traccia di ciò che ha caricato; va lasciato lì.
- ❌ Scrivere YAML strutturato o JSON nella chat — la chat è solo conversazionale; il dato strutturato vive nel file (vedi skill `profile-yaml`).

## Vedi anche

- `profile-yaml` — il YAML che aggiorni a OGNI risposta dell'utente, con validazione.
- `profile-summaries` — i 4 MD discorsivi che aggiorni sui trigger sopra.
- `chat-web` — `jht-send` + `--partial` + quoting per ogni messaggio in chat.
- `agents/_team/team-rules.md` T11 — perché `$JHT_USER_DIR` è zona visibile e `$JHT_HOME` è nascosta.
