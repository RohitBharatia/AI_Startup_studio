"""
Interaction models.

A model answers two questions:
  1. derivative(D, r, K, A): how do densities D change over time?
  2. force_matrix(D, A):      how strong is each interaction *right now*?
     (used for edge widths and for the spring layout)

To add a new model, subclass InteractionModel and decorate it with
@register. It then appears automatically in the viewer, and any entries in
`params` get their own slider.

Notation
  D  densities (population / area), shape (n,)
  r  intrinsic growth rates          (n,)
  K  carrying capacities              (n,)
  A  interaction matrix, A[i, j] = per-capita effect of j on i  (n, n)
"""
from __future__ import annotations

import numpy as np

MODELS: dict[str, type] = {}


def register(cls):
    MODELS[cls.name] = cls
    return cls


def get_model(name: str) -> "InteractionModel":
    return MODELS[name]()


class InteractionModel:
    name = "base"
    description = ""
    # parameter name -> (default, min, max)
    params: dict[str, tuple[float, float, float]] = {}
    dynamic = True   # False = populations do not change over time

    def __init__(self):
        self.values = {k: v[0] for k, v in self.params.items()}

    @staticmethod
    def self_limitation(D, r, K):
        """Logistic growth for producers (r > 0); mortality + crowding for
        consumers (r < 0)."""
        return r - np.abs(r) * D / np.maximum(K, 1e-9)

    def derivative(self, D, r, K, A):
        raise NotImplementedError

    def force_matrix(self, D, A):
        """Default: magnitude of the per-capita effect, symmetrised."""
        return np.abs(A) + np.abs(A).T


@register
class Static(InteractionModel):
    name = "Static (no dynamics)"
    description = "Just draws the network; edge force = interaction strength."
    dynamic = False

    def derivative(self, D, r, K, A):
        return np.zeros_like(D)


@register
class Logistic(InteractionModel):
    name = "Logistic (null model)"
    description = "Each species grows on its own; interactions are ignored."

    def derivative(self, D, r, K, A):
        return D * self.self_limitation(D, r, K)


@register
class LotkaVolterra(InteractionModel):
    name = "Lotka-Volterra"
    description = "Generalised LV: dD_i/dt = D_i (r_i(1 - D_i/K_i) + sum_j A_ij D_j)"

    def derivative(self, D, r, K, A):
        return D * (self.self_limitation(D, r, K) + A @ D)

    def force_matrix(self, D, A):
        # flux between i and j: |A_ij| D_i D_j  (normalised later for drawing)
        F = np.abs(A) * np.outer(D, D)
        return F + F.T


@register
class HollingTypeII(InteractionModel):
    name = "Holling type II"
    description = ("Saturating interactions: a species' total gain levels off "
                   "as its resources/partners become abundant (handling time h).")
    params = {"handling_time": (0.5, 0.0, 5.0)}

    def _saturation(self, D, A):
        h = self.values["handling_time"]
        gains = np.clip(A, 0, None)
        return 1.0 + h * (gains @ D)          # one value per species

    def derivative(self, D, r, K, A):
        sat = self._saturation(D, A)
        gains = np.clip(A, 0, None)
        losses = np.clip(A, None, 0)
        gain_term = (gains @ D) / sat                 # my intake saturates
        loss_term = (losses / sat[None, :]) @ D       # my consumers' intake saturates
        return D * (self.self_limitation(D, r, K) + gain_term + loss_term)

    def force_matrix(self, D, A):
        sat = self._saturation(D, A)
        F = np.abs(A) * np.outer(D, D) / np.maximum.outer(sat, sat)
        return F + F.T


@register
class TypeIIIFunctional(HollingTypeII):
    name = "Holling type III"
    description = ("Sigmoid response: rare resources are hardly used (prey "
                   "refuge / switching), which stabilises predator-prey cycles.")
    params = {"handling_time": (0.5, 0.0, 5.0), "half_saturation": (5.0, 0.1, 50.0)}

    def derivative(self, D, r, K, A):
        q = D / (D + self.values["half_saturation"])      # 0..1, small when rare
        # a gain from j depends on how common j is; a loss to i depends on how common i is
        A_eff = np.clip(A, 0, None) * q[None, :] + np.clip(A, None, 0) * q[:, None]
        return super().derivative(D, r, K, A_eff)
