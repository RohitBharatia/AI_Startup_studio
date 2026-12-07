"""Play one full game and record everything needed for the report
(actions, predicted vs. realised payoff, lost species, runtimes)."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

from .agents import Agent
from .game import ATTACKER, CHANCE, DEFENDER, Game, State


@dataclass
class Event:
    round: int
    player: str                 # attacker | chance | defender
    action: str | None          # species name, or None (pass / nothing happened)
    lost: list[str]             # species that went extinct because of this step
    predicted: float | None = None
    nodes: int = 0
    seconds: float = 0.0
    state: State | None = None  # state just before this step


@dataclass
class GameRecord:
    game: Game
    attacker: str
    defender: str
    seed: int
    events: list[Event] = field(default_factory=list)
    final: State | None = None
    removed: int = 0            # bitmask: removed directly by the attacker
    chance_lost: int = 0        # bitmask: killed by the chance step
    secondary: int = 0          # bitmask: lost in cascades
    seconds: float = 0.0

    # ---------------------------------------------------------- results
    @property
    def payoff(self) -> float:
        return self.game.payoff(self.final)

    @property
    def interactions_frac(self) -> float:
        net, alive = self.game.net, self.final.alive
        total = net.n_edges
        kept = sum(1 for u, v in net.edges() if (alive >> u) & 1 and (alive >> v) & 1)
        return kept / total if total else 0.0

    @property
    def first_prediction(self) -> float | None:
        """Payoff the defender's first search predicted (None if it did not search)."""
        for e in self.events:
            if e.player == DEFENDER and e.predicted is not None:
                return e.predicted
        return None

    def to_row(self) -> dict:
        cfg, net = self.game.cfg, self.game.net
        dnodes = sum(e.nodes for e in self.events if e.player == DEFENDER)
        return {
            "attacker": self.attacker, "defender": self.defender, "seed": self.seed,
            "n": net.n, "kA": cfg.attacker_budget, "kD": cfg.defender_budget,
            "p": cfg.p_chance, "rounds": cfg.rounds,
            "payoff": self.payoff, "interactions_frac": self.interactions_frac,
            "predicted": self.first_prediction,
            "removed": len(net.names_of(self.removed)),
            "secondary": len(net.names_of(self.secondary)),
            "chance_lost": len(net.names_of(self.chance_lost)),
            "protected": len(net.names_of(self.final.protected)),
            "defender_nodes": dnodes, "seconds": round(self.seconds, 4),
        }

    def summary(self) -> str:
        net = self.game.net
        lines = [f"{self.attacker} attacker vs {self.defender} defender  (seed {self.seed})"]
        for e in self.events:
            if e.player == CHANCE and e.action is None:
                continue
            what = {"attacker": "removes", "defender": "protects", "chance": "random loss:"}[e.player]
            act = e.action if e.action is not None else "(pass)"
            line = f"  round {e.round}  {e.player:<8} {what} {act}"
            if e.lost:
                line += f"   -> lost: {', '.join(e.lost)}"
            if e.predicted is not None:
                line += f"   [predicted payoff {e.predicted:.3f}, {e.nodes} nodes, {e.seconds:.2f}s]"
            lines.append(line)
        lines += [
            f"Protected: {', '.join(net.names_of(self.final.protected)) or '-'}",
            (f"Survivors: {self.final.alive.bit_count()}/{net.n}  ->  payoff U = {self.payoff:.3f}"
             f"   (interactions kept: {self.interactions_frac:.0%})"),
        ]
        if self.first_prediction is not None:
            lines.append(f"Defender's first prediction: {self.first_prediction:.3f}")
        return "\n".join(lines)


def play_game(game: Game, attacker: Agent, defender: Agent, seed: int = 0) -> GameRecord:
    """Same seed -> same game. Chance and the random agents use separate
    random streams, so a different defender does not change the chance draws."""
    chance_rng = random.Random(f"chance-{seed}")
    agent_rng = random.Random(f"agents-{seed}")
    attacker.reset()
    defender.reset()
    net = game.net
    rec = GameRecord(game, attacker.name, defender.name, seed)
    t0 = time.perf_counter()
    s = game.initial_state()

    while not game.is_terminal(s):
        before, r, s_before = s.alive, s.r, s
        if s.turn == ATTACKER:
            a, info = attacker.choose(game, s, agent_rng)
            s = game.apply(s, a)
            if a is not None:
                rec.removed |= 1 << a
            direct = (1 << a) if a is not None else 0
            lost = before & ~s.alive & ~direct
            rec.secondary |= lost
            rec.events.append(Event(r, ATTACKER, None if a is None else net.names[a],
                                    net.names_of(lost), info.get("predicted"),
                                    info.get("nodes", 0), info.get("seconds", 0.0), s_before))
        elif s.turn == CHANCE:
            s, v = game.sample_chance(s, chance_rng)
            direct = (1 << v) if v is not None else 0
            rec.chance_lost |= direct
            lost = before & ~s.alive & ~direct
            rec.secondary |= lost
            rec.events.append(Event(r, CHANCE, None if v is None else net.names[v],
                                    net.names_of(lost), state=s_before))
        else:
            a, info = defender.choose(game, s, agent_rng)
            s = game.apply(s, a)
            rec.events.append(Event(r, DEFENDER, None if a is None else net.names[a], [],
                                    info.get("predicted"), info.get("nodes", 0),
                                    info.get("seconds", 0.0), s_before))

    rec.final = s
    rec.seconds = time.perf_counter() - t0
    return rec
