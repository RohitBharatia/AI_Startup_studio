# ecograph – UI mockup

UI concept for the AI Startup Studio project (attacker vs defender game on plant–pollinator networks).
Live, clickable version: https://claude.ai/artifact/HtSphA73ReJMgbDMamdeSr

## Run the battle demo in a browser

`index.html` is a standalone version of the battle screen. Download it and open it in any browser (Chrome, Firefox, Safari, Edge). No installation and no server needed. The game logic (cascade rule, best attacker response, minimax over the shield options) runs live in the page, so choosing a different card really changes the attacker's answer.

## Screens

| File | Screen |
|---|---|
| `design/Main.dc.html` | 1 · Setup: network, budgets, AI look-ahead, mode |
| `design/Game.dc.html` | 2 · Battle: 3D sphere network, phases Scan → Defend → Attack → Cascade → Score, each species played through step by step |
| `design/Tree.dc.html` | 3 · Search tree: minimax with alpha-beta pruning, step by step |
| `design/Result.dc.html` | 4 · Result and comparison with baseline strategies |
| `design/Explore.dc.html` | 5 · Explore mode: cleaned-up version of the current population-dynamics viewer |

The `.dc.html` files are Claude Design canvas files. They need the canvas runtime (`support.js`), so they do not open on their own in a browser. Use the link above to view and click through them.

## Example network and numbers

- 8 hummingbirds, 35 plants, 58 links. Species names are real Mexican hummingbirds and plants; **the links are invented** for illustration.
- Game as in section 5 of the technical proposal: the defender shields 1 species, then the attacker removes 1 species, then the extinction cascade runs (a species dies when it has no partner left; shielded species never die).
- Results on this network: shield chosen by minimax = 39/43 species survive; shield the species with the most links = 36; random shield (average) = 36.2; no shield = 36.
- On strongly nested real networks, the highest-degree baseline may be as good as minimax. Check this on the Web of Life data before the pitch.

## Scripts

- `scripts/net2.py`: example network, cascade rule and best attacker response (brute force).
- `scripts/svg.py`: draws the two-column network graphics used in the Result and Explore screens (reads `scripts/net.json`).

## Implementation note

The battle look (rotating 3D spheres, glass panels) is not realistic in matplotlib. A web front end (Plotly 3D or three.js, e.g. inside Dash or Streamlit) would be needed. Treat it as the target picture for the pitch and the "What's next" slide, not as the MVP.
