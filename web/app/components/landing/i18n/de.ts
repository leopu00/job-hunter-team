// Overlay traduzioni Deutsch (de). Sovrascrive le chiavi presenti sopra la
// base it/en/hu; le chiavi assenti ripiegano automaticamente su `en`.
export const de: Record<string, string> = {
  // Chiavi aggiunte (allineamento i18n)
  home_intro:
    "Job Hunter Team ist ein Team autonomer KI-Agenten, die ununterbrochen für dich nach Arbeit suchen. Jeder Agent ist ein Spezialist: Einer spürt die Stellen auf, einer analysiert sie im Detail und einer vergibt jeder eine Bewertung, je nachdem, wie nah sie an dem ist, was dir wirklich wichtig ist. Auf Wunsch erstellen sie auch den Lebenslauf für deine Bewerbung. Ein eigener Agent hilft dir zudem, dich auf dem Arbeitsmarkt zu orientieren und dich der gewünschten Rolle zu nähern. Den Arbeitsmarkt zu beobachten ist eine vollständige Nutzung des Produkts. Du gibst die Richtung vor und behältst das letzte Wort; den Rest übernimmt das Team, privat, auf deiner eigenen Maschine.",
  theme_system: "System",
  theme_dark: "Nacht",
  theme_light: "Tag",
  nav_run: "Wie man es startet",
  home_pricing_alt:
    "Ein offenes Vorhängeschloss, umgeben von wenigen Münzen, eine leuchtend grün: Die Plattform ist kostenlos und Open Source, du zahlst nur den KI-Anbieter.",
  // Nav
  // Invariati rispetto all'inglese per scelta di prodotto: il marchio
  // usa "Home" e "Studies" in tutte e sette le lingue, italiano
  // compreso. Dichiarati esplicitamente perché il fallback silenzioso
  // non distingue una decisione da una dimenticanza.
  nav_home: "Home",
  nav_case_studies: "Studies",
  nav_team: "Team",
  nav_github: "GitHub",
  nav_download: "Installieren",
  nav_project: "Projekt",
  nav_get_started: "Erste Schritte",
  nav_pricing: "Preise",
  nav_login: "Anmelden",

  // Hero
  hero_badge: "öffentliche Beta",
  hero_desc_short: "Ein autonomes KI-Agententeam für deine Jobsuche.",

  // CTA
  cta_title_1: "Bereit, deine",
  cta_title_2: "Jobsuche zu revolutionieren?",
  cta_button: "Loslegen",

  // Footer
  footer_brand_desc:
    "Ein autonomes KI-Agententeam, das für dich auf Jobsuche geht. Open Source. Deine Daten bleiben auf deinem Computer; die Texte, die die Agenten verarbeiten, gehen an den Anbieter des Modells (Z.ai für GLM, Moonshot für Kimi, OpenAI für OpenAI, Anthropic für Claude).",
  footer_product: "Produkt",
  footer_stats: "Projekt",
  footer_resources: "Ressourcen",
  footer_credits: "Credits",
  footer_contacts: "Kontakt",
  footer_instagram_aria: "Job Hunter Team auf Instagram",
  footer_tiktok_aria: "Job Hunter Team auf TikTok",
  nav_contact: "Kontakt",
  footer_bug: "Fehler melden",
  footer_privacy: "Datenschutz",
  footer_terms: "Nutzungsbedingungen",
  footer_copyright: "Open Source unter MIT-Lizenz",
  video_play_label: "Video abspielen",

  // Download page
  dl_desc:
    "Installiere die CLI, um dein Team einzurichten und zu verfolgen: In 0.4.0 wird das Team über das Terminal gesteuert, die Desktop-App ist nicht in dieser Version.",
  dl_back: "← Zurück",
  dl_title_1: "Richte dein Team ein",
  dl_title_2: "auf deinem PC",
  dl_copy_cmd: "Befehl kopieren",
  dl_mode_desktop_title: "Desktop",
  dl_mode_terminal_title: "CLI",
  dl_mode_prompt_title: "Prompt",
  dl_prompt_intro:
    "Du möchtest dich nicht selbst darum kümmern? Kopiere diesen Prompt und gib ihn deinem KI-Assistenten: Er liest die Dokumentation, wählt mit dir den Weg und installiert das Team auf diesem Rechner.",
  dl_copy_prompt: "Prompt kopieren",
  dl_prompt_note:
    "Funktioniert mit jedem Assistenten, der das Terminal bedienen kann.",
  dl_desktop_beta_desc:
    "Die Desktop-App ist das Büro, in dem du dem Team bei der Arbeit zusiehst. Sie ist in der Beta: wir nutzen sie täglich, aber sie ändert sich häufig. Wer einen gesetzteren Weg bevorzugt, nimmt weiterhin die CLI.",
  dl_desktop_beta_badge: "Beta",
  dl_windows_portable_label:
    "Windows: Das Installationsprogramm wird empfohlen.",
  dl_windows_portable_link: "Stattdessen die portable Version herunterladen",
  dl_desktop_unsigned_note:
    "Unter macOS ist das DMG signiert und notarisiert. Für Linux gibt es in dieser Version keine Desktop-App: nutze das Terminal (install.sh).",
  dl_mac_apple_silicon_only:
    "Nur Macs mit Apple Silicon (M1 und neuer). Intel-Macs werden in 0.4 nicht unterstützt.",
  dl_windows_not_in_version: "Nicht in dieser Version",
  dl_windows_cli_preview:
    "Vorerst lässt sich 0.4.0 nur unter Linux neu installieren. Auf Mac und Windows sagt der Installer das und hält an, ohne etwas zu ändern; ein Job Hunter Team, das du dort schon hast, bleibt, wie es ist, und du kannst es weiter nutzen.",
  dl_help_text: "Hast du die CLI installiert?",
  dl_help_link: "Folge der Einrichtung Schritt für Schritt",

  // Login page (LandingClient)
  login_save_progress: "Melde dich an, um deinen Fortschritt zu speichern",
  login_auth_failed: "Authentifizierung fehlgeschlagen.",
  login_config_missing: "Konfiguration fehlt.",
  login_with_google: "Anmelden mit Google",
  login_with_github: "Anmelden mit GitHub",
  back: "Zurück",

  // Aria-labels
  scroll_to_top: "Nach oben",
  nav_main: "Hauptnavigation",
  nav_menu: "Menü",
  nav_language: "Sprache: {label}",
  cookie_consent: "Cookie-Zustimmung",

  // CTA / Footer aria-labels
  cta_section_aria: "Jetzt starten",
  theme_aria: "Design",
  footer_aria: "Job Hunter Team Fußzeile",
  footer_links_aria: "Fußzeilen-Links",

  // LandingHome: hero alt + Abschnitte
  home_team_alt:
    "Drei Team-Agenten in voller Größe: der Scout mit einer Lupe, der Analyst im Laborkittel, der Schreiber mit einer Federkielfeder — alle mit Sonnenbrille.",
  home_setup_alt:
    "Ein Laptop, der einen blauen Lichtkegel aussendet, der sich zu einem leuchtenden Glaswürfel öffnet: darin arbeitet das Büro des Teams.",
  home_team_kicker: "Das Team",
  home_team_title: "Ein Team, kein einzelner Bot",
  home_team_body:
    "Ein einzelner Chatbot muss alles allein machen und glänzt in nichts. Ein Team nicht: Jeder Agent hat eine genaue Aufgabe und führt sie gründlich aus, und die Arbeit jedes Einzelnen wird vom Nächsten geprüft. So kümmert sich um jede Phase, wer sie am besten beherrscht, und was bei dir ankommt, wurde bereits mehrfach kontrolliert.",
  home_team_cta: "Lerne das Team kennen →",
  home_setup_kicker: "Starte es",
  home_setup_title: "Wie du willst, wo du willst",
  home_setup_body:
    "Beginne auf deinem lokalen PC: Das ist der einfachste vollständige Weg, und das Team arbeitet, solange PC, Container-Runtime und Netzwerk verfügbar sind. Für einen durchgängigen Betrieb bei ausgeschaltetem PC kannst du einen VPS nutzen, den du selbst bereitstellst und verwaltest. Die Web-Synchronisierung ist optional und bestimmt nicht, wo das Team läuft.",
  home_setup_cta: "Wie man es startet →",
  home_pricing_kicker: "Preise",
  home_pricing_title: "Open Source. Die Plattform ist kostenlos.",
  home_pricing_body:
    "Job Hunter Team ist kostenlos. Die einzigen Kosten sind das Abonnement des KI-Anbieters, den du wählst — ab etwa 40 € pro Monat — oder nichts, wenn du eines Tages lokale Modelle verwendest und nur den Strom bezahlst.",
  home_pricing_cta: "Sieh die Kosten →",
};
