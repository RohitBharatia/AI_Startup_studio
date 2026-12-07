"""
Game rules, exactly as in the technical proposal (Section 3).

State     s = (L, D, kA, kD, r, turn)
            L alive species, D protected species (D ⊆ L), kA / kD budgets,
            r round (1..T), turn = attacker | chance | defender
Round     attacker removes  ->  cascade  ->  chance step  ->  cascade
          ->  defender protects (or passes)  ->  next round
          (GameConfig(first="defender") plays protect -> remove -> chance instead,
          as in the UI mock-up)
Cascade   every alive, unprotected species with no alive partner goes
          extinct; repeated until nothing changes
Chance    with probability p the alive, unprotected species with the fewest
          alive partners (at least one) goes extinct
Payoff    U(s) = |L| / n   (defender = MAX, attacker = MIN)
Terminal  r > T, or no species alive

Tie-breaking (not fixed by the proposal, chosen here so that everything is
deterministic): higher betweenness first, then lower index.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import NamedTuple

from .network import Network, bits

ATTACKER, CHANCE, DEFENDER = "attacker", "chance", "defender"


@dataclass(frozen=True)
class GameConfig:
    rounds: int = 5              # T
    attacker_budget: int = 5     # kA at the start
    defender_budget: int = 2     # kD at the start (proposal tests 2, 3, 5)
    p_chance: float = 0.2        # p (proposal varies 0 .. 0.5)
    shortlist: int | None = 8    # candidates per player in the search; None = all
    # Which species the defender's short list holds:
    #   "fewest" - fewest alive partners first (as written in the proposal)
    #   "impact" - species whose removal would lose the most species first
    defender_order: str = "fewest"
    # Who moves first in every round:
    #   "attacker" - remove, chance, protect   (proposal, Section 3)
    #   "defender" - protect, remove, chance   (UI mock-up battle demo)
    first: str = "attacker"


class State(NamedTuple):
    alive: int        # L as bitmask
    protected: int    # D as bitmask
    kA: int
    kD: int
    r: int
    turn: str


class Game:
    def __init__(self, net: Network, config: GameConfig | None = None):
        self.net = net
        self.cfg = config or GameConfig()
        if self.cfg.first not in (ATTACKER, DEFENDER):
            raise ValueError(f"first must be '{ATTACKER}' or '{DEFENDER}'")

    @property
    def defender_ends_round(self) -> bool:
        """True when the round ends with the defender's move (attacker first)."""
        return self.cfg.first == ATTACKER

    # ------------------------------------------------------------ basics
    def initial_state(self) -> State:
        n = self.net
        return State(self.cascade(n.full_mask, 0), 0,
                     self.cfg.attacker_budget, self.cfg.defender_budget, 1, self.cfg.first)

    def _after_attack(self, s: State) -> State:
        """State after the attacker's turn (and its chance step) is over."""
        if self.defender_ends_round:
            return s._replace(turn=DEFENDER)
        return s._replace(turn=DEFENDER, r=s.r + 1)

    def _after_defence(self, s: State) -> State:
        if self.defender_ends_round:
            return s._replace(turn=ATTACKER, r=s.r + 1)
        return s._replace(turn=ATTACKER)

    def is_terminal(self, s: State) -> bool:
        return s.r > self.cfg.rounds or s.alive == 0

    def payoff(self, s: State) -> float:
        """U(s) = |L| / n."""
        return s.alive.bit_count() / self.net.n

    def cascade(self, alive: int, protected: int) -> int:
        adj = self.net.adj
        while True:
            dead = 0
            for v in bits(alive & ~protected):
                if not adj[v] & alive:
                    dead |= 1 << v
            if not dead:
                return alive
            alive &= ~dead

    # ------------------------------------------------------------ species orderings
    # Shared by the search short lists, the chance step and the baseline agents.
    # Ties: higher betweenness, then lower index.
    def free(self, s: State) -> list[int]:
        """Alive, unprotected species (the only ones that can be removed or protected)."""
        return list(bits(s.alive & ~s.protected))

    def removal_loss(self, s: State, v: int) -> int:
        """How many species would be lost if v were removed now (v + cascade)."""
        return s.alive.bit_count() - self.cascade(s.alive & ~(1 << v), s.protected).bit_count()

    def most_connected(self, s: State, among: list[int] | None = None) -> list[int]:
        """Most alive partners first."""
        deg, btw = self.net.degree, self.net.betweenness
        return sorted(self.free(s) if among is None else among,
                      key=lambda v: (-deg(v, s.alive), -btw[v], v))

    def least_connected(self, s: State) -> list[int]:
        """Fewest alive partners (but at least one) first."""
        deg, btw = self.net.degree, self.net.betweenness
        return sorted((v for v in self.free(s) if deg(v, s.alive) >= 1),
                      key=lambda v: (deg(v, s.alive), -btw[v], v))

    def biggest_loss(self, s: State) -> list[int]:
        """Species whose removal would lose the most species first."""
        deg, btw = self.net.degree, self.net.betweenness
        return sorted(self.free(s),
                      key=lambda v: (-self.removal_loss(s, v), -deg(v, s.alive), -btw[v], v))

    def _defend_order(self, s: State) -> list[int]:
        if self.cfg.defender_order == "fewest":
            return self.least_connected(s)
        if self.cfg.defender_order == "impact":
            return self.biggest_loss(s)
        raise ValueError(f"unknown defender_order '{self.cfg.defender_order}'")

    # ------------------------------------------------------------ moves
    # Legal moves: any species in free(s) while the player has budget; None = pass
    # (the attacker only when it cannot remove anything). apply() enforces this.
    def candidate_actions(self, s: State) -> list[int | None]:
        """The short lists searched by Expectiminimax (proposal: 8 per player)."""
        k = self.cfg.shortlist
        if s.turn == ATTACKER:
            if s.kA == 0:
                return [None]
            order = self.most_connected(s)
            return order[:k] if order else [None]
        if s.turn == DEFENDER:
            if s.kD == 0:
                return [None]
            return self._defend_order(s)[:k] + [None]
        raise ValueError("chance nodes have outcomes, not actions")

    def apply(self, s: State, action: int | None) -> State:
        if s.turn == ATTACKER:
            if action is None:
                if s.kA > 0 and s.alive & ~s.protected:
                    raise ValueError("the attacker can only pass when it cannot remove anything")
                return self._after_attack(s)               # no removal -> no chance step
            self._check_free(s, action)
            if s.kA <= 0:
                raise ValueError("attacker budget exhausted")
            alive = self.cascade(s.alive & ~(1 << action), s.protected)
            return s._replace(alive=alive, kA=s.kA - 1, turn=CHANCE)
        if s.turn == DEFENDER:
            if action is None:
                return self._after_defence(s)
            self._check_free(s, action)
            if s.kD <= 0:
                raise ValueError("defender budget exhausted")
            return self._after_defence(s._replace(protected=s.protected | (1 << action),
                                                  kD=s.kD - 1))
        raise ValueError("use chance_outcomes / sample_chance at a chance node")

    def _check_free(self, s: State, v: int):
        if not (0 <= v < self.net.n) or not (s.alive >> v) & 1:
            raise ValueError(f"species {v} is not alive")
        if (s.protected >> v) & 1:
            raise ValueError(f"species {self.net.names[v]} is protected")

    # ------------------------------------------------------------ chance
    def chance_victim(self, s: State) -> int | None:
        order = self.least_connected(s)
        return order[0] if order else None

    def chance_outcomes(self, s: State) -> list[tuple[float, State]]:
        """[(probability, next state)] after the chance step."""
        base = self._after_attack(s)
        v, p = self.chance_victim(s), self.cfg.p_chance
        if v is None or p <= 0:
            return [(1.0, base)]
        hit = base._replace(alive=self.cascade(s.alive & ~(1 << v), s.protected))
        if p >= 1:
            return [(1.0, hit)]
        return [(1 - p, base), (p, hit)]

    def sample_chance(self, s: State, rng: random.Random) -> tuple[State, int | None]:
        """Play the chance step for real. One random number is drawn every
        time, so the random stream does not depend on the players' moves."""
        u = rng.random()
        v = self.chance_victim(s)
        base = self._after_attack(s)
        if v is None or u >= self.cfg.p_chance:
            return base, None
        return base._replace(alive=self.cascade(s.alive & ~(1 << v), s.protected)), v
