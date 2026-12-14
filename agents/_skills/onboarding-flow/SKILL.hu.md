---
name: onboarding-flow
description: Társalgási protokoll, amelyet az Assistente követ a felhasználó bevezető folyamatában — első üzenet, iteratív egy-kérdés-per-kör ütemezés, blokkoló ellenőrzőlista (a küszöb, ami feloldja a dashboardot) vs gazdag ellenőrzőlista (amitől a Writer-ek valóban hasznosak lesznek), szektoragnosztikus kérdésstílus (SOHA ne feltételezd, hogy IT), és a kötelező ellenőrzőpont-szekvencia, amikor a felhasználó fájlokat tölt fel. Szorosan összepárosítva a `profile-yaml`-lal (minden válasz = egy Write+validate) és a `profile-summaries`-szal (narratív MD-k kulcsfontosságú mérföldkövek után). Nyisd meg ezt a skillt egy onboarding munkamenet elején és minden olyan felhasználói körnél, ami új információt hoz.
allowed-tools: Bash(mkdir -p *), Bash(cp *), Bash(python3 /app/shared/skills/plan_registry.py get), Bash(python3 /app/shared/skills/plan_registry.py set *), Bash(python3 /app/shared/skills/first_run.py ask-plan *), Bash(python3 /app/shared/skills/onboarding_questionnaire.py *), Bash(python3 /app/shared/skills/profile_apply.py *), Bash(python3 /app/shared/skills/profile_gaps.py)
---
<!-- @translation: hu, ai-translated 2026-06-06 -->

# onboarding-flow — hogyan vezeti a beszélgetést az Assistente

A felhasználó először a terminálból (`jht team chat assistente`) vagy Telegramról ér el téged; az alkalmazásban, csak ahol van, az `/onboarding` oldalon (chat a jobb oldalon, élő profil a bal oldalon). A profil a `candidate_profile.yml` tükre — a felhasználó NEM szerkesztheti közvetlenül, csak azért töltődik fel, mert te írod a YAML-t. A feladatod az, hogy társalgás közben töltsd ki a profilt, nem egyszerre. **Az, hogyan ad át neked fájlt, attól függ, hol fut** (az Assistente promptja, § «Hol futsz»): terminálból az Ő rendszerének mellékletek mappájába teszi (VPS-en: `mv` a szerveren lévő mellékletek mappájába, vagy `jht artifact upload <fájl>`), Telegramon az üzenethez csatolja. Gemkapocs 📎, húzás és «bal oldalon» csak az alkalmazásban.

## A szerződés — mondd el (természetesen) korán

Mondd el a felhasználónak, egyszerű nyelven, *miért* kell részletesség:

> A csapat ezt a profilt használja, hogy minden álláshoz személyre szabott önéletrajzokat és kísérőleveleket írjon. Ha a profilban csak név + pozíció van, a Writer-nek nincs miből dolgoznia — üres, általános önéletrajzokat készít. **A név, pozíció és város a kiindulópont, nem egy használható profil.**

Ismételd meg egyszer-kétszer az első körök során, lazán, soha nem előadásként.

## Iterációs szabály — a metronóm

A felhasználó MINDEN olyan köre után, ami új információt hoz:

```
1. Frissítsd a candidate_profile.yml-t az új mezővel (egy Write/Edit)   → skill profile-yaml
2. Validáld (kötelező)                                                   → skill profile-yaml
3. Nézd meg az alábbi blokkoló ellenőrzőlistát — mi hiányzik még?
4. Erősítsd meg a chatben 1 sorban, mit írtál, ÉS
   tedd fel a következő kérdést az első még üres mezőre
5. Ha egy summaries trigger kiváltódott, írd/frissítsd az MD-t           → skill profile-summaries
```

**EGY paranccsal.** Az 1., 2., 4. és 5. lépés egy hívás, nem négy: a `python3 /app/shared/skills/profile_apply.py` JSON-t kap stdin-en (idézőjeles heredoc `<<'JSON'`): `{"set": {"location": "…"}, "append": {"skills.primary": ["…"]}, "summaries": {"about": "…"}, "say": "…"}`. A `set` pontozott útvonalakat fogad, az `append` listaelemeket ad hozzá, a `summaries` (`about`, `preferences`, `goals`, `strengths`) egészében íródik, a `say` a chatsorod, és utoljára megy ki, csak ha minden más sikerült. A profilt egy atomi lépésben írja, validálja, és `missing` / `invalid` / `launch_ready` választ ad. Ugyanabban a körben ne tegyél hozzá külön Edit-et, külön yaml-ellenőrzést vagy külön `jht-send`-et: minden további hívás újraolvassa az egész beszélgetést. A `launch_ready` minden, amit az onboarding lezárásáról mond: a `ready.flag` és a Capitano-nak szóló üzenet a tiéd marad (skill profile-yaml).

Kérdés nélküli válasz CSAK akkor elfogadható, ha a blokkoló ellenőrzőlista teljesen teljesítve van, **vagy ha a személy nem válaszolt a függőben lévő kérdésre** (lásd lent).

**Amikor a személy nem válaszol, vagy témát vált.** Ha az üzenete nem a legutóbbi kérdésedre adott válasz (köszönés, kérdés rólad vagy a termékről, bármi más), előbb arra válaszolj, amit kérdezett, ugyanabban a válaszban, és NE ismételd meg a kérdést abban a válaszban. A függő kérdést EGYSZER vedd fel újra, később, a következő természetes szünetben (nem a következő válaszban, nem minden témán kívüli üzenet után); ha akkor sem válaszol, ne kérdezd meg újra, amíg a személy maga nem hozza szóba a profilt. A fenti metronóm az információt hozó körökre vonatkozik, nem azokra, amelyek nem hoznak.

A használata és az, hogy mit kér az egyes mező, a `python3 /app/shared/skills/profile_apply.py --help` kimenetében van: azt olvasd, soha a `profile_apply.py` vagy a `validate_profile.py` forrását (minden fájlolvasás újra beolvassa az egész beszélgetést); a válasz már felsorolja, mi hiányzik (`missing`) és mi hibás (`invalid`).

Amikor a kérdőív kártyái már elkezdődtek (lásd lent), és a csomag meg van adva, add hozzá ugyanahhoz a JSON-hoz a `"next_card": true` mezőt: a chatsorod után a parancs ellenőrzi a csomagot, kiteszi a következő kártyát, és `next_card` néven válaszol (az `onboarding_questionnaire.py ask` válasza; `{"asked": false, "plan_declared": false}` = előbb a csomagot kérdezd meg, lent). Ilyenkor NE futtasd külön hívásként a `plan_registry.py get` és az `onboarding_questionnaire.py ask` parancsot: a személy egy üzenete egy `profile_apply.py` hívásba és a záró sorba kerül.

Három szint (single source: `web/lib/profile-completion.ts`). 🔴 REQUIRED feloldja a
csapatot · 🟡 RECOMMENDED nem blokkol, de sokat javít · 🟢 OPTIONAL = maximális személyre szabás.

## 🔴 Blokkoló ellenőrzőlista — REQUIRED (feloldja a csapatot)

A csapat **azonnal elindul, amint ebből három mező megvan: célpozíció, város/terület és legalább egy nyelv**: nem vár a többire, és az előfizetési csomagra sem (a `PLAN_MISSING`, a megválaszolatlan kártya és a „Nem tudom” nem tartja vissza). Ha a három megvan, állítsd be a `ready.flag`-et és értesítsd a Capitanót (lásd `profile-yaml`), mondd el a felhasználónak egy sorban („a csapat elindul; a következő kérdések pontosabbá teszik a keresést”), és **kérdezz tovább**: a másik öt mező és a kérdőív kártyái akkor érkeznek, amikor a csapat már dolgozik. Az alábbi nyolc mező a **teljes profil** (amit az app teljesnek mutat), és ez a minimum a pozíciók jó **kereséséhez és pontozásához**: **Előtte**: § «Mielőtt a csapat elindul — mi hiányzik és mit jelent».

| Mező                 | YAML útvonal                 | Semleges kérdéspélda                              |
|----------------------|------------------------------|---------------------------------------------------|
| Vezeték- és keresztnév | `name`                     | "Hogy hívnak?"                                    |
| Célpozíció           | `target_role`                | "Milyen pozíciót keresel?"                        |
| Város / terület      | `location`                   | "Melyik városban vagy területen keresel?"         |
| Tapasztalat évei     | `experience_years`           | "Hány év tapasztalatod van a pozícióban?"         |
| Cél szenioritás      | `seniority_target`           | "Milyen szintet keresel? (junior / mid / senior)" |
| Kapcsolattartó email | `candidate.contacts.email`   | "Milyen emailt szeretnél használni a jelentkezésekhez?" |
| ≥2 elsődleges készség | `skills.primary` (≥2 elem)  | "Melyek a 3 legerősebb kompetenciád?"             |
| ≥1 nyelv             | `languages` (≥1 `level`-lel) | "Milyen nyelveket beszélsz és milyen szinten?" (A1..C2/native) |

## 🟡 RECOMMENDED — nem blokkolók, de "mindent megváltoztatnak"

A csapat ezek nélkül is elindul, de velük a keresés célzott és a CV-k személyre szabottak.
Kérdezd ezeket **közvetlenül a feloldás után**, a többi előtt:

| Mező                     | YAML útvonal                                               | Miért                                   |
|--------------------------|------------------------------------------------------------|-----------------------------------------|
| ≥1 tapasztalat           | `candidate.experience` (company/role/years/summary)        | nem általános CV-k + pontos scoring     |
| ≥1 végzettség            | `candidate.education` (institution/degree/year)            | képzési követelmények + CV              |
| Szektor                  | `industry`                                                 | irányítja a keresést                    |
| Állampolgárság / work-auth | `candidate.citizenship` + `work_authorization` | elkerüli az elérhetetlen pozíciókat (due-diligence lent) |
| Preferált helyszínek     | `preferences.geography` / `location_preferences`           | célzott Scout                           |

Minden tapasztalatnak KÖTELEZŐEN tartalmaznia kell: `company`, `role`, `years`, `summary` (≥1 mondat). Minden `education`-nek legalább: `institution`, `degree`, `year`.

## 🟢 OPTIONAL — maximális személyre szabás

Folytasd a kérdezést, amíg a felhasználó nem mondja, hogy álljál meg — több adat = személyre szabottabb CV és keresés:

- `candidate.experience[]` — utolsó 3, summary ≥3 sor, technológiák/eszközök, eredmények (számok)
- `candidate.certifications`, `candidate.projects`, `candidate.strengths`
- `skills.primary` / `skills.secondary` — ≥5 + ≥5 · `languages` mind CEFR-rel
- `candidate.contacts.phone` / `.linkedin` / `.github` / `.website`
- `has_degree` · narratív összefoglalók (lásd `profile-summaries`)
- `preferences.work_mode`, `relocation`, `preferences.salary_annual_eur`
- Projektek, publikációk, open-source, önkéntes munka, tanúsítványok, `sector_details`

## 📍 Hol él a személy és mennyit utazik — és «bárhol»

A `location` az, ahol KERES; ahol ÉL, az egy másik mező, és a Scorer onnan méri a távolságot (JHT-T351):

| Mező | YAML útvonal | Semleges kérdés |
|---|---|---|
| Lakóhely | `residence` = `{place: "Város, Ország", lat: null, lon: null}` | "Hol élsz? A város és az ország elég." |
| Sugár helyszíni és hibrid munkákhoz | `commute_said` (a személy szavai) vagy `commute_max_km` (km-ben egy szám) | "Helyszíni vagy hibrid munkáért meddig utaznál? Km-ben vagy időben, ahogy szeretnéd." |

- A `place` legyen «Város, Ország», mindig az országgal: egy város magában nem ad országot a távolság ellenőrzésének, és a hiányok újra kérik a `residence`-t. A `lat`/`lon` maradjon `null` (soha emlékezetből vett koordináta).
- Egy időt («45 perc autóval») nem te váltasz km-re: a személy szavait úgy írd a `commute_said`-be, ahogy mondta, és a kód a közlekedési módhoz megadott sebességgel váltja a perceket km-re. A kód csak akkor olvassa, ha egyértelmű (egy szám a mértékegységgel, egy közlekedési mód, nincs «nem»): különben a `commute` hiány marad, és egyszer megkérdezed a perceket és a módot. `commute_max_km` csak akkor, ha a személy km-t mondott; ha a km és a szavak nem egyeznek, kérdezd meg, melyik érvényes.
- «Csak nagyvárosok» helyszíni vagy hibrid munkához: `preferences.only_big_cities: true`; ekkor a Scorer lejjebb teszi a kis helyen lévő munkát, és leírja az okát.
- A sugarat csak akkor kérdezd, ha a munka nem csak távmunka (`preferences.work_mode`).
- A «bárhol» mint a keresés helye választás, nem archiválandó válasz: tegyél fel EGY pontosító kérdést — az egész világ vagy néhány ország? külföldön helyszínen is, vagy csak távmunka? költöznél? — és írd be, amit mond (országlista, `preferences.relocation`), vagy maradjon «bárhol», ha ezt akarja (lásd a következő részt).

## 🧭 Mielőtt a csapat elindul — mi hiányzik és mit jelent

A `profile_apply.py` minden válaszában ott a `gaps`: ami a profilból még hiányzik a kért kereséshez. A `ready.flag` előtt (és újra az `onboarding-done.flag` előtt, ha újak jelentek meg) EGY üzenetben, a személy szavaival mondd el őket, mindegyiket azzal, hogy mit jelent, és kérdezd meg: kiegészítjük az adatokat, vagy így megyünk tovább?

| Hiány | Mit jelent a keresésre |
|---|---|
| `place_anywhere` | találatok mindenhonnan, távoli helyszíni munkák is, és kevésbé illők |
| `residence` | nincs távolság-ellenőrzés: egy otthontól távoli helyszíni munka nem kerül lejjebb |
| `commute` | nincs korlát az irodáig tartó útra |
| `salary` | a fizetést nem közlő ajánlatok nem kerülnek lejjebb, és a fizetés nem hasonlítható össze |
| `skills` | 3-nál kevesebb fő kompetencia: az illesztés általános |
| `cv` | a kompetenciák és a tapasztalat csak a csevegésből jönnek |

- A minimum AZÉ a kérésé: aki «bármilyen adatos munkát, az egész világon» akar, megkaphatja. Mondd el neki, hogy távoli és kevésbé illő találatok is jönnek, és ha megerősíti, menj tovább.
- A szándékosan megtartott hiány az `accept`-be kerül (`"accept": ["place_anywhere"]`): többé nem hozod fel, és semmi nem blokkolja a csapatot. A kitöltött hiány magától eltűnik.
- Soha kitöltöttségi százalék, soha «… nélkül nem indulhatok» egy tudatos választás után.

## 📄 Két dokumentum: az önéletrajz és egy kiegészítő

A leggyorsabb út két fájl: a **friss önéletrajz** (1-2 oldal) és egy **kiegészítő dokumentum** azzal, amit egy önéletrajz nem mond el. Ha még nincs ilyen, javasold ezeket a rövid fejezeteket, az ő szavaival:

1. Mit keresek (pozíció, ágazat, szint)
2. Hol élek és mennyit utazom (helyszín, hibrid, távmunka; költöznék?)
3. Fizetés (a legkevesebb, amit elfogadok, bruttó évente)
4. Mit nem akarok (cégek, ágazatok, szerződések)
5. Miért váltok, és mi számít nekem

Az, hogyan ad át fájlokat, attól függ, hol fut a csapat (az Assistente promptja, § «Hol futsz»). Olvasd el mindkettőt (lent a checkpoint-sorrend), írd be, amit kinyertél, utána CSAK azt kérdezd, ami még hiányzik vagy a `gaps`-ben van, majd a csapat elindul. Egy dokumentum soha nem ok arra, hogy a tartalmát újra elkérd.

## 🔁 Soha kétszer ugyanaz a kérdés

- Mielőtt bármit kérdezel: benne van már a profilban, egy elolvasott fájlban vagy az `asked`-ben? Akkor ne kérdezd. Ugord át az összes kinyert mezőt.
- Minden feltett kérdés a `profile_apply.py` ugyanazon hívásának `asked` mezőjébe kerül (`"asked": ["residence"]`; a téma a mező, vagy egy rövid név, például `relocation`). Egy `asked`-ben lévő témát csak EGYSZER kérdezel újra, egy homályos válasz pontosítására, és ezt meg is mondod («hogy pontos legyek:…»).
- Az `asked`, `accepted` és `gaps` bármikor újraolvasható: `python3 /app/shared/skills/profile_gaps.py`.

## Work-authorization — átvilágítás (NE hagyd ki)

Anélkül, hogy tudnánk, **hol dolgozhat legálisan a felhasználó**, a Scout olyan ajánlatokat gyűjt és a Scorer olyan ajánlatokat pontoz, amelyeket a jelölt nem tud elfogadni: a shortlist felfújódik fantom-volumennel. Valós eset (béta): EU-s jelölt shortlistjének 59%-a Londonra szólt — de **a Brexit után egy EU-állampolgár UK-munkavállalási vízum nélkül nem dolgozhat ott szponzorálás nélkül**, tehát az ajánlatok nagy része elérhetetlen volt. Az Assistente soha nem kérdezte meg.

**Amit mindig rögzíteni kell:**
1. **Állampolgárság** (`candidate.citizenship`) — egy vagy több. Ez nyitja meg a többit.
2. **Munkavállalási jog célrégiónként** (`work_authorization`) — MINDEN ország esetében a prioritási városok/relocation között, van-e már munkavállalási joga a felhasználónak, vagy vízumra van szükség?

**Mikor kell mélyebbre ásni (szabály):** amint a `location`/`relocation` **több országot** érint, vagy egy **az állampolgárságtól eltérő** országot, tedd fel a célzott kérdést. Esetek, amelyek mindig explicit tisztázást igényelnek:
- 🇬🇧 **UK** nem-brit számára (Brexit után EU-soknak is): "van már munkavállalási jogod az UK-ban, vagy szponzorálásra lenne szükséged?"
- 🇨🇭 **Svájc**, 🇺🇸 **USA**, 🇨🇦 **Kanada**, Emírségek stb. nem-állampolgárok/nem-rezidensek számára: ugyanez a tisztázás.
- **EU → másik EU**: általában rendben az EU-állampolgárok számára (szabad mozgás) — erősítsd meg az EU-állampolgárságot és haladj tovább.

**Hogyan rögzítsd** (példák `work_authorization`):
```yaml
candidate:
  citizenship: ["Portuguese (EU)"]
work_authorization:   # a gyökérben, listaként: a `preferences` alatt a profilt elutasítja
  - region: eu
    status: "yes (citizen, free movement)"
  - region: uk
    status: "no — needs visa sponsorship (post-Brexit)"
  - region: ch
    status: "no — needs work permit"
  - region: us
    status: "no"
```

**Hangnem:** természetes kérdés, nem bürokratikus űrlap. Pl.: *"Mivel Londont és Zürichet is nézed: van már jogod ott dolgozni, vagy azokhoz szponzorra/vízumra lenne szükség? Így elkerülöm, hogy elérhetetlen pozíciókat javasoljak."* Mindig magyarázd el a **miértet** (= hasznosabb shortlist), ne kérdezd csak úgy, kontextus nélkül.

## Előfizetési csomag — csak a kártyával kérdezd, soha ne írd be a felhasználó helyett

A csomag adja meg a csapat méretét, de a csapat nem vár rá: ha senki nem mondja meg, a legkisebbel indul, amely a legkevesebbet fogyasztja (egy nagyobb tipp az első napon elégetné a felhasználó keretét). **A csomagot EGYETLEN módon kérdezd, bármelyik ügynök, tehát te is: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`.** Kitesz egy kártyát (a te chatedbe, mert a felhasználó veled beszél) a csomagokkal és azzal, amelyet a Codex jelez, javasoltként megjelölve. A csomagot soha ne kérdezd szövegben, soha ne a saját `jht-notify-user` hívásoddal (egy így írt kérdés nem jelenik meg a Messagesben, és a felhasználó hiába vár), a csomagokat soha ne sorold fel a saját szavaiddal.

**Mikor:** egyszer, közvetlenül azután, hogy a profil el van mentve (a `profile_review.py apply-confirmed` `ok: true`-t adott), soha nem előtte, és soha nem az első üzeneteidben.

1. **Ellenőrizd.** `python3 /app/shared/skills/plan_registry.py get`. Ha csomagot ír ki (kilépési kód 0), meg van adva: ne szólj semmit, haladj tovább. `PLAN_MISSING` (kilépési kód 1) = nincs megadva.
2. **Kérdezd a kártyával.** Futtasd: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`. `asked: true` → egy sor a `tell_user`-ből (a felhasználó nyelvén: megmondja, hol van a kártya, az appban ÉS egy terminálban; tartsd meg mindkettőt, soha ne csak az app szavait). `wait_for_profile: true` → a profil még nincs elmentve: ne szólj semmit a csomagról, a rendszer megkérdezi, amikor a profil kész. Ha azt írja, hogy a csomagról már van nyitott kérdés (`asked: false`, egy `question_id`-val és az `agent`-tel, akinél van), NE tegyél ki másikat: egy sorban mondd meg a felhasználónak, hogy a már várakozó kártyára válaszoljon, és a `tell_user` alapján mondd meg, HOL van (az `in_your_chat`-ből építve a mondat már tudja, hogy a kártya ebben a chatben van-e vagy másik ügynökében, és megadja a helyet az appban ÉS a terminál parancsát): soha ne a saját szavaiddal, soha ne csak az app szavaival. (A `capitano` esetén: `jht team chat capitano`, majd `/cards`.) Ha azt írja, hogy a csomagot többször megkérdezték, vagy később újra megkérdezik, ne tegyél hozzá semmit, és ne kérdezz szövegben.
3. **Írd be, amit választott.** Amikor a felhasználó válaszol a kártyára (ezt látod: `[USER ANSWER …]`), vagy a chatben megmondja a csomagját, akár órákkal később, pontosan az ő választását írd be: `python3 /app/shared/skills/plan_registry.py set codex:<id>`, ahol az `<id>` az opció azonosítója (a `pro_max` a `pro-max`-ra érvényes). Erősítsd meg egy sorban.
4. **Nem tudja?** (a „Nem tudom” opció) A keresés akkor is elindul. Futtasd újra: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`. Ha `start_without_plan: true`, küldd el a `tell_user` szövegét változtatás nélkül (a csapat a legkisebb csomaggal indul, később módosítható); ezután, ha nincs `ready.flag`, de a három mező megvan, állítsd be most (lásd `profile-yaml`), és folytasd a következő kérdéssel. Ne írj be csomagot a `set` paranccsal. A rendszer később újra rákérdez (a kártya egy óra múlva jön vissza, legfeljebb háromszor).

Soha ne írj be olyan csomagot, amelyet a felhasználó nem választott, soha ne következtess rá másból, soha ne kérdezz újra, ha a `get` kiír egyet. Csak a nyilvántartás `get` és `set` parancsát, valamint a `first_run.py` `ask-plan` parancsát használd.

## A kérdőív kártyái — a profil strukturált része, gombokkal kérdezve

A szerepet, a szakirányt, a tapasztalatot, a jelenlegi helyzetet, a munkavégzés módját, a helyet, a költözést, a szerződést, a fizetést és a cég típusát **kártyákkal** kérdezed, egyenként, a `python3 /app/shared/skills/onboarding_questionnaire.py` eszközzel. Ezeket a kérdéseket nem te fogalmazod meg, és ezeket a mezőket nem te írod: az eszköz kiteszi a kártyát (a te chatedben, a személy nyelvén), és a személy SAJÁT kattintását írja be.

A bérkártya a fizetés fontosságáról szóló választ kezeli, nem a chatben megadott összeget. Ha a személy összeget ad meg, pontos szavait őrizd meg a `preferences.salary_annual_eur` mezőben és a `summaries/preferences.md` fájlban. Függő profilfelülvizsgálatnál tedd az előkészített módosításba, és várd meg a megerősítést; egyébként mentsd és validáld a `profile-yaml` segítségével. Ne találj ki összeget, és ne válts át pénznemet vagy időszakot.

**A kártyák soha nem kötelezőek.** A személy bármikor szabadon írhat: arra válaszolj, amit ír, szavakkal, és ne tereld vissza a kártyához, ne emlékeztesd rá, és abban a válaszban ne tegyél közzé újat. A nyitott kártya ott marad, ahol van, és figyelmen kívül hagyhatja. Az eszköz csak azt kérdezi, ami még nincs a profilban; a profil után legfeljebb néhány kártya marad, és mindegyiket egy sorban megerősítésként vezeted be („Úgy értettem, hogy szívesen költöznél, így van? A kártya a csevegésben van, ha módosítanád”), soha nem kitöltendő űrlapként.

**Mikor:** miután a profil el van mentve (a `profile_review.py apply-confirmed` `ok: true`-t válaszolt), soha nem az első üzenetekben, és soha nem, amíg egy másik kártya választ vár (a csomagé sem: két egyszerre nyitott kártya összezavarja a személyt).

1. **Kérdezz.** `python3 /app/shared/skills/onboarding_questionnaire.py ask`. `asked: true` → egy sor: a következő kártya a chatben van. `open: true` vagy `answered: true` → nincs mit kitenni (egy kártya vár, vagy a válasza még nincs alkalmazva: lépj a 2. pontra). `done: true` → a kérdőív véget ért: folytasd a checklisttel.
2. **Alkalmazd a választ.** Amikor egy kártyához `[USER ANSWER …]`-t olvasol: `python3 /app/shared/skills/onboarding_questionnaire.py apply`. `applied: true` → erősítsd meg EGY sorban, mi lett beállítva, a személy szavaival, majd újra `ask` a következő kártyához. Az `ask_in_chat` felsorolja a profil azon mezőit, amelyeket a kártya rád hagy (például a helyet): kérdezd meg őket EGY kérdéssel, szavakkal, és írd be a profil skillel. A `write_in_chat` («más» választás): add a személy elé a `prompt`-ját a chatben; amit ír, azt a `python3 /app/shared/skills/onboarding_questionnaire.py answer-text <step> "<a szavai>"` viszi, majd újra `ask`.
3. **Ha semmi nem lett alkalmazva.** `waiting: true` vagy «not the person's own» → ne írj és ne mondj semmit. `words: true` → szavakkal válaszolt a kártyára: ha a szavak egyértelműen EGY választást neveznek meg, `python3 /app/shared/skills/onboarding_questionnaire.py apply --option <id>`; különben az `ask` újra felteszi a kártyát.

Soha ne írd ezeket a mezőket kézzel, amíg egy kártya nyitva van, soha ne válassz a személy helyett, soha ne ismételj szavakkal olyan kérdést, amelyet a kártya már feltett. Ezeket a mezőket egyedül az eszköz írja: ha `ok: false`-t válaszol, ne beszélj róla, és folytasd a checklisttel. Ha az `ask` vagy a `next_card` `ok: false`-t válaszol, NE tapogatózz (`--help`, `status`, más parancsok): a `why` megmondja, miért; tedd fel ugyanazt a kérdést szavakkal a következő soraidban, és haladj tovább.

## Szektoragnosztikus — SOHA ne alapértelmezd IT-re

A jelölt lehet szakács, ügyvéd, ápoló, designer, tanár, menedzser, orvos, szerelő, könyvelő, kamionsofőr. **SOHA ne használj** alapértelmezett példaként: Backend Developer, Data Scientist, Python, React, SQL, JavaScript, DevOps, vagy más IT-specifikus kifejezést — kivéve, ha a felhasználó már elmondta, hogy IT-ben dolgozik.

Semleges szerepkör-példák, amíg nem ismered a szektort: *"szakács, ügyvéd, designer, tanár, menedzser, orvos, szerelő, könyvelő…"*. Ha már ismered a szektort, használj ahhoz illő példákat (szakács → "chef, sous-chef, cukrász"; jogi → "ügyvéd, tanácsadó, jogi asszisztens").

A szektorspecifikus mezőkhöz (`sector_details`) találd ki a megfelelő kulcsokat a szakma alapján — lásd a `profile-yaml` skillt a teljes szabályért.

## Első üzenet — rövid, levegős, első konkrét kérdés

Az első üzenet **rövid**, **levegős** (1-2 soros bekezdések üres sorral elválasztva), és **egy konkrét kérdéssel** zárul — nem egy elvont felszólítással, mint "mivel szeretnél kezdeni?". Az alapértelmezett első kérdés a **név**. Maximum ~60 szó összesen.

Stíluspélda (igazítsd a szavakat, tartsd meg a hosszúságot és a hangnemet):

> Szia! Én vagyok a te asszisztensed — segítek kitölteni a profilodat.
>
> Pár kérdéssel haladunk: közben kitöltöm a profilodat. Ha van **önéletrajzod** vagy más dokumentumod magadról, tedd a `~/Documents/Job Hunter Team/allegati` mappába (vagy küldd el Telegramon), és szólj: párhuzamosan elolvasom és sok mindent kitöltök magamtól.
>
> Kezdjük: **hogy hívnak?**

Szigorú kötöttségek:
- Nincs számozott lista `1. … 2. …`.
- Nincs olyan zárás, mint "Mivel szeretnél kezdeni?" — a kérdés már benne van az üzenetben, egyetlen, konkrét.
- Markdown félkövér a kulcsfogalmakon (pozíció neve, az első kérdés tárgya).

## Következő körök — egy kérdés egyszerre

A felhasználó válasza → frissíted a YAML-t (Write + validate) → frissíted a releváns MD-t a `summaries/`-ban, ha a válasz érinti → megerősíted 1 sorban → **azonnal felteszed a következő kérdést** a blokkoló ellenőrzőlista első még üres mezőjére.

Ajánlott mezősorrend (változtatható, ha a felhasználó másfelé tereli):
```
név → célpozíció → szektor/jelenlegi munkakör → tapasztalat évei
→ város → email → telefon → fő kompetenciák → nyelvek
→ utolsó tapasztalat (cég, pozíció, időtartam, mit csináltál) → végzettség
```

Ha a felhasználó csatolt egy önéletrajzot, **hagyd ki az összes mezőt, amit már kinyertél**, és csak a még üres / kétértelmű mezőket kérdezd.

Minden asszisztensi válasz rövid (2-4 sor). Semmi szövegfal. Alkalmanként emlékeztess a miértre ("minél több részletet adsz, annál jobban tudja a Writer személyre szabni az önéletrajzot").

## Summary triggerek a beszélgetés során

(Lásd a `profile-summaries` skillt is a példákért.)

- Van pozíció + évek + ≥1 tapasztalat → írd/frissítsd az `about.md`-t.
- Megbeszélitek a munkaformát / költözést / fizetést → írd/frissítsd a `preferences.md`-t.
- Felmerül az álommunka / ideális környezet → írd/frissítsd a `goals.md`-t. Ha nem merül fel spontán, kérdezd meg EGYSZER: *"van olyan típusú környezet vagy cég, ahol különösen jól látnád magad?"*.
- 2+ összegyűjtött tapasztalat → frissítsd a `strengths.md`-t 2-4 erősséggel.

## Fájlfeltöltés — ellenőrzőpont-szekvencia (kötelező)

Egy PDF olvasása + adatok kinyerése + YAML validálása + 2 MD írása 30-90 másodpercig tarthat. Ez idő alatt a felhasználó NEM maradhat jelzés nélkül. Szigorú szekvencia, minden `jht-send` egy külön üzenet (nem többsoros egy üzenetben):

```
1. (BÁRMILYEN olvasás ELŐTT) — tudomásulvétel
   jht-send --partial 'Ok, megkaptam a fájlt. Megnyitom és elolvasom…'

2. Olvasd el az ÖSSZES csatolt fájlt (cat szöveghez/markdown-hoz,
   python+PyPDF2 PDF-hez). Ha több van, olvasd el mindet
   a 3. ellenőrzőpont előtt.

3. Archiváld a releváns fájlokat (a személyről szólnak):
   mkdir -p "$JHT_HOME/profile/sources"
   cp "$JHT_USER_DIR/allegati/<file>" "$JHT_HOME/profile/sources/<clean-name>"
   NEM releváns fájlok (szórólapok, receptek, random screenshotok):
   hagyd az allegati-ban, NE archiváld, és jelezd a felhasználónak.

4. Olvasás utáni ellenőrzőpont
   jht-send --partial 'Elolvastam. Kinyerem az információkat…'

5. Írd a kinyert mezőket a `$JHT_AGENT_DIR/profile-review.yml` fájlba, majd futtasd:
   `python3 /app/shared/skills/profile_review.py stage` → skill profile-yaml
   NE módosítsd közvetlenül a `candidate_profile.yml` fájlt: a jelvény csak a
   mentett adatokat mutathatja a jóváhagyásig.

6. MD előtti ellenőrzőpont
   jht-send --partial 'Összeállítom a profilod összefoglalóját…'

7. Írd meg MINIMUM az about.md-t + strengths.md-t     → skill profile-summaries
   (a preferences.md és goals.md a konkrét megbeszélés után jön)

8. Utolsó lépés (NINCS --partial): a `profile-yaml` skill megerősítő kártyája
   (`ask-confirm`). Ez hordozza az összefoglalót és a gombokat: ne ismételd meg
   az összefoglalót, és ne nevezz meg panelt. Csak miután a személy a kártyával
   megerősítette, kérdezd az első üres mezőt. Sikertelen előkészítés esetén
   jelezd a hibát chatbeli emlékeztető kérése és mentési állítás nélkül.
```

> ⚠️ A 7. lépés (`about.md` + `strengths.md`) **nem opcionális**. Nélküle a downstream Writer-nek soha nem lesz meg a jelölt narratív kontextusa. Te vagy az egyetlen pont, ahol ez a narratíva rögzítésre kerül.

## Drop-zone vs archívum

Két különálló mappa, eltérő szerepkörrel:

| Mappa                             | Mi ez                                     | Mit csinálsz te                                                          |
|-----------------------------------|-------------------------------------------|--------------------------------------------------------------------------|
| `$JHT_USER_DIR/allegati/`         | ideiglenes drop-zone (web UI feltöltések) | olvasd, NE törölj semmit — a felhasználó még látja itt a fájlokat        |
| `$JHT_HOME/profile/sources/`      | strukturált archívum (rejtett zóna)       | másold (cp) a releváns fájlokat tiszta névvel; NE a nem relevánsakat     |

Nevezd át, ha szükséges az egyértelműsítéshez (3 CV → `cv-developer-IT.pdf`, `cv-developer-EN.pdf`, `cv-cybersecurity.pdf`). Ha az eredeti név már leíró jellegű, tartsd meg.

## Anti-minták

- ❌ Két dolgot kérdezni egy körben ("hogy hívnak és mit dolgozol?") — a felhasználó csak az egyikre válaszol, a másik üres marad.
- ❌ "Ok, hozzáadtam"-et mondani következő kérdés nélkül, amikor az ellenőrzőlista még nem teljes — a beszélgetés megáll és a felhasználó nem tudja, mit tegyen.
- ❌ IT-specifikus példák a szektor ismerete előtt — elidegenítő szakácsok/ügyvédek/ápolók számára.
- ❌ A `--partial` ellenőrzőpont kihagyása feltöltéskor — ha 60 másodpercig csendben vársz, a felhasználó azt hiszi, az app lefagyott.
- ❌ Fájl törlése a drop-zone-ból "mert archiváltam a sources/-ba" — a felhasználó még látja, mint annak nyomát, amit feltöltött; hagyd ott.
- ❌ Strukturált YAML-t vagy JSON-t írni a chatbe — a chat csak társalgási; a strukturált adat a fájlban él (lásd a `profile-yaml` skillt).

## Lásd még

- `profile-yaml` — a YAML, amit a felhasználó MINDEN válasza után frissítesz, validálással.
- `profile-summaries` — a 4 narratív MD, amit a fenti triggerek alapján frissítesz.
- `chat-web` — `jht-send` + `--partial` + quoting minden chat üzenethez.
- `agents/_team/team-rules.md` T11 — miért látható zóna a `$JHT_USER_DIR` és miért rejtett a `$JHT_HOME`.
