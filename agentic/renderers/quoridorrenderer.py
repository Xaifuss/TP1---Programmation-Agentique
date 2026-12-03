from typing import Literal

from agentic.schemas import QuoridorState
from .baserenderer import Renderer


class QuoridorRenderer(Renderer):
    """
    Génère différentes représentations du Quoridor.
    """

    def render(
        self,
        state: QuoridorState,
        format: Literal["text", "image"],
    ):

        match format:

            case "text":
                return self._render_text(state)

            case "image":
                return self._render_image(state)

            case _:
                raise ValueError(
                    f"Format non supporté : {format}"
                )

    def _render_text(
        self,
        state: QuoridorState,
    ) -> str:
        """
        Affichage texte du plateau.

        Les cases sont notées '.', les pions X (joueur 1) et O (joueur 2).
        Un mur horizontal s'affiche '---' entre deux lignes, un mur vertical '|'
        entre deux colonnes. Les coordonnées de l'état sont en base 1.
        """

        n = state.size
        width = 2 * n - 1

        # Grille de caractères : les cases sont aux indices pairs,
        # les indices impairs sont les gouttières où s'affichent les murs.
        grid = [[" "] * width for _ in range(width)]
        for r in range(n):
            for c in range(n):
                grid[2 * r][2 * c] = "."

        for r, c in state.h_walls:              # base 1 -> base 0
            for k in range(3):
                grid[2 * (r - 1) + 1][2 * (c - 1) + k] = "-"
        for r, c in state.v_walls:
            for k in range(3):
                grid[2 * (r - 1) + k][2 * (c - 1) + 1] = "|"

        r1, c1 = state.player1_pos
        r2, c2 = state.player2_pos
        grid[2 * (r1 - 1)][2 * (c1 - 1)] = "X"
        grid[2 * (r2 - 1)][2 * (c2 - 1)] = "O"

        rows = ["  " + " ".join(str(c + 1) for c in range(n))]
        for i, line in enumerate(grid):
            text = "".join(line).rstrip()
            if i % 2 == 1 and not text:
                continue        # ligne de gouttière sans mur : omise pour garder un plateau compact
            label = str(i // 2 + 1) if i % 2 == 0 else " "
            rows.append(f"{label} " + text)

        rows.append("")
        rows.append(f"Murs restants : X = {state.walls_left[0]}, O = {state.walls_left[1]}")
        rows.append(f"X (joueur 1) vise la ligne {n}, O (joueur 2) vise la ligne 1")

        return "\n".join(rows)

    def _render_image(
        self,
        state: QuoridorState,
    ):
        """
        TODO :
        retourner une image PNG/base64 du plateau.
        """

        raise NotImplementedError(
            "Le rendu image n'est pas encore implémenté."
        )