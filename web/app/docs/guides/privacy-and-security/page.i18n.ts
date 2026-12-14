// Dizionario di `page.tsx` (EN e IT autorati, le altre lingue con fallback dichiarato su EN).
//
// Le chiavi sono LOCALI a questa guida: lo stesso nome può valere tutt'altro
// altrove, quindi non vanno accorpate in un dizionario comune. Il tipo su
// `T` fa pretendere al compilatore ogni lingua dichiarata: una voce a cui
// ne manca una non compila, invece di mostrare l'inglese all'utente
// sbagliato.
import type { Locale } from "@/i18n/config";

export type PrivacyCopy = {
  title: string;
  tagline: string;
  intro: string;
  h1: string;
  p1: string;
  h2: string;
  p2: string;
  h3: string;
  p3: string;
  h4: string;
  p4: string;
  h5: string;
  p5: string;
  h6: string;
  p6: string;
  h7: string;
  p7: string;
  closing: string;
  githubMore: string;
};

// EN + IT autorati; le altre lingue arrivano dai traduttori (fallback su EN
// finché non presenti) — stesso pattern delle altre guide.
export const T: Partial<Record<Locale, PrivacyCopy>> = {
  en: {
    title: "Privacy & security",
    tagline: "Your data stays yours",
    intro:
      "Job Hunter Team runs on your own computer. Here's plainly — no jargon — what that means for your data, your CVs and your keys.",
    h1: "It runs on your machine",
    p1: "By default the files stay local: the positions found, your CVs and your profile are on your own disk (or your own server). To work, though, the agents send the AI provider you chose the text they need, your profile and CV included.",
    h2: "The cloud is optional",
    p2: "Online sync exists only so you can reach your data from another device: it is off until you turn it on. The team works without it too, but it needs the network: it uses the AI provider and the sites with the job ads.",
    h3: "Your keys and passwords stay with you",
    p3: "The API key you give jht setup stays on your computer, in an unencrypted file inside a container volume, readable only by the user the agents run as; the session of the ChatGPT subscription is kept, unencrypted, in the ~/.jht folder. The mail password and the Telegram tokens are in separate volumes that the agents do not see, also unencrypted. They are used only to sign in to those services and do not reach us. Whoever is an administrator of your computer can read them: use a key for JHT only, with a spending limit set with the provider.",
    h4: "No hidden tracking",
    p4: "While cloud sync is off, Job Hunter Team does not send us your usage. If you turn it on, we also receive the team's state and its consumption, to show them to you on the website. The activity log stays local, on your machine. One thing is counted in any case, from version 0.4.0: new installations. When one succeeds on Linux, the installer downloads a small file from GitHub, with no identifier and nothing about you or your computer; GitHub sees your IP address, the time and the user agent, as for any download, and we see only the total. The installer says so before it starts, and JHT_NO_INSTALL_COUNT=1 turns it off.",
    h5: "Walled off from the rest of your computer",
    p5: "The agents all run in one container, separate from the rest of the computer: of your disk it sees two folders, your Job Hunter Team data and your documents (the CVs). Inside the container they are not separate from one another.",
    h6: "Open and verifiable",
    p6: "Job Hunter Team is open source — anyone can read the code and check how it handles your data. If you turn sync on, you can also write to the team and ask it for actions from the website, with your account, for example to authorise an application. While sync is off, the website can do nothing to your team.",
    h7: "Cookies: only what the site needs",
    p7: "This website uses no advertising or tracking cookies. Beyond the login session it keeps small technical cookies for your own choices: the language of the interface, whether you have already seen the welcome wizard, and — if you try the demo — which sample profile you picked and the verdicts you give while exploring it. Demo verdicts live in that cookie and nowhere else: nothing is written to any database, and leaving the demo deletes them.",
    closing:
      "🔒 In short: your files and your keys are on your computer. What leaves it is the text for the AI provider, the applications you authorise and what you connect yourself. The cloud is an option you control, not a requirement.",
    githubMore: "the docs on GitHub",
  },
  it: {
    title: "Privacy e sicurezza",
    tagline: "I tuoi dati restano tuoi",
    intro:
      "Job Hunter Team gira sul tuo computer. Ecco, senza gerghi, cosa significa per i tuoi dati, i tuoi CV e le tue chiavi.",
    h1: "Gira sulla tua macchina",
    p1: "Di default i file restano in locale: le posizioni trovate, i tuoi CV e il tuo profilo stanno sul tuo disco (o sul tuo server). Per lavorare, però, gli agenti mandano al provider AI che hai scelto il testo che serve, profilo e CV compresi.",
    h2: "Il cloud è opzionale",
    p2: "La sincronizzazione online serve solo a raggiungere i tuoi dati da un altro dispositivo: è spenta finché non la accendi tu. Il team lavora anche senza, ma gli serve la rete: usa il provider AI e i siti degli annunci.",
    h3: "Le tue chiavi e password restano con te",
    p3: "La chiave API che dai a jht setup resta sul tuo computer, in un file non cifrato dentro un volume del container, leggibile solo dall'utente con cui girano gli agenti; la sessione dell'abbonamento ChatGPT sta, non cifrata, nella cartella ~/.jht. La password della posta e i token di Telegram stanno in volumi separati, che gli agenti non vedono, anch'essi non cifrati. Vengono usati solo per accedere a quei servizi e non arrivano a noi. Chi è amministratore del tuo computer può leggerli: usa una chiave solo per JHT, con un limite di spesa presso il provider.",
    h4: "Nessun tracciamento nascosto",
    p4: "Finché la sincronizzazione cloud è spenta, Job Hunter Team non ci invia il tuo utilizzo. Se la accendi, ci arrivano anche lo stato del team e i suoi consumi, per mostrarteli nel sito. Il registro delle attività resta in locale, sulla tua macchina. Una cosa si conta in ogni caso, dalla versione 0.4.0: le nuove installazioni. Quando una riesce su Linux, l'installer scarica un piccolo file da GitHub, senza identificativi né dati su di te o sul tuo computer; GitHub vede l'indirizzo IP, l'ora e lo user agent, come per qualsiasi scaricamento, e noi vediamo solo il totale. L'installer lo dice prima di cominciare, e JHT_NO_INSTALL_COUNT=1 lo spegne.",
    h5: "Isolato dal resto del computer",
    p5: "Gli agenti girano tutti in un solo contenitore, separato dal resto del computer: del tuo disco vede due cartelle, i dati di Job Hunter Team e i tuoi documenti (i CV). Dentro il contenitore non sono separati fra loro.",
    h6: "Aperto e verificabile",
    p6: "Job Hunter Team è open source — chiunque può leggere il codice e controllare come tratta i tuoi dati. Se accendi la sincronizzazione, dal sito, con il tuo account, puoi anche scrivere al team e chiedergli azioni, per esempio autorizzare una candidatura. Finché è spenta, il sito non può fare niente sul tuo team.",
    h7: "Cookie: solo quelli che servono al sito",
    p7: "Questo sito non usa cookie pubblicitari né di tracciamento. Oltre alla sessione di login conserva piccoli cookie tecnici per le tue scelte: la lingua dell'interfaccia, se hai già visto la procedura di benvenuto e — se provi la demo — quale profilo d'esempio hai scelto e i giudizi che dai mentre la esplori. I giudizi della demo vivono lì dentro e da nessun'altra parte: non viene scritto niente su nessun database, e uscendo dalla demo vengono cancellati.",
    closing:
      "🔒 In sintesi: i tuoi file e le tue chiavi stanno sul tuo computer. Ne escono il testo per il provider AI, le candidature che autorizzi e ciò che colleghi tu. Il cloud è un'opzione che controlli tu, non un obbligo.",
    githubMore: "i docs su GitHub",
  },
  es: {
    title: "Privacidad y seguridad",
    tagline: "Tus datos siguen siendo tuyos",
    intro:
      "Job Hunter Team se ejecuta en tu propio ordenador. Aquí tienes, sin tecnicismos, qué significa eso para tus datos, tus CV y tus claves.",
    h1: "Se ejecuta en tu máquina",
    p1: "Por defecto los archivos se quedan en local: las posiciones encontradas, tus CV y tu perfil están en tu propio disco (o en tu propio servidor). Pero, para trabajar, los agentes envían al proveedor de IA que elegiste el texto que necesitan, incluidos tu perfil y tu CV.",
    h2: "La nube es opcional",
    p2: "La sincronización online existe solo para que puedas llegar a tus datos desde otro dispositivo: está apagada hasta que la activas tú. El equipo trabaja también sin ella, pero necesita la red: usa el proveedor de IA y los sitios de las ofertas.",
    h3: "Tus claves y contraseñas se quedan contigo",
    p3: "La clave API que das a jht setup se queda en tu ordenador, en un archivo sin cifrar dentro de un volumen del contenedor, legible solo por el usuario con el que funcionan los agentes; la sesión de la suscripción a ChatGPT está, sin cifrar, en la carpeta ~/.jht. La contraseña del correo y los tokens de Telegram están en volúmenes separados que los agentes no ven, también sin cifrar. Se usan solo para acceder a esos servicios y no nos llegan. Quien sea administrador de tu ordenador puede leerlos: usa una clave solo para JHT, con un límite de gasto en el proveedor.",
    h4: "Sin seguimiento oculto",
    p4: "Mientras la sincronización cloud está apagada, Job Hunter Team no nos envía tu uso. Si la activas, también nos llegan el estado del equipo y sus consumos, para mostrártelos en el sitio. El registro de actividad se queda en local, en tu máquina. Una cosa se cuenta en todo caso, desde la versión 0.4.0: las instalaciones nuevas. Cuando una termina bien en Linux, el instalador descarga un pequeño archivo de GitHub, sin identificadores ni datos sobre ti o tu ordenador; GitHub ve tu dirección IP, la hora y el user agent, como en cualquier descarga, y nosotros vemos solo el total. El instalador lo dice antes de empezar, y JHT_NO_INSTALL_COUNT=1 lo desactiva.",
    h5: "Aislado del resto de tu ordenador",
    p5: "Los agentes se ejecutan todos en un solo contenedor, separado del resto del ordenador: de tu disco ve dos carpetas, los datos de Job Hunter Team y tus documentos (los CV). Dentro del contenedor no están separados entre sí.",
    h6: "Abierto y verificable",
    p6: "Job Hunter Team es open source — cualquiera puede leer el código y comprobar cómo trata tus datos. Si activas la sincronización, desde el sitio, con tu cuenta, también puedes escribir al equipo y pedirle acciones, por ejemplo autorizar una candidatura. Mientras está apagada, el sitio no puede hacer nada en tu equipo.",
    h7: "Cookies: solo las que el sitio necesita",
    p7: "Esta web no usa cookies publicitarias ni de seguimiento. Además de la sesión de acceso guarda pequeñas cookies técnicas para tus propias elecciones: el idioma de la interfaz, si ya has visto el asistente de bienvenida y —si pruebas la demo— qué perfil de ejemplo elegiste y las valoraciones que das mientras la exploras. Las valoraciones de la demo viven en esa cookie y en ningún otro sitio: no se escribe nada en ninguna base de datos, y al salir de la demo se borran.",
    closing:
      "🔒 En resumen: tus archivos y tus claves están en tu ordenador. De él salen el texto para el proveedor de IA, las candidaturas que autorizas y lo que conectas tú. La nube es una opción que controlas tú, no una obligación.",
    githubMore: "los docs en GitHub",
  },
  fr: {
    title: "Confidentialité et sécurité",
    tagline: "Vos données restent les vôtres",
    intro:
      "Job Hunter Team fonctionne sur votre propre ordinateur. Voici, en clair et sans jargon, ce que cela signifie pour vos données, vos CV et vos clés.",
    h1: "Il tourne sur votre machine",
    p1: "Par défaut, les fichiers restent en local : les postes trouvés, vos CV et votre profil se trouvent sur votre propre disque (ou sur votre propre serveur). Pour travailler, en revanche, les agents envoient au fournisseur d’IA que vous avez choisi le texte nécessaire, profil et CV compris.",
    h2: "Le cloud est facultatif",
    p2: "La synchronisation en ligne n’existe que pour vous permettre d’accéder à vos données depuis un autre appareil : elle est éteinte tant que vous ne l’activez pas. L’équipe travaille aussi sans elle, mais elle a besoin du réseau : elle utilise le fournisseur d’IA et les sites d’annonces.",
    h3: "Vos clés et vos mots de passe restent avec vous",
    p3: "La clé API que vous donnez à jht setup reste sur votre ordinateur, dans un fichier non chiffré à l’intérieur d’un volume du conteneur, lisible uniquement par l’utilisateur qui exécute les agents ; la session de l’abonnement ChatGPT se trouve, non chiffrée, dans le dossier ~/.jht. Le mot de passe de messagerie et les jetons Telegram sont dans des volumes séparés que les agents ne voient pas, eux aussi non chiffrés. Ils ne servent qu’à accéder à ces services et ne nous parviennent pas. L’administrateur de votre ordinateur peut les lire : utilisez une clé réservée à JHT, avec une limite de dépense chez le fournisseur.",
    h4: "Aucun pistage caché",
    p4: "Tant que la synchronisation cloud est éteinte, Job Hunter Team ne nous envoie pas votre utilisation. Si vous l’activez, nous recevons aussi l’état de l’équipe et sa consommation, pour vous les montrer sur le site. Le journal d’activité reste en local, sur votre machine. Une chose est comptée dans tous les cas, à partir de la version 0.4.0 : les nouvelles installations. Quand l’une d’elles réussit sous Linux, l’installeur télécharge un petit fichier depuis GitHub, sans identifiant ni donnée sur vous ou votre ordinateur ; GitHub voit votre adresse IP, l’heure et le user agent, comme pour tout téléchargement, et nous ne voyons que le total. L’installeur l’annonce avant de commencer, et JHT_NO_INSTALL_COUNT=1 le désactive.",
    h5: "Isolé du reste de votre ordinateur",
    p5: "Les agents s’exécutent tous dans un seul conteneur, séparé du reste de l’ordinateur : de votre disque, il voit deux dossiers, vos données Job Hunter Team et vos documents (les CV). À l’intérieur du conteneur, ils ne sont pas séparés les uns des autres.",
    h6: "Ouvert et vérifiable",
    p6: "Job Hunter Team est open source — n’importe qui peut lire le code et vérifier comment il traite vos données. Si vous activez la synchronisation, vous pouvez aussi, depuis le site et avec votre compte, écrire à l’équipe et lui demander des actions, par exemple autoriser une candidature. Tant qu’elle est éteinte, le site ne peut rien faire sur votre équipe.",
    h7: "Cookies : uniquement ce dont le site a besoin",
    p7: "Ce site n’utilise aucun cookie publicitaire ni de pistage. Au-delà de la session de connexion, il conserve de petits cookies techniques pour vos propres choix : la langue de l’interface, le fait que vous ayez déjà vu l’assistant de bienvenue et — si vous essayez la démo — le profil d’exemple que vous avez choisi ainsi que les avis que vous donnez en l’explorant. Les avis de la démo vivent dans ce cookie et nulle part ailleurs : rien n’est écrit dans une base de données, et quitter la démo les supprime.",
    closing:
      "🔒 En résumé : vos fichiers et vos clés sont sur votre ordinateur. En sortent le texte destiné au fournisseur d’IA, les candidatures que vous autorisez et ce que vous connectez vous-même. Le cloud est une option que vous contrôlez, pas une obligation.",
    githubMore: "les docs sur GitHub",
  },
  de: {
    title: "Datenschutz & Sicherheit",
    tagline: "Deine Daten bleiben deine",
    intro:
      "Job Hunter Team läuft auf deinem eigenen Computer. Hier erklären wir dir klar — ganz ohne Fachjargon — was das für deine Daten, deine Lebensläufe und deine Schlüssel bedeutet.",
    h1: "Es läuft auf deiner Maschine",
    p1: "Standardmäßig bleiben die Dateien lokal: Die gefundenen Stellen, deine Lebensläufe und dein Profil liegen auf deiner eigenen Festplatte (oder deinem eigenen Server). Um zu arbeiten, senden die Agenten dem gewählten KI-Anbieter aber den nötigen Text, Profil und Lebenslauf eingeschlossen.",
    h2: "Die Cloud ist optional",
    p2: "Die Online-Synchronisierung gibt es nur, damit du von einem anderen Gerät auf deine Daten zugreifen kannst: Sie ist aus, bis du sie einschaltest. Das Team arbeitet auch ohne sie, braucht aber das Netz: Es nutzt den KI-Anbieter und die Seiten mit den Stellenanzeigen.",
    h3: "Deine Schlüssel und Passwörter bleiben bei dir",
    p3: "Der API-Schlüssel, den du jht setup gibst, bleibt auf deinem Computer, in einer unverschlüsselten Datei in einem Container-Volume, lesbar nur für den Benutzer, unter dem die Agenten laufen; die Sitzung des ChatGPT-Abos liegt unverschlüsselt im Ordner ~/.jht. Das E-Mail-Passwort und die Telegram-Token liegen in getrennten Volumes, die die Agenten nicht sehen, ebenfalls unverschlüsselt. Sie dienen nur der Anmeldung bei diesen Diensten und gelangen nicht zu uns. Wer Administrator deines Computers ist, kann sie lesen: Nutze einen eigenen Schlüssel nur für JHT, mit einem Ausgabenlimit beim Anbieter.",
    h4: "Kein verstecktes Tracking",
    p4: "Solange die Cloud-Synchronisierung aus ist, sendet uns Job Hunter Team deine Nutzung nicht. Wenn du sie einschaltest, erhalten wir auch den Status des Teams und seinen Verbrauch, um sie dir auf der Website zu zeigen. Das Aktivitätsprotokoll bleibt lokal, auf deiner Maschine. Eines wird in jedem Fall gezählt, ab Version 0.4.0: neue Installationen. Wenn eine unter Linux gelingt, lädt der Installer eine kleine Datei von GitHub, ohne Kennung und ohne Daten über dich oder deinen Computer; GitHub sieht deine IP-Adresse, die Uhrzeit und den User-Agent, wie bei jedem Download, und wir sehen nur die Gesamtzahl. Der Installer sagt das, bevor er beginnt, und JHT_NO_INSTALL_COUNT=1 schaltet es ab.",
    h5: "Abgeschottet vom Rest deines Computers",
    p5: "Die Agenten laufen alle in einem einzigen Container, getrennt vom Rest des Computers: Von deiner Festplatte sieht er zwei Ordner, deine Job-Hunter-Team-Daten und deine Dokumente (die Lebensläufe). Innerhalb des Containers sind sie nicht voneinander getrennt.",
    h6: "Offen und überprüfbar",
    p6: "Job Hunter Team ist Open Source — jeder kann den Code lesen und überprüfen, wie er mit deinen Daten umgeht. Wenn du die Synchronisierung einschaltest, kannst du dem Team auch über die Website mit deinem Konto schreiben und es um Aktionen bitten, zum Beispiel eine Bewerbung freigeben. Solange sie aus ist, kann die Website nichts an deinem Team tun.",
    h7: "Cookies: nur das, was die Seite braucht",
    p7: "Diese Website verwendet keine Werbe- oder Tracking-Cookies. Über die Anmeldesitzung hinaus speichert sie nur kleine technische Cookies für deine eigenen Entscheidungen: die Sprache der Oberfläche, ob du den Willkommensassistenten schon gesehen hast, und — falls du die Demo ausprobierst — welches Beispielprofil du gewählt hast sowie die Bewertungen, die du beim Erkunden abgibst. Die Demo-Bewertungen leben in diesem Cookie und sonst nirgendwo: es wird nichts in eine Datenbank geschrieben, und beim Verlassen der Demo werden sie gelöscht.",
    closing:
      "🔒 Kurz gesagt: Deine Dateien und deine Schlüssel liegen auf deinem Computer. Hinaus gehen der Text für den KI-Anbieter, die Bewerbungen, die du freigibst, und was du selbst verbindest. Die Cloud ist eine Option, die du kontrollierst, kein Muss.",
    githubMore: "die Docs auf GitHub",
  },
  hu: {
    title: "Adatvédelem és biztonság",
    tagline: "Az adataid a tieid maradnak",
    intro:
      "A Job Hunter Team a saját számítógépeden fut. Íme, szakzsargon nélkül, hogy ez mit jelent az adataid, az önéletrajzaid és a kulcsaid szempontjából.",
    h1: "A saját gépeden fut",
    p1: "Alapból a fájlok helyben maradnak: a megtalált pozíciók, az önéletrajzaid és a profilod a saját lemezeden (vagy a saját szervereden) vannak. A munkához viszont az ügynökök elküldik a választott AI-szolgáltatónak a szükséges szöveget, a profilodat és az önéletrajzodat is beleértve.",
    h2: "A felhő opcionális",
    p2: "Az online szinkronizálás csak azért létezik, hogy egy másik eszközről is elérd az adataidat: ki van kapcsolva, amíg te be nem kapcsolod. A csapat nélküle is dolgozik, de hálózatra szüksége van: az AI-szolgáltatót és az álláshirdetések oldalait használja.",
    h3: "A kulcsaid és jelszavaid nálad maradnak",
    p3: "Az API-kulcs, amelyet a jht setupnak megadsz, a számítógépeden marad, titkosítatlan fájlban a konténer egyik kötetében, amelyet csak az ügynököket futtató felhasználó olvashat; a ChatGPT-előfizetés munkamenete titkosítatlanul a ~/.jht mappában van. A levelezés jelszava és a Telegram-tokenek külön kötetekben vannak, amelyeket az ügynökök nem látnak, szintén titkosítatlanul. Csak az ezekbe a szolgáltatásokba való belépésre szolgálnak, és nem jutnak el hozzánk. Aki a számítógéped rendszergazdája, elolvashatja őket: használj külön kulcsot csak a JHT-hez, költési korláttal a szolgáltatónál.",
    h4: "Semmi rejtett nyomkövetés",
    p4: "Amíg a felhőszinkronizálás ki van kapcsolva, a Job Hunter Team nem küldi el nekünk a használati adataidat. Ha bekapcsolod, a csapat állapota és felhasználása is eljut hozzánk, hogy megmutathassuk neked az oldalon. A tevékenységnapló helyben marad, a saját gépeden. Egy dolgot minden esetben számolunk, a 0.4.0-s verziótól: az új telepítéseket. Ha egy telepítés Linuxon sikerül, a telepítő letölt egy kis fájlt a GitHubról, azonosító és rólad vagy a gépedről szóló adat nélkül; a GitHub látja az IP-címedet, az időpontot és a user agentet, mint bármely letöltésnél, mi pedig csak az összesített számot látjuk. A telepítő ezt előre jelzi, és a JHT_NO_INSTALL_COUNT=1 kikapcsolja.",
    h5: "Elszigetelve a számítógéped többi részétől",
    p5: "Az ügynökök mind egyetlen konténerben futnak, a számítógép többi részétől elválasztva: a lemezedből két mappát lát, a Job Hunter Team adatait és a dokumentumaidat (az önéletrajzokat). A konténeren belül nincsenek egymástól elválasztva.",
    h6: "Nyílt és ellenőrizhető",
    p6: "A Job Hunter Team nyílt forráskódú — bárki elolvashatja a kódot, és ellenőrizheti, hogyan kezeli az adataidat. Ha bekapcsolod a szinkronizálást, az oldalról, a fiókoddal írhatsz is a csapatnak, és műveleteket kérhetsz tőle, például engedélyezhetsz egy jelentkezést. Amíg ki van kapcsolva, az oldal semmit sem tehet a csapatoddal.",
    h7: "Sütik: csak amire az oldalnak szüksége van",
    p7: "Ez a webhely nem használ hirdetési vagy nyomkövető sütiket. A bejelentkezési munkameneten túl csak apró technikai sütiket tárol a saját döntéseidhez: a felület nyelvét, hogy láttad-e már az üdvözlő varázslót, és — ha kipróbálod a demót — hogy melyik mintaprofilt választottad, valamint az értékeléseket, amelyeket böngészés közben adsz. A demó értékelései ebben a sütiben élnek és sehol máshol: semmi sem kerül adatbázisba, és a demóból kilépve törlődnek.",
    closing:
      "🔒 Röviden: a fájljaid és a kulcsaid a számítógépeden vannak. Onnan az AI-szolgáltatónak szánt szöveg, az általad engedélyezett jelentkezések és az megy ki, amit te kapcsolsz össze. A felhő egy általad felügyelt lehetőség, nem kötelezettség.",
    githubMore: "a dokumentáció a GitHubon",
  },
  pt: {
    title: "Privacidade e segurança",
    tagline: "Os teus dados continuam a ser teus",
    intro:
      "O Job Hunter Team corre no teu próprio computador. Aqui fica, sem termos técnicos, o que isso significa para os teus dados, os teus CV e as tuas chaves.",
    h1: "Corre na tua máquina",
    p1: "Por predefinição os ficheiros ficam em local: as posições encontradas, os teus CV e o teu perfil estão no teu próprio disco (ou no teu próprio servidor). Para trabalhar, porém, os agentes enviam ao fornecedor de IA que escolheste o texto necessário, incluindo o teu perfil e o teu CV.",
    h2: "A cloud é opcional",
    p2: "A sincronização online existe apenas para conseguires chegar aos teus dados a partir de outro dispositivo: está desligada até a ligares. A equipa trabalha também sem ela, mas precisa da rede: usa o fornecedor de IA e os sites dos anúncios.",
    h3: "As tuas chaves e palavras-passe ficam contigo",
    p3: "A chave de API que dás ao jht setup fica no teu computador, num ficheiro não cifrado dentro de um volume do contentor, legível apenas pelo utilizador com que os agentes funcionam; a sessão da subscrição ChatGPT fica, não cifrada, na pasta ~/.jht. A palavra-passe do correio e os tokens do Telegram estão em volumes separados que os agentes não veem, também não cifrados. Servem apenas para aceder a esses serviços e não chegam até nós. Quem for administrador do teu computador pode lê-los: usa uma chave só para o JHT, com um limite de gasto no fornecedor.",
    h4: "Sem rastreio escondido",
    p4: "Enquanto a sincronização cloud está desligada, o Job Hunter Team não nos envia a tua utilização. Se a ligares, também nos chegam o estado da equipa e os seus consumos, para tos mostrar no site. O registo de atividade fica em local, na tua máquina. Uma coisa conta-se em qualquer caso, a partir da versão 0.4.0: as novas instalações. Quando uma corre bem no Linux, o instalador descarrega um pequeno ficheiro do GitHub, sem identificadores nem dados sobre ti ou o teu computador; o GitHub vê o teu endereço IP, a hora e o user agent, como em qualquer transferência, e nós vemos apenas o total. O instalador avisa antes de começar, e JHT_NO_INSTALL_COUNT=1 desliga-o.",
    h5: "Isolado do resto do computador",
    p5: "Os agentes correm todos num único contentor, separado do resto do computador: do teu disco vê duas pastas, os dados do Job Hunter Team e os teus documentos (os CV). Dentro do contentor não estão separados entre si.",
    h6: "Aberto e verificável",
    p6: "O Job Hunter Team é open source — qualquer pessoa pode ler o código e verificar como trata os teus dados. Se ligares a sincronização, a partir do site, com a tua conta, também podes escrever à equipa e pedir-lhe ações, por exemplo autorizar uma candidatura. Enquanto está desligada, o site não pode fazer nada na tua equipa.",
    h7: "Cookies: apenas os que o site precisa",
    p7: "Este site não usa cookies publicitários nem de rastreio. Para além da sessão de início de sessão, guarda pequenos cookies técnicos para as tuas próprias escolhas: o idioma da interface, se já viste o assistente de boas-vindas e — se experimentares a demonstração — que perfil de exemplo escolheste e as avaliações que dás enquanto a exploras. As avaliações da demonstração vivem nesse cookie e em mais lado nenhum: nada é escrito em nenhuma base de dados, e ao sair da demonstração são apagadas.",
    closing:
      "🔒 Em resumo: os teus ficheiros e as tuas chaves estão no teu computador. Dele saem o texto para o fornecedor de IA, as candidaturas que autorizas e o que ligas tu. A cloud é uma opção que controlas tu, não uma obrigação.",
    githubMore: "os docs no GitHub",
  },
};
