"use client";

import Link from "next/link";
import {
  LandingI18nProvider,
  useLandingI18n,
} from "../components/landing/LandingI18n";
import LandingNav from "../components/landing/LandingNav";
import { LandingFooter } from "../components/landing/LandingCTA";
import ScrollToTop from "../components/landing/ScrollToTop";

const T = {
  it: {
    title: "Privacy Policy",
    updated: "Ultimo aggiornamento: Dicembre 2026",
    intro:
      "Job Hunter Team (JHT) rispetta la tua privacy. Questa pagina spiega come vengono trattati i tuoi dati.",
    s1_title: "Dati raccolti",
    s1_body:
      "JHT gira dentro un container sull'host che scegli. Per impostazione predefinita profilo, CV, candidature e preferenze restano nella cartella di lavoro del team; solo se attivi la sincronizzazione cloud facoltativa vengono copiati i dati selezionati.",
    s2_title: "Provider AI",
    s2_body:
      "Gli agenti girano su una CLI supportata, Codex, che richiede un tuo abbonamento ChatGPT attivo con OpenAI. Quando un agente lavora, la CLI invia la richiesta al provider e il testo passa dai suoi server: vale la privacy policy del provider. JHT non intermedia quelle chiamate.",
    s3_title: "Autenticazione provider",
    s3_body:
      "La sessione del provider la apri tu direttamente dentro il container con il login del tuo CLI (codex login). JHT non chiede ne memorizza chiavi API; i token di sessione restano gestiti dalla CLI stessa, sempre in locale.",
    s4_title: "Host di esecuzione e sincronizzazione cloud facoltativa",
    s4_body:
      "Il team gira sul PC locale o su un VPS che amministri tu. Separatamente, puoi attivare la sincronizzazione cloud facoltativa per copiare posizioni, profilo e comandi tramite Supabase; usa solo i cookie tecnici necessari al login. L'account cloud non è un host e disattivare la sincronizzazione non ferma il team locale.",
    s5_title: "Click di download",
    s5_body:
      "Contiamo i click di download in forma aggregata e anonima, senza cookie né identificativi. Conserviamo solo il totale per ora, sistema operativo e parametri campagna validi. Allo stesso modo contiamo le visite arrivate dai link delle campagne (/r, /t): solo il totale per ora e per canale.",
    s6_title: "Open source",
    s6_body:
      "JHT e completamente open source. Puoi verificare in qualsiasi momento cosa fa il codice esaminando il repository su GitHub.",
    s9_title: "Servizi pubblici usati dall'app",
    s9_body:
      "L'app desktop contatta alcuni servizi pubblici. Nessuno riceve le tue candidature, il profilo, i CV, le chat o l'account: vedono ciò che mostra qualsiasi richiesta web, cioè l'indirizzo IP, l'ora e lo user agent.\nGitHub: all'avvio l'app chiede qual è l'ultima versione pubblica di JHT (nella richiesta c'è la versione dell'app). Non scarica né installa niente e puoi spegnere il controllo in Impostazioni.\nFrankfurter (api.frankfurter.dev): quando apri una pagina che mostra gli stipendi in una sola valuta (dashboard, posizioni, swipe), l'app chiede i tassi di cambio pubblici in euro. Non invia nessuno stipendio né posizione.\nCARTO (basemaps.cartocdn.com): quando apri la mappa, o la mappa di una posizione, l'app scarica stile, tessere e caratteri della mappa. Le tessere richieste seguono la zona che guardi: CARTO può quindi sapere più o meno quale zona della mappa stai guardando, non quale posizione.\nInstallazione e aggiornamento del runtime della squadra: lo script di installazione si scarica da jobhunterteam.ai e da GitHub, l'immagine del container dal registro di GitHub (ghcr.io); lo script può scaricare anche gli strumenti che servono dai siti ufficiali dei loro produttori. Dalla versione 0.4.0, a nuova installazione riuscita su Linux lo script scarica anche un piccolo file da GitHub, che serve a contare le installazioni: non aggiunge identificativi né dati su di te o sul computer, GitHub vede quanto detto sopra (indirizzo IP, ora e user agent) e noi leggiamo solo il numero totale di scaricamenti. Lo script lo dice prima di cominciare; per spegnerlo si lancia con JHT_NO_INSTALL_COUNT=1 (vale anche DO_NOT_TRACK=1).\nAltri servizi, per esempio l'accesso con Google e l'invio di un feedback, vengono contattati solo quando li usi tu.",
    s7_title: "Contatti",
    s7_body: "Per domande sulla privacy, scrivi a support@jobhunterteam.ai.",
    nav_home: "Home",
    nav_privacy: "Privacy",
    nav_terms: "Termini",
  },
  en: {
    title: "Privacy Policy",
    updated: "Last updated: December 2026",
    intro:
      "Job Hunter Team (JHT) respects your privacy. This page explains how your data is handled.",
    s1_title: "Data collected",
    s1_body:
      "JHT runs inside a container on the host you choose. By default, profile, CV, applications, and preferences stay in the team's workspace; selected data is copied only when you enable cloud sync.",
    s2_title: "AI providers",
    s2_body:
      "Agents run on one supported CLI, Codex, which requires your own active ChatGPT subscription with OpenAI. When an agent works, the CLI sends the request to the provider and the text passes through its servers: its privacy policy applies. JHT does not intermediate those calls.",
    s3_title: "Provider authentication",
    s3_body:
      "You open the provider session yourself inside the container via the CLI login (codex login). JHT never asks for or stores API keys; session tokens remain managed by the CLI itself, always locally.",
    s4_title: "Runtime host and optional cloud sync",
    s4_body:
      "The team runs on your Local PC or on a VPS that you administer. Separately, optional cloud sync can copy positions, profile, and commands through Supabase; it uses only the technical cookies required for sign-in. A cloud account is not a runtime host, and disabling sync does not stop the local team.",
    s5_title: "Download clicks",
    s5_body:
      "We count download clicks in anonymous aggregate form, without cookies or identifiers. We retain only the total by hour, operating system, and valid campaign parameters. We count visits arriving from campaign links (/r, /t) the same way: only the total by hour and channel.",
    s6_title: "Open source",
    s6_body:
      "JHT is fully open source. You can verify what the code does at any time by examining the repository on GitHub.",
    s9_title: "Public services used by the app",
    s9_body:
      "The desktop app contacts a few public services. None of them receives your applications, profile, CVs, chats or account: they see what any web request shows, that is your IP address, the time and the user agent.\nGitHub: at startup the app asks which is the latest public version of JHT (the app's version is in the request). It downloads and installs nothing, and you can turn the check off in Settings.\nFrankfurter (api.frankfurter.dev): when you open a page that shows salaries in one currency (dashboard, positions, swipe), the app asks for the public euro exchange rates. No salary or position is sent.\nCARTO (basemaps.cartocdn.com): when you open the map, or the map of a position, the app downloads the map's style, tiles and fonts. The tiles requested follow the area you look at: CARTO can therefore tell roughly which area of the map you are viewing, not which position.\nInstalling and updating the team's runtime: the installer script is downloaded from jobhunterteam.ai and GitHub, the container image from GitHub's registry (ghcr.io); the script may also download the tools it needs from their publishers' official sites. From version 0.4.0, once a new installation on Linux has succeeded, the script also downloads one small file from GitHub, which is there to count installations: it adds no identifier and nothing about you or the computer, GitHub sees what is said above (IP address, time and user agent), and we read only the total number of downloads. The script says so before it starts; to turn it off, run it with JHT_NO_INSTALL_COUNT=1 (DO_NOT_TRACK=1 works too).\nOther services, for example signing in with Google and sending feedback, are contacted only when you use them.",
    s7_title: "Contact",
    s7_body: "For privacy questions, write to support@jobhunterteam.ai.",
    nav_home: "Home",
    nav_privacy: "Privacy",
    nav_terms: "Terms",
  },
  hu: {
    title: "Adatvédelmi irányelvek",
    updated: "Utolsó frissítés: 2026 december",
    intro:
      "A Job Hunter Team (JHT) tiszteletben tartja a magánéletedet. Ez az oldal elmagyarázza, hogyan kezeljük az adataidat.",
    s1_title: "Gyűjtött adatok",
    s1_body:
      "A JHT konténerben fut az általad választott gazdagépen. Alapértelmezés szerint a profil, az önéletrajz, a jelentkezések és a beállítások a csapat munkamappájában maradnak; csak az opcionális felhőszinkronizálás bekapcsolásakor másoljuk át a kiválasztott adatokat.",
    s2_title: "AI szolgáltatók",
    s2_body:
      "Az ügynökök egy támogatott CLI-n, a Codexen futnak, amelyhez saját aktív ChatGPT-előfizetés kell az OpenAI-nál. Amikor egy ügynök dolgozik, a CLI a szolgáltatóhoz küldi a kérést, és a szöveg áthalad a szervereken: az ő adatvédelmi szabályzatuk érvényes. A JHT nem közvetíti ezeket a hívásokat.",
    s3_title: "Szolgáltatói hitelesítés",
    s3_body:
      "A szolgáltatói munkamenetet te magad nyitod meg a konténeren belül a CLI bejelentkezéssel (codex login). A JHT soha nem kér és nem tárol API kulcsot; a munkamenet tokenek a CLI kezelésében maradnak, mindig helyben.",
    s4_title: "Futtatási gazdagép és opcionális felhőszinkronizálás",
    s4_body:
      "A csapat a helyi PC-den vagy egy általad kezelt VPS-en fut. Ettől függetlenül az opcionális felhőszinkronizálás a Supabase-en keresztül átmásolhatja a pozíciókat, a profilt és a parancsokat; csak a bejelentkezéshez szükséges technikai sütiket használja. A felhőfiók nem futtatási gazdagép, és a szinkronizálás kikapcsolása nem állítja le a helyi csapatot.",
    s5_title: "Letöltési kattintások",
    s5_body:
      "A letöltési kattintásokat névtelen, összesített formában számoljuk, sütik és azonosítók nélkül. Csak az óránkénti, operációs rendszerenkénti és érvényes kampányparaméterenkénti összeget őrizzük meg. A kampánylinkekről (/r, /t) érkező látogatásokat ugyanígy számoljuk: csak az óránkénti és csatornánkénti összeget.",
    s6_title: "Nyílt forráskód",
    s6_body:
      "A JHT teljesen nyílt forráskódú. Bármikor ellenőrizheted, hogy mit csinál a kód, a GitHub-on található repository átvizsgálásával.",
    s9_title: "Az app által használt nyilvános szolgáltatások",
    s9_body:
      "A desktop app néhány nyilvános szolgáltatással kapcsolatba lép. Egyik sem kapja meg a jelentkezéseidet, a profilodat, az önéletrajzaidat, a csevegéseidet vagy a fiókodat: azt látják, amit bármely webes kérés megmutat, vagyis az IP-címet, az időpontot és a user agentet.\nGitHub: indításkor az app megkérdezi, melyik a JHT legfrissebb nyilvános verziója (a kérésben ott van az app verziója). Semmit nem tölt le és nem telepít, az ellenőrzést a Beállításokban kikapcsolhatod.\nFrankfurter (api.frankfurter.dev): amikor olyan oldalt nyitsz meg, amely a fizetéseket egyetlen pénznemben mutatja (irányítópult, pozíciók, swipe), az app lekéri a nyilvános euróárfolyamokat. Fizetést vagy pozíciót nem küld.\nCARTO (basemaps.cartocdn.com): amikor megnyitod a térképet vagy egy pozíció térképét, az app letölti a térkép stílusát, csempéit és betűtípusait. A kért csempék azt a területet követik, amelyet nézel: a CARTO tehát nagyjából láthatja, a térkép melyik részét nézed, de azt nem, hogy melyik pozíciót.\nA csapat futtatókörnyezetének telepítése és frissítése: a telepítőszkriptet a jobhunterteam.ai és a GitHub szolgáltatja, a konténerképet a GitHub regisztere (ghcr.io); a szkript a szükséges eszközöket a gyártóik hivatalos oldalairól is letöltheti. A 0.4.0-s verziótól egy sikeres új linuxos telepítés után a szkript egy kis fájlt is letölt a GitHubról, amely a telepítések megszámlálására szolgál: nem tesz hozzá azonosítót, sem adatot rólad vagy a gépről, a GitHub a fent leírtakat látja (IP-cím, időpont és user agent), mi pedig csak a letöltések teljes számát olvassuk. A szkript ezt előre jelzi; kikapcsolásához a JHT_NO_INSTALL_COUNT=1 változóval kell futtatni (a DO_NOT_TRACK=1 is működik).\nMás szolgáltatásokat, például a Google-lel való bejelentkezést és a visszajelzés küldését, csak akkor keresi meg az app, ha te használod őket.",
    s7_title: "Kapcsolat",
    s7_body:
      "Adatvédelmi kérdések esetén írj az support@jobhunterteam.ai címre.",
    nav_home: "Főoldal",
    nav_privacy: "Adatvédelem",
    nav_terms: "Feltételek",
  },
  es: {
    title: "Política de Privacidad",
    updated: "Última actualización: Diciembre de 2026",
    intro:
      "Job Hunter Team (JHT) respeta tu privacidad. Esta página explica cómo se tratan tus datos.",
    s1_title: "Datos recopilados",
    s1_body:
      "JHT se ejecuta dentro de un contenedor en el host que elijas. Por defecto, el perfil, el CV, las candidaturas y las preferencias permanecen en el espacio de trabajo del equipo; los datos seleccionados solo se copian si activas la sincronización cloud opcional.",
    s2_title: "Proveedores de IA",
    s2_body:
      "Los agentes se ejecutan en una CLI compatible, Codex, que requiere tu propia suscripción activa a ChatGPT con OpenAI. Cuando un agente trabaja, la CLI envía la solicitud al proveedor y el texto pasa por sus servidores: se aplica su política de privacidad. JHT no intermedia esas llamadas.",
    s3_title: "Autenticación del proveedor",
    s3_body:
      "La sesión del proveedor la abres tú mismo dentro del contenedor mediante el inicio de sesión de la CLI (codex login). JHT nunca solicita ni almacena claves API; los tokens de sesión los gestiona la propia CLI, siempre en local.",
    s4_title: "Host de ejecución y sincronización cloud opcional",
    s4_body:
      "El equipo se ejecuta en tu PC local o en una VPS que administras. Por separado, la sincronización cloud opcional puede copiar posiciones, perfil y comandos mediante Supabase; solo usa las cookies técnicas necesarias para iniciar sesión. Una cuenta cloud no es un host de ejecución y desactivar la sincronización no detiene el equipo local.",
    s5_title: "Clics de descarga",
    s5_body:
      "Contamos los clics de descarga de forma agregada y anónima, sin cookies ni identificadores. Solo conservamos el total por hora, sistema operativo y parámetros de campaña válidos. Contamos igual las visitas que llegan desde los enlaces de campaña (/r, /t): solo el total por hora y canal.",
    s6_title: "Código abierto",
    s6_body:
      "JHT es completamente de código abierto. Puedes verificar en cualquier momento lo que hace el código examinando el repositorio en GitHub.",
    s9_title: "Servicios públicos que usa la app",
    s9_body:
      "La app de escritorio contacta con algunos servicios públicos. Ninguno recibe tus candidaturas, tu perfil, tus CV, tus chats ni tu cuenta: ven lo que muestra cualquier petición web, es decir, la dirección IP, la hora y el user agent.\nGitHub: al iniciar, la app pregunta cuál es la última versión pública de JHT (la petición incluye la versión de la app). No descarga ni instala nada, y puedes desactivar la comprobación en Ajustes.\nFrankfurter (api.frankfurter.dev): cuando abres una página que muestra salarios en una sola moneda (panel, posiciones, swipe), la app pide los tipos de cambio públicos en euros. No se envía ningún salario ni posición.\nCARTO (basemaps.cartocdn.com): cuando abres el mapa, o el mapa de una posición, la app descarga el estilo, las teselas y las fuentes del mapa. Las teselas solicitadas siguen la zona que miras: CARTO puede saber, por tanto, más o menos qué zona del mapa estás viendo, no qué posición.\nInstalación y actualización del runtime del equipo: el script de instalación se descarga de jobhunterteam.ai y de GitHub, la imagen del contenedor del registro de GitHub (ghcr.io); el script también puede descargar las herramientas que necesita de los sitios oficiales de sus editores. Desde la versión 0.4.0, cuando una instalación nueva en Linux termina bien, el script descarga también un pequeño archivo de GitHub, que sirve para contar las instalaciones: no añade identificadores ni datos sobre ti o el ordenador, GitHub ve lo dicho arriba (dirección IP, hora y user agent) y nosotros leemos solo el número total de descargas. El script lo dice antes de empezar; para desactivarlo se ejecuta con JHT_NO_INSTALL_COUNT=1 (también vale DO_NOT_TRACK=1).\nOtros servicios, por ejemplo el acceso con Google y el envío de un comentario, solo se contactan cuando los usas tú.",
    s7_title: "Contacto",
    s7_body:
      "Para cuestiones de privacidad, escribe a support@jobhunterteam.ai.",
    nav_home: "Inicio",
    nav_privacy: "Privacidad",
    nav_terms: "Términos",
  },
  de: {
    title: "Datenschutzerklärung",
    updated: "Letzte Aktualisierung: Dezember 2026",
    intro:
      "Job Hunter Team (JHT) respektiert deine Privatsphäre. Diese Seite erklärt, wie deine Daten verarbeitet werden.",
    s1_title: "Erhobene Daten",
    s1_body:
      "JHT läuft in einem Container auf dem von dir gewählten Host. Standardmäßig bleiben Profil, Lebenslauf, Bewerbungen und Einstellungen im Arbeitsbereich des Teams; ausgewählte Daten werden nur kopiert, wenn du die optionale Cloud-Synchronisierung aktivierst.",
    s2_title: "KI-Anbieter",
    s2_body:
      "Die Agenten laufen über eine unterstützte CLI, Codex, die dein eigenes aktives ChatGPT-Abonnement bei OpenAI voraussetzt. Wenn ein Agent arbeitet, sendet die CLI die Anfrage an den Anbieter und der Text läuft über dessen Server: Es gilt dessen Datenschutzerklärung. JHT vermittelt diese Aufrufe nicht.",
    s3_title: "Anbieter-Authentifizierung",
    s3_body:
      "Die Anbieter-Sitzung öffnest du selbst innerhalb des Containers über den CLI-Login (codex login). JHT fragt niemals nach API-Schlüsseln und speichert sie auch nicht; die Sitzungstoken werden weiterhin von der CLI selbst verwaltet, stets lokal.",
    s4_title: "Laufzeit-Host und optionale Cloud-Synchronisierung",
    s4_body:
      "Das Team läuft auf deinem lokalen PC oder auf einem von dir verwalteten VPS. Unabhängig davon kann die optionale Cloud-Synchronisierung Positionen, Profil und Befehle über Supabase kopieren; sie verwendet nur die für die Anmeldung erforderlichen technischen Cookies. Ein Cloud-Konto ist kein Laufzeit-Host, und das Deaktivieren der Synchronisierung stoppt das lokale Team nicht.",
    s5_title: "Download-Klicks",
    s5_body:
      "Wir zählen Download-Klicks anonym und zusammengefasst, ohne Cookies oder Kennungen. Gespeichert werden nur Summen pro Stunde, Betriebssystem und gültigen Kampagnenparametern. Besuche über die Kampagnenlinks (/r, /t) zählen wir genauso: nur Summen pro Stunde und Kanal.",
    s6_title: "Open Source",
    s6_body:
      "JHT ist vollständig Open Source. Du kannst jederzeit überprüfen, was der Code tut, indem du das Repository auf GitHub untersuchst.",
    s9_title: "Öffentliche Dienste, die die App nutzt",
    s9_body:
      "Die Desktop-App kontaktiert einige öffentliche Dienste. Keiner davon erhält deine Bewerbungen, dein Profil, deine Lebensläufe, deine Chats oder dein Konto: Sie sehen, was jede Webanfrage zeigt, also die IP-Adresse, die Uhrzeit und den User-Agent.\nGitHub: Beim Start fragt die App, welche die neueste öffentliche Version von JHT ist (die Version der App steht in der Anfrage). Es wird nichts heruntergeladen oder installiert, und du kannst die Prüfung in den Einstellungen abschalten.\nFrankfurter (api.frankfurter.dev): Wenn du eine Seite öffnest, die Gehälter in einer einzigen Währung zeigt (Dashboard, Stellen, Swipe), fragt die App die öffentlichen Euro-Wechselkurse ab. Es wird kein Gehalt und keine Stelle gesendet.\nCARTO (basemaps.cartocdn.com): Wenn du die Karte oder die Karte einer Stelle öffnest, lädt die App Stil, Kacheln und Schriften der Karte herunter. Die angeforderten Kacheln folgen dem Bereich, den du ansiehst: CARTO kann also ungefähr erkennen, welchen Kartenbereich du betrachtest, nicht aber, welche Stelle.\nInstallation und Aktualisierung der Team-Laufzeit: Das Installationsskript wird von jobhunterteam.ai und GitHub geladen, das Container-Image aus der Registry von GitHub (ghcr.io); das Skript kann außerdem benötigte Werkzeuge von den offiziellen Seiten ihrer Hersteller herunterladen. Ab Version 0.4.0 lädt das Skript nach einer gelungenen neuen Installation unter Linux auch eine kleine Datei von GitHub, die dazu dient, die Installationen zu zählen: Es fügt keine Kennung und keine Daten über dich oder den Computer hinzu, GitHub sieht das oben Genannte (IP-Adresse, Uhrzeit und User-Agent), und wir lesen nur die Gesamtzahl der Downloads. Das Skript sagt das, bevor es beginnt; zum Abschalten wird es mit JHT_NO_INSTALL_COUNT=1 ausgeführt (DO_NOT_TRACK=1 gilt ebenfalls).\nWeitere Dienste, zum Beispiel die Anmeldung mit Google und das Senden von Feedback, werden nur kontaktiert, wenn du sie nutzt.",
    s7_title: "Kontakt",
    s7_body: "Bei Fragen zum Datenschutz schreibe an support@jobhunterteam.ai.",
    nav_home: "Startseite",
    nav_privacy: "Datenschutz",
    nav_terms: "Bedingungen",
  },
  fr: {
    title: "Politique de Confidentialité",
    updated: "Dernière mise à jour : décembre 2026",
    intro:
      "Job Hunter Team (JHT) respecte votre vie privée. Cette page explique comment vos données sont traitées.",
    s1_title: "Données collectées",
    s1_body:
      "JHT s'exécute dans un conteneur sur l'hôte que vous choisissez. Par défaut, le profil, le CV, les candidatures et les préférences restent dans l'espace de travail de l'équipe ; les données sélectionnées ne sont copiées que si vous activez la synchronisation cloud facultative.",
    s2_title: "Fournisseurs d'IA",
    s2_body:
      "Les agents fonctionnent sur une CLI prise en charge, Codex, qui nécessite votre propre abonnement ChatGPT actif auprès d'OpenAI. Lorsqu'un agent travaille, la CLI envoie la requête au fournisseur et le texte transite par ses serveurs : sa politique de confidentialité s'applique. JHT n'intermédie pas ces appels.",
    s3_title: "Authentification du fournisseur",
    s3_body:
      "Vous ouvrez vous-même la session du fournisseur à l'intérieur du conteneur via la connexion CLI (codex login). JHT ne demande ni ne stocke jamais de clés API ; les jetons de session restent gérés par la CLI elle-même, toujours en local.",
    s4_title: "Hôte d'exécution et synchronisation cloud facultative",
    s4_body:
      "L'équipe s'exécute sur votre PC local ou sur un VPS que vous administrez. Séparément, la synchronisation cloud facultative peut copier les postes, le profil et les commandes via Supabase ; elle utilise uniquement les cookies techniques nécessaires à la connexion. Un compte cloud n'est pas un hôte d'exécution et désactiver la synchronisation n'arrête pas l'équipe locale.",
    s5_title: "Clics de téléchargement",
    s5_body:
      "Nous comptons les clics de téléchargement sous forme agrégée et anonyme, sans cookies ni identifiants. Nous conservons uniquement le total par heure, système d’exploitation et paramètres de campagne valides. Nous comptons de la même façon les visites venant des liens de campagne (/r, /t) : uniquement le total par heure et par canal.",
    s6_title: "Open source",
    s6_body:
      "JHT est entièrement open source. Vous pouvez vérifier à tout moment ce que fait le code en examinant le dépôt sur GitHub.",
    s9_title: "Services publics utilisés par l'app",
    s9_body:
      "L'app de bureau contacte quelques services publics. Aucun ne reçoit vos candidatures, votre profil, vos CV, vos conversations ni votre compte : ils voient ce que montre n'importe quelle requête web, c'est-à-dire l'adresse IP, l'heure et le user agent.\nGitHub : au démarrage, l'app demande quelle est la dernière version publique de JHT (la version de l'app figure dans la requête). Rien n'est téléchargé ni installé, et vous pouvez désactiver la vérification dans les Paramètres.\nFrankfurter (api.frankfurter.dev) : quand vous ouvrez une page qui affiche des salaires dans une seule devise (tableau de bord, postes, swipe), l'app demande les taux de change publics en euros. Aucun salaire ni poste n'est envoyé.\nCARTO (basemaps.cartocdn.com) : quand vous ouvrez la carte, ou la carte d'un poste, l'app télécharge le style, les tuiles et les polices de la carte. Les tuiles demandées suivent la zone que vous regardez : CARTO peut donc savoir à peu près quelle zone de la carte vous consultez, pas de quel poste il s'agit.\nInstallation et mise à jour du runtime de l'équipe : le script d'installation est téléchargé depuis jobhunterteam.ai et GitHub, l'image du conteneur depuis le registre de GitHub (ghcr.io) ; le script peut aussi télécharger les outils dont il a besoin depuis les sites officiels de leurs éditeurs. À partir de la version 0.4.0, une fois une nouvelle installation réussie sous Linux, le script télécharge aussi un petit fichier depuis GitHub, qui sert à compter les installations : il n'ajoute aucun identifiant ni aucune donnée sur vous ou sur l'ordinateur, GitHub voit ce qui est dit plus haut (adresse IP, heure et user agent) et nous ne lisons que le nombre total de téléchargements. Le script l'annonce avant de commencer ; pour le désactiver, il se lance avec JHT_NO_INSTALL_COUNT=1 (DO_NOT_TRACK=1 fonctionne aussi).\nD'autres services, par exemple la connexion avec Google et l'envoi d'un retour, ne sont contactés que lorsque vous les utilisez.",
    s7_title: "Contact",
    s7_body:
      "Pour toute question relative à la confidentialité, écrivez à support@jobhunterteam.ai.",
    nav_home: "Accueil",
    nav_privacy: "Confidentialité",
    nav_terms: "Conditions",
  },
  pt: {
    title: "Política de Privacidade",
    updated: "Última atualização: dezembro de 2026",
    intro:
      "A Job Hunter Team (JHT) respeita a sua privacidade. Esta página explica como os seus dados são tratados.",
    s1_title: "Dados recolhidos",
    s1_body:
      "O JHT é executado dentro de um contentor no host que escolher. Por predefinição, perfil, CV, candidaturas e preferências permanecem no espaço de trabalho da equipa; os dados selecionados só são copiados se ativar a sincronização cloud opcional.",
    s2_title: "Fornecedores de IA",
    s2_body:
      "Os agentes funcionam numa CLI suportada, o Codex, que exige a sua própria subscrição ChatGPT ativa junto da OpenAI. Quando um agente trabalha, a CLI envia o pedido ao fornecedor e o texto passa pelos seus servidores: aplica-se a política de privacidade dele. O JHT não intermedeia essas chamadas.",
    s3_title: "Autenticação do fornecedor",
    s3_body:
      "A sessão do fornecedor é aberta por si próprio dentro do contentor através do início de sessão da CLI (codex login). O JHT nunca solicita nem armazena chaves de API; os tokens de sessão continuam a ser geridos pela própria CLI, sempre localmente.",
    s4_title: "Host de execução e sincronização cloud opcional",
    s4_body:
      "A equipa é executada no seu PC local ou num VPS que administra. Separadamente, a sincronização cloud opcional pode copiar posições, perfil e comandos através do Supabase; utiliza apenas os cookies técnicos necessários para o início de sessão. Uma conta cloud não é um host de execução e desativar a sincronização não para a equipa local.",
    s5_title: "Cliques de download",
    s5_body:
      "Contamos os cliques de download de forma agregada e anónima, sem cookies nem identificadores. Conservamos apenas o total por hora, sistema operativo e parâmetros de campanha válidos. Contamos da mesma forma as visitas vindas dos links de campanha (/r, /t): apenas o total por hora e por canal.",
    s6_title: "Código aberto",
    s6_body:
      "O JHT é totalmente de código aberto. Pode verificar a qualquer momento o que o código faz examinando o repositório no GitHub.",
    s9_title: "Serviços públicos usados pela app",
    s9_body:
      "A app de secretária contacta alguns serviços públicos. Nenhum recebe as suas candidaturas, o perfil, os CV, as conversas ou a conta: veem o que mostra qualquer pedido web, ou seja, o endereço IP, a hora e o user agent.\nGitHub: no arranque, a app pergunta qual é a última versão pública do JHT (o pedido inclui a versão da app). Não transfere nem instala nada, e pode desligar a verificação nas Definições.\nFrankfurter (api.frankfurter.dev): quando abre uma página que mostra salários numa só moeda (painel, posições, swipe), a app pede as taxas de câmbio públicas em euros. Não é enviado nenhum salário nem posição.\nCARTO (basemaps.cartocdn.com): quando abre o mapa, ou o mapa de uma posição, a app transfere o estilo, os mosaicos e os tipos de letra do mapa. Os mosaicos pedidos seguem a zona que está a ver: a CARTO pode assim saber, aproximadamente, que zona do mapa está a ver, não qual posição.\nInstalação e atualização do runtime da equipa: o script de instalação é transferido de jobhunterteam.ai e do GitHub, a imagem do contentor do registo do GitHub (ghcr.io); o script pode também transferir as ferramentas de que precisa dos sites oficiais dos respetivos fabricantes. A partir da versão 0.4.0, depois de uma nova instalação bem-sucedida no Linux, o script transfere também um pequeno ficheiro do GitHub, que serve para contar as instalações: não acrescenta identificadores nem dados sobre a pessoa ou o computador, o GitHub vê o que foi dito acima (endereço IP, hora e user agent) e nós lemos apenas o número total de transferências. O script avisa antes de começar; para o desligar, executa-se com JHT_NO_INSTALL_COUNT=1 (DO_NOT_TRACK=1 também serve).\nOutros serviços, por exemplo o início de sessão com Google e o envio de um comentário, só são contactados quando os usa.",
    s7_title: "Contacto",
    s7_body:
      "Para questões de privacidade, escreva para support@jobhunterteam.ai.",
    nav_home: "Início",
    nav_privacy: "Privacidade",
    nav_terms: "Termos",
  },
};

type TKey = keyof typeof T.it;

function Section({ title, body }: { title: string; body: string }) {
  return (
    <div className="mb-6">
      <h2 className="text-[14px] font-bold text-[var(--color-white)] mb-2">
        {title}
      </h2>
      <p className="text-[12px] text-[var(--color-muted)] leading-relaxed whitespace-pre-line">
        {body}
      </p>
    </div>
  );
}

function PrivacyContent() {
  const { lang } = useLandingI18n();
  const tx = T[lang as keyof typeof T] ?? T.en;
  const t = (k: TKey) => tx[k] ?? k;

  const sections: [TKey, TKey][] = [
    ["s1_title", "s1_body"],
    ["s2_title", "s2_body"],
    ["s3_title", "s3_body"],
    ["s4_title", "s4_body"],
    ["s5_title", "s5_body"],
    ["s6_title", "s6_body"],
    ["s9_title", "s9_body"],
    ["s7_title", "s7_body"],
  ];

  return (
    <main
      style={{
        position: "relative",
        zIndex: 1,
      }}
    >
      <LandingNav />
      <div className="max-w-3xl mx-auto px-5 pt-32 pb-20">
        <div className="mb-8 pb-6 border-b border-[var(--color-border)]">
          <div className="flex items-center gap-2 mb-3">
            <Link
              href="/"
              className="text-[10px] text-[var(--color-dim)] hover:text-[var(--color-muted)] no-underline transition-colors"
            >
              {t("nav_home")}
            </Link>
            <span className="text-[var(--color-border)]">/</span>
            <span className="text-[10px] text-[var(--color-muted)]">
              {t("nav_privacy")}
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-white)]">
            {t("title")}
          </h1>
          <p className="text-[var(--color-dim)] text-[10px] mt-2">
            {t("updated")}
          </p>
          <p className="text-[var(--color-muted)] text-[12px] mt-3 leading-relaxed">
            {t("intro")}
          </p>
        </div>

        {sections.map(([titleKey, bodyKey]) => (
          <Section key={titleKey} title={t(titleKey)} body={t(bodyKey)} />
        ))}

        <div className="mt-12 pt-6 border-t border-[var(--color-border)] flex items-center justify-between">
          <Link
            href="/"
            className="text-[11px] text-[var(--color-dim)] hover:text-[var(--color-green)] transition-colors no-underline"
          >
            &larr; {t("nav_home")}
          </Link>
          <Link
            href="/terms"
            className="text-[11px] text-[var(--color-dim)] hover:text-[var(--color-green)] transition-colors no-underline"
          >
            {t("nav_terms")} &rarr;
          </Link>
        </div>
      </div>
      <LandingFooter />
      <ScrollToTop />
    </main>
  );
}

export default function PrivacyPage() {
  return (
    <LandingI18nProvider>
      <PrivacyContent />
    </LandingI18nProvider>
  );
}
