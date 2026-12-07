"""
Export a played game for the battle UI (based on the ecograph UI mock-up).

game_to_dict()  -> plain dict (JSON-ready): network, rules, every step of the
                   game, the defender's options with their predicted values,
                   the attacker's most damaging options, and the baselines.
write_battle_html() -> one self-contained HTML file that replays the game in
                   the browser (no server, no installation).
"""
from __future__ import annotations

import json
from importlib import resources

from .agents import DEFENDERS, make_agent
from .game import ATTACKER, CHANCE, DEFENDER
from .network import bits
from .play import GameRecord, play_game
from .search import Expectiminimax

PLACEHOLDER = "__POLLGAME_DATA__"


def _defender_options(rec: GameRecord, state, depth: int, n_options: int) -> list[dict]:
    """What the search thinks of each shield (value = predicted surviving fraction)."""
    res = Expectiminimax(rec.game, depth).search(state, root_values=True)
    ranked = sorted(res.action_values.items(), key=lambda kv: -kv[1])
    opts = [{"v": a, "value": round(v, 4)} for a, v in ranked if a is not None][:n_options]
    if None in res.action_values:
        opts.append({"v": None, "value": round(res.action_values[None], 4)})
    return opts


def _attacker_scan(rec: GameRecord, state, n: int = 4) -> list[dict]:
    """The attacker's most damaging removals right now (immediate loss)."""
    g = rec.game
    out = []
    for v in g.biggest_loss(state)[:n]:
        after = g.cascade(state.alive & ~(1 << v), state.protected)
        dies = list(bits(state.alive & ~after & ~(1 << v)))    # who the cascade would take
        out.append({"v": v, "loss": 1 + len(dies), "dies": dies})
    return out


def baselines(rec: GameRecord, depth: int = 2) -> list[dict]:
    """Same attacker, same seed, every defender -> surviving species."""
    out = []
    for name in DEFENDERS:
        r = play_game(rec.game, make_agent("attacker", rec.attacker, depth),
                      make_agent("defender", name, depth), rec.seed)
        out.append({"defender": name, "survivors": r.final.alive.bit_count()})
    return out


def game_to_dict(rec: GameRecord, depth: int = 2, n_options: int = 5,
                 with_baselines: bool = True) -> dict:
    """Everything the battle page needs, and nothing more."""
    g, net = rec.game, rec.game.net
    idx = net.index
    groups = list(dict.fromkeys(net.groups))
    sizes = {grp: net.groups.count(grp) for grp in groups}
    hub = min(groups, key=lambda grp: (sizes[grp], -groups.index(grp)))  # smaller group in the centre

    steps = []
    for e in rec.events:
        v = None if e.action is None else idx(e.action)
        lost = [idx(x) for x in e.lost]
        if e.player == DEFENDER:
            steps.append({"type": "defend", "round": e.round, "v": v,
                          "options": _defender_options(rec, e.state, depth, n_options)})
        elif e.player == ATTACKER:
            if v is None:
                steps.append({"type": "attacker-pass", "round": e.round})
                continue
            steps.append({"type": "strike", "round": e.round, "v": v,
                          "scan": _attacker_scan(rec, e.state)})
        elif e.player == CHANCE:
            steps.append({"type": "chance", "round": e.round, "v": v})
        if e.player != DEFENDER:
            steps += [{"type": "die", "round": e.round, "v": x} for x in lost]

    cfg = g.cfg
    return {
        "nodes": [{"name": net.names[v], "group": net.groups[v]} for v in range(net.n)],
        "edges": [[u, v] for u, v in net.edges()],
        "hub_group": hub,
        "groups": groups,
        "config": {"rounds": cfg.rounds, "kA": cfg.attacker_budget, "kD": cfg.defender_budget,
                   "p": cfg.p_chance, "first": cfg.first, "depth": depth},
        "attacker": rec.attacker,
        "defender": rec.defender,
        "steps": steps,
        "result": {
            "survivors": rec.final.alive.bit_count(),
            "baselines": baselines(rec, depth) if with_baselines else [],
        },
    }


def write_battle_html(rec: GameRecord, path: str, **kwargs) -> str:
    data = json.dumps(game_to_dict(rec, **kwargs), ensure_ascii=False)
    data = data.replace("</", "<\\/")            # safe inside a <script> tag
    template = resources.files("pollgame").joinpath("templates/battle.html").read_text("utf-8")
    if PLACEHOLDER not in template:
        raise RuntimeError("battle.html template has no data placeholder")
    with open(path, "w", encoding="utf-8") as f:
        f.write(template.replace(PLACEHOLDER, data))
    return path
