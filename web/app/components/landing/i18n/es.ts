// Overlay traduzioni Español (es). Sovrascrive le chiavi presenti sopra la
// base it/en/hu; le chiavi assenti ripiegano automaticamente su `en`.
export const es: Record<string, string> = {
  // Chiavi aggiunte (allineamento i18n)
  home_intro:
    "Job Hunter Team es un equipo de agentes IA autónomos que buscan empleo por ti, sin descanso. Cada agente es un especialista: uno localiza las ofertas, otro las analiza en detalle y otro asigna a cada una una puntuación, según lo cerca que esté de lo que de verdad te importa. Si se lo pides, también preparan el CV para que te presentes. Un agente dedicado también te ayuda a orientarte en el mercado laboral y a acercarte al puesto que deseas. Observar el mercado es un uso completo del producto. La dirección la marcas tú y la última palabra es siempre tuya; el resto lo lleva adelante el equipo, en privado, en tu propia máquina.",
  theme_system: "sistema",
  theme_dark: "noche",
  theme_light: "día",
  nav_run: "Cómo se inicia",
  nav_team: "Equipo",
  home_pricing_alt:
    "Un candado abierto rodeado de unas pocas monedas, una verde brillante: la plataforma es gratuita y open source, solo pagas el proveedor de IA.",
  // Nav
  // Invariati rispetto all'inglese per scelta di prodotto: il marchio
  // usa "Home" e "Studies" in tutte e sette le lingue, italiano
  // compreso. Dichiarati esplicitamente perché il fallback silenzioso
  // non distingue una decisione da una dimenticanza.
  nav_home: "Home",
  nav_case_studies: "Studies",
  nav_github: "GitHub",
  nav_download: "Instalar",
  nav_project: "Proyecto",
  nav_get_started: "Primeros pasos",
  nav_pricing: "Precios",
  nav_login: "Iniciar sesión",

  // Hero
  hero_badge: "beta pública",
  hero_desc_short:
    "Un equipo de agentes IA autónomos para tu búsqueda de empleo.",

  // CTA
  cta_title_1: "¿Listo para revolucionar",
  cta_title_2: "tu búsqueda de empleo?",
  cta_button: "Empezar",

  // Footer
  footer_brand_desc:
    "Un equipo de agentes IA autónomos que busca empleo por ti. Open source. Tus datos se quedan en tu ordenador; los textos que procesan los agentes van al proveedor del modelo (Z.ai para GLM, Moonshot para Kimi, OpenAI para OpenAI, Anthropic para Claude).",
  footer_product: "Producto",
  footer_stats: "Proyecto",
  footer_resources: "Recursos",
  footer_credits: "Créditos",
  footer_contacts: "Contacto",
  footer_instagram_aria: "Job Hunter Team en Instagram",
  footer_tiktok_aria: "Job Hunter Team en TikTok",
  nav_contact: "Contacto",
  footer_bug: "Reportar un error",
  footer_privacy: "Política de privacidad",
  footer_terms: "Términos del servicio",
  footer_copyright: "Open Source bajo licencia MIT",
  video_play_label: "Reproducir el vídeo",

  // Download page
  dl_desc:
    "Instala la CLI para configurar y seguir tu equipo: en la 0.4.0 el equipo se maneja desde la terminal, la app de escritorio no está en esta versión.",
  dl_back: "← Atrás",
  dl_title_1: "Configura tu equipo",
  dl_title_2: "en tu PC",
  dl_copy_cmd: "Copiar comando",
  dl_mode_desktop_title: "Escritorio",
  dl_mode_terminal_title: "CLI",
  dl_mode_prompt_title: "Prompt",
  dl_prompt_intro:
    "¿Prefieres no hacerlo tú? Copia este prompt y dáselo a tu asistente de IA: lee la documentación, elige contigo el camino e instala el equipo en este ordenador.",
  dl_copy_prompt: "Copiar prompt",
  dl_prompt_note: "Funciona con cualquier asistente que sepa usar la terminal.",
  dl_desktop_beta_desc:
    "La app de escritorio es la oficina donde ves trabajar al equipo. Está en beta: la usamos a diario, pero cambia a menudo. Si prefieres un camino más asentado, la CLI sigue ahí.",
  dl_desktop_beta_badge: "Beta",
  dl_windows_portable_label: "Windows: el instalador es la opción recomendada.",
  dl_windows_portable_link: "Descarga en su lugar la versión portátil",
  dl_desktop_unsigned_note:
    "En macOS el DMG está firmado y notarizado. Para Linux no hay app de escritorio en esta versión: usa el terminal (install.sh).",
  dl_mac_apple_silicon_only:
    "Solo Mac con Apple silicon (M1 y posteriores). Los Mac con procesador Intel no son compatibles con la 0.4.",
  dl_windows_not_in_version: "No en esta versión",
  dl_windows_cli_preview:
    "Por ahora la 0.4.0 se instala desde cero solo en Linux. En Mac y Windows el instalador lo dice y se detiene sin cambiar nada; un Job Hunter Team que ya tengas ahí sigue como está, y puedes seguir usándolo.",
  dl_help_text: "¿Has instalado la CLI?",
  dl_help_link: "Sigue la configuración paso a paso",

  // Login page (LandingClient)
  login_save_progress: "Inicia sesión para guardar tu progreso",
  login_auth_failed: "La autenticación falló.",
  login_config_missing: "Falta la configuración.",
  login_with_google: "Iniciar sesión con Google",
  login_with_github: "Iniciar sesión con GitHub",
  back: "Atrás",

  // Aria-labels
  scroll_to_top: "Volver arriba",
  nav_main: "Navegación principal",
  nav_menu: "Menú",
  nav_language: "Idioma: {label}",
  cookie_consent: "Consentimiento de cookies",

  // CTA / Footer aria-labels
  cta_section_aria: "Empezar ahora",
  theme_aria: "Tema",
  footer_aria: "Pie de página de Job Hunter Team",
  footer_links_aria: "Enlaces del pie de página",

  // LandingHome: hero alt + secciones
  home_team_alt:
    "Tres agentes del equipo de cuerpo entero: el Scout con una lupa, el Analista con bata de laboratorio, el Escritor con una pluma de ave — todos con gafas de sol.",
  home_setup_alt:
    "Un portátil que emite un cono de luz azul que se abre hasta un cubo de vidrio luminoso: dentro está la oficina del equipo trabajando.",
  home_team_kicker: "El equipo",
  home_team_title: "Un equipo, no un solo bot",
  home_team_body:
    "Un solo chatbot tiene que hacerlo todo por su cuenta y no destaca en nada. Un equipo no: cada agente tiene una tarea precisa y la lleva a fondo, y el trabajo de cada uno pasa por el filtro del siguiente. Así cada fase la cuida quien mejor sabe hacerla, y lo que llega a ti ya ha sido revisado varias veces.",
  home_team_cta: "Conoce al equipo →",
  home_setup_kicker: "Ejecútalo",
  home_setup_title: "Como quieras, donde quieras",
  home_setup_body:
    "Empieza en tu PC local: es la ruta completa más sencilla y el equipo trabaja mientras el PC, el runtime de contenedores y la red estén disponibles. Para que continúe cuando ese PC esté apagado, puedes usar una VPS que tú proporcionas y administras. La sincronización web es opcional y no decide dónde se ejecuta el equipo.",
  home_setup_cta: "Cómo ejecutarlo →",
  home_pricing_kicker: "Precios",
  home_pricing_title: "Código abierto. La plataforma es gratis.",
  home_pricing_body:
    "Job Hunter Team no se paga. El único coste es la suscripción al proveedor de IA que elijas — desde unos €40 al mes — o nada, si algún día usas modelos locales y solo pagas la electricidad.",
  home_pricing_cta: "Mira los costes →",
};
