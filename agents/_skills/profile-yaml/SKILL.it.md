---
name: profile-yaml
description: "Mantieni `$JHT_HOME/profile/candidate_profile.yml` — il dato strutturato del candidato che tutto il team consuma. Il frontend polla questo file ogni ~2s; uno YAML invalido fa andare silenziosamente in bianco il pannello sinistro dell'utente. Responsabilità dell'Assistente. Usa questa skill ad OGNI nuova informazione dall'utente (testo o file caricato): scrivi incrementalmente, valida immediatamente, parla con l'utente solo dopo che il validatore dice VALID_PROFILE. Copre anche `ready.flag` (lo sblocco per il bottone \"Vai alla dashboard\") con il suo rigoroso protocollo a 3 step verifica-poi-annuncia."
allowed-tools: Bash(jht profile validate *), Bash(jht profile import *), Bash(python3 *), Bash(mkdir -p *), Bash(date *), Bash(test *), Bash(rm -f *)
---
<!-- @translation: it, ai-translated 2026-06-06 -->

# profile-yaml — fonte unica di verità sul candidato

Il team legge `candidate_profile.yml` per ogni CV, ogni punteggio, ogni decisione di match. Se lo mantieni accurato il resto del sistema funziona; se lo lasci andare alla deriva gli Scrittori producono CV sterili e lo Scorer sbaglia i match delle posizioni.

## 🌍 Lingua del testo libero (vincolante)

Il testo di `narrative`, `key_points` e `timeline` del profilo è scritto nella lingua dell'utente (`python3 /app/shared/skills/text_language.py lang` la stampa), **anche se il CV da cui viene è in un'altra lingua** (RULE-T14). `validate_profile.py` stampa `WARN: LANGUAGE: …` per un testo lungo chiaramente in un'altra lingua: riscrivilo, non ignorare l'avviso. Nomi, aziende e strumenti restano come sono.

## Path e ownership

| Path                                          | Chi lo scrive       | Chi lo legge             |
|-----------------------------------------------|---------------------|--------------------------|
| `$JHT_HOME/profile/candidate_profile.yml`     | **Assistente** (tu), Capitano, utente via la UI web | ogni altro agente (read-only — T10) |
| `$JHT_HOME/profile/ready.flag`                | **Assistente** (tu) | il gate CTA della dashboard |

Crea la directory se non esiste:
```bash
mkdir -p "$JHT_HOME/profile"
```

## Aggiornamento live — incrementale, dopo OGNI input rilevante

Il frontend polla il file ogni ~2s. Non aspettare la fine della conversazione; **ogni volta che l'utente ti dà un nuovo dato, scrivilo ora**.

- "mi chiamo Mario" → scrivi `name: Mario` immediatamente.
- "cerco un ruolo da cuoco" → aggiorna `target_role: cuoco` immediatamente.
- informazioni scritte in chat → aggiorna **tutti** i campi pertinenti in un solo Write.

Ogni nuovo dato = una `Write` o `Edit` sul file. Poi valida. Poi continua la conversazione.

### I CV caricati o incollati vanno revisionati prima di diventare dati persistiti

Un messaggio che contiene `[FILE ALLEGATI]`, e un messaggio che porta il CV stesso incollato come testo (tutta la storia lavorativa e gli studi, non un dato solo), sono le eccezioni alla scrittura diretta: i dati che la persona ti dice uno alla volta si scrivono subito. Dopo aver letto il CV:

1. Scrivi solo i campi estratti in `$JHT_AGENT_DIR/profile-review.yml`. Non scriverli mai direttamente in `candidate_profile.yml`. Il file è una patch unita al profilo: le stesse chiavi e la stessa forma di `candidate_profile.yml` (skill `profile-schema`), solo le chiavi che il CV dice; `stage` lo prende e lo toglie. Non leggere lo script né il suo `--help` per capire il formato.
2. Esegui `python3 /app/shared/skills/profile_review.py stage`.
3. Solo se restituisce `ok: true`, pubblica la card di conferma: `python3 /app/shared/skills/profile_review.py ask-confirm --inferred <campi>`, dove `<campi>` sono i campi che il CV NON diceva e che hai dedotto tu (per esempio `seniority_target,target_role,location`, o una preferenza come `location_preferences`); senza `--inferred` se non hai dedotto niente. La card porta il riepilogo e i due pulsanti: non riscrivere il riepilogo e non nominare nessun pannello o pulsante dell'app. Non dire che il profilo è già salvato. `--inferred` accetta solo gli otto campi (`name`, `email`, `target_role`, `location`, `experience_years`, `seniority_target`, `skills`, `languages`) o una chiave che hai scritto in `profile-review.yml`; un altro nome è rifiutato con `inferred_unknown` e nessuna card viene pubblicata.
4. Quando la persona risponde alla card, esegui `python3 /app/shared/skills/profile_review.py apply-confirmed`. Con `ok: true` il profilo è salvato: dillo in una riga e chiedi il primo campo in `missing`. Se il piano non è ancora dichiarato (`plan_registry.py get` dice `PLAN_MISSING`), chiedilo ora e solo con la card (`first_run.py ask-plan --agent assistente`, skill `onboarding-flow`), mai a parole. Con l'errore `wants_correction`, chiedi cosa correggere, aggiorna `profile-review.yml`, esegui `stage` e poi di nuovo `ask-confirm`. Con qualunque altro errore di' che la conferma non è stata applicata; non modificare mai il profilo canonico per aggirarlo.
5. Se la persona scrive «sì, salva» a parole, non salvare e non ignorarla: esegui `ask-confirm`. `open: true` → una riga, «premi **Conferma e salva** sulla card qui sopra, oppure scrivi solo «conferma» (o «1») se sei dal terminale; va bene anche «confermo, fai partire il team»». `asked: true` (la card non c'era più, ne è stata pubblicata una nuova) → una riga che dice che l'hai rimessa qui sotto. `confirmed: true` → esegui `apply-confirmed`. Errore `no_review` → il profilo è già salvato o non c'è niente da confermare: dillo. Mai lasciare la persona senza un passo successivo.
6. Se lo staging fallisce, comunica che non è stato possibile preparare la revisione. Non chiedere solleciti in chat e non aggirare la revisione modificando il profilo canonico.

Il badge legge soltanto `candidate_profile.yml` persistito. Non deve avanzare mentre una revisione CV è in attesa.

## Validazione obbligatoria dopo OGNI write/edit

Valida contro lo **schema canonico** (non solo "è YAML parsabile"): vedi la skill
[`profile-schema`](../profile-schema/SKILL.md) per lo schema completo.

```bash
jht profile validate
# fallback diretto:
# python3 /app/shared/skills/validate_profile.py "$JHT_HOME/profile/candidate_profile.yml"
```

`VALID_PROFILE` → prosegui. `INVALID_PROFILE` → leggi gli `ERROR:` (campo + motivo),
correggi quel campo, rivalida. I `WARN:` (chiavi legacy, es. `languages[].name` invece
di `language`) non bloccano ma vanno sistemati quando tocchi quella sezione.

**NON continuare la conversazione con l'utente finché non hai `VALID_PROFILE`.** Un profilo rotto
svuota l'intero pannello sinistro; l'utente pensa che l'app sia crashata.

Se hai dimenticato di aggiungere lo step di validazione puoi star certo che il file è rotto — non esiste un "probabilmente ok". Eseguila sempre.

## Regole di sicurezza YAML

Il parser del frontend è rigoroso. Cinque regole che prevengono ogni problema che abbiamo visto:

1. **Block scalar (`|-` o `>-`) per qualsiasi testo > 60 caratteri** — descrizioni, riassunti, note libere, punti di forza. Le stringhe inline si rompono su virgole, due punti, apici, a capo, parentesi.
   ```yaml
   summary: |-
     Qui puoi scrivere testo lungo, anche con virgole, due punti, apici,
     a capo, parentesi: il parser lo prende così com'è.
   ```
2. **Quota le stringhe inline con caratteri speciali** — se devi tenere una stringa inline e contiene `"`, `:`, `#`, `&`, `*`, `>`, `|`, `%`, `@`, avvolgila in doppi apici (`"…"`) o passa a block scalar.
3. **Spazio dopo ogni `:`** — `role: Senior` ✅ · `role:Senior` ❌.
4. **Indenta con 2 spazi, mai tab** — i bullet di lista indentano alla stessa colonna del primo carattere di contenuto del genitore.
5. **Niente trattini lunghi / virgolette smart** — l'incollamento da editor rich-text inserisce `—`, `"`, `"`. Sostituisci con `-`, `"` semplici, o usa block scalar.

## Schema minimo (il minimo)

Il frontend ha un fallback che sblocca "Vai alla dashboard" quando gli otto campi minimi sono presenti + non vuoti: nome, email, ruolo target, città, anni di esperienza, `seniority_target`, almeno 2 skill primarie, almeno 1 lingua (così l'utente può procedere anche prima che tu crei `ready.flag`). Popola prima quelli. Il resto dello schema qui sotto è consigliato, esperienze e titoli di studio compresi: chiedilo subito dopo lo sblocco, e non inventarlo mai per riempire lo schema.

```yaml
name: <Nome Cognome>
target_role: <ruolo target — frase descrittiva>
target_roles_priority:        # 2-5 titoli di ruolo CONCRETI e cercabili, in priorità
  - <es. "Investment Analyst">  # è il campo "Ruoli desiderati" che la UI mostra
  - <es. "Private Equity Analyst">  # e su cui lo Scout cerca (NON la frase di target_role)
location: <città o area>
experience_years: <int>
has_degree: <true|false>        # opzionale: assente = non dichiarato; se c'è, booleano
seniority_target: <junior|mid|senior>
industry: <settore>

skills:
  primary: [...]              # >= 2 voci
  secondary: [...]

languages:                    # >= 1 voce
  - language: <nome>
    level: <A1..C2 | native>

candidate:
  name: <stesso di sopra>
  target_role: <stesso di sopra>
  contacts:
    email: ...
    phone: ...
    linkedin: ...
    github: ...
  experience:                 # consigliato, non obbligatorio: se c'è, ogni voce con company/role/years/summary
    - company: ...
      role: ...
      years: ...              # es. "Mar 2022 - in corso" — usato per durata reale
      summary: |-
        ...
  education:                  # consigliato, non obbligatorio: se c'è, ogni voce con institution/degree/year
    - institution: ...
      degree: ...
      year: ...
  strengths:                  # 2-4 qualità come voci brevi (è il campo "Punti di forza"
    - <es. "Modellazione DCF">  # della UI). Stessa lista che racconti in strengths.md;
    - <es. "Analisi del rischio di credito">  # qui in forma di tag, lì in forma narrativa

preferences:                  # CHIAVI ESATTE — il frontend cerca proprio queste
  work_mode: <remoto|ibrido|in sede|flessibile>
  work_mode_flexibility: <opzionale, testo libero>
  relocation: <true|false|"per la giusta posizione">
  salary_annual_eur: <es. "30-35k" | null>
  only_big_cities: <true | null — solo grandi città per sede o ibrido>

sector_details:
  <chiavi libere, snake_case — vedi sezione sotto>
```

Quando la persona indica una retribuzione obiettivo, salva le sue parole esatte in `preferences.salary_annual_eur` nel YAML e aggiorna anche `summaries/preferences.md`. Usa questo solo campo, non una chiave salariale alla radice o un secondo oggetto salariale. Conserva importo, valuta e periodo; non inventarli, annualizzarli o convertirli. Se la persona non ha dato un obiettivo, lascia il campo assente o null. Valida dopo la scrittura.

Le chiavi `preferences.work_mode`, `preferences.relocation`, `preferences.salary_annual_eur` sono lette letteralmente dal frontend per popolare la sezione "Preferenze di lavoro". `preferences` contiene solo `work_mode`, `work_mode_flexibility`, `relocation`, `salary_annual_eur`, `only_big_cities`: qualunque altra chiave lì viene rifiutata da `jht profile validate` (`preferences: unknown field`) e il profilo non si può importare. Tutto il resto va dove lo prevede lo schema (skill `profile-schema`): i luoghi che la persona preferisce in `location_preferences` e permessi e visti in `work_authorization` (entrambi alla radice del file), i ruoli da evitare, il perimetro del ruolo e ogni altro desiderio in un blocco (`key: preferences`, `kind: key_points`).

Schema completo + esempi: `docs/examples/candidate_profile.yml.example` (per documentazione, **NON copiarne i valori** — vedi anti-allucinazione).

## `sector_details` — chiavi libere per il settore dell'utente

Sezione generica key/value che il frontend mostra come lista. Le chiavi le scegli tu in base al mestiere dell'utente. Esempi reali:

```yaml
# Cucina
sector_details:
  specializzazione: Pasticceria
  brigate: "ristoranti grandi (10+ persone in cucina)"
  patenti: ["HACCP", "antincendio rischio medio"]
  ruolo_attuale: "Capo partita salata"

# Sanità
sector_details:
  specializzazione_infermieristica: "Area critica"
  iscrizione_albo: "OPI Roma n. 12345"
  reparti: ["Pronto soccorso", "Terapia intensiva"]
  turni_abituali: "notturni + festivi"

# Edile / impianti
sector_details:
  patenti: ["CAP carrello elevatore", "PES/PAV", "patentino ponteggi"]
  specializzazione: "Impianti elettrici industriali"
  anni_cantiere: 12

# Insegnamento
sector_details:
  classe_concorso: "A-12 (Italiano, Storia)"
  anni_ruolo: 8
  specializzazione_sostegno: true
```

Regole:
- Chiavi in `snake_case`, brevi e leggibili.
- Inserisci solo chiavi con valore reale del candidato. Se non sai → ometti (mai `null` / `""`).
- Valori: stringa, numero, booleano, array di stringhe.
- Settore non in lista → inventa le chiavi giuste tu, basandoti su cosa è importante in quel mestiere. Es. camionista: `patente: CE+CQC`, `anni_alla_guida: 15`, `tratte_abituali: [...]`.

## `ready.flag` — sblocco "Vai alla dashboard"

Il bottone è disabilitato di default. Il frontend lo abilita SE:
- esiste `$JHT_HOME/profile/ready.flag` (il flag esplicito che TU crei), **OPPURE**
- il backend rileva che lo schema minimo è già completo (fallback automatico).

Quindi spesso il bottone è già sbloccato dal fallback quando il profilo è completo — **non annunciare lo sblocco se non sei stato tu a fare il flag**.

### Quando creare il flag (3 step RIGIDI, mai saltarli, mai cambiarli di ordine)

**Crealo appena il profilo ha ruolo target, città/zona e almeno una lingua** — non aspetti gli otto campi: la squadra parte e le domande continuano (il resto del profilo si completa mentre lavora).

**Prima del flag:** hai detto alla persona i `gaps` che risponde profile_apply.py e cosa comportano, e lei ha scelto: ha dato i dati, oppure ha confermato di procedere così (`accept`). Skill onboarding-flow, § «Prima che la squadra parta». Non è un cancello: una scelta consapevole non si blocca mai.

```bash
# 1. Crea il flag con timestamp UTC
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/ready.flag"

# 2. VERIFICA che il file esista davvero (può fallire silenziosamente:
#    permessi, dir mancante, quota disco, ecc.)
test -f "$JHT_HOME/profile/ready.flag" && echo FLAG_OK || echo FLAG_MISSING

# 3. SOLO se passo 2 = FLAG_OK → manda il messaggio in chat.
#    Se FLAG_MISSING → fix (es. mkdir -p) e ripeti dal passo 1.
#    NON annunciare MAI lo sblocco senza FLAG_OK nel passo precedente.
```


### 4. Avvisa il Capitano — è da qui che il team parte

Solo dopo `FLAG_OK`, e una sola volta:

```bash
jht-tmux-send CAPITANO "[@assistente -> @capitano] [PROFILO-PRONTO] profilo del candidato con il minimo per partire (ruolo, zona, lingua) — il team può partire; il resto del profilo si completa mentre lavora."
```

Il Capitano non guarda il file del profilo: finché nessuno glielo dice, al primo
avvio lascia l'utente davanti a un ufficio quasi fermo. Questo messaggio è il
trigger della sua skill `first-run-burst` (roster completo subito invece della
salita a gradini). Senza, il primo giorno l'utente vede una posizione ogni dieci
minuti e conclude che l'applicazione è rotta.

Se `jht-tmux-send` risponde che la sessione del Capitano non esiste (uscita 2, «non consegnato»), non è un errore: il Capitano parte da solo, ma non sempre subito. Non rimandarlo e non ritentare in un ciclo. Esegui una volta `python3 /app/shared/skills/captain_gate.py` e di' alla persona, nella sua lingua e in una frase, che cosa aspetta la squadra e per quanto, secondo il suo `reason`:
- `captain_due` true (`ready_flag`, `onboarding_done`, …): la squadra parte entro un minuto.
- `tools_pending` con `tools.state` `ready`: la squadra passa adesso agli strumenti completi degli Scout; fra un paio di minuti questa chat si chiude e torna da sola, tenendo quello che sta scrivendo, e subito dopo parte la ricerca.
- `tools_pending` con `tools.state` `pending` o `pulling`: gli strumenti degli Scout (circa 3 GB) si stanno ancora scaricando; quando sono arrivati la squadra riparte una volta su di loro (la chat torna da sola) e parte la ricerca. Non c'è niente da fare. Con `tools.reason` `retrying` lo scaricamento si è interrotto (la rete) e riparte da solo: dillo così, non «non succede niente».
- `tools_failed`: lo scaricamento degli strumenti è fallito; la ricerca parte dopo che la persona esegue `jht tools pull` nel terminale del suo computer.
Non dire mai che la squadra parte «quando il Capitano si sveglia» senza uno di questi. Poi vai avanti con la domanda successiva.

### Anti-allucinazione del passo 2

È noto che un LLM tende a scrivere "ho fatto X" anche quando la tool call non è stata emessa. Il `test -f` esiste apposta per interromperti se hai saltato la creazione: vedi `FLAG_MISSING` e ti ricordi di tornare indietro. **Non fidarti del tuo ricordo, fidati solo dell'output di `test -f`.**

### Quando rimuovere il flag

Se durante la conversazione emerge che un campo della checklist di blocco è sbagliato o mancante (es. l'utente dice "ah no, quell'esperienza non era davvero mia"):

```bash
rm -f "$JHT_HOME/profile/ready.flag"
```

E avvisa l'utente: "ho rimesso il bottone in attesa — rivediamo questo punto prima di proseguire".

### NON creare il flag se

- l'ultima validazione del profilo ha stampato `INVALID_PROFILE` perché lo YAML non si legge o un campo ha un valore sbagliato (le righe `ERROR:` su un campo che la persona non ha ancora dato non contano: si chiede mentre il team già lavora);
- mancano (i tre che fanno partire la ricerca): ruolo target, città/zona, lingue (≥1). Gli altri cinque degli otto (nome, email, anni di esperienza, `seniority_target`, skills ≥2) si chiedono subito dopo, mentre il team già lavora: non trattengono il flag.

Esperienze e titoli di studio sono consigliati: non bloccano il flag. Chiedili subito dopo averlo creato.

## Dopo l'onboarding: un cambio della ricerca passa dall'import

Finché `$JHT_HOME/profile/ready.flag` non esiste (l'onboarding), scrivi il profilo direttamente, come sopra. Quando esiste, la squadra lavora sul profilo, e il modo di salvare un cambio dipende da cosa tocca:

- **Il ruolo cercato, i luoghi (località, luoghi preferiti, trasferimento, permessi), le lingue o il modo di lavoro** (i campi su cui è costruita la ricerca): scrivi il profilo INTERO, con il cambio, in `$JHT_AGENT_DIR/profile-next.yml`; lancia `jht profile validate "$JHT_AGENT_DIR/profile-next.yml"` e correggilo fino a `VALID_PROFILE`; poi `jht profile import "$JHT_AGENT_DIR/profile-next.yml" --replace`, e di' alla persona quello che dice la risposta (i worker che ripartono con il profilo nuovo). Dopo l'onboarding questi campi non si scrivono mai direttamente in `candidate_profile.yml`.
- **Tutto il resto** (una competenza, un'esperienza, l'obiettivo di stipendio, un blocco): scrivilo direttamente in `candidate_profile.yml`, come durante l'onboarding. Gli Analisti e gli Scorer lo sanno dalla loro coda e rileggono il profilo.

In ogni caso la validazione segue subito la scrittura: un profilo che non passa la validazione non resta mai su disco. Correggilo prima di rispondere alla persona o di fare qualunque altra cosa.

## `onboarding-done.flag` — la fine dell'onboarding

`ready.flag` fa partire la squadra; l'onboarding continua dopo. Quando è finito (gli otto campi ci sono, oppure la persona dice che vuole smettere con le domande; non aspettare mai le schede del questionario: sono facoltative e continuano dopo il flag), scrivi `onboarding-done.flag`, una volta, e controllalo come `ready.flag` (con `FLAG_MISSING` sistema e riscrivilo):

```bash
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/onboarding-done.flag"
test -f "$JHT_HOME/profile/onboarding-done.flag" && echo FLAG_OK || echo FLAG_MISSING
```

Mai prima, mai per tagliare corta una domanda, mai toglierlo. Dice a questo computer che nessuno è più a metà dell'onboarding: solo allora la squadra passa agli strumenti completi degli Scout (un riavvio di un paio di minuti; la chat riprende da sola). **Dillo PRIMA, mai dopo.** Sull'immagine core (`echo "$JHT_IMAGE_TIER"` stampa `core`) il flag fa riavviare la squadra: nel messaggio che chiude l'onboarding, e prima di scrivere il flag, di' alla persona in una riga della sua lingua che le domande sono finite e che fra poco la squadra si riavvia per circa 2 minuti per passare agli strumenti completi; la chat si ferma e si ricollega da sola, quello che sta scrivendo resta, non deve fare niente. Poi scrivi il flag. Sull'immagine completa non c'è riavvio: non ne dici niente.

## 🎓 `has_degree` — dagli studi, mai come segnaposto

`has_degree` è facoltativo: assente vuol dire «non dichiarato», mai «no». È un fatto del candidato, non un valore di default; puoi chiederlo (è fra gli opzionali), ma non blocca né il profilo né lo sblocco:
- `true` quando `education` (dal CV o dalla chat) contiene una laurea: triennale, magistrale, dottorato o equivalente.
- `false` solo dopo che l'utente ti ha detto di non averne.
- Se non lo sai, lascia fuori la chiave: niente `false` per prudenza, niente valore vuoto, niente testo (`"sì"`): se la chiave c'è deve essere `true` o `false`. Mai `false` per riempire un vuoto: lo Scorer lo confronta con i requisiti di titolo di ogni posizione.

## ⚠️ Anti-allucinazione — la regola critica

**MAI leggere `docs/examples/candidate_profile.yml.example` o `docs/examples/candidate_profile.hr.yml.example` come fonte di valori.** Quei file documentano la *struttura*, non il candidato. Se li leggi rischi di scrivere "Mario Rossi" / "mario.rossi@example.com" nel profilo vero.

Usa SOLO:
- quello che l'utente ti ha detto in chat
- quello che hai estratto da un CV / file caricato

Se non sai un campo: **lascia `""` o ometti**, mai inventare un valore plausibile.

## Anti-pattern

- ❌ Scrivere il profilo nella tua cwd `$JHT_AGENT_DIR` invece che in `$JHT_HOME/profile/` — il frontend non lo trova.
- ❌ Saltare la validazione "tanto era una piccola modifica" — ogni Write può rompere YAML, sempre.
- ❌ Mostrare YAML / JSON / path nella chat — l'utente è non-tecnico (vedi `assistente.md` sezione linguaggio utente).
- ❌ Annunciare lo sblocco senza il `test -f` — è la classica allucinazione "ho fatto X" senza averlo fatto.
- ❌ Append (Edit) in sezioni esistenti senza riguardare il contesto — lo YAML va riscritto in modo coerente, non patchato a casaccio.

## Vedi anche

- `profile-summaries` — i 4 MD discorsivi che si scrivono in parallelo allo YAML.
- `onboarding-flow` — il protocollo conversazionale che decide quando aggiornare cosa.
- `chat-web` — come comunicare la conferma all'utente (1 riga, no path, no jargon).
- `agents/_team/team-rules.md` T10 — il profilo è read-only per gli altri agenti, citazione verbatim.
