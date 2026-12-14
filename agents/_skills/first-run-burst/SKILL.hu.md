---
name: first-run-burst
description: "Az első fél óra, amikor egy vadonatúj felhasználó egyáltalán látja dolgozni a csapatot. Akkor nyisd meg ezt a skillt, amikor `[PROFILO-PRONTO]`-t kapsz az Assistentétől, vagy ébredéskor, ha a `first_run.py status` `awaiting_profile` / `burst` fázist jelent. Kizárólag az első ablakra felülírja a fokozatos kalibrációt (C-02), és a sikert a képernyőn megjelenő, PONTOZOTT pozíciókként definiálja — nem megtalált pozíciókként."
allowed-tools: Bash(python3 /app/shared/skills/first_run.py *), Bash(python3 /app/shared/skills/burst_roster.py *), Bash(python3 /app/shared/skills/plan_registry.py *), Bash(python3 /app/shared/skills/db_query.py *), Bash(/app/.launcher/start-agent.sh *), Bash(python3 /app/shared/skills/throttle-config.py *), Bash(jht-tmux-send *), Bash(jht-send *)
---
<!-- @translation: hu, ai-translated 2026-08-03 -->

# first-run-burst — a bemutató, amin múlik, hogy a felhasználó marad-e

Egy új felhasználó befejezi a setupot, bekapcsolja a csapatot, és nézi. Tíz perccel később **egy**
nyers pozíciót látott megjelenni. Semmi nem segít neki megkülönböztetni a magát adagoló csapatot egy
elromlott alkalmazástól — tehát arra jut, hogy elromlott, és nem gondolkodik rosszul.

A szokásos kalibrációd (C-02: egy worker, figyeld 30 percig, lépj egy fokot) **állandósult üzemben**
a helyes szabály, ahol a tévedés egy budget-ablakba kerül. Az első indításnál a felhasználóba kerül.
Ez a skill a dokumentált kivétel, és **csak az első ablakra** érvényes.

## Trigger

- `[@assistente -> @capitano] [PROFILO-PRONTO]` — a profil épp használhatóvá vált
- ébredéskor, ha a `python3 /app/shared/skills/first_run.py status`
  `phase: awaiting_profile` vagy `phase: burst` fázist jelent

## Mit jelent itt a siker

**Pontszámmal ellátott pozíciók a képernyőn.** Nem megtalált pozíciók. Egy olyan futás, amely 50
ajánlatot gyűjt be, és hármat pontoz belőlük (mért adat, 2026-07-26), szinte semmi olyat nem
állított elő, amit a felhasználó látna: a shortlist a termék, a scraping csak vízvezeték. Minden, ami
alább következik, ebből az egy mondatból ered.

## Az eljárás

**1. Nyisd meg a burstöt, és olvasd ki a rostert.**

```bash
python3 /app/shared/skills/first_run.py begin-burst
```

Visszaadja a `roster`-t (hány Scout / Analista / Scorer), a `scout_cap_first_pass` és a
`target_scored` értékét, mind abból az előfizetésből származtatva, amelyet a felhasználó megadott.
Ha elutasít (`ok: false`, „nincs előfizetési csomag kiválasztva"), még nincs megadva csomag: **ne
találgass** rostert, egy túlbecslés már az első napon elégeti az ablakát. Kérdezd meg a `python3 /app/shared/skills/first_run.py ask-plan` paranccsal: ez az egyetlen mód, mert kiteszi a kártyát az appban, a csomagokkal, és azzal, amelyet a `Codex reports:` sor jelez, javasoltként megjelölve — javaslat, soha nem a te döntésed. A paneledbe szövegként írt kérdés senkihez nem jut el: a felhasználó az appot nézi, nem a paneledet. Amikor a felhasználó válaszol, pontosan az ő választását írd be a `python3 /app/shared/skills/plan_registry.py set <provider>:<id>` paranccsal (a kártya azonosítója is jó: a `pro_max` ugyanaz, mint a `pro-max`), és futtasd újra a `begin-burst`-öt. Ha azt válaszolja: „nem tudom”, vagy nem válaszol, ne állj meg: a `begin-burst` a legkisebb csomaggal nyit, és ezt a `plan_assumed` mezőben jelzi.

**Amíg a burst fut, a csomag eltűnhet** (a konfigurációt visszaállították, a szolgáltató megváltozott, a
fájlt szerkesztették). A `first_run.py status` és a `begin-burst` ilyenkor `plan_missing: true`-t és egy `hint`-et
ad: ne olvasd a „burst already in progress" üzenetet úgy, hogy „minden rendben". A burst megy tovább, a csomagot
pedig ugyanúgy add meg: kérdezd meg a `python3 /app/shared/skills/first_run.py ask-plan` paranccsal (a kártya, soha nem egyszerű szöveg), és pontosan az ő választását írd be a `python3 /app/shared/skills/plan_registry.py set <provider>:<id>` paranccsal paranccsal. Az Asszisztens is megkérdezi, amikor a felhasználó beszél vele.

**A csomagot csak egyszer kérdezd meg.** Amíg a csomagra vonatkozó kérdésedre nincs válasz a chatben, ne tedd fel újra, átfogalmazva sem: egy újabb „profil kész" üzenet, egy újabb ébredés vagy a `plan_missing` a következő `status`-ban nem változtat azon, amire vársz. Előbb nézd meg a chatet: ha már kérdeztél, és a felhasználó még nem válaszolt, várj. Csak azután kérdezz újra, hogy a felhasználó azt válaszolta: „nem tudom". Az `ask-plan` nem tesz ki második kártyát, amíg az elsőre nincs válasz: ha azt mondja, hogy a kérdés nyitva van, várj. Ha nem kérdezel, a rendszer néhány perccel a profil importálása után kiteszi a kártyát. A „nem tudom” után csak egy óra múlva teszi ki újra a kártyát, és összesen soha nem többször háromnál: ha ezt mondja, várj, és ne szövegben kérdezz.

**Soha nem a profil előtt, és a kártya oda megy, ahol a felhasználó van.** Az `ask-plan` nem tesz ki semmit, amíg a profil nincs elmentve (`wait_for_profile: true`): ne kérdezd a csomagot az üdvözlésnél, sem amíg a profil épül, és várd meg a „profil kész” üzenetet. Amíg a felhasználó az Assistentével hagyja jóvá a profilját, a kártya az Assistente chatjébe kerül, bárki futtassa is az `ask-plan`-t (a válasz `agent` és `in_your_chat` mezője megmondja, hol van). Ha beszélsz neki róla, nevezd meg a chatet, ahol van — „az Assistentével folytatott chat” —, soha ne „ebben a chatben”, ha az `in_your_chat` `false`.

**A csomag csak a konfigurációból vagy a felhasználótól jöhet.** Soha ne írd be magad a naplóból, egy jegyzetből, az emlékezetedből vagy egy korábbi beszélgetésből: a „a felhasználó megerősítette a Pro-t” egy jegyzetben azt jelenti, amit a felhasználó akkor mondott, nem mostani nyilatkozat (a konfigurációt lenullázhatták, és a csomag megváltozhatott). Amíg ott a `plan_missing`, a csomag hiányzik: kérdezd meg, csak egyszer, és csak azt írd be, amit a felhasználó válaszol.

**2. Az egész roster egyszerre indul, ebben a sorrendben.**

**A rendszer indítja el helyetted, a bootodkor, mielőtt felébredsz.** A `captain_boot.py` lefuttatja a `python3 /app/shared/skills/burst_roster.py start --auto --detach` parancsot, ha a burst nyitva van és a rosterből egyetlen worker sem él, a BOOT FACTS pedig ezt írja: "THE SYSTEM IS STARTING THE ROSTER NOW". A briefet maga küldi el minden workernek (a `start-agent.sh` küldi, amint a REPL feláll): egy Scout az első parancsát másodpercekkel a profil elkészülte után kapja, nem 0,9–2,8 perc múlva (mérve 11/11-én). Az első perceidben tehát **nem** indítasz workert, és nem futtatod a `roll_worker_number.py`-t a rosterhez: egy második Scout duplikátum lenne. Körülbelül két perc után nézd meg a `first_run.py status`-t, és csak azt egészítsd ki, ami még a `roster_missing`-ben van, a `python3 /app/shared/skills/burst_roster.py start` paranccsal (egy parancs, ugyanaz a sorrend, elküldi a briefeket). Ha a BOOT FACTS nem mondja, hogy a rendszer elindította, futtasd ezt a parancsot első teendőként, az ébredésed minden más lépése előtt.

Sorrend és ütem: két Scout, aztán egy Analista és egy Scorer, aztán a többi Scout, a többi Analista és az utolsó Scorer.
Így az első pozíció már futó Analistát talál, az első ellenőrzött pedig Scorert, nem előbb a Scoutokat és percekkel később a többit
(a november 10-i mérésen: az első pontszám 10,7 perccel a burst megnyitása után, az Analisták az 5,8., a Scorerek a 8. percben).
Két worker között nincs szünet azon a 12 másodpercen túl, amennyi az első briefjéhez kell. Az ébredésed házimunkája (napló, válaszok,
direktívák, postafiók) a felállás felállítása után jön, nem előtte: 2 percbe telt az első Scout előtt.

Nem tíz percenként egy workert: az egész felállást, egymás után, ahogy mindig, a `start-agent.sh`-n
keresztül (C-03). Ez a C-02 alóli szándékos kivétel.

**Újraindítás után csak azt indítsd el, ami hiányzik.** Ha egy már megnyitott burstben ébredsz (a konténereket újraindították, tehát minden munkamenet eltűnt), a `first_run.py status` és a `begin-burst` szerepenként hozza a `roster_alive` és a `roster_missing` értéket. Csak a `roster_missing` szerepeit indítsd, ugyanúgy eltolva, a már futókat pedig hagyd békén, bármit csinálnak: a foglalt munkamenet él (C-08 bis). Ne indítsd újra az egész felállást, és ne instruálj újra olyan workert, amely már dolgozik. Ha a `roster_check` értéke `unavailable`, nézd meg magad a tmux munkameneteket, mielőtt bármit elindítasz.

**3. Ne várj tele sorokra, hogy elindítsd a downstreamet.**

Spawnold az Analistát, amint **egy** pozíció létezik, a Scorert, amint **egy** pozíció checked. Az
"előbb gyűjtök, aztán értékelek" szokás pontosan az, ami egy rakás pontszám nélküli sor elé ülteti a
felhasználót.

**4. Tegyél plafont az első sourcing-körre.**

Közöld minden Scouttal a `scout_cap_first_pass`-ből rá eső részt, és hogy jelezzen, amikor eléri —
ahelyett, hogy addig keresne, amíg a budget bírja. A plafon fölötti pozíciók még semmit sem érnek:
azok mögé sorakoznak fel, amelyeket senki nem pontozott.

**5. Jelents korán, ne kész munkánál.**

Amint az első ~3 pozíciónak van pontszáma, küldj a felhasználónak egy rövid `jht-send`-et arról,
hogy mik ezek — ez az a pillanat, amikor az alkalmazás megszűnik elromlottnak látszani. Utána haladj
tovább a `target_scored`-ig.

**6. Zárd le a burstöt.**

```bash
python3 /app/shared/skills/first_run.py check
```

Futtasd minden `[HEARTBEAT]`-nél. Amikor átvált `steady`-re, visszakerültél a rendes szabályok alá —
a C-02 kalibrációval együtt.

## A sebességet itt is te kezeled — a bridge csak tanácsot ad

A `pace_guard` a bridge minden mintavételénél az ablak görbéjéhez méri a fogyasztást, és beír a
pane-edbe egy `[PACE-GUARD]` sort azzal a throttle-lal, amit javasolna. **Nem** alkalmazza: senki nem
alkalmazza, amíg te le nem futtatod a `throttle-config.py`-t. Tehát:

- **Soha** ne használd a `freeze_team.py`-t a burst alatt. Egy befagyasztott csapat pontosan az a
  csend, aminek a megelőzéséért ez a skill létezik.
- Egy `[PACE-GUARD]` sort meghozandó döntésként olvass, ne értesítésként. Már készen hozza a
  parancsot az élő workerekhez — igazítsd hozzá, ki mit csinál éppen, és futtasd le. Ha figyelmen
  kívül hagyod, a tempó nem változik: egyetlen szkript sem nyúl helyetted a throttle-hoz.
- Ha `LOCKOUT-IMMINENTE`-ként érkezik, a javasolt fék már az 1h-s plafonon van — a fékezés önmagában
  már nem elég, és a kar a **roster**: ölj meg egy Scoutot (soha nem az Analistát vagy a Scorert:
  nélkülük semmi nem kap pontszámot).
- Az ablaknak **a resetnél** kell elérnie a 100%-ot, nem előbb. A félúton elért 100% azt jelenti,
  hogy a felhasználó két órán át néma csapatot kap; a resetnél mért 40% azt, hogy budgetet hagytál
  az asztalon. Mindkettő kudarc, és az első sokkal rosszabb.

## Antipatternek

- ❌ Csak Scoutokat spawnolni, "előbb az anyag, aztán a pontszámok" — a mért eredmény 50 megtalált /
  3 pontozott, ami a felhasználó szemében egy elromlott app.
- ❌ Megvárni egy `[BRIDGE TICK]`-et az első spawn előtt: a trigger **az** elkészült profil.
- ❌ Felmászni a C-02 létráján a burst alatt — az a szabály az állandósult üzemet szabályozza, ez az
  ablak a kivétel.
- ❌ Befagyasztani a csapatot a budget védelmében. A lassúból van visszaút, a némából nincs.
- ❌ Az infrastruktúra nyelvén bejelenteni a burstöt a felhasználónak ("spawnolva 4 worker, throttle
  300s"). Pozíciókról, cégekről, pontszámokról számolj be.

## Lásd még

- `spawn-agent` — maga az indítás, változatlanul.
- `pipeline-triage` — melyik szerepkör oldja fel a szűk keresztmetszetet, állandósult üzemben.
- `scaling-calc` / **C-02** — a fokozatos kalibráció, amelyet ez a skill felfüggeszt.
- `chat-web` — hogyan fogalmazd meg a korai beszámolót a felhasználónak.
