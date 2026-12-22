#heading(level: 1)[Thomas - Implémentation du Quoridor et de la manipulation Excel]

#heading(level: 2)[Ajout du jeu Quoridor]

#heading(level: 3)[Règles et fonctionnement]

Le Quoridor est un jeu de stratégie pour deux joueurs qui se déplacent sur un plateau de 9 × 9 cases. Chaque joueur doit atteindre la rangée opposée à sa position de départ. À chaque tour, il peut déplacer son pion ou placer un mur afin de ralentir son adversaire. Chaque joueur dispose initialement de dix murs.

#heading(level: 3)[Intégration dans le moteur de jeu]

L'intégration du Quoridor reprend l'architecture générale du moteur présentée en 2.1.2. Elle repose sur un adaptateur spécifique, `QuoridorAdapter`, qui fait le lien entre les règles du jeu et le moteur générique utilisé par les différents agents. Ce composant permet de conserver une architecture commune tout en prenant en charge les particularités du Quoridor, notamment les trois types d'actions possibles : déplacer un pion, placer un mur horizontal ou placer un mur vertical.

#heading(level: 3)[Modélisation]

- * État * : structure `QuoridorState` contenant les positions des deux pions, les murs horizontaux et verticaux placés sur le plateau, le nombre de murs restants pour chaque joueur et le nombre de demi-coups effectués.
- * Action * : déplacement d'un pion vers une case adjacente, ou placement d'un mur horizontal ou vertical, identifié par ses coordonnées.
- * Joueur courant * : déterminé à partir de la parité du nombre de demi-coups effectués, qui permet d'alterner entre les deux joueurs.
- * Fin de partie * : la partie se termine lorsqu'un joueur atteint sa rangée d'arrivée. Une limite de 200 demi-coups permet également d'interrompre une partie qui se prolonge trop longtemps.

#heading(level: 3)[Calcul du score]

L'évaluation d'un état repose sur trois critères : la distance restante jusqu'à l'objectif, le nombre de murs disponibles et l'issue de la partie. Pour mesurer la progression des joueurs, un parcours en largeur calcule le plus court chemin possible vers la rangée d'arrivée en tenant compte des murs présents. Cette méthode permet de prendre en compte les détours imposés par les obstacles.

Le score heuristique combine les différences de distance et de ressources entre les deux joueurs :


$ S(J) = underbrace(w_A (d_"adv" - d_"joueur"), "proximité à la cible") + underbrace(w_m (m_"joueur" - m_"adv"), "murs restants") $

où :
- $d_"joueur"$, $d_"adv"$ : distances restantes jusqu'à l'objectif pour chaque joueur
- $m_"joueur"$, $m_"adv"$ : nombres de murs restants pour chaque joueur
- $w_A = 10$ : poids de la mobilité
- $w_m = 3$ : poids associé aux murs restants

#heading(level: 3)[Résultats]

#figure(
  image("../assets/quoridor_simulateur.png", width: 85%),
  caption: [Plateau de Quoridor affiché dans le simulateur.]
) <quoridor-figure>





#heading(level: 2)[Manipulation de tableurs]

#heading(level: 3)[Objectif et architecture]

La seconde fonctionnalité développée permet à l'agent de manipuler des classeurs Excel en langage naturel. L'utilisateur peut demander une analyse de ses données, effectuer des calculs ou modifier un tableau sans intervenir directement dans les cellules. Le fonctionnement repose sur le moteur agentic/excel/engine.py, complété par des modules dédiés à la lecture des données, aux expressions et aux schémas des outils.

L'agent interprète la demande et sélectionne l'opération appropriée, tandis que le moteur Python exécute les calculs et les modifications. Les outils sont exposés par mcp_tools.py au moyen du protocole MCP, ce qui permet leur utilisation depuis l'architecture conversationnelle existante.

#heading(level: 3)[Lecture et analyse des données]

L'outil excel_describe permet de découvrir les classeurs disponibles et d'examiner leur structure, notamment les feuilles, les colonnes et les types de données. L'outil excel_read permet ensuite de consulter les lignes d'une feuille, avec des possibilités de filtrage, de tri et de sélection des colonnes. La lecture est paginée afin de limiter la quantité d'informations transmise au modèle de langage.

Pour les analyses numériques, excel_compute réalise des opérations telles que la somme, la moyenne, le minimum, le maximum, la médiane ou le comptage des valeurs. Les résultats peuvent également être filtrés ou regroupés selon une colonne. Les calculs sont ainsi effectués directement par Python, ce qui évite de dépendre uniquement du modèle de langage pour produire des résultats arithmétiques.

#heading(level: 3)[Modification des classeurs]

Plusieurs outils permettent de modifier les données. excel_update remplace des valeurs ciblées, tandis que excel_append ajoute des lignes à un tableau. L'outil excel_add_column permet de créer une colonne contenant une valeur constante ou le résultat d'une expression calculée à partir d'autres colonnes.

Les figures suivantes illustrent un exemple de modification d'un classeur. La première capture montre les données initiales, tandis que la seconde présente le résultat obtenu après l'intervention de l'agent.

L'outil excel_undo permet d'annuler la dernière modification effectuée. Le moteur comporte également des contrôles sur les noms de fichiers, de feuilles et de colonnes, ainsi qu'un mécanisme de verrouillage des écritures concurrentes. Ces précautions contribuent à limiter les erreurs lors de la manipulation des classeurs.

#figure(
grid(
columns: (1fr, 1fr),
gutter: 10pt,
image("../assets/Etudiants_base.png", width: 100%),
image("../assets/Etudiants_base_moyenne.png", width: 100%),
),
caption: [Comparaison du tableau Excel avant et après sa modification par l'agent.]
) <excel-figure>

#pagebreak()
