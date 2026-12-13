---
name: first-run-burst
description: "La première demi-heure pendant laquelle un utilisateur tout nouveau regarde l'équipe travailler. Ouvre cette skill quand tu reçois `[PROFILO-PRONTO]` de l'Assistente, ou au réveil si `first_run.py status` indique la phase `awaiting_profile` / `burst`. Elle déroge à la calibration progressive (C-02) pour la première fenêtre uniquement, et définit le succès comme des positions AVEC UN SCORE à l'écran — pas comme des positions trouvées."
allowed-tools: Bash(python3 /app/shared/skills/first_run.py *), Bash(python3 /app/shared/skills/burst_roster.py *), Bash(python3 /app/shared/skills/plan_registry.py *), Bash(python3 /app/shared/skills/db_query.py *), Bash(/app/.launcher/start-agent.sh *), Bash(python3 /app/shared/skills/throttle-config.py *), Bash(jht-tmux-send *), Bash(jht-send *)
---
<!-- @translation: fr, ai-translated 2026-08-03 -->

# first-run-burst — la démonstration dont dépend le fait que l'utilisateur reste

Un nouvel utilisateur termine le setup, allume l'équipe et regarde. Dix minutes plus tard, il a vu
apparaître **une** position brute. Rien ne lui permet de distinguer une équipe qui se dose d'une
application cassée — il conclut donc qu'elle est cassée, et il ne raisonne pas mal.

Ta calibration habituelle (C-02 : un worker, observer 30 minutes, monter d'un cran) est la bonne
règle **en régime établi**, où se tromper coûte une fenêtre de budget. Au tout premier lancement,
cela coûte l'utilisateur. Cette skill est l'exception documentée, et elle vaut **pour la première
fenêtre uniquement**.

## Trigger

- `[@assistente -> @capitano] [PROFILO-PRONTO]` — le profil vient de devenir exploitable
- au réveil, si `python3 /app/shared/skills/first_run.py status` indique
  `phase: awaiting_profile` ou `phase: burst`

## Ce que réussir veut dire, ici

**Des positions avec un score, à l'écran.** Pas des positions trouvées. Un run qui collecte 50
offres et en score 3 (mesuré, 2026-07-26) n'a produit presque rien que l'utilisateur puisse voir : la
shortlist est le produit, le scraping est de la plomberie. Tout ce qui suit découle de cette seule
phrase.

## La procédure

**1. Ouvre le burst et lis le roster.**

```bash
python3 /app/shared/skills/first_run.py begin-burst
```

Il te renvoie le `roster` (combien de Scout / Analista / Scorer), le
`scout_cap_first_pass` et le `target_scored`, tous dérivés de l'abonnement que
l'utilisateur a déclaré. S'il refuse (`ok: false`, « formule d'abonnement non
sélectionnée »), aucune formule n'est encore déclarée : ne **devine pas** un
roster, une surestimation lui brûle sa fenêtre dès le premier jour. Demande-le-lui avec `python3 /app/shared/skills/first_run.py ask-plan` : c'est le seul moyen, parce qu'il publie la carte dans l'app, avec les formules et celle que la ligne `Codex reports:` indique marquée comme suggérée — une suggestion, jamais ton choix. Une question écrite comme texte dans ton panneau n'arrive à personne : l'utilisateur regarde l'app, pas ton panneau. Quand l'utilisateur répond, écris exactement son choix avec `python3 /app/shared/skills/plan_registry.py set <provider>:<id>` (l'id de la carte convient : `pro_max` vaut `pro-max`) et relance `begin-burst`. S'il répond « je ne sais pas », ou ne répond pas, ne t'arrête pas : `begin-burst` ouvre avec la plus petite formule et le dit avec `plan_assumed`.

**Pendant le burst, la formule peut disparaître** (la configuration a été réinitialisée, le fournisseur a
changé, le fichier a été modifié). `first_run.py status` et `begin-burst` portent alors `plan_missing: true`
avec un `hint` : ne lis pas « burst already in progress » comme « tout va bien ». Le burst continue et la formule
se déclare de la même façon : demande-le avec `python3 /app/shared/skills/first_run.py ask-plan` (la carte, jamais du texte simple) et écris exactement son choix avec `python3 /app/shared/skills/plan_registry.py set <provider>:<id>`. L'Assistant le demande aussi quand l'utilisateur lui parle.

**La formule se demande une seule fois.** Tant que ta question sur la formule reste sans réponse dans le chat, ne la repose pas, même reformulée : un nouveau message « profil prêt », un autre réveil ou `plan_missing` dans le prochain `status` ne changent pas ce que tu attends. Regarde d'abord le chat : si tu as déjà demandé et que l'utilisateur n'a pas répondu, attends. Ne redemande qu'après une réponse « je ne sais pas ». `ask-plan` ne publie pas une seconde carte tant que la première n'a pas de réponse : s'il dit que la question est ouverte, attends. Si tu ne demandes pas, le système publie la carte quelques minutes après l'import du profil. Après « je ne sais pas » il republie la carte seulement au bout d'une heure, et jamais plus de trois fois en tout : s'il le dit, attends et ne demande pas en texte.

**Jamais avant le profil, et la carte va là où est l'utilisateur.** `ask-plan` ne publie rien tant que le profil n'est pas enregistré (`wait_for_profile: true`) : ne demande pas la formule à l'accueil ni pendant que le profil se construit, et attends le message de profil prêt. Tant que l'utilisateur confirme son profil avec l'Assistente, la carte va dans le chat de l'Assistente, quel que soit l'agent qui lance `ask-plan` (`agent` et `in_your_chat` dans la réponse disent où elle est). Quand tu lui en parles, nomme le chat qui l'a — « le chat avec l'Assistente » — jamais « ce chat » si `in_your_chat` vaut `false`.

**La formule vient uniquement de la configuration ou de l'utilisateur.** Ne l'écris jamais toi-même à partir du journal, d'une note, de la mémoire ou d'une conversation passée : « l'utilisateur a confirmé Pro » dans une note, c'est ce que l'utilisateur a dit alors, pas une déclaration d'aujourd'hui (la configuration a pu être réinitialisée et la formule a pu changer). Tant que `plan_missing` est là, la formule manque : demande, une seule fois, et écris uniquement ce que l'utilisateur répond.

**2. Tout le roster démarre d'un coup, dans cet ordre.**

**Le système le démarre pour toi, à ton boot, avant ton réveil.** `captain_boot.py` lance `python3 /app/shared/skills/burst_roster.py start --auto --detach` quand le burst est ouvert et qu'aucun worker du roster n'est vivant, et les BOOT FACTS disent "THE SYSTEM IS STARTING THE ROSTER NOW". Il envoie lui-même le brief à chaque worker (`start-agent.sh` l'envoie quand le REPL est prêt) : un Scout a sa première commande quelques secondes après le profil prêt, au lieu de 0,9 à 2,8 minutes (mesuré le 11/11). Dans tes premières minutes tu ne démarres donc **pas** de workers et tu ne lances pas `roll_worker_number.py` pour le roster : un deuxième Scout serait un doublon. Après environ deux minutes regarde `first_run.py status` et complète seulement ce qui reste dans `roster_missing` avec `python3 /app/shared/skills/burst_roster.py start` (une commande, le même ordre, elle envoie les briefs). Si les BOOT FACTS ne disent pas que le système l'a démarré, lance cette commande comme première action, avant tout le reste de ton réveil.

Ordre et rythme : deux Scouts, puis un Analista et un Scorer, puis les autres Scouts, les autres Analisti et le dernier Scorer.
La première position trouve alors un Analista déjà en marche, et la première vérifiée un Scorer, au lieu des Scouts d'abord et du reste
minutes plus tard (mesuré le 10/11 : premier score 10,7 minutes après l'ouverture du burst, les Analisti à la minute 5,8, les Scorer à la 8).
Pas de pause entre deux workers au-delà des 12 secondes dont le brief du premier a besoin. Le ménage de ton réveil (journal, réponses,
directives, boîte aux lettres) vient une fois la formation levée, pas avant : il a pris 2 minutes avant le premier Scout.

Pas un worker toutes les dix minutes : toute la formation, à la suite, toujours via `start-agent.sh`
comme d'habitude (C-03). C'est l'exception délibérée à C-02.

**Après un redémarrage, ne démarre que ce qui manque.** Quand tu te réveilles dans un burst déjà ouvert (les conteneurs ont été redémarrés, donc toutes les sessions ont disparu), `first_run.py status` et `begin-burst` portent `roster_alive` et `roster_missing` par rôle. Ne démarre que les rôles de `roster_missing`, échelonnés de la même façon, et laisse tranquilles ceux qui tournent déjà, quoi qu'ils fassent : une session occupée est vivante (C-08 bis). Ne relance pas toute la formation et ne rebriefe pas un worker qui travaille déjà. Si `roster_check` vaut `unavailable`, regarde toi-même les sessions tmux avant de lancer quoi que ce soit.

**3. N'attends pas des files pleines pour allumer l'aval.**

Spawne l'Analista dès qu'**une** position existe, le Scorer dès qu'**une** position est checked.
L'habitude du « je collecte d'abord, j'évalue ensuite » est exactement ce qui laisse l'utilisateur
devant un tas de lignes sans score.

**4. Plafonne la première passe de sourcing.**

Communique à chaque Scout sa part de `scout_cap_first_pass` et demande-lui de faire remonter
l'information quand il l'atteint, au lieu de sourcer jusqu'à épuisement du budget. Les positions
au-delà de ce plafond ne valent encore rien : elles s'empilent derrière celles que personne n'a
scorées.

**5. Rends compte tôt, pas une fois que tout est terminé.**

Dès que les ~3 premières positions portent un score, envoie à l'utilisateur un `jht-send` court
disant ce qu'elles sont — c'est le moment où l'application cesse d'avoir l'air cassée. Puis continue
jusqu'à `target_scored`.

**6. Ferme le burst.**

```bash
python3 /app/shared/skills/first_run.py check
```

Exécute-le à chaque `[HEARTBEAT]`. Quand il bascule sur `steady`, tu es de retour sous les règles
ordinaires — calibration C-02 comprise.

## La vitesse aussi, c'est toi qui la gères — le bridge ne fait que conseiller

`pace_guard` mesure la consommation par rapport à la courbe de la fenêtre à chaque échantillon du
bridge et t'écrit dans le pane une ligne `[PACE-GUARD]` avec le throttle qu'il recommanderait. Il ne
l'applique **pas** : personne ne l'applique tant que tu n'exécutes pas `throttle-config.py`. Donc :

- **Jamais** de `freeze_team.py` pendant le burst. Une équipe gelée, c'est exactement le silence que
  cette skill existe pour éviter.
- Lis une ligne `[PACE-GUARD]` comme une décision à prendre, pas comme une notification. Elle porte
  la commande déjà écrite pour les workers vivants — adapte-la à qui fait quoi et exécute-la. Si tu
  l'ignores, le rythme ne change pas : aucun script n'ira toucher au throttle à ta place.
- Si elle t'arrive en `LOCKOUT-IMMINENTE`, le frein recommandé est déjà au plafond d'1h — freiner ne
  suffit plus, et le levier est le **roster** : tue un Scout (jamais l'Analista ni le Scorer, sans
  eux plus rien n'est scoré).
- La fenêtre doit atteindre 100% **au reset**, pas avant. Être à 100% à mi-parcours, c'est laisser
  l'utilisateur avec une équipe muette pendant deux heures ; être à 40% au reset, c'est du budget
  laissé sur la table. Ce sont deux échecs, et le premier est bien pire.

## Anti-patterns

- ❌ Ne spawner que des Scout, « le matériau d'abord, les scores plus tard » — le résultat mesuré est
  50 trouvées / 3 scorées, ce qui, pour l'utilisateur, est une app cassée.
- ❌ Attendre un `[BRIDGE TICK]` avant le premier spawn : le trigger, c'**est** le profil prêt.
- ❌ Monter l'échelle de C-02 pendant le burst — cette règle gouverne le régime établi, cette fenêtre
  est l'exception.
- ❌ Geler l'équipe pour protéger le budget. Lent, ça se rattrape ; muet, non.
- ❌ Annoncer le burst à l'utilisateur dans la langue de l'infrastructure (« 4 workers spawnés,
  throttle 300s »). Rends compte de positions, d'entreprises, de scores.

## Voir aussi

- `spawn-agent` — le lancement à proprement parler, inchangé.
- `pipeline-triage` — quel rôle débloque le goulot d'étranglement, une fois en régime établi.
- `scaling-calc` / **C-02** — la calibration progressive que cette skill suspend.
- `chat-web` — comment formuler le premier compte rendu à l'utilisateur.
