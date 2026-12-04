import math
import random
import time
import os
import pickle
from .agent import Agent


class Node_MCTS:
    def __init__(self, game, state, parent=None, action=None, table=None, sign=1):
        self.state = state
        self.parent = parent
        self.action = action
        self.children = []
        self.untried_actions = (
            [] if game.is_terminal(state) else list(game.actions(state))
        )
        visits, value_p1 = (table.get(state, (0, 0.0)) if table is not None else (0, 0.0))
        self.visits = visits
        self.value = value_p1 * sign


class MCTSAgent(Agent):
    """Agent Monte-Carlo Tree Search utilisant UCT et des simulations aléatoires."""

    def __init__(self, time_limit=2.0, exploration_constant=1, max_simulations=None, name="MCTS", memory_path=None, learn=True):
        super().__init__(name)
        if time_limit <= 0:
            raise ValueError("la limite de temps doit être strictement positive")
        if exploration_constant < 0:
            raise ValueError("exploration_constant doit être positif ou nul")
        if max_simulations is not None and max_simulations < 1:
            raise ValueError("max_simulations doit être >= 1")

        self.time_limit = time_limit
        self.max_simulations = max_simulations
        self.exploration_constant = exploration_constant
        self.iterations = 0
        self.last_simulations_run = 0
        self.root_visits = {}
        self.search_time = 0.0

        #mémoire
        self.memory_path = memory_path
        self.learn = learn          #mémoire gelée si False
        self.table = {}
        if memory_path and os.path.exists(memory_path):
            with open(memory_path, "rb") as f:
                self.table = pickle.load(f)

    def save(self):
        if self.memory_path:
            with open(self.memory_path, "wb") as f:
                pickle.dump(self.table, f)

    def get_move(self, game, state):
        if game.is_terminal(state):
            return None

        legal_actions = game.actions(state)
        if not legal_actions:
            return None

        self.iterations = 0
        self.last_simulations_run = 0
        self.root_visits = {}
        self.search_time = 0.0
        if len(legal_actions) == 1:
            return legal_actions[0]

        start_time = time.monotonic() 
        deadline = start_time + self.time_limit
        root_player = game.player_to_move(state)
        sign = 1 if root_player == game.player1 else -1   # conversion de pdv
        root = Node_MCTS(game, state, table=self.table, sign=sign)

        while (self.iterations < self.max_simulations
               if self.max_simulations is not None
               else time.monotonic() < deadline):
            ### Sélection
            node = root

            while not game.is_terminal(node.state) and not node.untried_actions:
                #choix du noeud enfant le plus prometteur 
                node = self._select_child(game, node, root_player)

            ### Expansion 
            if not game.is_terminal(node.state):
                action = node.untried_actions.pop(random.randrange(len(node.untried_actions)))
                child_state = game.result(node.state, action)
                child = Node_MCTS(game, child_state, parent=node, action=action, table=self.table, sign=sign)
                node.children.append(child)
                node = child

            ### Simulation 
            reward = self.simulate(game, node.state, root_player)

            ### Backpropagation
            while node is not None:
                node.visits += 1
                node.value += reward
                if self.learn:
                    entry = self.table.setdefault(node.state, [0, 0.0])
                    entry[0] += 1
                    entry[1] += reward * sign     # changement de pdv selon le joueur
                node = node.parent

            self.iterations += 1

        self.search_time = time.monotonic() - start_time
        self.last_simulations_run = self.iterations
        self.root_visits = {child.action: child.visits for child in root.children}
        if not root.children:
            return legal_actions[0]

        best_child = max(
            root.children,
            key=lambda child: (child.visits, child.value / child.visits),
        )
        return best_child.action

    def _select_child(self, game, node, root_player):
        maximizing = game.player_to_move(node.state) == root_player
        log_parent_visits = math.log(node.visits)

        def uct(child):
            mean_value = child.value / child.visits
            exploitation = mean_value if maximizing else -mean_value
            exploration = self.exploration_constant * math.sqrt(
                log_parent_visits / child.visits
            )
            return exploitation + exploration

        return max(node.children, key=uct)

    def simulate(self, game, state, root_player):
        while True:
            if game.is_terminal(state):
                return float(game.utility(state, root_player))

            actions = game.actions(state)
            if not actions:
                raise ValueError("État non terminal sans action légale")
            state = game.result(state, random.choice(actions))