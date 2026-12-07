# pollgame: attacker vs. defender on pollination networks

Implementation of the technical proposal (Phase 2): a two-player game on a
binary plant–pollinator network, solved with depth-limited **Expectiminimax**
(alpha-beta pruning + transposition table).

## Run it (from the repository root)

```bash
uv sync
uv run pytest                                   # 43 tests

# one game + before/after figure
uv run python src/play_game.py play --matrix src/examples/pollination_matrix.csv \
      --attacker generalist --defender expectiminimax --plot game.png

# synthetic network with n = 20 (the proof-of-concept size)
uv run python src/play_game.py play --random 10 10 --attacker worst-case --defender expectiminimax

# value of every first move ("recommended moves and their estimated payoff")
uv run python src/play_game.py recommend --random 10 10

# comparison table: all attackers x defenders x kD in {2,3,5} x p in {0,0.2,0.5}
uv run python src/play_game.py experiment --random 10 10 --seeds 10 --out results.csv

# short lists vs. exhaustive search on a small network (success criterion 3)
uv run python src/play_game.py deviation --random 5 5

# battle replay in the browser (UI mock-up design, real engine game) -> see ui/README.md
uv run python src/play_game.py play --wol M_PL_036 --html ui/my_battle.html
```

Every command accepts the rule options `--rounds --ka --kd --p --shortlist --depth
--defender-order --first`; the defaults are the proposal's values (T = 5, kA = 5,
kD = 2, p = 0.2, short lists of 8, 2-round look-ahead, attacker first).
Networks: `--wol M_PL_036` (Web of Life, by name), `--matrix` (Web of Life style
matrix), `--edges` (plant, pollinator list) or `--random PLANTS POLLINATORS`.

## Web of Life data (proposal, Section 4)

```bash
uv run python src/download_weboflife_pollination.py        # all ~180 pollination networks
uv run python src/download_weboflife_pollination.py --names M_PL_036 M_PL_008
```

Networks are cached in `data/weboflife/` (not tracked by git) together with
`network_summary.csv`: species, plants, pollinators, links, connectance, share of
specialists, components, country and the reference to cite. The column
`in_proposal_range` marks the networks with 20–60 species. Collections such as
M_PL_061 come as sub-networks (M_PL_061_03, ...); the collection name itself fails.

## Files

| File | Proposal section |
|---|---|
| `network.py` | Notation: species, partners, loaders (Web of Life matrix, synthetic, hand-made) |
| `game.py` | States, actions, short lists, cascade rule, chance step, payoff, terminal test |
| `search.py` | Expectiminimax (MAX defender / MIN attacker / chance average), depth limit, alpha-beta, transposition table |
| `agents.py` | Baselines: random, generalist, specialist, clustered and worst-case attackers; pass, random, highest-degree, greedy and Expectiminimax defenders |
| `play.py` | Plays one game, records actions, predicted vs. realised payoff, losses, runtimes |
| `experiments.py` | Batch runs and the short-list deviation report |
| `viz.py` | Before/after figure |
| `weboflife.py`, `../download_weboflife_pollination.py` | Web of Life download + `network_summary.csv` |
| `export.py`, `templates/battle.html` | Battle replay for the browser (design from the UI mock-up) |
| `../play_game.py` | Command line |
| `../../tests/test_pollgame.py` | Hand-checked toy graphs, determinism, search vs. plain Expectiminimax |

## Decisions not fixed by the proposal

* **Tie-breaking**: higher betweenness (on the original network), then lower index, so every run is deterministic.
* **Depth** counts attacker removals: `--depth 2` sees the next two removals, their chance steps and the defender's replies.
* **Attacker cannot move** (no budget or everything protected): it passes and there is no chance step.
* **Alpha-beta with chance**: with two chance outcomes the children are searched with a full window (exact, simple); with p = 0 the window is passed through, so Stage A gets full pruning.
* **Who moves first** (`--first`): `attacker` (proposal, Section 3) or `defender` (UI mock-up). With the defender first, a round is protect → remove → chance.
* **Defender short list** (`--defender-order`): `fewest` (default, as written in the proposal) or `impact` (species whose removal would lose the most species first).

## Findings so far (synthetic n = 20 networks)

* **Cascades are only one level deep.** A species dies only when *all* its partners are dead, so its own death cannot leave anyone else without partners. Only direct removals and chance losses trigger losses. ("shallow cascades", Section 6.)
* With the proposal's defender short list (`fewest`), the Expectiminimax defender **cannot protect the hubs** the attacker goes after and does worse than the greedy and highest-degree baselines.
* With `--defender-order impact` it matches the greedy defender, because shallow cascades make the immediate loss an almost perfect guide.
