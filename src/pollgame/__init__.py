"""pollgame - attacker vs. defender game on plant-pollinator networks,
solved with depth-limited Expectiminimax (see the technical proposal)."""
from .agents import ATTACKERS, DEFENDERS, ExpectiminimaxAgent, make_agent
from .game import ATTACKER, CHANCE, DEFENDER, Game, GameConfig, State
from .network import Network
from .play import GameRecord, play_game
from .search import Expectiminimax, SearchResult

__all__ = [
    "ATTACKER",
    "ATTACKERS",
    "CHANCE",
    "DEFENDER",
    "DEFENDERS",
    "Expectiminimax",
    "ExpectiminimaxAgent",
    "Game",
    "GameConfig",
    "GameRecord",
    "Network",
    "SearchResult",
    "State",
    "make_agent",
    "play_game",
]
