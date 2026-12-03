"""
Command-line entry point.

Examples
  python run.py --edges examples/foodweb_edges.csv --nodes examples/foodweb_nodes.csv
  python run.py --matrix examples/pollination_matrix.csv --type pollination \
                --row-group plant --col-group pollinator
  python run.py --edges my_data.csv --source Predator --target Prey --type predation
  python run.py --edges examples/foodweb_edges.csv --headless 50 --out result.png
"""
import argparse

from ecograph import load_edge_list, load_matrix, Simulation, MODELS


def parse_args():
    p = argparse.ArgumentParser(description="Interactive species-interaction network simulator")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--edges", help="CSV edge list (one row per interaction)")
    src.add_argument("--matrix", help="CSV interaction matrix (first column = row labels)")
    p.add_argument("--nodes", help="optional CSV with one row per species")
    p.add_argument("--type", default=None,
                   help="interaction type if the data has none (e.g. predation, pollination)")
    p.add_argument("--source", help="name of the source/consumer column in the edge list")
    p.add_argument("--target", help="name of the target/resource column in the edge list")
    p.add_argument("--strength", help="name of the strength column in the edge list")
    p.add_argument("--row-group", default="rows", help="group label for matrix rows")
    p.add_argument("--col-group", default="columns", help="group label for matrix columns")
    p.add_argument("--rows-source", action="store_true",
                   help="matrix rows act on columns (e.g. predator x prey matrix)")
    p.add_argument("--model", default="Lotka-Volterra", choices=list(MODELS))
    p.add_argument("--headless", type=float, metavar="T",
                   help="no GUI: simulate until time T and save a figure")
    p.add_argument("--out", default="ecograph_result.png", help="figure path for --headless")
    return p.parse_args()


def main():
    a = parse_args()
    if a.edges:
        cols = {k: v for k, v in [("source", a.source), ("target", a.target),
                                  ("strength", a.strength)] if v}
        net = load_edge_list(a.edges, nodes=a.nodes, columns=cols,
                             default_type=a.type or "generic")
    else:
        net = load_matrix(a.matrix, row_group=a.row_group, col_group=a.col_group,
                          interaction_type=a.type or "mutualism",
                          rows_are_source=a.rows_source, nodes=a.nodes)

    print(f"Loaded {net.g.number_of_nodes()} species and {net.g.number_of_edges()} interactions")
    sim = Simulation(net, model=a.model)

    if a.headless is not None:
        import matplotlib
        matplotlib.use("Agg")
        from ecograph.viewer import NetworkViewer
        sim.run(a.headless, record_every=5)
        viewer = NetworkViewer(sim)
        viewer._relayout(iterations=100)
        viewer.redraw()
        viewer.fig.savefig(a.out, dpi=110)
        print(sim.results().tail(1).T.round(1).to_string(header=False))
        print(f"Saved {a.out}")
    else:
        from ecograph.viewer import NetworkViewer
        NetworkViewer(sim).show()


if __name__ == "__main__":
    main()
