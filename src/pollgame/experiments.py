"""Batch experiments (proposal, Sections 4-5): every attacker x defender x
defender budget x p x seed on one or more networks, saved as a table."""
from __future__ import annotations

import itertools
import time
from dataclasses import replace

import pandas as pd

from .agents import make_agent
from .game import Game, GameConfig
from .network import Network
from .play import play_game
from .search import Expectiminimax

DEFAULT_CONFIG = GameConfig()


def run_grid(networks: dict[str, Network], attackers, defenders,
             defender_budgets=(2, 3, 5), ps=(0.0, 0.2, 0.5), seeds=range(5),
             base: GameConfig = DEFAULT_CONFIG, depth: int = 2, progress=True) -> pd.DataFrame:
    rows = []
    combos = list(itertools.product(networks.items(), defender_budgets, ps))
    t0 = time.perf_counter()
    for k, ((net_name, net), kD, p) in enumerate(combos, 1):
        game = Game(net, replace(base, defender_budget=kD, p_chance=p))
        for att_name, def_name in itertools.product(attackers, defenders):
            att = make_agent("attacker", att_name, depth)
            dfd = make_agent("defender", def_name, depth)
            for seed in seeds:
                row = play_game(game, att, dfd, seed).to_row()
                row["network"] = net_name
                rows.append(row)
        if progress:
            print(f"[{k}/{len(combos)}] {net_name}  kD={kD}  p={p}  "
                  f"({time.perf_counter() - t0:.0f}s)", flush=True)
    df = pd.DataFrame(rows)
    return df[["network"] + [c for c in df.columns if c != "network"]]


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Mean surviving fraction: defenders as rows, attackers as columns."""
    return df.pivot_table(index="defender", columns="attacker", values="payoff",
                          aggfunc="mean").round(3)


def shortlist_deviation(net: Network, config: GameConfig = DEFAULT_CONFIG, depth: int = 2,
                        shortlist: int = 8) -> dict:
    """Success criterion (3): on small networks, compare the move and value
    found with the short lists against an exhaustive search (all moves)."""
    out = {"n": net.n}
    game_full = Game(net, replace(config, shortlist=None))
    game_short = Game(net, replace(config, shortlist=shortlist))
    # value of the initial position (attacker to move) and the defender's first decision
    s0 = game_full.initial_state()
    a_full = Expectiminimax(game_full, depth).search(s0)
    a_short = Expectiminimax(game_short, depth).search(s0)
    # defender's first turn: after the exhaustive attacker's move, no chance loss
    s1 = game_full.chance_outcomes(game_full.apply(s0, a_full.action))[0][1]
    d_full = Expectiminimax(game_full, depth).search(s1)
    d_short = Expectiminimax(game_short, depth).search(s1)
    out.update(
        attacker_value_exhaustive=a_full.value, attacker_value_shortlist=a_short.value,
        attacker_same_move=a_full.action == a_short.action,
        defender_value_exhaustive=d_full.value, defender_value_shortlist=d_short.value,
        defender_same_move=d_full.action == d_short.action,
        nodes_exhaustive=a_full.nodes + d_full.nodes, nodes_shortlist=a_short.nodes + d_short.nodes,
    )
    return out
