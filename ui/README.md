# User interface

Two pieces of work are combined here:

| Piece | Who / where | What it does |
|---|---|---|
| **UI mock-up** | teammate, [Bidou24/ecograph-ui-mockup](https://github.com/Bidou24/ecograph-ui-mockup) (copied into `mockup/` at commit `d1d3ce4`) | Visual design of the 5 screens and a one-round browser demo (`mockup/index.html`) |
| **Game engine** | `src/pollgame/` | The full game from the technical proposal (5 rounds, budgets, chance, Expectiminimax) |
| **Battle replay** | `src/pollgame/templates/battle.html` + `src/pollgame/export.py` | The mock-up's battle screen, driven by a real game played by the engine |
| **Explore mode** | `src/ecograph/` | Population-dynamics viewer (screen 5 of the mock-up) |

## Open the example

Double-click `battle_example.html` (any browser, no installation). It uses the
mock-up's example network (links invented), shown with the generic groups plant /
pollinator. Controls: ◀ / ▶ or the arrow keys step through the game, space toggles
auto-play, and `battle_example.html#step=20` opens a given step (handy for slides).

## Make your own replay

```bash
# the chosen Web of Life network (downloaded the first time)
uv run python src/play_game.py play --wol M_PL_036 --attacker worst-case --kd 2 \
      --defender-order impact --seed 1 --html ui/my_battle.html

# the example above
uv run python src/play_game.py play --edges src/examples/hummingbird_mockup_edges.csv \
      --attacker worst-case --kd 2 --defender-order impact --seed 1 --html ui/battle_example.html
```

Any `play` option works (`--matrix`, `--random`, `--attacker`, `--defender`, `--kd`, `--p`,
`--depth`, `--first`, `--seed`, ...). The HTML file contains all data, so it can be
sent around or put on a slide as it is.

## Any network works

| Your data | Command |
|---|---|
| A Web of Life network by name (downloaded the first time) | `--wol M_PL_036` |
| Web of Life matrix (first column = species in rows, any non-zero cell = link) | `--matrix my_network.csv` |
| Matrix with pollinators as rows | `--matrix my_network.csv --row-group pollinator --col-group plant` |
| Edge list (one row per link: plant, pollinator, extra columns ignored) | `--edges my_links.csv` |
| Other guilds (e.g. hosts and parasites) | add `--row-group host --col-group parasite` (for `--edges`: first column, second column) |
| No data yet | `--random 20 30 --connectance 0.15` |

The page adapts to the network: the smaller group sits in the centre, the node size
shrinks for big networks and only the most connected species keep a permanent label.
Tested from 11 up to 320 species (about 10 s to build the page at 320).
Underscores in names (`Apis_mellifera`) are shown as spaces. The network must be
bipartite: a species listed in both columns gives a clear error.

## What the replay shows

The whole page fits on one screen (no scrolling). The bar at the top shows **who is
playing**: the active player lights up in its colour (defender blue, attacker red,
chance purple, consequences grey) and the frame around the network takes the same
colour. The small boxes on the right of that bar count the species alive after each round.

* **Defender's turn:** every species the AI considered protecting, with the number
  of species it expects to survive (Expectiminimax value × n); BEST marks the AI's
  favourite and CHOSEN the move actually played.
* **Attacker's turn:** the most damaging targets right now, then the removal.
* **Chance / Consequences:** each species lost, and why.
* **Result:** this game against every other defender strategy, with the same
  attacker and the same random events, plus a summary of protected and lost species.
* Left: a short log of what happened. Bottom: controls (◀ ▶, play/pause,
  next round) and the colour legend.

## Differences from the mock-up demo

* The mock-up plays **one** round (1 shield, 1 removal, no chance). The replay plays
  the proposal's full game. With `--rounds 1 --ka 1 --kd 1 --p 0 --shortlist 0
  --first defender` the engine reproduces the mock-up's numbers exactly (39/43 with
  the minimax shield, 36 with the highest-degree shield or none); see
  `test_mockup_network_reproduces_the_ui_numbers` in `tests/`.
* **Who moves first** is still open: the proposal says attacker, the mock-up says
  defender. `--first attacker|defender` supports both.
* In the mock-up the user picks a card and the attacker answers live. The replay
  shows a recorded game, so picking a card does not change it. A live version needs
  the Python engine behind a small web server (for example Streamlit or Flask).
* **Cascade waves:** with the "no partner left" rule all secondary losses happen in
  the first wave, so the replay never shows a "wave 2".
* The hummingbird network uses real species names, but **the links are invented**
  (see `mockup/README.md`).
