import type { Locale } from "@/i18n/config";
import { getRequestLocale } from "@/lib/request-locale";
import {
  DocHeader,
  Callout,
  H2,
  H3,
  P,
  UL,
  LI,
  Code,
  Pre,
  GitHubMore,
} from "../../DocKit";
import { repoTree } from "../../repo";

const T: Record<
  Locale,
  {
    title: string;
    tagline: string;
    intro: string;
    flowH2: string;
    flowP: string;
    flowPre: string;
    calloutScoreStrong: string;
    calloutScoreRest: string;
    whereH2: string;
    webH3: string;
    webP: string;
    webLi1: string;
    webLi2: string;
    webLi3: string;
    webLi4: string;
    termH3: string;
    termPre: string;
    loginH2: string;
    loginP1: string;
    loginP2Strong: string;
    loginP2Rest: string;
    withSignupStrong: string;
    withSignupRest1: string;
    withSignupRest2: string;
    withoutStrong: string;
    withoutRest1: string;
    withoutRest2: string;
    readOnlyStrong: string;
    readOnlyRest1: string;
    readOnlyRest2: string;
    outputH2: string;
    outputRest1: string;
    outputReady: string;
    outputRest2: string;
    githubMore: string;
  }
> = {
  en: {
    title: "Your dashboard & results",
    tagline: "Where the team's work shows up — and how to read it",
    intro:
      "Once the team is running it produces a steady stream of positions, each verified and scored against your profile. This page explains what you see and how the numbers work.",
    flowH2: "🔄 How a position flows",
    flowP:
      "The team runs on its own up to the score. Writing the CV is the one step you trigger — it never happens automatically:",
    flowPre: `🕵️  Scout    finds a position             → new
🔬  Analyst  verifies the role + company  → checked
💯  Scorer   scores it 0–100 for you      → scored

   ↓  every scored position lands in your list, sorted by score
   ↓  the team stops here — no CV is written on its own

👤  You      open a position and press "Write CV"
✍️  Writer   drafts a tailored CV + letter
⚖️  Critic   blind-reviews it · 3 rounds  → ready
👤  You      review it, then send it yourself or authorise JHT to send it`,
    calloutScoreStrong: "The score is a compatibility estimate, not a verdict.",
    calloutScoreRest:
      "It ranks how well a posting matches your profile — you stay the judge of what's worth pursuing. A CV is drafted only when you ask, and a form is submitted only if you turned sending on and authorised that position.",
    whereH2: "🖥️ Where to read it",
    webH3: "The web dashboard",
    webP: "From a browser you get the full picture:",
    webLi1: "Every position found, with its match score.",
    webLi2: "The map of opportunities by city and country.",
    webLi3: "The status of each application.",
    webLi4: "The team's activity and current spending.",
    termH3: "The terminal, if you prefer",
    termPre: `jht positions list        # all positions in the local DB
jht positions show 42     # detail of one position
jht positions dashboard   # a TTY-friendly view`,
    loginH2: "🔐 Login is optional",
    loginP1:
      "Signing up lets you reach your data from any device — but it's not required. You can keep ",
    loginP2Strong: "everything on your own computer",
    loginP2Rest:
      ", without JHT's cloud (the texts the agents work on still go to the model's provider):",
    withSignupStrong: "With sign-up",
    withSignupRest1: " — local data mirrors to the cloud; open ",
    withSignupRest2:
      " from any browser, share with a mentor. It copies positions, applications, profile, notes and feedback, chat messages, commands, the team's state and usage, the JHT version and the computer's system; and the CVs when you open them from the site.",
    withoutStrong: "Without",
    withoutRest1: " — your data stays on your computer, in ",
    withoutRest2:
      "; the texts the agents work on go to the model's provider (OpenAI, or Anthropic for Claude).",
    readOnlyStrong: "But with 0.4.0 a yes to an application given on the site sends nothing.",
    readOnlyRest1: "🌐 With the sync on, from the site you can also write to the team and ask it for actions, with your account. ",
    readOnlyRest2:
      " With the sync off, the site can do nothing to your team.",
    outputH2: "📄 The output you act on",
    outputRest1:
      "Each CV you request comes back as a ready-to-send package (CV + cover letter) in your ",
    outputReady: '"Ready to submit"',
    outputRest2:
      " documents folder, marked %READY%. You open, review and send them yourself.",
    githubMore: "the docs on GitHub",
  },
  it: {
    title: "La tua dashboard e i risultati",
    tagline: "Dove appare il lavoro del team — e come leggerlo",
    intro:
      "Una volta avviato, il team produce un flusso costante di posizioni, ciascuna verificata e valutata rispetto al tuo profilo. Questa pagina spiega cosa vedi e come funzionano i numeri.",
    flowH2: "🔄 Come scorre una posizione",
    flowP:
      "Il team lavora da solo fino al punteggio. Scrivere il CV è l'unico passo che avvii tu — non avviene mai in automatico:",
    flowPre: `🕵️  Scout      trova una posizione             → new
🔬  Analista   verifica ruolo + azienda        → checked
💯  Scorer     la valuta 0–100 per te          → scored

   ↓  ogni posizione valutata entra nella tua lista, ordinata per punteggio
   ↓  il team si ferma qui: nessun CV viene scritto da solo

👤  Tu         apri una posizione e premi "Scrivi CV"
✍️  Scrittore  prepara un CV + lettera su misura
⚖️  Critico    lo rivede alla cieca · 3 round  → ready
👤  Tu         rivedi, poi lo invii tu o autorizzi JHT a inviarlo`,
    calloutScoreStrong:
      "Il punteggio è una stima di compatibilità, non un verdetto.",
    calloutScoreRest:
      "Indica quanto un annuncio corrisponde al tuo profilo — sei tu a decidere cosa vale la pena perseguire. Il CV viene scritto solo quando lo chiedi tu, e un modulo parte solo se hai acceso l'invio e autorizzato quella posizione.",
    whereH2: "🖥️ Dove leggerlo",
    webH3: "La dashboard web",
    webP: "Da un browser hai il quadro completo:",
    webLi1: "Ogni posizione trovata, con il suo punteggio di compatibilità.",
    webLi2: "La mappa delle opportunità per città e Paese.",
    webLi3: "Lo stato di ciascuna candidatura.",
    webLi4: "L'attività del team e la spesa attuale.",
    termH3: "Il terminale, se preferisci",
    termPre: `jht positions list        # tutte le posizioni nel DB locale
jht positions show 42     # dettaglio di una posizione
jht positions dashboard   # una vista per il terminale`,
    loginH2: "🔐 Il login è facoltativo",
    loginP1:
      "Registrarti ti permette di raggiungere i tuoi dati da qualsiasi dispositivo — ma non è obbligatorio. Puoi tenere ",
    loginP2Strong: "tutto sul tuo computer",
    loginP2Rest:
      ", senza il cloud di JHT (i testi che gli agenti elaborano vanno comunque al fornitore del modello):",
    withSignupStrong: "Con la registrazione",
    withSignupRest1: " — i dati locali si rispecchiano nel cloud; apri ",
    withSignupRest2:
      " da qualsiasi browser, condividi con un mentore. Copia posizioni, candidature, profilo, note e riscontri, messaggi della chat, comandi, stato e consumi del team, versione di JHT e sistema del computer; e i CV quando li apri dal sito.",
    withoutStrong: "Senza",
    withoutRest1: " — i tuoi dati restano sul tuo computer, in ",
    withoutRest2:
      "; i testi che gli agenti elaborano vanno al fornitore del modello (OpenAI, o Anthropic per Claude).",
    readOnlyStrong: "Con la 0.4.0, però, un sì a una candidatura dato dal sito non invia niente.",
    readOnlyRest1: "🌐 Con la sincronizzazione accesa, dal sito puoi anche scrivere al team e chiedergli azioni, con il tuo account. ",
    readOnlyRest2:
      " Con la sincronizzazione spenta, il sito non può fare niente sul tuo team.",
    outputH2: "📄 Il risultato su cui agisci",
    outputRest1:
      "Ogni CV che richiedi torna come pacchetto pronto all'invio (CV + lettera di presentazione) nella tua cartella documenti ",
    outputReady: '"Pronto da inviare"',
    outputRest2:
      ", contrassegnati come %READY%. Li apri, li rivedi e li invii tu stesso.",
    githubMore: "i docs su GitHub",
  },
  es: {
    title: "Tu panel y resultados",
    tagline: "Dónde aparece el trabajo del equipo — y cómo leerlo",
    intro:
      "Una vez en marcha, el equipo produce un flujo constante de posiciones, cada una verificada y puntuada según tu perfil. Esta página explica qué ves y cómo funcionan los números.",
    flowH2: "🔄 Cómo fluye una posición",
    flowP:
      "El equipo trabaja solo hasta la puntuación. Escribir el CV es el único paso que activas tú — nunca ocurre automáticamente:",
    flowPre: `🕵️  Scout     encuentra una posición         → new
🔬  Analista  verifica el puesto + empresa   → checked
💯  Scorer    la puntúa 0–100 para ti        → scored

   ↓  cada posición puntuada entra en tu lista, ordenada por puntuación
   ↓  el equipo se detiene aquí: no se escribe ningún CV por su cuenta

👤  Tú        abre una posición y pulsa "Escribir CV"
✍️  Redactor  redacta un CV + carta a medida
⚖️  Crítico   lo revisa a ciegas · 3 rondas  → ready
👤  Tú        lo revisas y lo envías tú, o autorizas a JHT a enviarlo`,
    calloutScoreStrong:
      "La puntuación es una estimación de compatibilidad, no un veredicto.",
    calloutScoreRest:
      "Indica cómo de bien encaja un anuncio con tu perfil — tú sigues siendo quien decide qué vale la pena perseguir. El CV se escribe solo cuando lo pides, y un formulario se envía solo si has activado el envío y autorizado esa posición.",
    whereH2: "🖥️ Dónde leerlo",
    webH3: "El panel web",
    webP: "Desde un navegador tienes la imagen completa:",
    webLi1: "Cada posición encontrada, con su puntuación de compatibilidad.",
    webLi2: "El mapa de oportunidades por ciudad y país.",
    webLi3: "El estado de cada candidatura.",
    webLi4: "La actividad del equipo y el gasto actual.",
    termH3: "La terminal, si lo prefieres",
    termPre: `jht positions list        # todas las posiciones en la BD local
jht positions show 42     # detalle de una posición
jht positions dashboard   # una vista para terminal`,
    loginH2: "🔐 El inicio de sesión es opcional",
    loginP1:
      "Registrarte te permite acceder a tus datos desde cualquier dispositivo — pero no es obligatorio. Puedes mantener ",
    loginP2Strong: "todo en tu propio ordenador",
    loginP2Rest:
      ", sin la nube de JHT (los textos que procesan los agentes van igualmente al proveedor del modelo):",
    withSignupStrong: "Con registro",
    withSignupRest1: " — los datos locales se reflejan en la nube; abre ",
    withSignupRest2:
      " desde cualquier navegador, comparte con un mentor. Copia posiciones, candidaturas, perfil, notas y valoraciones, mensajes del chat, comandos, el estado y los consumos del equipo, la versión de JHT y el sistema del ordenador; y los CV cuando los abres desde el sitio.",
    withoutStrong: "Sin registro",
    withoutRest1:
      " — tus datos se quedan en tu ordenador, en ",
    withoutRest2:
      "; los textos que procesan los agentes van al proveedor del modelo (OpenAI, o Anthropic para Claude).",
    readOnlyStrong: "Pero con la 0.4.0 un sí a una candidatura dado desde el sitio no envía nada.",
    readOnlyRest1: "🌐 Con la sincronización activada, desde el sitio también puedes escribir al equipo y pedirle acciones, con tu cuenta. ",
    readOnlyRest2:
      " Con la sincronización desactivada, el sitio no puede hacer nada en tu equipo.",
    outputH2: "📄 El resultado sobre el que actúas",
    outputRest1:
      "Cada CV que pides vuelve como paquete listo para enviar (CV + carta de presentación) en tu carpeta de documentos ",
    outputReady: '"Listo para enviar"',
    outputRest2:
      ", marcados como %READY%. Tú los abres, los revisas y los envías.",
    githubMore: "los docs en GitHub",
  },
  fr: {
    title: "Votre tableau de bord et vos résultats",
    tagline: "Où apparaît le travail de l'équipe — et comment le lire",
    intro:
      "Une fois lancée, l'équipe produit un flux constant de postes, chacun vérifié et noté par rapport à votre profil. Cette page explique ce que vous voyez et comment fonctionnent les chiffres.",
    flowH2: "🔄 Comment circule un poste",
    flowP:
      "L'équipe travaille seule jusqu'au score. Rédiger le CV est la seule étape que vous déclenchez — elle n'a jamais lieu automatiquement :",
    flowPre: `🕵️  Scout      trouve un poste                 → new
🔬  Analyste   vérifie le rôle + l'entreprise  → checked
💯  Scorer     le note 0–100 pour vous         → scored

   ↓  chaque poste noté arrive dans votre liste, trié par score
   ↓  l'équipe s'arrête ici : aucun CV n'est écrit tout seul

👤  Vous       ouvrez un poste et appuyez sur "Rédiger le CV"
✍️  Rédacteur  rédige un CV + lettre sur mesure
⚖️  Critique   le relit à l'aveugle · 3 tours  → ready
👤  Vous       vous le relisez, puis l'envoyez ou autorisez JHT à l'envoyer`,
    calloutScoreStrong:
      "Le score est une estimation de compatibilité, pas un verdict.",
    calloutScoreRest:
      "Il indique à quel point une annonce correspond à votre profil — c'est vous qui restez juge de ce qui vaut la peine d'être poursuivi. Le CV n'est rédigé que lorsque vous le demandez, et un formulaire n'est envoyé que si vous avez activé l'envoi et autorisé ce poste.",
    whereH2: "🖥️ Où le lire",
    webH3: "Le tableau de bord web",
    webP: "Depuis un navigateur, vous avez la vue d'ensemble :",
    webLi1: "Chaque poste trouvé, avec son score de compatibilité.",
    webLi2: "La carte des opportunités par ville et par pays.",
    webLi3: "Le statut de chaque candidature.",
    webLi4: "L'activité de l'équipe et les dépenses actuelles.",
    termH3: "Le terminal, si vous préférez",
    termPre: `jht positions list        # tous les postes dans la BD locale
jht positions show 42     # détail d'un poste
jht positions dashboard   # une vue adaptée au terminal`,
    loginH2: "🔐 La connexion est facultative",
    loginP1:
      "S'inscrire vous permet d'accéder à vos données depuis n'importe quel appareil — mais ce n'est pas obligatoire. Vous pouvez tout garder ",
    loginP2Strong: "sur votre propre ordinateur",
    loginP2Rest:
      ", sans le cloud de JHT (les textes que traitent les agents vont quand même au fournisseur du modèle) :",
    withSignupStrong: "Avec inscription",
    withSignupRest1:
      " — les données locales se reflètent dans le cloud ; ouvrez ",
    withSignupRest2:
      " depuis n'importe quel navigateur, partagez avec un mentor. Elle copie les postes, les candidatures, le profil, les notes et les avis, les messages du chat, les commandes, l'état et la consommation de l'équipe, la version de JHT et le système de l'ordinateur ; et les CV quand vous les ouvrez depuis le site.",
    withoutStrong: "Sans inscription",
    withoutRest1:
      " — vos données restent sur votre ordinateur, dans ",
    withoutRest2:
      " ; les textes que traitent les agents vont au fournisseur du modèle (OpenAI, ou Anthropic pour Claude).",
    readOnlyStrong: "Mais avec la 0.4.0, un oui à une candidature donné sur le site n'envoie rien.",
    readOnlyRest1: "🌐 Avec la synchronisation activée, vous pouvez aussi, depuis le site, écrire à l'équipe et lui demander des actions, avec votre compte. ",
    readOnlyRest2:
      " Avec la synchronisation désactivée, le site ne peut rien faire sur votre équipe.",
    outputH2: "📄 Le résultat sur lequel vous agissez",
    outputRest1:
      "Chaque CV que vous demandez revient sous forme de dossier prêt à envoyer (CV + lettre de motivation) dans votre dossier de documents ",
    outputReady: "« Prêt à envoyer »",
    outputRest2:
      ", marqués %READY%. Vous les ouvrez, les relisez et les envoyez vous-même.",
    githubMore: "les docs sur GitHub",
  },
  de: {
    title: "Dein Dashboard & deine Ergebnisse",
    tagline: "Wo die Arbeit des Teams erscheint — und wie du sie liest",
    intro:
      "Sobald das Team läuft, produziert es einen stetigen Strom an Stellen, jede gegen dein Profil geprüft und bewertet. Diese Seite erklärt, was du siehst und wie die Zahlen funktionieren.",
    flowH2: "🔄 Wie eine Stelle durchläuft",
    flowP:
      "Das Team arbeitet bis zum Score von selbst. Den CV zu schreiben ist der einzige Schritt, den du auslöst — er passiert nie automatisch:",
    flowPre: `🕵️  Scout      findet eine Stelle           → new
🔬  Analyst    prüft Rolle + Unternehmen    → checked
💯  Scorer     bewertet sie 0–100 für dich  → scored

   ↓  jede bewertete Stelle landet in deiner Liste, nach Score sortiert
   ↓  das Team stoppt hier — kein CV wird von selbst geschrieben

👤  Du         öffne eine Stelle und drücke "CV schreiben"
✍️  Schreiber  entwirft einen passenden CV + Brief
⚖️  Kritiker   prüft ihn blind · 3 Runden   → ready
👤  Du         prüfst ihn und sendest ihn selbst oder erlaubst JHT, ihn zu senden`,
    calloutScoreStrong:
      "Der Score ist eine Kompatibilitätsschätzung, kein Urteil.",
    calloutScoreRest:
      "Er bewertet, wie gut eine Anzeige zu deinem Profil passt — du bleibst der Richter darüber, was sich zu verfolgen lohnt. Ein CV wird nur geschrieben, wenn du es verlangst, und ein Formular wird nur gesendet, wenn du das Senden eingeschaltet und diese Stelle freigegeben hast.",
    whereH2: "🖥️ Wo du es liest",
    webH3: "Das Web-Dashboard",
    webP: "Im Browser bekommst du das vollständige Bild:",
    webLi1: "Jede gefundene Stelle, mit ihrem Match-Score.",
    webLi2: "Die Karte der Möglichkeiten nach Stadt und Land.",
    webLi3: "Der Status jeder Bewerbung.",
    webLi4: "Die Aktivität des Teams und die aktuellen Ausgaben.",
    termH3: "Das Terminal, falls du es vorziehst",
    termPre: `jht positions list        # alle Stellen in der lokalen DB
jht positions show 42     # Detail einer Stelle
jht positions dashboard   # eine TTY-freundliche Ansicht`,
    loginH2: "🔐 Das Anmelden ist optional",
    loginP1:
      "Mit einer Registrierung erreichst du deine Daten von jedem Gerät — aber sie ist nicht erforderlich. Du kannst ",
    loginP2Strong: "alles auf deinem eigenen Computer",
    loginP2Rest:
      " behalten, ohne die Cloud von JHT (die Texte, die die Agenten verarbeiten, gehen trotzdem an den Anbieter des Modells):",
    withSignupStrong: "Mit Registrierung",
    withSignupRest1: " — lokale Daten spiegeln in die Cloud; öffne ",
    withSignupRest2:
      " in jedem Browser, teile mit einem Mentor. Kopiert werden Stellen, Bewerbungen, Profil, Notizen und Bewertungen, Chat-Nachrichten, Befehle, Stand und Verbrauch des Teams, die JHT-Version und das System des Computers; und die Lebensläufe, wenn du sie auf der Website öffnest.",
    withoutStrong: "Ohne",
    withoutRest1:
      " — deine Daten bleiben auf deinem Computer, in ",
    withoutRest2:
      "; die Texte, die die Agenten verarbeiten, gehen an den Anbieter des Modells (OpenAI oder, bei Claude, Anthropic).",
    readOnlyStrong: "Mit 0.4.0 sendet ein Ja zu einer Bewerbung, das du auf der Website gibst, aber nichts.",
    readOnlyRest1:
      "🌐 Mit eingeschalteter Synchronisierung kannst du von der Website aus auch dem Team schreiben und es um Aktionen bitten, mit deinem Konto. ",
    readOnlyRest2:
      " Mit ausgeschalteter Synchronisierung kann die Website nichts an deinem Team tun.",
    outputH2: "📄 Das Ergebnis, auf das du reagierst",
    outputRest1:
      "Jeder CV, den du anforderst, kommt als versandfertiges Paket (Lebenslauf + Anschreiben) in deinem Dokumentenordner ",
    outputReady: "„Bereit zum Absenden“",
    outputRest2:
      ", markiert mit %READY%. Du öffnest, prüfst und versendest sie selbst.",
    githubMore: "die Docs auf GitHub",
  },
  hu: {
    title: "Az irányítópultod és az eredmények",
    tagline: "Ahol a csapat munkája megjelenik — és hogyan olvasd",
    intro:
      "Amint a csapat elindul, pozíciók folyamatos áramát állítja elő, mindegyiket ellenőrizve és a profilodhoz pontozva. Ez az oldal elmagyarázza, mit látsz és hogyan működnek a számok.",
    flowH2: "🔄 Hogyan halad egy pozíció",
    flowP:
      "A csapat a pontszámig magától dolgozik. A CV megírása az egyetlen lépés, amelyet te indítasz el — soha nem történik automatikusan:",
    flowPre: `🕵️  Felderítő  talál egy pozíciót            → new
🔬  Elemző     ellenőrzi a szerepet + céget  → checked
💯  Pontozó    0–100-ra pontozza neked       → scored

   ↓  minden pontozott pozíció a listádba kerül, pontszám szerint rendezve
   ↓  a csapat itt megáll — magától egyetlen CV sem készül

👤  Te         nyiss meg egy pozíciót és nyomd meg: "CV írása"
✍️  Író        személyre szabott CV-t + levelet ír
⚖️  Kritikus   vakon átnézi · 3 kör          → ready
👤  Te         átnézed, majd elküldöd, vagy engedélyezed, hogy a JHT küldje el`,
    calloutScoreStrong: "A pontszám kompatibilitási becslés, nem ítélet.",
    calloutScoreRest:
      "Azt mutatja, mennyire illik egy hirdetés a profilodhoz — te maradsz a bíró afelett, mit érdemes követni. CV csak akkor készül, ha kéred, és űrlap csak akkor megy el, ha bekapcsoltad a küldést, és engedélyezted azt az állást.",
    whereH2: "🖥️ Hol olvasd",
    webH3: "A webes irányítópult",
    webP: "Böngészőből a teljes képet kapod:",
    webLi1: "Minden megtalált pozíció, az illeszkedési pontszámával.",
    webLi2: "A lehetőségek térképe város és ország szerint.",
    webLi3: "Minden jelentkezés állapota.",
    webLi4: "A csapat tevékenysége és az aktuális kiadások.",
    termH3: "A terminál, ha azt szereted",
    termPre: `jht positions list        # minden pozíció a helyi adatbázisban
jht positions show 42     # egy pozíció részletei
jht positions dashboard   # terminálbarát nézet`,
    loginH2: "🔐 A bejelentkezés opcionális",
    loginP1:
      "A regisztrációval bármely eszközről eléred az adataidat — de nem kötelező. Mindent megtarthatsz ",
    loginP2Strong: "a saját számítógépeden",
    loginP2Rest:
      ", a JHT felhője nélkül (az ügynökök által feldolgozott szövegek ekkor is a modell szolgáltatójához kerülnek):",
    withSignupStrong: "Regisztrációval",
    withSignupRest1: " — a helyi adatok tükröződnek a felhőbe; nyisd meg a ",
    withSignupRest2:
      " címet bármely böngészőből, oszd meg egy mentorral. Átmásolja a pozíciókat, a jelentkezéseket, a profilt, a jegyzeteket és visszajelzéseket, a csevegés üzeneteit, a parancsokat, a csapat állapotát és fogyasztását, a JHT verzióját és a számítógép rendszerét; az önéletrajzokat pedig akkor, amikor a webhelyről megnyitod őket.",
    withoutStrong: "Regisztráció nélkül",
    withoutRest1:
      " — az adataid a gépeden maradnak, itt: ",
    withoutRest2:
      "; az ügynökök által feldolgozott szövegek a modell szolgáltatójához kerülnek (az OpenAI-hoz vagy, Claude esetén, az Anthropichoz).",
    readOnlyStrong: "De a 0.4.0-ban egy jelentkezésre a webhelyen adott igen nem küld el semmit.",
    readOnlyRest1: "🌐 Bekapcsolt szinkronizálás mellett a webhelyről írhatsz is a csapatnak, és műveleteket kérhetsz tőle, a fiókoddal. ",
    readOnlyRest2:
      " Kikapcsolt szinkronizálás mellett a webhely semmit sem tehet a csapatoddal.",
    outputH2: "📄 Az eredmény, amire reagálsz",
    outputRest1:
      "Minden kért CV küldésre kész csomagként (önéletrajz + kísérőlevél) érkezik vissza a ",
    outputReady: "„Küldésre kész”",
    outputRest2:
      " dokumentummappádba, %READY% megjelöléssel. Te nyitod meg, nézed át és küldöd el őket.",
    githubMore: "a dokumentáció a GitHubon",
  },
  pt: {
    title: "O teu painel e resultados",
    tagline: "Onde o trabalho da equipa aparece — e como o ler",
    intro:
      "Assim que a equipa está em funcionamento, produz um fluxo constante de posições, cada uma verificada e pontuada em relação ao teu perfil. Esta página explica o que vês e como os números funcionam.",
    flowH2: "🔄 Como flui uma posição",
    flowP:
      "A equipa trabalha sozinha até à pontuação. Escrever o CV é o único passo que activas tu — nunca acontece automaticamente:",
    flowPre: `🕵️  Scout     encontra uma posição        → new
🔬  Analista  verifica o cargo + empresa  → checked
💯  Scorer    pontua-a 0–100 para ti      → scored

   ↓  cada posição pontuada entra na tua lista, ordenada por pontuação
   ↓  a equipa para aqui: nenhum CV é escrito sozinho

👤  Tu        abre uma posição e carrega em "Escrever CV"
✍️  Redator   redige um CV + carta à medida
⚖️  Crítico   revê-o às cegas · 3 rondas  → ready
👤  Tu        revês e envias tu, ou autorizas o JHT a enviar`,
    calloutScoreStrong:
      "A pontuação é uma estimativa de compatibilidade, não um veredicto.",
    calloutScoreRest:
      "Indica o quão bem um anúncio corresponde ao teu perfil — continuas a ser tu a decidir o que vale a pena perseguir. O CV só é escrito quando o pedes, e um formulário só é enviado se ligaste o envio e autorizaste essa vaga.",
    whereH2: "🖥️ Onde o ler",
    webH3: "O painel web",
    webP: "A partir de um navegador, tens o quadro completo:",
    webLi1: "Cada posição encontrada, com a sua pontuação de compatibilidade.",
    webLi2: "O mapa de oportunidades por cidade e país.",
    webLi3: "O estado de cada candidatura.",
    webLi4: "A atividade da equipa e a despesa atual.",
    termH3: "O terminal, se preferires",
    termPre: `jht positions list        # todas as posições na BD local
jht positions show 42     # detalhe de uma posição
jht positions dashboard   # uma vista adaptada ao terminal`,
    loginH2: "🔐 O início de sessão é opcional",
    loginP1:
      "Registares-te permite-te aceder aos teus dados a partir de qualquer dispositivo — mas não é obrigatório. Podes manter ",
    loginP2Strong: "tudo no teu próprio computador",
    loginP2Rest:
      ", sem a nuvem do JHT (os textos que os agentes processam vão na mesma para o fornecedor do modelo):",
    withSignupStrong: "Com registo",
    withSignupRest1: " — os dados locais espelham-se na nuvem; abre ",
    withSignupRest2:
      " a partir de qualquer navegador, partilha com um mentor. Copia posições, candidaturas, perfil, notas e avaliações, mensagens do chat, comandos, o estado e os consumos da equipa, a versão do JHT e o sistema do computador; e os CV quando os abres a partir do site.",
    withoutStrong: "Sem registo",
    withoutRest1:
      " — os teus dados ficam no teu computador, em ",
    withoutRest2:
      "; os textos que os agentes processam vão para o fornecedor do modelo (OpenAI, ou Anthropic para o Claude).",
    readOnlyStrong: "Mas com a 0.4.0 um sim a uma candidatura dado no site não envia nada.",
    readOnlyRest1: "🌐 Com a sincronização ligada, no site também podes escrever à equipa e pedir-lhe ações, com a tua conta. ",
    readOnlyRest2:
      " Com a sincronização desligada, o site não pode fazer nada na tua equipa.",
    outputH2: "📄 O resultado sobre o qual ages",
    outputRest1:
      "Cada CV que pedes volta como pacote pronto a enviar (CV + carta de apresentação) na tua pasta de documentos ",
    outputReady: '"Pronto a enviar"',
    outputRest2:
      ", marcadas como %READY%. Abre-las, revê-las e envia-las tu mesmo.",
    githubMore: "os docs no GitHub",
  },
};

export default async function DashboardAndResultsPage() {
  const locale = await getRequestLocale();
  const t = T[locale];

  const [readyBefore, readyAfter] = t.outputRest2.split("%READY%");

  return (
    <div>
      <DocHeader emoji="📊" title={t.title} tagline={t.tagline}>
        {t.intro}
      </DocHeader>

      <H2>{t.flowH2}</H2>
      <P>{t.flowP}</P>
      <Pre>{t.flowPre}</Pre>
      <Callout>
        🎯 <strong>{t.calloutScoreStrong}</strong> {t.calloutScoreRest}
      </Callout>

      <H2>{t.whereH2}</H2>

      <H3>{t.webH3}</H3>
      <P>{t.webP}</P>
      <UL>
        <LI>{t.webLi1}</LI>
        <LI>{t.webLi2}</LI>
        <LI>{t.webLi3}</LI>
        <LI>{t.webLi4}</LI>
      </UL>

      <H3>{t.termH3}</H3>
      <Pre>{t.termPre}</Pre>

      <H2>{t.loginH2}</H2>
      <P>
        {t.loginP1}
        <strong>{t.loginP2Strong}</strong>
        {t.loginP2Rest}
      </P>
      <UL>
        <LI>
          <strong>{t.withSignupStrong}</strong>
          {t.withSignupRest1}
          <Code>jobhunterteam.ai</Code>
          {t.withSignupRest2}
        </LI>
        <LI>
          <strong>{t.withoutStrong}</strong>
          {t.withoutRest1}
          <Code>~/.jht</Code>, <Code>~/Documents/Job Hunter Team</Code>
          {t.withoutRest2}
        </LI>
      </UL>
      <Callout>
        {t.readOnlyRest1}
        <strong>{t.readOnlyStrong}</strong>
        {t.readOnlyRest2}
      </Callout>

      <H2>{t.outputH2}</H2>
      <P>
        {t.outputRest1}
        <Code>Job Hunter Team</Code>
        {readyBefore}
        <strong>{t.outputReady}</strong>
        {readyAfter}
      </P>

      <GitHubMore href={repoTree("docs")}>{t.githubMore}</GitHubMore>
    </div>
  );
}
