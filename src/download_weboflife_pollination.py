"""
Download Web of Life pollination networks and write network_summary.csv
(technical proposal, Section 4). Files go to data/weboflife/ (not tracked by git).

  # every pollination network (about 180, a few minutes the first time)
  uv run python src/download_weboflife_pollination.py

  # only some networks
  uv run python src/download_weboflife_pollination.py --names M_PL_001 M_PL_006

Then look at data/weboflife/network_summary.csv: the column in_proposal_range
marks the networks with 20-60 species. Play one with
  uv run python src/play_game.py play --wol M_PL_006 --html ui/battle.html
"""
import argparse

from pollgame.weboflife import DATA_DIR, download_all


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    p.add_argument("--names", nargs="+", help="network names, e.g. M_PL_001 (default: all)")
    p.add_argument("--refresh", action="store_true", help="download again even if cached")
    p.add_argument("--pause", type=float, default=0.5, help="seconds between requests")
    a = p.parse_args()
    summary = download_all(a.names, a.refresh, a.pause)
    out = DATA_DIR / "network_summary.csv"
    print(f"\n{len(summary)} networks summarised in {out}")
    fit = summary[summary["in_proposal_range"]]
    print(f"{len(fit)} have 20-60 species (the proposal's range). Smallest of them:\n")
    cols = ["network", "species", "plants", "pollinators", "links", "connectance",
            "specialists_pct", "components", "country"]
    print(fit[cols].head(15).to_string(index=False))


if __name__ == "__main__":
    main()
