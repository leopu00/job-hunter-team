// Overlay traduzioni Français (fr). Sovrascrive le chiavi presenti sopra la
// base it/en/hu; le chiavi assenti ripiegano automaticamente su `en`.
export const fr: Record<string, string> = {
  // Chiavi aggiunte (allineamento i18n)
  home_intro:
    "Job Hunter Team est une équipe d'agents IA autonomes qui cherchent un emploi pour vous, sans relâche. Chaque agent est un spécialiste : l'un repère les offres, un autre les analyse en détail et un autre attribue à chacune une note, selon sa proximité avec ce qui compte vraiment pour vous. Sur votre demande, ils préparent aussi le CV pour votre candidature. Un agent dédié vous aide aussi à vous orienter sur le marché du travail et à vous rapprocher du poste que vous désirez. Observer le marché est un usage complet du produit. C'est vous qui donnez la direction et gardez le dernier mot ; le reste, l'équipe s'en charge, en privé, sur votre propre machine.",
  theme_system: "système",
  theme_dark: "nuit",
  theme_light: "jour",
  nav_run: "Comment le lancer",
  nav_team: "Équipe",
  home_pricing_alt:
    "Un cadenas ouvert entouré de quelques pièces, une verte lumineuse : la plateforme est gratuite et open source, vous ne payez que le fournisseur d'IA.",
  // Nav
  // Invariati rispetto all'inglese per scelta di prodotto: il marchio
  // usa "Home" e "Studies" in tutte e sette le lingue, italiano
  // compreso. Dichiarati esplicitamente perché il fallback silenzioso
  // non distingue una decisione da una dimenticanza.
  nav_home: "Home",
  nav_case_studies: "Studies",
  nav_github: "GitHub",
  nav_download: "Installer",
  nav_project: "Projet",
  nav_get_started: "Bien démarrer",
  nav_pricing: "Tarifs",
  nav_login: "Se connecter",

  // Hero
  hero_badge: "bêta publique",
  hero_desc_short:
    "Une équipe d'agents IA autonomes pour votre recherche d'emploi.",

  // CTA
  cta_title_1: "Prêt à révolutionner",
  cta_title_2: "votre recherche d'emploi ?",
  cta_button: "Commencer",

  // Footer
  footer_brand_desc:
    "Une équipe d'agents IA autonomes qui cherche un emploi pour vous. Open source. Vos données restent sur votre ordinateur ; les textes que traitent les agents vont au fournisseur du modèle (Z.ai pour GLM, Moonshot pour Kimi, OpenAI pour OpenAI, Anthropic pour Claude).",
  footer_product: "Produit",
  footer_stats: "Projet",
  footer_resources: "Ressources",
  footer_credits: "Crédits",
  footer_contacts: "Contacts",
  footer_instagram_aria: "Job Hunter Team sur Instagram",
  footer_tiktok_aria: "Job Hunter Team sur TikTok",
  nav_contact: "Contact",
  footer_bug: "Signaler un bug",
  footer_privacy: "Politique de confidentialité",
  footer_terms: "Conditions d'utilisation",
  footer_copyright: "Open Source sous licence MIT",
  video_play_label: "Lire la vidéo",

  // Download page
  dl_desc:
    "Installez la CLI pour configurer et suivre votre équipe : dans la 0.4.0 l'équipe se pilote depuis le terminal, l'app de bureau n'est pas dans cette version.",
  dl_back: "← Retour",
  dl_title_1: "Configurez votre équipe",
  dl_title_2: "sur votre PC",
  dl_copy_cmd: "Copier la commande",
  dl_mode_desktop_title: "Bureau",
  dl_mode_terminal_title: "CLI",
  dl_mode_prompt_title: "Prompt",
  dl_prompt_intro:
    "Vous préférez ne pas vous en occuper ? Copiez ce prompt et donnez-le à votre assistant IA : il lit la documentation, choisit la voie avec vous et installe l'équipe sur cet ordinateur.",
  dl_copy_prompt: "Copier le prompt",
  dl_prompt_note:
    "Fonctionne avec tout assistant capable d'utiliser le terminal.",
  dl_desktop_beta_desc:
    "L'application de bureau est le bureau où vous voyez l'équipe travailler. Elle est en bêta : nous l'utilisons chaque jour, mais elle change souvent. Si vous préférez une voie plus éprouvée, la CLI reste disponible.",
  dl_desktop_beta_badge: "Bêta",
  dl_windows_portable_label:
    "Windows : l'installateur est le choix recommandé.",
  dl_windows_portable_link: "Télécharger plutôt la version portable",
  dl_desktop_unsigned_note:
    "Sur macOS, le DMG est signé et notarié. Pour Linux, il n'y a pas d'application de bureau dans cette version : utilisez le terminal (install.sh).",
  dl_mac_apple_silicon_only:
    "Uniquement les Mac avec Apple silicon (M1 et suivants). Les Mac Intel ne sont pas pris en charge dans la 0.4.",
  dl_windows_not_in_version: "Pas dans cette version",
  dl_windows_cli_preview:
    "Pour l'instant, la 0.4.0 s'installe à partir de zéro uniquement sous Linux. Sur Mac et Windows, l'installateur le dit et s'arrête sans rien changer ; un Job Hunter Team déjà présent reste tel quel, et vous pouvez continuer à l'utiliser.",
  dl_help_text: "Vous avez installé la CLI ?",
  dl_help_link: "Suivez la configuration pas à pas",

  // Login page (LandingClient)
  login_save_progress: "Connectez-vous pour sauvegarder votre progression",
  login_auth_failed: "L'authentification a échoué.",
  login_config_missing: "Configuration manquante.",
  login_with_google: "Se connecter avec Google",
  login_with_github: "Se connecter avec GitHub",
  back: "Retour",

  // Aria-labels
  scroll_to_top: "Retour en haut",
  nav_main: "Navigation principale",
  nav_menu: "Menu",
  nav_language: "Langue : {label}",
  cookie_consent: "Consentement aux cookies",

  // CTA / Footer aria-labels
  cta_section_aria: "Commencer",
  theme_aria: "Thème",
  footer_aria: "Pied de page Job Hunter Team",
  footer_links_aria: "Liens du pied de page",

  // LandingHome: hero alt + sections
  home_team_alt:
    "Trois agents de l'équipe en pied : le Scout avec une loupe, l'Analyste en blouse de laboratoire, le Rédacteur avec une plume d'oie — tous portant des lunettes de soleil.",
  home_setup_alt:
    "Un ordinateur portable émettant un cône de lumière bleue qui s'ouvre sur un cube de verre lumineux : à l'intérieur se trouve le bureau de l'équipe au travail.",
  home_team_kicker: "L'équipe",
  home_team_title: "Une équipe, pas un seul bot",
  home_team_body:
    "Un seul chatbot doit tout faire lui-même et n'excelle en rien. Une équipe, non : chaque agent a une tâche précise et la mène à fond, et le travail de chacun passe au crible du suivant. Ainsi chaque étape est confiée à celui qui sait le mieux la faire, et ce qui vous parvient a déjà été vérifié plusieurs fois.",
  home_team_cta: "Découvrez l'équipe →",
  home_setup_kicker: "Lancez-le",
  home_setup_title: "Comme vous voulez, où vous voulez",
  home_setup_body:
    "Commencez sur votre PC local : c’est le parcours complet le plus simple, et l’équipe travaille tant que le PC, le runtime de conteneurs et le réseau sont disponibles. Pour continuer lorsque ce PC est éteint, vous pouvez utiliser un VPS que vous fournissez et administrez. La synchronisation web est facultative et ne détermine pas où l’équipe s’exécute.",
  home_setup_cta: "Comment le lancer →",
  home_pricing_kicker: "Tarifs",
  home_pricing_title: "Open source. La plateforme est gratuite.",
  home_pricing_body:
    "Job Hunter Team est gratuit. Le seul coût est l'abonnement au fournisseur IA que vous choisissez — à partir d'environ 40 € par mois — ou rien, si un jour vous utilisez des modèles locaux et ne payez que l'électricité.",
  home_pricing_cta: "Voir les coûts →",
};
