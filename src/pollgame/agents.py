"""
Players (proposal, Section 5 "Narrow demo").

Attackers: random, generalist-targeted, specialist-targeted, clustered,
           worst-case (= Expectiminimax search).
Defenders: pass (never protects), random, highest-degree, greedy,
           Expectiminimax.

Every agent has choose(game, state, rng) -> (action, info). `info` may hold
the predicted value and search statistics. reset() is called before each game.
"""
from __future__ import annotations

import random

from .game import ATTACKER, Game, State
from .network import bits
from .search import Expectiminimax


class Agent:
    name = "agent"

    def reset(self):
        pass

    def choose(self, game: Game, s: State, rng: random.Random):
        raise NotImplementedError


class RuleAgent(Agent):
    """A fixed rule: take the first species of an ordering, if the player
    still has budget (attacker: kA, defender: kD); otherwise pass."""

    def order(self, game: Game, s: State, rng: random.Random) -> list[int]:
        raise NotImplementedError

    def choose(self, game, s, rng):
        budget = s.kA if s.turn == ATTACKER else s.kD
        order = self.order(game, s, rng) if budget > 0 else []
        return (order[0] if order else None), {}


class RandomRule(RuleAgent):
    def order(self, game, s, rng):
        free = game.free(s)
        return [rng.choice(free)] if free else []


# ---------------------------------------------------------------- attackers
class RandomAttacker(RandomRule):
    name = "random"


class GeneralistAttacker(RuleAgent):
    """Removes the species with the most alive partners."""
    name = "generalist"

    def order(self, game, s, rng):
        return game.most_connected(s)


class SpecialistAttacker(RuleAgent):
    """Removes the species with the fewest alive partners."""
    name = "specialist"

    def order(self, game, s, rng):
        return game.least_connected(s)


class ClusteredAttacker(RuleAgent):
    """Concentrates its removals in one part of the network: after the first
    (generalist) removal it only targets species within two links of an
    earlier removal (i.e. the same neighbourhood). Falls back to generalist."""
    name = "clustered"

    def __init__(self):
        self.reset()

    def reset(self):
        self.removed = 0

    def order(self, game, s, rng):
        adj = game.net.adj
        near = 0
        for v in bits(self.removed):
            for u in bits(adj[v]):
                near |= (1 << u) | adj[u]
        local = [v for v in game.free(s) if (near >> v) & 1]
        return game.most_connected(s, local or None)

    def choose(self, game, s, rng):
        v, info = super().choose(game, s, rng)
        if v is not None:
            self.removed |= 1 << v
        return v, info


# ---------------------------------------------------------------- defenders
class PassDefender(RuleAgent):
    """Never protects anything (shows the damage with no defence)."""
    name = "pass"

    def order(self, game, s, rng):
        return []


class RandomDefender(RandomRule):
    name = "random"


class HighestDegreeDefender(RuleAgent):
    """Protects the species with the most alive partners."""
    name = "highest-degree"

    def order(self, game, s, rng):
        return game.most_connected(s)


class GreedyDefender(RuleAgent):
    """Best immediate result, no look-ahead (proposal, Section 2a): protects
    the species whose removal right now would lose the most species
    (itself + its cascade). Ties: more partners first."""
    name = "greedy"

    def order(self, game, s, rng):
        return game.biggest_loss(s)


# ---------------------------------------------------------------- search
class ExpectiminimaxAgent(Agent):
    """Re-plans every turn with depth-limited Expectiminimax. Works as the
    defender (MAX) or as the worst-case attacker (MIN)."""

    def __init__(self, depth: int = 2, alphabeta: bool = True, transposition: bool = True,
                 name: str = "expectiminimax"):
        self.depth, self.alphabeta, self.transposition = depth, alphabeta, transposition
        self.name = name
        self._searcher = None

    def reset(self):
        self._searcher = None          # fresh transposition table per game

    def choose(self, game, s, rng):
        if self._searcher is None or self._searcher.game is not game:
            self._searcher = Expectiminimax(game, self.depth, self.alphabeta, self.transposition)
        res = self._searcher.search(s)
        return res.action, {"predicted": res.value, "nodes": res.nodes,
                            "seconds": res.seconds, "tt_hits": res.tt_hits}


ATTACKERS = {
    "random": RandomAttacker,
    "generalist": GeneralistAttacker,
    "specialist": SpecialistAttacker,
    "clustered": ClusteredAttacker,
    "worst-case": lambda depth=2: ExpectiminimaxAgent(depth=depth, name="worst-case"),
}
DEFENDERS = {
    "pass": PassDefender,
    "random": RandomDefender,
    "highest-degree": HighestDegreeDefender,
    "greedy": GreedyDefender,
    "expectiminimax": lambda depth=2: ExpectiminimaxAgent(depth=depth),
}


def make_agent(role: str, name: str, depth: int = 2) -> Agent:
    table = ATTACKERS if role == "attacker" else DEFENDERS
    if name not in table:
        raise ValueError(f"unknown {role} '{name}'. Options: {', '.join(table)}")
    factory = table[name]
    return factory(depth) if name in ("worst-case", "expectiminimax") else factory()
