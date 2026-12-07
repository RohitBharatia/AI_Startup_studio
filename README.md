# AI startup Studio.
This repository is to track the project for the Intro to Artificial intelligence semester. 

## Project description
An attacker vs. defender game on plant–pollinator networks. The attacker removes
species, the defender protects them, and species that lose all their partners die
out. The defender's moves are chosen by an AI that uses **Expectiminimax** search
(see the technical proposal). Networks come from [Web of Life](https://www.web-of-life.es).

## Tools
Tools used in this project: 
- pandas
- pandera
- pydantic
- networkx 
- pyvis
- numpy
- matplotlib
- pytest
- Jupyter (ipykernel)


## Installation:
#### Git Clone
Clone this repository using the ssh protocol:
```bash
git clone git@github.com:RohitBharatia/AI_Startup_studio.git
cd /AI_startup_studio
```

#### UV
Ensure you have a working installation of UV.

MacOs/Linux
```bash
curl -sSf https://install.astral.sh/uv | sh
```

Windows:
```bash
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
Additional documentation can be found at : https://docs.astral.sh/uv/getting-started/installation/

#### .venv building
In your terminal run:
```bash
uv sync
```
This should result in a directory: .venv to be build as well as files like uv.lock.

#### Adding packages:
To add packages to the environment use: 
```bash
uv add <package>
```
Or to add to development environment use:
```bash
uv add --dev <package>
```
To update the packages in the .toml use:
```bash
uv lock --upgrade
```
## How to run the project
Run every command from the repository folder (`AI_Startup_studio`), after `uv sync`.

#### 1. Check that everything works
```bash
uv run pytest
```
You should see `48 passed`.

#### 2. Play one game (example: Web of Life network M_PL_036, 22 species)
```bash
uv run python src/play_game.py play --wol M_PL_036 --html ui/battle.html
```
This downloads the network (first time only), plays 5 rounds and prints every move
in the terminal:
```
generalist attacker vs expectiminimax defender  (seed 0)
  round 1  attacker removes Azorina vidalii   -> lost: Calliphora sp1 M_PL_036, Unidentified sp7 M_PL_036
  round 1  defender protects Beta maritima   [predicted payoff 0.664, 3729 nodes, 0.03s]
  ...
Survivors: 10/22  ->  payoff U = 0.455   (interactions kept: 20%)
```
The defender's "predicted payoff" is the AI's estimate of the fraction of species
that will survive; the payoff U at the end is the real result.

#### 3. Watch the game in the browser
Open `ui/battle.html` (double-click it, or `start ui/battle.html` on Windows,
`open ui/battle.html` on macOS). No installation needed.

- The bar at the top shows **who is playing**: attacker (red), defender (blue),
  chance (purple), consequences (grey).
- ◀ / ▶ (or the arrow keys) go step by step, **NEXT ROUND** skips ahead.
- At the end, the AI defender is compared with simpler strategies.

#### 4. Try something else
Add options to the command of step 2:

| Option | What it changes | Example |
|---|---|---|
| `--wol NAME` | another Web of Life network | `--wol M_PL_008` |
| `--edges FILE` / `--matrix FILE` | your own CSV (plant, pollinator list / matrix) | `--edges my_links.csv` |
| `--attacker` | `worst-case` (AI), `generalist`, `specialist`, `random`, `clustered` | `--attacker worst-case` |
| `--defender` | `expectiminimax` (AI), `greedy`, `highest-degree`, `random`, `pass` | `--defender greedy` |
| `--kd` | number of protections | `--kd 3` |
| `--p` | chance of an extra random extinction | `--p 0.5` |
| `--seed` | another game (same seed = same game) | `--seed 7` |

All options: `uv run python src/play_game.py play --help`

#### 5. Choose a network / compare strategies
```bash
# download all Web of Life pollination networks + data/weboflife/network_summary.csv
uv run python src/download_weboflife_pollination.py

# play every attacker against every defender and save a results table
uv run python src/play_game.py experiment --wol M_PL_036 --seeds 10 --out results.csv
```
In `network_summary.csv`, the column `in_proposal_range` marks the networks with
20–60 species.

More details: `src/pollgame/README.md` (game and AI) and `ui/README.md` (browser page).

## File management
Data is not tracked and housed in data/
Files are housed in src/ 

| Folder | Content |
|---|---|
| `src/pollgame/` | the game: rules, Expectiminimax search, strategies, Web of Life download |
| `src/play_game.py` | command line (play, recommend, experiment, deviation) |
| `src/ecograph/` | population-dynamics viewer (explore mode) |
| `ui/` | browser replay of a game, UI mock-up (`ui/mockup/`) |
| `tests/` | automatic tests (`uv run pytest`) |

# Collaboration:
## Pushing changes.
To push changes, first ALWAYS RUN:
```bash
git pull --rebase
```

## Remember to always use a branch to add your work
This can be done by creating a branch on your local machine by running:
```bash
git checkout -b <branch_name>
```
or 
```bash
git switch -c <branch_name>
```

Then connect to remote :
```bash
git push -u origin <your_branch_name>
```
Or, once you have work to push, and you haven't connected to remote:
```bash
git push --set-upstream origin <your_branch_name>
```
