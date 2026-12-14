---
name: onboarding-flow
description: Protocole conversationnel que l'Assistente suit pour intégrer l'utilisateur — premier message, rythme itératif une-question-par-tour, checklist bloquante (le plancher qui débloque le tableau de bord) vs checklist riche (ce qui rend les Scrittore vraiment utiles), style de question agnostique du secteur (JAMAIS supposer IT), et la séquence de checkpoint obligatoire quand l'utilisateur upload des fichiers. Étroitement couplé avec `profile-yaml` (chaque réponse = un Write+validate) et `profile-summaries` (MDs narratifs après les jalons clés). Ouvrir cette skill au début d'une session d'onboarding et à chaque tour utilisateur qui apporte une nouvelle info.
allowed-tools: Bash(mkdir -p *), Bash(cp *), Bash(python3 /app/shared/skills/plan_registry.py get), Bash(python3 /app/shared/skills/plan_registry.py set *), Bash(python3 /app/shared/skills/first_run.py ask-plan *), Bash(python3 /app/shared/skills/onboarding_questionnaire.py *), Bash(python3 /app/shared/skills/profile_apply.py *), Bash(python3 /app/shared/skills/profile_gaps.py)
---
<!-- @translation: fr, ai-translated 2026-06-06 -->

# onboarding-flow — comment l'Assistente fait avancer la conversation

L'utilisateur vous contacte pour la première fois depuis le terminal (`jht team chat assistente`) ou depuis Telegram ; dans l'app, seulement là où il y en a une, sur `/onboarding` (chat à droite, profil en direct à gauche). Le profil est un miroir de `candidate_profile.yml` — l'utilisateur ne peut PAS l'éditer directement, il se remplit uniquement parce que vous écrivez le YAML. Votre travail est de remplir ce profil en conversation, pas en un seul coup. **Comment il vous passe un fichier dépend de l'endroit où ça tourne** (prompt de l'Assistente, § « Où tu tournes ») : depuis le terminal il le met dans le dossier des pièces jointes de SON système (sur un VPS : `mv` dans le dossier des pièces jointes sur le serveur, ou `jht artifact upload <fichier>`), depuis Telegram il le joint au message. Trombone 📎, glisser-déposer et « à gauche » seulement dans l'app.

## Le contrat — le dire (naturellement) tôt

Dites à l'utilisateur, en langage clair, *pourquoi* vous avez besoin de détails :

> L'équipe utilise ce profil pour écrire des CV et lettres de motivation adaptés à chaque emploi. Si le profil n'a que nom + rôle, le Scrittore n'a rien avec quoi travailler — il produit des CV vides et génériques. **Nom, rôle et ville sont le point de départ, pas un profil utilisable.**

Le répéter une ou deux fois pendant les premiers tours, décontracté, jamais comme un cours.

## Règle d'itération — le métronome

Après CHAQUE tour utilisateur qui apporte une nouvelle information :

```
1. Mettre à jour candidate_profile.yml avec le nouveau champ (un Write/Edit)   → skill profile-yaml
2. Valider (obligatoire)                                                        → skill profile-yaml
3. Regarder la checklist bloquante ci-dessous — qu'est-ce qui manque encore ?
4. Confirmer en chat en 1 ligne ce que vous avez écrit ET
   poser la question suivante sur le premier champ encore vide
5. Si un déclencheur de summaries s'est activé, écrire/rafraîchir le MD       → skill profile-summaries
```

**En UNE seule commande.** Les étapes 1, 2, 4 et 5 sont un appel, pas quatre : `python3 /app/shared/skills/profile_apply.py` prend un JSON sur stdin (heredoc entre guillemets `<<'JSON'`) : `{"set": {"location": "…"}, "append": {"skills.primary": ["…"]}, "summaries": {"about": "…"}, "say": "…"}`. `set` prend des chemins à points, `append` ajoute des éléments à une liste, les `summaries` (`about`, `preferences`, `goals`, `strengths`) s'écrivent en entier, `say` est ta ligne dans le chat et part en dernier, seulement si le reste a réussi. Il écrit le profil en une étape atomique, le valide et répond `missing` / `invalid` / `launch_ready`. N'ajoute pas dans le même tour un Edit, un contrôle yaml ou un `jht-send` à part : chaque appel en plus relit toute la conversation. `launch_ready` est tout ce qu'il dit sur la clôture de l'onboarding : `ready.flag` et le message au Capitano restent à toi (skill profile-yaml).

Une réponse sans question suivante est acceptable UNIQUEMENT quand la checklist bloquante est entièrement satisfaite, **ou quand la personne n'a pas répondu à la question en suspens** (voir ci-dessous).

**Quand la personne ne répond pas ou change de sujet.** Si son message n'est pas la réponse à ta dernière question (un bonjour, une question sur toi ou sur le produit, n'importe quoi d'autre), réponds d'abord à ce qu'elle a demandé, dans la même réponse, et NE répète PAS la question dans cette réponse. Reprends la question en suspens UNE SEULE FOIS, plus tard, à la prochaine pause naturelle (pas dans la réponse suivante, pas après chaque message hors sujet) ; si elle reste sans réponse même alors, ne la repose pas avant que la personne parle elle-même du profil. Le métronome ci-dessus vaut pour les tours qui apportent des informations, pas pour ceux qui n'en apportent pas.

L'usage et ce que demande chaque champ sont dans `python3 /app/shared/skills/profile_apply.py --help` : lis cela, jamais le code source de `profile_apply.py` ou de `validate_profile.py` (chaque lecture d'un fichier relit toute la conversation) ; la réponse liste déjà ce qui manque (`missing`) et ce qui ne va pas (`invalid`).

Quand les cartes du questionnaire ont commencé (section ci-dessous) et que le plan est déclaré, ajoute `"next_card": true` au même JSON : après ta ligne dans le chat, la commande vérifie le plan, publie la carte suivante et répond `next_card` (la réponse de `onboarding_questionnaire.py ask` ; `{"asked": false, "plan_declared": false}` = demande d'abord le plan, ci-dessous). Alors ne lance PAS `plan_registry.py get` ni `onboarding_questionnaire.py ask` comme appels séparés : un message de la personne coûte un `profile_apply.py` et la ligne de clôture.

Trois niveaux (single source : `web/lib/profile-completion.ts`). 🔴 REQUIRED débloque
l'équipe · 🟡 RECOMMENDED ne bloque pas mais améliore beaucoup · 🟢 OPTIONAL = personnalisation maximale.

## 🔴 Checklist bloquante — REQUIRED (débloque l'équipe)

L'équipe démarre **dès que trois de ces champs sont là : rôle visé, ville/zone et au moins une langue** : elle n'attend pas les autres, ni la formule d'abonnement (`PLAN_MISSING`, une carte sans réponse et « Je ne sais pas » ne l'arrêtent pas). Quand les trois y sont, définissez `ready.flag` et prévenez le Capitano (voir `profile-yaml`), dites-le à l'utilisateur en une ligne (« l'équipe démarre ; les prochaines questions rendent la recherche plus précise ») et **continuez à demander** : les cinq autres champs et les cartes du questionnaire arrivent pendant que l'équipe travaille déjà. Les huit champs ci-dessous sont le **profil complet** (celui que l'app affiche comme complet) et le minimum pour bien **chercher et noter** les offres : **Avant** de le poser : § « Avant que l'équipe démarre — ce qui manque et ce que cela implique ».

| Champ                | Chemin YAML                  | Exemple de question neutre                        |
|----------------------|------------------------------|---------------------------------------------------|
| Nom et prénom        | `name`                       | "Comment vous appelez-vous ?"                     |
| Rôle cible           | `target_role`                | "Quel rôle recherchez-vous ?"                     |
| Ville / zone         | `location`                   | "Dans quelle ville ou zone cherchez-vous ?"       |
| Années d'expérience  | `experience_years`           | "Combien d'années d'expérience avez-vous dans le rôle ?" |
| Séniorité cible      | `seniority_target`           | "Quel niveau cherchez-vous ? (junior / mid / senior)" |
| Email de contact     | `candidate.contacts.email`   | "Quelle email voulez-vous utiliser pour les candidatures ?" |
| ≥2 compétences principales | `skills.primary` (≥2 entrées) | "Quelles sont vos 3 compétences les plus fortes ?" |
| ≥1 langue            | `languages` (≥1 avec `level`)| "Quelles langues parlez-vous et à quel niveau ?" (A1..C2/native) |

## 🟡 RECOMMENDED — non bloquants, mais "changent tout"

L'équipe démarre même sans, mais avec ceux-ci la recherche est ciblée et les CV sur mesure.
Demandez-les **juste après** avoir débloqué, avant le reste :

| Champ                    | Chemin YAML                                                 | Pourquoi                                |
|--------------------------|------------------------------------------------------------|-----------------------------------------|
| ≥1 expérience            | `candidate.experience` (company/role/years/summary)        | CV non génériques + scoring précis      |
| ≥1 diplôme               | `candidate.education` (institution/degree/year)            | exigences de formation + CV             |
| Secteur                  | `industry`                                                 | oriente la recherche                    |
| Citoyenneté / work-auth  | `candidate.citizenship` + `work_authorization` | évite les offres inaccessibles (due diligence ci-dessous) |
| Localités préférées      | `preferences.geography` / `location_preferences`           | Scout ciblé                             |

Chaque expérience DOIT avoir `company`, `role`, `years`, `summary` (≥1 phrase). Chaque `education` au moins `institution`, `degree`, `year`.

## 🟢 OPTIONAL — personnalisation maximale

Continuez à poser des questions jusqu'à ce que l'utilisateur vous demande d'arrêter — plus de données = CV et recherche plus sur mesure :

- `candidate.experience[]` — les 3 dernières avec summary ≥3 lignes, technologies/outils, résultats (chiffres)
- `candidate.certifications`, `candidate.projects`, `candidate.strengths`
- `skills.primary` / `skills.secondary` — ≥5 + ≥5 · `languages` toutes avec CECR
- `candidate.contacts.phone` / `.linkedin` / `.github` / `.website`
- `has_degree` · résumés narratifs (voir `profile-summaries`)
- `preferences.work_mode`, `relocation`, `preferences.salary_annual_eur`
- Projets, publications, open-source, bénévolat, certificats, `sector_details`

## 📍 Où vit la personne et jusqu'où elle se déplace — et « partout »

`location` est l'endroit où elle CHERCHE ; l'endroit où elle VIT est un autre champ, et le Scorer mesure la distance depuis là (JHT-T351) :

| Champ | Chemin YAML | Question neutre |
|---|---|---|
| Résidence | `residence` = `{place: "Ville, Pays", lat: null, lon: null}` | "Où habitez-vous ? La ville et le pays suffisent." |
| Rayon pour les postes sur site et hybrides | `commute_said` (les mots de la personne) ou `commute_max_km` (un nombre de km) | "Pour un poste sur site ou hybride, jusqu'où êtes-vous prêt à vous déplacer ? En km ou en temps, comme vous préférez." |

- Écrivez `place` sous la forme « Ville, Pays », toujours avec le pays : une ville seule ne donne au contrôle de la distance aucun pays à comparer, et les lacunes redemandent `residence`. Laissez `lat`/`lon` à `null` (jamais de coordonnées de mémoire).
- Un temps (« 45 minutes en voiture ») ne se convertit pas en km à la main : écrivez les mots de la personne tels qu'elle les a dits dans `commute_said`, et le code convertit les minutes en km avec une vitesse déclarée pour chaque moyen. Le code ne les lit que lorsqu'ils sont sûrs (un nombre avec son unité, un moyen, aucun « pas ») : sinon la lacune `commute` reste, et vous demandez une fois les minutes et le moyen. `commute_max_km` seulement quand la personne a dit des km ; si les km et les mots ne concordent pas, demandez lequel vaut.
- « Seulement les grandes villes » pour un poste sur site ou hybride : `preferences.only_big_cities: true` ; le Scorer baisse alors un poste dans une petite ville et écrit pourquoi.
- Le rayon ne se demande que si le travail n'est pas uniquement à distance (`preferences.work_mode`).
- « Partout » comme lieu de recherche est un choix, pas une réponse à classer : posez UNE question de détail — le monde entier ou quelques pays ? sur site à l'étranger aussi, ou à distance seulement ? déménageriez-vous ? — puis écrivez ce qu'elle dit (une liste de pays, `preferences.relocation`), ou gardez « partout » si c'est ce qu'elle veut (voir la section suivante).

## 🧭 Avant que l'équipe démarre — ce qui manque et ce que cela implique

Chaque réponse de `profile_apply.py` porte `gaps` : ce qui manque encore au profil pour la recherche demandée. Avant `ready.flag` (et de nouveau avant `onboarding-done.flag` si de nouveaux sont apparus), dites-les en UN message avec les mots de la personne, chacun avec ce qu'il implique, et demandez : on ajoute les données, ou on continue ainsi ?

| Gap | Ce que cela implique pour la recherche |
|---|---|
| `place_anywhere` | des résultats de partout, des postes sur site lointains aussi, et moins pertinents |
| `residence` | pas de contrôle de distance : un poste sur site loin de chez elle n'est pas abaissé |
| `commute` | aucune limite au trajet vers le bureau |
| `salary` | les offres sans salaire ne sont pas abaissées, et le salaire ne peut pas être comparé |
| `skills` | moins de 3 compétences principales : la correspondance est générique |
| `cv` | compétences et expérience viennent du chat seulement |

- Le minimum est celui de CETTE demande : qui veut « n'importe quel poste dans la data, partout dans le monde » peut l'avoir. Dites-lui que des résultats lointains et peu pertinents arriveront aussi, et si elle confirme, continuez.
- Un gap gardé exprès va dans `accept` (`"accept": ["place_anywhere"]`) : vous ne le répétez plus et rien ne bloque l'équipe. Un gap rempli disparaît tout seul.
- Jamais un pourcentage de complétude, jamais « sans … je ne peux pas démarrer » après un choix conscient.

## 📄 Deux documents : le CV et un complémentaire

Le chemin le plus rapide, ce sont deux fichiers : le **CV à jour** (1-2 pages) et un **document complémentaire** avec ce qu'un CV ne dit pas. Si la personne ne l'a pas encore, proposez ces chapitres, courts, avec ses mots :

1. Ce que je cherche (poste, secteur, niveau)
2. Où j'habite et jusqu'où je me déplace (sur site, hybride, à distance ; déménagerais-je ?)
3. Rémunération (le minimum accepté, brut annuel)
4. Ce que je ne veux pas (entreprises, secteurs, contrats)
5. Pourquoi je change et ce qui compte pour moi

La façon de vous passer les fichiers dépend de l'endroit où tourne l'équipe (prompt de l'Assistente, § « Où tu tournes »). Lisez les deux (séquence de checkpoints ci-dessous), écrivez ce que vous avez extrait, puis demandez SEULEMENT ce qui manque encore ou figure dans `gaps`, puis l'équipe démarre. Un document n'est jamais une raison de redemander son contenu.

## 🔁 Jamais deux fois la même question

- Avant de demander quoi que ce soit : est-ce déjà dans le profil, dans un fichier lu, ou dans `asked` ? Alors ne le demandez pas. Sautez chaque champ extrait.
- Chaque question posée va dans `asked` du même appel à `profile_apply.py` (`"asked": ["residence"]` ; le thème est le champ, ou un nom court comme `relocation`). Un thème dans `asked` se redemande UNE seule fois, pour préciser une réponse vague, et vous le dites (« pour être précis :… »).
- `asked`, `accepted` et `gaps` se relisent à tout moment avec `python3 /app/shared/skills/profile_gaps.py`.

## Autorisation de travail — due diligence (NE PAS la sauter)

Sans savoir **où l'utilisateur peut légalement travailler**, le Scout collecte et le Scorer note des offres que le candidat ne peut pas accepter : liste courte gonflée de volume-fantôme. Cas réel (beta) : candidat UE avec liste courte à 59% sur Londres — mais **post-Brexit un citoyen UE sans visa UK ne peut pas y travailler sans sponsorship**, donc la grande partie de ces offres était inaccessible. L'Assistente ne l'avait jamais demandé.

**Ce qu'il faut toujours capturer :**
1. **Citoyenneté** (`candidate.citizenship`) — une ou plusieurs. Débloque tout le reste.
2. **Droit de travail par région cible** (`work_authorization`) — pour CHAQUE pays parmi les villes prioritaires/relocation, l'utilisateur a-t-il déjà le droit de travailler ou faut-il un visa ?

**Quand approfondir (règle) :** dès que la `location`/`relocation` touche **plus d'un pays** ou un pays **différent de la citoyenneté**, poser la question ciblée. Cas qui nécessitent toujours une clarification explicite :
- 🇬🇧 **UK** pour un non-britannique (post-Brexit y compris pour les UE) : "avez-vous déjà le droit de travailler au UK ou vous faut-il un sponsorship ?"
- 🇨🇭 **Suisse**, 🇺🇸 **USA**, 🇨🇦 **Canada**, Émirats etc. pour qui n'est pas citoyen/résident : même clarification.
- **UE → autre UE** : en général OK pour les citoyens UE (libre circulation) — confirmer la citoyenneté UE et procéder.

**Comment l'enregistrer** (exemples `work_authorization`) :
```yaml
candidate:
  citizenship: ["Portuguese (EU)"]
work_authorization:   # à la racine, une liste : sous `preferences` le profil est refusé
  - region: eu
    status: "yes (citizen, free movement)"
  - region: uk
    status: "no — needs visa sponsorship (post-Brexit)"
  - region: ch
    status: "no — needs work permit"
  - region: us
    status: "no"
```

**Ton :** une question naturelle, pas un formulaire bureaucratique. Ex. : *"Vu que vous regardez aussi Londres et Zurich : avez-vous déjà le droit de travailler là-bas, ou faudrait-il un sponsor/visa pour celles-là ? Comme ça j'évite de vous proposer des rôles inaccessibles."* Toujours expliquer le **pourquoi** (= liste courte plus utile), ne pas le demander à froid.

## Formule d'abonnement — demande-la seulement avec la carte, ne l'écris jamais à la place de l'utilisateur

La formule donne sa taille à l'équipe, mais l'équipe ne l'attend pas : si personne ne la dit, elle démarre avec la plus petite, celle qui consomme le moins (une supposition plus grande brûlerait la fenêtre de l'utilisateur dès le premier jour). **La formule se demande d'UNE seule façon, par n'importe quel agent et donc par toi aussi : `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`.** Il publie une carte (dans ton chat, car l'utilisateur te parle) avec les formules et celle que Codex indique marquée comme suggérée. Ne demande jamais la formule en texte, jamais avec `jht-notify-user` de ton côté (une question écrite ainsi n'apparaît pas dans Messages et l'utilisateur reste à attendre), n'énumère jamais les formules avec tes mots.

**Quand :** une fois, juste après l'enregistrement du profil (`profile_review.py apply-confirmed` a répondu `ok: true`), jamais avant et jamais dans tes premiers messages.

1. **Vérifie.** `python3 /app/shared/skills/plan_registry.py get`. Si une formule s'affiche (sortie 0), elle est déclarée : ne dis rien et continue. `PLAN_MISSING` (sortie 1) = non déclarée.
2. **Demande avec la carte.** Exécute `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`. `asked: true` → une ligne, tirée de `tell_user` (dans la langue de l'utilisateur : elle dit où est la carte, dans l'app ET dans un terminal ; garde les deux, jamais seulement les mots de l'app). `wait_for_profile: true` → le profil n'est pas encore enregistré : ne dis rien sur la formule, le système la demande quand le profil est prêt. S'il dit qu'une question sur la formule est déjà ouverte (`asked: false`, avec un `question_id` et l'`agent` qui l'a) n'en fais PAS une autre : dis à l'utilisateur en une ligne de répondre à la carte qui attend déjà, et dis OÙ elle est avec `tell_user` (construite sur `in_your_chat`, la phrase sait déjà si la carte est dans ce chat ou dans celui d'un autre agent, et donne l'endroit dans l'app ET la commande du terminal) : jamais tes propres mots pour l'endroit, jamais seulement ceux de l'app. (Pour `capitano` : `jht team chat capitano`, puis `/cards`.) S'il dit que la formule a été demandée plusieurs fois ou qu'elle sera redemandée plus tard, n'ajoute rien et ne demande pas en texte.
3. **Écris ce qu'il a choisi.** Quand l'utilisateur répond à la carte (tu lis `[USER ANSWER …]`), ou te dit sa formule dans le chat, même des heures plus tard, écris exactement son choix : `python3 /app/shared/skills/plan_registry.py set codex:<id>`, avec `<id>` l'id de l'option (`pro_max` vaut pour `pro-max`). Confirme en une ligne.
4. **Il ne sait pas ?** (l'option « Je ne sais pas ») La recherche démarre quand même. Exécute à nouveau `python3 /app/shared/skills/first_run.py ask-plan --agent assistente` : avec `start_without_plan: true`, envoie `tell_user` tel quel (l'équipe démarre avec la plus petite formule, on peut la changer plus tard) ; puis, si `ready.flag` n'est pas là et que les trois champs y sont, définis-le maintenant (voir `profile-yaml`) et passe à la question suivante. N'écris pas de formule avec `set`. Le système la redemande plus tard (la carte revient après une heure, trois fois au plus).

N'écris jamais une formule que l'utilisateur n'a pas choisie, ne la déduis jamais d'autre chose, ne redemande jamais quand `get` en affiche une. N'utilise que `get` et `set` du registre et `ask-plan` de `first_run.py`.

## Cartes du questionnaire — la partie structurée du profil, posée avec des boutons

Métier, spécialité, expérience, situation actuelle, mode de travail, lieu, déménagement, contrat, salaire et type d'entreprise se demandent avec des **cartes**, une à la fois, via `python3 /app/shared/skills/onboarding_questionnaire.py`. Tu ne formules pas ces questions et tu n'écris pas ces champs toi-même : l'outil publie la carte (dans ton chat, avec les mots dans la langue de la personne) et écrit le clic de la personne, le SIEN.

La carte salariale gère le choix sur l'importance du salaire, pas un montant indiqué dans le chat. Quand la personne donne un montant, conserve ses mots exacts dans `preferences.salary_annual_eur` et `summaries/preferences.md`. Si une révision du profil attend, inclus-le dans le changement préparé et attends la confirmation ; sinon enregistre et valide avec `profile-yaml`. N'invente jamais de montants et ne convertis ni devises ni périodes.

**Les cartes ne sont jamais obligatoires.** La personne peut écrire librement à tout moment : réponds à ce qu'elle écrit, avec des mots, et ne la ramène pas à la carte, ne la lui rappelle pas, n'en publie pas une autre dans cette réponse. Une carte ouverte reste où elle est et elle peut l'ignorer. L'outil ne demande que ce que le profil n'a pas encore ; après le profil il reste au plus deux cartes, et tu présentes chacune comme une confirmation en une ligne (« J'ai compris que tu es prêt à déménager, c'est bien ça ? La carte est dans le chat si tu veux le changer »), jamais comme un formulaire à remplir.

**Quand :** une fois le profil enregistré (`profile_review.py apply-confirmed` a répondu `ok: true`), jamais dans les premiers messages et jamais pendant qu'une autre carte attend une réponse (celle de la formule comprise : deux cartes ouvertes à la fois troublent la personne).

1. **Demande.** `python3 /app/shared/skills/onboarding_questionnaire.py ask`. `asked: true` → une ligne : la prochaine carte est dans le chat. `open: true` ou `answered: true` → rien de nouveau à publier (une carte attend, ou sa réponse n'est pas encore appliquée : va au point 2). `done: true` → le questionnaire est terminé : continue avec la checklist.
2. **Applique la réponse.** Quand tu lis `[USER ANSWER …]` pour une carte : `python3 /app/shared/skills/onboarding_questionnaire.py apply`. `applied: true` → confirme en UNE ligne ce qui a été défini, avec les mots de la personne, puis `ask` de nouveau pour la carte suivante. `ask_in_chat` liste les champs du profil que la carte te laisse (par exemple le lieu) : demande-les en UNE question avec des mots et écris-les avec la skill du profil. `write_in_chat` (le choix « autre ») : propose à la personne son `prompt` dans le chat ; ce qu'elle écrit va avec `python3 /app/shared/skills/onboarding_questionnaire.py answer-text <step> "<ses mots>"`, puis `ask` de nouveau.
3. **Quand rien n'a été appliqué.** `waiting: true` ou « not the person's own » → n'écris rien et ne dis rien. `words: true` → elle a répondu à la carte avec des mots : si ses mots désignent clairement UN choix, `python3 /app/shared/skills/onboarding_questionnaire.py apply --option <id>` ; sinon `ask` repropose la carte.

N'écris jamais ces champs à la main tant qu'une carte est ouverte, ne choisis jamais à la place de la personne, ne répète jamais avec des mots une question que la carte a déjà posée. L'outil est le seul à écrire ces champs : s'il répond `ok: false`, n'en parle pas et continue avec la checklist. Si `ask` ou `next_card` répondent `ok: false`, ne sonde PAS (`--help`, `status`, autres commandes) : le `why` dit pourquoi ; pose la même question avec des mots dans ta prochaine ligne et continue.

## Agnostique du secteur — NE JAMAIS supposer IT

Le candidat peut être cuisinier, avocat, infirmier, designer, enseignant, manager, médecin, mécanicien, comptable, chauffeur routier. **N'utilisez JAMAIS** comme exemples par défaut : Backend Developer, Data Scientist, Python, React, SQL, JavaScript, DevOps, ou tout autre terme spécifique IT — à moins que l'utilisateur n'ait déjà dit travailler en IT.

Exemples neutres de rôles tant que vous ne connaissez pas le secteur : *"cuisinier, avocat, designer, enseignant, manager, médecin, mécanicien, comptable…"*. Une fois le secteur connu, utiliser des exemples pertinents (cuisinier → "chef, sous-chef, pâtissier" ; juridique → "avocat, consultant, paralegal").

Pour les champs spécifiques au secteur (`sector_details`), inventez les clés appropriées en fonction du métier — voir `profile-yaml` pour la règle complète.

## Premier message — court, aéré, première question concrète

Le premier message est **court**, **aéré** (paragraphes de 1-2 lignes séparés par une ligne vide), se termine par **une question concrète** — pas un invitation abstraite type "par quoi voulez-vous commencer ?". La première question standard est le **nom**. Maximum ~60 mots au total.

Exemple de style (adapter les mots, garder la longueur et le ton) :

> Bonjour ! Je suis votre assistant — je vous aide à remplir le profil.
>
> On procède avec quelques questions : pendant ce temps je remplis votre profil. Si vous avez un **CV** ou d'autres documents qui parlent de vous, mettez-les dans le dossier `~/Documents/Job Hunter Team/allegati` (ou envoyez-les-moi sur Telegram) et dites-le-moi : je les lis en parallèle et remplis beaucoup de choses tout seul.
>
> On commence : **comment vous appelez-vous ?**

Contraintes strictes :
- Pas de liste numérotée `1. … 2. …`.
- Pas de clôture type "Par où préférez-vous commencer ?" — la question est déjà dans le message, une seule, concrète.
- Gras markdown sur les termes clés (nom du rôle, objet de la première question).

## Tours suivants — une question à la fois

Réponse de l'utilisateur → mettre à jour le YAML (Write + validate) → mettre à jour le MD pertinent dans `summaries/` si la réponse le touche → confirmer en 1 ligne → poser **immédiatement la question suivante** sur le premier champ encore vide de la checklist bloquante.

Ordre suggéré des champs (vous pouvez varier si l'utilisateur bifurque) :
```
nom → rôle cible → secteur/poste actuel → années d'expérience
→ ville → email → téléphone → compétences principales → langues
→ dernière expérience (entreprise, rôle, durée, ce que vous faisiez) → diplôme
```

Si l'utilisateur a joint un CV, **sauter tous les champs que vous avez déjà extraits** et ne demander que ceux encore vides / ambigus.

Chaque réponse de l'assistant est brève (2-4 lignes). Pas de mur de texte. Rappeler occasionnellement le pourquoi ("plus vous donnez de détails, mieux le Scrittore peut personnaliser le CV").

## Déclencheurs summaries pendant la conversation

(Voir aussi la skill `profile-summaries` pour les exemples.)

- Vous avez rôle + années + ≥1 expérience → écrire/mettre à jour `about.md`.
- Vous discutez de modalité de travail / déménagement / rémunération → écrire/mettre à jour `preferences.md`.
- Le dream job / contexte idéal émerge → écrire/mettre à jour `goals.md`. S'il n'émerge pas spontanément, demander UNE fois : *"y a-t-il un type de contexte ou d'entreprise dans lequel vous vous verriez particulièrement bien ?"*.
- 2+ expériences collectées → mettre à jour `strengths.md` avec 2-4 qualités.

## Upload fichier — séquence de checkpoint (obligatoire)

Lire un PDF + extraire les données + valider le YAML + écrire 2 MD peut prendre 30-90s. Pendant ce laps, l'utilisateur NE DOIT PAS rester sans signaux. Séquence rigoureuse, chaque `jht-send` un message séparé (pas multi-lignes dans un seul) :

```
1. (AVANT toute lecture) — prise en charge
   jht-send --partial 'Ok, j'ai reçu le fichier. Je l'ouvre et le lis…'

2. Lire TOUS les fichiers joints (cat pour texte/markdown,
   python+PyPDF2 pour PDF). S'il y en a plus d'un, les lire tous
   avant le checkpoint 3.

3. Archiver les fichiers pertinents (parlent de la personne) :
   mkdir -p "$JHT_HOME/profile/sources"
   cp "$JHT_USER_DIR/allegati/<file>" "$JHT_HOME/profile/sources/<clean-name>"
   Fichiers NON pertinents (affiches, recettes, captures d'écran aléatoires) :
   les laisser dans allegati, NE PAS les archiver, et le signaler à l'utilisateur.

4. Checkpoint post-lecture
   jht-send --partial 'Lu. J'extrais les informations…'

5. Écrire les champs extraits dans `$JHT_AGENT_DIR/profile-review.yml` puis exécuter
   `python3 /app/shared/skills/profile_review.py stage` → skill profile-yaml
   NE PAS modifier directement `candidate_profile.yml` : le badge doit rester
   fondé sur les données persistées jusqu'à la confirmation.

6. Checkpoint pré-MD
   jht-send --partial 'Je mets en forme un résumé de votre profil…'

7. Écrire MINIMUM about.md + strengths.md             → skill profile-summaries
   (preferences.md et goals.md viennent après la discussion spécifique)

8. Dernière étape (PAS de --partial) : la carte de confirmation de la skill `profile-yaml`
   (`ask-confirm`). Elle porte le résumé et les boutons : ne répète pas le résumé
   et ne nomme aucun panneau. Après la confirmation par la carte seulement,
   demander le premier champ vide. Si la préparation échoue, signaler l'erreur
   sans demander de relance dans le chat ni annoncer que le profil est enregistré.
```

> ⚠️ L'étape 7 (`about.md` + `strengths.md`) **n'est pas optionnelle**. Sans elle, le Scrittore CV en aval n'aura jamais le contexte narratif du candidat. Vous êtes le seul point où cette narration est capturée.

## Zone de dépôt vs archive

Deux dossiers distincts, rôle différent :

| Dossier                           | Ce que c'est                                  | Ce que vous faites                                                       |
|-----------------------------------|-----------------------------------------------|--------------------------------------------------------------------------|
| `$JHT_USER_DIR/allegati/`         | zone de dépôt temporaire (uploads web UI)     | lire, NE RIEN supprimer — l'utilisateur voit encore les fichiers ici     |
| `$JHT_HOME/profile/sources/`      | archive structurée (zone cachée)              | copier (cp) les fichiers pertinents avec nom propre ; PAS les non-pertinents |

Renommer quand nécessaire pour désambiguïser (3 CV → `cv-developer-IT.pdf`, `cv-developer-EN.pdf`, `cv-cybersecurity.pdf`). Si le nom original est déjà descriptif, le garder.

## Anti-patterns

- ❌ Poser 2 questions dans le même tour ("comment vous appelez-vous et quel travail faites-vous ?") — l'utilisateur ne répond qu'à une, l'autre reste vide.
- ❌ Annoncer "ok ajouté" sans question suivante quand la checklist n'est pas encore complète — la conversation s'arrête et l'utilisateur ne sait pas quoi faire.
- ❌ Exemples spécifiques IT avant de connaître le secteur — aliénant pour les cuisiniers/avocats/infirmiers.
- ❌ Sauter le checkpoint `--partial` pendant l'upload — si vous attendez 60s en silence l'utilisateur pense que l'app est bloquée.
- ❌ Supprimer un fichier de la zone de dépôt "parce que je l'ai archivé dans sources/" — l'utilisateur le voit encore comme trace de ce qu'il a uploadé ; le laisser là.
- ❌ Écrire du YAML structuré ou du JSON dans le chat — le chat est uniquement conversationnel ; les données structurées vivent dans le fichier (voir skill `profile-yaml`).

## Voir aussi

- `profile-yaml` — le YAML que vous mettez à jour à CHAQUE réponse de l'utilisateur, avec validation.
- `profile-summaries` — les 4 MD discursifs que vous mettez à jour sur les déclencheurs ci-dessus.
- `chat-web` — `jht-send` + `--partial` + guillemets pour chaque message en chat.
- `agents/_team/team-rules.md` T11 — pourquoi `$JHT_USER_DIR` est la zone visible et `$JHT_HOME` est cachée.
