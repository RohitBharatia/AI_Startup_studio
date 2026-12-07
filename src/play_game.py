"""
Command line for the attacker vs. defender game.

Run from the repository root (or from src/ without the "src/" prefix):

  # one game, with a before/after figure
  uv run python src/play_game.py play --matrix src/examples/pollination_matrix.csv \
        --attacker generalist --defender expectiminimax --plot game.png

  # synthetic network with 10 plants and 10 pollinators (n = 20)
  uv run python src/play_game.py play --random 10 10 --attacker worst-case

  # replay the game in the browser with the ecograph battle UI
  uv run python src/play_game.py play --wol M_PL_036 --html battle.html

  # what does the search recommend right now?
  uv run python src/play_game.py recommend --random 10 10

  # full comparison table
  uv run python src/play_game.py experiment --random 10 10 --seeds 10 --out results.csv

  # short lists vs. exhaustive search (small networks only)
  uv run python src/play_game.py deviation --random 5 5
"""
import argparse
import sys
from dataclasses import asdict

from pollgame import (
    ATTACKERS,
    DEFENDERS,
    Expectiminimax,
    Game,
    GameConfig,
    Network,
    make_agent,
    play_game,
)


def add_network_args(p):
    src = p.add_mutually_exclusive_group()
    src.add_argument("--matrix", help="interaction matrix CSV (rows x columns, e.g. Web of Life)")
    src.add_argument("--edges", help="edge list CSV: first column plants, second pollinators")
    src.add_argument("--wol", metavar="NAME",
                     help="Web of Life network by name, e.g. M_PL_006 (downloaded the first time)")
    src.add_argument("--random", nargs=2, type=int, metavar=("PLANTS", "POLLINATORS"),
                     help="synthetic network instead of a file")
    p.add_argument("--connectance", type=float, default=0.25, help="for --random")
    p.add_argument("--net-seed", type=int, default=0, help="seed of the synthetic network")
    p.add_argument("--row-group", default="plant")
    p.add_argument("--col-group", default="pollinator")


def add_rule_args(p):
    p.add_argument("--rounds", type=int, default=5, help="T")
    p.add_argument("--ka", type=int, default=5, help="attacker budget")
    p.add_argument("--kd", type=int, default=2, help="defender budget")
    p.add_argument("--p", type=float, default=0.2, help="chance of an extra extinction")
    p.add_argument("--shortlist", type=int, default=8, help="0 = consider every species")
    p.add_argument("--depth", type=int, default=2, help="removals the search looks ahead")
    p.add_argument("--defender-order", default="fewest", choices=["fewest", "impact"],
                   help="defender short list: fewest partners (proposal) or biggest loss if removed")
    p.add_argument("--first", default="attacker", choices=["attacker", "defender"],
                   help="who moves first each round (proposal: attacker; UI mock-up: defender)")


def load_network(a) -> Network:
    if a.matrix:
        return Network.from_matrix(a.matrix, a.row_group, a.col_group)
    if a.edges:
        return Network.from_edge_list(a.edges, plant_group=a.row_group,
                                      pollinator_group=a.col_group)
    if a.wol:
        from pollgame import weboflife
        return weboflife.load(a.wol)
    plants, polls = a.random or (10, 10)
    return Network.random_bipartite(plants, polls, a.connectance, a.net_seed)


def config_from(a) -> GameConfig:
    return GameConfig(a.rounds, a.ka, a.kd, a.p, a.shortlist or None, a.defender_order, a.first)


def cmd_play(a):
    net = load_network(a)
    game = Game(net, config_from(a))
    print(f"{net}  {asdict(game.cfg)}\n")
    rec = play_game(game, make_agent("attacker", a.attacker, a.depth),
                    make_agent("defender", a.defender, a.depth), a.seed)
    print(rec.summary())
    print(f"Runtime: {rec.seconds:.2f}s")
    if a.plot:
        from pollgame.viz import plot_game
        print(f"Figure saved: {plot_game(rec, a.plot)}")
    if a.html:
        from pollgame.export import write_battle_html
        write_battle_html(rec, a.html, depth=a.depth)
        print(f"Battle replay saved: {a.html}  (open it in any browser)")


def cmd_recommend(a):
    net = load_network(a)
    game = Game(net, config_from(a))
    s = game.initial_state()
    print(f"{net}\n{s.turn.capitalize()} moves first. Values = predicted surviving fraction "
          f"(depth {a.depth}).")
    for _ in range(2):                      # the first decision of each player
        res = Expectiminimax(game, a.depth).search(s, root_values=True)
        if s.turn == "attacker":
            print("\nAttacker options (lower = worse for the network):")
            for v, val in sorted(res.action_values.items(), key=lambda kv: kv[1]):
                print(f"  remove {net.names[v]:<28} -> {val:.3f}")
        else:
            print("\nDefender options (higher = better):")
            for v, val in sorted(res.action_values.items(), key=lambda kv: -kv[1]):
                label = "pass" if v is None else f"protect {net.names[v]}"
                print(f"  {label:<36} -> {val:.3f}")
        print(f"  best: {'pass' if res.action is None else net.names[res.action]}")
        s = game.apply(s, res.action)
        if s.turn == "chance":              # assume chance spares the rest
            s = game.chance_outcomes(s)[0][1]
        if game.is_terminal(s):
            break


def cmd_experiment(a):
    from pollgame.experiments import run_grid, summarize
    net = load_network(a)
    df = run_grid({a.wol or a.matrix or a.edges or "synthetic": net}, a.attackers, a.defenders,
                  a.kd_list, a.p_list, range(a.seeds), config_from(a), a.depth)
    df.to_csv(a.out, index=False)
    print(f"\nSaved {len(df)} games to {a.out}\n")
    print("Mean surviving fraction (rows = defender, columns = attacker):")
    print(summarize(df).to_string())


def cmd_deviation(a):
    from pollgame.experiments import shortlist_deviation
    net = load_network(a)
    for k, v in shortlist_deviation(net, config_from(a), a.depth, a.shortlist or 8).items():
        print(f"  {k:<28} {v}")


def main(argv=None):
    p = argparse.ArgumentParser(description="Attacker vs. defender game on pollination networks")
    sub = p.add_subparsers(dest="cmd", required=True)

    pp = sub.add_parser("play", help="play one game")
    add_network_args(pp)
    add_rule_args(pp)
    pp.add_argument("--attacker", default="generalist", choices=list(ATTACKERS))
    pp.add_argument("--defender", default="expectiminimax", choices=list(DEFENDERS))
    pp.add_argument("--seed", type=int, default=0)
    pp.add_argument("--plot", help="save a before/after figure (PNG)")
    pp.add_argument("--html", help="save a battle replay for the browser (HTML)")
    pp.set_defaults(func=cmd_play)

    pr = sub.add_parser("recommend", help="show the value of every first move")
    add_network_args(pr)
    add_rule_args(pr)
    pr.set_defaults(func=cmd_recommend)

    pe = sub.add_parser("experiment", help="compare every attacker and defender")
    add_network_args(pe)
    add_rule_args(pe)
    pe.add_argument("--attackers", nargs="+", default=["random", "generalist", "specialist",
                                                       "clustered"], choices=list(ATTACKERS))
    pe.add_argument("--defenders", nargs="+", default=list(DEFENDERS), choices=list(DEFENDERS))
    pe.add_argument("--kd-list", nargs="+", type=int, default=[2, 3, 5])
    pe.add_argument("--p-list", nargs="+", type=float, default=[0.0, 0.2, 0.5])
    pe.add_argument("--seeds", type=int, default=5)
    pe.add_argument("--out", default="results.csv")
    pe.set_defaults(func=cmd_experiment)

    pd_ = sub.add_parser("deviation", help="short lists vs. exhaustive search")
    add_network_args(pd_)
    add_rule_args(pd_)
    pd_.set_defaults(func=cmd_deviation)

    a = p.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    sys.exit(main())
