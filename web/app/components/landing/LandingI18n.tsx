"use client";

import {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
  lazy,
  Suspense,
  type ReactNode,
} from "react";

import { es } from "./i18n/es";
import { fr } from "./i18n/fr";
import { de } from "./i18n/de";
import { pt } from "./i18n/pt";

const CookieConsent = lazy(() => import("./CookieConsent"));

export type Lang = "it" | "en" | "es" | "fr" | "de" | "pt" | "hu";

// Overlay per le lingue aggiunte sopra la base it/en/hu. La risoluzione in
// t(): overlay[lang][key] → base[key][lang] → base[key].en (fallback EN).
const overlays: Partial<Record<Lang, Record<string, string>>> = {
  es,
  fr,
  de,
  pt,
};

export const SUPPORTED_LANGS: Lang[] = [
  "it",
  "en",
  "es",
  "fr",
  "de",
  "pt",
  "hu",
];

const STORAGE_KEY = "jht-lang";

function getSavedLang(): Lang {
  if (typeof window === "undefined") return "en";
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved && (SUPPORTED_LANGS as string[]).includes(saved)) {
    return saved as Lang;
  }
  return "en";
}

const translations = {
  // Nav
  nav_home: { it: "Home", en: "Home", hu: "Home" },
  nav_github: { it: "GitHub", en: "GitHub", hu: "GitHub" },
  nav_download: { it: "Installa", en: "Download", hu: "Telepítés" },
  nav_run: { it: "Come si avvia", en: "How to run it", hu: "Hogyan indítható" },
  nav_team: { it: "Team", en: "Team", hu: "Csapat" },
  nav_pricing: { it: "Prezzi", en: "Pricing", hu: "Árak" },
  nav_case_studies: {
    it: "Studies",
    en: "Studies",
    hu: "Studies",
  },
  nav_project: { it: "Il progetto", en: "Project", hu: "Projekt" },
  nav_get_started: {
    it: "Inizia",
    en: "Get started",
    hu: "Első lépések",
  },
  nav_login: { it: "Accedi", en: "Sign in", hu: "Bejelentkezés" },

  // Hero
  hero_badge: { it: "beta pubblica", en: "public beta", hu: "nyilvános béta" },
  hero_desc_short: {
    it: "Una squadra di agenti AI autonomi per la tua ricerca di lavoro.",
    en: "An autonomous AI agent team for your job search.",
    hu: "Autonóm AI-ügynökök csapata az álláskeresésedhez.",
  },
  home_intro: {
    it: "Job Hunter Team è una squadra di agenti AI autonomi che cercano lavoro per te, di continuo. Ogni agente è uno specialista: c'è chi individua le offerte, chi le analizza nel dettaglio e chi assegna a ciascuna un punteggio, in base a quanto è vicina a ciò che conta davvero per te. Su tua richiesta preparano anche il CV per candidarti. Un agente dedicato ti aiuta inoltre a orientarti nel mercato del lavoro e ad avvicinarti al ruolo che desideri. Osservare il mercato è un uso completo del prodotto. La direzione la dai tu e l'ultima parola resta sempre tua; il resto lo porta avanti il team, in privato, sulla tua macchina.",
    en: "Job Hunter Team is a team of autonomous AI agents that hunt for jobs for you, around the clock. Each agent is a specialist: one finds the openings, one analyzes them in detail, and one gives each a score based on how close it is to what truly matters to you. On request, they also prepare your CV so you can apply. A dedicated agent can also help you get your bearings in the job market and move closer to the role you want. Observing the market is a complete use of the product. You set the direction and the final word is always yours; the rest is carried forward by the team, privately, on your own machine.",
    hu: "A Job Hunter Team autonóm AI-ügynökök csapata, amely folyamatosan állást keres neked. Minden ügynök szakember: az egyik megtalálja az ajánlatokat, egy másik részletesen elemzi őket, egy pedig pontszámot ad mindegyiknek aszerint, mennyire áll közel ahhoz, ami igazán számít neked. Kérésedre az önéletrajzot is elkészítik a jelentkezéshez. Egy dedikált ügynök a munkaerőpiacon való tájékozódásban és a kívánt szerep felé vezető úton is segít. A piac megfigyelése a termék teljes értékű használata. Az irányt te adod meg, és a végső szó mindig a tiéd; a többit a csapat viszi tovább, privát módon, a saját gépeden.",
  },

  // CTA
  cta_title_1: {
    it: "Pronto a rivoluzionare",
    en: "Ready to revolutionize",
    hu: "Készen állsz a forradalomra",
  },
  cta_title_2: {
    it: "la tua ricerca lavoro?",
    en: "your job search?",
    hu: "az álláskeresésedben?",
  },
  cta_button: {
    it: "Inizia",
    en: "Get started",
    hu: "Kezdés",
  },

  // Footer
  footer_brand_desc: {
    it: "Una squadra di agenti AI autonomi che cercano lavoro per te. Open source. I tuoi dati restano sul tuo computer; i testi che gli agenti elaborano vanno al fornitore del modello (Z.ai per GLM, Moonshot per Kimi, OpenAI per OpenAI, Anthropic per Claude).",
    en: "A team of autonomous AI agents that job-hunts for you. Open source. Your data stays on your computer; the texts the agents work on go to the model's provider (Z.ai for GLM, Moonshot for Kimi, OpenAI for OpenAI, Anthropic for Claude).",
    hu: "Autonóm AI-ügynökök csapata, amely állást keres helyetted. Nyílt forráskódú. Az adataid a gépeden maradnak; az ügynökök által feldolgozott szövegek a modell szolgáltatójához kerülnek (GLM esetén a Z.ai-hoz, Kimi esetén a Moonshothoz, OpenAI esetén az OpenAI-hoz, Claude esetén az Anthropichoz).",
  },
  footer_product: { it: "Prodotto", en: "Product", hu: "Termék" },
  footer_stats: { it: "Progetto", en: "Project", hu: "Projekt" },
  footer_resources: { it: "Risorse", en: "Resources", hu: "Források" },
  footer_credits: { it: "Crediti", en: "Credits", hu: "Kreditek" },
  footer_contacts: { it: "Contatti", en: "Contacts", hu: "Kapcsolat" },
  footer_instagram_aria: {
    it: "Job Hunter Team su Instagram",
    en: "Job Hunter Team on Instagram",
    hu: "Job Hunter Team az Instagramon",
  },
  footer_tiktok_aria: {
    it: "Job Hunter Team su TikTok",
    en: "Job Hunter Team on TikTok",
    hu: "Job Hunter Team a TikTokon",
  },
  nav_contact: {
    it: "Contatti",
    en: "Contact",
    hu: "Kapcsolat",
  },
  footer_bug: {
    it: "Segnala un bug",
    en: "Report a bug",
    hu: "Hiba jelentése",
  },
  footer_privacy: {
    it: "Privacy Policy",
    en: "Privacy Policy",
    hu: "Adatvédelmi Irányelvek",
  },
  footer_terms: {
    it: "Termini di Servizio",
    en: "Terms of Service",
    hu: "Szolgáltatási Feltételek",
  },
  footer_copyright: {
    it: "Open Source sotto licenza MIT",
    en: "Open Source under MIT License",
    hu: "Nyílt forráskód MIT licenc alatt",
  },
  video_play_label: {
    it: "Riproduci il video",
    en: "Play the video",
    hu: "Videó lejátszása",
  },
  theme_system: { it: "sistema", en: "system", hu: "rendszer" },
  theme_dark: { it: "notte", en: "night", hu: "éjszaka" },
  theme_light: { it: "giorno", en: "day", hu: "nappal" },

  // Download page
  dl_desc: {
    it: "Installa la CLI per configurare e seguire il tuo team: nella 0.4.0 il team si guida dal terminale, l'app desktop non è nella versione.",
    en: "Install the CLI to set up and follow your team: in 0.4.0 the team is driven from the terminal, the desktop app is not in this version.",
    hu: "Telepítsd a CLI-t a csapat beállításához és követéséhez: a 0.4.0-ban a csapatot a terminálból irányítod, az asztali alkalmazás nincs ebben a verzióban.",
  },
  dl_back: { it: "← Indietro", en: "← Back", hu: "← Vissza" },
  dl_title_1: {
    it: "Configura il tuo team",
    en: "Set up your team",
    hu: "Állítsd be a csapatod",
  },
  dl_title_2: {
    it: "sul tuo PC",
    en: "on your computer",
    hu: "a számítógépeden",
  },
  dl_copy_cmd: {
    it: "Copia comando",
    en: "Copy command",
    hu: "Parancs másolása",
  },
  dl_mode_desktop_title: { it: "Desktop", en: "Desktop", hu: "Asztali" },
  dl_mode_terminal_title: { it: "CLI", en: "CLI", hu: "CLI" },
  dl_mode_prompt_title: { it: "Prompt", en: "Prompt", hu: "Prompt" },
  dl_prompt_intro: {
    it: "Non vuoi occupartene tu? Copia questo prompt e dallo al tuo assistente AI: legge la documentazione, sceglie con te la strada e installa il team su questo computer.",
    en: "Would rather not do it yourself? Copy this prompt and hand it to your AI assistant: it reads the documentation, picks the route with you and installs the team on this computer.",
    hu: "Nem szeretnél magad bajlódni vele? Másold ki ezt a promptot, és add oda az AI-asszisztensednek: elolvassa a dokumentációt, veled együtt választ utat, és feltelepíti a csapatot erre a gépre.",
  },
  dl_copy_prompt: {
    it: "Copia prompt",
    en: "Copy prompt",
    hu: "Prompt másolása",
  },
  dl_prompt_note: {
    it: "Funziona con qualsiasi assistente che sappia usare il terminale.",
    en: "Works with any assistant that can use the terminal.",
    hu: "Bármelyik asszisztenssel működik, amelyik tudja használni a terminált.",
  },
  dl_desktop_beta_desc: {
    it: "L'app desktop è l'ufficio dove vedi il team lavorare. È in beta: la usiamo tutti i giorni, ma cambia spesso. Se preferisci una strada più collaudata, resta la CLI.",
    en: "The desktop app is the office where you watch the team work. It is in beta: we use it daily, but it changes often. If you prefer a more settled path, the CLI is still there.",
    hu: "Az asztali app az iroda, ahol a csapatot dolgozni látod. Bétában van: naponta használjuk, de gyakran változik. Ha kiforrottabb utat szeretnél, a CLI továbbra is elérhető.",
  },
  dl_desktop_beta_badge: {
    it: "Beta",
    en: "Beta",
    hu: "Béta",
  },
  dl_windows_portable_label: {
    it: "Windows: l'installer è la scelta consigliata.",
    en: "Windows: the installer is the recommended choice.",
    hu: "Windows: a telepítő az ajánlott választás.",
  },
  dl_windows_portable_link: {
    it: "Scarica invece la versione portabile",
    en: "Download the portable build instead",
    hu: "Helyette a hordozható verzió letöltése",
  },
  dl_desktop_unsigned_note: {
    it: "Su macOS il DMG è firmato e notarizzato. Per Linux in questa versione non c'è l'app desktop: usa il terminale (install.sh).",
    en: "On macOS the DMG is signed and notarized. There is no desktop app for Linux in this version: use the terminal (install.sh).",
    hu: "macOS-en a DMG aláírt és notarizált. Linuxra ebben a verzióban nincs asztali app: használd a terminált (install.sh).",
  },
  dl_mac_apple_silicon_only: {
    it: "Solo Mac con Apple silicon (M1 e successivi). I Mac Intel non sono supportati nella 0.4.",
    en: "Only Macs with Apple silicon (M1 and later). Intel Macs are not supported in 0.4.",
    hu: "Csak Apple silicon-os Mac-ekhez (M1 és újabb). Az Intel-es Mac-ek a 0.4-ben nem támogatottak.",
  },
  dl_windows_not_in_version: {
    it: "Non in questa versione",
    en: "Not in this version",
    hu: "Nem ebben a verzióban",
  },
  dl_windows_cli_preview: {
    it: "Per ora la 0.4.0 si installa da zero solo su Linux. Su Mac e Windows l'installer lo dice e si ferma senza cambiare niente; un Job Hunter Team che hai già lì resta com'è, e puoi continuare a usarlo.",
    en: "For now 0.4.0 installs from scratch on Linux only. On a Mac and on Windows the installer says so and stops without changing anything; a Job Hunter Team you already have there stays as it is, and you can keep using it.",
    hu: "A 0.4.0 egyelőre csak Linuxra telepíthető újonnan. Macen és Windowson a telepítő ezt jelzi, és leáll anélkül, hogy bármit változtatna; az ott már meglévő Job Hunter Team úgy marad, ahogy van, és tovább használhatod.",
  },
  dl_help_text: {
    it: "Hai installato la CLI?",
    en: "Installed the CLI?",
    hu: "Telepítetted a CLI-t?",
  },
  dl_help_link: {
    it: "Segui la configurazione passo passo",
    en: "Follow the step-by-step setup",
    hu: "Kövesd a beállítást lépésről lépésre",
  },

  // ─── Login page (LandingClient) ───────────────────────────────────
  login_save_progress: {
    it: "Accedi per salvare i tuoi progressi",
    en: "Sign in to save your progress",
    hu: "Jelentkezz be a haladásod mentéséhez",
  },
  login_auth_failed: {
    it: "Autenticazione fallita.",
    en: "Authentication failed.",
    hu: "A hitelesítés sikertelen.",
  },
  login_config_missing: {
    it: "Configurazione mancante.",
    en: "Configuration missing.",
    hu: "Hiányzó konfiguráció.",
  },
  login_with_google: {
    it: "Accedi con Google",
    en: "Login with Google",
    hu: "Bejelentkezés Google-lel",
  },
  login_with_github: {
    it: "Accedi con GitHub",
    en: "Login with GitHub",
    hu: "Bejelentkezés GitHub-bal",
  },
  back: { it: "Indietro", en: "Back", hu: "Vissza" },

  // ─── Aria-labels (scroll / nav / cookie) ──────────────────────────
  scroll_to_top: {
    it: "Torna in cima",
    en: "Back to top",
    hu: "Vissza a tetejére",
  },
  nav_main: {
    it: "Navigazione principale",
    en: "Main navigation",
    hu: "Fő navigáció",
  },
  nav_menu: { it: "Menu", en: "Menu", hu: "Menü" },
  nav_language: {
    it: "Lingua: {label}",
    en: "Language: {label}",
    hu: "Nyelv: {label}",
  },
  cookie_consent: {
    it: "Consenso ai cookie",
    en: "Cookie consent",
    hu: "Cookie hozzájárulás",
  },

  // ─── CTA / Footer aria-labels (LandingCTA) ────────────────────────
  cta_section_aria: {
    it: "Inizia ora",
    en: "Get started",
    hu: "Kezdés",
  },
  theme_aria: { it: "Tema", en: "Theme", hu: "Téma" },
  footer_aria: {
    it: "Footer Job Hunter Team",
    en: "Job Hunter Team footer",
    hu: "Job Hunter Team lábléc",
  },
  footer_links_aria: {
    it: "Link footer",
    en: "Footer links",
    hu: "Lábléc hivatkozások",
  },

  // ─── LandingHome: sezioni ─────────────────────────────────────────
  // (l'alt dell'hero ora vive in LandingGlobe.i18n.ts col globo)
  home_team_alt: {
    it: "Tre agenti del team a figura intera: lo Scout con la lente, l'Analista in camice, lo Scrittore con la penna d'oca — tutti con gli occhiali da sole.",
    en: "Three full-body team agents: the Scout with a magnifying glass, the Analyst in a lab coat, the Writer with a quill pen — all wearing sunglasses.",
    hu: "Három teljes alakos csapatügynök: a Scout nagyítóval, az Analista fehér köpenyben, az Író lúdtollal — mind napszemüvegben.",
  },
  home_setup_alt: {
    it: "Un laptop da cui esce un cono di luce blu che si apre fino a un cubo di vetro luminoso: dentro c'è l'ufficio del team al lavoro.",
    en: "A laptop emitting a blue cone of light that opens into a glowing glass cube: inside is the team's office at work.",
    hu: "Egy laptop, amelyből kék fénykúp árad, és egy világító üvegkockává nyílik: belül a csapat irodája dolgozik.",
  },
  home_pricing_alt: {
    it: "Un lucchetto aperto circondato da poche monete, una verde luminosa: la piattaforma è gratuita e open source, paghi solo il provider AI.",
    en: "An open padlock surrounded by a few coins, one glowing green: the platform is free and open source, you only pay the AI provider.",
    hu: "Egy nyitott lakat néhány érmével körülvéve, egy zölden világít: a platform ingyenes és nyílt forráskódú, csak az AI-szolgáltatót fizeted.",
  },

  home_team_kicker: { it: "Il team", en: "The team", hu: "A csapat" },
  home_team_title: {
    it: "Una squadra, non un singolo bot",
    en: "A team, not a single bot",
    hu: "Egy csapat, nem egyetlen bot",
  },
  home_team_body: {
    it: "Un solo chatbot deve fare tutto da sé e non eccelle in niente. Una squadra no: ogni agente ha un compito preciso e lo porta a fondo, e il lavoro di ciascuno passa al vaglio di quello successivo. Così ogni fase è curata da chi la sa fare meglio, e quello che arriva a te è già stato controllato più volte.",
    en: "A single chatbot spreads itself thin and masters nothing. Here every agent has one job and goes deep — and nothing one produces goes unchecked: each step is reviewed by the next. The focus of a specialist at every stage, not one generalist cutting corners.",
    hu: "Egyetlen chatbotnak mindent magának kell csinálnia, és semmiben sem jeleskedik. Egy csapatnál ez másképp van: minden ügynöknek egy pontos feladata van, amelyet alaposan elvégez, és mindegyikük munkáját a következő ellenőrzi. Így minden szakaszt az gondoz, aki a legjobban ért hozzá, és ami hozzád eljut, azt már többször ellenőrizték.",
  },
  home_team_cta: {
    it: "Scopri il team →",
    en: "Meet the team →",
    hu: "Ismerd meg a csapatot →",
  },
  home_setup_kicker: { it: "Avvialo", en: "Run it", hu: "Indítsd el" },
  home_setup_title: {
    it: "Come vuoi, dove vuoi",
    en: "However and wherever you want",
    hu: "Ahogy és ahol szeretnéd",
  },
  home_setup_body: {
    it: "Inizia sul PC locale: è il percorso completo più semplice e il team lavora finché PC, runtime dei container e rete sono disponibili. Se vuoi continuità anche a PC spento, puoi usare una VPS che fornisci e amministri tu. La sincronizzazione web è facoltativa e non decide dove gira il team.",
    en: "Start on your Local PC: it is the simplest complete path, and the team works while the PC, the container runtime, and network are available. For continuity while that PC is off, you can use a VPS that you provide and administer. Web sync is optional and does not decide where the team runs.",
    hu: "Kezdd a helyi PC-den: ez a legegyszerűbb teljes útvonal, és a csapat addig dolgozik, amíg a PC, a konténer-futtatókörnyezet és a hálózat elérhető. Ha kikapcsolt PC mellett is folytonosságot szeretnél, használhatsz egy általad biztosított és felügyelt VPS-t. A webes szinkronizálás opcionális, és nem határozza meg, hol fut a csapat.",
  },
  home_setup_cta: {
    it: "Come si avvia →",
    en: "How to run it →",
    hu: "Hogyan indítsd el →",
  },
  home_pricing_kicker: { it: "Prezzi", en: "Pricing", hu: "Árak" },
  home_pricing_title: {
    it: "Open source. La piattaforma è gratis.",
    en: "Open source. The platform is free.",
    hu: "Nyílt forráskód. A platform ingyenes.",
  },
  home_pricing_body: {
    it: "Job Hunter Team non si paga. L'unico costo è l'abbonamento al provider AI che scegli — da circa €40 al mese — oppure nulla, se un domani userai modelli locali e pagherai solo l'elettricità.",
    en: "Job Hunter Team is free. The only cost is the subscription to the AI provider you choose — from about €40 a month — or nothing, if one day you use local models and pay only for electricity.",
    hu: "A Job Hunter Team ingyenes. Az egyetlen költség az általad választott AI szolgáltató előfizetése — körülbelül €40-tól havonta — vagy semmi, ha egy nap helyi modelleket használsz és csak az áramért fizetsz.",
  },
  home_pricing_cta: {
    it: "Vedi i costi →",
    en: "See the costs →",
    hu: "Lásd a költségeket →",
  },
} as const;

type StringKeys = {
  [K in keyof typeof translations]: (typeof translations)[K]["it"] extends string
    ? K
    : never;
}[keyof typeof translations];
interface I18nCtx {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: StringKeys) => string;
}

const LandingI18nContext = createContext<I18nCtx>({
  lang: "en",
  setLang: () => {},
  t: (key) => translations[key].en as string,
});

export function useLandingI18n() {
  return useContext(LandingI18nContext);
}

export function LandingI18nProvider({ children }: { children: ReactNode }) {
  // Inizializza sempre con 'en' per evitare hydration mismatch
  // Dopo il mount, legge il localStorage
  const [lang, setLangState] = useState<Lang>("en");

  useEffect(() => {
    const saved = getSavedLang();
    setLangState(saved);
    fetch("/api/i18n", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ locale: saved }),
    }).catch(() => {
      /* best effort */
    });
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    localStorage.setItem(STORAGE_KEY, l);
    fetch("/api/i18n", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ locale: l }),
    }).catch(() => {
      /* best effort */
    });
  }, []);

  const t = useCallback(
    (key: StringKeys) => {
      // Overlay lingua → base[lang] → fallback su `en`.
      const o = overlays[lang]?.[key];
      if (o) return o;
      const entry = translations[key] as Record<string, string>;
      return entry[lang] ?? entry.en;
    },
    [lang],
  );

  return (
    <LandingI18nContext.Provider value={{ lang, setLang, t }}>
      {children}
      <Suspense>
        <CookieConsent />
      </Suspense>
    </LandingI18nContext.Provider>
  );
}
