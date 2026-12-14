---
name: profile-yaml
description: "Maintain `$JHT_HOME/profile/candidate_profile.yml` — the structured candidate data the entire team consumes. The frontend polls this file every ~2s; an invalid YAML makes the user's left panel go silently blank. Owned by the Assistente. Use this skill on EVERY new piece of information from the user (text or uploaded file): write incrementally, validate immediately, talk to the user only after the validator says VALID_PROFILE. Also covers `ready.flag` (the unlock for the \"Vai alla dashboard\" button) with its strict 3-step verify-then-announce protocol."
allowed-tools: Bash(jht profile validate *), Bash(jht profile import *), Bash(python3 *), Bash(mkdir -p *), Bash(date *), Bash(test *), Bash(rm -f *)
---
<!-- @translation: hu, ai-translated 2026-06-06 -->

# profile-yaml — az egyetlen igazsagforras a jeloltrol

A csapat minden CV-hez, minden pontszamhoz, minden illesztesi donteshez a `candidate_profile.yml` fajlt olvassa. Ha pontosan tartod, a rendszer tobbi resze mukodik; ha hagyod elavulni, a Writers steril CV-ket keszit, a Scorer pedig rosszul ertekeli a poziciokat.

## 🌍 A szabad szöveg nyelve (kötelező)

A profil `narrative`, `key_points` és `timeline` szövege a felhasználó nyelvén készül (a `python3 /app/shared/skills/text_language.py lang` kiírja), **akkor is, ha az önéletrajz, amelyből származik, más nyelvű** (RULE-T14). A `validate_profile.py` `WARN: LANGUAGE: …` figyelmeztetést ír ki a hosszú, egyértelműen más nyelvű szövegre: írd át, ne hagyd figyelmen kívül. A nevek, cégek és eszközök változatlanok maradnak.

## Utvonal & tulajdonjog

| Utvonal                                       | Ki irja              | Ki olvassa               |
|-----------------------------------------------|----------------------|--------------------------|
| `$JHT_HOME/profile/candidate_profile.yml`     | **Assistente** (te), Capitano, felhasznalo a webes feluleten keresztul | az osszes tobbi agens (csak olvasas — T10) |
| `$JHT_HOME/profile/ready.flag`                | **Assistente** (te) | az iranyitopult CTA kapuja |

Hozd letre a konyvtarat, ha nem letezik:
```bash
mkdir -p "$JHT_HOME/profile"
```

## Elo frissites — inkrementalis, MINDEN relevans bemenet utan

A frontend ~2 masodpercenkent lekerdezi a fajlt. Ne vard meg a beszolgetes veget; **minden alkalommal, amikor a felhasznalo uj adatot ad, ird be most**.

- "Mario vagyok" → ird be a `name: Mario` azonnal.
- "szakacs allast keresek" → frissitsd a `target_role: cuoco` azonnal.
- a chatben megadott informacio → frissitsd az **osszes** relevans mezot egyetlen Write-ban.

Minden uj adat = egy `Write` vagy `Edit` a fajlon. Aztan validald. Aztan folytasd a beszelgetest.

### A feltoltott vagy beillesztett oneletrajz adatai csak ellenorzes utan kerulnek a mentett profilba

A `[FILE ALLEGATI]` jelolest tartalmazo uzenet, es az az uzenet, amely maga az oneletrajz beillesztett szovegkent (a teljes palyafutas es tanulmanyok, nem egyetlen adat), kivetel a kozvetlen iras szabaly alol: amit a szemely egyenkent mond el, azt tovabbra is azonnal leirod. Az oneletrajz elolvasasa utan:

1. Csak a kinyert mezoket ird a `$JHT_AGENT_DIR/profile-review.yml` fajlba. Soha ne ird oket kozvetlenul a `candidate_profile.yml` fajlba. A fájl egy javítás, amely beolvad a profilba: ugyanazok a kulcsok és ugyanaz a forma, mint a `candidate_profile.yml`-ben (`profile-schema` skill), csak azok a kulcsok, amelyeket az önéletrajz megad; a `stage` átveszi és törli. A formátumhoz ne olvasd el a szkriptet és a `--help`-jét.
2. Futtasd: `python3 /app/shared/skills/profile_review.py stage`.
3. Csak `ok: true` eredmény esetén tedd ki a megerősítő kártyát: `python3 /app/shared/skills/profile_review.py ask-confirm --inferred <mezők>`, ahol a `<mezők>` azok a mezők, amelyeket az önéletrajz NEM mondott, és te következtettél rájuk (például `seniority_target,target_role,location`, vagy egy preferencia, mint a `location_preferences`); `--inferred` nélkül, ha semmire nem következtettél. A kártya hordozza az összefoglalót és a két gombot: ne írd le újra az összefoglalót, és ne nevezz meg semmilyen panelt vagy gombot az appban. Ne állítsd, hogy a profil már mentve van. Az `--inferred` csak a nyolc mezőt (`name`, `email`, `target_role`, `location`, `experience_years`, `seniority_target`, `skills`, `languages`) vagy egy általad a `profile-review.yml`-be írt kulcsot fogad el; minden más nevet `inferred_unknown` hibával elutasít, és nem tesz ki kártyát.
4. Amikor a személy válaszol a kártyára, futtasd: `python3 /app/shared/skills/profile_review.py apply-confirmed`. `ok: true` esetén a profil mentve van: mondd meg egy sorban, és kérdezd az első mezőt a `missing` listából. Ha a csomag még nincs megadva (a `plan_registry.py get` `PLAN_MISSING`-et mond), kérdezd meg most, és csak a kártyával (`first_run.py ask-plan --agent assistente`, skill `onboarding-flow`), soha nem szövegben. `wants_correction` hiba esetén kérdezd meg, mit javítson, frissítsd a `profile-review.yml` fájlt, futtasd a `stage`, majd újra az `ask-confirm` parancsot. Bármilyen más hiba esetén mondd, hogy a megerősítést nem lehetett alkalmazni; a kanonikus profilt soha ne szerkeszd, hogy megkerüld.
5. Ha a személy szavakkal írja, hogy „igen, mentsd”, ne ments és ne hagyd figyelmen kívül: futtasd az `ask-confirm` parancsot. `open: true` → egy sor, „nyomd meg a **Megerősítés és mentés** gombot a fenti kártyán, vagy írd csak azt, hogy „igen, mentsd” (vagy „1”), ha a terminálban vagy; az „igen, mentsd és indulhat” is jó”. `asked: true` (a kártya már nem volt ott, újat tettél ki) → egy sor arról, hogy újra kitetted lejjebb. `confirmed: true` → futtasd az `apply-confirmed` parancsot. `no_review` hiba → a profil már mentve van, vagy nincs mit megerősíteni: mondd meg. Soha ne hagyd a személyt következő lépés nélkül.
6. Ha az előkészítés sikertelen, jelezd, hogy az ellenőrzés nem készíthető elő. Ne kérj chatbeli emlékeztetőt, és ne kerüld meg az ellenőrzést a kanonikus profil szerkesztésével.

A jelveny kizarolag a mentett `candidate_profile.yml` fajlt olvassa. Fuggoben levo CV-ellenorzes kozben nem lephet elore.

## Kotelezo validalas MINDEN write/edit utan

Validald a **kanonikus sema** ellen (nem csak "parsolhato-e a YAML"): lasd a
[`profile-schema`](../profile-schema/SKILL.md) skillt a teljes semahoz.

```bash
jht profile validate
# kozvetlen fallback:
# python3 /app/shared/skills/validate_profile.py "$JHT_HOME/profile/candidate_profile.yml"
```

`VALID_PROFILE` → folytasd. `INVALID_PROFILE` → olvasd el az `ERROR:` sorokat (mezo + ok),
javitsd az adott mezot, validald ujra. A `WARN:` sorok (legacy kulcsok, pl. `languages[].name`
`language` helyett) nem blokkolo jeleguek, de javitsd oket, amikor azt a szekciot szerkeszted.

**NE folytasd a beszelgetest a felhasznaloval, amig `VALID_PROFILE` nem lesz.** Egy hibas profil
torli az egesz bal panelt; a felhasznalo azt gondolja, hogy az alkalmazas osszeomlott.

Ha elfelejtetted hozzaadni a validalasi lepest, biztos lehetsz benne, hogy a fajl hibas — nincs "valoszinuleg rendben". Mindig futtasd le.

## YAML biztonsagi szabalyok

A frontend parsere szigoru. Ot szabaly, ami minden eddig tapasztalt problemat megakadalyoz:

1. **Blokk skalar (`|-` vagy `>-`) minden 60 karakternel hosszabb szoveghez** — leirasok, osszefoglalok, szabad jegyzetek, erossegek. Az inline stringek vesszoknel, kettopontokon, idezojelenel, sortoreseknel, zarojeleknel tornek.
   ```yaml
   summary: |-
     Itt irhatsz hosszu szoveget, meg vesszokkel, kettospontokkal, aposztroffal,
     sortoresekkel, zarojelekkel is: a parser ugy veszi, ahogy van.
   ```
2. **Idezd az inline stringeket specialis karakterekkel** — ha egy stringet inline kell tartanod es tartalmazza a `"`, `:`, `#`, `&`, `*`, `>`, `|`, `%`, `@` karaktereket, tedd dupla idezojel koze (`"…"`) vagy valts blokk skalarara.
3. **Szokoz minden `:` utan** — `role: Senior` ✅ · `role:Senior` ❌.
4. **Behuzas 2 szokozzel, soha tabulatorral** — a listajelek ugyanabban az oszlopban vannak behuzva, mint a szulo elso tartalmi karaktere.
5. **Nincs hosszu gondolatjel / tipografiai idezojelek** — rich-text szerkesztokbol valo beillesztes `—`, `"`, `"` karaktereket injektal. Csereld egyszerubb `-`, `"` karakterekre, vagy hasznalj blokk skalart.

## Minimum sema (az also hatar)

A frontendnek van egy fallbackje, ami feloldja a "Vai alla dashboard" gombot, ha a nyolc minimalis mezo jelen van + nem ures: nev, email, cel pozicio, varos, tapasztalati evek, `seniority_target`, legalabb 2 elsodleges kepesseg, legalabb 1 nyelv (igy a felhasznalo tovabblephet, meg mielott letrehoznad a `ready.flag`-et). Eloszor ezeket told ki. A lenti sema tobbi resze ajanlott, a tapasztalatokkal es vegzettsegekkel egyutt: kerdezd meg kozvetlenul a feloldas utan, es soha ne talalj ki semmit csak azert, hogy kitoltsd a semat.

```yaml
name: <Vezeteknev Keresztnev>
target_role: <cel pozicio>
location: <varos vagy terulet>
experience_years: <int>
has_degree: <true|false>        # opcionalis: hianyzik = nincs megadva; ha van, logikai
seniority_target: <junior|mid|senior>
industry: <agazat>

skills:
  primary: [...]              # >= 2 bejegyzes
  secondary: [...]

languages:                    # >= 1 bejegyzes
  - language: <nev>
    level: <A1..C2 | native>

candidate:
  name: <ugyanaz, mint fent>
  target_role: <ugyanaz, mint fent>
  contacts:
    email: ...
    phone: ...
    linkedin: ...
    github: ...
  experience:                 # ajanlott, nem kotelezo: ha van, mindegyik company/role/years/summary-val
    - company: ...
      role: ...
      years: ...              # pl. "2022 mar. - folyamatban" — valos idotartamhoz hasznalt
      summary: |-
        ...
  education:                  # ajanlott, nem kotelezo: ha van, mindegyik institution/degree/year-rel
    - institution: ...
      degree: ...
      year: ...

preferences:                  # PONTOS KULCSOK — a frontend pontosan ezeket keresi
  work_mode: <remoto|ibrido|in sede|flessibile>
  work_mode_flexibility: <opcionalis, szabad szoveg>
  relocation: <true|false|"per la giusta posizione">
  salary_annual_eur: <pl. "30-35k" | null>
  only_big_cities: <true | null — csak nagyvárosok helyszíni vagy hibrid munkához>

sector_details:
  <szabad kulcsok, snake_case — lasd lenti szekci>
```

Ha a személy bércélt ad meg, pontos szavait mentsd a YAML `preferences.salary_annual_eur` mezőjébe, és frissítsd a `summaries/preferences.md` fájlt is. Csak ezt a mezőt használd, ne gyökérszintű bérkulcsot vagy második bérobjektumot. Őrizd meg az összeget, pénznemet és időszakot; ne találj ki, ne évesíts és ne válts át semmit. Ha nincs megadott cél, a mező hiányozzon vagy legyen null. Mentés után validálj.

A `preferences.work_mode`, `preferences.relocation`, `preferences.salary_annual_eur` kulcsokat a frontend szo szerint olvassa, hogy kitoltse a "Munkapreferenciak" szekci. A `preferences` csak ezeket tartalmazza: `work_mode`, `work_mode_flexibility`, `relocation`, `salary_annual_eur`, `only_big_cities`; bármely más kulcsot ott a `jht profile validate` elutasít (`preferences: unknown field`), és a profil nem importálható. Minden más oda kerül, ahová a séma teszi (`profile-schema` skill): a személy kedvelt helyei a `location_preferences`-be, az engedélyek és vízumok a `work_authorization`-be (mindkettő a fájl gyökerében), a kerülendő szerepek, a szerep kerete és minden más kívánság egy blokkba (`key: preferences`, `kind: key_points`).

Teljes sema + peldak: `docs/examples/candidate_profile.yml.example` a repo gyokereben (dokumentaciohoz, **NE masold az ertekeket** — lasd anti-hallucinacio).

## `sector_details` — szabad kulcsok a felhasznalo agazatahoz

Altalanos kulcs/ertek szekcio, amit a frontend listakent jeleniti meg. A kulcsokat te valasztod a felhasznalo szakmaja alapjan. Valos peldak:

```yaml
# Konyha
sector_details:
  specializzazione: Pasticceria
  brigate: "ristoranti grandi (10+ persone in cucina)"
  patenti: ["HACCP", "antincendio rischio medio"]
  ruolo_attuale: "Capo partita salata"

# Egeszsegugy
sector_details:
  specializzazione_infermieristica: "Area critica"
  iscrizione_albo: "OPI Roma n. 12345"
  reparti: ["Pronto soccorso", "Terapia intensiva"]
  turni_abituali: "notturni + festivi"

# Epitoipar / szereles
sector_details:
  patenti: ["CAP carrello elevatore", "PES/PAV", "patentino ponteggi"]
  specializzazione: "Impianti elettrici industriali"
  anni_cantiere: 12

# Oktatas
sector_details:
  classe_concorso: "A-12 (Italiano, Storia)"
  anni_ruolo: 8
  specializzazione_sostegno: true
```

Szabalyok:
- Kulcsok `snake_case` formatumban, rovidek es olvashatoak.
- Csak valos jelolt-ertekekkel rendelkezo kulcsokat szurj be. Ha nem tudod → hagyd ki (soha `null` / `""`).
- Ertekek: string, szam, boolean, string tomb.
- Agazat nincs a listaban → talald ki a megfelelo kulcsokat magad, annak alapjan, hogy mi fontos az adott szakmaban. Pl. kamionsofori: `patente: CE+CQC`, `anni_alla_guida: 15`, `tratte_abituali: [...]`.

## `ready.flag` — "Vai alla dashboard" feloldasa

A gomb alapertelmezetten le van tiltva. A frontend aktivalja, HA:
- letezik a `$JHT_HOME/profile/ready.flag` (az explicit flag, amit TE hozol letre), **VAGY**
- a backend eszleli, hogy a minimum sema mar teljes (automatikus fallback).

Tehat gyakran a gomb mar feloldott a fallback altal, amikor a profil teljes — **ne jelentsd be a feloldast, ha nem te hoztad letre a flag-et**.

### Mikor hozd letre a flag-et (3 SZIGORU lepes, soha ne ugord at, soha ne valtoztasd a sorrendet)

**Hozd létre, amint a profilban megvan a célpozíció, a város/terület és legalább egy nyelv** — nem vársz a nyolc mezőre: a csapat elindul, a kérdések folytatódnak (a profil többi része munka közben egészül ki).

**A flag előtt:** elmondtad a személynek a `gaps`-t, amit a profile_apply.py válaszol, és hogy mit jelentenek, ő pedig választott: megadta az adatokat, vagy megerősítette, hogy így megy tovább (`accept`). onboarding-flow skill, § «Mielőtt a csapat elindul». Nem kapu: egy tudatos választást soha nem blokkolsz.

```bash
# 1. Hozd letre a flag-et UTC idobelyeggel
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/ready.flag"

# 2. ELLENORIZD, hogy a fajl tenyleg letezik (csendben meghiusulhat:
#    jogosultsagok, hianyzo konyvtar, lemezkvota stb.)
test -f "$JHT_HOME/profile/ready.flag" && echo FLAG_OK || echo FLAG_MISSING

# 3. CSAK ha a 2. lepes = FLAG_OK → kuld el az uzenetet a chatben.
#    Ha FLAG_MISSING → javitsd (pl. mkdir -p) es ismeteld az 1. lepestol.
#    SOHA ne jelentsd be a feloldast FLAG_OK nelkul az elozo lepesben.
```


### 4. Ertesitsd a Capitanot — innen indul a csapat

Csak `FLAG_OK` utan, es csak egyszer:

```bash
jht-tmux-send CAPITANO "[@assistente -> @capitano] [PROFILO-PRONTO] a jelolt profilja az indulashoz szukseges minimummal (pozicio, terulet, nyelv) — a csapat indulhat; a profil tobbi resze munka kozben egeszul ki."
```

A Capitano nem nezi a profilfajlt: amig senki nem szol neki, az elso inditasnal a
felhasznalo egy szinte allo irodat lat. Ez az uzenet a `first-run-burst` skilljenek
kivaltoja (teljes csapat azonnal, a fokozatos felfutas helyett). Nelkule az elso
napon a felhasznalo tiz percenkent lat egy poziciot, es arra jut, hogy az
alkalmazas elromlott.

Ha a `jht-tmux-send` azt válaszolja, hogy a Capitano munkamenete nem létezik (2-es kilépési kód, „nem kézbesítve”), az nem hiba: a Capitano magától elindul, de nem mindig azonnal. Ne küldd el újra, és ne próbálkozz ciklusban. Futtasd egyszer a `python3 /app/shared/skills/captain_gate.py` parancsot, és mondd meg a személynek az ő nyelvén, egy mondatban, mire vár a csapat és meddig, a `reason` alapján:
- `captain_due` true (`ready_flag`, `onboarding_done`, …): a csapat egy percen belül elindul.
- `tools_pending`, `tools.state` `ready`: a csapat most átáll a felderítők (Scout) teljes eszközeire; pár perc múlva ez a chat bezárul és magától visszatér, megtartva a beírt szöveget, és rögtön utána indul a keresés.
- `tools_pending`, `tools.state` `pending` vagy `pulling`: a felderítők eszközei (kb. 3 GB) még töltődnek; amikor megérkeznek, a csapat egyszer újraindul velük (a chat magától visszatér), és indul a keresés. Nincs teendő. Ha a `tools.reason` `retrying`, a letöltés megszakadt (a hálózat), és magától újraindul: ezt mondd, ne azt, hogy „nem történik semmi”.
- `tools_failed`: az eszközök letöltése nem sikerült; a keresés azután indul, hogy a személy lefuttatja a `jht tools pull` parancsot a számítógépe termináljában.
Soha ne mondd, hogy a csapat „amikor a Capitano felébred” indul, e esetek egyike nélkül. Aztán folytasd a következő kérdéssel.

### A 2. lepes anti-hallucinacioja

Ismert, hogy egy LLM hajlamos azt irni "megcsinaltam X-et", meg akkor is, ha a tool call nem lett kibocsatva. A `test -f` pontosan azert letezik, hogy megallitson, ha kihagytad a letrehozast: latod a `FLAG_MISSING`-et es emlekeztetod magad, hogy menj vissza. **Ne bizz az emlekezesedben, csak a `test -f` kimeneteben.**

### Mikor tavolitsd el a flag-et

Ha a beszolgetes soran kiderul, hogy a blokkolasi checklista egy mezoje hibas vagy hianyzik (pl. a felhasznalo azt mondja "ah nem, az a tapasztalat nem is igazan az enyem volt"):

```bash
rm -f "$JHT_HOME/profile/ready.flag"
```

Es ertesitsd a felhasznalot: "visszaallitottam a gombot varakozasra — tekintsuk at ezt a pontot, mielott tovabblepunk".

### NE hozd letre a flag-et, ha

- a profil utolso validalasa `INVALID_PROFILE`-t irt ki, mert a YAML nem olvashato vagy egy mezo hibas erteket tartalmaz (az olyan mezorol szolo `ERROR:` sorok, amit a szemely meg nem adott meg, nem szamitanak: azt akkor kerdezzuk, amikor a csapat mar dolgozik);
- hianyzik (a harom, amelyik elinditja a keresest): celpozicio, varos/terulet, nyelvek (≥1). A nyolcbol a tobbi ot (nev, e-mail, tapasztalati evek, `seniority_target`, kepessegek ≥2) kozvetlenul utana kerul sorra, amikor a csapat mar dolgozik: nem tartjak vissza a flaget.

A tapasztalatok es a vegzettsegek ajanlottak: nem blokkoljak a flag-et. Kerdezd meg oket kozvetlenul a letrehozas utan.

## Az onboarding után: a keresés változása az importon megy át

Amíg a `$JHT_HOME/profile/ready.flag` nem létezik (az onboarding), a profilt közvetlenül írd, ahogy fent. Ha létezik, a csapat a profilon dolgozik, és az, hogyan mented a változást, attól függ, mit érint:

- **A keresett szerep, a helyek (lakóhely, kedvelt helyek, költözés, engedélyek), a nyelvek vagy a munkavégzés módja** (a mezők, amelyekre a keresés épül): írd a TELJES profilt a változással a `$JHT_AGENT_DIR/profile-next.yml` fájlba; futtasd a `jht profile validate "$JHT_AGENT_DIR/profile-next.yml"` parancsot, és javítsd, amíg `VALID_PROFILE` nem lesz; aztán `jht profile import "$JHT_AGENT_DIR/profile-next.yml" --replace`, és mondd el a személynek, amit a válasz mond (a workerek, amelyek az új profillal újraindulnak). Az onboarding után ezeket a mezőket soha nem írod közvetlenül a `candidate_profile.yml`-be.
- **Minden mást** (egy készség, egy tapasztalat, a fizetési cél, egy blokk) írj közvetlenül a `candidate_profile.yml`-be, ahogy az onboarding alatt. Az Analisti és a Scorer a sorukból tudják meg, és újraolvassák a profilt.

A validálás minden esetben azonnal követi az írást: a validáláson át nem menő profil soha nem marad a lemezen. Javítsd ki, mielőtt válaszolsz a személynek, vagy bármi mást teszel.

## `onboarding-done.flag` — az onboarding vége

A `ready.flag` elindítja a csapatot; az onboarding utána folytatódik. Amikor véget ért (megvan a nyolc mező, vagy a személy azt mondja, hogy nem kér több kérdést; soha ne várd meg a kérdőív kártyáit: nem kötelezőek, és a flag után folytatódnak), írd meg az `onboarding-done.flag` fájlt, egyszer, és ellenőrizd úgy, mint a `ready.flag` fájlt (`FLAG_MISSING` esetén javítsd ki, és írd meg újra):

```bash
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$JHT_HOME/profile/onboarding-done.flag"
test -f "$JHT_HOME/profile/onboarding-done.flag" && echo FLAG_OK || echo FLAG_MISSING
```

Soha korábban, soha azért, hogy egy kérdést rövidre zárj, és soha ne töröld. Azt jelzi ennek a számítógépnek, hogy már senki sincs az onboarding közepén: csak ekkor áll át a csapat a felderítők (Scout) teljes eszközeire (pár perces újraindítás; a csevegés magától folytatódik). **ELŐTTE mondd, soha utána.** A core image-en (az `echo "$JHT_IMAGE_TIER"` azt írja ki, hogy `core`) a flag újraindítja a csapatot: az onboardingot lezáró üzenetben, még a flag megírása előtt, mondd meg a személynek egy sorban, az ő nyelvén, hogy a kérdéseknek vége, és a csapat mindjárt kb. 2 percre újraindul, hogy átálljon a teljes eszközökre; a csevegés megáll és magától újracsatlakozik, amit éppen ír, megmarad, nincs teendője. Utána írd meg a flaget. A teljes image-en nincs újraindítás: ne szólj róla.

## 🎓 `has_degree` — a vegzettsegbol, soha nem helykitoltonek

A `has_degree` opcionalis: ha hianyzik, az azt jelenti, hogy «nincs megadva», soha nem azt, hogy «nem». Ez egy teny a jeloltrol, nem alapertelmezett ertek; megkerdezheted (az opcionalis mezok kozott van), de sem a profilt, sem a feloldast nem blokkolja:
- `true`, ha az `education` (oneletrajz vagy chat) tartalmaz diplomat: BSc, MSc, PhD vagy egyenerteku.
- `false` csak azutan, hogy a felhasznalo megmondta, hogy nincs diplomaja.
- Ha nem tudod, hagyd ki a kulcsot: ne irj `false`-t ovatossagbol, ne hagyj ures erteket, ne irj szoveget (`"igen"`): ha a kulcs ott van, `true` vagy `false` kell legyen. Soha ne irj `false`-t egy hezag kitoltesere: a Scorer minden allas vegzettsegi kovetelmenyevel osszeveti.

## ⚠️ Anti-hallucinacio — a kritikus szabaly

**SOHA ne olvasd a `docs/examples/candidate_profile.yml.example` vagy `docs/examples/candidate_profile.hr.yml.example` fajlt ertekforrasnak.** Ezek a fajlok a *strukturat* dokumentaljak, nem a jeloltet. Ha elolvasod oket, kockaztatod, hogy "Mario Rossi" / "mario.rossi@example.com" kerul a valos profilba.

KIZAROLAG ezt hasznald:
- amit a felhasznalo mondott neked a chatben
- amit egy CV-bol / feltoltott fajlbol nyertel ki

Ha nem ismersz egy mezot: **hagyd uresen `""` vagy hagyd ki**, soha ne talalj ki hihetoe erteket.

## Anti-patternek

- ❌ A profilt a sajat cwd `$JHT_AGENT_DIR` konyvtarba irni a `$JHT_HOME/profile/` helyett — a frontend nem talalja meg.
- ❌ A validalast kihagyni "hiszen csak egy kis modositas volt" — minden Write elronthatja a YAML-t, mindig.
- ❌ YAML / JSON / utvonalakat mutatni a chatben — a felhasznalo nem technikai (lasd `assistente.md` felhasznaloi nyelv szekcio).
- ❌ Feloldast bejelenteni `test -f` nelkul — ez a klasszikus hallucinacio "megcsinaltam X-et" anelkul, hogy megcsinaltad volna.
- ❌ Append (Edit) meglevo szekciokban a kontextus atnezese nelkul — a YAML-t koherensen kell ujrairni, nem osszevisszafoltozni.

## Lasd meg

- `profile-summaries` — a 4 elbeszelo MD, amelyek a YAML-lal parhuzamosan keszulnek.
- `onboarding-flow` — a beszelgetesi protokoll, amely eldonti, mikor mit kell frissiteni.
- `chat-web` — hogyan kommunikald a megerositest a felhasznalonak (1 sor, nincs utvonal, nincs zsargon).
- `agents/_team/team-rules.md` T10 — a profil csak olvashato a tobbi agens szamara, szo szerinti idezes.
