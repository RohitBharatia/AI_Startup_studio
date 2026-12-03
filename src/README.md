# ecograph: interactive species-interaction networks (rough draft)

This tool turns species-interaction data into a graph that you can explore and simulate. Any kind of interaction works: food webs, pollination, competition, parasitism, and so on.

```
pip install -r requirements.txt

# food web (edge list + species table)
python run.py --edges examples/foodweb_edges.csv --nodes examples/foodweb_nodes.csv

# pollination network (plants x pollinators matrix)
python run.py --matrix examples/pollination_matrix.csv --type pollination \
              --row-group plant --col-group pollinator --model "Holling type II"

# no GUI: simulate to t = 200 and save a figure
python run.py --edges examples/foodweb_edges.csv --nodes examples/foodweb_nodes.csv --headless 200
```

## What you see and what you can change

| Visual | Meaning |
|---|---|
| node size | population |
| node colour | group (trophic level, plant/pollinator, ...) |
| edge width / opacity | current interaction *force* according to the selected model |
| edge colour | green = mutualistic, red = antagonistic, grey = competition |
| distance in the layout | spring layout: strong interactions pull species together |

* **Click a node** to select a species. The right-hand sliders then change its population, growth rate, carrying capacity, habitat area (which sets density) and isolation (which multiplies its distance to every partner).
* **Left sliders** are global: interaction scale, distance scale (the length scale of the distance kernel), conversion efficiency and time step. The same panel also holds the parameters of the current model. These sliders are generated automatically.
* **Model buttons** switch the interaction model while the simulation runs.
* **Play / Step / Reset / Relayout**. Tick "Freeze layout" to stop nodes from moving.

## Structure

```
ecograph/
  data.py        loaders: edge list (+ node table) or interaction matrix; guesses column names
  network.py     EcoNetwork: graph <-> numpy, interaction types, distance kernel, interaction matrix A
  models.py      interaction models (plug-in registry)
  simulation.py  RK4 integrator, history, edge forces
  viewer.py      matplotlib interactive viewer
run.py           command line
examples/        two small demo datasets
```

### Data agnostic
* Column names are matched against common synonyms, e.g. `predator/consumer/pollinator/from` → source and `weight/frequency/visits` → strength. You can also map them explicitly: `--source Predator --target Prey`, or `columns={...}` in Python.
* Any missing species attribute is filled in from the network structure. Species that consume others get mortality (r < 0), basal species grow (r > 0), and population is proportional to degree.
* Strengths are rescaled so that the largest one is 0.002 (`STRENGTH_TARGET`). Data in any units therefore lands in a workable range.

### The maths
Each species has a density D = N / area. The interaction matrix is built as

    A[i, j] = sign(type) · strength · interaction_scale · exp(-distance / distance_scale)

Consumer gains are multiplied by the conversion efficiency.

| Model | dD_i/dt |
|---|---|
| Static | 0 (visualisation only) |
| Logistic (null) | D_i · r_i(1 − D_i/K_i), interactions ignored |
| Lotka-Volterra | D_i · (self-limitation + Σ_j A_ij D_j) |
| Holling type II | gains saturate: Σ A⁺D / (1 + h Σ A⁺D) |
| Holling type III | sigmoid: rare resources are barely used |

### Adding a model
```python
from ecograph import InteractionModel, register

@register
class MyModel(InteractionModel):
    name = "My model"
    description = "..."
    params = {"alpha": (1.0, 0.0, 5.0)}         # default, min, max -> slider appears

    def derivative(self, D, r, K, A):
        return D * (r + self.values["alpha"] * A @ D)

    def force_matrix(self, D, A):                # optional: what edges/layout show
        return abs(A) * D[:, None] * D[None, :]
```

### Using it from a script or notebook
```python
from ecograph import load_edge_list, Simulation
net = load_edge_list("examples/foodweb_edges.csv", "examples/foodweb_nodes.csv")
sim = Simulation(net, "Holling type III", settings={"interaction_scale": 1.5})
df = sim.run(300)                                    # DataFrame: time x species
net.g.nodes["Wolf"]["population"] = 0                # remove a species, then keep going
sim.run(600)
```

## Things to try (good for the presentation)
* Pollination network under **Lotka-Volterra**: populations run away, the classic "orgy of mutual benefaction". Switch to **Holling type II** and they settle, which shows why saturating responses matter.
* Food web at an interaction scale of about 1.5: under LV or type II some species go extinct, but under **type III** they survive because rare prey get a refuge.
* Raise the **isolation** of a top predator (Wolf) and watch its prey grow (a trophic cascade).

## Known limitations and next steps
* Parameters are rough guesses. Real r, K and strengths need to come from the literature or be fitted.
* There is no explicit space. "Distance" is an edge attribute plus a per-species multiplier. A next step would be node coordinates, with distance computed from x/y.
* The matplotlib GUI redraws everything each frame, which is fine up to roughly 100 species. For bigger networks or a web app, the same core could drive Dash + dash-cytoscape or a Streamlit front end, because `viewer.py` is the only file that would change.
* Possible extensions: stochastic noise, immigration, functional responses that differ per edge, and loading straight from Web of Life / GloBI.
