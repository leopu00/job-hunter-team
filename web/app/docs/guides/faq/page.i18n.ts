// Dizionario di `page.tsx`.
//
// Le chiavi sono LOCALI a questa guida: lo stesso nome può valere tutt'altro
// altrove, quindi non vanno accorpate in un dizionario comune. Il tipo su
// `T` fa pretendere al compilatore ogni lingua dichiarata: una voce a cui
// ne manca una non compila, invece di mostrare l'inglese all'utente
// sbagliato.
import type { Locale } from "@/i18n/config";

export type FaqCopy = {
  title: string;
  tagline: string;
  intro: string;
  q1: string;
  a1: string;
  q2: string;
  a2: string;
  q3: string;
  a3: string;
  q4: string;
  a4: string;
  q5: string;
  a5: string;
  q6: string;
  a6: string;
  q7: string;
  a7: string;
  q8: string;
  a8: string;
  q9: string;
  a9: string;
  q10: string;
  a10: string;
  stillStrong: string;
  stillRest: string;
  githubMore: string;
};

export const T: Record<Locale, FaqCopy> = {
  en: {
    title: "FAQ",
    tagline: "Quick answers before you start",
    intro:
      "The most common questions people ask before installing Job Hunter Team — costs, your data, providers, and what the team does (and doesn't do).",
    q1: "How much does Job Hunter Team cost?",
    a1: "The platform itself is free and open source (MIT). You only pay the AI provider — in 0.4.0, an API key from OpenAI or Claude (Anthropic), paid per call, or a ChatGPT subscription; GLM and Kimi are paused, and the Codex CLI is not in this version. The team never charges you anything.",
    q2: "Subscription or API key?",
    a2: "In 0.4.0, an API key from OpenAI or Claude (Anthropic), paid per call, or a ChatGPT subscription, used within its plan. With a key, set a daily ceiling and the team pauses when it reaches it. Without one, nothing stops the spending. JHT counts that ceiling itself, so it is not a hard limit: the safe one is the limit you set with the provider.",
    q3: "Do I need to know how to code?",
    a3: "No. You paste one command into the terminal and a wizard handles the rest — no coding involved. The desktop app is not in 0.4.0.",
    q4: "Where does my data go?",
    a4: "Your positions, CVs and profile are files on your own machine (or your own VPS, under your own account). What the agents work on goes to the AI provider you chose, your profile and CV included. Cloud sync is optional — it only exists so you can reach your data from another device.",
    q5: "Does the team apply to jobs for me?",
    a5: "Not in bulk. Sending is off until you turn it on; then JHT submits a form on a website only for a position you authorised, one at a time. On LinkedIn and by email you send it yourself.",
    q6: "Which provider should I choose?",
    a6: "In 0.4.0 there are two: OpenAI (API key or ChatGPT subscription) and Claude (Anthropic, API key), on the Pi harness; jht setup asks which one. GLM and Kimi are paused, and the Codex CLI is not in this version. See the Pricing page for details.",
    q7: "What kind of jobs does it look for?",
    a7: "Job boards, career pages, LinkedIn, recruiter channels. Every position gets a 0–100 score for how close it is to your profile, your skills and the goals you set.",
    q8: "Where does the team need to run?",
    a8: "On a computer that stays on: your own, a dedicated one, or a small cloud server (a VPS, ~€6–10/mo). It needs to stay awake to keep working while you do other things.",
    q9: "Do I need a credit card to try it?",
    a9: "Not for us — the platform is free. You only need the AI provider: an API key, or a ChatGPT subscription.",
    q10: "Is it ready? Is it stable?",
    a10: "It's in beta: the team works end to end, but the installation still has some rough edges. If you'd like to help shape it, see “Becoming a beta tester”.",
    stillStrong: "Still have a question?",
    stillRest: " Ask the community on ",
    githubMore: "the docs on GitHub",
  },
  it: {
    title: "Domande frequenti",
    tagline: "Risposte veloci prima di iniziare",
    intro:
      "Le domande più comuni prima di installare Job Hunter Team — costi, i tuoi dati, i provider e cosa fa (e non fa) il team.",
    q1: "Quanto costa Job Hunter Team?",
    a1: "La piattaforma è gratuita e open source (MIT). Paghi solo il provider AI — nella 0.4.0, una chiave API di OpenAI o Claude (Anthropic), a consumo, o un abbonamento ChatGPT; GLM e Kimi sono in pausa, e la CLI Codex non è in questa versione. Il team non ti fattura mai nulla.",
    q2: "Abbonamento o chiave API?",
    a2: "Nella 0.4.0, una chiave API di OpenAI o Claude (Anthropic), a consumo, o un abbonamento ChatGPT, usato dentro il suo piano. Con una chiave, imposti un tetto giornaliero e la squadra si ferma quando lo raggiunge. Senza, niente ferma la spesa. Quel tetto lo conta JHT e non è un limite sicuro: quello sicuro è il limite che imposti presso il provider.",
    q3: "Devo saper programmare?",
    a3: "No. Incolli un comando nel terminale e un wizard fa il resto — niente codice. L'app desktop non è nella 0.4.0.",
    q4: "Dove finiscono i miei dati?",
    a4: "Posizioni, CV e profilo sono file sul tuo computer (o sul tuo VPS, sotto il tuo account). Ciò su cui lavorano gli agenti va al provider AI che hai scelto, profilo e CV compresi. La sincronizzazione cloud è opzionale — serve solo a raggiungere i tuoi dati da un altro dispositivo.",
    q5: "Il team fa domanda al posto mio?",
    a5: "Non in massa. L'invio è spento finché non lo accendi tu; poi JHT invia un modulo su un sito solo per una posizione che hai autorizzato, una alla volta. Su LinkedIn e via email la candidatura la mandi tu.",
    q6: "Quale provider scelgo?",
    a6: "Nella 0.4.0 ce ne sono due: OpenAI (chiave API o abbonamento ChatGPT) e Claude (Anthropic, chiave API), sull'harness Pi; jht setup chiede quale. GLM e Kimi sono in pausa, e la CLI Codex non è in questa versione. Trovi i dettagli nella pagina Prezzi.",
    q7: "Che tipo di offerte cerca?",
    a7: "Job board, pagine carriere, LinkedIn, canali dei recruiter. Ogni posizione riceve un punteggio 0–100 su quanto è vicina al tuo profilo, alle tue competenze e agli obiettivi che imposti.",
    q8: "Dove deve girare il team?",
    a8: "Su un computer sempre acceso: il tuo, uno dedicato, o un piccolo server cloud (un VPS, ~€6–10/mese). Deve restare acceso per continuare a lavorare mentre tu fai altro.",
    q9: "Serve una carta di credito per provarlo?",
    a9: "Non a noi — la piattaforma è gratuita. Ti serve solo il provider AI: una chiave API o un abbonamento ChatGPT.",
    q10: "È pronto? È stabile?",
    a10: "È in beta: il team funziona dall'inizio alla fine, ma l'installazione ha ancora qualche spigolo. Se vuoi contribuire a migliorarlo, vedi «Diventare beta tester».",
    stillStrong: "Hai ancora una domanda?",
    stillRest: " Chiedi alla community su ",
    githubMore: "i docs su GitHub",
  },
  es: {
    title: "Preguntas frecuentes",
    tagline: "Respuestas rápidas antes de empezar",
    intro:
      "Las preguntas más comunes antes de instalar Job Hunter Team — costes, tus datos, los proveedores y qué hace (y qué no hace) el equipo.",
    q1: "¿Cuánto cuesta Job Hunter Team?",
    a1: "La plataforma en sí es gratuita y de código abierto (MIT). Solo pagas el proveedor de IA — en la 0.4.0, una clave de API de OpenAI o Claude (Anthropic), de pago por uso, o una suscripción a ChatGPT; GLM y Kimi están en pausa, y la CLI de Codex no está en esta versión. El equipo nunca te cobra nada.",
    q2: "¿Suscripción o clave de API?",
    a2: "En la 0.4.0, una clave de API de OpenAI o Claude (Anthropic), de pago por uso, o una suscripción a ChatGPT, usada dentro de su plan. Con una clave, pones un tope diario y el equipo se pausa al alcanzarlo. Sin él, nada detiene el gasto. Ese tope lo cuenta JHT y no es un límite seguro: el seguro es el límite que fijas en el proveedor.",
    q3: "¿Necesito saber programar?",
    a3: "No. Pegas un comando en la terminal y un asistente se encarga del resto — sin programar nada. La app de escritorio no está en la 0.4.0.",
    q4: "¿A dónde van mis datos?",
    a4: "Tus posiciones, CV y perfil son archivos en tu propia máquina (o en tu propio VPS, bajo tu propia cuenta). Lo que procesan los agentes va al proveedor de IA que has elegido, incluidos tu perfil y tu CV. La sincronización en la nube es opcional — solo existe para que puedas acceder a tus datos desde otro dispositivo.",
    q5: "¿El equipo se postula a las ofertas por mí?",
    a5: "No en masa. El envío está apagado hasta que tú lo activas; después JHT envía un formulario en un sitio web solo para una posición que has autorizado, una cada vez. En LinkedIn y por correo la envías tú.",
    q6: "¿Qué proveedor debería elegir?",
    a6: "En la 0.4.0 hay dos: OpenAI (clave de API o suscripción a ChatGPT) y Claude (Anthropic, clave de API), sobre el harness Pi; jht setup pregunta cuál. GLM y Kimi están en pausa, y la CLI de Codex no está en esta versión. Los detalles están en la página de Precios.",
    q7: "¿Qué tipo de ofertas busca?",
    a7: "Portales de empleo, páginas de carreras, LinkedIn, canales de reclutadores. Cada posición recibe una puntuación de 0–100 según lo cerca que está de tu perfil, tus competencias y los objetivos que definas.",
    q8: "¿Dónde tiene que ejecutarse el equipo?",
    a8: "En un ordenador que se mantenga encendido: el tuyo, uno dedicado, o un pequeño servidor en la nube (un VPS, ~€6–10/mes). Necesita permanecer activo para seguir trabajando mientras tú haces otras cosas.",
    q9: "¿Necesito una tarjeta de crédito para probarlo?",
    a9: "Para nosotros no — la plataforma es gratuita. Solo necesitas el proveedor de IA: una clave de API o una suscripción a ChatGPT.",
    q10: "¿Está listo? ¿Es estable?",
    a10: "Está en beta: el equipo funciona de principio a fin, pero la instalación todavía tiene algunas asperezas. Si quieres ayudar a darle forma, consulta «Convertirse en beta tester».",
    stillStrong: "¿Todavía tienes una pregunta?",
    stillRest: " Pregunta a la comunidad en ",
    githubMore: "los docs en GitHub",
  },
  fr: {
    title: "Foire aux questions",
    tagline: "Des réponses rapides avant de commencer",
    intro:
      "Les questions les plus courantes avant d’installer Job Hunter Team — les coûts, vos données, les fournisseurs et ce que l’équipe fait (et ne fait pas).",
    q1: "Combien coûte Job Hunter Team ?",
    a1: "La plateforme elle-même est gratuite et open source (MIT). Vous payez uniquement le fournisseur d’IA — dans la 0.4.0, une clé d’API d’OpenAI ou de Claude (Anthropic), payée à l’usage, ou un abonnement ChatGPT ; GLM et Kimi sont en pause, et la CLI Codex n'est pas dans cette version. L’équipe ne vous facture jamais rien.",
    q2: "Abonnement ou clé d’API ?",
    a2: "Dans la 0.4.0, une clé d’API d’OpenAI ou de Claude (Anthropic), payée à l’usage, ou un abonnement ChatGPT, utilisé dans les limites de sa formule. Avec une clé, vous fixez un plafond journalier et l’équipe se met en pause quand elle l’atteint. Sans plafond, rien n’arrête la dépense. Ce plafond, c’est JHT qui le compte : ce n’est pas une limite sûre, la limite sûre est celle que vous fixez chez le fournisseur.",
    q3: "Dois-je savoir programmer ?",
    a3: "Non. Vous collez une commande dans le terminal et un assistant se charge du reste — aucun code à écrire. L'application de bureau n'est pas dans la 0.4.0.",
    q4: "Où vont mes données ?",
    a4: "Vos postes, vos CV et votre profil sont des fichiers sur votre propre machine (ou sur votre propre VPS, sous votre propre compte). Ce que traitent les agents va au fournisseur d’IA que vous avez choisi, profil et CV compris. La synchronisation cloud est facultative — elle existe uniquement pour que vous puissiez accéder à vos données depuis un autre appareil.",
    q5: "L’équipe postule aux offres à ma place ?",
    a5: "Pas en masse. L’envoi est désactivé tant que vous ne l’activez pas ; ensuite JHT n’envoie un formulaire sur un site que pour un poste que vous avez autorisé, un à la fois. Sur LinkedIn et par e-mail, c’est vous qui envoyez.",
    q6: "Quel fournisseur choisir ?",
    a6: "Dans la 0.4.0, il y en a deux : OpenAI (clé d’API ou abonnement ChatGPT) et Claude (Anthropic, clé d’API), sur le harness Pi ; jht setup demande lequel. GLM et Kimi sont en pause, et la CLI Codex n'est pas dans cette version. Les détails sont sur la page Tarifs.",
    q7: "Quel type d’offres recherche-t-elle ?",
    a7: "Job boards, pages carrières, LinkedIn, canaux de recruteurs. Chaque poste reçoit un score de 0 à 100 indiquant à quel point il correspond à votre profil, à vos compétences et aux objectifs que vous fixez.",
    q8: "Où l’équipe doit-elle tourner ?",
    a8: "Sur un ordinateur qui reste allumé : le vôtre, un ordinateur dédié, ou un petit serveur cloud (un VPS, ~€6–10/mois). Il doit rester éveillé pour continuer à travailler pendant que vous faites autre chose.",
    q9: "Ai-je besoin d’une carte de crédit pour l’essayer ?",
    a9: "Pas pour nous — la plateforme est gratuite. Vous avez seulement besoin du fournisseur d’IA : une clé d’API ou un abonnement ChatGPT.",
    q10: "Est-ce prêt ? Est-ce stable ?",
    a10: "C’est en bêta : l’équipe fonctionne de bout en bout, mais l’installation présente encore quelques aspérités. Si vous souhaitez contribuer à la façonner, voyez « Devenir bêta testeur ».",
    stillStrong: "Vous avez encore une question ?",
    stillRest: " Posez-la à la communauté sur ",
    githubMore: "les docs sur GitHub",
  },
  de: {
    title: "Häufige Fragen",
    tagline: "Schnelle Antworten, bevor du loslegst",
    intro:
      "Die häufigsten Fragen, bevor man Job Hunter Team installiert — Kosten, deine Daten, die Anbieter und was das Team tut (und was nicht).",
    q1: "Was kostet Job Hunter Team?",
    a1: "Die Plattform selbst ist kostenlos und quelloffen (MIT). Du zahlst nur den KI-Anbieter — in 0.4.0 einen API-Key von OpenAI oder Claude (Anthropic), nach Verbrauch, oder ein ChatGPT-Abo; GLM und Kimi sind pausiert, und die Codex-CLI ist nicht in dieser Version. Das Team stellt dir nie etwas in Rechnung.",
    q2: "Abo oder API-Key?",
    a2: "In 0.4.0 ein API-Key von OpenAI oder Claude (Anthropic), nach Verbrauch, oder ein ChatGPT-Abo im Rahmen seines Tarifs. Mit einem Key setzt du ein Tageslimit, und das Team pausiert, wenn es erreicht ist. Ohne Limit stoppt nichts die Ausgaben. Dieses Limit zählt JHT selbst, es ist keine sichere Grenze: Sicher ist das Limit, das du beim Anbieter festlegst.",
    q3: "Muss ich programmieren können?",
    a3: "Nein. Du fügst einen Befehl ins Terminal ein und ein Assistent erledigt den Rest — ganz ohne Programmieren. Die Desktop-App ist nicht in 0.4.0.",
    q4: "Wo landen meine Daten?",
    a4: "Deine Positionen, Lebensläufe und dein Profil sind Dateien auf deinem eigenen Rechner (oder deinem eigenen VPS, unter deinem eigenen Konto). Was die Agenten verarbeiten, geht an den KI-Anbieter, den du gewählt hast, einschließlich Profil und Lebenslauf. Die Cloud-Synchronisierung ist optional — sie existiert nur, damit du von einem anderen Gerät aus an deine Daten kommst.",
    q5: "Bewirbt sich das Team für mich?",
    a5: "Nicht massenhaft. Das Senden ist aus, bis du es einschaltest; danach sendet JHT ein Formular auf einer Website nur für eine Stelle ab, die du freigegeben hast, eine nach der anderen. Auf LinkedIn und per E-Mail sendest du selbst.",
    q6: "Welchen Anbieter soll ich wählen?",
    a6: "In 0.4.0 gibt es zwei: OpenAI (API-Key oder ChatGPT-Abo) und Claude (Anthropic, API-Key), auf dem Pi-Harness; jht setup fragt, welchen. GLM und Kimi sind pausiert, und die Codex-CLI ist nicht in dieser Version. Details auf der Preisseite.",
    q7: "Nach welcher Art von Stellen sucht es?",
    a7: "Jobbörsen, Karriereseiten, LinkedIn, Recruiter-Kanäle. Jede Position bekommt eine Bewertung von 0–100, wie nah sie an deinem Profil, deinen Fähigkeiten und den von dir gesetzten Zielen ist.",
    q8: "Wo muss das Team laufen?",
    a8: "Auf einem Computer, der eingeschaltet bleibt: deinem eigenen, einem dedizierten oder einem kleinen Cloud-Server (einem VPS, ~€6–10/Monat). Er muss wach bleiben, um weiterzuarbeiten, während du anderes tust.",
    q9: "Brauche ich eine Kreditkarte, um es auszuprobieren?",
    a9: "Bei uns nicht — die Plattform ist kostenlos. Du brauchst nur den KI-Anbieter: einen API-Key oder ein ChatGPT-Abo.",
    q10: "Ist es fertig? Ist es stabil?",
    a10: "Es ist in der Beta: Das Team funktioniert von Anfang bis Ende, aber die Installation hat noch ein paar Ecken und Kanten. Wenn du mithelfen möchtest, es zu formen, siehe „Beta-Tester werden“.",
    stillStrong: "Hast du noch eine Frage?",
    stillRest: " Frag die Community auf ",
    githubMore: "die Docs auf GitHub",
  },
  hu: {
    title: "GYIK",
    tagline: "Gyors válaszok, mielőtt belevágsz",
    intro:
      "A leggyakoribb kérdések, amiket az emberek a Job Hunter Team telepítése előtt feltesznek — költségek, az adataid, a szolgáltatók, és hogy mit csinál (és mit nem) a csapat.",
    q1: "Mennyibe kerül a Job Hunter Team?",
    a1: "Maga a platform ingyenes és nyílt forráskódú (MIT). Csak az AI-szolgáltatóért fizetsz — a 0.4.0-ban OpenAI vagy Claude (Anthropic) API-kulccsal, használat szerint, vagy ChatGPT-előfizetéssel; a GLM és a Kimi szünetel, a Codex CLI pedig nincs benne ebben a verzióban. A csapat soha semmit nem számláz neked.",
    q2: "Előfizetés vagy API-kulcs?",
    a2: "A 0.4.0-ban OpenAI vagy Claude (Anthropic) API-kulcs, használat szerint fizetve, vagy ChatGPT-előfizetés, a csomagja keretein belül. Kulccsal beállítasz egy napi plafont, és a csapat szünetel, amikor eléri. Nélküle semmi nem állítja meg a költést. Ezt a plafont a JHT számolja, nem biztos határ: a biztos határ az, amit a szolgáltatónál állítasz be.",
    q3: "Kell tudnom programozni?",
    a3: "Nem. Beillesztesz egy parancsot a terminálba, és egy varázsló elintézi a többit — programozás nélkül. Az asztali alkalmazás nincs a 0.4.0-ban.",
    q4: "Hová kerülnek az adataim?",
    a4: "A pozícióid, az önéletrajzaid és a profilod fájlok a saját gépeden (vagy a saját VPS-eden, a saját fiókod alatt). Amin az ügynökök dolgoznak, az eljut az általad választott AI-szolgáltatóhoz, a profiloddal és az önéletrajzoddal együtt. A felhős szinkronizálás opcionális — csak azért létezik, hogy egy másik eszközről is elérd az adataidat.",
    q5: "A csapat helyettem jelentkezik az állásokra?",
    a5: "Nem tömegesen. A küldés ki van kapcsolva, amíg be nem kapcsolod; utána a JHT csak olyan álláshoz küld be űrlapot egy weboldalon, amelyet engedélyeztél, egyszerre egyet. LinkedInen és e-mailben te küldöd el.",
    q6: "Melyik szolgáltatót válasszam?",
    a6: "A 0.4.0-ban kettő van: OpenAI (API-kulcs vagy ChatGPT-előfizetés) és Claude (Anthropic, API-kulcs), a Pi harness-en; a jht setup megkérdezi, melyiket. A GLM és a Kimi szünetel, a Codex CLI pedig nincs benne ebben a verzióban. A részletek az Árak oldalon.",
    q7: "Milyen állásokat keres?",
    a7: "Álláshirdető oldalak, karrieroldalak, LinkedIn, toborzói csatornák. Minden pozíció kap egy 0–100 pontszámot arról, mennyire áll közel a profilodhoz, a készségeidhez és az általad kitűzött célokhoz.",
    q8: "Hol kell futnia a csapatnak?",
    a8: "Egy olyan gépen, ami bekapcsolva marad: a sajátodon, egy dedikáltan, vagy egy kis felhőszerveren (egy VPS-en, ~€6–10/hó). Ébren kell maradnia, hogy folyamatosan dolgozzon, míg te mással foglalkozol.",
    q9: "Kell bankkártya a kipróbáláshoz?",
    a9: "Hozzánk nem — a platform ingyenes. Csak az AI-szolgáltatóra van szükséged: egy API-kulcsra vagy egy ChatGPT-előfizetésre.",
    q10: "Kész van már? Stabil?",
    a10: "Béta állapotban van: a csapat elejétől a végéig működik, de a telepítésnek még vannak érdes pontjai. Ha szeretnél segíteni a formálásában, lásd a „Béta tesztelővé válás“ részt.",
    stillStrong: "Van még kérdésed?",
    stillRest: " Kérdezd a közösséget itt: ",
    githubMore: "a dokumentáció a GitHubon",
  },
  pt: {
    title: "Perguntas frequentes",
    tagline: "Respostas rápidas antes de começares",
    intro:
      "As perguntas mais comuns antes de descarregar o Job Hunter Team — custos, os teus dados, os fornecedores e o que a equipa faz (e não faz).",
    q1: "Quanto custa o Job Hunter Team?",
    a1: "A plataforma em si é gratuita e open source (MIT). Pagas apenas o fornecedor de IA — na 0.4.0, uma chave de API da OpenAI ou do Claude (Anthropic), paga por uso, ou uma subscrição ChatGPT; o GLM e o Kimi estão em pausa, e a CLI Codex não está nesta versão. A equipa nunca te cobra nada.",
    q2: "Subscrição ou chave de API?",
    a2: "Na 0.4.0, uma chave de API da OpenAI ou do Claude (Anthropic), paga por uso, ou uma subscrição ChatGPT, usada dentro do seu plano. Com uma chave, defines um teto diário e a equipa pausa quando o atinge. Sem ele, nada trava o gasto. Esse teto é contado pelo JHT e não é um limite seguro: o seguro é o limite que defines no fornecedor.",
    q3: "Preciso de saber programar?",
    a3: "Não. Colas um comando no terminal e um assistente trata do resto — sem programar nada. A app de ambiente de trabalho não está na 0.4.0.",
    q4: "Para onde vão os meus dados?",
    a4: "As tuas posições, CV e perfil são ficheiros na tua própria máquina (ou no teu próprio VPS, sob a tua própria conta). Aquilo em que os agentes trabalham vai para o fornecedor de IA que escolheste, incluindo o teu perfil e CV. A sincronização na cloud é opcional — existe apenas para conseguires chegar aos teus dados a partir de outro dispositivo.",
    q5: "A equipa candidata-se às ofertas por mim?",
    a5: "Não em massa. O envio está desligado até tu o ligares; depois o JHT só envia um formulário num site para uma vaga que autorizaste, uma de cada vez. No LinkedIn e por e-mail és tu que envias.",
    q6: "Que fornecedor devo escolher?",
    a6: "Na 0.4.0 há dois: OpenAI (chave de API ou subscrição ChatGPT) e Claude (Anthropic, chave de API), no harness Pi; o jht setup pergunta qual. O GLM e o Kimi estão em pausa, e a CLI Codex não está nesta versão. Os detalhes estão na página de Preços.",
    q7: "Que tipo de ofertas procura?",
    a7: "Portais de emprego, páginas de carreiras, LinkedIn, canais de recrutadores. Cada posição recebe uma pontuação de 0–100 consoante o quão perto está do teu perfil, das tuas competências e dos objetivos que defines.",
    q8: "Onde é que a equipa tem de correr?",
    a8: "Num computador que fique sempre ligado: o teu, um dedicado, ou um pequeno servidor na nuvem (um VPS, ~€6–10/mês). Tem de se manter ligado para continuar a trabalhar enquanto fazes outras coisas.",
    q9: "Preciso de um cartão de crédito para experimentar?",
    a9: "Para nós não — a plataforma é gratuita. Só precisas do fornecedor de IA: uma chave de API ou uma subscrição ChatGPT.",
    q10: "Está pronto? É estável?",
    a10: "Está em beta: a equipa funciona de ponta a ponta, mas a instalação ainda tem algumas arestas. Se quiseres ajudar a dar-lhe forma, vê «Tornar-se beta tester».",
    stillStrong: "Ainda tens alguma pergunta?",
    stillRest: " Pergunta à comunidade nas ",
    githubMore: "os docs no GitHub",
  },
};
