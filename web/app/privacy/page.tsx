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
      "JHT gira dentro un container sull'host che scegli. Profilo, CV, candidature e preferenze restano salvati lì, nella cartella di lavoro del team. Ne escono nei casi spiegati qui sotto: il testo mandato al provider AI, le candidature che autorizzi, i servizi che colleghi e la sincronizzazione cloud, se la attivi.",
    s2_title: "Provider AI",
    s2_body:
      "Gli agenti girano sul programma Pi con il provider che scegli nel setup: OpenAI o Claude (Anthropic) con una tua chiave API, oppure OpenAI con un tuo abbonamento ChatGPT. Quando un agente lavora, Pi manda al provider il testo che serve, compresi il tuo profilo, il CV e gli annunci, e le ricerche web che l'agente fa tramite il provider: valgono i termini e la privacy policy del provider. Quelle chiamate partono dal tuo host e non passano dai nostri server.",
    s3_title: "Autenticazione provider",
    s3_body:
      "Se scegli una chiave API, jht setup te la chiede, la verifica con il provider e la salva in un file non cifrato, in un volume del container sul tuo host, leggibile solo dall'utente con cui girano gli agenti. Se scegli l'abbonamento ChatGPT, accedi sul sito di OpenAI e la sessione resta in un file non cifrato nella cartella ~/.jht del tuo host. La password della posta e i token di Telegram, se li configuri, stanno non cifrati in volumi separati, che il container degli agenti non vede. Chi ha accesso da amministratore al tuo host può leggere questi file. Chiavi e sessioni non vengono mandate a noi.",
    s4_title: "Host di esecuzione e sincronizzazione cloud facoltativa",
    s4_body:
      "Il team gira sul PC locale o su un VPS che amministri tu. Separatamente, puoi attivare la sincronizzazione cloud facoltativa. Copia nel nostro database, su Supabase, posizioni, candidature, profilo, note e riscontri, messaggi della chat, comandi, stato e consumi del team, versione di JHT e sistema del computer; e i CV quando li apri dal sito. Usa solo i cookie tecnici necessari al login. L'account cloud non è un host e disattivare la sincronizzazione non ferma il team locale.",
    s5_title: "Click di download",
    s5_body:
      "Contiamo i click di download in forma aggregata e anonima, senza cookie né identificativi. Conserviamo solo il totale per ora, sistema operativo e parametri campagna validi. Allo stesso modo contiamo le visite arrivate dai link delle campagne (/r, /t): solo il totale per ora e per canale.",
    s10_title: "Statistiche del sito",
    s10_body:
      "Solo se premi «Accetta» nel banner, il sito carica Web Analytics e Speed Insights di Vercel. Vercel riceve la pagina che visiti e quella da cui arrivi, l'ora, paese, regione e città approssimativi, sistema, browser, tipo di dispositivo e tempi di caricamento. Secondo la sua documentazione non usa cookie di terze parti: riconosce la visita con un codice ricavato dalla richiesta, che scarta dopo 24 ore. Se scegli di usare solo i cookie necessari, o non rispondi, non parte niente. Per cambiare idea, cancella i dati di questo sito nel browser.",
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
      "JHT runs inside a container on the host you choose. Your profile, CV, applications and preferences are kept there, in the team's workspace. They leave it in the cases explained below: the text sent to the AI provider, the applications you authorise, the services you connect and cloud sync, if you turn it on.",
    s2_title: "AI providers",
    s2_body:
      "The agents run on the Pi program with the provider you choose in the setup: OpenAI or Claude (Anthropic) with your own API key, or OpenAI with your own ChatGPT subscription. When an agent works, Pi sends the provider the text it needs, including your profile, your CV and the job ads, and the web searches the agent makes through the provider: the provider's terms and privacy policy apply. Those calls leave from your host and do not pass through our servers.",
    s3_title: "Provider authentication",
    s3_body:
      "If you choose an API key, jht setup asks you for it, checks it with the provider and saves it in an unencrypted file, in a container volume on your host, readable only by the user the agents run as. If you choose the ChatGPT subscription, you sign in on OpenAI's site and the session stays in an unencrypted file in the ~/.jht folder of your host. The mail password and the Telegram tokens, if you set them up, are kept unencrypted in separate volumes that the agents' container does not see. Whoever has administrator access to your host can read these files. Keys and sessions are not sent to us.",
    s4_title: "Runtime host and optional cloud sync",
    s4_body:
      "The team runs on your Local PC or on a VPS that you administer. Separately, you can turn on the optional cloud sync. It copies to our database, on Supabase, positions, applications, profile, notes and feedback, chat messages, commands, the team's state and usage, the JHT version and the computer's system; and the CVs when you open them from the site. It uses only the technical cookies required for sign-in. A cloud account is not a runtime host, and disabling sync does not stop the local team.",
    s5_title: "Download clicks",
    s5_body:
      "We count download clicks in anonymous aggregate form, without cookies or identifiers. We retain only the total by hour, operating system, and valid campaign parameters. We count visits arriving from campaign links (/r, /t) the same way: only the total by hour and channel.",
    s10_title: "Website statistics",
    s10_body:
      "Only if you press “Accept” in the banner does the site load Vercel's Web Analytics and Speed Insights. Vercel receives the page you visit and the one you come from, the time, your approximate country, region and city, the system, browser, device type and loading times. According to its documentation it uses no third-party cookies: it recognises the visit with a code derived from the request, which it discards after 24 hours. If you choose only the necessary cookies, or do not answer, nothing is loaded. To change your mind, clear this site's data in your browser.",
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
      "A JHT konténerben fut az általad választott gazdagépen. A profilod, az önéletrajzod, a jelentkezéseid és a beállításaid ott vannak elmentve, a csapat munkamappájában. Az alább leírt esetekben hagyják el: az AI-szolgáltatónak küldött szöveg, az általad engedélyezett jelentkezések, az általad összekapcsolt szolgáltatások és a felhőszinkronizálás, ha bekapcsolod.",
    s2_title: "AI szolgáltatók",
    s2_body:
      "Az ügynökök a Pi programon futnak azzal a szolgáltatóval, amelyet a setupban választasz: OpenAI vagy Claude (Anthropic) a saját API-kulcsoddal, vagy OpenAI a saját ChatGPT-előfizetéseddel. Amikor egy ügynök dolgozik, a Pi elküldi a szolgáltatónak a szükséges szöveget, beleértve a profilodat, az önéletrajzodat és az álláshirdetéseket, valamint az ügynök szolgáltatón keresztüli webes kereséseit: a szolgáltató feltételei és adatvédelmi szabályzata érvényesek. Ezek a hívások a te gépedről indulnak, és nem mennek át a mi szervereinken.",
    s3_title: "Szolgáltatói hitelesítés",
    s3_body:
      "Ha API-kulcsot választasz, a jht setup elkéri, ellenőrzi a szolgáltatónál, és titkosítatlan fájlba menti a gépeden, a konténer egyik kötetében, amelyet csak az ügynököket futtató felhasználó olvashat. Ha a ChatGPT-előfizetést választod, az OpenAI oldalán jelentkezel be, és a munkamenet titkosítatlan fájlban marad a géped ~/.jht mappájában. A levelezés jelszava és a Telegram-tokenek, ha beállítod őket, titkosítatlanul külön kötetekben vannak, amelyeket az ügynökök konténere nem lát. Akinek rendszergazdai hozzáférése van a gépedhez, elolvashatja ezeket a fájlokat. A kulcsokat és a munkameneteket nem küldjük el magunknak.",
    s4_title: "Futtatási gazdagép és opcionális felhőszinkronizálás",
    s4_body:
      "A csapat a helyi PC-den vagy egy általad kezelt VPS-en fut. Ettől függetlenül bekapcsolhatod az opcionális felhőszinkronizálást. Ez a Supabase-en lévő adatbázisunkba másolja a pozíciókat, a jelentkezéseket, a profilt, a jegyzeteket és visszajelzéseket, a csevegés üzeneteit, a parancsokat, a csapat állapotát és felhasználását, a JHT verzióját és a számítógép rendszerét; az önéletrajzokat pedig akkor, amikor megnyitod őket az oldalról. Csak a bejelentkezéshez szükséges technikai sütiket használja. A felhőfiók nem futtatási gazdagép, és a szinkronizálás kikapcsolása nem állítja le a helyi csapatot.",
    s5_title: "Letöltési kattintások",
    s5_body:
      "A letöltési kattintásokat névtelen, összesített formában számoljuk, sütik és azonosítók nélkül. Csak az óránkénti, operációs rendszerenkénti és érvényes kampányparaméterenkénti összeget őrizzük meg. A kampánylinkekről (/r, /t) érkező látogatásokat ugyanígy számoljuk: csak az óránkénti és csatornánkénti összeget.",
    s10_title: "A weboldal statisztikái",
    s10_body:
      "A weboldal csak akkor tölti be a Vercel Web Analytics és Speed Insights szolgáltatását, ha a sávban az „Elfogadás” gombra kattintasz. A Vercel megkapja a meglátogatott oldalt és azt, ahonnan érkezel, az időpontot, a hozzávetőleges országot, régiót és várost, a rendszert, a böngészőt, az eszköz típusát és a betöltési időket. A dokumentációja szerint nem használ harmadik féltől származó sütiket: a látogatást a kérésből képzett kóddal ismeri fel, amelyet 24 óra után eldob. Ha csak a szükséges sütiket választod, vagy nem válaszolsz, semmi sem töltődik be. Ha meggondolod magad, töröld az oldal adatait a böngésződben.",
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
      "JHT se ejecuta dentro de un contenedor en el host que elijas. Tu perfil, tu CV, tus candidaturas y tus preferencias quedan guardados ahí, en el espacio de trabajo del equipo. Salen de él en los casos que se explican abajo: el texto enviado al proveedor de IA, las candidaturas que autorizas, los servicios que conectas y la sincronización cloud, si la activas.",
    s2_title: "Proveedores de IA",
    s2_body:
      "Los agentes se ejecutan en el programa Pi con el proveedor que eliges en el setup: OpenAI o Claude (Anthropic) con tu propia clave API, u OpenAI con tu propia suscripción a ChatGPT. Cuando un agente trabaja, Pi envía al proveedor el texto que necesita, incluidos tu perfil, tu CV y las ofertas, y las búsquedas web que el agente hace a través del proveedor: se aplican los términos y la política de privacidad del proveedor. Esas llamadas salen de tu host y no pasan por nuestros servidores.",
    s3_title: "Autenticación del proveedor",
    s3_body:
      "Si eliges una clave API, jht setup te la pide, la comprueba con el proveedor y la guarda en un archivo sin cifrar, en un volumen del contenedor en tu host, legible solo por el usuario con el que se ejecutan los agentes. Si eliges la suscripción a ChatGPT, inicias sesión en el sitio de OpenAI y la sesión queda en un archivo sin cifrar en la carpeta ~/.jht de tu host. La contraseña del correo y los tokens de Telegram, si los configuras, están sin cifrar en volúmenes separados que el contenedor de los agentes no ve. Quien tenga acceso de administrador a tu host puede leer estos archivos. Las claves y las sesiones no se nos envían.",
    s4_title: "Host de ejecución y sincronización cloud opcional",
    s4_body:
      "El equipo se ejecuta en tu PC local o en una VPS que administras. Por separado, puedes activar la sincronización cloud opcional. Copia en nuestra base de datos, en Supabase, posiciones, candidaturas, perfil, notas y valoraciones, mensajes del chat, comandos, el estado y los consumos del equipo, la versión de JHT y el sistema del ordenador; y los CV cuando los abres desde el sitio. Solo usa las cookies técnicas necesarias para iniciar sesión. Una cuenta cloud no es un host de ejecución y desactivar la sincronización no detiene el equipo local.",
    s5_title: "Clics de descarga",
    s5_body:
      "Contamos los clics de descarga de forma agregada y anónima, sin cookies ni identificadores. Solo conservamos el total por hora, sistema operativo y parámetros de campaña válidos. Contamos igual las visitas que llegan desde los enlaces de campaña (/r, /t): solo el total por hora y canal.",
    s10_title: "Estadísticas del sitio",
    s10_body:
      "Solo si pulsas «Aceptar» en el aviso, el sitio carga Web Analytics y Speed Insights de Vercel. Vercel recibe la página que visitas y aquella de la que vienes, la hora, el país, la región y la ciudad aproximados, el sistema, el navegador, el tipo de dispositivo y los tiempos de carga. Según su documentación no usa cookies de terceros: reconoce la visita con un código derivado de la solicitud, que descarta a las 24 horas. Si eliges solo las cookies necesarias, o no respondes, no se carga nada. Para cambiar de idea, borra los datos de este sitio en tu navegador.",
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
      "JHT läuft in einem Container auf dem von dir gewählten Host. Dein Profil, dein Lebenslauf, deine Bewerbungen und deine Einstellungen sind dort gespeichert, im Arbeitsbereich des Teams. Sie verlassen ihn in den unten erklärten Fällen: der Text an den KI-Anbieter, die Bewerbungen, die du freigibst, die Dienste, die du verbindest, und die Cloud-Synchronisierung, falls du sie einschaltest.",
    s2_title: "KI-Anbieter",
    s2_body:
      "Die Agenten laufen auf dem Programm Pi mit dem Anbieter, den du im Setup wählst: OpenAI oder Claude (Anthropic) mit deinem eigenen API-Schlüssel oder OpenAI mit deinem eigenen ChatGPT-Abonnement. Wenn ein Agent arbeitet, sendet Pi dem Anbieter den nötigen Text, darunter dein Profil, deinen Lebenslauf und die Stellenanzeigen, sowie die Websuchen, die der Agent über den Anbieter macht: Es gelten die Bedingungen und die Datenschutzerklärung des Anbieters. Diese Aufrufe gehen von deinem Host aus und laufen nicht über unsere Server.",
    s3_title: "Anbieter-Authentifizierung",
    s3_body:
      "Wenn du einen API-Schlüssel wählst, fragt jht setup danach, prüft ihn beim Anbieter und speichert ihn in einer unverschlüsselten Datei in einem Container-Volume auf deinem Host, lesbar nur für den Benutzer, unter dem die Agenten laufen. Wenn du das ChatGPT-Abonnement wählst, meldest du dich auf der Website von OpenAI an, und die Sitzung bleibt in einer unverschlüsselten Datei im Ordner ~/.jht deines Hosts. Das E-Mail-Passwort und die Telegram-Token liegen, falls du sie einrichtest, unverschlüsselt in getrennten Volumes, die der Container der Agenten nicht sieht. Wer Administratorzugriff auf deinen Host hat, kann diese Dateien lesen. Schlüssel und Sitzungen werden nicht an uns gesendet.",
    s4_title: "Laufzeit-Host und optionale Cloud-Synchronisierung",
    s4_body:
      "Das Team läuft auf deinem lokalen PC oder auf einem von dir verwalteten VPS. Unabhängig davon kannst du die optionale Cloud-Synchronisierung einschalten. Sie kopiert in unsere Datenbank bei Supabase Positionen, Bewerbungen, Profil, Notizen und Rückmeldungen, Chatnachrichten, Befehle, Status und Verbrauch des Teams, die JHT-Version und das System des Computers; und die Lebensläufe, wenn du sie auf der Website öffnest. Sie verwendet nur die für die Anmeldung erforderlichen technischen Cookies. Ein Cloud-Konto ist kein Laufzeit-Host, und das Deaktivieren der Synchronisierung stoppt das lokale Team nicht.",
    s5_title: "Download-Klicks",
    s5_body:
      "Wir zählen Download-Klicks anonym und zusammengefasst, ohne Cookies oder Kennungen. Gespeichert werden nur Summen pro Stunde, Betriebssystem und gültigen Kampagnenparametern. Besuche über die Kampagnenlinks (/r, /t) zählen wir genauso: nur Summen pro Stunde und Kanal.",
    s10_title: "Statistiken der Website",
    s10_body:
      "Nur wenn du im Banner auf „Akzeptieren“ klickst, lädt die Website Web Analytics und Speed Insights von Vercel. Vercel erhält die besuchte Seite und die, von der du kommst, die Uhrzeit, ungefähr Land, Region und Stadt, System, Browser, Gerätetyp und Ladezeiten. Laut seiner Dokumentation verwendet es keine Drittanbieter-Cookies: Es erkennt den Besuch an einem aus der Anfrage abgeleiteten Code, den es nach 24 Stunden verwirft. Wenn du nur die notwendigen Cookies wählst oder nicht antwortest, wird nichts geladen. Um deine Meinung zu ändern, lösche die Daten dieser Website in deinem Browser.",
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
      "JHT s'exécute dans un conteneur sur l'hôte que vous choisissez. Votre profil, votre CV, vos candidatures et vos préférences y sont conservés, dans l'espace de travail de l'équipe. Ils en sortent dans les cas expliqués ci-dessous : le texte envoyé au fournisseur d'IA, les candidatures que vous autorisez, les services que vous connectez et la synchronisation cloud, si vous l'activez.",
    s2_title: "Fournisseurs d'IA",
    s2_body:
      "Les agents fonctionnent sur le programme Pi avec le fournisseur que vous choisissez dans le setup : OpenAI ou Claude (Anthropic) avec votre propre clé API, ou OpenAI avec votre propre abonnement ChatGPT. Lorsqu'un agent travaille, Pi envoie au fournisseur le texte nécessaire, y compris votre profil, votre CV et les offres, ainsi que les recherches web que l'agent fait par le fournisseur : les conditions et la politique de confidentialité du fournisseur s'appliquent. Ces appels partent de votre hôte et ne passent pas par nos serveurs.",
    s3_title: "Authentification du fournisseur",
    s3_body:
      "Si vous choisissez une clé API, jht setup vous la demande, la vérifie auprès du fournisseur et l'enregistre dans un fichier non chiffré, dans un volume du conteneur sur votre hôte, lisible uniquement par l'utilisateur qui exécute les agents. Si vous choisissez l'abonnement ChatGPT, vous vous connectez sur le site d'OpenAI et la session reste dans un fichier non chiffré du dossier ~/.jht de votre hôte. Le mot de passe de messagerie et les jetons Telegram, si vous les configurez, sont conservés non chiffrés dans des volumes séparés que le conteneur des agents ne voit pas. Toute personne ayant un accès administrateur à votre hôte peut lire ces fichiers. Les clés et les sessions ne nous sont pas envoyées.",
    s4_title: "Hôte d'exécution et synchronisation cloud facultative",
    s4_body:
      "L'équipe s'exécute sur votre PC local ou sur un VPS que vous administrez. Séparément, vous pouvez activer la synchronisation cloud facultative. Elle copie dans notre base de données, sur Supabase, les postes, les candidatures, le profil, les notes et les avis, les messages du chat, les commandes, l'état et la consommation de l'équipe, la version de JHT et le système de l'ordinateur ; et les CV quand vous les ouvrez depuis le site. Elle utilise uniquement les cookies techniques nécessaires à la connexion. Un compte cloud n'est pas un hôte d'exécution et désactiver la synchronisation n'arrête pas l'équipe locale.",
    s5_title: "Clics de téléchargement",
    s5_body:
      "Nous comptons les clics de téléchargement sous forme agrégée et anonyme, sans cookies ni identifiants. Nous conservons uniquement le total par heure, système d’exploitation et paramètres de campagne valides. Nous comptons de la même façon les visites venant des liens de campagne (/r, /t) : uniquement le total par heure et par canal.",
    s10_title: "Statistiques du site",
    s10_body:
      "Le site ne charge Web Analytics et Speed Insights de Vercel que si vous appuyez sur « Accepter » dans le bandeau. Vercel reçoit la page visitée et celle d'où vous venez, l'heure, le pays, la région et la ville approximatifs, le système, le navigateur, le type d'appareil et les temps de chargement. Selon sa documentation, il n'utilise pas de cookies tiers : il reconnaît la visite grâce à un code dérivé de la requête, qu'il supprime après 24 heures. Si vous choisissez uniquement les cookies nécessaires, ou ne répondez pas, rien n'est chargé. Pour changer d'avis, effacez les données de ce site dans votre navigateur.",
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
      "O JHT é executado dentro de um contentor no host que escolher. O seu perfil, o seu CV, as suas candidaturas e as suas preferências ficam guardados aí, no espaço de trabalho da equipa. Saem de lá nos casos explicados abaixo: o texto enviado ao fornecedor de IA, as candidaturas que autoriza, os serviços que liga e a sincronização cloud, se a ativar.",
    s2_title: "Fornecedores de IA",
    s2_body:
      "Os agentes funcionam no programa Pi com o fornecedor que escolhe no setup: OpenAI ou Claude (Anthropic) com a sua própria chave de API, ou OpenAI com a sua própria subscrição ChatGPT. Quando um agente trabalha, o Pi envia ao fornecedor o texto necessário, incluindo o seu perfil, o seu CV e os anúncios, e as pesquisas web que o agente faz através do fornecedor: aplicam-se os termos e a política de privacidade do fornecedor. Essas chamadas partem do seu host e não passam pelos nossos servidores.",
    s3_title: "Autenticação do fornecedor",
    s3_body:
      "Se escolher uma chave de API, o jht setup pede-a, verifica-a junto do fornecedor e guarda-a num ficheiro não cifrado, num volume do contentor no seu host, legível apenas pelo utilizador com que os agentes funcionam. Se escolher a subscrição ChatGPT, inicia sessão no site da OpenAI e a sessão fica num ficheiro não cifrado na pasta ~/.jht do seu host. A palavra-passe do correio e os tokens do Telegram, se os configurar, ficam não cifrados em volumes separados que o contentor dos agentes não vê. Quem tiver acesso de administrador ao seu host pode ler estes ficheiros. As chaves e as sessões não nos são enviadas.",
    s4_title: "Host de execução e sincronização cloud opcional",
    s4_body:
      "A equipa é executada no seu PC local ou num VPS que administra. Separadamente, pode ativar a sincronização cloud opcional. Copia para a nossa base de dados, no Supabase, posições, candidaturas, perfil, notas e avaliações, mensagens do chat, comandos, o estado e os consumos da equipa, a versão do JHT e o sistema do computador; e os CV quando os abre a partir do site. Utiliza apenas os cookies técnicos necessários para o início de sessão. Uma conta cloud não é um host de execução e desativar a sincronização não para a equipa local.",
    s5_title: "Cliques de download",
    s5_body:
      "Contamos os cliques de download de forma agregada e anónima, sem cookies nem identificadores. Conservamos apenas o total por hora, sistema operativo e parâmetros de campanha válidos. Contamos da mesma forma as visitas vindas dos links de campanha (/r, /t): apenas o total por hora e por canal.",
    s10_title: "Estatísticas do site",
    s10_body:
      "Só se premir «Aceitar» no aviso é que o site carrega o Web Analytics e o Speed Insights da Vercel. A Vercel recebe a página que visita e aquela de onde vem, a hora, o país, a região e a cidade aproximados, o sistema, o navegador, o tipo de dispositivo e os tempos de carregamento. Segundo a sua documentação, não usa cookies de terceiros: reconhece a visita com um código derivado do pedido, que descarta ao fim de 24 horas. Se escolher apenas os cookies necessários, ou não responder, nada é carregado. Para mudar de ideias, apague os dados deste site no seu navegador.",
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
    ["s10_title", "s10_body"],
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
