#import "../template/macro.typ": diag-fig
#import "@preview/fletcher:0.6.0": diagram, edge, node


// helper

// Boîte UML à 3 compartiments : nom / attributs / méthodes
#let uml(name, attrs, methods, neuf: false, abstrait: false) = {
  let titre = if abstrait { emph(name) } else { name }
  block(
    width: 40mm,
    fill: if neuf { rgb("#d4f4dd") } else { white },
    stroke: 0.7pt,
    breakable: false,
    text(size: 6.5pt, stack(
      pad(x: 4pt, y: 3pt, align(center, strong(titre))),
      line(length: 100%, stroke: 0.7pt),
      pad(x: 4pt, y: 3pt, align(left, attrs.map(a => raw(a)).join(linebreak()))),
      line(length: 100%, stroke: 0.7pt),
      pad(x: 4pt, y: 3pt, align(left, methods.map(m => raw(m)).join(linebreak()))),
    )),
  )
}

#let cls(pos, id, ..args) = node(
  pos,
  uml(..args),
  name: id,
  shape: rect,
  stroke: none,
  inset: 0pt,
)

#heading(level: 1)[Noah - Implémentation d'Isolation et du modèle MCP]

#heading(level: 2)[Ajout du jeu Isolation]

#heading(level: 3)[But du jeu et règles]

Isolation se joue à deux sur un plateau 7x7. Chaque joueur possède un pion, placé au milieu de la première et de la dernière ligne. À son tour, un joueur déplace son pion comme une reine d'échecs (toutes directions, sans sauter ni traverser d'obstacle). La case quittée est ensuite définitivement bloquée. Le joueur qui ne peut plus bouger perd : le but est donc d'isoler l'adversaire en réduisant son espace de déplacement.

#heading(level: 3)[Intégration dans l'architecture]

Le jeu est ajouté sans modifier le moteur de jeu existant. Il suffit d'hériter de `Game` et d'implémenter son interface (`initial_state`, `actions`, `result`, `is_terminal`, `winner`, `evaluate`, `display`), ce qui rend les algorithmes de recherche (minimax, alpha-beta, etc.) directement utilisables. Côté interface, un `IsolationRenderer` est enregistré dans `GAME_RENDERERS` et le jeu est ajouté au menu de sélection.

#diag-fig(
  diagram(
    spacing: (8mm, 10mm),

    // Hiérarchie des jeux
    cls(
      (1, 0),
      <game>,
      "Game",
      ("+ player1 : int", "+ player2 : int"),
      (
        "+ initial_state()",
        "+ player_to_move(s)",
        "+ actions(s)",
        "+ result(s, a)",
        "+ is_terminal(s)",
        "+ winner(s)",
        "+ evaluate(s, p)",
        "+ display(s)",
      ),
      abstrait: true,
    ),
    cls((0, 1), <ttt>, "TicTacToe", ("- fcteval : EvalTicTacToe",), ("+ ...",)),
    cls((1, 1), <c4>, "ConnectFour", ("- fcteval : EvalConnectFour", "..."), ("+ ...",)),
    cls(
      (2, 1),
      <iso>,
      "Isolation",
      ("- size : int", "- blank : int", "- blocked : int", "- fcteval : EvalIsolation"),
      (
        "+ initial_state()",
        "+ actions(s)",
        "+ result(s, a)",
        "+ winner(s)",
        "+ evaluate(s, p)",
        "+ player_to_move(s)",
        "- _find_player(s, p)",
        "...",
      ),
      neuf: true,
    ),
    cls(
      (3, 0),
      <eval>,
      "EvalIsolation",
      ("- poids : dict", "- poids_pos : tuple", "..."),
      ("+ get_eval(grille, player)", "..."),
      neuf: true,
    ),

    // Hiérarchie des renderers
    cls((1, 3), <rend>, "GameRenderer", ("...",), ("+ draw(surf, rect, game, state)", "..."), abstrait: true),
    cls((0, 4), <tttr>, "TicTacToeRenderer", ("...",), ("...",)),
    cls((1, 4), <c4r>, "ConnectFourRenderer", ("...",), ("...",)),
    cls(
      (2, 4),
      <isor>,
      "IsolationRenderer",
      ("...",),
      ("+ draw(...)", "..."),
      neuf: true,
    ),

    // Héritage
    edge(<ttt>, <game>, "-|>"),
    edge(<c4>, <game>, "-|>"),
    edge(<iso>, <game>, "-|>"),
    edge(<tttr>, <rend>, "-|>"),
    edge(<c4r>, <rend>, "-|>"),
    edge(<isor>, <rend>, "-|>"),

    // Association et dépendance
    edge(<iso>, <eval>, "->", label: [`fcteval`], label-side: left),
    edge(<isor>, <iso>, "-->", label: ["utilise"], label-side: left),
  ),
  [Diagramme de classes local. En vert : les classes ajoutées. Les noms en italique désignent des classes abstraites.],
  scale-factor: 100%,
)

\
\
#heading(level: 3)[Modélisation]

- *État* : tuple de tuples 7x7, avec quatre valeurs possibles (`blank`, `player1`, `player2`, `blocked`).
- *Action* : ((ligne, colonne) d'arrivée, (ligne, colonne) de départ -> de la case retirée)
- *Joueur courant* : chaque coup bloque exactement une case, donc la parité du nombre de cases bloquées donne le joueur à jouer.
- *Fin de partie* : le joueur à qui c'est le tour et qui n'a aucun déplacement possible perd.

#heading(level: 3)[Fonction d'évaluation]

Comme `EvalTicTacToe`, `EvalIsolation` combine un terme de positionnel et un terme mobilité. Le premier favorise le centre du plateau (poids 3 au centre, 0 sur les bords), comme le montre la grille (a). Le second compte les déplacements disponibles pour chaque pion, la grille (b) illustre le calcul sur une position réelle.

#let N = 7
#let cs = 7mm
#let board(body, fill) = grid(
  columns: (cs,) * N, rows: (cs,) * N,
  stroke: 0.5pt + luma(140), align: center + horizon,
  ..range(N).map(r => range(N).map(c => grid.cell(fill: fill(r, c), body(r, c)))).flatten(),
)

// (a) poids positionnels
#let w(r, c) = 3 - calc.max(calc.abs(r - 3), calc.abs(c - 3))

// (b) position d'exemple : X (en bleu) joue
#let bloquees = ((0, 3), (6, 3), (2, 1), (4, 5))
#let px = (2, 4)
#let po = (4, 3)
#let atteignables = (
  (0, 4),
  (1, 4),
  (3, 4),
  (4, 4),
  (5, 4),
  (6, 4),
  (2, 2),
  (2, 3),
  (2, 5),
  (2, 6),
  (0, 2),
  (1, 3),
  (0, 6),
  (1, 5),
  (3, 3),
  (4, 2),
  (5, 1),
  (6, 0),
  (3, 5),
  (4, 6),
)

#figure(
  grid(
    columns: 2,
    column-gutter: 14mm,
    align(center, stack(
      spacing: 3mm,
      board(
        (r, c) => text(size: 8pt)[#w(r, c)],
        (r, c) => color.mix((rgb("#2e9e5b"), w(r, c) * 30%), (white, 100% - w(r, c) * 30%)),
      ),
      text(size: 8pt)[(a) Poids positionnels $p$],
    )),
    align(center, stack(
      spacing: 3mm,
      board(
        (r, c) => if (r, c) == px { text(fill: white, weight: "bold")[X] } else if (r, c) == po {
          text(fill: white, weight: "bold")[O]
        } else { [] },
        (r, c) => if (r, c) == px { rgb("#2f6fdb") } else if (r, c) == po { rgb("#e08a1e") } else if bloquees.contains((
          r,
          c,
        )) { luma(60) } else if atteignables.contains((r, c)) { rgb("#cfe3ff") } else { white },
      ),
      text(size: 8pt)[(b) Exemple : cases bloquées en gris, cases atteignables par X en bleu clair],
    )),
  ),
  caption: [Les deux composantes de l'évaluation.],
)


Le score, du point de vue du joueur évalué $J$ face à son adversaire $A$, est :

$ S(J) = underbrace(w_J thin m_J - w_A thin m_A, "mobilité") + underbrace(w_p (p_J - lambda thin p_A), "position") $

où :
- $m_J$, $m_A$ : nombre de cases atteignables en un déplacement de reine par le pion de $J$ et par celui de $A$
- $p_J$, $p_A$ : poids positionnel (grille (a)) de la case occupée par chaque pion
- $w_J = 10$ : poids de la mobilité du Joueur
- $w_A = 10$ : poids de la mobilité adversaire
- $w_p = 1$ : poids du terme positionnel
- $lambda = 1.01$ : coefficient appliqué à la position adverse.

Ces paramètres règlent le comportement de l'IA. Avec $w_A > w_J$ elle joue plus *offensivement*, car elle cherche surtout à réduire la mobilité de l'adversaire. Avec $w_J > w_A$ elle joue plus *défensivement*, car elle préserve avant tout sa propre liberté de mouvement. De même, $lambda > 1$ pénalise légèrement plus la centralité adverse que l'on ne valorise la sienne, tandis que $lambda < 1$ avantage l'attaque par rapport à la défense sur ce terme. Si un pion est bloqué, l'évaluation retourne directement $plus.minus W$ avec $W = 10^6$ (`victoire`).

Pour la position (b), X a $m_X = 20$ déplacements, O en a $m_O = 16$, et les deux pions sont sur des cases de poids 2 :

$ S("X") = 10 times 20 - 10 times 16 + 1 times (2 - 1.01 times 2) = 39.98 $

#heading(level: 3)[Résultat]


#figure(
  image("../assets/isolation_exemple.png", width: 60%),
  caption: [Partie d'Isolation dans l'interface : cases bloquées en sombre, cases atteignables marquées d'un point.],
)

#heading(level: 2)[Interface en langage naturel : agent LLM et serveur MCP]

#heading(level: 3)[Principe]

L'objectif est de piloter AUSSI en français ("je joue au centre", "conseille-moi un coup") sans réécrire les modules existants. Un LLM génère du texte token par token, et ses erreurs s'accumulent : $P("ok") = (1 - x)^n$. On ne lui laisse donc pas calculer les coups. Son rôle se limite à *choisir un outil et ses arguments*. C'est l'orchestrateur qui exécute l'outil, et les algorithmes existants (Minimax, etc.) restent déterministes et testables sans LLM.

#heading(level: 3)[Architecture]

// BEGIN-DIAG
#let lab(t) = text(size: 6.5pt, t)

#diag-fig(
  diagram(
    spacing: (8mm, 10mm),

    // Interfaces et client
    cls((0, 0), <screen>, "ChatScreen (pygame)", ("...",), ("...",), neuf: true),
    cls(
      (1.5, 0),
      <backend>,
      "ChatBackend",
      ("+ events : Queue", "..."),
      ("+ send(text)", "+ reset()", "+ ask_sync(text)"),
      neuf: true,
    ),
    cls((3, 0), <cli>, "CLI (chat.py)", ("...",), ("...",), neuf: true),

    // Serveur MCP et schémas
    cls(
      (0, 1),
      <view>,
      "GameView (Pydantic)",
      ("+ game_id", "+ board_text", "+ legal_moves", "..."),
      ("...",),
      neuf: true,
    ),
    cls(
      (1.5, 1),
      <mcp>,
      "mcp_server (FastMCP)",
      ("...",),
      ("+ new_game(...)", "+ play_turn(...)", "+ get_game(...)", "+ suggest_move(...)"),
      neuf: true,
    ),

    // Moteur de parties
    cls(
      (1.5, 2),
      <eng>,
      "engine",
      ("- SESSIONS : dict",),
      ("+ start_game(...)", "+ play_human_turn(...)", "..."),
      neuf: true,
    ),

    // Adapters / renderers (ajoutés) et jeux / agents (existants)
    cls((0, 3), <adp>, "BaseAdapter", ("...",), ("...",), abstrait: true, neuf: true),
    cls((1, 3), <game>, "Game", ("...",), ("+ actions(s)", "+ result(s, a)", "..."), abstrait: true),
    cls((2, 3), <agent>, "Agent (Minimax, MCTS...)", ("...",), ("+ get_move(game, s)", "..."), abstrait: true),
    cls((3, 3), <rnd>, "BaseRenderer", ("...",), ("+ render(state)", "..."), abstrait: true, neuf: true),

    edge(<screen>, <backend>, "->", label: lab[`send` / `events`], label-side: left),
    edge(<cli>, <backend>, "->", label: lab[`ask_sync`], label-side: right),
    edge(<backend>, <mcp>, "->", label: lab["MCP / HTTP"], label-side: left),
    edge(<mcp>, <view>, "-->", label: lab["retourne"], label-side: left),
    edge(<view>, <backend>, "-->", label: lab["utilisé par"], label-side: right, label-sep: 10pt, label-pos: 60%),
    edge(<mcp>, <eng>, "->"),
    edge(<eng>, <adp>, "->"),
    edge(<eng>, <game>, "->"),
    edge(<eng>, <agent>, "->"),
    edge(<eng>, <rnd>, "->"),
  ),
  [Diagramme de classes simplifié de la couche agentique. En vert : composants ajoutés, en blanc : code existant réutilisé tel quel. Il existe un adapter et un renderer par jeu.],
  scale-factor: 100%,
)
// END-DIAG
\
\
Le système se découpe en couches indépendantes :

- *Modules métier* (`games/`) : jeux et agents des TP précédents, non modifiés.
- *Moteur de parties* (`engine.py`) : les parties vivent côté serveur et sont identifiées par un `game_id`. Le LLM ne manipule que cet identifiant, jamais le plateau, ce qui l'empêche de recopier et déformer l'état.
- *Adapters et renderers* : chaque jeu a un adapter, qui traduit les arguments du LLM en action du jeu, et un renderer, qui choisit comment le plateau est présenté. Personnaliser le rendu par jeu limite les hallucinations (le LLM reçoit un plateau clair et propre au jeu) et permettrait d'autres formats, comme une image. Ajouter un jeu revient à écrire ces deux classes, sans toucher au serveur.
- *Schémas Pydantic* : les arguments des outils sont contraints (`Literal`, `Field(ge=..., le=...)`). Le JSON Schema montré au LLM est généré automatiquement et chaque appel est validé avant d'atteindre notre code. Une erreur est renvoyée au LLM comme résultat d'outil ("coup illégal, coups légaux : …"), ce qui lui permet de se corriger seul.
- *Serveur MCP* (`mcp_server.py`) : il expose les outils de jeu `new_game`, `play_turn`, `get_game` et `suggest_move` (ainsi que ceux du module Excel, présentés dans une autre section).

#heading(level: 3)[Client de chat commun au CLI et à pygame]

Un seul module, `ChatBackend`, gère la conversation avec le LLM et l'appel des outils. L'interface pygame et le CLI se contentent de lui envoyer le texte de l'utilisateur et d'afficher ce qu'il renvoie. Il tourne dans son propre thread pour ne pas bloquer l'affichage de pygame.

#heading(level: 3)[Circulation de l'information]

// BEGIN-DIAG
#let part(c, t) = node(
  (c, 0),
  text(size: 7pt, weight: "bold")[#t],
  stroke: 0.6pt,
  inset: 4pt,
  fill: white,
)
#let life(c, n) = edge((c, 0), (c, n), "-", stroke: (paint: luma(150), dash: "dashed", thickness: 0.5pt))
#let msg(a, b, k, t, ret: false) = edge(
  (a, k),
  (b, k),
  if ret { "-->" } else { "->" },
  label: text(size: 6pt, t),
  label-side: if b > a { left } else { right },
  label-sep: 1pt,
)

#diag-fig(
  diagram(
    spacing: (17mm, 6.5mm),
    part(0, [Utilisateur]),
    part(1, [Interface]),
    part(2, [ChatBackend]),
    part(3, [LLM (Ollama)]),
    part(4, [Serveur MCP]),
    part(5, [Moteur]),
    ..range(6).map(c => life(c, 14)),

    msg(0, 1, 1, ["je joue au milieu"]),
    msg(1, 2, 2, [`send(texte)`]),
    msg(2, 1, 3, [`status` (à chaque étape)], ret: true),
    msg(2, 3, 4, [messages + schémas des outils]),
    msg(3, 2, 5, [`tool call` : `play_turn(id, 2, 2)`], ret: true),
    msg(2, 4, 6, [`tools/call` (HTTP)]),
    msg(4, 5, 7, [validation, `play_human_turn`]),
    msg(5, 4, 8, [`GameView`], ret: true),
    msg(4, 2, 9, [résultat (JSON)], ret: true),
    msg(2, 3, 10, [historique + résultat de l'outil]),
    msg(3, 2, 11, [réponse en français], ret: true),
    msg(2, 1, 12, [`answer`, `done`], ret: true),
    msg(1, 0, 13, [plateau et réponse], ret: true),
  ),
  [Diagramme de séquence d'un tour de jeu. Flèches pleines : requêtes, flèches pointillées : retours.],
  scale-factor: 100%,
)
// END-DIAG

Un tour nécessite au moins deux appels au LLM : le premier émet le `tool call`, le dernier rédige la réponse à partir du résultat. C'est l'agent côté client, et non le LLM, qui appelle le serveur MCP. Les arguments sont validés côté serveur, et une erreur (argument invalide, coup illégal) revient au LLM comme résultat d'outil, ce qui lui permet de corriger son appel. Le moteur applique le coup de l'humain, puis fait jouer l'agent adverse avant de renvoyer l'état : c'est la principale source de latence. Pendant ce temps, l'interface lit les événements `status` pour afficher l'avancement.

#heading(level: 3)[Choix et hyperparamètres]

#figure(
  table(
    columns: (auto, auto, 1fr),
    stroke: 0.5pt + luma(140),
    inset: 4pt,
    align: (left, left, left),
    text(size: 8pt)[*Paramètre*], text(size: 8pt)[*Valeur*], text(size: 8pt)[*Justification*],
    text(size: 8pt)[Modèle],
    text(size: 8pt)[`qwen3:8b`],
    text(size: 8pt)[Supporte l'appel d'outils, compromis qualité / latence en local.],

    text(size: 8pt)[`reasoning`],
    text(size: 8pt)[`False`],
    text(size: 8pt)[Limite la latence : choisir un outil ne demande pas de longue réflexion.],

    text(size: 8pt)[`temperature`], text(size: 8pt)[0], text(size: 8pt)[Choix d'outils et d'arguments reproductibles.],
    text(size: 8pt)[`num_ctx`],
    text(size: 8pt)[4096],
    text(size: 8pt)[Suffit pour le prompt système, l'historique et un plateau, plus grand coûte mémoire et temps.],

    text(size: 8pt)[`MAX_HISTORY`],
    text(size: 8pt)[10 messages],
    text(
      size: 8pt,
    )[Borne le contexte, la coupe ne commence jamais au milieu d'un échange outil (un résultat orphelin désorienterait le modèle).],
  ),
  caption: [Hyperparamètres du client local.],
)

#heading(level: 3)[Problèmes rencontrés et limites]

- *Fiabilité d'un petit modèle.* Le modèle 8B peut poser une question inutile malgré des valeurs par défaut, remplir un argument de travers ou répondre sans appeler d'outil. Atténuations : contraintes Pydantic, descriptions de champs précises, prompt système court et impératif.
- *Erreurs qui se propagent.* Une erreur précoce dans la génération dérive ensuite. D'où l'état côté serveur et des messages d'erreur explicites, que le modèle exploite pour se corriger.
- *Contexte limité.* L'historique est tronqué, mais la partie n'est pas perdue puisque l'état reste sur le serveur (`get_game`).
- *Latence.* Au moins deux appels LLM par action, plusieurs secondes sur CPU.

#heading(level: 3)[Améliorations possibles]

- *Modèle plus puissant* : la solution de facilité. Une API cloud ou un modèle plus gros appelle mieux les outils, au prix du réseau, des quotas et de données hors de la machine. Avec LangChain et MCP, seul le constructeur du modèle change.
- *Modèle quantisé* (GGUF, par exemple Q4_K_M) : un modèle plus gros tient dans la même mémoire, pour une perte de précision souvent limitée.
- *Persistance des sessions* (SQLite ou JSON) : survie aux redémarrages, et pygame pourrait lire l'état en direct.
- *Évaluation systématique* : plutôt que de juger "à l'impression", écrire un jeu de requêtes types ("je joue au centre", "conseille-moi un coup", demandes ambiguës ou coups illégaux) avec l'outil et les arguments attendus. On mesurerait ensuite, pour chaque modèle (local, quantisé, cloud), la proportion de bons choix d'outils, d'arguments valides et le temps de réponse.

#pagebreak()
