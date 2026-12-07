"""
Web of Life data (proposal, Section 4): download pollination networks and
build network_summary.csv to choose the final networks.

API (free, no account), base https://www.web-of-life.es/
  get_network_info.php                      all networks + metadata (CSV)
  get_networks.php?network_name=M_PL_001    the links of one network (JSON)
  get_species_info.php?network_name=...     species, role (Plant / Pollinator) (CSV)

Files are cached in data/weboflife/ (not tracked by git), one edge list per
network with the columns plant, pollinator, strength, so any network can be
played with   play_game.py play --edges data/weboflife/M_PL_001.csv
or simply     play_game.py play --wol M_PL_001

Licence: no licence statement was found on the site (proposal, Section 4).
Cite the original study of every network you use; the `reference` column of
network_summary.csv holds it.
"""
from __future__ import annotations

import io
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import networkx as nx
import pandas as pd

from .network import Network

BASE = "https://www.web-of-life.es/"
USER_AGENT = "pollgame/0.1 (university course project)"
DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "weboflife"
POLLINATION = "Pollination"


def _get(endpoint: str, params: dict | None = None, timeout: int = 90) -> bytes:
    url = BASE + endpoint + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ---------------------------------------------------------------- parsing (offline, tested)
def parse_network_info(raw: bytes | str) -> pd.DataFrame:
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    return pd.read_csv(io.StringIO(text))


def parse_links(raw: bytes | str, roles: dict[str, str] | None = None) -> pd.DataFrame:
    """JSON links -> DataFrame(plant, pollinator, strength). `roles` maps a
    species name to its role; links are turned round when species1 is the
    pollinator. Without roles, species1 is taken as the plant (the API's order)."""
    rows = json.loads(raw)
    out = []
    for r in rows:
        a, b = str(r["species1"]).strip(), str(r["species2"]).strip()
        if roles and roles.get(a, "").lower() == "pollinator" and roles.get(b, "").lower() != "pollinator":
            a, b = b, a
        try:
            w = float(r.get("connection_strength") or 1)
        except ValueError:
            w = 1.0
        out.append((a, b, w))
    df = pd.DataFrame(out, columns=["plant", "pollinator", "strength"])
    return df.groupby(["plant", "pollinator"], as_index=False)["strength"].sum()


def parse_roles(raw: bytes | str) -> dict[str, str]:
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    df = pd.read_csv(io.StringIO(text))
    if "species" not in df.columns or "role" not in df.columns:
        return {}
    return {str(s).strip(): str(r) for s, r in zip(df["species"], df["role"], strict=True)}


def summarize_network(name: str, links: pd.DataFrame, meta: dict | None = None) -> dict:
    """One row of network_summary.csv."""
    meta = meta or {}
    net = Network.from_edge_list(links)
    g = net.to_networkx()
    plants = net.groups.count("plant")
    polls = net.groups.count("pollinator")
    degs = [net.degree(v) for v in range(net.n)]
    return {
        "network": name,
        "species": net.n,
        "plants": plants,
        "pollinators": polls,
        "links": net.n_edges,
        "connectance": round(net.n_edges / (plants * polls), 3) if plants and polls else None,
        "max_degree": max(degs),
        "specialists_pct": round(100 * sum(d == 1 for d in degs) / net.n, 1),
        "components": nx.number_connected_components(g),
        "in_proposal_range": 20 <= net.n <= 60,
        "weighted": meta.get("is_weighted"),
        "country": meta.get("country"),
        "location": meta.get("location"),
        "reference": meta.get("reference"),
    }


# ---------------------------------------------------------------- downloading
def network_list(refresh: bool = False, data_dir: Path = DATA_DIR) -> pd.DataFrame:
    """Metadata of every pollination network (cached)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / "network_info.csv"
    if refresh or not path.exists():
        path.write_bytes(_get("get_network_info.php"))
    info = parse_network_info(path.read_bytes())
    return info[info["network_type"] == POLLINATION].reset_index(drop=True)


def download_network(name: str, refresh: bool = False, data_dir: Path = DATA_DIR) -> Path:
    """Download one network as data/weboflife/<name>.csv (cached)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"{name}.csv"
    if path.exists() and not refresh:
        return path
    try:
        roles = parse_roles(_get("get_species_info.php", {"network_name": name}))
    except (OSError, ValueError):          # roles only fix the orientation; links still work
        roles = {}
    links = parse_links(_get("get_networks.php", {"network_name": name}), roles)
    if links.empty:
        raise ValueError(f"Web of Life returned no links for '{name}'")
    links.to_csv(path, index=False)
    return path


def download_all(names=None, refresh: bool = False, pause: float = 0.5,
                 data_dir: Path = DATA_DIR, progress=True) -> pd.DataFrame:
    """Download the pollination networks and write network_summary.csv."""
    info = network_list(refresh, data_dir)
    meta = {r["network_name"]: r for r in info.to_dict("records")}
    names = list(names) if names else list(meta)
    rows = []
    for k, name in enumerate(names, 1):
        cached = (data_dir / f"{name}.csv").exists() and not refresh
        try:
            path = download_network(name, refresh, data_dir)
            rows.append(summarize_network(name, pd.read_csv(path), meta.get(name)))
            status = "cached" if cached else "ok"
        except (OSError, ValueError, KeyError) as e:   # one bad network must not stop the rest
            status = f"FAILED ({e})"
        if progress:
            print(f"[{k}/{len(names)}] {name}: {status}", flush=True)
        if not cached:
            time.sleep(pause)              # be polite to the server
    summary = pd.DataFrame(rows).sort_values(["in_proposal_range", "species"],
                                             ascending=[False, True])
    summary.to_csv(data_dir / "network_summary.csv", index=False)
    return summary


def load(name: str, data_dir: Path = DATA_DIR) -> Network:
    """Network by Web of Life name, downloading it the first time."""
    return Network.from_edge_list(download_network(name, data_dir=data_dir))
