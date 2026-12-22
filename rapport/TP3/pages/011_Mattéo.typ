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

#heading(level: 1)[Mattéo - Implémentation du Othello et amélioration du MCTS]

#heading(level: 2)[Ajout du jeu Othello]

#heading(level: 3)[But du jeu et règles]

Othello se joue à deux sur un plateau 8x8. Au départ, quatre pions occupent le centre en diagonale. Le joueur 1 (Noir, `X`) commence. À son tour, un joueur pose un pion sur une case vide, à condition d'encadrer au moins une ligne continue de pions adverses entre ce pion et un autre de ses pions, dans l'une des huit directions. Tous les pions ainsi encadrés sont retournés. Un joueur qui n'a aucun coup légal passe son tour. La partie s'arrête quand le plateau est plein ou quand aucun des deux joueurs ne peut jouer, et celui qui a le plus de pions gagne.

#heading(level: 3)[Intégration dans l'architecture]

Le jeu est ajouté sans modifier le moteur de jeu existant. Il suffit d'hériter de `Game` et d'implémenter son interface (`initial_state`, `actions`, `result`, `is_terminal`, `winner`, `evaluate`, `display`), ce qui rend les algorithmes de recherche (Minimax, alpha-bêta, MCTS) directement utilisables. Côté interface, un renderer Othello est enregistré dans `GAME_RENDERERS` et le jeu est ajouté au menu de sélection. Contrairement à Isolation, l'évaluation n'est pas dans une classe séparée, elle est directement dans `Othello`, avec la constante `POSITION_WEIGHTS`.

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
      <oth>,
      "Othello",
      ("- size : int", "- blank : int"),
      (
        "+ initial_state()",
        "+ player_to_move(s)",
        "+ actions(s)",
        "+ result(s, a)",
        "+ winner(s)",
        "+ is_terminal(s)",
        "+ evaluate(s, p)",
        "- _flips_for_move(b, p, a)",
        "- _legal_moves(b, p)",
        "...",
      ),
      neuf: true,
    ),
    cls(
      (3, 0),
      <state>,
      "OthelloState",
      ("+ board : tuple", "+ current_player : int"),
      ("(NamedTuple immuable)",),
      neuf: true,
    ),

    // Hiérarchie des renderers
    cls((1, 3), <rend>, "GameRenderer", ("...",), ("+ draw(surf, rect, game, state)", "..."), abstrait: true),
    cls((0, 4), <tttr>, "TicTacToeRenderer", ("...",), ("...",)),
    cls((1, 4), <c4r>, "ConnectFourRenderer", ("...",), ("...",)),
    cls(
      (2, 4),
      <othr>,
      "OthelloRenderer",
      ("...",),
      ("+ draw(...)", "..."),
      neuf: true,
    ),

    // Héritage
    edge(<ttt>, <game>, "-|>"),
    edge(<c4>, <game>, "-|>"),
    edge(<oth>, <game>, "-|>"),
    edge(<tttr>, <rend>, "-|>"),
    edge(<c4r>, <rend>, "-|>"),
    edge(<othr>, <rend>, "-|>"),

    // Association et dépendance
    edge(<oth>, <state>, "->", label: [`état`], label-side: left),
    edge(<othr>, <oth>, "-->", label: ["utilise"], label-side: left),
  ),
  [Diagramme de classes local. En vert : les classes ajoutées. Les noms en italique désignent des classes abstraites.],
  scale-factor: 100%,
)

#heading(level: 3)[Modélisation]

- *État* : `OthelloState(board, current_player)`, un `NamedTuple` immuable et hashable. `board` est un tuple de tuples 8x8 à trois valeurs possibles (`blank`, `player1`, `player2`).
- *Joueur courant* : il est stocké dans l'état et non déduit d'une parité, car un joueur sans coup légal passe son tour, le même joueur peut alors jouer deux fois de suite dans la séquence des coups.
- *Action* : `(ligne, colonne)` indexée à partir de zéro, ou la valeur spéciale `PASS`. `actions` ne renvoie `[PASS]` que si le joueur n'a aucun coup légal et que la partie n'est pas terminée, et `result` refuse un passe illégal.
- *Coup légal* : case vide d'où au moins une des huit directions mène, à travers une ligne continue de pions adverses, à un pion du joueur (`_flips_for_move` renvoie les pions à retourner, et un coup est légal si cette liste est non vide).
- *Fin de partie* : plateau plein, ou aucun des deux joueurs ne peut jouer. Le gagnant est celui qui a le plus de pions (`winner` renvoie `None` en cas d'égalité).

Comme `PASS` est une action comme une autre, les simulations aléatoires du MCTS se terminent sans traitement particulier, et l'utilité par défaut de `Game` (+1, 0, -1) convient.

#heading(level: 3)[Fonction d'évaluation]

L'évaluation combine trois termes : un terme positionnel, un terme de mobilité et un terme de nombre de pions. Le premier utilise la grille de poids (a). Les coins valent 100, car un coin ne peut jamais être retourné. Les cases voisines d'un coin sont pénalisées (−20 sur les bords, −50 en diagonale), car les occuper offre souvent le coin à l'adversaire. Le deuxième terme compte les coups légaux de chaque joueur, et le troisième la différence de pions. La grille (b) illustre le calcul sur une position réelle, obtenue après quatre demi-coups.

#let N = 8
#let cs = 7mm
#let board(body, fill) = grid(
  columns: (cs,) * N, rows: (cs,) * N,
  stroke: 0.5pt + luma(140), align: center + horizon,
  ..range(N).map(r => range(N).map(c => grid.cell(fill: fill(r, c), body(r, c)))).flatten(),
)

// (a) poids positionnels (POSITION_WEIGHTS)
#let pw = (
  (100, -20, 10, 5, 5, 10, -20, 100),
  (-20, -50, -2, -2, -2, -2, -50, -20),
  (10, -2, 5, 1, 1, 5, -2, 10),
  (5, -2, 1, 0, 0, 1, -2, 5),
  (5, -2, 1, 0, 0, 1, -2, 5),
  (10, -2, 5, 1, 1, 5, -2, 10),
  (-20, -50, -2, -2, -2, -2, -50, -20),
  (100, -20, 10, 5, 5, 10, -20, 100),
)
#let wfill(r, c) = {
  let v = pw.at(r).at(c)
  if v > 0 {
    color.mix((rgb("#2e9e5b"), v * 1%), (white, 100% - v * 1%))
  } else if v < 0 {
    color.mix((rgb("#d9534f"), -v * 1.4%), (white, 100% - (-v) * 1.4%))
  } else { white }
}

// (b) position d'exemple : X (noir) joue
#let px = ((3, 2), (3, 3), (4, 3))
#let po = ((2, 2), (2, 3), (2, 4), (3, 4), (4, 4))
#let coups = ((1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5))

#figure(
  grid(
    columns: 2,
    column-gutter: 14mm,
    align(center, stack(
      spacing: 3mm,
      board(
        (r, c) => text(size: 6pt)[#pw.at(r).at(c)],
        wfill,
      ),
      text(size: 8pt)[(a) Poids positionnels $p$],
    )),
    align(center, stack(
      spacing: 3mm,
      board(
        (r, c) => if px.contains((r, c)) {
          circle(radius: 2.6mm, fill: black)
        } else if po.contains((r, c)) {
          circle(radius: 2.6mm, fill: white, stroke: 0.6pt + black)
        } else if coups.contains((r, c)) {
          circle(radius: 0.9mm, fill: rgb("#2f6fdb"))
        } else { [] },
        (r, c) => rgb("#3f9b64"),
      ),
      text(size: 8pt)[(b) Exemple : X (noir) joue, ses coups légaux sont marqués d'un point bleu],
    )),
  ),
  caption: [Les composantes de l'évaluation.],
)

Le score, du point de vue du joueur évalué $J$ face à son adversaire $A$, est :

$ S(J) = underbrace(sum_(i,j) p_(i,j) thin s_(i,j), "position") + underbrace(w_m (m_J - m_A), "mobilité") + underbrace(w_d (d_J - d_A), "pions") $

où :
- $p_(i,j)$ : poids positionnel de la case $(i, j)$ (grille (a)), et $s_(i,j) = +1$ si la case porte un pion de $J$, $-1$ si elle porte un pion de $A$, $0$ si elle est vide
- $m_J$, $m_A$ : nombre de coups légaux de $J$ et de $A$ dans la position
- $d_J$, $d_A$ : nombre de pions de $J$ et de $A$
- $w_m = 5$ : poids de la mobilité
- $w_d = 2$ : poids du nombre de pions

À l'état terminal, l'évaluation retourne directement $+10 thin 000$ si $J$ gagne, $-10 thin 000$ s'il perd, et $0$ en cas d'égalité. Le poids du nombre de pions est volontairement faible : en début et milieu de partie, avoir beaucoup de pions n'est pas un avantage, car cela donne de la mobilité à l'adversaire. Pour la position (b), X a $m_X = 9$ coups contre $m_O = 5$ pour O, mais seulement 3 pions contre 5. Le terme positionnel vaut $(0 + 0 + 1) - (5 + 1 + 1 + 0 + 0) = -6$, et :

$ S("X") = (1 - 7) + 5 times (9 - 5) + 2 times (3 - 5) = -6 + 20 - 4 = 10 $

La mobilité, mieux valorisée que les pions, rend la position favorable à X malgré son retard en nombre de pions.

// TODO : capture d'écran d'une partie dans l'interface
// #figure(
//   image("../assets/othello_exemple.png", width: 60%),
//   caption: [Partie d'Othello dans l'interface.],
// )

#heading(level: 2)[Mémoire persistante du MCTS]

#heading(level: 3)[Problème et principe]

Un MCTS classique oublie tout : à chaque coup, il construit un arbre de simulations, choisit un coup, puis jette l'arbre. L'objectif est de lui donner une mémoire qui survit au programme, pour que les positions déjà rencontrées ne soient pas ré-évaluées depuis zéro.

Pour chaque état rencontré, on mémorise le nombre $n_s$ de simulations passées par cet état et la somme $v_s$ des récompenses obtenues (+1 victoire, 0 nul, -1 défaite), dans un dictionnaire `table[état] = [n, v]` sauvegardé dans un fichier. Au lancement, la table est rechargée, et les nœuds de l'arbre reprennent leurs statistiques au lieu de partir de $(0, 0)$. Cela fonctionne parce que les états des jeux sont immuables et hashables (contrat de `Game`) : ils servent directement de clés. Pour Othello, la clé inclut aussi le joueur courant (`OthelloState`), donc deux positions identiques avec un joueur différent au trait ne sont pas confondues.

#heading(level: 3)[Intégration]

La mémoire ne modifie ni les jeux ni les autres agents. Trois éléments sont touchés :

- `MCTSAgent` : paramètres `memory_path` et `learn`, table `table`, chargement par `pickle` à la création, méthode `save()`.
- `GameMenuScreen` : un bouton *Mémoire MCTS ON/OFF*, visible seulement si un joueur est MCTS, et un fichier par jeu détecté automatiquement (`memory/mcts_othello.pkl`, etc.).
- `GameRunScreen` : sauvegarde à la fin de chaque partie et au retour au menu.

Le fichier n'est lu qu'une fois, au démarrage : ensuite la table vit en mémoire vive et c'est elle qui est consultée et mise à jour pendant la recherche. Si les deux joueurs sont MCTS, ils partagent le même dictionnaire, sinon le second écraserait le fichier du premier à la sauvegarde.

#heading(level: 3)[Modification de l'algorithme]

Les quatre phases du MCTS restent identiques (sélection UCT, expansion, simulation aléatoire, rétropropagation). Deux étapes changent : 

*Création d'un nœud* : ses statistiques sont reprises de la table.

```python
visits, value_p1 = table.get(state, (0, 0.0))
self.visits = visits
self.value = value_p1 * sign
```

*Rétropropagation* : on met à jour le nœud et la table (si `learn` est vrai).

```python
node.visits += 1
node.value += reward
if self.learn:
    entry = self.table.setdefault(node.state, [0, 0.0])
    entry[0] += 1
    entry[1] += reward * sign
```

Un nœud nouvellement créé est rétropropagé immédiatement, donc tout enfant a au moins une visite avant d'être sélectionné par UCT : pas de division par zéro.

#heading(level: 3)[Le point délicat : le point de vue]

La récompense est calculée du point de vue du joueur qui lance la recherche (`root_player`) : $r = +1$ s'il gagne. Stockée telle quelle dans un fichier, la valeur devient fausse dès que l'agent change de camp : un état bon pour le joueur 1 serait relu comme bon pour le joueur 2.

La solution est de fixer une convention : *la table est toujours exprimée du point de vue du joueur 1*, et on convertit avec un signe

$ sigma = cases(+1 quad "si le joueur qui cherche est le joueur 1", -1 quad "sinon") $

- à l'écriture (rétropropagation) : $v_s <- v_s + sigma dot r$
- à la lecture (création d'un nœud) : $v = sigma dot v_s$

Comme $sigma^2 = 1$, ce qui est écrit avec un camp est relu correctement avec l'autre.

#figure(
  table(
    columns: (auto, auto, auto, 1fr),
    stroke: 0.5pt + luma(140),
    inset: 4pt,
    align: (left, left, left, left),
    text(size: 8pt)[*Agent*], text(size: 8pt)[*$sigma$*], text(size: 8pt)[*Valeur lue*], text(size: 8pt)[*Interprétation*],
    text(size: 8pt)[Joueur 1], text(size: 8pt)[+1], text(size: 8pt)[+6], text(size: 8pt)[État favorable à moi],
    text(size: 8pt)[Joueur 2], text(size: 8pt)[-1], text(size: 8pt)[-6], text(size: 8pt)[État défavorable à moi],
  ),
  caption: [Exemple : un état stocké avec $v_s = +6$ (favorable au joueur 1).],
)

#heading(level: 3)[Résultats]

#figure(
  image("../assets/Othello_exemple.png", width: 100%),
  caption: [Plateau du jeu Othello dans AUSSI],
)


#pagebreak()
