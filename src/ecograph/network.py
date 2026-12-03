"""
Core graph representation of an ecological interaction network.

The graph is a networkx.DiGraph where:
  * nodes  = species, with attributes
        population         current population size (N)
        growth_rate        intrinsic growth rate r (negative = mortality, e.g. predators)
        carrying_capacity  K, self-limitation (density units)
        area               habitat area -> density D = N / area
        isolation          multiplier on all distances to this species (1 = normal)
        group              free label (trophic level, guild, plant/pollinator ...)
  * edges  = interactions, directed "source acts on target", with attributes
        strength           base interaction strength (>= 0, or signed for 'generic')
        type               one of INTERACTION_TYPES
        distance           spatial / ecological distance between the two species

Nothing in here depends on a particular dataset: everything is read from the
graph attributes, and missing attributes are filled with defaults.
"""
from __future__ import annotations

import copy
import numpy as np
import networkx as nx

# (effect on SOURCE, effect on TARGET) for an edge source -> target.
# Convention: for antagonistic types the source is the consumer
# (predator -> prey, herbivore -> plant, parasite -> host).
# Gains of consumers are later multiplied by a conversion efficiency.
INTERACTION_TYPES = {
    "predation":    (+1, -1),
    "herbivory":    (+1, -1),
    "parasitism":   (+1, -1),
    "mutualism":    (+1, +1),
    "pollination":  (+1, +1),
    "competition":  (-1, -1),
    "commensalism": (+1,  0),
    "amensalism":   ( 0, -1),
    "generic":      ( 0, +1),   # signed strength acts on target only
}
ANTAGONISTIC = {"predation", "herbivory", "parasitism"}

NODE_DEFAULTS = dict(population=100.0, growth_rate=0.1, carrying_capacity=1000.0,
                     area=1.0, isolation=1.0, group="species")
EDGE_DEFAULTS = dict(strength=0.01, type="generic", distance=1.0)

# Global settings that act on the whole network (adjustable in the viewer)
DEFAULT_SETTINGS = dict(
    interaction_scale=1.0,   # multiplies every interaction strength
    distance_scale=2.0,      # length scale of the distance kernel exp(-d / scale)
    efficiency=0.3,          # conversion efficiency for consumer gains
)


class EcoNetwork:
    """Thin wrapper around a DiGraph with helpers to go between the
    graph attributes and the numpy vectors used by the models."""

    def __init__(self, graph: nx.DiGraph):
        self.g = graph
        self._fill_defaults()
        self._initial = copy.deepcopy(self.g)

    # ------------------------------------------------------------ setup
    def _fill_defaults(self):
        for n, d in self.g.nodes(data=True):
            for k, v in NODE_DEFAULTS.items():
                if d.get(k) is None or (isinstance(v, float) and _isnan(d.get(k))):
                    d[k] = v
        for u, v, d in self.g.edges(data=True):
            for k, val in EDGE_DEFAULTS.items():
                if d.get(k) is None or (isinstance(val, float) and _isnan(d.get(k))):
                    d[k] = val
            d["type"] = str(d["type"]).strip().lower()
            if d["type"] not in INTERACTION_TYPES:
                print(f"[ecograph] unknown interaction type '{d['type']}' on {u}->{v}; using 'generic'")
                d["type"] = "generic"

    def reset(self):
        self.g = copy.deepcopy(self._initial)

    # ------------------------------------------------------------ access
    @property
    def species(self):
        return list(self.g.nodes)

    @property
    def index(self):
        return {s: i for i, s in enumerate(self.species)}

    def vector(self, attr):
        return np.array([float(self.g.nodes[s][attr]) for s in self.species])

    def set_vector(self, attr, values):
        for s, v in zip(self.species, values):
            self.g.nodes[s][attr] = float(v)

    def densities(self):
        return self.vector("population") / self.vector("area")

    def set_densities(self, D):
        self.set_vector("population", D * self.vector("area"))

    # ------------------------------------------------------------ interactions
    def effective_strength(self, u, v, settings):
        """Base strength x global scale x distance kernel."""
        e = self.g.edges[u, v]
        d = e["distance"] * self.g.nodes[u]["isolation"] * self.g.nodes[v]["isolation"]
        kernel = np.exp(-d / max(settings["distance_scale"], 1e-9))
        return e["strength"] * settings["interaction_scale"] * kernel

    def interaction_matrix(self, settings):
        """A[i, j] = per-capita effect of species j on species i (density units)."""
        idx = self.index
        n = len(idx)
        A = np.zeros((n, n))
        for u, v, e in self.g.edges(data=True):
            i_u, i_v = idx[u], idx[v]
            a = self.effective_strength(u, v, settings)
            on_src, on_tgt = INTERACTION_TYPES[e["type"]]
            if e["type"] in ANTAGONISTIC:
                on_src = on_src * settings["efficiency"]
            A[i_u, i_v] += on_src * abs(a)
            if e["type"] == "generic":
                A[i_v, i_u] += a          # keep the sign given in the data
            else:
                A[i_v, i_u] += on_tgt * abs(a)
        return A

    def edge_sign(self, u, v):
        t = self.g.edges[u, v]["type"]
        if t in ("mutualism", "pollination", "commensalism"):
            return +1
        if t == "generic":
            return int(np.sign(self.g.edges[u, v]["strength"])) or 1
        return -1


def _isnan(x):
    try:
        return np.isnan(x)
    except TypeError:
        return False
