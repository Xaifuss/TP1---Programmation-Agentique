from .baseadapter import GameAdapter
from games.quoridor import Quoridor, MOVE, HWALL, VWALL

from agentic.schemas import QuoridorState

BOARD_SIZE = 9   # plateau par défaut de games.quoridor.Quoridor

# Valeurs acceptées pour le paramètre `action` du LLM -> type d'action natif
ACTION_KINDS = {
    "move": MOVE,
    "wall_h": HWALL,
    "wall_v": VWALL,
}


class QuoridorAdapter(GameAdapter):
    """
    Adaptation du Quoridor pour le moteur générique.

    Contrairement aux autres jeux, un coup ne se résume pas à (row, col) :
    il faut aussi préciser s'il s'agit d'un déplacement de pion ou d'un mur
    (horizontal / vertical). Le paramètre `action` porte cette information.

    Toutes les coordonnées exposées au LLM sont en base 1.

        action="move"   : déplacer le pion en (row, col), 1 à 9
        action="wall_h" : mur horizontal posé SOUS la ligne `row`,
                          couvrant les colonnes `col` et `col`+1   (1 à 8)
        action="wall_v" : mur vertical posé À DROITE de la colonne `col`,
                          couvrant les lignes `row` et `row`+1     (1 à 8)
    """

    name = "quoridor"

    def create_game(self):
        return Quoridor()

    def parse_move(
        self,
        row: int | None,
        col: int | None,
        action: str | None = None,
    ):
        """
        Arguments du LLM (base 1) -> action native ('M'|'H'|'V', ligne, colonne) en base 0.

        Sans `action`, on considère que c'est un déplacement de pion.
        """
        size = BOARD_SIZE

        kind_name = (action or "move").strip().lower()
        if kind_name not in ACTION_KINDS:
            raise ValueError(
                f"Pour le quoridor, 'action' doit valoir 'move', 'wall_h' ou 'wall_v' (reçu : '{action}')."
            )
        if row is None or col is None:
            raise ValueError("Pour le quoridor, il faut 'row' ET 'col' (et 'action' pour poser un mur).")

        kind = ACTION_KINDS[kind_name]
        high = size if kind == MOVE else size - 1   # un mur couvre 2 cases : ancre de 1 à size-1
        if not (1 <= row <= high) or not (1 <= col <= high):
            raise ValueError(
                f"Pour le quoridor avec action='{kind_name}', 'row' et 'col' doivent être compris entre 1 et {high}."
            )

        return (kind, row - 1, col - 1)

    def format_move(self, move):
        """
        Action native -> texte compréhensible, avec les arguments à renvoyer
        à l'outil play_turn entre crochets (utile pour suggest_move et last_ai_move).
        """
        kind, r, c = move
        row, col = r + 1, c + 1

        if kind == MOVE:
            return f"pion en ligne {row}, colonne {col} [action=move, row={row}, col={col}]"
        if kind == HWALL:
            return (
                f"mur horizontal sous la ligne {row}, colonnes {col}-{col + 1} "
                f"[action=wall_h, row={row}, col={col}]"
            )
        return (
            f"mur vertical à droite de la colonne {col}, lignes {row}-{row + 1} "
            f"[action=wall_v, row={row}, col={col}]"
        )

    def legal_moves(self, game, state):
        """
        Il y a jusqu'à ~130 coups légaux (surtout des murs) : on les compacte pour ne pas
        saturer le contexte du LLM. Le format reprend les arguments de play_turn.

        Les murs sont regroupés : les lignes `row` qui acceptent exactement les mêmes colonnes
        sont fusionnées, et les colonnes consécutives écrites en plage ("1-8").
        Chaque ligne wall_* décrit un produit complet : toute combinaison row x col listée est légale.
        """
        moves = []
        walls = {HWALL: {}, VWALL: {}}   # kind -> {ligne: [colonnes]}

        for kind, r, c in game.actions(state):
            if kind == MOVE:
                moves.append(f"(row={r + 1}, col={c + 1})")
            else:
                walls[kind].setdefault(r + 1, []).append(c + 1)

        result = []
        if moves:
            result.append("action=move : " + ", ".join(moves))

        for kind, name in ((HWALL, "wall_h"), (VWALL, "wall_v")):
            by_cols = {}                 # (colonnes légales) -> [lignes qui les acceptent]
            for row in sorted(walls[kind]):
                by_cols.setdefault(tuple(sorted(walls[kind][row])), []).append(row)
            for cols, rows in by_cols.items():
                result.append(
                    f"action={name} : row parmi {self._ranges(rows)}, col parmi {self._ranges(cols)}"
                )
        return result

    @staticmethod
    def _ranges(numbers):
        """[1, 2, 3, 5, 6, 8] -> "1-3, 5-6, 8"."""
        numbers = sorted(numbers)
        parts, start, prev = [], numbers[0], numbers[0]
        for n in numbers[1:] + [None]:
            if n is not None and n == prev + 1:
                prev = n
                continue
            parts.append(str(start) if start == prev else f"{start}-{prev}")
            if n is not None:
                start = prev = n
        return ", ".join(parts)

    def build_state(self, state):
        return QuoridorState(
            player1_pos=[state.pawns[0][0] + 1, state.pawns[0][1] + 1],
            player2_pos=[state.pawns[1][0] + 1, state.pawns[1][1] + 1],
            walls_left=list(state.walls_left),
            h_walls=[[r + 1, c + 1] for r, c in sorted(state.hwalls)],
            v_walls=[[r + 1, c + 1] for r, c in sorted(state.vwalls)],
            turn_count=state.plies,
        )