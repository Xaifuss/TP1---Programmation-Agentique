from typing import NamedTuple

from .game import Game


BOARD_SIZE = 8
PASS = "pass"
DIRECTIONS = (
    (-1, -1), (-1, 0), (-1, 1),
    (0, -1),             (0, 1),
    (1, -1),  (1, 0),    (1, 1),
)

POSITION_WEIGHTS = (
    (100, -20, 10, 5, 5, 10, -20, 100),
    (-20, -50, -2, -2, -2, -2, -50, -20),
    (10, -2, 5, 1, 1, 5, -2, 10),
    (5, -2, 1, 0, 0, 1, -2, 5),
    (5, -2, 1, 0, 0, 1, -2, 5),
    (10, -2, 5, 1, 1, 5, -2, 10),
    (-20, -50, -2, -2, -2, -2, -50, -20),
    (100, -20, 10, 5, 5, 10, -20, 100),
)


class OthelloState(NamedTuple):
    board: tuple
    current_player: int


class Othello(Game):
    """Othello standard sur un plateau 8x8.

    L'état contient le plateau immuable et le joueur qui doit jouer.
    Une action est une paire (ligne, colonne), indexée à partir de zéro.
    """

    def __init__(self, player1=1, player2=2):
        super().__init__(player1, player2)
        self.size = BOARD_SIZE
        self.blank = 0

    def initial_state(self):
        board = [[self.blank for _ in range(self.size)] for _ in range(self.size)]
        middle = self.size // 2
        board[middle - 1][middle - 1] = self.player2
        board[middle - 1][middle] = self.player1
        board[middle][middle - 1] = self.player1
        board[middle][middle] = self.player2
        return OthelloState(tuple(tuple(row) for row in board), self.player1)

    def _other_player(self, player):
        return self.player2 if player == self.player1 else self.player1

    def _flips_for_move(self, board, player, action):
        try:
            row, col = action
        except (TypeError, ValueError):
            return ()

        if (
            not isinstance(row, int)
            or not isinstance(col, int)
            or not (0 <= row < self.size and 0 <= col < self.size)
            or board[row][col] != self.blank
        ):
            return ()

        opponent = self._other_player(player)
        flips = []
        for row_step, col_step in DIRECTIONS:
            line = []
            r, c = row + row_step, col + col_step
            while (
                0 <= r < self.size
                and 0 <= c < self.size
                and board[r][c] == opponent
            ):
                line.append((r, c))
                r += row_step
                c += col_step

            if line and 0 <= r < self.size and 0 <= c < self.size:
                if board[r][c] == player:
                    flips.extend(line)

        return tuple(flips)

    def _legal_moves(self, board, player):
        return [
            (row, col)
            for row in range(self.size)
            for col in range(self.size)
            if self._flips_for_move(board, player, (row, col))
        ]

    def _has_legal_move(self, board, player):
        return bool(self._legal_moves(board, player))

    def player_to_move(self, state):
        return state.current_player

    def actions(self, state):
        if self.is_terminal(state):
            return []

        player = self.player_to_move(state)
        moves = self._legal_moves(state.board, player)
        if moves:
            return moves
        return [PASS]

    def is_legal(self, state, action):
        return action in self.actions(state)

    def result(self, state, action):
        player = self.player_to_move(state)
        opponent = self._other_player(player)

        if action == PASS:
            if (
                self._has_legal_move(state.board, player)
                or not self._has_legal_move(state.board, opponent)
            ):
                raise ValueError("Illegal pass")
            return OthelloState(state.board, opponent)

        flips = self._flips_for_move(state.board, player, action)
        if not flips:
            raise ValueError("Illegal move")

        row, col = action
        board = [list(line) for line in state.board]
        board[row][col] = player
        for flip_row, flip_col in flips:
            board[flip_row][flip_col] = player
        board = tuple(tuple(line) for line in board)

        return OthelloState(board, opponent)

    def disc_counts(self, state):
        return {
            self.player1: sum(row.count(self.player1) for row in state.board),
            self.player2: sum(row.count(self.player2) for row in state.board),
        }

    def winner(self, state):
        counts = self.disc_counts(state)
        if counts[self.player1] == counts[self.player2]:
            return None
        return max(counts, key=counts.get)

    def is_terminal(self, state):
        return (
            not any(self.blank in row for row in state.board)
            or (
                not self._has_legal_move(state.board, self.player1)
                and not self._has_legal_move(state.board, self.player2)
            )
        )

    def evaluate(self, state, player):
        if self.is_terminal(state):
            winner = self.winner(state)
            if winner is None:
                return 0
            return 10_000 if winner == player else -10_000

        opponent = self._other_player(player)
        positional_score = sum(
            POSITION_WEIGHTS[row][col]
            * (1 if cell == player else -1 if cell == opponent else 0)
            for row, line in enumerate(state.board)
            for col, cell in enumerate(line)
        )
        mobility_score = len(self._legal_moves(state.board, player)) - len(
            self._legal_moves(state.board, opponent)
        )
        counts = self.disc_counts(state)
        disc_score = counts[player] - counts[opponent]
        return positional_score + 5 * mobility_score + 2 * disc_score

    def display(self, state):
        symbols = {
            self.blank: ".",
            self.player1: "X",
            self.player2: "O",
        }
        print("  " + " ".join(str(col) for col in range(self.size)))
        for row_index, row in enumerate(state.board):
            print(f"{row_index} " + " ".join(symbols[cell] for cell in row))
        print()
