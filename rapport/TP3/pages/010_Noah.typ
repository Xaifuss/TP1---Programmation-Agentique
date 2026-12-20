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
    edge(<isor>, <iso>, "-->", label: [«utilise»], label-side: left),
  ),
  [Diagramme de classes local. En vert : les classes ajoutées. Les noms en italique désignent des classes abstraites.],
  scale-factor: 100%,
)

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


A remplir

