"""
Simulation engine: integrates a model forward in time on an EcoNetwork.

State lives in the graph itself (node attribute 'population'), so anything
you change in the graph between steps (a slider, a script) is picked up on
the next step.
"""
from __future__ import annotations

import numpy as np

from .network import EcoNetwork, DEFAULT_SETTINGS
from .models import InteractionModel, get_model

EXTINCTION = 1e-4      # density below which a species is set to 0
MAX_DENSITY = 1e7      # guard against blow-up (e.g. unchecked mutualism)


class Simulation:
    def __init__(self, network: EcoNetwork, model: InteractionModel | str = "Lotka-Volterra",
                 dt: float = 0.05, settings: dict | None = None, history_length: int = 2000):
        self.net = network
        self.model = get_model(model) if isinstance(model, str) else model
        self.dt = dt
        self.settings = dict(DEFAULT_SETTINGS, **(settings or {}))
        self.history_length = history_length
        self.reset_history()

    # ------------------------------------------------------------ control
    def reset_history(self):
        self.t = 0.0
        self.times = [0.0]
        self.history = [self.net.vector("population").copy()]

    def reset(self):
        self.net.reset()
        self.reset_history()

    def set_model(self, name_or_model):
        self.model = get_model(name_or_model) if isinstance(name_or_model, str) else name_or_model

    # ------------------------------------------------------------ dynamics
    def _rhs(self, D, r, K, A):
        return self.model.derivative(D, r, K, A)

    def step(self, n_steps: int = 1):
        """Advance n_steps with RK4 and record populations."""
        A = self.net.interaction_matrix(self.settings)
        r, K = self.net.vector("growth_rate"), self.net.vector("carrying_capacity")
        D = self.net.densities()
        if self.model.dynamic:
            h = self.dt
            for _ in range(n_steps):
                k1 = self._rhs(D, r, K, A)
                k2 = self._rhs(D + h / 2 * k1, r, K, A)
                k3 = self._rhs(D + h / 2 * k2, r, K, A)
                k4 = self._rhs(D + h * k3, r, K, A)
                D = D + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
                D = np.nan_to_num(D, nan=0.0, posinf=MAX_DENSITY)
                D = np.clip(D, 0.0, MAX_DENSITY)
                D[D < EXTINCTION] = 0.0
            self.net.set_densities(D)
        self.t += self.dt * n_steps
        self.times.append(self.t)
        self.history.append(self.net.vector("population").copy())
        if len(self.history) > self.history_length:
            self.times.pop(0)
            self.history.pop(0)

    def run(self, t_end: float, record_every: int = 1):
        while self.t < t_end:
            self.step(record_every)
        return self.results()

    # ------------------------------------------------------------ outputs
    def edge_forces(self):
        """{(u, v): force} for every edge, according to the current model,
        normalised to [0, 1]."""
        A = self.net.interaction_matrix(self.settings)
        F = self.model.force_matrix(self.net.densities(), A)
        idx = self.net.index
        forces = {(u, v): F[idx[u], idx[v]] for u, v in self.net.g.edges}
        top = max(forces.values(), default=0) or 1.0
        return {e: f / top for e, f in forces.items()}

    def results(self):
        """History as a pandas DataFrame (time x species)."""
        import pandas as pd
        return pd.DataFrame(np.array(self.history), index=self.times, columns=self.net.species)
