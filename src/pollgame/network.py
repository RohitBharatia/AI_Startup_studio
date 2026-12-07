"""
Binary plant-pollinator network (proposal, Section 3: "Notation").

Species are numbered 0..n-1. For speed, a set of species is stored as an
integer bitmask: bit v is 1 when species v is in the set. So
    adj[v]                    = bitmask of v's partners
    (adj[v] & alive).bit_count() = d(v, L), the number of alive partners
"""
from __future__ import annotations

import random
from dataclasses import dataclass

import networkx as nx
import pandas as pd


def bits(mask: int):
    """Yield the species indices contained in a bitmask (ascending)."""
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


@dataclass(frozen=True)
class Network:
    names: tuple[str, ...]
    groups: tuple[str, ...]          # e.g. "plant" / "pollinator"
    adj: tuple[int, ...]             # partner bitmask per species
    betweenness: tuple[float, ...]   # on the original network (tie-breaker)

    # ------------------------------------------------------------ basics
    @property
    def n(self) -> int:
        return len(self.names)

    @property
    def full_mask(self) -> int:
        return (1 << self.n) - 1

    def index(self, name: str) -> int:
        return self.names.index(name)

    def names_of(self, mask: int) -> list[str]:
        return [self.names[v] for v in bits(mask)]

    def degree(self, v: int, alive: int | None = None) -> int:
        a = self.full_mask if alive is None else alive
        return (self.adj[v] & a).bit_count()

    def edges(self):
        for u in range(self.n):
            for v in bits(self.adj[u] >> (u + 1)):
                yield u, u + 1 + v

    @property
    def n_edges(self) -> int:
        return sum(1 for _ in self.edges())

    def to_networkx(self) -> nx.Graph:
        g = nx.Graph()
        for v in range(self.n):
            g.add_node(self.names[v], group=self.groups[v])
        g.add_edges_from((self.names[u], self.names[v]) for u, v in self.edges())
        return g

    def __repr__(self) -> str:
        return f"Network(n={self.n}, interactions={self.n_edges})"

    # ------------------------------------------------------------ builders
    @classmethod
    def from_edges(cls, names, groups, edges) -> Network:
        """names/groups: one entry per species; edges: (i, j) index pairs.
        Species without any partner are dropped (they would go extinct
        in the very first cascade and only dilute the payoff)."""
        names, groups = list(names), list(groups)
        g = nx.Graph()
        g.add_nodes_from(range(len(names)))
        g.add_edges_from((int(i), int(j)) for i, j in edges if i != j)
        keep = [v for v in g.nodes if g.degree(v) > 0]
        dropped = len(names) - len(keep)
        if dropped:
            print(f"[pollgame] dropped {dropped} species without interactions")
        g = nx.convert_node_labels_to_integers(g.subgraph(keep), ordering="sorted")
        names = [names[v] for v in keep]
        groups = [groups[v] for v in keep]
        adj = [0] * len(names)
        for u, v in g.edges:
            adj[u] |= 1 << v
            adj[v] |= 1 << u
        btw = nx.betweenness_centrality(g)
        return cls(tuple(names), tuple(groups), tuple(adj),
                   tuple(btw[v] for v in range(len(names))))

    @classmethod
    def from_matrix(cls, source, row_group="plant", col_group="pollinator") -> Network:
        """Web-of-Life style matrix (CSV path or DataFrame): first column =
        row labels, any non-zero cell = an interaction."""
        m = source if isinstance(source, pd.DataFrame) else pd.read_csv(source, index_col=0)
        m = m.apply(pd.to_numeric, errors="coerce").fillna(0.0)
        r = len(m.index)
        names = [str(x) for x in m.index] + [str(x) for x in m.columns]
        groups = [row_group] * r + [col_group] * len(m.columns)
        vals = m.to_numpy()
        edges = [(i, r + j) for i in range(r) for j in range(len(m.columns)) if vals[i, j] != 0]
        return cls.from_edges(names, groups, edges)

    @classmethod
    def from_edge_list(cls, source, plant_col=None, pollinator_col=None,
                       plant_group="plant", pollinator_group="pollinator") -> Network:
        """Edge list (CSV path or DataFrame), one row per interaction. By
        default the first column holds plants and the second pollinators."""
        df = source if isinstance(source, pd.DataFrame) else pd.read_csv(source)
        pc = plant_col or df.columns[0]
        ac = pollinator_col or df.columns[1]
        df = df.dropna(subset=[pc, ac])
        pairs = list(zip(df[pc].astype(str).str.strip(), df[ac].astype(str).str.strip(),
                         strict=True))
        return cls.from_pairs(pairs, plant_group, pollinator_group)

    @classmethod
    def random_bipartite(cls, n_plants=10, n_pollinators=10, connectance=0.25,
                         seed=0) -> Network:
        """Synthetic plant-pollinator network (fallback when no real data).
        Each possible link exists with probability `connectance`; every
        species then gets at least one partner."""
        rng = random.Random(seed)
        plants = [f"P{i + 1:02d}" for i in range(n_plants)]
        polls = [f"A{i + 1:02d}" for i in range(n_pollinators)]
        edges = {(i, n_plants + j) for i in range(n_plants) for j in range(n_pollinators)
                 if rng.random() < connectance}
        for i in range(n_plants):
            if not any(e[0] == i for e in edges):
                edges.add((i, n_plants + rng.randrange(n_pollinators)))
        for j in range(n_pollinators):
            if not any(e[1] == n_plants + j for e in edges):
                edges.add((rng.randrange(n_plants), n_plants + j))
        return cls.from_edges(plants + polls,
                              ["plant"] * n_plants + ["pollinator"] * n_pollinators,
                              sorted(edges))

    @classmethod
    def from_pairs(cls, pairs, plant_group="plant", pollinator_group="pollinator") -> Network:
        """Small hand-made networks: [("Plant", "Pollinator"), ...]."""
        plants, polls = [], []
        for p, a in pairs:
            if p not in plants:
                plants.append(p)
            if a not in polls:
                polls.append(a)
        both = set(plants) & set(polls)
        if both:
            raise ValueError(f"species in both columns (the network must be bipartite): "
                             f"{', '.join(sorted(both)[:5])}")
        names = plants + polls
        idx = {s: i for i, s in enumerate(names)}
        return cls.from_edges(names, [plant_group] * len(plants) + [pollinator_group] * len(polls),
                              [(idx[p], idx[a]) for p, a in pairs])
