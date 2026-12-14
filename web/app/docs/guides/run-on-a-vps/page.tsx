import Link from "next/link";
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
import { repoFile } from "../../repo";

const T: Record<
  Locale,
  {
    title: string;
    tagline: string;
    intro: string;
    validatedLabel: string;
    validatedBody1: string;
    validatedBody2: string;
    shortTitle: string;
    shortBody: string;
    shortAsUser: string;
    stepByStep: string;
    step1Title: string;
    step1Body1Pre: string;
    step1Ubuntu: string;
    step1Body1Mid: string;
    step1Dedicated: string;
    step1Body1Post: string;
    step1Note: string;
    step2Title: string;
    step2TipPre: string;
    step2TipPost: string;
    step3Title: string;
    step3Body: string;
    userTitle: string;
    userBody: string;
    userAfter: string;
    step4Title: string;
    step4Body: string;
    step4Li1Pre: string;
    step4Dashboard: string;
    step4Li1Post: string;
    step4Li2Pre: string;
    step4Li2Post: string;
    step4Li2AfterDown: string;
    step4Li2End: string;
    calloutOneTeamLabel: string;
    calloutOneTeamBody: string;
  }
> = {
  en: {
    title: "Run 24/7 on a VPS",
    tagline: "A small cloud server so the team works while you sleep",
    intro:
      "A Local PC is the simplest complete way to start. Choose a VPS when you want the team to keep running while that PC is off: it costs about €6–10/mo on top of your AI provider, and you administer the server, SSH access, Podman, network, and storage.",
    validatedLabel: "Reference size:",
    validatedBody1: "a Hetzner",
    validatedBody2:
      "(4 GB RAM / 2 vCPU / 80 GB SSD, ~€9.75/mo). Any provider with a 4 GB-RAM Ubuntu 24.04 box will do.",
    shortTitle: "⚡ The whole thing, in short",
    shortBody:
      "From provisioning to the first scored jobs is about 15–30 minutes, mostly SSH-key setup. The full sequence, first on the server as root:",
    shortAsUser: "Then as the new user:",
    stepByStep: "🪜 Step by step",
    step1Title: "1. Provision the server",
    step1Body1Pre: "On your cloud console (e.g. Hetzner), create an",
    step1Ubuntu: "Ubuntu 24.04",
    step1Body1Mid: "box, ~4 GB RAM, in an EU region for GDPR. Upload a",
    step1Dedicated: "dedicated",
    step1Body1Post: "SSH key — don't reuse your personal one:",
    step1Note: "Note the server's IPv4 address when it's ready.",
    step2Title: "2. SSH in",
    step2TipPre:
      "Tip: before the first connection, compare the host fingerprint shown in your console against",
    step2TipPost: "to rule out a man-in-the-middle.",
    step3Title: "3. Add a little swap (recommended)",
    step3Body:
      "Eight agents can spike RAM. 2 GB of preventive swap avoids an OOM kill:",
    userTitle: "4. Create the user the team runs as",
    userBody:
      "The installer refuses root: the team runs as a normal user, with sudo for what the installer has to set up. Still as root, create it, give it your SSH key and leave:",
    userAfter:
      "Then sign in again as that user, over SSH (not with su, which has no user session for Podman):",
    step4Title: "5. Install, configure, start",
    step4Body:
      "As the new user, run the last commands of the short version above: the installer opens the setup, which asks for the provider and starts the team. Two things matter on a VPS specifically:",
    step4Li1Pre:
      "— optionally pairs the server to your web account so you can see copied results from any browser. If you enable it, the",
    step4Dashboard: "web dashboard",
    step4Li1Post:
      "is an additional view; you drive the team from the terminal, over SSH.",
    step4Li2Pre: "After a restart of the server the team does not come back by itself: sign in and run",
    step4Li2Post: ". If you had stopped the team with",
    step4Li2AfterDown: ", first run",
    step4Li2End: ".",
    calloutOneTeamLabel: "One team per user.",
    calloutOneTeamBody:
      "Don't run a local team and a VPS team at the same time — it splits the source of truth and breaks sync. Pick one location per session.",
  },
  it: {
    title: "Esegui 24/7 su un VPS",
    tagline: "Un piccolo server cloud così il team lavora mentre dormi",
    intro:
      "Il PC locale è il modo completo più semplice per iniziare. Scegli un VPS se vuoi che il team continui quando quel PC è spento: costa circa €6–10/mese oltre al provider AI e sei tu ad amministrare server, accesso SSH, Podman, rete e spazio di archiviazione.",
    validatedLabel: "Misura di riferimento:",
    validatedBody1: "un Hetzner",
    validatedBody2:
      "(4 GB RAM / 2 vCPU / 80 GB SSD, ~€9,75/mese). Va bene qualsiasi provider con una macchina Ubuntu 24.04 da 4 GB di RAM.",
    shortTitle: "⚡ Tutto, in breve",
    shortBody:
      "Dal provisioning ai primi annunci con punteggio passano circa 15–30 minuti, per lo più la configurazione della chiave SSH. La sequenza completa, prima sul server come root:",
    shortAsUser: "Poi con il nuovo utente:",
    stepByStep: "🪜 Passo dopo passo",
    step1Title: "1. Crea il server",
    step1Body1Pre: "Nella console cloud (es. Hetzner), crea una macchina",
    step1Ubuntu: "Ubuntu 24.04",
    step1Body1Mid:
      ", ~4 GB di RAM, in una regione UE per il GDPR. Carica una chiave SSH",
    step1Dedicated: "dedicata",
    step1Body1Post: "— non riutilizzare quella personale:",
    step1Note: "Annota l'indirizzo IPv4 del server quando è pronto.",
    step2Title: "2. Connettiti via SSH",
    step2TipPre:
      "Suggerimento: prima della prima connessione, confronta il fingerprint dell'host mostrato nella console con",
    step2TipPost: "per escludere un attacco man-in-the-middle.",
    step3Title: "3. Aggiungi un po' di swap (consigliato)",
    step3Body:
      "Otto agenti possono far impennare la RAM. 2 GB di swap preventivo evitano un OOM kill:",
    userTitle: "4. Crea l'utente con cui gira il team",
    userBody:
      "L'installer rifiuta root: il team gira con un utente normale, che usa sudo per ciò che l'installer deve preparare. Ancora come root, crealo, dagli la tua chiave SSH ed esci:",
    userAfter:
      "Poi rientra con quell'utente, via SSH (non con su, che non apre la sessione utente che serve a Podman):",
    step4Title: "5. Installa, configura, avvia",
    step4Body:
      "Con il nuovo utente, esegui gli ultimi comandi della versione breve qui sopra: l'installer apre il setup, che chiede il provider e avvia il team. Due cose contano in particolare su un VPS:",
    step4Li1Pre:
      "— collega facoltativamente il server al tuo account web per vedere i risultati copiati da qualsiasi browser. Se lo attivi, la",
    step4Dashboard: "dashboard web",
    step4Li1Post:
      "è una vista aggiuntiva; il team lo guidi dal terminale, via SSH.",
    step4Li2Pre: "Dopo un riavvio del server il team non riparte da solo: entra e lancia",
    step4Li2Post: ". Se avevi fermato il team con",
    step4Li2AfterDown: ", prima lancia",
    step4Li2End: ".",
    calloutOneTeamLabel: "Un team per utente.",
    calloutOneTeamBody:
      "Non far girare un team locale e un team su VPS contemporaneamente — divide la fonte di verità e rompe la sincronizzazione. Scegli un'unica posizione per sessione.",
  },
  es: {
    title: "Ejecuta 24/7 en un VPS",
    tagline:
      "Un pequeño servidor en la nube para que el equipo trabaje mientras duermes",
    intro:
      "El PC local es la forma completa más sencilla de empezar. Elige una VPS si quieres que el equipo continúe cuando ese PC esté apagado: cuesta unos €6–10/mes además del proveedor de IA y tú administras el servidor, el acceso SSH, Podman, la red y el almacenamiento.",
    validatedLabel: "Tamaño de referencia:",
    validatedBody1: "un Hetzner",
    validatedBody2:
      "(4 GB RAM / 2 vCPU / 80 GB SSD, ~€9,75/mes). Sirve cualquier proveedor con una máquina Ubuntu 24.04 de 4 GB de RAM.",
    shortTitle: "⚡ Todo, en resumen",
    shortBody:
      "Desde el aprovisionamiento hasta los primeros empleos puntuados pasan unos 15–30 minutos, sobre todo la configuración de la clave SSH. La secuencia completa, primero en el servidor como root:",
    shortAsUser: "Después, con el nuevo usuario:",
    stepByStep: "🪜 Paso a paso",
    step1Title: "1. Aprovisiona el servidor",
    step1Body1Pre: "En tu consola cloud (p. ej. Hetzner), crea una máquina",
    step1Ubuntu: "Ubuntu 24.04",
    step1Body1Mid:
      ", ~4 GB de RAM, en una región de la UE por el RGPD. Sube una clave SSH",
    step1Dedicated: "dedicada",
    step1Body1Post: "— no reutilices la personal:",
    step1Note: "Anota la dirección IPv4 del servidor cuando esté listo.",
    step2Title: "2. Conéctate por SSH",
    step2TipPre:
      "Consejo: antes de la primera conexión, compara la huella del host que muestra tu consola con",
    step2TipPost: "para descartar un ataque man-in-the-middle.",
    step3Title: "3. Añade un poco de swap (recomendado)",
    step3Body:
      "Ocho agentes pueden disparar la RAM. 2 GB de swap preventivo evitan un OOM kill:",
    userTitle: "4. Crea el usuario con el que funciona el equipo",
    userBody:
      "El instalador rechaza root: el equipo funciona con un usuario normal, que usa sudo para lo que el instalador tiene que preparar. Todavía como root, créalo, dale tu clave SSH y sal:",
    userAfter:
      "Después vuelve a entrar con ese usuario, por SSH (no con su, que no abre la sesión de usuario que necesita Podman):",
    step4Title: "5. Instala, configura, inicia",
    step4Body:
      "Con el nuevo usuario, ejecuta los últimos comandos de la versión breve de arriba: el instalador abre el setup, que pregunta por el proveedor e inicia el equipo. Dos cosas importan en concreto en un VPS:",
    step4Li1Pre:
      "— vincula opcionalmente el servidor a tu cuenta web para ver los resultados copiados desde cualquier navegador. Si lo activas, el",
    step4Dashboard: "panel web",
    step4Li1Post:
      "es una vista adicional; el equipo lo manejas desde la terminal, por SSH.",
    step4Li2Pre: "Después de reiniciar el servidor, el equipo no vuelve a arrancar solo: entra y ejecuta",
    step4Li2Post: ". Si habías parado el equipo con",
    step4Li2AfterDown: ", ejecuta antes",
    step4Li2End: ".",
    calloutOneTeamLabel: "Un equipo por usuario.",
    calloutOneTeamBody:
      "No ejecutes un equipo local y un equipo en VPS al mismo tiempo — divide la fuente de verdad y rompe la sincronización. Elige una única ubicación por sesión.",
  },
  fr: {
    title: "Exécuter 24/7 sur un VPS",
    tagline:
      "Un petit serveur cloud pour que l'équipe travaille pendant que vous dormez",
    intro:
      "Le PC local est le moyen complet le plus simple de commencer. Choisissez un VPS si vous voulez que l'équipe continue lorsque ce PC est éteint : il coûte environ 6–10 €/mois en plus du fournisseur d'IA, et vous administrez le serveur, l'accès SSH, Podman, le réseau et le stockage.",
    validatedLabel: "Taille de référence:",
    validatedBody1: "un Hetzner",
    validatedBody2:
      "(4 Go RAM / 2 vCPU / 80 Go SSD, ~9,75 €/mois). N'importe quel fournisseur avec une machine Ubuntu 24.04 de 4 Go de RAM convient.",
    shortTitle: "⚡ Le tout, en bref",
    shortBody:
      "Du provisionnement aux premières offres notées, il faut environ 15–30 minutes, surtout la configuration de la clé SSH. La séquence complète, d'abord sur le serveur en root :",
    shortAsUser: "Puis avec le nouvel utilisateur :",
    stepByStep: "🪜 Étape par étape",
    step1Title: "1. Provisionnez le serveur",
    step1Body1Pre:
      "Sur votre console cloud (par ex. Hetzner), créez une machine",
    step1Ubuntu: "Ubuntu 24.04",
    step1Body1Mid:
      ", ~4 Go de RAM, dans une région de l'UE pour le RGPD. Téléversez une clé SSH",
    step1Dedicated: "dédiée",
    step1Body1Post: "— ne réutilisez pas votre clé personnelle :",
    step1Note: "Notez l'adresse IPv4 du serveur une fois qu'il est prêt.",
    step2Title: "2. Connectez-vous en SSH",
    step2TipPre:
      "Astuce : avant la première connexion, comparez l'empreinte de l'hôte affichée dans votre console avec",
    step2TipPost: "pour écarter une attaque de l'homme du milieu.",
    step3Title: "3. Ajoutez un peu de swap (recommandé)",
    step3Body:
      "Huit agents peuvent faire grimper la RAM. 2 Go de swap préventif évitent un OOM kill :",
    userTitle: "4. Créez l'utilisateur avec lequel l'équipe fonctionne",
    userBody:
      "L'installateur refuse root : l'équipe fonctionne avec un utilisateur normal, qui utilise sudo pour ce que l'installateur doit préparer. Toujours en root, créez-le, donnez-lui votre clé SSH et sortez :",
    userAfter:
      "Puis reconnectez-vous avec cet utilisateur, en SSH (pas avec su, qui n'ouvre pas la session utilisateur dont Podman a besoin) :",
    step4Title: "5. Installez, configurez, démarrez",
    step4Body:
      "Avec le nouvel utilisateur, exécutez les dernières commandes de la version courte ci-dessus : l'installateur ouvre le setup, qui demande le fournisseur et démarre l'équipe. Deux choses comptent spécifiquement sur un VPS :",
    step4Li1Pre:
      "— associe facultativement le serveur à votre compte web pour voir les résultats copiés depuis n'importe quel navigateur. Si vous l'activez, le",
    step4Dashboard: "tableau de bord web",
    step4Li1Post:
      "est une vue supplémentaire ; vous pilotez l'équipe depuis le terminal, en SSH.",
    step4Li2Pre: "Après un redémarrage du serveur, l'équipe ne repart pas toute seule : connectez-vous et lancez",
    step4Li2Post: ". Si vous aviez arrêté l'équipe avec",
    step4Li2AfterDown: ", lancez d'abord",
    step4Li2End: ".",
    calloutOneTeamLabel: "Une équipe par utilisateur.",
    calloutOneTeamBody:
      "N'exécutez pas une équipe locale et une équipe sur VPS en même temps — cela divise la source de vérité et casse la synchronisation. Choisissez un seul emplacement par session.",
  },
  de: {
    title: "Rund um die Uhr auf einem VPS betreiben",
    tagline:
      "Ein kleiner Cloud-Server, damit das Team arbeitet, während du schläfst",
    intro:
      "Der lokale PC ist der einfachste vollständige Einstieg. Wähle einen VPS, wenn das Team bei ausgeschaltetem PC weiterarbeiten soll: Er kostet etwa 6–10 €/Monat zusätzlich zum KI-Anbieter, und du verwaltest Server, SSH-Zugang, Podman, Netzwerk und Speicher.",
    validatedLabel: "Referenzgröße:",
    validatedBody1: "ein Hetzner",
    validatedBody2:
      "(4 GB RAM / 2 vCPU / 80 GB SSD, ~9,75 €/Monat). Jeder Anbieter mit einer Ubuntu-24.04-Maschine mit 4 GB RAM ist geeignet.",
    shortTitle: "⚡ Das Ganze, in Kürze",
    shortBody:
      "Vom Bereitstellen bis zu den ersten bewerteten Jobs sind es etwa 15–30 Minuten, größtenteils das Einrichten des SSH-Schlüssels. Die vollständige Abfolge, zuerst auf dem Server als root:",
    shortAsUser: "Dann als der neue Benutzer:",
    stepByStep: "🪜 Schritt für Schritt",
    step1Title: "1. Server bereitstellen",
    step1Body1Pre: "Erstelle in deiner Cloud-Konsole (z. B. Hetzner) eine",
    step1Ubuntu: "Ubuntu-24.04",
    step1Body1Mid:
      "-Maschine, ~4 GB RAM, in einer EU-Region wegen der DSGVO. Lade einen",
    step1Dedicated: "dedizierten",
    step1Body1Post: "SSH-Schlüssel hoch — verwende nicht deinen persönlichen:",
    step1Note:
      "Notiere dir die IPv4-Adresse des Servers, sobald er bereit ist.",
    step2Title: "2. Per SSH einloggen",
    step2TipPre:
      "Tipp: Vergleiche vor der ersten Verbindung den in deiner Konsole angezeigten Host-Fingerprint mit",
    step2TipPost: ", um einen Man-in-the-Middle-Angriff auszuschließen.",
    step3Title: "3. Etwas Swap hinzufügen (empfohlen)",
    step3Body:
      "Acht Agenten können die RAM-Nutzung in die Höhe treiben. 2 GB vorbeugender Swap verhindern einen OOM-Kill:",
    userTitle: "4. Lege den Benutzer an, unter dem das Team läuft",
    userBody:
      "Der Installer lehnt root ab: Das Team läuft unter einem normalen Benutzer, der sudo für das nutzt, was der Installer einrichten muss. Lege ihn noch als root an, gib ihm deinen SSH-Schlüssel und melde dich ab:",
    userAfter:
      "Melde dich dann mit diesem Benutzer wieder an, per SSH (nicht mit su, das keine Benutzersitzung für Podman öffnet):",
    step4Title: "5. Installieren, konfigurieren, starten",
    step4Body:
      "Führe als der neue Benutzer die letzten Befehle aus der Kurzfassung oben aus: Der Installer öffnet das Setup, das nach dem Anbieter fragt und das Team startet. Zwei Dinge sind speziell auf einem VPS wichtig:",
    step4Li1Pre:
      "— koppelt den Server optional an dein Web-Konto, damit du kopierte Ergebnisse in jedem Browser sehen kannst. Wenn du dies aktivierst, ist das",
    step4Dashboard: "Web-Dashboard",
    step4Li1Post:
      "eine zusätzliche Ansicht; gesteuert wird das Team im Terminal, über SSH.",
    step4Li2Pre: "Nach einem Neustart des Servers startet das Team nicht von selbst: Melde dich an und führe diesen Befehl aus:",
    step4Li2Post: ". Wenn du das Team mit",
    step4Li2AfterDown: " gestoppt hattest, führe zuerst",
    step4Li2End: " aus.",
    calloutOneTeamLabel: "Ein Team pro Benutzer.",
    calloutOneTeamBody:
      "Betreibe nicht gleichzeitig ein lokales Team und ein VPS-Team — das teilt die Quelle der Wahrheit und bricht die Synchronisierung. Wähle pro Sitzung einen einzigen Standort.",
  },
  hu: {
    title: "Futtatás 24/7-ben egy VPS-en",
    tagline:
      "Egy kis felhőszerver, hogy a csapat akkor is dolgozzon, amikor alszol",
    intro:
      "A helyi PC a legegyszerűbb teljes kiindulópont. Válassz VPS-t, ha azt szeretnéd, hogy a csapat a PC kikapcsolása után is működjön: ez havi körülbelül €6–10 az AI-szolgáltató díján felül, a szervert, az SSH-hozzáférést, a Podmant, a hálózatot és a tárhelyet pedig te kezeled.",
    validatedLabel: "Viszonyítási méret:",
    validatedBody1: "egy Hetzner",
    validatedBody2:
      "(4 GB RAM / 2 vCPU / 80 GB SSD, ~havi €9,75). Bármelyik szolgáltató megfelel, amelynek van 4 GB RAM-os Ubuntu 24.04 gépe.",
    shortTitle: "⚡ Az egész, röviden",
    shortBody:
      "A kiépítéstől az első pontozott állásokig körülbelül 15–30 perc, főként az SSH-kulcs beállítása. A teljes sorozat, először a szerveren rootként:",
    shortAsUser: "Ezután az új felhasználóval:",
    stepByStep: "🪜 Lépésről lépésre",
    step1Title: "1. Hozd létre a szervert",
    step1Body1Pre: "A felhőkonzolodon (pl. Hetzner) hozz létre egy",
    step1Ubuntu: "Ubuntu 24.04",
    step1Body1Mid:
      "gépet, ~4 GB RAM, egy EU-régióban a GDPR miatt. Tölts fel egy",
    step1Dedicated: "dedikált",
    step1Body1Post: "SSH-kulcsot — ne használd újra a személyeset:",
    step1Note: "Jegyezd fel a szerver IPv4-címét, amint kész van.",
    step2Title: "2. Csatlakozz SSH-val",
    step2TipPre:
      "Tipp: az első csatlakozás előtt hasonlítsd össze a konzolodban megjelenő host-ujjlenyomatot ezzel:",
    step2TipPost: ", hogy kizárd a man-in-the-middle támadást.",
    step3Title: "3. Adj hozzá egy kis swapet (ajánlott)",
    step3Body:
      "Nyolc ügynök megugraszthatja a RAM-ot. 2 GB megelőző swap elkerüli az OOM kill-t:",
    userTitle: "4. Hozd létre a felhasználót, amellyel a csapat fut",
    userBody:
      "A telepítő elutasítja a rootot: a csapat egy normál felhasználóval fut, amely sudót használ ahhoz, amit a telepítőnek be kell állítania. Még rootként hozd létre, add meg neki az SSH-kulcsodat, és lépj ki:",
    userAfter:
      "Ezután jelentkezz be újra ezzel a felhasználóval, SSH-n (ne su-val, mert az nem nyit a Podmannak szükséges felhasználói munkamenetet):",
    step4Title: "5. Telepítsd, konfiguráld, indítsd",
    step4Body:
      "Az új felhasználóval futtasd a fenti rövid változat utolsó parancsait: a telepítő megnyitja a setupot, amely megkérdezi a szolgáltatót, és elindítja a csapatot. Két dolog számít kifejezetten egy VPS-en:",
    step4Li1Pre:
      "— opcionálisan összepárosítja a szervert a webes fiókoddal, így bármelyik böngészőből láthatod a másolt eredményeket. Ha bekapcsolod, a",
    step4Dashboard: "webes irányítópult",
    step4Li1Post:
      "egy további nézet; a csapatot a terminálból irányítod, SSH-n keresztül.",
    step4Li2Pre: "A szerver újraindítása után a csapat nem indul el magától: jelentkezz be, és futtasd ezt:",
    step4Li2Post: ". Ha a csapatot ezzel állítottad le:",
    step4Li2AfterDown: ", előbb futtasd ezt:",
    step4Li2End: ".",
    calloutOneTeamLabel: "Egy csapat felhasználónként.",
    calloutOneTeamBody:
      "Ne futtass egyszerre helyi csapatot és VPS-csapatot — ez kettéosztja az igazság forrását és megtöri a szinkronizációt. Munkamenetenként egyetlen helyet válassz.",
  },
  pt: {
    title: "Execute 24/7 num VPS",
    tagline:
      "Um pequeno servidor na nuvem para a equipa trabalhar enquanto dormes",
    intro:
      "O PC local é a forma completa mais simples de começar. Escolhe uma VPS se quiseres que a equipa continue quando esse PC estiver desligado: custa cerca de €6–10/mês além do fornecedor de IA e és tu que administras o servidor, o acesso SSH, o Podman, a rede e o armazenamento.",
    validatedLabel: "Tamanho de referência:",
    validatedBody1: "um Hetzner",
    validatedBody2:
      "(4 GB RAM / 2 vCPU / 80 GB SSD, ~€9,75/mês). Serve qualquer fornecedor com uma máquina Ubuntu 24.04 de 4 GB de RAM.",
    shortTitle: "⚡ Tudo, em resumo",
    shortBody:
      "Do provisionamento às primeiras vagas pontuadas são cerca de 15–30 minutos, sobretudo a configuração da chave SSH. A sequência completa, primeiro no servidor como root:",
    shortAsUser: "Depois, com o novo utilizador:",
    stepByStep: "🪜 Passo a passo",
    step1Title: "1. Provisiona o servidor",
    step1Body1Pre: "Na tua consola cloud (por ex. Hetzner), cria uma máquina",
    step1Ubuntu: "Ubuntu 24.04",
    step1Body1Mid:
      ", ~4 GB de RAM, numa região da UE por causa do RGPD. Carrega uma chave SSH",
    step1Dedicated: "dedicada",
    step1Body1Post: "— não reutilizes a pessoal:",
    step1Note: "Anota o endereço IPv4 do servidor quando estiver pronto.",
    step2Title: "2. Liga-te por SSH",
    step2TipPre:
      "Dica: antes da primeira ligação, compara a impressão digital do host mostrada na tua consola com",
    step2TipPost: "para descartar um ataque man-in-the-middle.",
    step3Title: "3. Adiciona um pouco de swap (recomendado)",
    step3Body:
      "Oito agentes podem disparar a RAM. 2 GB de swap preventivo evitam um OOM kill:",
    userTitle: "4. Cria o utilizador com que a equipa funciona",
    userBody:
      "O instalador recusa root: a equipa funciona com um utilizador normal, que usa sudo para o que o instalador tem de preparar. Ainda como root, cria-o, dá-lhe a tua chave SSH e sai:",
    userAfter:
      "Depois volta a entrar com esse utilizador, por SSH (não com su, que não abre a sessão de utilizador de que o Podman precisa):",
    step4Title: "5. Instala, configura, inicia",
    step4Body:
      "Com o novo utilizador, executa os últimos comandos da versão curta acima: o instalador abre o setup, que pergunta pelo fornecedor e inicia a equipa. Duas coisas importam especificamente num VPS:",
    step4Li1Pre:
      "— emparelha opcionalmente o servidor com a tua conta web para veres os resultados copiados em qualquer navegador. Se o ativares, o",
    step4Dashboard: "painel web",
    step4Li1Post:
      "é uma vista adicional; conduzes a equipa a partir do terminal, por SSH.",
    step4Li2Pre: "Depois de reiniciar o servidor, a equipa não volta a arrancar sozinha: entra e executa",
    step4Li2Post: ". Se tinhas parado a equipa com",
    step4Li2AfterDown: ", executa primeiro",
    step4Li2End: ".",
    calloutOneTeamLabel: "Uma equipa por utilizador.",
    calloutOneTeamBody:
      "Não corras uma equipa local e uma equipa em VPS ao mesmo tempo — divide a fonte da verdade e quebra a sincronização. Escolhe um único local por sessão.",
  },
};

export default async function RunOnAVpsPage() {
  const locale = await getRequestLocale();
  const t = T[locale];

  return (
    <div>
      <DocHeader emoji="☁️" title={t.title} tagline={t.tagline}>
        {t.intro}
      </DocHeader>

      <Callout>
        📏 <strong>{t.validatedLabel}</strong> {t.validatedBody1}{" "}
        <strong>CPX22</strong> {t.validatedBody2}
      </Callout>

      <H2>{t.shortTitle}</H2>
      <P>{t.shortBody}</P>
      <Pre>
        {`adduser --gecos "" jht                  # the user of the team: choose its password
usermod -aG sudo jht
install -d -m 700 -o jht -g jht /home/jht/.ssh
install -m 600 -o jht -g jht /root/.ssh/authorized_keys /home/jht/.ssh/authorized_keys
exit`}
      </Pre>
      <P>{t.shortAsUser}</P>
      <Pre>
        {`ssh -i ~/.ssh/jht_hetzner jht@<VPS_IP>                  # from your computer
curl -fsSL https://jobhunterteam.ai/install.sh | bash   # installs, then opens the setup
exec bash -l                                            # pick up the jht PATH
jht team status                                         # verify
jht team chat assistente                                # talk to the Assistant`}
      </Pre>

      <H2>{t.stepByStep}</H2>

      <H3>{t.step1Title}</H3>
      <P>
        {t.step1Body1Pre} <strong>{t.step1Ubuntu}</strong> {t.step1Body1Mid}{" "}
        <strong>{t.step1Dedicated}</strong> {t.step1Body1Post}
      </P>
      <Pre>
        {`ssh-keygen -t ed25519 -f ~/.ssh/jht_hetzner -C "jht-vps"
cat ~/.ssh/jht_hetzner.pub   # paste this into the cloud console`}
      </Pre>
      <P>{t.step1Note}</P>

      <H3>{t.step2Title}</H3>
      <Pre>{`ssh -i ~/.ssh/jht_hetzner root@<VPS_IP>`}</Pre>
      <P>
        {t.step2TipPre} <Code>ssh-keyscan</Code> {t.step2TipPost}
      </P>

      <H3>{t.step3Title}</H3>
      <P>{t.step3Body}</P>
      <Pre>
        {`fallocate -l 2G /swapfile && chmod 600 /swapfile
mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab`}
      </Pre>

      <H3>{t.userTitle}</H3>
      <P>{t.userBody}</P>
      <Pre>
        {`adduser --gecos "" jht
usermod -aG sudo jht
install -d -m 700 -o jht -g jht /home/jht/.ssh
install -m 600 -o jht -g jht /root/.ssh/authorized_keys /home/jht/.ssh/authorized_keys
exit`}
      </Pre>
      <P>{t.userAfter}</P>
      <Pre>{`ssh -i ~/.ssh/jht_hetzner jht@<VPS_IP>`}</Pre>

      <H3>{t.step4Title}</H3>
      <P>{t.step4Body}</P>
      <UL>
        <LI>
          <Code>jht cloud login</Code> {t.step4Li1Pre}{" "}
          <Link
            href="/docs/guides/dashboard-and-results"
            className="font-semibold text-[var(--color-green)] no-underline hover:opacity-80"
          >
            {t.step4Dashboard}
          </Link>{" "}
          {t.step4Li1Post}
        </LI>
        <LI>
          {t.step4Li2Pre} <Code>jht team start</Code>
          {t.step4Li2Post} <Code>jht down</Code>
          {t.step4Li2AfterDown} <Code>jht up</Code>
          {t.step4Li2End}
        </LI>
      </UL>

      <Callout>
        🔒 <strong>{t.calloutOneTeamLabel}</strong> {t.calloutOneTeamBody}
      </Callout>

      <GitHubMore href={repoFile("docs/guides/VPS-SETUP.md")}>
        VPS-SETUP.md
      </GitHubMore>
    </div>
  );
}
