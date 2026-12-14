// Dizionario di `page.tsx`.
//
// Le chiavi sono LOCALI a questa guida: lo stesso nome può valere tutt'altro
// altrove, quindi non vanno accorpate in un dizionario comune. Il tipo su
// `T` fa pretendere al compilatore ogni lingua dichiarata: una voce a cui
// ne manca una non compila, invece di mostrare l'inglese all'utente
// sbagliato.
import type { Locale } from "@/i18n/config";

export type Copy = {
  title: string;
  tagline: string;
  intro: string;
  whichProvider: string;
  whichProviderP: string;
  connectIt: string;
  connectP1: string;
  connectP2: string;
  step3: string;
  neverLeavesStrong: string;
  neverLeavesRest: string;
  coming: string;
  apiKeyOpenai: string;
  apiKeyClaude: string;
  apiKeyP1: string;
  apiKeyP2: string;
};

export const T: Record<Locale, Copy> = {
  en: {
    title: "Connect your AI provider",
    tagline:
      "The provider is the team's brain — and the only thing you pay for",
    intro:
      "The platform is free and open source. The intelligence behind the agents comes from an LLM provider you choose and sign into. This page connects it.",
    whichProvider: "🤔 Which provider?",
    whichProviderP:
      "In 0.4.0 the team runs on OpenAI or Claude (Anthropic), on the Pi harness: with an API key, or, for OpenAI, with a ChatGPT subscription. GLM and Kimi are paused, and the Codex CLI is not in this version.",
    connectIt: "🔌 Connect it",
    connectP1:
      "The setup wizard asks which provider and for its API key, checks it and keeps it in a private folder of the container. If you ran",
    connectP2: "you're done. To do it again, or without questions:",
    step3: "✅ Verify",
    neverLeavesStrong: "What never leaves your machine:",
    neverLeavesRest:
      "provider credentials live inside your container. We never see them, and they're never pushed to the cloud or to git.",
    apiKeyP1:
      "The agents run on the Pi harness. Give the key from a file or from stdin, never on the command line (it would stay in your shell history):",
    apiKeyP2:
      "An API key has no usage window: only a limit stops the spending. The guided jht setup proposes 10 USD a day; change it later with jht budget set --daily-usd 10; at the ceiling the team pauses and nothing is lost.",
    coming: "Codex — not in this version.",
    apiKeyOpenai:
      "— with an API key, paid per call, or with a ChatGPT subscription: jht setup asks which, then checks the key (typed hidden) or opens the sign-in.",
    apiKeyClaude:
      "(Anthropic) — with an API key, paid per call; jht setup asks for it (typed hidden) and checks it with Anthropic.",
  },
  it: {
    title: "Collega il tuo provider AI",
    tagline: "Il provider è il cervello del team — e l'unica cosa che paghi",
    intro:
      "La piattaforma è gratuita e open source. L'intelligenza dietro gli agenti viene da un provider LLM che scegli e a cui accedi. Questa pagina lo collega.",
    whichProvider: "🤔 Quale provider?",
    whichProviderP:
      "Nella 0.4.0 il team gira su OpenAI o Claude (Anthropic), sull'harness Pi: con una chiave API oppure, per OpenAI, con un abbonamento ChatGPT. GLM e Kimi sono in pausa, e la CLI Codex non è in questa versione.",
    connectIt: "🔌 Collegalo",
    connectP1:
      "Il setup guidato chiede quale provider e la sua chiave API, la controlla e la tiene in una cartella privata del container. Se hai lanciato",
    connectP2: "hai finito. Per rifarlo, o senza domande:",
    step3: "✅ Verifica",
    neverLeavesStrong: "Cosa non lascia mai la tua macchina:",
    neverLeavesRest:
      "le credenziali del provider vivono dentro il tuo container. Noi non le vediamo mai e non vengono mai inviate al cloud o a git.",
    apiKeyP1:
      "Gli agenti girano sull'harness Pi. Dai la chiave da un file o da stdin, mai sulla riga di comando (resterebbe nella cronologia della shell):",
    apiKeyP2:
      "Una chiave API non ha una finestra d'uso: la spesa la ferma solo un limite. Il jht setup guidato propone 10 USD al giorno; per cambiarlo dopo: jht budget set --daily-usd 10; al tetto la squadra si mette in pausa e non si perde niente.",
    coming: "Codex — non in questa versione.",
    apiKeyOpenai:
      "— con una chiave API, a consumo, o con un abbonamento ChatGPT: jht setup chiede quale, poi controlla la chiave (scritta nascosta) o apre l'accesso.",
    apiKeyClaude:
      "(Anthropic) — con una chiave API, a consumo; jht setup la chiede (scritta nascosta) e la controlla con Anthropic.",
  },
  es: {
    title: "Conecta tu proveedor de IA",
    tagline: "El proveedor es el cerebro del equipo — y lo único que pagas",
    intro:
      "La plataforma es gratuita y de código abierto. La inteligencia detrás de los agentes proviene de un proveedor de LLM que eliges y en el que inicias sesión. Esta página lo conecta.",
    whichProvider: "🤔 ¿Qué proveedor?",
    whichProviderP:
      "En la 0.4.0 el equipo funciona con OpenAI o Claude (Anthropic), sobre el harness Pi: con una clave de API o, para OpenAI, con una suscripción a ChatGPT. GLM y Kimi están en pausa, y la CLI de Codex no está en esta versión.",
    connectIt: "🔌 Conéctalo",
    connectP1:
      "El asistente de configuración pregunta qué proveedor y pide su clave de API, la comprueba y la guarda en una carpeta privada del contenedor. Si ejecutaste",
    connectP2: "ya está. Para repetirlo, o sin preguntas:",
    step3: "✅ Comprueba",
    neverLeavesStrong: "Lo que nunca sale de tu máquina:",
    neverLeavesRest:
      "las credenciales del proveedor viven dentro de tu contenedor. Nunca las vemos y nunca se envían a la nube ni a git.",
    apiKeyP1:
      "Los agentes funcionan en el harness Pi. Da la clave desde un archivo o desde stdin, nunca en la línea de comandos (quedaría en el historial de la shell):",
    apiKeyP2:
      "Una clave de API no tiene ventana de uso: solo un límite detiene el gasto. El jht setup guiado propone 10 USD al día; para cambiarlo después: jht budget set --daily-usd 10; al llegar al tope el equipo se pausa y no se pierde nada.",
    coming: "Codex — no está en esta versión.",
    apiKeyOpenai:
      "— con una clave de API, de pago por uso, o con una suscripción a ChatGPT: jht setup pregunta cuál y luego comprueba la clave (escrita oculta) o abre el inicio de sesión.",
    apiKeyClaude:
      "(Anthropic) — con una clave de API, de pago por uso; jht setup la pide (escrita oculta) y la comprueba con Anthropic.",
  },
  fr: {
    title: "Connectez votre fournisseur d'IA",
    tagline:
      "Le fournisseur est le cerveau de l'équipe — et la seule chose que vous payez",
    intro:
      "La plateforme est gratuite et open source. L'intelligence derrière les agents provient d'un fournisseur de LLM que vous choisissez et auquel vous vous connectez. Cette page le connecte.",
    whichProvider: "🤔 Quel fournisseur ?",
    whichProviderP:
      "Dans la 0.4.0, l'équipe fonctionne avec OpenAI ou Claude (Anthropic), sur le harness Pi : avec une clé d'API ou, pour OpenAI, avec un abonnement ChatGPT. GLM et Kimi sont en pause, et la CLI Codex n'est pas dans cette version.",
    connectIt: "🔌 Connectez-le",
    connectP1:
      "L'assistant de configuration demande quel fournisseur et sa clé d'API, la vérifie et la garde dans un dossier privé du conteneur. Si vous avez lancé",
    connectP2: "c'est fait. Pour recommencer, ou sans questions :",
    step3: "✅ Vérifier",
    neverLeavesStrong: "Ce qui ne quitte jamais votre machine :",
    neverLeavesRest:
      "les identifiants du fournisseur vivent à l'intérieur de votre conteneur. Nous ne les voyons jamais, et ils ne sont jamais envoyés vers le cloud ni vers git.",
    apiKeyP1:
      "Les agents tournent sur le harness Pi. Donnez la clé depuis un fichier ou depuis stdin, jamais sur la ligne de commande (elle resterait dans l'historique du shell) :",
    apiKeyP2:
      "Une clé d'API n'a pas de fenêtre d'usage : seule une limite arrête la dépense. Le jht setup guidé propose 10 USD par jour ; pour la changer ensuite : jht budget set --daily-usd 10 ; au plafond l'équipe se met en pause et rien n'est perdu.",
    coming: "Codex — pas dans cette version.",
    apiKeyOpenai:
      "— avec une clé d'API, payée à l'usage, ou avec un abonnement ChatGPT : jht setup demande lequel, puis vérifie la clé (saisie masquée) ou ouvre la connexion.",
    apiKeyClaude:
      "(Anthropic) — avec une clé d'API, payée à l'usage ; jht setup la demande (saisie masquée) et la vérifie auprès d'Anthropic.",
  },
  de: {
    title: "Verbinde deinen KI-Anbieter",
    tagline:
      "Der Anbieter ist das Gehirn des Teams — und das Einzige, wofür du zahlst",
    intro:
      "Die Plattform ist kostenlos und Open Source. Die Intelligenz hinter den Agenten stammt von einem LLM-Anbieter, den du auswählst und bei dem du dich anmeldest. Diese Seite verbindet ihn.",
    whichProvider: "🤔 Welcher Anbieter?",
    whichProviderP:
      "In 0.4.0 läuft das Team mit OpenAI oder Claude (Anthropic) auf dem Pi-Harness: mit einem API-Key oder, bei OpenAI, mit einem ChatGPT-Abo. GLM und Kimi sind pausiert, und die Codex-CLI ist nicht in dieser Version.",
    connectIt: "🔌 Verbinde ihn",
    connectP1:
      "Der Einrichtungsassistent fragt nach dem Anbieter und seinem API-Key, prüft ihn und bewahrt ihn in einem privaten Ordner des Containers auf. Wenn du",
    connectP2:
      "ausgeführt hast, bist du fertig. Zum Wiederholen, oder ohne Fragen:",
    step3: "✅ Prüfen",
    neverLeavesStrong: "Was deine Maschine niemals verlässt:",
    neverLeavesRest:
      "die Zugangsdaten des Anbieters bleiben in deinem Container. Wir sehen sie nie, und sie werden niemals in die Cloud oder nach git übertragen.",
    apiKeyP1:
      "Die Agenten laufen auf dem Pi-Harness. Gib den Key aus einer Datei oder über stdin, nie auf der Kommandozeile (er bliebe im Shell-Verlauf):",
    apiKeyP2:
      "Ein API-Key hat kein Nutzungsfenster: nur ein Limit stoppt die Ausgaben. Das geführte jht setup schlägt 10 USD pro Tag vor; später änderst du es mit jht budget set --daily-usd 10; am Limit pausiert das Team, nichts geht verloren.",
    coming: "Codex — nicht in dieser Version.",
    apiKeyOpenai:
      "— mit einem API-Key, pro Aufruf bezahlt, oder mit einem ChatGPT-Abo: jht setup fragt, womit, und prüft dann den Key (verdeckt eingegeben) oder öffnet die Anmeldung.",
    apiKeyClaude:
      "(Anthropic) — mit einem API-Key, pro Aufruf bezahlt; jht setup fragt danach (verdeckt eingegeben) und prüft ihn bei Anthropic.",
  },
  hu: {
    title: "Csatlakoztasd az AI-szolgáltatódat",
    tagline:
      "A szolgáltató a csapat agya — és az egyetlen dolog, amiért fizetsz",
    intro:
      "A platform ingyenes és nyílt forráskódú. Az ügynökök mögötti intelligencia egy LLM-szolgáltatótól származik, amelyet te választasz ki, és amelybe bejelentkezel. Ez az oldal köti össze.",
    whichProvider: "🤔 Melyik szolgáltató?",
    whichProviderP:
      "A 0.4.0-ban a csapat az OpenAI-jal vagy a Claude-dal (Anthropic) fut, a Pi harness-en: API-kulccsal vagy, az OpenAI esetén, ChatGPT-előfizetéssel. A GLM és a Kimi szünetel, a Codex CLI pedig nincs benne ebben a verzióban.",
    connectIt: "🔌 Csatlakoztasd",
    connectP1:
      "A beállító varázsló megkérdezi a szolgáltatót, elkéri az API-kulcsát, ellenőrzi, és a konténer egy privát mappájában tartja. Ha futtattad a",
    connectP2: "parancsot, kész vagy. Újra, vagy kérdések nélkül:",
    step3: "✅ Ellenőrzés",
    neverLeavesStrong: "Ami soha nem hagyja el a gépedet:",
    neverLeavesRest:
      "a szolgáltató hitelesítő adatai a konténereden belül élnek. Mi soha nem látjuk őket, és soha nem kerülnek fel a felhőbe vagy a git-be.",
    apiKeyP1:
      "Az ügynökök a Pi harnessen futnak. A kulcsot fájlból vagy stdinről add meg, soha ne a parancssorban (ott maradna a shell előzményeiben):",
    apiKeyP2:
      "Egy API-kulcsnak nincs használati ablaka: a költést csak egy korlát állítja meg. A lépésenkénti jht setup napi 10 USD-t javasol; később így módosíthatod: jht budget set --daily-usd 10; a plafonnál a csapat szünetel, semmi sem vész el.",
    coming: "Codex — nincs benne ebben a verzióban.",
    apiKeyOpenai:
      "— API-kulccsal, hívásonként fizetve, vagy ChatGPT-előfizetéssel: a jht setup megkérdezi, melyikkel, majd ellenőrzi a kulcsot (rejtett beírással) vagy megnyitja a bejelentkezést.",
    apiKeyClaude:
      "(Anthropic) — API-kulccsal, hívásonként fizetve; a jht setup elkéri (rejtett beírással) és ellenőrzi az Anthropicnál.",
  },
  pt: {
    title: "Conecte o seu provedor de IA",
    tagline: "O provedor é o cérebro da equipe — e a única coisa que você paga",
    intro:
      "A plataforma é gratuita e de código aberto. A inteligência por trás dos agentes vem de um provedor de LLM que você escolhe e no qual faz login. Esta página o conecta.",
    whichProvider: "🤔 Qual provedor?",
    whichProviderP:
      "Na 0.4.0 a equipa funciona com a OpenAI ou o Claude (Anthropic), no harness Pi: com uma chave de API ou, para a OpenAI, com uma subscrição ChatGPT. O GLM e o Kimi estão em pausa, e a CLI Codex não está nesta versão.",
    connectIt: "🔌 Conecte-o",
    connectP1:
      "O assistente de configuração pergunta o fornecedor e pede a sua chave de API, verifica-a e guarda-a numa pasta privada do contentor. Se correste",
    connectP2: "está feito. Para repetir, ou sem perguntas:",
    step3: "✅ Verificar",
    neverLeavesStrong: "O que nunca sai da sua máquina:",
    neverLeavesRest:
      "as credenciais do provedor vivem dentro do seu contêiner. Nós nunca as vemos, e elas nunca são enviadas para a nuvem ou para o git.",
    apiKeyP1:
      "Os agentes rodam no harness Pi. Passe a chave por um arquivo ou por stdin, nunca na linha de comando (ficaria no histórico do shell):",
    apiKeyP2:
      "Uma chave de API não tem janela de uso: só um limite para o gasto. O jht setup guiado propõe 10 USD por dia; para mudá-lo depois: jht budget set --daily-usd 10; no teto a equipe pausa e nada se perde.",
    coming: "Codex — não está nesta versão.",
    apiKeyOpenai:
      "— com uma chave de API, paga por uso, ou com uma subscrição ChatGPT: o jht setup pergunta qual e depois verifica a chave (escrita oculta) ou abre o início de sessão.",
    apiKeyClaude:
      "(Anthropic) — com uma chave de API, paga por uso; o jht setup pede-a (escrita oculta) e verifica-a com a Anthropic.",
  },
};
