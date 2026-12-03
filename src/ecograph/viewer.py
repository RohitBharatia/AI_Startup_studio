"""
Interactive viewer (matplotlib widgets - no web server needed).

  * node size        ~ population
  * node colour      = group (trophic level, plant/pollinator ...)
  * edge width       ~ current interaction force, according to the model
  * edge colour      green = mutualistic, red = antagonistic, grey = competition
  * layout           spring layout where stronger interactions pull species closer

Controls
  click a node                     select a species
  left sliders                     global settings + model parameters
  right sliders                    selected species: population, growth, area, isolation, K
  model buttons                    switch interaction model on the fly
  Play / Step / Reset / Relayout   run the simulation
"""
from __future__ import annotations

import numpy as np
import networkx as nx
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, Button, RadioButtons, CheckButtons

from .models import MODELS
from .simulation import Simulation

EDGE_COLOURS = {+1: "#2a9d5c", -1: "#d1495b", 0: "#8a8a8a"}


class NetworkViewer:
    def __init__(self, sim: Simulation, max_node_size=2500, steps_per_frame=5):
        self.sim = sim
        self.max_node_size = max_node_size
        self.steps_per_frame = steps_per_frame
        self.selected = sim.net.species[0] if sim.net.species else None
        self.playing = False
        self.freeze_layout = False
        self._syncing = False
        self._pop_ref = max(sim.net.vector("population").max(), 1.0)

        groups = sorted({str(d["group"]) for _, d in sim.net.g.nodes(data=True)})
        cmap = plt.get_cmap("tab10")
        self.group_colour = {g: cmap(i % 10) for i, g in enumerate(groups)}

        self.pos = nx.spring_layout(sim.net.g.to_undirected(), seed=1)
        self._build_figure()
        self._relayout(iterations=100)
        self.redraw()

    # ================================================================ figure
    def _build_figure(self):
        self.fig = plt.figure(figsize=(15, 9))
        self.fig.canvas.manager.set_window_title("ecograph - species interaction networks")
        self.ax_graph = self.fig.add_axes([0.01, 0.30, 0.58, 0.68])
        self.ax_ts = self.fig.add_axes([0.65, 0.63, 0.33, 0.32])
        self.ax_info = self.fig.add_axes([0.83, 0.36, 0.16, 0.22]); self.ax_info.axis("off")

        # model selector
        ax_models = self.fig.add_axes([0.64, 0.36, 0.18, 0.22])
        ax_models.set_title("Interaction model", fontsize=9, loc="left")
        names = list(MODELS)
        self.radio = RadioButtons(ax_models, names, active=names.index(self.sim.model.name))
        for lbl in self.radio.labels:
            lbl.set_fontsize(8)
        self.radio.on_clicked(self._on_model)

        # buttons
        self.buttons = {}
        for i, (name, cb) in enumerate([("Play", self._on_play), ("Step", self._on_step),
                                        ("Reset", self._on_reset), ("Relayout", self._on_relayout)]):
            ax = self.fig.add_axes([0.64 + i * 0.07, 0.29, 0.065, 0.045])
            b = Button(ax, name)
            b.on_clicked(cb)
            self.buttons[name] = b
        ax_chk = self.fig.add_axes([0.92, 0.29, 0.07, 0.045])
        self.chk = CheckButtons(ax_chk, ["Freeze\nlayout"], [False])
        for lbl in self.chk.labels:
            lbl.set_fontsize(7)
        self.chk.on_clicked(lambda _: self._toggle_freeze())

        # global sliders
        s = self.sim.settings
        self.global_sliders = {
            "interaction_scale": self._slider([0.12, 0.22, 0.38, 0.025], "interaction scale", 0, 5, s["interaction_scale"]),
            "distance_scale":    self._slider([0.12, 0.185, 0.38, 0.025], "distance scale", 0.1, 10, s["distance_scale"]),
            "efficiency":        self._slider([0.12, 0.15, 0.38, 0.025], "conversion eff.", 0, 1, s["efficiency"]),
            "dt":                self._slider([0.12, 0.115, 0.38, 0.025], "time step dt", 0.005, 0.5, self.sim.dt),
        }
        for key, sl in self.global_sliders.items():
            sl.on_changed(lambda val, key=key: self._on_global(key, val))
        self.model_sliders = {}
        self._build_model_sliders()

        # species sliders
        self.ax_sel_title = self.fig.text(0.66, 0.245, "", fontsize=10, weight="bold")
        self.node_sliders = {
            "population":        self._slider([0.72, 0.21, 0.24, 0.022], "population", 0, 1, 1),
            "growth_rate":       self._slider([0.72, 0.175, 0.24, 0.022], "growth rate r", -2, 2, 0),
            "carrying_capacity": self._slider([0.72, 0.14, 0.24, 0.022], "carrying cap. K", 1, 1, 1),
            "area":              self._slider([0.72, 0.105, 0.24, 0.022], "habitat area", 0.1, 10, 1),
            "isolation":         self._slider([0.72, 0.07, 0.24, 0.022], "isolation (dist x)", 0.1, 10, 1),
        }
        for key, sl in self.node_sliders.items():
            sl.on_changed(lambda val, key=key: self._on_node(key, val))
        self._sync_node_sliders()

        self.fig.canvas.mpl_connect("button_press_event", self._on_click)
        self.timer = self.fig.canvas.new_timer(interval=60)
        self.timer.add_callback(self._tick)

    def _slider(self, rect, label, vmin, vmax, val):
        ax = self.fig.add_axes(rect)
        sl = Slider(ax, label, vmin, max(vmax, vmin + 1e-9), valinit=val)
        sl.label.set_fontsize(8)
        sl.valtext.set_fontsize(8)
        return sl

    def _build_model_sliders(self):
        for sl in self.model_sliders.values():
            sl.ax.remove()
        self.model_sliders = {}
        for i, (name, (default, lo, hi)) in enumerate(self.sim.model.params.items()):
            y = 0.075 - i * 0.035
            sl = self._slider([0.12, y, 0.38, 0.025], name.replace("_", " "), lo, hi,
                              self.sim.model.values[name])
            sl.on_changed(lambda val, name=name: self._on_model_param(name, val))
            self.model_sliders[name] = sl

    # ================================================================ drawing
    def _relayout(self, iterations=5):
        if self.freeze_layout and iterations < 50:
            return
        forces = self.sim.edge_forces()
        H = nx.Graph()
        H.add_nodes_from(self.sim.net.g.nodes)
        for (u, v), f in forces.items():
            w = 0.05 + f
            if H.has_edge(u, v):
                H.edges[u, v]["weight"] += w
            else:
                H.add_edge(u, v, weight=w)
        k = 1.5 / np.sqrt(max(len(H), 1))
        self.pos = nx.spring_layout(H, pos=self.pos, weight="weight", k=k,
                                    iterations=iterations, seed=1)

    def redraw(self):
        g, net = self.sim.net.g, self.sim.net
        ax = self.ax_graph
        ax.clear()
        ax.set_axis_off()

        pops = net.vector("population")
        sizes = 30 + self.max_node_size * np.sqrt(pops / self._pop_ref)
        sizes = np.minimum(sizes, self.max_node_size * 2)
        colours = [self.group_colour[str(g.nodes[s]["group"])] for s in net.species]
        edgecols = ["black" if s == self.selected else "white" for s in net.species]
        widths = [3 if s == self.selected else 1 for s in net.species]

        forces = self.sim.edge_forces()
        edges = list(g.edges)
        e_width = [0.3 + 6 * forces[e] for e in edges]
        e_col = []
        for (u, v) in edges:
            t = g.edges[u, v]["type"]
            sign = 0 if t == "competition" else net.edge_sign(u, v)
            rgba = list(plt.matplotlib.colors.to_rgba(EDGE_COLOURS[sign]))
            rgba[3] = 0.25 + 0.75 * forces[(u, v)]
            e_col.append(tuple(rgba))

        nx.draw_networkx_edges(g, self.pos, ax=ax, edgelist=edges, width=e_width,
                               edge_color=e_col, arrows=True, arrowsize=10,
                               connectionstyle="arc3,rad=0.08", node_size=sizes)
        nodes = nx.draw_networkx_nodes(g, self.pos, ax=ax, node_size=sizes, node_color=colours,
                                       edgecolors=edgecols, linewidths=widths)
        extinct = [s for s, p in zip(net.species, pops) if p <= 0]
        if extinct:
            nx.draw_networkx_nodes(g, self.pos, ax=ax, nodelist=extinct, node_size=60,
                                   node_color="none", edgecolors="grey", node_shape="X")
        nx.draw_networkx_labels(g, self.pos, ax=ax, font_size=8)

        # legend for groups
        for grp, c in self.group_colour.items():
            ax.scatter([], [], color=c, label=grp, s=60)
        ax.legend(loc="lower left", fontsize=8, frameon=False, title="group", title_fontsize=8)
        ax.set_title(f"{self.sim.model.name}   |   t = {self.sim.t:.2f}", fontsize=11)

        self._draw_timeseries()
        self._draw_info()
        self.fig.canvas.draw_idle()

    def _draw_timeseries(self):
        ax = self.ax_ts
        ax.clear()
        H = np.array(self.sim.history)
        t = np.array(self.sim.times)
        net = self.sim.net
        for i, s in enumerate(net.species):
            c = self.group_colour[str(net.g.nodes[s]["group"])]
            if s == self.selected:
                ax.plot(t, H[:, i], color=c, lw=2.5, label=s, zorder=3)
            else:
                ax.plot(t, H[:, i], color=c, lw=0.9, alpha=0.6,
                        label=s if len(net.species) <= 10 else None)
        ax.set_xlabel("time", fontsize=8)
        ax.set_ylabel("population", fontsize=8)
        ax.tick_params(labelsize=7)
        if len(net.species) <= 10:
            ax.legend(fontsize=6, ncol=2, frameon=False)
        ax.set_title("Population trajectories (selected = bold)", fontsize=9)

    def _draw_info(self):
        ax = self.ax_info
        ax.clear(); ax.axis("off")
        lines = [self.sim.model.description, ""]
        if self.selected is not None:
            g = self.sim.net.g
            d = g.nodes[self.selected]
            lines += [f"{self.selected}  ({d['group']})",
                      f"N = {d['population']:.1f}, density = {d['population'] / d['area']:.2f}",
                      f"interacts with {g.degree(self.selected)} species"]
        ax.text(0, 1, "\n".join(lines), va="top", fontsize=7.5, wrap=True)

    # ================================================================ callbacks
    def _sync_node_sliders(self):
        if self.selected is None:
            return
        d = self.sim.net.g.nodes[self.selected]
        self._syncing = True
        ranges = {"population": (0, max(5 * self._pop_ref, 2 * d["population"], 1)),
                  "carrying_capacity": (1, max(5 * d["carrying_capacity"], 10))}
        for key, sl in self.node_sliders.items():
            if key in ranges:
                sl.valmin, sl.valmax = ranges[key]
                sl.ax.set_xlim(*ranges[key])
            sl.set_val(float(np.clip(d[key], sl.valmin, sl.valmax)))
        self._syncing = False
        self.ax_sel_title.set_text(f"Selected: {self.selected}")

    def _on_click(self, event):
        if event.inaxes is not self.ax_graph or event.xdata is None:
            return
        click = np.array([event.xdata, event.ydata])
        name, dist = min(((s, np.linalg.norm(p - click)) for s, p in self.pos.items()),
                         key=lambda x: x[1])
        if dist < 0.15:
            self.selected = name
            self._sync_node_sliders()
            self.redraw()

    def _on_node(self, key, val):
        if self._syncing or self.selected is None:
            return
        self.sim.net.g.nodes[self.selected][key] = float(val)
        if key == "population":   # a manual change starts a new 'experiment' branch
            self.sim.history[-1] = self.sim.net.vector("population").copy()
        self._relayout()
        self.redraw()

    def _on_global(self, key, val):
        if key == "dt":
            self.sim.dt = val
        else:
            self.sim.settings[key] = val
        self._relayout()
        self.redraw()

    def _on_model_param(self, name, val):
        self.sim.model.values[name] = val
        self._relayout()
        self.redraw()

    def _on_model(self, label):
        self.sim.set_model(label)
        self._build_model_sliders()
        self._relayout(iterations=30)
        self.redraw()

    def _on_play(self, _):
        self.playing = not self.playing
        self.buttons["Play"].label.set_text("Pause" if self.playing else "Play")
        (self.timer.start if self.playing else self.timer.stop)()
        self.fig.canvas.draw_idle()

    def _on_step(self, _):
        self.sim.step(self.steps_per_frame)
        self._relayout()
        self.redraw()

    def _on_reset(self, _):
        self.sim.reset()
        self._sync_node_sliders()
        self._relayout(iterations=100)
        self.redraw()

    def _on_relayout(self, _):
        self.pos = nx.spring_layout(self.sim.net.g.to_undirected(), seed=np.random.randint(1e6))
        self._relayout(iterations=100)
        self.redraw()

    def _toggle_freeze(self):
        self.freeze_layout = not self.freeze_layout

    def _tick(self):
        self.sim.step(self.steps_per_frame)
        self._relayout()
        self.redraw()

    def show(self):
        plt.show()
