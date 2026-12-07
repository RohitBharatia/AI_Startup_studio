"""
Tests for the game (proposal, Section 5, success criteria):
  (1) hand-checked toy graphs   (2) same seed -> same result
  plus: alpha-beta + transposition table give the same values as a plain,
  unpruned Expectiminimax written independently below.
"""
from pathlib import Path

import pytest

from pollgame import (
    ATTACKER,
    CHANCE,
    DEFENDER,
    Expectiminimax,
    Game,
    GameConfig,
    Network,
    State,
    make_agent,
    play_game,
)
from pollgame.experiments import shortlist_deviation

EXAMPLE = Path(__file__).resolve().parents[1] / "src" / "examples" / "pollination_matrix.csv"


def mask(net, *names):
    return sum(1 << net.index(n) for n in names)


# ---------------------------------------------------------------- toy graphs
@pytest.fixture
def star():
    """One plant P visited by three pollinators A, B, C."""
    return Network.from_pairs([("P", "A"), ("P", "B"), ("P", "C")])


@pytest.fixture
def star_and_pair():
    """Star P1-{A,B,C} plus a separate pair P2-D (n = 6)."""
    return Network.from_pairs([("P1", "A"), ("P1", "B"), ("P1", "C"), ("P2", "D")])


def test_toy1_removing_the_hub_kills_everything(star):
    g = Game(star, GameConfig(p_chance=0))
    s = g.apply(g.initial_state(), star.index("P"))
    assert s.alive == 0
    assert g.is_terminal(s) and g.payoff(s) == 0


def test_toy2_shared_partner_survives():
    net = Network.from_pairs([("P1", "A"), ("P1", "B"), ("P2", "B")])
    g = Game(net, GameConfig(p_chance=0))
    s = g.apply(g.initial_state(), net.index("P1"))
    assert s.alive == mask(net, "P2", "B")          # A lost its only partner
    assert g.payoff(s) == 0.5


def test_toy3_protected_species_is_immune_to_cascades(star):
    g = Game(star, GameConfig(p_chance=0))
    s = State(star.full_mask, mask(star, "A"), 5, 1, 1, ATTACKER)
    s = g.apply(s, star.index("P"))
    assert s.alive == mask(star, "A")                # B and C lost, A protected


def test_toy4_chance_kills_the_weakest_species():
    # degrees: P1 1, P2 2, A 2, B 1  -> tie P1/B, both betweenness 0 -> lower index (P1)
    net = Network.from_pairs([("P1", "A"), ("P2", "A"), ("P2", "B")])
    g = Game(net, GameConfig(p_chance=1.0))
    s = net.full_mask
    st = State(s, 0, 5, 2, 1, CHANCE)
    assert g.chance_victim(st) == net.index("P1")
    (prob, nxt), = g.chance_outcomes(st)
    assert prob == 1.0 and nxt.alive == mask(net, "P2", "A", "B") and nxt.turn == DEFENDER

    half = Game(net, GameConfig(p_chance=0.3)).chance_outcomes(st)
    assert [round(p, 2) for p, _ in half] == [0.7, 0.3]


def test_toy5_search_protects_the_hub(star_and_pair):
    """Defender (1 protection) must protect P1, otherwise the next removal
    of P1 wipes out 4 of 6 species."""
    net = star_and_pair
    g = Game(net, GameConfig(rounds=2, attacker_budget=1, defender_budget=1, p_chance=0))
    s = State(net.full_mask, 0, 1, 1, 1, DEFENDER)
    res = Expectiminimax(g, depth=2).search(s, root_values=True)
    assert net.names[res.action] == "P1"
    assert res.value == pytest.approx(4 / 6)         # attacker then removes P2 (and D)
    assert res.action_values[None] == pytest.approx(2 / 6)   # pass: P1 is removed


def test_impact_order_puts_the_hub_first(star_and_pair):
    net = star_and_pair
    s = State(net.full_mask, 0, 5, 2, 1, DEFENDER)
    g = Game(net, GameConfig(defender_order="impact"))
    assert g.removal_loss(s, net.index("P1")) == 4
    assert net.names[g.candidate_actions(s)[0]] == "P1"
    # the proposal's order lists the species with the fewest partners first
    first = Game(net, GameConfig()).candidate_actions(s)[0]
    assert star_and_pair.degree(first) == 1
    # chance always uses "fewest partners", whatever the defender's order
    assert g.chance_victim(s) == Game(net, GameConfig()).chance_victim(s)


def test_toy5_baselines(star_and_pair):
    net = star_and_pair
    g = Game(net, GameConfig(p_chance=0))
    s0 = g.initial_state()
    a, _ = make_agent("attacker", "generalist").choose(g, s0, None)
    assert net.names[a] == "P1"
    s = s0._replace(turn=DEFENDER)
    a, _ = make_agent("defender", "greedy").choose(g, s, None)
    assert net.names[a] == "P1"


# ---------------------------------------------------------------- legality
def test_budgets_and_illegal_moves(star):
    g = Game(star, GameConfig())
    s = State(star.full_mask, mask(star, "A"), 0, 0, 1, ATTACKER)
    assert g.candidate_actions(s) == [None]
    with pytest.raises(ValueError):
        g.apply(s, star.index("P"))                 # attacker has no budget
    s = s._replace(kA=1)
    with pytest.raises(ValueError):
        g.apply(s, star.index("A"))                 # A is protected
    with pytest.raises(ValueError):
        g.apply(s, None)                            # cannot pass while able to remove
    d = s._replace(turn=DEFENDER)
    assert g.candidate_actions(d) == [None]         # kD = 0 -> only pass
    with pytest.raises(ValueError):
        g.apply(d, star.index("B"))


def test_shortlists_have_the_proposed_size():
    net = Network.random_bipartite(10, 10, seed=3)
    g = Game(net, GameConfig())
    s = g.initial_state()
    att = g.candidate_actions(s)
    assert len(att) == 8
    degs = [net.degree(v, s.alive) for v in att]
    assert degs == sorted(degs, reverse=True)
    assert max(net.degree(v, s.alive) for v in range(net.n)) == degs[0]
    dfd = g.candidate_actions(s._replace(turn=DEFENDER))
    assert len(dfd) == 9 and dfd[-1] is None        # 8 species + pass


# ---------------------------------------------------------------- search correctness
def plain_expectiminimax(g: Game, s: State) -> float:
    """Textbook Expectiminimax to the end of the game: no pruning, no table."""
    if g.is_terminal(s):
        return g.payoff(s)
    if s.turn == CHANCE:
        return sum(p * plain_expectiminimax(g, c) for p, c in g.chance_outcomes(s))
    vals = [plain_expectiminimax(g, g.apply(s, a)) for a in g.candidate_actions(s)]
    return max(vals) if s.turn == DEFENDER else min(vals)


@pytest.mark.parametrize("seed", [0, 1, 2])
@pytest.mark.parametrize("p", [0.0, 0.2, 0.5])
def test_alphabeta_and_table_match_plain_search(seed, p):
    net = Network.random_bipartite(4, 4, connectance=0.4, seed=seed)
    g = Game(net, GameConfig(rounds=2, attacker_budget=2, defender_budget=1, p_chance=p,
                             shortlist=None))
    s0 = g.initial_state()
    expected = plain_expectiminimax(g, s0)
    fast = Expectiminimax(g, depth=10)
    assert fast.search(s0).value == pytest.approx(expected)
    # and for the defender's first decision
    s1 = g.chance_outcomes(g.apply(s0, fast.search(s0).action))[-1][1]
    assert fast.search(s1).value == pytest.approx(plain_expectiminimax(g, s1))


@pytest.mark.parametrize("depth", [1, 2])
def test_depth_limited_search_is_independent_of_pruning(depth):
    net = Network.random_bipartite(6, 6, seed=7)
    g = Game(net, GameConfig(p_chance=0.2))
    s0 = g.initial_state()
    plain = Expectiminimax(g, depth, alphabeta=False, transposition=False)
    fast = Expectiminimax(g, depth)
    r_plain, r_fast = plain.search(s0, root_values=True), fast.search(s0, root_values=True)
    assert r_fast.value == pytest.approx(r_plain.value)
    assert r_fast.action_values == pytest.approx(r_plain.action_values)
    assert r_fast.nodes <= r_plain.nodes


# ---------------------------------------------------------------- full games
@pytest.mark.parametrize("attacker", ["random", "generalist", "specialist", "clustered"])
@pytest.mark.parametrize("defender", ["pass", "random", "highest-degree", "greedy",
                                      "expectiminimax"])
def test_full_games_respect_the_rules(attacker, defender):
    net = Network.random_bipartite(6, 6, seed=1)
    cfg = GameConfig(p_chance=0.5)
    rec = play_game(Game(net, cfg), make_agent("attacker", attacker),
                    make_agent("defender", defender), seed=4)
    f = rec.final
    assert 0 <= rec.payoff <= 1
    assert rec.removed.bit_count() <= cfg.attacker_budget
    assert f.protected.bit_count() <= cfg.defender_budget
    assert f.protected & ~f.alive == 0               # protected species never die
    assert rec.removed & f.protected == 0
    assert f.r > cfg.rounds or f.alive == 0
    # every species is accounted for exactly once
    lost = rec.removed | rec.chance_lost | rec.secondary
    assert lost | f.alive == net.full_mask and lost & f.alive == 0


def test_same_seed_same_game():
    net = Network.random_bipartite(8, 8, seed=2)
    g = Game(net, GameConfig(p_chance=0.5))
    runs = [play_game(g, make_agent("attacker", "random"), make_agent("defender", "random"), 11)
            for _ in range(2)]
    assert [(e.player, e.action, e.lost) for e in runs[0].events] == \
           [(e.player, e.action, e.lost) for e in runs[1].events]
    assert runs[0].final == runs[1].final


def test_matrix_loader_reads_the_example():
    net = Network.from_matrix(EXAMPLE)
    assert net.n == 11 and net.n_edges == 24
    assert net.groups.count("plant") == 5 and net.groups.count("pollinator") == 6


# ---------------------------------------------------------------- UI mock-up integration
MOCKUP = EXAMPLE.parent / "hummingbird_mockup_edges.csv"


def test_defender_first_round_order(star_and_pair):
    net = star_and_pair
    g = Game(net, GameConfig(first="defender", p_chance=0.5))
    s = g.initial_state()
    assert s.turn == DEFENDER and s.r == 1
    s = g.apply(s, net.index("P1"))
    assert s.turn == ATTACKER and s.r == 1            # same round: attacker answers
    s = g.apply(s, net.index("P2"))
    assert s.turn == CHANCE and s.r == 1
    assert all(c.turn == DEFENDER and c.r == 2 for _, c in g.chance_outcomes(s))


def test_mockup_network_reproduces_the_ui_numbers():
    """UI mock-up README: shield 1, then 1 removal -> minimax keeps 39/43,
    highest-degree shield 36, no shield 36."""
    net = Network.from_edge_list(MOCKUP, pollinator_group="hummingbird")
    assert (net.n, net.n_edges) == (43, 58)
    cfg = GameConfig(rounds=1, attacker_budget=1, defender_budget=1, p_chance=0,
                     shortlist=None, first="defender")
    g = Game(net, cfg)

    def survivors(defender):
        rec = play_game(g, make_agent("attacker", "worst-case"), make_agent("defender", defender))
        return rec.final.alive.bit_count(), rec

    best, rec = survivors("expectiminimax")
    assert best == 39
    assert net.names_of(rec.final.protected) == ["Cynanthus latirostris"]
    assert survivors("highest-degree")[0] == 36
    assert survivors("pass")[0] == 36


def test_edge_list_loader_is_strict_and_tidy(tmp_path):
    csv = tmp_path / "edges.csv"
    csv.write_text("Plant,Visitor,visits\n Rosa ,Bee,3\nRosa,Fly,1\n,Bee,2\nLily,Bee,4\n",
                   encoding="utf-8")
    net = Network.from_edge_list(csv)
    assert sorted(net.names) == ["Bee", "Fly", "Lily", "Rosa"]   # blank row dropped, spaces trimmed
    assert net.n_edges == 3
    bad = tmp_path / "bad.csv"
    bad.write_text("a,b\nX,Y\nY,Z\n", encoding="utf-8")            # Y in both columns
    with pytest.raises(ValueError, match="bipartite"):
        Network.from_edge_list(bad)


def test_weboflife_parsing_offline():
    """Formats as returned by the Web of Life API (checked against the live site)."""
    from pollgame.weboflife import (
        parse_links,
        parse_network_info,
        parse_roles,
        summarize_network,
    )
    links_json = ('[{"network_name":"M_PL_X","species1":"Rosa","species2":"Bee","connection_strength":"2"},'
                  '{"network_name":"M_PL_X","species1":"Fly","species2":"Rosa","connection_strength":"1"},'
                  '{"network_name":"M_PL_X","species1":"Lily","species2":"Bee","connection_strength":""}]')
    roles = parse_roles('species,abundance,role\n"Bee",,Pollinator\n"Fly",,Pollinator\n"Rosa",,Plant\n')
    links = parse_links(links_json, roles)
    assert set(map(tuple, links[["plant", "pollinator"]].values)) == {("Rosa", "Bee"), ("Rosa", "Fly"),
                                                                      ("Lily", "Bee")}
    strength = {(p, a): w for p, a, w in links.values}
    assert strength == {("Rosa", "Bee"): 2.0, ("Rosa", "Fly"): 1.0, ("Lily", "Bee"): 1.0}  # "" -> 1
    info = parse_network_info("network_name,network_type,is_weighted,country\n"
                              "M_PL_X,Pollination,1,Chile\nA_HP_1,Host-Parasite,1,Peru\n")
    assert info["network_type"].tolist() == ["Pollination", "Host-Parasite"]
    row = summarize_network("M_PL_X", links, {"country": "Chile"})
    assert (row["species"], row["plants"], row["pollinators"], row["links"]) == (4, 2, 2, 3)
    assert row["in_proposal_range"] is False and row["country"] == "Chile"


def test_battle_export(tmp_path):
    from pollgame.export import PLACEHOLDER, game_to_dict, write_battle_html
    net = Network.from_edge_list(MOCKUP, pollinator_group="hummingbird")
    g = Game(net, GameConfig(first="defender", p_chance=0.5))
    rec = play_game(g, make_agent("attacker", "generalist"),
                    make_agent("defender", "expectiminimax"), seed=3)
    d = game_to_dict(rec)
    assert d["hub_group"] == "hummingbird" and len(d["nodes"]) == 43 and len(d["edges"]) == 58
    kinds = {s["type"] for s in d["steps"]}
    assert {"defend", "strike"} <= kinds
    for s in d["steps"]:
        if s["type"] == "defend":
            vals = [o["value"] for o in s["options"] if o["v"] is not None]
            assert vals == sorted(vals, reverse=True)
    assert d["result"]["survivors"] == rec.final.alive.bit_count()
    assert {b["defender"] for b in d["result"]["baselines"]} >= {"pass", "greedy"}
    html = (tmp_path / "battle.html")
    write_battle_html(rec, str(html))
    text = html.read_text(encoding="utf-8")
    assert PLACEHOLDER not in text and "Cynanthus latirostris" in text


def test_shortlist_deviation_report_runs():
    out = shortlist_deviation(Network.random_bipartite(5, 5, seed=0),
                              GameConfig(p_chance=0.2), depth=1, shortlist=3)
    # the short lists cut both players' options, so the value may move either way
    for k in ("attacker_value_exhaustive", "attacker_value_shortlist",
              "defender_value_exhaustive", "defender_value_shortlist"):
        assert 0 <= out[k] <= 1
    assert out["nodes_shortlist"] < out["nodes_exhaustive"]
