import pygame
import time
import threading
import copy
import os

from .widgets import Button, Selector, VerticalSelector, NumberInput
from . import theme as T
from .renderersgames import get_game_renderer

from games.tictactoe import TicTacToe
from games.connectfour import ConnectFour
from games.othello import Othello
from games.isolation import Isolation
from games.quoridor import Quoridor
from games.gomoku import Gomoku
from games.agents.humainagent import HumanAgent
from games.agents.randomagent import RandomAgent
from games.agents.minimaxagent import MinimaxAgent
from games.agents.mctsagent import MCTSAgent



W, H = 1100, 720
LIMITS = dict(max_expansions=300_000, max_time=10.0)
ROW_H = 24

LI_GAME = {
    "tictactoe" : {"title" : "Tic-Tac-Toe (3x3)", "game" : TicTacToe},
    "connect4" : {"title": "Puissance 4 (6x7)", "game" : ConnectFour},
    "othello": {"title": "Othello (8x8)", "game": Othello},
    "isolation": {"title": "Isolation (7x7)", "game": Isolation},
    "quoridor": {"title": "Quoridor (9x9)", "game": Quoridor},
    "gomoku" : {"title": "Gomoku (7x7)", "game" : Gomoku}
} 

LI_AGENT = {
    "human" : {"title" : "Humain", "agent" : HumanAgent},
    "random" : {"title" : "Aléatoire", "agent" : RandomAgent},
    "minimax" : {"title" : "Minimax (IDS + Alpha-Beta)", "agent" : MinimaxAgent},
    "mcts" : {"title" : "MCTS", "agent" : MCTSAgent},

}


class GameMenuScreen:
    def __init__(self, app):
        self.app = app
        x, w = 60, W - 120
        
        # Choix du type de problème, toujours accessible en haut
        self.search_type_btn = Button((x, 100, 300, 44), "Problème de recherche", self.show_search)
        self.games_type_btn = Button((x + 315, 100, 300, 44), "Problème à 2 joueurs", self.show_games)
        self.chat_type_btn = Button((x + 630, 100, 300, 44), "Chat avec AUSSI", self.show_chat)

        # Choix du jeu
        self.game_selector = Selector("Jeu", x, 165, w, 
            [[b, li["title"]] for b, li in list(LI_GAME.items())]
        )
        
        # Configuration Joueur 1 & Joueur 2 (2 colonnes)
        agent_options = [[b, li["title"]] for b, li in list(LI_AGENT.items())]

        col_w = w // 2 - 15
        
        # Configuration Joueur 1 (Colonne de gauche)
        self.p1_selector = VerticalSelector("Joueur 1 (X)", x, 240, col_w, agent_options, "human")
        
        self.p1_depth = NumberInput(
            "Profondeur max",
            x,
            445,
            120,
            default_value=7,
            min_value=1,
            max_value=20
        )

        self.p1_time = NumberInput(
            "Temps (s)",
            x,
            525,
            120,
            default_value=2,
            min_value=1,
            max_value=60,
            allow_float=False
        )

        # Configuration Joueur 2 (Colonne de droite)
        self.p2_selector = VerticalSelector("Joueur 2 (O)", x + col_w + 30, 240, col_w, agent_options, "minimax")
        
        self.p2_depth = NumberInput(
            "Profondeur max",
            x + col_w + 30,
            445,
            120,
            default_value=7,
            min_value=1,
            max_value=20
        )

        self.p2_time = NumberInput(
            "Temps (s)",
            x + col_w + 30,
            525,
            120,
            default_value=2,
            min_value=1,
            max_value=60,
            allow_float=False
        )
        
        self.launch = Button((x, 620, 240, 48), "Lancer", self.start_game)

        self.memory_on = False
        self.memory_btn = Button((520, 620, 220, 48), "Mémoire MCTS", self.toggle_memory)

    def toggle_memory(self):
        self.memory_on = not self.memory_on

    def start_game(self):
        # Instanciation du jeu choisi
        game_key = self.game_selector.selected
        game_inst = LI_GAME[game_key]["game"]()

        # gestion mémoire : ex : memory/mcts_othello.pkl
        uses_mcts = "mcts" in (self.p1_selector.selected, self.p2_selector.selected)
        memory_path = None
        if self.memory_on and uses_mcts:
            os.makedirs("memory", exist_ok=True)
            memory_path = f"memory/mcts_{game_key}.pkl"

        # Factory d'agents
        def build_agent(agent_type, name, depth = 3, time_lim = 1):
            if agent_type in LI_AGENT:
                # !! modif
                if agent_type == "minimax":
                    return MinimaxAgent(
                        max_depth=depth,
                        time_limit=time_lim,
                        name=name
                    )

                # !! 
                if agent_type == "mcts":
                    return MCTSAgent(
                        time_limit=time_lim,
                        name=name,
                        memory_path=memory_path,
                        learn=memory_path is not None
                    )

                return LI_AGENT[agent_type]["agent"](name)
            
            return RandomAgent(name)

        agent1 = build_agent(
            self.p1_selector.selected,
            "Joueur 1",
            self.p1_depth.int_value,
            self.p1_time.float_value
        )

        agent2 = build_agent(
            self.p2_selector.selected,
            "Joueur 2",
            self.p2_depth.int_value,
            self.p2_time.float_value
        )

        #si les deux agents sont mcts ils share la même table mémoire
        if memory_path and isinstance(agent1, MCTSAgent) and isinstance(agent2, MCTSAgent):
            agent2.table = agent1.table

        self.app.screen_obj = GameRunScreen(self.app, game_key, game_inst, agent1, agent2)

    def show_search(self):
        from .app import MenuScreen
        self.app.screen_obj = MenuScreen(self.app)

    def show_chat(self):
        from .chat_screen import ChatScreen
        self.app.screen_obj = ChatScreen(self.app, back=lambda: GameMenuScreen(self.app))

    def show_games(self):
        pass  # Le menu des jeux est déjà affiché.

    def handle(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.search_type_btn.click(ev.pos)
            self.games_type_btn.click(ev.pos)
            self.chat_type_btn.click(ev.pos)
            self.game_selector.click(ev.pos)
            self.p1_selector.click(ev.pos)
            self.p2_selector.click(ev.pos)

            if self.p1_selector.selected == "minimax":
                self.p1_depth.handle(ev)
                self.p1_time.handle(ev)

            elif self.p1_selector.selected == "mcts":
                self.p1_time.handle(ev)

            if self.p2_selector.selected == "minimax":
                self.p2_depth.handle(ev)
                self.p2_time.handle(ev)

            elif self.p2_selector.selected == "mcts":
                self.p2_time.handle(ev)

            if "mcts" in (self.p1_selector.selected, self.p2_selector.selected):
                self.memory_btn.click(ev.pos)

            self.launch.click(ev.pos)
        elif ev.type == pygame.KEYDOWN:

            if self.p1_selector.selected == "minimax":
                self.p1_depth.handle(ev)
                self.p1_time.handle(ev)
            elif self.p1_selector.selected == "mcts":
                self.p1_time.handle(ev)

            if self.p2_selector.selected == "minimax":
                self.p2_depth.handle(ev)
                self.p2_time.handle(ev)
            elif self.p2_selector.selected == "mcts":
                self.p2_time.handle(ev)

            if ev.key == pygame.K_ESCAPE:
                self.show_search()
            elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.start_game()

    def update(self, dt):
        pass

    def draw(self, surf):
        surf.fill(T.BG)
        T.draw_text(surf, "AUSSI V3.0", (60, 25), 48, T.ACCENT, bold=True)
        T.draw_text(surf, "Moteur de décision générique (Minimax & MCTS)", (60, 72), 24, T.MUTED)
        self.search_type_btn.draw(surf)
        self.games_type_btn.draw(surf, selected=True)
        self.chat_type_btn.draw(surf)
        self.game_selector.draw(surf)

        # Au Puissance 4, les joueurs sont identifiés par la couleur de leurs jetons.
        # Pour le Tic-Tac-Toe, on conserve les symboles X et O.
        if self.game_selector.selected == "connect4":
            self.p1_selector.title = "Joueur 1"
            self.p2_selector.title = "Joueur 2"
            self.p1_selector.draw(surf)
            self.p2_selector.draw(surf)
            pygame.draw.circle(surf, (220, 55, 55), (self.p1_selector.x + 100, self.p1_selector.y + 8), 7)
            pygame.draw.circle(surf, (245, 205, 55), (self.p2_selector.x + 100, self.p2_selector.y + 8), 7)
        elif self.game_selector.selected == "othello":
            self.p1_selector.title = "Joueur 1 (Noir)"
            self.p2_selector.title = "Joueur 2 (Blanc)"
            self.p1_selector.draw(surf)
            self.p2_selector.draw(surf)
        else:
            self.p1_selector.title = "Joueur 1 (X)"
            self.p2_selector.title = "Joueur 2 (O)"
            self.p1_selector.draw(surf)
            self.p2_selector.draw(surf)

        self.launch.draw(surf)
        T.draw_text(surf, "Entrée : lancer", (320, 634), 22, T.MUTED)

        if "mcts" in (self.p1_selector.selected, self.p2_selector.selected):
            self.memory_btn.draw(surf, selected=self.memory_on)
            T.draw_text(surf, "ON" if self.memory_on else "OFF", (750, 634), 22,T.GOOD if self.memory_on else T.MUTED, bold=True)
    
        if self.p1_selector.selected == "minimax":
            self.p1_depth.draw(surf)
            self.p1_time.draw(surf)

        elif self.p1_selector.selected == "mcts":
            self.p1_time.draw(surf)

        if self.p2_selector.selected == "minimax":
            self.p2_depth.draw(surf)
            self.p2_time.draw(surf)

        elif self.p2_selector.selected == "mcts":
            self.p2_time.draw(surf)



class GameRunScreen:
    BOARD_RECT = pygame.Rect(20, 80, 680, 620)
    PANEL_RECT = pygame.Rect(720, 80, 360, 620)

    def __init__(self, app, game_key, game_instance, agent1, agent2):
        self.app = app
        self.game_key = game_key
        self.game = game_instance
        self.state = self.game.initial_state()
        
        # Association des joueurs (player1, player2) à leurs agents
        self.agents = {
            self.game.player1: agent1,
            self.game.player2: agent2
        }
        
        self.renderer = get_game_renderer(self.game)

        self.menu_btn = Button((1100 - 190, 22, 170, 40), "Menu (Échap)", self.back_to_menu)
        
        self.game_over = False
        self.winner = None
        self.ai_thinking = False
        
        # Stockage des dernières métriques de l'agent pour le panneau latéral
        self.last_agent_stats = "En attente du premier coup..."

        self.ai_thread = None
        self.pending_ai_results = None

    def save_memory(self):
        for agent in self.agents.values():
            if hasattr(agent, "save"):
                try:
                    agent.save()
                except Exception as e:
                    print("Sauvegarde mémoire échouée :", e)

    def back_to_menu(self):
        self.save_memory()
        self.app.screen_obj = GameMenuScreen(self.app)

    def handle(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if self.menu_btn.click(ev.pos):
                return

        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.back_to_menu()
            
        if self.game_over:
            if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                # Relancer une partie
                self.state = self.game.initial_state()
                self.game_over = False
                self.winner = None
                self.last_agent_stats = "Nouvelle partie démarrée."
            return

        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:

            # Gestion du clic pour l'agent Humain
            current_player = self.game.player_to_move(self.state)
            current_agent = self.agents[current_player]
            
            # On vérifie si c'est un agent humain et qu'il n'est pas en train de "réfléchir" (IA)
            if isinstance(current_agent, HumanAgent) and not self.ai_thinking:
                action = self.get_action_from_click(ev.pos)
                if action is not None and self.game.is_legal(self.state, action):
                    self.state = self.game.result(self.state, action)
                    self.check_game_state()



    def get_action_from_click(self, pos):
        """Convertit un clic de souris sur BOARD_RECT en action valide selon le jeu."""
        if not self.BOARD_RECT.collidepoint(pos):
            return None

        # même rectangle que dans draw() : sinon le clic est décalé par rapport au dessin
        return self.renderer.get_action_from_click(pos, self.BOARD_RECT.inflate(-20, -20), self.game, self.state)

    def compute_ai_move(self, current_player, current_agent, state):
        start_t = time.perf_counter()

        action = current_agent.get_move(
            self.game,
            state
        )

        elapsed = time.perf_counter() - start_t

        self.pending_ai_results = (
            action,
            elapsed,
            current_player,
            current_agent
        )

    def update(self, dt): # boucle de jeu / ~SEARCH
        self.check_game_state() # au cas où

        if self.game_over:
            return

        # une ia vient de finir sa recherche
        if self.pending_ai_results is not None:
            action, elapsed, current_player, current_agent = self.pending_ai_results
            if action is not None and self.game.is_legal(self.state, action):
                self.state = self.game.result(self.state, action)

                fmt = getattr(self.game, "format_action", str)
                stats_lines = [
                    f"Joueur : {current_player}",
                    f"Agent : {current_agent.__class__.__name__}",
                    f"Coup : {fmt(action)}",
                    f"Temps : {elapsed:.3f} s"
                ]

                if hasattr(current_agent, "last_completed_depth"):
                    stats_lines.append(
                        f"Profondeur IDS complétée : "
                        f"{current_agent.last_completed_depth} / {current_agent.max_depth}"
                    )

                if hasattr(current_agent, "nodes_explored"):
                    stats_lines.append(
                        f"Nœuds explorés : {current_agent.nodes_explored}"
                    )

                if hasattr(current_agent, "last_simulations_run"):
                    stats_lines.append(
                        f"Simulations : {current_agent.last_simulations_run}"
                    )
                if getattr(current_agent, "root_visits", None):
                    # Affiche les actions dans un ordre stable : ligne puis colonne,
                    # ou numéro de colonne pour les jeux dont les actions sont des entiers.
                    items = sorted(current_agent.root_visits.items())
                    # Beaucoup d'actions possibles (ex. Quoridor) : on garde les plus visitées
                    limit = getattr(self.renderer, "max_root_lines", 10)
                    hidden = max(0, len(items) - limit)
                    if hidden:
                        items = sorted(items, key=lambda it: -it[1])[:limit]
                    for action, count in items:
                        stats_lines.append(f"Racine {fmt(action)} : {count} visites")
                    if hidden:
                        stats_lines.append(f"... et {hidden} autres actions")

                self.last_agent_stats = "\n".join(stats_lines)

            self.pending_ai_results = None
            self.ai_thread = None
            self.ai_thinking = False

            self.check_game_state()
            return 

        if self.ai_thinking:
            return
        
        current_player = self.game.player_to_move(self.state)
        current_agent = self.agents[current_player]

        # Si le joueur actuel est une IA (Minimax, MCTS, Random), on récupère son coup automatiquement
        if not isinstance(current_agent, HumanAgent):
            self.ai_thinking = True
            state_snapshot = copy.deepcopy(self.state)
            # L'appel à l'agent se fait de manière générique via l'interface du jeu
            self.ai_thread = threading.Thread(
                target=self.compute_ai_move,
                args=(current_player, current_agent, state_snapshot),
                daemon=True
            )
            self.ai_thread.start()

    def check_game_state(self):
        if self.game.is_terminal(self.state):
            if not self.game_over:      # sauvegarde une seule fois mémoire en fin de partie
                self.save_memory()
            self.game_over = True
            self.winner = self.game.winner(self.state)

    def draw(self, surf):
        surf.fill(T.BG)
        
        # En-tête et Bouton Menu
        title = f"Partie en cours — {self.game.__class__.__name__}"
        T.draw_text(surf, title, (20, 30), 32, T.TEXT, bold=True)
        self.menu_btn.draw(surf)
        
        # Conteneurs visuels
        pygame.draw.rect(surf, T.PANEL, self.BOARD_RECT, border_radius=10)
        pygame.draw.rect(surf, T.PANEL, self.PANEL_RECT, border_radius=10)

        # 1. Dessin du plateau via le renderer adapté
        if self.renderer:
            self.renderer.draw(surf, self.BOARD_RECT.inflate(-20, -20), self.game, self.state)

        # 2. Dessin du panneau latéral (Infos du tour, métriques de l'IA)
        self.draw_side_panel(surf)


    def draw_side_panel(self, surf):
        x = self.PANEL_RECT.x + 20
        y = self.PANEL_RECT.y + 20
        w = self.PANEL_RECT.w - 45

        current_player = self.game.player_to_move(self.state)
        current_agent_name = self.agents[current_player]

        # Affiche le symbole (X/O) ou la couleur du jeton du joueur actif.
        if self.game_key == "connect4":
            turn_label = f"Tour : Joueur {current_player}"
            T.draw_text(surf, turn_label, (x, y), 24, T.ACCENT, bold=True)

            label_width = T.font(24, bold=True).size(turn_label)[0]
            token_color = (220, 55, 55) if current_player == self.game.player1 else (245, 205, 55)
            pygame.draw.circle(
                surf,
                token_color,
                (x + label_width + 16, y + 13),
                7
            )
        elif self.game_key == "othello":
            color = (22, 24, 28) if current_player == self.game.player1 else (242, 242, 232)
            player_color = "Noir" if current_player == self.game.player1 else "Blanc"
            turn_label = f"Tour : Joueur {current_player} ({player_color})"
            T.draw_text(surf, turn_label, (x, y), 24, T.ACCENT, bold=True)
            label_width = T.font(24, bold=True).size(turn_label)[0]
            pygame.draw.circle(surf, color, (x + label_width + 16, y + 13), 7)
        else:
            symbol = "X" if current_player == self.game.player1 else "O"
            T.draw_text(
                surf,
                f"Tour : Joueur {current_player} ({symbol})",
                (x, y),
                24,
                T.ACCENT,
                bold=True
            )
        y += 30
        T.draw_text(surf, f"Type : {current_agent_name.__class__.__name__}", (x, y), 19, T.MUTED)
        y += 40

        # Infos propres au jeu (ex. Quoridor : murs restants), fournies par le renderer
        side_info = getattr(self.renderer, "side_info", None)
        if side_info:
            y = side_info(surf, x, y, w, self.game, self.state)

        if self.ai_thinking:
            T.draw_text(surf, "L'IA réfléchit...", (x, y), 22, T.WARN, bold=True)
            y += 40

        # Section des statistiques d'explicabilité
        T.draw_text(surf, "Statistiques de recherche", (x, y), 22, T.TEXT, bold=True)
        y += 30

        for line in self.last_agent_stats.split("\n"):
            if ":" in line:
                key, val = line.split(":", 1)
                key = key.strip() + " :"
                T.draw_text(surf, key, (x, y), 18, T.MUTED)
                val_x = x + max(140, T.font(18).size(key)[0] + 10)   # évite le chevauchement des clés longues
                T.draw_text(surf, val.strip(), (val_x, y), 18, T.TEXT, bold=True)
            else:
                T.draw_text(surf, line, (x, y), 18, T.TEXT)
            y += 26

        # Affichage de fin de partie
        if self.game_over:
            y += 30
            pygame.draw.line(surf, T.PANEL_LIGHT, (x, y), (x + w, y), 1)
            y += 20
            
            if self.winner is not None:
                msg = f"Victoire du Joueur {self.winner} !"
                color = T.GOOD
            else:
                msg = "Match nul !"
                color = T.WARN
                
            T.draw_text(surf, msg, (x, y), 24, color, bold=True)
            y += 35
            T.draw_text(surf, "Appuyez sur [Entrée] pour rejouer", (x, y), 16, T.MUTED)