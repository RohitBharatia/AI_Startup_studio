"""
Data-agnostic loaders.

Two common formats for species-interaction data are supported:

1. Edge list  (one row per interaction)            -> load_edge_list()
       source, target, strength, type, distance ...
   plus an optional node table (one row per species) with population,
   growth_rate, carrying_capacity, area, group ...

2. Interaction matrix (rows x columns, e.g. plants x pollinators,
   as in the Web of Life database)                  -> load_matrix()

Column names do not have to match: common synonyms are detected
automatically, and you can pass an explicit `columns` mapping, e.g.
    load_edge_list("my.csv", columns={"source": "Predator", "target": "Prey"})
Anything missing gets a default value, so the graph is always usable.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import networkx as nx

from .network import EcoNetwork

# standard name -> candidate column names found in real datasets
# strengths in the data are rescaled so the largest one equals this value
STRENGTH_TARGET = 0.002

EDGE_SYNONYMS = {
    "source":   ["source", "from", "consumer", "predator", "pollinator", "species_1",
                 "species1", "sp1", "resource_consumer"],
    "target":   ["target", "to", "resource", "prey", "plant", "species_2",
                 "species2", "sp2", "host"],
    "strength": ["strength", "weight", "value", "frequency", "interaction_strength",
                 "count", "visits", "n"],
    "type":     ["type", "interaction", "interaction_type", "kind"],
    "distance": ["distance", "dist", "spatial_distance"],
}
NODE_SYNONYMS = {
    "species":           ["species", "name", "id", "node", "taxon"],
    "population":        ["population", "abundance", "n0", "pop", "count", "biomass"],
    "growth_rate":       ["growth_rate", "r", "growth", "intrinsic_growth"],
    "carrying_capacity": ["carrying_capacity", "k", "capacity"],
    "area":              ["area", "habitat_area", "range_size"],
    "group":             ["group", "guild", "trophic_level", "category", "kingdom", "role"],
}


def _resolve(df: pd.DataFrame, synonyms: dict, explicit: dict | None):
    """Return {standard_name: column_in_df} for every column we can find."""
    explicit = explicit or {}
    lower = {c.lower().strip(): c for c in df.columns}
    found = {}
    for std, cands in synonyms.items():
        if std in explicit:
            found[std] = explicit[std]
            continue
        for c in cands:
            if c in lower:
                found[std] = lower[c]
                break
    return found


def _read(obj):
    return obj if isinstance(obj, pd.DataFrame) else pd.read_csv(obj)


def load_edge_list(edges, nodes=None, columns=None, node_columns=None,
                   default_type="generic", normalise_strength=True) -> EcoNetwork:
    """Build an EcoNetwork from an edge list (+ optional node table).

    edges / nodes: CSV path or DataFrame.
    columns / node_columns: optional explicit {standard_name: your_column}.
    default_type: interaction type when the data has no type column.
    normalise_strength: rescale strengths so the largest is STRENGTH_TARGET (keeps the
        default dynamics in a sensible range whatever the units of the data).
    """
    edf = _read(edges)
    cmap = _resolve(edf, EDGE_SYNONYMS, columns)
    if "source" not in cmap or "target" not in cmap:
        # fall back to the first two columns
        cmap["source"], cmap["target"] = edf.columns[0], edf.columns[1]
        print(f"[ecograph] using columns '{edf.columns[0]}' -> '{edf.columns[1]}' as source -> target")

    g = nx.DiGraph()
    strengths = edf[cmap["strength"]].astype(float) if "strength" in cmap else pd.Series(1.0, index=edf.index)
    if normalise_strength and strengths.abs().max() > 0:
        strengths = strengths / strengths.abs().max() * STRENGTH_TARGET

    for i, row in edf.iterrows():
        u, v = str(row[cmap["source"]]), str(row[cmap["target"]])
        attrs = {"strength": float(strengths.loc[i]),
                 "type": row[cmap["type"]] if "type" in cmap else default_type}
        if "distance" in cmap:
            attrs["distance"] = float(row[cmap["distance"]])
        # keep any extra columns as edge attributes too
        for c in edf.columns:
            if c not in cmap.values():
                attrs[c] = row[c]
        if g.has_edge(u, v):                       # duplicate rows -> add up
            g.edges[u, v]["strength"] += attrs["strength"]
        else:
            g.add_edge(u, v, **attrs)

    if nodes is not None:
        _add_node_table(g, _read(nodes), node_columns)
    else:
        _guess_node_attributes(g)
    return EcoNetwork(g)


def load_matrix(path_or_df, row_group="rows", col_group="columns",
                interaction_type="mutualism", rows_are_source=False,
                nodes=None, node_columns=None, **read_kwargs) -> EcoNetwork:
    """Build an EcoNetwork from an interaction matrix.

    The first column is taken as row labels. A non-zero cell (r, c) becomes an
    edge. With rows_are_source=False the edge goes column -> row, which for a
    plants x pollinators matrix means pollinator -> plant (pollinator = 'source').
    For a predator x prey matrix set rows_are_source=True and
    interaction_type='predation'.
    """
    if isinstance(path_or_df, pd.DataFrame):
        m = path_or_df
    else:
        m = pd.read_csv(path_or_df, index_col=0, **read_kwargs)
    m = m.apply(pd.to_numeric, errors="coerce").fillna(0.0)
    peak = m.abs().values.max() or 1.0

    g = nx.DiGraph()
    for r in m.index:
        g.add_node(str(r), group=row_group)
    for c in m.columns:
        g.add_node(str(c), group=col_group)
    for r in m.index:
        for c in m.columns:
            val = m.loc[r, c]
            if val != 0:
                u, v = (str(r), str(c)) if rows_are_source else (str(c), str(r))
                g.add_edge(u, v, strength=float(val) / peak * STRENGTH_TARGET, type=interaction_type)

    if nodes is not None:
        _add_node_table(g, _read(nodes), node_columns)
    else:
        _guess_node_attributes(g)
    return EcoNetwork(g)


def _add_node_table(g, ndf, explicit):
    cmap = _resolve(ndf, NODE_SYNONYMS, explicit)
    key = cmap.get("species", ndf.columns[0])
    for _, row in ndf.iterrows():
        s = str(row[key])
        if s not in g:
            g.add_node(s)
        for std, col in cmap.items():
            if std != "species" and pd.notna(row[col]):
                g.nodes[s][std] = row[col]
    _guess_node_attributes(g)   # fill whatever is still missing


def _guess_node_attributes(g):
    """Fill missing node attributes from the network structure, so that any
    dataset gives a working (if crude) starting point:
      - species with no resources (basal) grow on their own (r > 0)
      - consumers that only eat others have mortality (r < 0)
      - population ~ proportional to degree
    """
    from .network import ANTAGONISTIC
    for n in g.nodes:
        d = g.nodes[n]
        eats = any(g.edges[n, v]["type"] in ANTAGONISTIC for v in g.successors(n)
                   if "type" in g.edges[n, v])
        if "growth_rate" not in d:
            d["growth_rate"] = -0.1 if eats else 0.5
        if "population" not in d:
            d["population"] = 50.0 + 20.0 * g.degree(n)
        if "carrying_capacity" not in d:
            d["carrying_capacity"] = 5.0 * float(d["population"])
        d["population"] = float(d["population"])
        d["growth_rate"] = float(d["growth_rate"])
        d["carrying_capacity"] = float(d["carrying_capacity"])
