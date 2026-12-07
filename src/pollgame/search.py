"""
Depth-limited Expectiminimax with alpha-beta pruning and a transposition
table (proposal, Sections 2, 3 and 6).

  defender node  MAX   value = max over the defender's short list (+ pass)
  attacker node  MIN   value = min over the attacker's short list
  chance node    AVG   value = (1 - p) * V(no extra loss) + p * V(extra loss)

Depth is counted in attacker removals: `depth=2` means the search sees the
next two removals (with their chance steps and the defender's replies).
When the limit is reached, Eval(s) = |L| / n estimates the value.

Alpha-beta at chance nodes: with two outcomes the children are searched with
a full window, so every average is exact (simple and always correct). With
one outcome (p = 0, the proposal's "Stage A") the window is passed through,
so p = 0 gets full alpha-beta pruning.
"""
from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .game import CHANCE, DEFENDER, Game, State

INF = math.inf
EXACT, LOWER, UPPER = 0, 1, 2


@dataclass
class SearchResult:
    action: int | None
    value: float                      # predicted payoff of the chosen move
    nodes: int
    seconds: float
    tt_hits: int
    action_values: dict = field(default_factory=dict)   # only with root_values=True


class Expectiminimax:
    def __init__(self, game: Game, depth: int = 2, alphabeta: bool = True,
                 transposition: bool = True,
                 eval_fn: Callable[[Game, State], float] | None = None):
        self.game = game
        self.depth = depth
        self.alphabeta = alphabeta
        self.tt: dict | None = {} if transposition else None
        self.eval_fn = eval_fn
        self.nodes = 0
        self.tt_hits = 0

    def evaluate(self, s: State) -> float:
        return self.eval_fn(self.game, s) if self.eval_fn else self.game.payoff(s)

    def horizon(self, s: State) -> int:
        """Round at whose start the search stops, chosen so that it sees
        `depth` attacker removals from `s`."""
        late_defender = s.turn == DEFENDER and self.game.defender_ends_round
        return s.r + self.depth + (1 if late_defender else 0)

    # ------------------------------------------------------------ root
    def search(self, s: State, root_values: bool = False) -> SearchResult:
        """Best move for whoever is to move in `s` (attacker or defender).
        root_values=True gives the exact value of every candidate move
        (useful to show recommendations, but prunes less)."""
        if s.turn == CHANCE:
            raise ValueError("cannot choose a move at a chance node")
        g = self.game
        t0, n0, h0 = time.perf_counter(), self.nodes, self.tt_hits
        horizon = self.horizon(s)
        maximizing = s.turn == DEFENDER
        alpha, beta = -INF, INF
        best_a, best_v, values = None, None, {}
        for a in g.candidate_actions(s):
            child = g.apply(s, a)
            full = root_values or not self.alphabeta
            v = self._value(child, horizon, -INF if full else alpha, INF if full else beta)
            if root_values:
                values[a] = v
            if best_v is None or (v > best_v if maximizing else v < best_v):
                best_a, best_v = a, v
            if maximizing:
                alpha = max(alpha, v)
            else:
                beta = min(beta, v)
        return SearchResult(best_a, best_v, self.nodes - n0, time.perf_counter() - t0,
                            self.tt_hits - h0, values)

    # ------------------------------------------------------------ recursion
    def _value(self, s: State, horizon: int, alpha: float, beta: float) -> float:
        self.nodes += 1
        g = self.game
        if g.is_terminal(s):
            return g.payoff(s)
        # Depth limit. A protection cannot change |L|, so a defender move that
        # closes the last searched round is not worth expanding.
        if s.r >= horizon or (s.turn == DEFENDER and g.defender_ends_round
                              and s.r + 1 >= horizon):
            return self.evaluate(s)
        if not self.alphabeta:
            alpha, beta = -INF, INF
        a0, b0 = alpha, beta

        key = (s, horizon)
        if self.tt is not None and key in self.tt:
            val, flag = self.tt[key]
            self.tt_hits += 1
            if flag == EXACT:
                return val
            if flag == LOWER:
                alpha = max(alpha, val)
            else:
                beta = min(beta, val)
            if alpha >= beta:
                return val

        if s.turn == CHANCE:
            outcomes = g.chance_outcomes(s)
            if len(outcomes) == 1:
                v = self._value(outcomes[0][1], horizon, alpha, beta)
            else:
                v = sum(p * self._value(c, horizon, -INF, INF) for p, c in outcomes)
        elif s.turn == DEFENDER:                       # MAX
            v = -INF
            for a in g.candidate_actions(s):
                v = max(v, self._value(g.apply(s, a), horizon, alpha, beta))
                if self.alphabeta:
                    alpha = max(alpha, v)
                    if alpha >= beta:
                        break
        else:                                          # ATTACKER, MIN
            v = INF
            for a in g.candidate_actions(s):
                v = min(v, self._value(g.apply(s, a), horizon, alpha, beta))
                if self.alphabeta:
                    beta = min(beta, v)
                    if alpha >= beta:
                        break

        if self.tt is not None:
            flag = UPPER if v <= a0 else LOWER if v >= b0 else EXACT
            self.tt[key] = (v, flag)
        return v
