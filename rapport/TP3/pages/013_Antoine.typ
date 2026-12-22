#import "../template/macro.typ": diag-fig
#import "@preview/fletcher:0.6.0": diagram, edge, node

#heading(level: 1)[Antoine - Implémentation du gomoku et du speech to text]

#heading(level: 2)[Ajout du jeu Gomoku]

#heading(level: 3)[Règles et intégration]

Au Gomoku, les pions se posent sur les intersections d'un plateau. Le premier joueur qui aligne $k$ pions gagne ; la partie est nulle si le plateau est plein. Nous avons retenu 7 × 7 intersections et $k = 5$, un plateau 19 × 19 étant trop grand pour une recherche Minimax dans un temps raisonnable.

Le jeu hérite de `Game` (`games/gomoku.py`) et se branche sans modifier le moteur. Trois éléments sont enregistrés dans le registre `GAMES` : `GomokuAdapter` (convertit les coordonnées de la base 1 vers la base 0 et formate les coups pour le LLM), `GomokuState` (modèle Pydantic de la grille) et un `GomokuRenderer` textuel pour le chat. Côté interface, un renderer pygame dessine les pions sur les intersections et associe un clic à l'intersection la plus proche.

#heading(level: 3)[Modélisation]

- *État* : tuple de tuples 7 × 7 immuable, ce qui permet de simuler des coups sans modifier la partie.
- *Action* : couple (ligne, colonne) d'une intersection vide (49 au premier coup).
- *Joueur courant* : déterminé en comptant les pions posés.
- *Fin de partie* : $k$ pions alignés dans l'une des quatre directions, ou plateau plein.

#heading(level: 3)[Fonction d'évaluation]

Minimax ne pouvant pas atteindre la fin de la partie, il lui faut une note pour les positions intermédiaires. Comme pour le puissance 4, nous utilisons des fenêtres : ensembles de $k$ intersections alignées où un alignement gagnant pourrait se former. Il y en a 60 sur notre plateau, indépendantes des pions : elles sont calculées une seule fois à la création du jeu.

Pour le joueur évalué $J$, une fenêtre $f$ contient $m_f$ pions de $J$ et $a_f$ pions adverses. Si elle contient des pions des deux joueurs, elle ne vaut rien. Le score est :

$ S(J) = sum_(f in F) s(f) quad "avec" quad s(f) = cases(
  w(m_f) & "si " a_f = 0 " et " m_f > 0,
  -lambda thin w(a_f) & "si " m_f = 0 " et " a_f > 0,
  0 & "sinon"
) $

où $w(n) = 10^n$ pour $n < k$, $w(k) = 10^9$ (victoire) et $lambda = 1.01$, qui favorise légèrement la défense à menace égale.

#let gn = 7
#let gstep = 7.5mm
#let gcount = (
  (3, 4, 5, 4, 5, 4, 3),
  (4, 6, 7, 7, 7, 6, 4),
  (5, 7, 10, 10, 10, 7, 5),
  (4, 7, 10, 12, 10, 7, 4),
  (5, 7, 10, 10, 10, 7, 5),
  (4, 6, 7, 7, 7, 6, 4),
  (3, 4, 5, 4, 5, 4, 3),
)

// Position réelle obtenue par deux agents Minimax jouant l'un contre l'autre (X commence).
#let gx = ((2, 3), (2, 5), (3, 3), (3, 5), (4, 2), (4, 4), (5, 3))
#let go = ((2, 1), (2, 2), (2, 4), (3, 4), (4, 3), (4, 5), (5, 2))

#let gboard(xs, os) = {
  let m = 4mm
  let side = gstep * (gn - 1)
  let r = gstep * 0.38
  box(width: side + 2 * m, height: side + 2 * m, {
    place(top + left, rect(width: side + gstep * 0.7, height: side + gstep * 0.7, fill: rgb("#e6c47f"), stroke: none, radius: 2pt), dx: m - gstep * 0.35, dy: m - gstep * 0.35)
    for i in range(gn) {
      place(top + left, dx: m, dy: m + i * gstep, line(length: side, stroke: 0.5pt + luma(60)))
      place(top + left, dx: m + i * gstep, dy: m, line(angle: 90deg, length: side, stroke: 0.5pt + luma(60)))
      place(top + left, dx: 0mm, dy: m + i * gstep - 1.5mm, box(width: m - 1mm, align(right, text(size: 5pt)[#(i + 1)])))
      place(top + left, dx: m + i * gstep - 1.5mm, dy: 0mm, box(width: 3mm, align(center, text(size: 5pt)[#(i + 1)])))
    }
    for (row, col) in xs {
      place(top + left, dx: m + col * gstep - r, dy: m + row * gstep - r, circle(radius: r, fill: black, stroke: none))
    }
    for (row, col) in os {
      place(top + left, dx: m + col * gstep - r, dy: m + row * gstep - r, circle(radius: r, fill: white, stroke: 0.5pt + luma(60)))
    }
  })
}

#figure(
  grid(
    columns: 2,
    column-gutter: 14mm,
    align(center + horizon, stack(
      spacing: 3mm,
      grid(
        columns: (gstep,) * gn,
        rows: (gstep,) * gn,
        stroke: 0.5pt + luma(140),
        align: center + horizon,
        ..gcount
          .flatten()
          .map(v => grid.cell(
            fill: color.mix((rgb("#2e9e5b"), v / 12 * 80%), (white, 100% - v / 12 * 80%)),
            text(size: 7pt)[#v],
          )),
      ),
      text(size: 8pt)[(a) Fenêtres par intersection],
    )),
    align(center + horizon, stack(
      spacing: 3mm,
      gboard(gx, go),
      text(size: 8pt)[(b) Position après 14 coups (X noir)],
    )),
  ),
  caption: [Évaluation du Gomoku. La position (b) vient de deux agents Minimax face à face.],
)

La grille (a) explique que l'IA ouvre au centre sans table de poids positionnels : le centre appartient à 12 fenêtres, soit $12 times 10 = 120$ points pour un premier pion, contre 30 dans un coin. Nous l'avons vérifié aux profondeurs 1, 2 et 3.

#heading(level: 3)[Résultats]

Avec une à deux secondes de réflexion, Minimax atteint la profondeur 3, parfois 4. Dans nos essais, il joue un coup gagnant quand il existe et bloque les menaces. La faible profondeur, due aux 49 coups possibles, est la principale limite. On pourrait ordonner les coups du centre vers les bords, pour que l'élagage coupe plus tôt, et distinguer les alignements ouverts des alignements bloqués.

#heading(level: 2)[Saisie vocale : speech to text]

#heading(level: 3)[Choix du modèle]

Le chat accepte la dictée grâce à un bouton « Micro » et à la classe `SpeechToText` (`agentic/speech.py`). Il s'agit de reconnaissance vocale uniquement : AUSSI ne parle pas. Nous utilisons Whisper (`faster-whisper`, modèle `small`) car il fonctionne en local, sans coût et sans envoyer l'audio à un tiers, et gère bien le français. Il s'exécute sur le processeur en `int8`, ce qui laisse la mémoire graphique au LLM. Nous ne l'avons pas comparé à d'autres systèmes.

#heading(level: 3)[Fonctionnement]

#let sbox(pos, t) = node(
  pos,
  text(size: 7pt)[#t],
  shape: rect,
  stroke: 0.6pt,
  inset: 4pt,
  fill: white,
)

#diag-fig(
  diagram(
    spacing: (9mm, 10mm),
    sbox((0, 0), [Clic *Micro* \ `start()`]),
    sbox((1, 0), [Enregistrement \ par blocs de son]),
    sbox((2, 0), [Clic *Stop* \ `stop()`]),
    sbox((3, 0), [Thread : \ Whisper]),
    sbox((4, 0), [File \ `events`]),
    sbox((5, 0), [Zone de \ saisie]),
    edge((0, 0), (1, 0), "->"),
    edge((1, 0), (2, 0), "->"),
    edge((2, 0), (3, 0), "->"),
    edge((3, 0), (4, 0), "->"),
    edge((4, 0), (5, 0), "->"),
  ),
  [Parcours d'une dictée dans le chat.],
  scale-factor: 100%,
)

La durée de parole étant inconnue à l'avance, le son (mono, 16 kHz) arrive par petits blocs, stockés par une fonction de rappel pendant que l'interface reste réactive. Au clic sur « Stop », les blocs sont assemblés et transcrits dans un thread séparé, pour ne pas figer pygame. Le résultat revient par une file thread-safe, lue à chaque image par l'écran de chat. Whisper reçoit l'enregistrement complet : la transcription n'est pas en direct.

Quelques réglages aident la transcription : langue fixée à `fr`, filtre de silences (`vad_filter`) et un vocabulaire de départ (« gomoku, ligne, colonne »). Le modèle n'est chargé qu'à la première dictée, ce qui accélère le démarrage.

#heading(level: 3)[Intégration et limites]

Le texte transcrit est placé dans la zone de saisie, puis suit le chemin habituel (`ChatBackend`, LLM, outils MCP) : le LLM ne reçoit jamais d'audio, et ni le serveur MCP ni le moteur ne changent. Le message n'est pas envoyé automatiquement, afin de pouvoir corriger une erreur de transcription.

Nous n'avons pas mesuré la précision de la transcription, qui peut se dégrader avec du bruit. La première dictée est plus lente (chargement du modèle, téléchargé à la première utilisation). Pistes : envoi automatique et synthèse vocale.
