#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe N2 — Simulateur génératif de 4 profils contrastés sur le graphe
exact des 86 états de la Base 86 (géométrie pure L1, Z ∈ {0..5}).

Compare de manière reproductible (seed = 42, N = 200 trajectoires × T = 100 pas
par profil) :
  - Profil A : Normothymie de référence
  - Profil B : Profil dépressif simulé (accumulation allostatique lente vers Q3 Z=5)
  - Profil C : Profil anxieux / post-traumatique simulé (voie d'effraction Z=5 -> Z=3-4)
  - Profil D : Biais attentionnel / verrouillage d'un gradient (persistance axiale)

Génère :
  - `reports/simulation_normothymie_4profils.json`
  - `reports/simulation_normothymie_4profils.md`
  - `reports/figures/simulation_normothymie_4profils.png` (300 DPI)

Politique FAIR4RS : lit les 86 ancres canoniques directement depuis
`Cartograffect/TaxonomyVoieB246.lean` (`CANON86`, 0 corpus tiers, 0 `.xlsx`).
En l'absence de la source fournie, affiche `[SKIP]` propre (code 0, ou 1 si `--require-inputs`).
Ne modifie jamais les fichiers formels ni les données sources.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import sys
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import numpy as np
from scipy import stats

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.normothymie_metrics import (  # noqa: E402
    BASE86_VALID_COORDS,
    DEFAULT_CANON86_SOURCE,
    DEFAULT_BASE86_XLSX,
    HEURISTIC_DISCLAIMER,
    compute_normothymie_indicators,
    load_base86_anchors,
    project_continuous_to_base86,
    validate_base86_point,
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.name


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp_path, path)

DEFAULT_OUT_JSON = REPO_ROOT / "reports" / "simulation_normothymie_4profils.json"
DEFAULT_OUT_MD = REPO_ROOT / "reports" / "simulation_normothymie_4profils.md"
DEFAULT_OUT_FIG = REPO_ROOT / "reports" / "figures" / "simulation_normothymie_4profils.png"

SEED = 42
N_TRAJECTORIES = 200
N_STEPS = 100
N_COHORT_BOOT = 2000

Coord3 = tuple[int, int, int]


@dataclass(frozen=True)
class ProfileParams:
    code: str
    label: str
    short_label: str
    description: str
    color: str
    x_bias: float
    y_bias: float
    p_wake_up: float
    p_surprise_to_z2: float
    p_center_deploy: float
    p_axial_from_center: float
    p_axial_neg_to_diag: float
    p_axial_pos_to_center: float
    p_axial_stay: float
    p_diag_to_axial: float
    p_perimeter_step: float
    p_q2_q4_switch: float
    p_contract_by_z: tuple[float, float, float, float]  # Z=2, 3, 4, 5
    p_ascend_by_z: tuple[float, float, float, float]    # Z=2, 3, 4, 5 (0 at Z=5)
    p_stay_by_z: tuple[float, float, float, float]      # Z=2, 3, 4, 5
    p_center_descend: float
    p_effraction: float
    effraction_decay: float
    q3_z5_attractor_weight: float
    locked_axis_mode: str  # "NONE" | "ALTERNATE_XY" | "Y_ZERO"


PROFILES: tuple[ProfileParams, ...] = (
    ProfileParams(
        code="A_normothymie",
        label="Profil A — Normothymie de référence",
        short_label="Profil A (Normothymie)",
        description=(
            "Précision équilibrée entre prédictions descendantes et erreurs montantes, "
            "révisabilité souple (X+ accessible), bascules Q2↔Q4 et dissipation "
            "allostatique fonctionnelle vers le Point de Veille (0, 0, 0)."
        ),
        color="#1B9E77",
        x_bias=0.0,
        y_bias=0.0,
        p_wake_up=0.50,
        p_surprise_to_z2=0.92,
        p_center_deploy=0.92,
        p_axial_from_center=0.30,
        p_axial_neg_to_diag=0.86,
        p_axial_pos_to_center=0.52,
        p_axial_stay=0.06,
        p_diag_to_axial=0.10,
        p_perimeter_step=0.72,
        p_q2_q4_switch=0.22,
        p_contract_by_z=(0.10, 0.08, 0.06, 0.15),
        p_ascend_by_z=(0.45, 0.34, 0.24, 0.0),
        p_stay_by_z=(0.45, 0.58, 0.70, 0.85),
        p_center_descend=0.88,
        p_effraction=0.0,
        effraction_decay=0.0,
        q3_z5_attractor_weight=0.0,
        locked_axis_mode="NONE",
    ),
    ProfileParams(
        code="B_depressif_simule",
        label="Profil B — Profil dépressif simulé (accumulation allostatique)",
        short_label="Profil B (Accumul. Q3)",
        description=(
            "Hyper-précision rigide d'a priori négatifs (X− peu révisable), faible "
            "contrôlabilité perçue (Y−), enfoncement graduel vers Q3 en Z=5 "
            "(Désintérêt, Fermeture, Pessimisme, Désespoir) et forte inertie."
        ),
        color="#7570B3",
        x_bias=-2.6,
        y_bias=-2.8,
        p_wake_up=0.65,
        p_surprise_to_z2=0.92,
        p_center_deploy=0.88,
        p_axial_from_center=0.22,
        p_axial_neg_to_diag=0.88,
        p_axial_pos_to_center=0.30,
        p_axial_stay=0.18,
        p_diag_to_axial=0.08,
        p_perimeter_step=0.52,
        p_q2_q4_switch=0.02,
        p_contract_by_z=(0.08, 0.05, 0.03, 0.015),
        p_ascend_by_z=(0.56, 0.58, 0.55, 0.0),
        p_stay_by_z=(0.36, 0.37, 0.42, 0.985),
        p_center_descend=0.28,
        p_effraction=0.0,
        effraction_decay=0.0,
        q3_z5_attractor_weight=4.5,
        locked_axis_mode="NONE",
    ),
    ProfileParams(
        code="C_anxieux_effraction",
        label="Profil C — Profil anxieux / post-traumatique simulé (effraction)",
        short_label="Profil C (Effraction)",
        description=(
            "Événements aigus percutant directement Z=5 (Vulnérabilité, Insécurité, "
            "Méfiance, Impuissance), reconfigurant la précision en Z=3–4 (Panique, "
            "Effroi, Anxiété, Défiance), haute activation Q2 et faible retour à Z=0."
        ),
        color="#D95F02",
        x_bias=-2.2,
        y_bias=+1.6,
        p_wake_up=0.55,
        p_surprise_to_z2=0.90,
        p_center_deploy=0.86,
        p_axial_from_center=0.26,
        p_axial_neg_to_diag=0.82,
        p_axial_pos_to_center=0.35,
        p_axial_stay=0.15,
        p_diag_to_axial=0.14,
        p_perimeter_step=0.60,
        p_q2_q4_switch=0.04,
        p_contract_by_z=(0.12, 0.06, 0.05, 0.04),
        p_ascend_by_z=(0.45, 0.36, 0.30, 0.0),
        p_stay_by_z=(0.43, 0.58, 0.65, 0.96),
        p_center_descend=0.26,
        p_effraction=0.10,
        effraction_decay=0.92,
        q3_z5_attractor_weight=0.0,
        locked_axis_mode="NONE",
    ),
    ProfileParams(
        code="D_verrouillage_gradient",
        label="Profil D — Biais attentionnel / verrouillage d'un gradient",
        short_label="Profil D (Biais axial)",
        description=(
            "Maintien persistant d'un axe sous le seuil de saillance (hypo-précision "
            "d'un gradient), provoquant une résidence prolongée sur les positions "
            "axiales et un affaiblissement de P(axiale -> diagonale)."
        ),
        color="#2B8CBE",
        x_bias=-0.9,
        y_bias=-0.9,
        p_wake_up=0.45,
        p_surprise_to_z2=0.85,
        p_center_deploy=0.78,
        p_axial_from_center=0.84,
        p_axial_neg_to_diag=0.09,
        p_axial_pos_to_center=0.18,
        p_axial_stay=0.78,
        p_diag_to_axial=0.74,
        p_perimeter_step=0.22,
        p_q2_q4_switch=0.04,
        p_contract_by_z=(0.24, 0.18, 0.13, 0.09),
        p_ascend_by_z=(0.30, 0.24, 0.16, 0.0),
        p_stay_by_z=(0.46, 0.58, 0.71, 0.91),
        p_center_descend=0.70,
        p_effraction=0.0,
        effraction_decay=0.0,
        q3_z5_attractor_weight=0.0,
        locked_axis_mode="ALTERNATE_XY",
    ),
)

EFFRACTION_Z5_TARGETS: tuple[Coord3, ...] = (
    (-7, -1, 5),  # Vulnérabilité
    (-6, 2, 5),   # Insécurité
    (-8, 0, 5),   # Méfiance
    (0, -8, 5),   # Impuissance
)

RECONFIG_Z34_TARGETS: tuple[Coord3, ...] = (
    (-3, 1, 3),   # Panique
    (-3, -1, 3),  # Effroi
    (-4, 2, 4),   # Anxiété
    (-4, -2, 4),  # Défiance
)

DEPRESSIVE_Q3_Z5_TARGETS: tuple[Coord3, ...] = (
    (-4, -4, 5),  # Désintérêt
    (-3, -5, 5),  # Fermeture
    (-2, -6, 5),  # Pessimisme
    (-1, -7, 5),  # Désespoir
)


class Base86Graph:
    """Graphe exact des 86 états de la Base 86 et transitions élémentaires L1."""

    def __init__(self, anchors_by_coord: dict[Coord3, dict[str, Any]]) -> None:
        if set(anchors_by_coord.keys()) != BASE86_VALID_COORDS:
            raise ValueError("Les coordonnées du classeur ne coïncident pas avec les 86 états L1.")
        self.anchors_by_coord = anchors_by_coord
        self.perimeter_by_z: dict[int, list[Coord3]] = {
            z: sorted([c for c in BASE86_VALID_COORDS if c[2] == z and (c[0] != 0 or c[1] != 0)])
            for z in (2, 3, 4, 5)
        }
        self.axial_by_z: dict[int, list[Coord3]] = {
            z: [c for c in self.perimeter_by_z[z] if c[0] == 0 or c[1] == 0]
            for z in (2, 3, 4, 5)
        }
        self.diagonal_by_z: dict[int, list[Coord3]] = {
            z: [c for c in self.perimeter_by_z[z] if abs(c[0]) == abs(c[1]) and c[0] != 0]
            for z in (2, 3, 4, 5)
        }
        self.same_z_neighbors: dict[Coord3, list[Coord3]] = {}
        self.ascend_targets: dict[Coord3, list[Coord3]] = {}
        self.descend_targets: dict[Coord3, list[Coord3]] = {}

        for coord in BASE86_VALID_COORDS:
            x, y, z = coord
            if z >= 2 and (x != 0 or y != 0):
                nbrs = [
                    other
                    for other in self.perimeter_by_z[z]
                    if abs(other[0] - x) + abs(other[1] - y) == 2
                ]
                self.same_z_neighbors[coord] = nbrs
            else:
                self.same_z_neighbors[coord] = []

            if 2 <= z <= 4:
                if x == 0 and y == 0:
                    self.ascend_targets[coord] = [(0, 0, z + 1)]
                else:
                    proj = project_continuous_to_base86(float(x), float(y), z + 1)
                    up = [proj] + [
                        other
                        for other in self.perimeter_by_z[z + 1]
                        if abs(other[0] - proj[0]) + abs(other[1] - proj[1]) == 2
                    ]
                    self.ascend_targets[coord] = list(dict.fromkeys(up))
            else:
                self.ascend_targets[coord] = []

            if 3 <= z <= 5:
                if x == 0 and y == 0:
                    self.descend_targets[coord] = [(0, 0, z - 1)]
                else:
                    proj_dn = project_continuous_to_base86(float(x), float(y), z - 1)
                    self.descend_targets[coord] = [proj_dn, (0, 0, z - 1)]
            else:
                self.descend_targets[coord] = []


def _weighted_choice(
    rng: np.random.Generator,
    candidates: list[Coord3],
    weights: list[float],
) -> Coord3:
    w = np.asarray(weights, dtype=float)
    w = np.maximum(w, 1e-9)
    probs = w / float(np.sum(w))
    idx = int(rng.choice(len(candidates), p=probs))
    return candidates[idx]


def _score_candidate(
    cand: Coord3,
    params: ProfileParams,
    *,
    post_effraction_load: float,
    locked_axis: str | None,
) -> float:
    x, y, z = cand
    r = abs(x) + abs(y)
    if r == 0:
        return 1.0
    xn = x / r
    yn = y / r

    x_b = params.x_bias
    y_b = params.y_bias
    if params.code == "C_anxieux_effraction":
        if post_effraction_load > 0.25:
            x_b = -2.4
            y_b = +1.7 if (z in (3, 4)) else +0.3
        else:
            x_b = -1.6
            y_b = +1.2

    score = math.exp(0.55 * (x_b * xn + y_b * yn))

    if params.q3_z5_attractor_weight > 0.0 and cand in DEPRESSIVE_Q3_Z5_TARGETS:
        score *= params.q3_z5_attractor_weight
    if params.code == "C_anxieux_effraction" and cand in RECONFIG_Z34_TARGETS and post_effraction_load > 0.20:
        score *= 2.8

    if locked_axis == "Y_ZERO":
        if y == 0 and x != 0:
            score *= 6.0
        elif x == 0:
            score *= 0.05
    elif locked_axis == "X_ZERO":
        if x == 0 and y != 0:
            score *= 6.0
        elif y == 0:
            score *= 0.05

    return score


def _step_state(
    cur: Coord3,
    graph: Base86Graph,
    params: ProfileParams,
    rng: np.random.Generator,
    *,
    post_effraction_load: float,
    locked_axis: str | None,
    dissipating: bool,
    reorient_quad: str | None,
) -> tuple[Coord3, float, bool, str | None]:
    x, y, z = cur

    # Voie d'effraction contrôlée (Profil C)
    if params.p_effraction > 0.0 and z < 5 and rng.random() < params.p_effraction:
        target = EFFRACTION_Z5_TARGETS[int(rng.integers(0, len(EFFRACTION_Z5_TARGETS)))]
        return target, 1.0, False, None

    new_load = post_effraction_load * params.effraction_decay if params.effraction_decay > 0 else 0.0

    # Strates Z = 0, 1
    if z == 0:
        if rng.random() < params.p_wake_up:
            return (0, 0, 1), new_load, False, None
        return (0, 0, 0), new_load, False, None

    if z == 1:
        if rng.random() < params.p_surprise_to_z2:
            return (0, 0, 2), new_load, False, None
        return (0, 0, 0), new_load, False, None

    z_idx = z - 2

    # Centre opérateur (0, 0, Z >= 2) : bascule contrôle primaire/secondaire, dissipation ou déploiement
    if x == 0 and y == 0:
        if reorient_quad is not None:
            if reorient_quad == "Q4":
                q_pool = [c for c in graph.perimeter_by_z[z] if c[0] > 0 and c[1] < 0]
            else:
                q_pool = [c for c in graph.perimeter_by_z[z] if c[0] < 0 and c[1] > 0]
            if q_pool:
                weights = [
                    _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
                    for c in q_pool
                ]
                return _weighted_choice(rng, q_pool, weights), new_load, False, None

        if dissipating:
            desc_prob = params.p_center_descend
            if params.code == "C_anxieux_effraction" and new_load > 0.20 and z >= 3:
                desc_prob *= 0.45
            if rng.random() < desc_prob:
                if z == 2:
                    return (0, 0, 0), new_load, False, None
                return (0, 0, z - 1), new_load, True, None

        if rng.random() < params.p_center_deploy:
            if locked_axis == "Y_ZERO":
                ax_cands = [c for c in graph.axial_by_z[z] if c[1] == 0]
                diag_cands = [c for c in graph.perimeter_by_z[z] if c[0] != 0 and c[1] != 0]
                pool = ax_cands if rng.random() < params.p_axial_from_center else diag_cands
            elif locked_axis == "X_ZERO":
                ax_cands = [c for c in graph.axial_by_z[z] if c[0] == 0]
                diag_cands = [c for c in graph.perimeter_by_z[z] if c[0] != 0 and c[1] != 0]
                pool = ax_cands if rng.random() < params.p_axial_from_center else diag_cands
            else:
                if rng.random() < params.p_axial_from_center:
                    pool = graph.axial_by_z[z]
                else:
                    pool = [c for c in graph.perimeter_by_z[z] if c[0] != 0 and c[1] != 0]

            weights = [
                _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
                for c in pool
            ]
            return _weighted_choice(rng, pool, weights), new_load, False, None

        if not dissipating and z < 5 and rng.random() < 0.25:
            return (0, 0, z + 1), new_load, False, None
        return (0, 0, z), new_load, dissipating, None

    # État périphérique (Z >= 2, |X|+|Y| = 2Z - 2)
    is_axial = (x == 0) or (y == 0)
    is_diagonal = abs(x) == abs(y) and x != 0
    is_axial_neg = is_axial and (x < 0 or y < 0)
    is_axial_pos = is_axial and (x > 0 or y > 0)

    # 1) Asymétrie axiale P2 vs verrouillage axial (Profil D)
    if is_axial:
        if locked_axis is not None:
            on_locked_axis = (locked_axis == "Y_ZERO" and y == 0) or (locked_axis == "X_ZERO" and x == 0)
            if on_locked_axis:
                if rng.random() < params.p_axial_stay:
                    return cur, new_load, False, None
                if rng.random() < params.p_contract_by_z[z_idx]:
                    return (0, 0, z), new_load, True, None
                if rng.random() < params.p_axial_neg_to_diag:
                    nbrs = graph.same_z_neighbors[cur]
                    weights = [
                        _score_candidate(c, params, post_effraction_load=new_load, locked_axis=None)
                        for c in nbrs
                    ]
                    return _weighted_choice(rng, nbrs, weights), new_load, False, None
                if z < 5 and rng.random() < params.p_ascend_by_z[z_idx]:
                    up = graph.ascend_targets[cur][0]
                    return up, new_load, False, None
                return cur, new_load, False, None

        if is_axial_neg:
            if rng.random() < params.p_axial_neg_to_diag:
                nbrs = graph.same_z_neighbors[cur]
                weights = [
                    _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
                    for c in nbrs
                ]
                return _weighted_choice(rng, nbrs, weights), new_load, False, None
        elif is_axial_pos:
            if rng.random() < params.p_axial_pos_to_center:
                return (0, 0, z), new_load, True, None

        if rng.random() < params.p_axial_stay:
            return cur, new_load, False, None

    # 2) Contraction allostatique vers le centre opérateur (0, 0, Z)
    p_contract = params.p_contract_by_z[z_idx]
    if params.code == "C_anxieux_effraction" and new_load > 0.25 and z >= 3:
        p_contract *= 0.35
    if rng.random() < p_contract:
        return (0, 0, z), new_load, True, None

    # 3) Sous charge post-effraction (Profil C), redescente vers Z=3-4 de reconfiguration
    if params.code == "C_anxieux_effraction" and new_load > 0.25 and z == 5 and rng.random() < 0.24:
        dn_cands = [c for c in graph.perimeter_by_z[4] if c[0] < 0]
        weights = [
            _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
            for c in dn_cands
        ]
        return _weighted_choice(rng, dn_cands, weights), new_load, False, None

    # 4) Montée hiérarchique graduelle Z -> Z + 1
    p_asc = params.p_ascend_by_z[z_idx]
    if z < 5 and rng.random() < p_asc:
        cands = graph.ascend_targets[cur]
        weights = [
            _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
            for c in cands
        ]
        return _weighted_choice(rng, cands, weights), new_load, False, None

    # 5) Bascule contrôle primaire <-> secondaire (Q2 <-> Q4) via l'opérateur de strate (Profil A)
    if params.p_q2_q4_switch > 0.0 and ((x < 0 < y) or (y < 0 < x)) and rng.random() < params.p_q2_q4_switch:
        target_q = "Q4" if (x < 0 < y) else "Q2"
        return (0, 0, z), new_load, False, target_q

    # 6) Retour vers l'axe depuis diagonale / latéral (notamment Profil D)
    if is_diagonal and locked_axis is None and rng.random() < params.p_diag_to_axial:
        nbrs = graph.same_z_neighbors[cur]
        ax_nbrs = [c for c in nbrs if c[0] == 0 or c[1] == 0]
        if ax_nbrs:
            weights = [
                _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
                for c in ax_nbrs
            ]
            return _weighted_choice(rng, ax_nbrs, weights), new_load, False, None

    if locked_axis is not None and rng.random() < params.p_diag_to_axial:
        nbrs = graph.same_z_neighbors[cur]
        if locked_axis == "Y_ZERO":
            preferred = [c for c in nbrs if abs(c[1]) < abs(y)]
        else:
            preferred = [c for c in nbrs if abs(c[0]) < abs(x)]
        pool = preferred if preferred else nbrs
        weights = [
            _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
            for c in pool
        ]
        return _weighted_choice(rng, pool, weights), new_load, False, None

    # 7) Déplacement élémentaire à strate constante (transfert d'une unité entre X et Y)
    if rng.random() < params.p_perimeter_step:
        nbrs = graph.same_z_neighbors[cur]
        if nbrs:
            weights = [
                _score_candidate(c, params, post_effraction_load=new_load, locked_axis=locked_axis)
                for c in nbrs
            ]
            return _weighted_choice(rng, nbrs, weights), new_load, False, None

    # 8) Maintien sur place (inertie de strate)
    return cur, new_load, False, None


def simulate_profile(
    params: ProfileParams,
    graph: Base86Graph,
    *,
    n_trajectories: int = N_TRAJECTORIES,
    n_steps: int = N_STEPS,
    seed: int = SEED,
) -> list[list[tuple[int, int, int, int]]]:
    """Simule `n_trajectories` trajectoires de `n_steps` pas sur Base 86."""
    rng = np.random.default_rng(seed)
    trajectories: list[list[tuple[int, int, int, int]]] = []

    for idx in range(n_trajectories):
        locked_axis: str | None = None
        if params.locked_axis_mode == "ALTERNATE_XY":
            locked_axis = "Y_ZERO" if (idx % 2 == 0) else "X_ZERO"
        elif params.locked_axis_mode == "Y_ZERO":
            locked_axis = "Y_ZERO"

        cur: Coord3 = (0, 0, 0)
        load = 0.0
        dissipating = False
        reorient_quad: str | None = None
        traj: list[tuple[int, int, int, int]] = []
        for t in range(n_steps):
            validate_base86_point(cur[0], cur[1], cur[2], allow_k1_mesh=False)
            traj.append((t, cur[0], cur[1], cur[2]))
            cur, load, dissipating, reorient_quad = _step_state(
                cur,
                graph,
                params,
                rng,
                post_effraction_load=load,
                locked_axis=locked_axis,
                dissipating=dissipating,
                reorient_quad=reorient_quad,
            )
        trajectories.append(traj)

    return trajectories


def _cohort_median_ci95(values: list[float], rng: np.random.Generator) -> dict[str, Any]:
    arr = np.asarray([v for v in values if v is not None and math.isfinite(v)], dtype=float)
    n = len(arr)
    if n == 0:
        return {"n": 0, "median": None, "q25": None, "q75": None, "ci95": [None, None], "mean": None}
    med = float(np.median(arr))
    q25 = float(np.quantile(arr, 0.25))
    q75 = float(np.quantile(arr, 0.75))
    mean = float(np.mean(arr))
    if float(np.ptp(arr)) <= 1e-15:
        ci = [med, med]
    else:
        idx = rng.integers(0, n, size=(N_COHORT_BOOT, n))
        boot_meds = np.median(arr[idx], axis=1)
        lo, hi = np.quantile(boot_meds, [0.025, 0.975])
        ci = [float(lo), float(hi)]
    return {"n": int(n), "median": med, "q25": q25, "q75": q75, "ci95": ci, "mean": mean}


def _extract_metric_vectors(indicators_list: list[dict[str, Any]]) -> dict[str, list[float]]:
    keys: dict[str, list[float]] = {
        "d_origin": [],
        "mean_X_norm": [],
        "mean_Y_norm": [],
        "H_quad": [],
        "freq_Q1": [],
        "freq_Q2": [],
        "freq_Q3": [],
        "freq_Q4": [],
        "taux_transitions_Q2_Q4": [],
        "taux_transitions_Y_vers_X": [],
        "tau_dissipation": [],
        "taux_resorption_complete": [],
        "r1_X": [],
        "r1_Y": [],
        "r1_Z": [],
        "sejour_Z2": [],
        "sejour_Z3": [],
        "sejour_Z4": [],
        "sejour_Z5": [],
        "inertia_Z5": [],
        "taux_verrouillage_Z5": [],
        "median_residence_axial": [],
        "median_residence_diagonal": [],
        "axial_instability_index": [],
    }
    for ind in indicators_list:
        b1 = ind["barycenter"]
        b2 = ind["quadrant_flexibility"]
        b3 = ind["allostatic_dissipation"]
        b4 = ind["hierarchical_inertia"]
        b5 = ind["axial_instability"]

        keys["d_origin"].append(float(b1["d_origin"]))
        keys["mean_X_norm"].append(float(b1["mean_X_norm"]))
        keys["mean_Y_norm"].append(float(b1["mean_Y_norm"]))
        keys["H_quad"].append(float(b2["H_quad"]))
        keys["freq_Q1"].append(float(b2["frequences_quadrants"]["Q1"]))
        keys["freq_Q2"].append(float(b2["frequences_quadrants"]["Q2"]))
        keys["freq_Q3"].append(float(b2["frequences_quadrants"]["Q3"]))
        keys["freq_Q4"].append(float(b2["frequences_quadrants"]["Q4"]))
        keys["taux_transitions_Q2_Q4"].append(float(b2["taux_transitions_Q2_Q4"]))
        keys["taux_transitions_Y_vers_X"].append(float(b2["taux_transitions_Y_vers_X"]))
        keys["tau_dissipation"].append(float(b3["tau_dissipation"]))
        if b3["taux_resorption_complete"] is not None:
            keys["taux_resorption_complete"].append(float(b3["taux_resorption_complete"]))
        if b4["r1_X"] is not None:
            keys["r1_X"].append(float(b4["r1_X"]))
        if b4["r1_Y"] is not None:
            keys["r1_Y"].append(float(b4["r1_Y"]))
        if b4["r1_Z"] is not None:
            keys["r1_Z"].append(float(b4["r1_Z"]))
        keys["sejour_Z2"].append(float(b4["sejour_par_Z"][2]))
        keys["sejour_Z3"].append(float(b4["sejour_par_Z"][3]))
        keys["sejour_Z4"].append(float(b4["sejour_par_Z"][4]))
        keys["sejour_Z5"].append(float(b4["sejour_par_Z"][5]))
        keys["inertia_Z5"].append(float(b4["inertia_Z5"]))
        keys["taux_verrouillage_Z5"].append(float(b4["taux_verrouillage_Z5"]))
        keys["median_residence_axial"].append(float(b5["median_residence_axial"]))
        keys["median_residence_diagonal"].append(float(b5["median_residence_diagonal"]))
        keys["axial_instability_index"].append(float(b5["axial_instability_index"]))
    return keys


def _mann_whitney_stats(x: list[float], y: list[float]) -> dict[str, Any]:
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    if len(xa) < 2 or len(ya) < 2:
        return {"u": None, "p": None, "r_rb": None}
    if float(np.ptp(xa)) == 0.0 and float(np.ptp(ya)) == 0.0 and float(xa[0]) == float(ya[0]):
        return {"u": 0.0, "p": 1.0, "r_rb": 0.0}
    res = stats.mannwhitneyu(xa, ya, alternative="two-sided")
    u_val = float(res.statistic)
    r_rb = 1.0 - (2.0 * u_val) / (len(xa) * len(ya))
    return {"u": u_val, "p": float(res.pvalue), "r_rb": float(r_rb)}


def _fmt_ci(stat_entry: dict[str, Any], digits: int = 3) -> str:
    med = stat_entry.get("median")
    ci = stat_entry.get("ci95") or [None, None]
    if med is None:
        return "—"
    lo, hi = ci
    if lo is None or hi is None:
        return f"{med:.{digits}f}"
    return f"{med:.{digits}f} [{lo:.{digits}f}, {hi:.{digits}f}]"


def _fmt_p(p: float | None) -> str:
    if p is None or not math.isfinite(p):
        return "—"
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


def sanitize_for_json(obj: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        return val if math.isfinite(val) else None
    return obj


def build_simulation_figure(
    results_by_profile: dict[str, Any],
    trajectories_by_profile: dict[str, list[list[tuple[int, int, int, int]]]],
    out_fig_path: Path,
) -> None:
    """Construit la figure 300 DPI : cartes de densité (X, Y) + comparatif des 5 indicateurs."""
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
    })

    fig = plt.figure(figsize=(16.0, 10.6), dpi=300)
    gs = GridSpec(2, 4, figure=fig, height_ratios=[0.95, 1.15], hspace=0.34, wspace=0.28)

    cmap = matplotlib.colormaps["magma_r"]
    diamond_x = [0, 8, 0, -8, 0]
    diamond_y = [8, 0, -8, 0, 8]

    # Ligne 1 : 4 cartes de densité (X, Y) des états Base 86
    for col_idx, prof in enumerate(PROFILES):
        ax = fig.add_subplot(gs[0, col_idx])
        trajs = trajectories_by_profile[prof.code]
        pts_xy: Counter[tuple[int, int]] = Counter()
        total_pts = 0
        for traj in trajs:
            for _, x, y, _ in traj:
                pts_xy[(x, y)] += 1
                total_pts += 1

        # Dessiner les losanges L1 Z=2..5
        for z in (2, 3, 4, 5):
            r = 2 * z - 2
            ax.plot([0, r, 0, -r, 0], [r, 0, -r, 0, r], color="#D0D7DE", lw=0.75, zorder=1)
        ax.axhline(0, color="#CBD5E1", lw=0.7, ls="--", zorder=1)
        ax.axvline(0, color="#CBD5E1", lw=0.7, ls="--", zorder=1)

        all_x = []
        all_y = []
        freqs = []
        for (x, y), cnt in pts_xy.items():
            if x == 0 and y == 0:
                continue
            all_x.append(x)
            all_y.append(y)
            freqs.append(100.0 * cnt / total_pts)

        if all_x:
            arr_f = np.asarray(freqs, dtype=float)
            sizes = 24.0 + 380.0 * (arr_f / max(float(np.max(arr_f)), 1.0))
            norm_c = np.clip(arr_f / max(float(np.max(arr_f)), 1.0), 0.08, 1.0)
            ax.scatter(
                all_x,
                all_y,
                s=sizes,
                c=cmap(norm_c),
                edgecolors="#1F2937",
                linewidths=0.45,
                alpha=0.92,
                zorder=3,
            )

        center_pct = 100.0 * pts_xy.get((0, 0), 0) / max(total_pts, 1)
        b1 = results_by_profile[prof.code]["metrics"]["mean_X_norm"]["median"]
        b2 = results_by_profile[prof.code]["metrics"]["mean_Y_norm"]["median"]
        ax.scatter(
            [8.0 * b1],
            [8.0 * b2],
            marker="X",
            s=90,
            color=prof.color,
            edgecolors="white",
            linewidths=0.9,
            zorder=5,
            label="Barycentre norm. (×8)",
        )

        ax.text(
            0.03,
            0.96,
            f"Centres (0,0): {center_pct:.1f}%",
            transform=ax.transAxes,
            va="top",
            ha="left",
            fontsize=7.5,
            bbox={"boxstyle": "round,pad=0.22", "facecolor": "#F8FAFC", "edgecolor": "#94A3B8"},
        )
        ax.set_xlim(-9.0, 9.0)
        ax.set_ylim(-9.0, 9.0)
        ax.set_aspect("equal", adjustable="box")
        ax.set_title(prof.short_label, fontweight="bold", color=prof.color, pad=8)
        ax.set_xlabel("Attente / Révisabilité (X)")
        if col_idx == 0:
            ax.set_ylabel("Contrôle instrumental (Y)")
        ax.set_xticks([-8, -4, 0, 4, 8])
        ax.set_yticks([-8, -4, 0, 4, 8])
        ax.plot(diamond_x, diamond_y, color="#94A3B8", lw=0.6, alpha=0.5, zorder=1)

    # Ligne 2 gauche (cols 0..1) : Radar normalisé des 5 indicateurs
    ax_radar = fig.add_subplot(gs[1, 0:2], polar=True)
    radar_labels = [
        "Proximité origine\n(1 - d_origin/2)",
        "Flexibilité quad.\n(H_quad)",
        "Fluidité dissip.\n(1 / (1 + tau/10))",
        "Souplesse Z5\n(1 - verr. Z5)",
        "Instabilité axiale\n(log-ratio norm.)",
    ]
    n_vars = len(radar_labels)
    angles = np.linspace(0, 2 * np.pi, n_vars, endpoint=False).tolist()
    angles += angles[:1]

    raw_ax_vals = [
        results_by_profile[p.code]["metrics"]["axial_instability_index"]["median"]
        for p in PROFILES
    ]
    max_log_ax = max(math.log1p(max(v, 0.0)) for v in raw_ax_vals) or 1.0

    for prof in PROFILES:
        m = results_by_profile[prof.code]["metrics"]
        v1 = max(0.0, 1.0 - float(m["d_origin"]["median"]) / 2.0)
        v2 = float(m["H_quad"]["median"])
        v3 = 1.0 / (1.0 + float(m["tau_dissipation"]["median"]) / 10.0)
        v4 = max(0.0, 1.0 - float(m["taux_verrouillage_Z5"]["median"]))
        v5 = math.log1p(max(float(m["axial_instability_index"]["median"]), 0.0)) / max_log_ax
        vals = [v1, v2, v3, v4, v5, v1]
        ax_radar.plot(angles, vals, color=prof.color, lw=2.0, label=prof.short_label)
        ax_radar.fill(angles, vals, color=prof.color, alpha=0.14)

    ax_radar.set_xticks(angles[:-1])
    ax_radar.set_xticklabels(radar_labels, fontsize=7.8)
    ax_radar.tick_params(axis="x", pad=14)
    ax_radar.set_ylim(0.0, 1.05)
    ax_radar.set_yticks([0.25, 0.5, 0.75, 1.0])
    ax_radar.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], fontsize=7, color="#64748B")
    ax_radar.set_title("Profil multidimensionnel normalisé (5 axes)", fontweight="bold", pad=24)
    ax_radar.legend(loc="upper right", bbox_to_anchor=(1.36, 1.15), fontsize=7.5, frameon=True)

    # Ligne 2 droite (cols 2..3) : 5 barres horizontales comparatives à échelles natives
    sub_gs = gs[1, 2:4].subgridspec(5, 1, hspace=1.18)
    bar_specs = [
        ("d_origin", "1. Dérive L1 à l'origine (d_origin ↓ = centré)"),
        ("H_quad", "2. Entropie quadrantale (H_quad ↑ = souple)"),
        ("tau_dissipation", "3. Dissipation allostatique (tau_dissipation ↓ = rapide)"),
        ("inertia_Z5", "4. Séjour moyen en strate Z=5 (inertia_Z5 ↓ = fluide)"),
        ("axial_instability_index", "5. Ratio axiale->diagonale (axial_instability ↑)"),
    ]
    y_pos = np.arange(len(PROFILES))
    for b_idx, (metric_key, title_str) in enumerate(bar_specs):
        ax_b = fig.add_subplot(sub_gs[b_idx, 0])
        meds = [float(results_by_profile[p.code]["metrics"][metric_key]["median"]) for p in PROFILES]
        lo_errs = [
            max(0.0, float(results_by_profile[p.code]["metrics"][metric_key]["median"])
                - float(results_by_profile[p.code]["metrics"][metric_key]["ci95"][0]))
            for p in PROFILES
        ]
        hi_errs = [
            max(0.0, float(results_by_profile[p.code]["metrics"][metric_key]["ci95"][1])
                - float(results_by_profile[p.code]["metrics"][metric_key]["median"]))
            for p in PROFILES
        ]
        colors = [p.color for p in PROFILES]
        ax_b.barh(
            y_pos,
            meds,
            xerr=[lo_errs, hi_errs],
            color=colors,
            alpha=0.88,
            height=0.65,
            error_kw={"ecolor": "#1E293B", "elinewidth": 1.0, "capsize": 2.5},
        )
        ax_b.set_yticks(y_pos)
        ax_b.set_yticklabels(["A", "B", "C", "D"], fontsize=7.5, fontweight="bold")
        ax_b.invert_yaxis()
        ax_b.tick_params(axis="x", labelsize=7.5, pad=1)
        ax_b.set_title(title_str, fontsize=8.3, loc="left", pad=3, fontweight="bold")
        ax_b.spines["top"].set_visible(False)
        ax_b.spines["right"].set_visible(False)
        ax_b.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle(
        "Simulation générative CARTOGRAFFECT (Base 86, géométrie pure L1) — 4 profils (N = 200 × 100 pas, seed = 42)",
        fontsize=12.5,
        fontweight="bold",
        y=0.975,
    )
    fig.text(
        0.5,
        0.01,
        HEURISTIC_DISCLAIMER,
        ha="center",
        va="bottom",
        fontsize=8.0,
        style="italic",
        color="#475569",
    )
    fig.subplots_adjust(left=0.055, right=0.97, top=0.90, bottom=0.075)

    out_fig_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_fig_path, dpi=300)
    plt.close(fig)


def run_simulation(
    *,
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    out_json: Path = DEFAULT_OUT_JSON,
    out_md: Path = DEFAULT_OUT_MD,
    out_fig: Path = DEFAULT_OUT_FIG,
    n_trajectories: int = N_TRAJECTORIES,
    n_steps: int = N_STEPS,
    seed: int = SEED,
    require_inputs: bool = False,
    write_outputs: bool = True,
) -> dict[str, Any] | None:
    """Exécute la simulation complète des 4 profils et génère JSON, MD et PNG."""
    if not base86_xlsx.is_file():
        msg = f"[SKIP] Source CANON86 absente : {_rel_posix(base86_xlsx)}"
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    anchors_info = load_base86_anchors(base86_xlsx)
    by_coord: dict[Coord3, dict[str, Any]] = anchors_info["by_coord"]
    graph = Base86Graph(by_coord)

    rng_boot = np.random.default_rng(seed)
    trajectories_by_profile: dict[str, list[list[tuple[int, int, int, int]]]] = {}
    vectors_by_profile: dict[str, dict[str, list[float]]] = {}
    results_by_profile: dict[str, Any] = {}

    total_simulated_steps = 0
    for idx, prof in enumerate(PROFILES):
        prof_seed = seed + idx * 1009
        trajs = simulate_profile(
            prof,
            graph,
            n_trajectories=n_trajectories,
            n_steps=n_steps,
            seed=prof_seed,
        )
        trajectories_by_profile[prof.code] = trajs

        ind_list: list[dict[str, Any]] = []
        coord_counts: Counter[Coord3] = Counter()
        for traj in trajs:
            for _, x, y, z in traj:
                if (x, y, z) not in BASE86_VALID_COORDS:
                    raise AssertionError(f"Point simulé hors Base 86 : {(x, y, z)}")
                coord_counts[(x, y, z)] += 1
                total_simulated_steps += 1
            ind = compute_normothymie_indicators(traj, compute_bootstrap=False)
            ind_list.append(ind)

        vecs = _extract_metric_vectors(ind_list)
        vectors_by_profile[prof.code] = vecs
        metrics_summary = {
            k: _cohort_median_ci95(v, rng_boot) for k, v in vecs.items()
        }

        n_grad_strict = sum(
            1 for ind in ind_list if ind["hierarchical_inertia"]["gradient_hierarchique_strict"]
        )
        n_grad_valide = sum(
            1 for ind in ind_list if ind["hierarchical_inertia"]["gradient_hierarchique_valide"]
        )
        top_anchors = [
            {
                "terme_fr": by_coord[c]["terme_fr"],
                "coord": list(c),
                "count": int(cnt),
                "pct": round(100.0 * cnt / (n_trajectories * n_steps), 2),
            }
            for c, cnt in coord_counts.most_common(8)
        ]

        results_by_profile[prof.code] = {
            "code": prof.code,
            "label": prof.label,
            "short_label": prof.short_label,
            "description": prof.description,
            "n_trajectories": n_trajectories,
            "n_steps_per_trajectory": n_steps,
            "total_steps": n_trajectories * n_steps,
            "pct_gradient_hierarchique_strict": round(100.0 * n_grad_strict / n_trajectories, 2),
            "pct_gradient_hierarchique_valide": round(100.0 * n_grad_valide / n_trajectories, 2),
            "top_ancres_visitees": top_anchors,
            "metrics": metrics_summary,
        }

    # Tests comparatifs Kruskal-Wallis et Mann-Whitney U
    test_metrics = (
        "d_origin",
        "H_quad",
        "freq_Q2",
        "freq_Q3",
        "taux_transitions_Q2_Q4",
        "taux_transitions_Y_vers_X",
        "tau_dissipation",
        "taux_resorption_complete",
        "inertia_Z5",
        "taux_verrouillage_Z5",
        "median_residence_axial",
        "axial_instability_index",
    )
    comparisons: dict[str, Any] = {}
    profile_codes = [p.code for p in PROFILES]

    for mk in test_metrics:
        groups = [np.asarray(vectors_by_profile[c][mk], dtype=float) for c in profile_codes]
        kw_res = stats.kruskal(*groups)
        comparisons[mk] = {
            "kruskal_wallis": {
                "H": float(kw_res.statistic),
                "p": float(kw_res.pvalue),
            },
            "pairwise_mann_whitney": {
                "B_vs_A": _mann_whitney_stats(vectors_by_profile["B_depressif_simule"][mk], vectors_by_profile["A_normothymie"][mk]),
                "C_vs_A": _mann_whitney_stats(vectors_by_profile["C_anxieux_effraction"][mk], vectors_by_profile["A_normothymie"][mk]),
                "D_vs_A": _mann_whitney_stats(vectors_by_profile["D_verrouillage_gradient"][mk], vectors_by_profile["A_normothymie"][mk]),
                "B_vs_C": _mann_whitney_stats(vectors_by_profile["B_depressif_simule"][mk], vectors_by_profile["C_anxieux_effraction"][mk]),
            },
        }

    payload: dict[str, Any] = {
        "meta": {
            "passe": "Micro-passe N2 — Module dynamique de normothymie",
            "avertissement_heuristique": HEURISTIC_DISCLAIMER,
            "geometrie": "base86_pure_L1",
            "seed": seed,
            "n_trajectories_per_profile": n_trajectories,
            "n_steps_per_trajectory": n_steps,
            "total_steps_simulated": total_simulated_steps,
            "l1_valid_pct": 100.0,
            "n_cohort_bootstrap": N_COHORT_BOOT,
            "source_workbook": _rel_posix(base86_xlsx),
        },
        "profiles": results_by_profile,
        "statistical_tests": comparisons,
        "livrables": {
            "json": _rel_posix(out_json),
            "markdown": _rel_posix(out_md),
            "figure_png": _rel_posix(out_fig),
        },
    }

    if write_outputs:
        clean_payload = sanitize_for_json(payload)
        _write_text_atomic(
            out_json,
            json.dumps(clean_payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        )
        _write_markdown_report(clean_payload, out_md)
        build_simulation_figure(clean_payload["profiles"], trajectories_by_profile, out_fig)

    return payload


def _write_markdown_report(payload: dict[str, Any], out_md: Path) -> None:
    meta = payload["meta"]
    profs = payload["profiles"]
    tests = payload["statistical_tests"]

    lines: list[str] = [
        "# Simulation générative de normothymie — 4 profils contrastés (Micro-passe N2)",
        "",
        f"> **Statut épistémique & avertissement heuristique :** {meta['avertissement_heuristique']} "
        "Toutes les trajectoires sont générées *in silico* sur le graphe exact des 86 états canoniques "
        "`CANON86` (`Cartograffect/TaxonomyVoieB246.lean`, aucune donnée clinique humaine, aucun corpus tiers, aucun score diagnostique).",
        "",
        "## 1. Paramètres de simulation et invariants géométriques",
        "",
        f"- **Graine reproductible (`seed`)** : `{meta['seed']}`",
        f"- **Volume simulé** : `{meta['n_trajectories_per_profile']}` trajectoires × `{meta['n_steps_per_trajectory']}` pas par profil = `{meta['total_steps_simulated']}` pas totaux",
        f"- **Validité géométrique `L1` (`0 <= Z <= 5`)** : `{meta['l1_valid_pct']:.1f}%`",
        f"- **IC 95 % de cohorte** : bootstrap sur les médianes (`{meta['n_cohort_bootstrap']}` rééchantillonnages)",
        "",
        "## 2. Tableau comparatif des 5 indicateurs normothymiques (médianes et IC 95 %)",
        "",
        "| Indicateur (métrique) | Profil A (Normothymie) | Profil B (Accumul. dépressive) | Profil C (Effraction anxieuse) | Profil D (Biais axial) | Kruskal-Wallis H (p) |",
        "|---|---|---|---|---|---|",
    ]

    rows_spec = [
        ("1. Dérive L1 à l'origine `d_origin`", "d_origin", 3),
        ("1b. Barycentre `mean_X_norm`", "mean_X_norm", 3),
        ("1c. Barycentre `mean_Y_norm`", "mean_Y_norm", 3),
        ("2. Entropie quadrantale `H_quad`", "H_quad", 3),
        ("2b. Fréquence `Q2 (X-,Y+)`", "freq_Q2", 3),
        ("2c. Fréquence `Q3 (X-,Y-)`", "freq_Q3", 3),
        ("2d. Transitions `Q2 ↔ Q4`", "taux_transitions_Q2_Q4", 3),
        ("2e. Bascules `Y → X`", "taux_transitions_Y_vers_X", 3),
        ("3. Dissipation `tau_dissipation` (pas)", "tau_dissipation", 2),
        ("3b. Taux résorption complète", "taux_resorption_complete", 3),
        ("4. Autocorrélation `r1_Z`", "r1_Z", 3),
        ("4b. Séjour strate `Z=3` (pas)", "sejour_Z3", 2),
        ("4c. Séjour strate `Z=4` (pas)", "sejour_Z4", 2),
        ("4d. Séjour strate `Z=5` (`inertia_Z5`)", "inertia_Z5", 2),
        ("4e. Taux verrouillage `Z=5`", "taux_verrouillage_Z5", 3),
        ("5. Résidence axiale médiane (pas)", "median_residence_axial", 2),
        ("5b. Indice `axial_instability_index`", "axial_instability_index", 3),
    ]

    p_order = [
        "A_normothymie",
        "B_depressif_simule",
        "C_anxieux_effraction",
        "D_verrouillage_gradient",
    ]

    for label, key, digits in rows_spec:
        cells = [_fmt_ci(profs[pc]["metrics"][key], digits) for pc in p_order]
        if key in tests:
            kw = tests[key]["kruskal_wallis"]
            kw_str = f"H = {kw['H']:.1f} (p = {_fmt_p(kw['p'])})"
        else:
            kw_str = "—"
        lines.append(f"| {label} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {kw_str} |")

    lines.extend([
        "",
        "## 3. Séparation statistique par rapport au Profil A (Mann-Whitney U bilatéral)",
        "",
        "| Métrique clé | Profil B vs A (p, r_rb) | Profil C vs A (p, r_rb) | Profil D vs A (p, r_rb) |",
        "|---|---|---|---|",
    ])
    for key in ("d_origin", "H_quad", "tau_dissipation", "inertia_Z5", "axial_instability_index", "median_residence_axial", "freq_Q2", "freq_Q3"):
        pw = tests[key]["pairwise_mann_whitney"]
        b_s = f"p = {_fmt_p(pw['B_vs_A']['p'])} (r = {pw['B_vs_A']['r_rb']:+.3f})"
        c_s = f"p = {_fmt_p(pw['C_vs_A']['p'])} (r = {pw['C_vs_A']['r_rb']:+.3f})"
        d_s = f"p = {_fmt_p(pw['D_vs_A']['p'])} (r = {pw['D_vs_A']['r_rb']:+.3f})"
        lines.append(f"| `{key}` | {b_s} | {c_s} | {d_s} |")

    lines.extend([
        "",
        "## 4. Bassins Base 86 les plus fréquentés par profil",
        "",
    ])
    for pc in p_order:
        pr = profs[pc]
        top_str = ", ".join(
            f"{a['terme_fr']} `({a['coord'][0]},{a['coord'][1]},{a['coord'][2]})` ({a['pct']:.1f}%)"
            for a in pr["top_ancres_visitees"][:6]
        )
        lines.append(f"- **{pr['label']}** : {top_str}.")

    lines.extend([
        "",
        "## 5. Synthèse descriptive (sans inférence diagnostique)",
        "",
        "- **Profil A (Normothymie)** : vérifie le gradient hiérarchique sans verrouillage "
        f"(`sejour_Z3` = {profs['A_normothymie']['metrics']['sejour_Z3']['median']:.2f} < "
        f"`sejour_Z4` = {profs['A_normothymie']['metrics']['sejour_Z4']['median']:.2f} < "
        f"`sejour_Z5` = {profs['A_normothymie']['metrics']['sejour_Z5']['median']:.2f}, "
        f"taux verrouillage Z5 = {profs['A_normothymie']['metrics']['taux_verrouillage_Z5']['median']:.3f}), "
        "une entropie quadrantale élevée et une dissipation allostatique rapide vers `(0, 0, 0)`.",
        "- **Profil B (Accumulation lente)** : présente la dérive Q3 en Z=5 la plus marquée, "
        "une inertie Z=5 massive et un allongement sévère de `tau_dissipation`.",
        "- **Profil C (Effraction)** : se distingue par les percussions directes vers Z=5, "
        "une reconfiguration Q2 dominante en Z=3–4 et un faible taux de résorption complète vers `(0, 0, 0)`.",
        "- **Profil D (Verrouillage d'un gradient)** : montre une résidence axiale médiane prolongée "
        "et un effondrement de `axial_instability_index` (affaiblissement de `P(axiale -> diagonale)`).",
        "",
        f"Figure associée : `{payload['livrables']['figure_png']}`.",
    ])

    _write_text_atomic(out_md, "\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Simulateur génératif 4 profils normothymiques sur Base 86."
    )
    parser.add_argument("--base86-xlsx", "--canon86-source", dest="base86_xlsx", type=Path, default=DEFAULT_CANON86_SOURCE)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    parser.add_argument("--out-fig", type=Path, default=DEFAULT_OUT_FIG)
    parser.add_argument("--n-trajectories", type=int, default=N_TRAJECTORIES)
    parser.add_argument("--n-steps", type=int, default=N_STEPS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--require-inputs", action="store_true")
    args = parser.parse_args(argv)

    try:
        res = run_simulation(
            base86_xlsx=args.base86_xlsx,
            out_json=args.out_json,
            out_md=args.out_md,
            out_fig=args.out_fig,
            n_trajectories=args.n_trajectories,
            n_steps=args.n_steps,
            seed=args.seed,
            require_inputs=args.require_inputs,
            write_outputs=True,
        )
    except FileNotFoundError:
        return 1
    if res is None:
        return 0

    profs = res["profiles"]
    for pc in ("A_normothymie", "B_depressif_simule", "C_anxieux_effraction", "D_verrouillage_gradient"):
        m = profs[pc]["metrics"]
        print(
            f"[OK] {pc:24s} | d_orig={m['d_origin']['median']:.3f} | "
            f"H_quad={m['H_quad']['median']:.3f} | tau={m['tau_dissipation']['median']:.2f} | "
            f"Z3/Z4/Z5={m['sejour_Z3']['median']:.2f}/{m['sejour_Z4']['median']:.2f}/{m['sejour_Z5']['median']:.2f} | "
            f"ax_idx={m['axial_instability_index']['median']:.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
