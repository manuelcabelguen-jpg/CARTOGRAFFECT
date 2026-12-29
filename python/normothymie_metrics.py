#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe N2 — Module cœur des 5 indicateurs dynamiques de normothymie
et conversion ESM -> Base 86 sur géométrie pure L1 (X, Y, Z).

Opérationnalise la normothymie au sens clinique du manuscrit CARTOGRAFFECT
(section 8.1) : flexibilité dynamique de transition entre configurations (X, Y)
et strates Z ∈ {0..5} selon les exigences du milieu, avec retour allostatique
fluide vers le Point de Veille (0, 0, 0) — sans jamais produire de score
diagnostique ni d'étiquette nosographique clinique.

Ce module ne modifie aucun fichier formel (Lean 4) et lit les 86 ancres canoniques
directement depuis `Cartograffect/TaxonomyVoieB246.lean` (`CANON86`, 0 corpus tiers).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import math
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANON86_SOURCE = REPO_ROOT / "Cartograffect" / "TaxonomyVoieB246.lean"
DEFAULT_BASE86_XLSX = DEFAULT_CANON86_SOURCE  # alias de compatibilité (zéro .xlsx)

HEURISTIC_DISCLAIMER = (
    "Avertissement heuristique : ces indicateurs opérationnalisent la flexibilité "
    "dynamique sur la géométrie L1 de la Base 86 à titre purement descriptif et "
    "exploratoire ; ils ne constituent pas un instrument diagnostique ni une "
    "classification nosographique clinique."
)

QUAD_KEYS: tuple[str, str, str, str] = ("Q1", "Q2", "Q3", "Q4")
QUAD_DISPLAY_LABELS: dict[str, str] = {
    "Q1": "Q1 (X+,Y+)",
    "Q2": "Q2 (X-,Y+)",
    "Q3": "Q3 (X-,Y-)",
    "Q4": "Q4 (X+,Y-)",
}

ESM_REQUIRED_COLUMNS: tuple[str, ...] = (
    "participant_id",
    "signal_timestamp",
    "controllabilite_Y_cont",
    "revisabilite_X_cont",
    "horizon_objet_Z",
    "terme_choisi_base86",
    "intensite_subjective",
    "contexte_code",
)


def _build_base86_valid_coords() -> frozenset[tuple[int, int, int]]:
    coords: set[tuple[int, int, int]] = {(0, 0, 0), (0, 0, 1)}
    for z in (2, 3, 4, 5):
        coords.add((0, 0, z))
        radius = 2 * z - 2
        for x in range(-radius, radius + 1):
            ay = radius - abs(x)
            coords.add((x, ay, z))
            coords.add((x, -ay, z))
    return frozenset(coords)


BASE86_VALID_COORDS: frozenset[tuple[int, int, int]] = _build_base86_valid_coords()

TrajectoryPoint = tuple[float | int, float | int, float | int, int]
ValidatedPoint = tuple[float, float | int, float | int, int]


def _clean_zero(val: float) -> float:
    return 0.0 if abs(val) < 1e-12 else float(val)


def _is_real_number(val: Any) -> bool:
    return isinstance(val, (int, float, np.integer, np.floating)) and not isinstance(val, bool)


def _as_exact_int(val: Any, name: str) -> int:
    if not _is_real_number(val):
        raise ValueError(f"{name} doit être numérique (reçu : {val!r}).")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"{name} doit être fini (reçu : {val!r}).")
    ival = int(round(fval))
    if abs(fval - ival) > 1e-9:
        raise ValueError(f"{name} doit être entier sur Base 86 (reçu : {val!r}).")
    return ival


def validate_base86_point(
    x: Any,
    y: Any,
    z: Any,
    *,
    allow_k1_mesh: bool = False,
) -> tuple[int | float, int | float, int]:
    """Valide qu'un triplet `(X, Y, Z)` appartient à la géométrie L1 de la Base 86 (ou k=1)."""
    z_int = _as_exact_int(z, "Z")
    if z_int < 0 or z_int > 5:
        raise ValueError(f"Strate Z hors domaine [0..5] : {z_int}.")

    if not allow_k1_mesh:
        x_int = _as_exact_int(x, "X")
        y_int = _as_exact_int(y, "Y")
        pt = (x_int, y_int, z_int)
        if pt not in BASE86_VALID_COORDS:
            raise ValueError(f"Point hors géométrie Base 86 L1 : {pt}.")
        return pt

    if not _is_real_number(x) or not _is_real_number(y):
        raise ValueError(f"Coordonnées (X, Y) invalides : ({x!r}, {y!r}).")
    xf = float(x)
    yf = float(y)
    if not (math.isfinite(xf) and math.isfinite(yf)):
        raise ValueError(f"Coordonnées non finies : ({x!r}, {y!r}).")
    if z_int <= 1:
        if abs(xf) > 1e-9 or abs(yf) > 1e-9:
            raise ValueError(f"En Z={z_int}, seul le centre (0,0,{z_int}) est valide.")
        return (0, 0, z_int)
    if abs(xf) <= 1e-9 and abs(yf) <= 1e-9:
        return (0, 0, z_int)
    radius = 2 * z_int - 2
    if abs((abs(xf) + abs(yf)) - radius) > 1e-9:
        raise ValueError(
            f"Point ({xf}, {yf}, {z_int}) hors arête L1 (attendu |X|+|Y|={radius})."
        )
    return (_clean_zero(xf), _clean_zero(yf), z_int)


def validate_trajectory(
    trajectory: Sequence[Sequence[Any]],
    *,
    allow_k1_mesh: bool = False,
) -> list[ValidatedPoint]:
    """Valide une trajectoire temporelle discrète `[(t, X_t, Y_t, Z_t), ...]`."""
    if not trajectory:
        raise ValueError("La trajectoire ne peut pas être vide.")

    out: list[ValidatedPoint] = []
    prev_t: float | None = None
    for idx, item in enumerate(trajectory):
        if len(item) != 4:
            raise ValueError(
                f"Chaque point doit avoir 4 éléments (t, X, Y, Z) ; reçu à l'index {idx} : {item!r}."
            )
        t_raw, x_raw, y_raw, z_raw = item
        if not _is_real_number(t_raw):
            raise ValueError(f"Indice temporel t invalide à l'index {idx} : {t_raw!r}.")
        t_val = float(t_raw)
        if not math.isfinite(t_val):
            raise ValueError(f"Indice temporel t non fini à l'index {idx} : {t_raw!r}.")
        if prev_t is not None and t_val < prev_t:
            raise ValueError(
                f"La trajectoire doit être triée chronologiquement (t[{idx}]={t_val} < {prev_t})."
            )
        prev_t = t_val
        vx, vy, vz = validate_base86_point(x_raw, y_raw, z_raw, allow_k1_mesh=allow_k1_mesh)
        out.append((t_val, vx, vy, vz))
    return out


_CENTRES_BLOCK_RE = re.compile(r"def centres\s*:[^\n]*\n(.*?)def centresZ012", re.S)
_CENTRE_ITEM_RE = re.compile(r'\((\d+),\s*"([^"]+)"\)')
_PAIRS_CANON86_BLOCK_RE = re.compile(r"def pairsCanon86\s*:=?\s*[^\n]*\[(.*?)\]\s*\n", re.S)
_PAIR_CANON86_ITEM_RE = re.compile(
    r'⟨(\d+),\s*⟨\(?(-?\d+)\)?,\s*(\d+)⟩,\s*⟨\(?(-?\d+)\)?,\s*(\d+)⟩,\s*"([^"]+)",\s*"([^"]+)",\s*\.canon86,'
)


def _piecewise_antagonist_xy(x: int, y: int) -> tuple[int, int]:
    """Antagoniste involutif exact par morceaux A(x, y) aligné sur Lean 4."""
    if x == 0 or y == 0 or abs(x) == abs(y):
        return (-x, -y)
    sx = 1 if x > 0 else -1
    sy = 1 if y > 0 else -1
    return (-sx * abs(y), -sy * abs(x))


def _hedonic_polarity_p4(x: int, y: int) -> str:
    """Priorité lexicographique de valence sur X (P4)."""
    if x > 0:
        return "POSITIVE"
    if x < 0:
        return "NEGATIVE"
    if y > 0:
        return "POSITIVE"
    if y < 0:
        return "NEGATIVE"
    return "NEUTRE"


def _symmetry_type_xy(x: int, y: int) -> str:
    if x == 0 and y == 0:
        return "CENTRE"
    if x == 0 or y == 0:
        return "AXIAL"
    if abs(x) == abs(y):
        return "DIAGONAL"
    return "LATERAL"


def load_base86_anchors(source_path: Path = DEFAULT_CANON86_SOURCE) -> dict[str, Any]:
    """Charge les 86 ancres canoniques (`CANON86`) depuis `Cartograffect/TaxonomyVoieB246.lean`."""
    path = Path(source_path)
    if not path.is_file():
        raise FileNotFoundError(f"Source CANON86 introuvable : {path}")

    text = path.read_text(encoding="utf-8")
    m_centres = _CENTRES_BLOCK_RE.search(text)
    if not m_centres:
        raise ValueError(f"Bloc `def centres` introuvable dans {path}.")
    m_pairs = _PAIRS_CANON86_BLOCK_RE.search(text)
    if not m_pairs:
        raise ValueError(f"Bloc `def pairsCanon86` introuvable dans {path}.")

    by_coord: dict[tuple[int, int, int], dict[str, Any]] = {}
    by_id: dict[int, dict[str, Any]] = {}
    by_term_norm: dict[str, dict[str, Any]] = {}
    next_id = 1

    def _register(x: int, y: int, z: int, term: str, ant_id: int) -> int:
        nonlocal next_id
        aid = next_id
        next_id += 1
        t_clean = term.strip()
        t_norm = t_clean.lower()
        entry = {
            "ancre_86_id": aid,
            "terme_fr": t_clean,
            "terme_fr_norm": t_norm,
            "coord": (x, y, z),
            "X": x,
            "Y": y,
            "Z": z,
            "type_symetrie": _symmetry_type_xy(x, y),
            "antagoniste_id": ant_id,
            "polarite_hedonique": _hedonic_polarity_p4(x, y),
        }
        by_coord[(x, y, z)] = entry
        by_id[aid] = entry
        by_term_norm[t_norm] = entry
        return aid

    for z_s, lbl in _CENTRE_ITEM_RE.findall(m_centres.group(1)):
        _register(0, 0, int(z_s), lbl, next_id)

    for z_s, xn, xd, yn, yd, la, lb in _PAIR_CANON86_ITEM_RE.findall(m_pairs.group(1)):
        z = int(z_s)
        x = int(xn) // int(xd)
        y = int(yn) // int(yd)
        ax, ay = _piecewise_antagonist_xy(x, y)
        id_a = next_id
        id_b = next_id + 1
        _register(x, y, z, la, id_b)
        _register(ax, ay, z, lb, id_a)

    if len(by_coord) != 86 or set(by_coord.keys()) != BASE86_VALID_COORDS:
        raise ValueError(
            f"Attendu exactement les 86 ancres CANON86, obtenu {len(by_coord)}."
        )
    return {"by_coord": by_coord, "by_id": by_id, "by_term_norm": by_term_norm}


def project_continuous_to_base86(
    x_cont: float,
    y_cont: float,
    z: int,
) -> tuple[int, int, int]:
    """
    Projette un couple continu `(x_cont, y_cont)` et une strate `z ∈ {0..5}` sur
    la coordonnée entière exacte de la Base 86 par répartition proportionnelle
    idempotente (miroir de `apportionRay` / section 5.2 du manuscrit).
    """
    z_int = _as_exact_int(z, "Z")
    if z_int < 0 or z_int > 5:
        raise ValueError(f"Strate Z hors domaine [0..5] : {z_int}.")
    if not (_is_real_number(x_cont) and _is_real_number(y_cont)):
        raise ValueError(f"Valeurs continues invalides : ({x_cont!r}, {y_cont!r}).")
    xf = float(x_cont)
    yf = float(y_cont)
    if not (math.isfinite(xf) and math.isfinite(yf)):
        raise ValueError(f"Valeurs continues non finies : ({x_cont!r}, {y_cont!r}).")

    if z_int == 0:
        return (0, 0, 0)
    if z_int == 1:
        return (0, 0, 1)

    ax_f = abs(xf)
    ay_f = abs(yf)
    if ax_f <= 1e-12 and ay_f <= 1e-12:
        return (0, 0, z_int)

    radius = 2 * z_int - 2
    sx = 1 if xf > 0 else (-1 if xf < 0 else 0)
    sy = 1 if yf > 0 else (-1 if yf < 0 else 0)

    if ay_f <= 1e-12:
        return (sx * radius, 0, z_int)
    if ax_f <= 1e-12:
        return (0, sy * radius, z_int)

    d = z_int - 2
    if abs(ax_f - ay_f) <= 1e-12:
        return (sx * (d + 1), sy * (d + 1), z_int)

    total = ax_f + ay_f
    if ax_f < ay_f:
        ax = max(1, min(d + 1, int(math.floor((radius * ax_f) / total + 0.5))))
        ay = radius - ax
    else:
        ay = max(1, min(d + 1, int(math.floor((radius * ay_f) / total + 0.5))))
        ax = radius - ay
    return (sx * ax, sy * ay, z_int)


def _classify_quadrant(x: float | int, y: float | int) -> str:
    if abs(x) <= 1e-12 and abs(y) <= 1e-12:
        return "CENTRE"
    if x > 0 and y > 0:
        return "Q1"
    if x < 0 and y > 0:
        return "Q2"
    if x < 0 and y < 0:
        return "Q3"
    if x > 0 and y < 0:
        return "Q4"
    return "AXE"


def _classify_position_geometry(x: float | int, y: float | int, z: int) -> str:
    if z <= 1 or (abs(x) <= 1e-12 and abs(y) <= 1e-12):
        return "CENTRE"
    ax = abs(x)
    ay = abs(y)
    if ax <= 1e-12 or ay <= 1e-12:
        return "AXIAL"
    if abs(ax - ay) <= 1e-12:
        return "DIAGONAL"
    return "LATERAL"


def _safe_lag1_autocorr(values: np.ndarray) -> float | None:
    if len(values) < 3:
        return None
    x0 = values[:-1]
    x1 = values[1:]
    c0 = x0 - float(np.mean(x0))
    c1 = x1 - float(np.mean(x1))
    denom = math.sqrt(float(np.sum(c0 * c0)) * float(np.sum(c1 * c1)))
    if denom <= 1e-15:
        return None
    val = float(np.sum(c0 * c1)) / denom
    return max(-1.0, min(1.0, val))


def _safe_median(values: Sequence[float | int]) -> float | None:
    if not values:
        return None
    return float(np.median(np.asarray(values, dtype=float)))


def _ci95_from_samples(samples: Sequence[float]) -> list[float | None]:
    if len(samples) < 20:
        return [None, None]
    arr = np.asarray(samples, dtype=float)
    lo, hi = np.quantile(arr, [0.025, 0.975])
    return [float(lo), float(hi)]


# =============================================================================
# 1. LES 5 INDICATEURS NORMOTHYMIQUES (API PUREMENT FONCTIONNELLE)
# =============================================================================


def compute_dynamic_barycenter(
    trajectory: Sequence[Sequence[Any]],
    *,
    allow_k1_mesh: bool = False,
    _validated: Sequence[ValidatedPoint] | None = None,
) -> dict[str, Any]:
    """
    Indicateur 1 : Barycentre dynamique et dérive L1 vers l'origine.

    Calcule `(mean_X, mean_Y)`, `(mean_X_norm, mean_Y_norm)` et la distance L1
    du barycentre normalisé à l'origine `d_origin = |mean_X_norm| + |mean_Y_norm|`.
    """
    pts = list(_validated) if _validated is not None else validate_trajectory(
        trajectory, allow_k1_mesh=allow_k1_mesh
    )
    xs = np.array([float(p[1]) for p in pts], dtype=float)
    ys = np.array([float(p[2]) for p in pts], dtype=float)
    rs = np.abs(xs) + np.abs(ys)

    x_norm = np.zeros_like(xs)
    y_norm = np.zeros_like(ys)
    per_mask = rs > 1e-12
    if np.any(per_mask):
        x_norm[per_mask] = xs[per_mask] / rs[per_mask]
        y_norm[per_mask] = ys[per_mask] / rs[per_mask]

    mean_x = _clean_zero(float(np.mean(xs)))
    mean_y = _clean_zero(float(np.mean(ys)))
    mean_x_norm = _clean_zero(float(np.mean(x_norm)))
    mean_y_norm = _clean_zero(float(np.mean(y_norm)))
    d_origin = _clean_zero(abs(mean_x_norm) + abs(mean_y_norm))
    drift_l1_raw = _clean_zero(abs(mean_x) + abs(mean_y))

    if np.any(per_mask):
        mxp = _clean_zero(float(np.mean(x_norm[per_mask])))
        myp = _clean_zero(float(np.mean(y_norm[per_mask])))
        d_origin_per: float | None = _clean_zero(abs(mxp) + abs(myp))
    else:
        mxp = None
        myp = None
        d_origin_per = None

    return {
        "n_steps": len(pts),
        "n_peripheral_steps": int(np.sum(per_mask)),
        "mean_X": mean_x,
        "mean_Y": mean_y,
        "mean_X_norm": mean_x_norm,
        "mean_Y_norm": mean_y_norm,
        "d_origin": d_origin,
        "drift_l1_raw": drift_l1_raw,
        "mean_X_norm_peripheral": mxp,
        "mean_Y_norm_peripheral": myp,
        "d_origin_peripheral": d_origin_per,
    }


def compute_quadrant_flexibility(
    trajectory: Sequence[Sequence[Any]],
    *,
    allow_k1_mesh: bool = False,
    _validated: Sequence[ValidatedPoint] | None = None,
) -> dict[str, Any]:
    """
    Indicateur 2 : Couverture et flexibilité quadrantale (`H_quad`) + bascules
    contrôle primaire (Y) / contrôle secondaire (X).
    """
    pts = list(_validated) if _validated is not None else validate_trajectory(
        trajectory, allow_k1_mesh=allow_k1_mesh
    )
    quad_counts = {k: 0 for k in QUAD_KEYS}
    axe_count = 0
    centre_count = 0
    quad_seq: list[str] = []
    dom_seq: list[str] = []

    for _, x, y, _ in pts:
        q = _classify_quadrant(x, y)
        if q in quad_counts:
            quad_counts[q] += 1
            quad_seq.append(q)
        elif q == "AXE":
            axe_count += 1
        else:
            centre_count += 1

        ax = abs(float(x))
        ay = abs(float(y))
        if abs(ax - ay) > 1e-12:
            dom_seq.append("Y" if ay > ax else "X")

    n_quad = sum(quad_counts.values())
    n_peripheral = n_quad + axe_count

    if n_quad > 0:
        freqs = {k: quad_counts[k] / n_quad for k in QUAD_KEYS}
        h_raw = -sum(p * math.log2(p) for p in freqs.values() if p > 0.0)
        h_quad = max(0.0, min(1.0, h_raw / 2.0))
    else:
        freqs = {k: 0.0 for k in QUAD_KEYS}
        h_quad = 0.0

    if n_peripheral > 0:
        per_shares = {k: quad_counts[k] / n_peripheral for k in QUAD_KEYS}
        per_shares["AXE"] = axe_count / n_peripheral
    else:
        per_shares = {k: 0.0 for k in QUAD_KEYS}
        per_shares["AXE"] = 0.0

    changes = [(a, b) for a, b in zip(quad_seq, quad_seq[1:]) if a != b]
    if changes:
        n_q2_q4 = sum(1 for a, b in changes if {a, b} == {"Q2", "Q4"})
        n_q2_to_q4 = sum(1 for a, b in changes if a == "Q2" and b == "Q4")
        taux_q2_q4 = n_q2_q4 / len(changes)
        taux_q2_to_q4 = n_q2_to_q4 / len(changes)
    else:
        n_q2_q4 = 0
        taux_q2_q4 = 0.0
        taux_q2_to_q4 = 0.0

    n_dom_y_trans = sum(1 for a in dom_seq[:-1] if a == "Y")
    n_dom_x_trans = sum(1 for a in dom_seq[:-1] if a == "X")
    n_y_to_x = sum(1 for a, b in zip(dom_seq, dom_seq[1:]) if a == "Y" and b == "X")
    n_x_to_y = sum(1 for a, b in zip(dom_seq, dom_seq[1:]) if a == "X" and b == "Y")

    taux_y_to_x = (n_y_to_x / n_dom_y_trans) if n_dom_y_trans > 0 else 0.0
    taux_x_to_y = (n_x_to_y / n_dom_x_trans) if n_dom_x_trans > 0 else 0.0

    n_dom_x_tot = sum(1 for d in dom_seq if d == "X")
    n_dom_y_tot = sum(1 for d in dom_seq if d == "Y")
    max_xy = max(n_dom_x_tot, n_dom_y_tot)
    ratio_xy = (min(n_dom_x_tot, n_dom_y_tot) / max_xy) if max_xy > 0 else 0.0

    return {
        "H_quad": float(h_quad),
        "frequences_quadrants": freqs,
        "frequences_quadrants_labels": {QUAD_DISPLAY_LABELS[k]: freqs[k] for k in QUAD_KEYS},
        "repartition_peripherie": per_shares,
        "comptages_quadrants": quad_counts,
        "n_quad_steps": n_quad,
        "n_axe_steps": axe_count,
        "n_centre_steps": centre_count,
        "n_quad_transitions": len(changes),
        "n_transitions_Q2_Q4": n_q2_q4,
        "taux_transitions_Q2_Q4": float(taux_q2_q4),
        "taux_transitions_Q2_vers_Q4": float(taux_q2_to_q4),
        "taux_transitions_Y_vers_X": float(taux_y_to_x),
        "taux_transitions_X_vers_Y": float(taux_x_to_y),
        "ratio_equilibre_X_Y": float(ratio_xy),
    }


def compute_allostatic_dissipation(
    trajectory: Sequence[Sequence[Any]],
    *,
    allow_k1_mesh: bool = False,
    _validated: Sequence[ValidatedPoint] | None = None,
) -> dict[str, Any]:
    """
    Indicateur 3 : Taux de dissipation allostatique (`tau_dissipation`).

    Après chaque excursion entrant en `Z >= 3`, mesure la durée médiane (en pas
    de temps) jusqu'au retour au Point de Veille `(0, 0, 0)`, en distinguant
    la phase de contraction vers `(0, 0, Z >= 3)` et la redescente séquentielle
    canonique (section 6.3), ainsi que le taux de résorption complète.
    Les excursions encore actives en fin de fenêtre sont censurées à droite
    dans `tau_dissipation` afin d'éviter tout biais de sélection sur les profils
    verrouillés ; `tau_dissipation_resolved` donne la médiane stricte sur les
    excursions résolues.
    """
    pts = list(_validated) if _validated is not None else validate_trajectory(
        trajectory, allow_k1_mesh=allow_k1_mesh
    )
    n = len(pts)

    all_durations: list[int] = []
    resolved_durations: list[int] = []
    contraction_durations: list[int] = []
    descent_durations: list[int] = []
    n_canonical = 0
    n_censored = 0

    i = 0
    while i < n:
        _, _, _, z_i = pts[i]
        if z_i < 3:
            i += 1
            continue

        t_enter = i
        t_veille: int | None = None
        for j in range(i + 1, n):
            _, xj, yj, zj = pts[j]
            if abs(xj) <= 1e-12 and abs(yj) <= 1e-12 and zj == 0:
                t_veille = j
                break

        if t_veille is None:
            n_censored += 1
            all_durations.append((n - 1) - t_enter)
            break

        dur = t_veille - t_enter
        all_durations.append(dur)
        resolved_durations.append(dur)

        first_center_z3: int | None = None
        last_center_z3: int | None = None
        for k in range(t_enter, t_veille):
            _, xk, yk, zk = pts[k]
            if abs(xk) <= 1e-12 and abs(yk) <= 1e-12 and zk >= 3:
                if first_center_z3 is None:
                    first_center_z3 = k
                last_center_z3 = k

        if first_center_z3 is not None and last_center_z3 is not None:
            contraction_durations.append(first_center_z3 - t_enter)
            descent_durations.append(t_veille - last_center_z3)

            canonical = True
            for k in range(last_center_z3, t_veille):
                _, xk, yk, zk = pts[k]
                _, _, _, z_next = pts[k + 1]
                if abs(xk) > 1e-12 or abs(yk) > 1e-12:
                    canonical = False
                    break
                if zk == 1:
                    canonical = False
                    break
                if zk >= 3 and z_next - zk not in (0, -1):
                    canonical = False
                    break
                if zk == 2 and z_next not in (2, 0):
                    canonical = False
                    break
            if canonical:
                n_canonical += 1

        i = t_veille + 1

    n_exc = len(all_durations)
    n_res = len(resolved_durations)
    tau_diss = float(np.median(np.asarray(all_durations, dtype=float))) if n_exc > 0 else 0.0
    tau_res = _safe_median(resolved_durations)
    tau_contr = _safe_median(contraction_durations)
    tau_desc = _safe_median(descent_durations)
    taux_resorption = (n_res / n_exc) if n_exc > 0 else None
    taux_canon = (n_canonical / n_res) if n_res > 0 else None

    return {
        "tau_dissipation": tau_diss,
        "tau_dissipation_resolved": tau_res,
        "tau_contraction_median": tau_contr,
        "tau_descent_median": tau_desc,
        "taux_resorption_complete": taux_resorption,
        "taux_dissipation_graduelle_canonique": taux_canon,
        "n_excursions": n_exc,
        "n_resolved": n_res,
        "n_censored": n_censored,
        "excursion_durations": all_durations,
    }


def compute_hierarchical_inertia(
    trajectory: Sequence[Sequence[Any]],
    *,
    seuil_verrouillage_z5: float = 0.25,
    allow_k1_mesh: bool = False,
    _validated: Sequence[ValidatedPoint] | None = None,
) -> dict[str, Any]:
    """
    Indicateur 4 : Inertie hiérarchique par strate (`inertia_by_Z`).

    Calcule les autocorrélations de lag-1 (`r1_X`, `r1_Y`, `r1_Z`), la durée
    moyenne de séjour consécutif par strate `Z ∈ {2, 3, 4, 5}`, et vérifie le
    gradient hiérarchique attendu `sejour_Z3 < sejour_Z4 < sejour_Z5` sans
    verrouillage permanent (`taux_verrouillage_Z5 < seuil_verrouillage_z5`).
    """
    pts = list(_validated) if _validated is not None else validate_trajectory(
        trajectory, allow_k1_mesh=allow_k1_mesh
    )
    n = len(pts)

    xs = np.array([float(p[1]) for p in pts], dtype=float)
    ys = np.array([float(p[2]) for p in pts], dtype=float)
    zs = np.array([int(p[3]) for p in pts], dtype=int)
    rs = np.abs(xs) + np.abs(ys)
    x_norm = np.zeros_like(xs)
    y_norm = np.zeros_like(ys)
    mask = rs > 1e-12
    if np.any(mask):
        x_norm[mask] = xs[mask] / rs[mask]
        y_norm[mask] = ys[mask] / rs[mask]

    runs_by_z: dict[int, list[int]] = {z: [] for z in range(6)}
    cur_z = int(zs[0])
    cur_len = 1
    for z_val in zs[1:]:
        zi = int(z_val)
        if zi == cur_z:
            cur_len += 1
        else:
            runs_by_z[cur_z].append(cur_len)
            cur_z = zi
            cur_len = 1
    runs_by_z[cur_z].append(cur_len)

    sejour_par_z: dict[int, float] = {}
    sejour_si_visite: dict[int, float | None] = {}
    occupation_par_z: dict[int, float] = {}
    max_run_par_z: dict[int, int] = {}
    n_runs_par_z: dict[int, int] = {}

    for z in range(6):
        runs = runs_by_z[z]
        n_runs_par_z[z] = len(runs)
        occupation_par_z[z] = float(np.sum(zs == z)) / n
        if runs:
            mean_run = float(sum(runs) / len(runs))
            sejour_par_z[z] = mean_run
            sejour_si_visite[z] = mean_run
            max_run_par_z[z] = max(runs)
        else:
            sejour_par_z[z] = 0.0
            sejour_si_visite[z] = None
            max_run_par_z[z] = 0

    taux_verrouillage_z5 = max_run_par_z[5] / n
    gradient_strict = bool(
        n_runs_par_z[3] > 0
        and n_runs_par_z[4] > 0
        and n_runs_par_z[5] > 0
        and sejour_par_z[3] < sejour_par_z[4] < sejour_par_z[5]
    )
    sans_verrouillage = bool(taux_verrouillage_z5 < seuil_verrouillage_z5)
    gradient_valide = bool(gradient_strict and sans_verrouillage)

    return {
        "r1_X": _safe_lag1_autocorr(xs),
        "r1_Y": _safe_lag1_autocorr(ys),
        "r1_Z": _safe_lag1_autocorr(zs.astype(float)),
        "r1_X_norm": _safe_lag1_autocorr(x_norm),
        "r1_Y_norm": _safe_lag1_autocorr(y_norm),
        "inertia_by_Z": {z: sejour_par_z[z] for z in (2, 3, 4, 5)},
        "sejour_par_Z": sejour_par_z,
        "sejour_par_Z_si_visite": sejour_si_visite,
        "occupation_par_Z": occupation_par_z,
        "max_run_par_Z": max_run_par_z,
        "n_runs_par_Z": n_runs_par_z,
        "inertia_Z5": sejour_par_z[5],
        "taux_verrouillage_Z5": float(taux_verrouillage_z5),
        "seuil_verrouillage_Z5": float(seuil_verrouillage_z5),
        "gradient_hierarchique_strict": gradient_strict,
        "sans_verrouillage_Z5": sans_verrouillage,
        "gradient_hierarchique_valide": gradient_valide,
    }


def compute_axial_instability(
    trajectory: Sequence[Sequence[Any]],
    *,
    allow_k1_mesh: bool = False,
    _validated: Sequence[ValidatedPoint] | None = None,
) -> dict[str, Any]:
    """
    Indicateur 5 : Dynamique axiale -> diagonale (`axial_instability_index`).

    Compare la durée médiane de résidence sur positions axiales (`X=0` ou
    `Y=0`, `Z >= 2`) et sur positions diagonales (`|X|=|Y| > 0`), ainsi que le
    ratio `P(axiale -> diagonale) / P(diagonale -> axiale)` avec lissage de
    Jeffreys (alpha = 0.5) et ventilation Charge négative vs Décharge positive (P2).
    """
    pts = list(_validated) if _validated is not None else validate_trajectory(
        trajectory, allow_k1_mesh=allow_k1_mesh
    )
    n = len(pts)

    classes = [_classify_position_geometry(p[1], p[2], p[3]) for p in pts]
    axial_subtypes: list[str] = []
    for (_, x, y, z), cls in zip(pts, classes):
        if cls != "AXIAL":
            axial_subtypes.append("NONE")
        elif x < 0 or y < 0:
            axial_subtypes.append("AXIAL_NEG")
        else:
            axial_subtypes.append("AXIAL_POS")

    axial_runs: list[int] = []
    diag_runs: list[int] = []
    idx = 0
    while idx < n:
        c = classes[idx]
        j = idx + 1
        while j < n and classes[j] == c:
            j += 1
        run_len = j - idx
        if c == "AXIAL":
            axial_runs.append(run_len)
        elif c == "DIAGONAL":
            diag_runs.append(run_len)
        idx = j

    med_ax = float(np.median(np.asarray(axial_runs, dtype=float))) if axial_runs else 0.0
    med_diag = float(np.median(np.asarray(diag_runs, dtype=float))) if diag_runs else 0.0
    mean_ax = float(sum(axial_runs) / len(axial_runs)) if axial_runs else 0.0
    mean_diag = float(sum(diag_runs) / len(diag_runs)) if diag_runs else 0.0

    # Précalcul pour chaque indice non-LATERAL suivant (résolution des arêtes L1 en Z >= 3)
    next_non_lat = ["END"] * n
    cur_target = "END"
    for idx in range(n - 1, -1, -1):
        next_non_lat[idx] = cur_target
        if classes[idx] != "LATERAL":
            cur_target = classes[idx]

    n_ax_trans = 0
    n_ax_to_diag = 0
    n_ax_to_ax = 0
    n_ax_to_center = 0
    n_diag_trans = 0
    n_diag_to_ax = 0
    n_diag_to_diag = 0
    n_diag_to_center = 0

    n_ax_neg = 0
    n_ax_neg_diag = 0
    n_ax_neg_center = 0
    n_ax_pos = 0
    n_ax_pos_diag = 0
    n_ax_pos_center = 0

    for t in range(n - 1):
        c_cur = classes[t]
        c_nxt = classes[t + 1] if classes[t + 1] != "LATERAL" else next_non_lat[t]
        if c_nxt == "END":
            continue

        if c_cur == "AXIAL":
            n_ax_trans += 1
            if c_nxt == "DIAGONAL":
                n_ax_to_diag += 1
            elif c_nxt == "AXIAL":
                n_ax_to_ax += 1
            elif c_nxt == "CENTRE":
                n_ax_to_center += 1

            sub = axial_subtypes[t]
            if sub == "AXIAL_NEG":
                n_ax_neg += 1
                if c_nxt == "DIAGONAL":
                    n_ax_neg_diag += 1
                elif c_nxt == "CENTRE":
                    n_ax_neg_center += 1
            elif sub == "AXIAL_POS":
                n_ax_pos += 1
                if c_nxt == "DIAGONAL":
                    n_ax_pos_diag += 1
                elif c_nxt == "CENTRE":
                    n_ax_pos_center += 1

        elif c_cur == "DIAGONAL":
            n_diag_trans += 1
            if c_nxt == "AXIAL":
                n_diag_to_ax += 1
            elif c_nxt == "DIAGONAL":
                n_diag_to_diag += 1
            elif c_nxt == "CENTRE":
                n_diag_to_center += 1

    p_ax_diag_raw = (n_ax_to_diag / n_ax_trans) if n_ax_trans > 0 else None
    p_diag_ax_raw = (n_diag_to_ax / n_diag_trans) if n_diag_trans > 0 else None

    p_ax_diag_smooth = (n_ax_to_diag + 0.5) / (n_ax_trans + 1.0)
    p_diag_ax_smooth = (n_diag_to_ax + 0.5) / (n_diag_trans + 1.0)
    axial_instability_index = p_ax_diag_smooth / p_diag_ax_smooth

    return {
        "median_residence_axial": med_ax,
        "median_residence_diagonal": med_diag,
        "mean_residence_axial": mean_ax,
        "mean_residence_diagonal": mean_diag,
        "p_axial_to_diag": float(p_ax_diag_smooth),
        "p_diag_to_axial": float(p_diag_ax_smooth),
        "p_axial_to_diag_raw": p_ax_diag_raw,
        "p_diag_to_axial_raw": p_diag_ax_raw,
        "axial_instability_index": float(axial_instability_index),
        "p_axial_neg_to_diag": (n_ax_neg_diag / n_ax_neg) if n_ax_neg > 0 else None,
        "p_axial_pos_to_diag": (n_ax_pos_diag / n_ax_pos) if n_ax_pos > 0 else None,
        "p_axial_neg_to_center": (n_ax_neg_center / n_ax_neg) if n_ax_neg > 0 else None,
        "p_axial_pos_to_center": (n_ax_pos_center / n_ax_pos) if n_ax_pos > 0 else None,
        "n_axial_steps": sum(1 for c in classes if c == "AXIAL"),
        "n_diagonal_steps": sum(1 for c in classes if c == "DIAGONAL"),
        "n_lateral_steps": sum(1 for c in classes if c == "LATERAL"),
        "n_axial_transitions": n_ax_trans,
        "n_diagonal_transitions": n_diag_trans,
    }


def _compute_all_five_point_estimates(
    pts: Sequence[ValidatedPoint],
    *,
    seuil_verrouillage_z5: float = 0.25,
) -> dict[str, Any]:
    return {
        "barycenter": compute_dynamic_barycenter(pts, _validated=pts),
        "quadrant_flexibility": compute_quadrant_flexibility(pts, _validated=pts),
        "allostatic_dissipation": compute_allostatic_dissipation(pts, _validated=pts),
        "hierarchical_inertia": compute_hierarchical_inertia(
            pts, seuil_verrouillage_z5=seuil_verrouillage_z5, _validated=pts
        ),
        "axial_instability": compute_axial_instability(pts, _validated=pts),
    }


def compute_normothymie_indicators(
    trajectory: Sequence[Sequence[Any]],
    *,
    n_bootstrap: int = 500,
    block_size: int | None = None,
    seed: int = 42,
    compute_bootstrap: bool = True,
    seuil_verrouillage_z5: float = 0.25,
    allow_k1_mesh: bool = False,
) -> dict[str, Any]:
    """
    Calcule les 5 indicateurs normothymiques et leurs intervalles de confiance
    bootstrap par blocs mobiles sur une trajectoire temporelle discrète.
    """
    pts = validate_trajectory(trajectory, allow_k1_mesh=allow_k1_mesh)
    n = len(pts)
    point_est = _compute_all_five_point_estimates(
        pts, seuil_verrouillage_z5=seuil_verrouillage_z5
    )

    ci_keys: dict[str, list[float]] = {
        "d_origin": [],
        "mean_X": [],
        "mean_Y": [],
        "mean_X_norm": [],
        "mean_Y_norm": [],
        "H_quad": [],
        "taux_transitions_Q2_Q4": [],
        "taux_transitions_Y_vers_X": [],
        "tau_dissipation": [],
        "r1_X": [],
        "r1_Y": [],
        "r1_Z": [],
        "inertia_Z5": [],
        "taux_verrouillage_Z5": [],
        "axial_instability_index": [],
        "median_residence_axial": [],
        "median_residence_diagonal": [],
    }

    used_block_size: int | None = None
    if compute_bootstrap and n >= 6 and n_bootstrap >= 20:
        b_len = block_size if block_size is not None else max(4, min(10, n // 5))
        b_len = max(2, min(b_len, n))
        used_block_size = b_len
        n_starts = n - b_len + 1
        n_blocks = int(math.ceil(n / b_len))
        rng = np.random.default_rng(seed)

        exc_durs = point_est["allostatic_dissipation"]["excursion_durations"]
        exc_arr = np.asarray(exc_durs, dtype=float) if len(exc_durs) >= 2 else None

        for _ in range(n_bootstrap):
            starts = rng.integers(0, n_starts, size=n_blocks)
            boot_pts: list[ValidatedPoint] = []
            t_cur = 0.0
            for st in starts:
                for offset in range(b_len):
                    _, bx, by, bz = pts[int(st) + offset]
                    boot_pts.append((t_cur, bx, by, bz))
                    t_cur += 1.0
                    if len(boot_pts) >= n:
                        break
                if len(boot_pts) >= n:
                    break

            b_res = _compute_all_five_point_estimates(
                boot_pts, seuil_verrouillage_z5=seuil_verrouillage_z5
            )
            b1 = b_res["barycenter"]
            b2 = b_res["quadrant_flexibility"]
            b4 = b_res["hierarchical_inertia"]
            b5 = b_res["axial_instability"]

            ci_keys["d_origin"].append(float(b1["d_origin"]))
            ci_keys["mean_X"].append(float(b1["mean_X"]))
            ci_keys["mean_Y"].append(float(b1["mean_Y"]))
            ci_keys["mean_X_norm"].append(float(b1["mean_X_norm"]))
            ci_keys["mean_Y_norm"].append(float(b1["mean_Y_norm"]))
            ci_keys["H_quad"].append(float(b2["H_quad"]))
            ci_keys["taux_transitions_Q2_Q4"].append(float(b2["taux_transitions_Q2_Q4"]))
            ci_keys["taux_transitions_Y_vers_X"].append(float(b2["taux_transitions_Y_vers_X"]))
            if b4["r1_X"] is not None:
                ci_keys["r1_X"].append(float(b4["r1_X"]))
            if b4["r1_Y"] is not None:
                ci_keys["r1_Y"].append(float(b4["r1_Y"]))
            if b4["r1_Z"] is not None:
                ci_keys["r1_Z"].append(float(b4["r1_Z"]))
            ci_keys["inertia_Z5"].append(float(b4["inertia_Z5"]))
            ci_keys["taux_verrouillage_Z5"].append(float(b4["taux_verrouillage_Z5"]))
            ci_keys["axial_instability_index"].append(float(b5["axial_instability_index"]))
            ci_keys["median_residence_axial"].append(float(b5["median_residence_axial"]))
            ci_keys["median_residence_diagonal"].append(float(b5["median_residence_diagonal"]))

            if exc_arr is not None:
                idx_e = rng.integers(0, len(exc_arr), size=len(exc_arr))
                ci_keys["tau_dissipation"].append(float(np.median(exc_arr[idx_e])))

    bootstrap_ci95 = {k: _ci95_from_samples(v) for k, v in ci_keys.items()}

    return {
        "n_steps": n,
        "geometrie": "maillage_k1_L1" if allow_k1_mesh else "base86_pure_L1",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        **point_est,
        "bootstrap": {
            "enabled": bool(compute_bootstrap and n >= 6 and n_bootstrap >= 20),
            "n_bootstrap": int(n_bootstrap) if compute_bootstrap else 0,
            "block_size": used_block_size,
            "seed": int(seed),
            "ci95": bootstrap_ci95,
        },
    }


def normothymic_profile_summary(
    trajectory: Sequence[Sequence[Any]],
    *,
    n_bootstrap: int = 500,
    block_size: int | None = None,
    seed: int = 42,
    compute_bootstrap: bool = True,
    seuil_verrouillage_z5: float = 0.25,
    allow_k1_mesh: bool = False,
) -> dict[str, Any]:
    """
    Indicateur composite descriptif (`normothymic_profile_summary`).

    Restitue un vecteur structuré des 5 indicateurs normothymiques et de leurs
    intervalles de confiance bootstrap, sans jamais produire de score diagnostique
    ni d'étiquette nosographique clinique.
    """
    full = compute_normothymie_indicators(
        trajectory,
        n_bootstrap=n_bootstrap,
        block_size=block_size,
        seed=seed,
        compute_bootstrap=compute_bootstrap,
        seuil_verrouillage_z5=seuil_verrouillage_z5,
        allow_k1_mesh=allow_k1_mesh,
    )
    ci = full["bootstrap"]["ci95"]
    b1 = full["barycenter"]
    b2 = full["quadrant_flexibility"]
    b3 = full["allostatic_dissipation"]
    b4 = full["hierarchical_inertia"]
    b5 = full["axial_instability"]

    return {
        "schema": "cartograffect.normothymic_profile_summary.v1",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        "geometrie": full["geometrie"],
        "n_steps": full["n_steps"],
        "vecteur_5_indicateurs": {
            "1_barycentre_derive": {
                "mean_X": b1["mean_X"],
                "mean_Y": b1["mean_Y"],
                "mean_X_norm": b1["mean_X_norm"],
                "mean_Y_norm": b1["mean_Y_norm"],
                "d_origin": b1["d_origin"],
                "d_origin_ci95": ci["d_origin"],
            },
            "2_flexibilite_quadrantale": {
                "H_quad": b2["H_quad"],
                "H_quad_ci95": ci["H_quad"],
                "frequences_quadrants": b2["frequences_quadrants"],
                "taux_transitions_Q2_Q4": b2["taux_transitions_Q2_Q4"],
                "taux_transitions_Q2_Q4_ci95": ci["taux_transitions_Q2_Q4"],
                "taux_transitions_Y_vers_X": b2["taux_transitions_Y_vers_X"],
                "taux_transitions_Y_vers_X_ci95": ci["taux_transitions_Y_vers_X"],
            },
            "3_dissipation_allostatique": {
                "tau_dissipation": b3["tau_dissipation"],
                "tau_dissipation_ci95": ci["tau_dissipation"],
                "tau_dissipation_resolved": b3["tau_dissipation_resolved"],
                "taux_resorption_complete": b3["taux_resorption_complete"],
                "taux_dissipation_graduelle_canonique": b3["taux_dissipation_graduelle_canonique"],
                "n_excursions": b3["n_excursions"],
            },
            "4_inertie_hierarchique": {
                "r1_X": b4["r1_X"],
                "r1_Y": b4["r1_Y"],
                "r1_Z": b4["r1_Z"],
                "inertia_by_Z": b4["inertia_by_Z"],
                "inertia_Z5": b4["inertia_Z5"],
                "inertia_Z5_ci95": ci["inertia_Z5"],
                "taux_verrouillage_Z5": b4["taux_verrouillage_Z5"],
                "gradient_hierarchique_valide": b4["gradient_hierarchique_valide"],
            },
            "5_dynamique_axiale_diagonale": {
                "median_residence_axial": b5["median_residence_axial"],
                "median_residence_diagonal": b5["median_residence_diagonal"],
                "p_axial_to_diag": b5["p_axial_to_diag"],
                "p_diag_to_axial": b5["p_diag_to_axial"],
                "axial_instability_index": b5["axial_instability_index"],
                "axial_instability_index_ci95": ci["axial_instability_index"],
            },
        },
        "details": full,
    }


@dataclass(frozen=True)
class NormothymieMetrics:
    """Façade purement fonctionnelle et immuable pour les 5 indicateurs normothymiques."""

    allow_k1_mesh: bool = False
    seuil_verrouillage_z5: float = 0.25
    n_bootstrap: int = 500
    seed: int = 42

    def barycenter(self, trajectory: Sequence[Sequence[Any]]) -> dict[str, Any]:
        return compute_dynamic_barycenter(trajectory, allow_k1_mesh=self.allow_k1_mesh)

    def quadrant_flexibility(self, trajectory: Sequence[Sequence[Any]]) -> dict[str, Any]:
        return compute_quadrant_flexibility(trajectory, allow_k1_mesh=self.allow_k1_mesh)

    def allostatic_dissipation(self, trajectory: Sequence[Sequence[Any]]) -> dict[str, Any]:
        return compute_allostatic_dissipation(trajectory, allow_k1_mesh=self.allow_k1_mesh)

    def hierarchical_inertia(self, trajectory: Sequence[Sequence[Any]]) -> dict[str, Any]:
        return compute_hierarchical_inertia(
            trajectory,
            seuil_verrouillage_z5=self.seuil_verrouillage_z5,
            allow_k1_mesh=self.allow_k1_mesh,
        )

    def axial_instability(self, trajectory: Sequence[Sequence[Any]]) -> dict[str, Any]:
        return compute_axial_instability(trajectory, allow_k1_mesh=self.allow_k1_mesh)

    def analyze(
        self,
        trajectory: Sequence[Sequence[Any]],
        *,
        compute_bootstrap: bool = True,
        block_size: int | None = None,
    ) -> dict[str, Any]:
        return compute_normothymie_indicators(
            trajectory,
            n_bootstrap=self.n_bootstrap,
            block_size=block_size,
            seed=self.seed,
            compute_bootstrap=compute_bootstrap,
            seuil_verrouillage_z5=self.seuil_verrouillage_z5,
            allow_k1_mesh=self.allow_k1_mesh,
        )

    def summary(
        self,
        trajectory: Sequence[Sequence[Any]],
        *,
        compute_bootstrap: bool = True,
        block_size: int | None = None,
    ) -> dict[str, Any]:
        return normothymic_profile_summary(
            trajectory,
            n_bootstrap=self.n_bootstrap,
            block_size=block_size,
            seed=self.seed,
            compute_bootstrap=compute_bootstrap,
            seuil_verrouillage_z5=self.seuil_verrouillage_z5,
            allow_k1_mesh=self.allow_k1_mesh,
        )


# =============================================================================
# 2. CONVERSION ESM -> BASE 86 (PROTOCOLE NON CIRCULAIRE)
# =============================================================================


def _parse_esm_axis(raw: Any, axis_name: str) -> tuple[float, bool]:
    """Analyse une valeur ESM de gradient continu (`-3..+3` ou `NS` non saillant)."""
    if raw is None:
        raise ValueError(f"Valeur manquante inattendue pour {axis_name} (utiliser 'NS' si non saillant).")
    txt = str(raw).strip()
    if txt == "" or txt.upper() == "NA":
        raise ValueError(f"Valeur vide/NA inattendue pour {axis_name} (utiliser 'NS' si non saillant).")
    if txt.upper() == "NS":
        return 0.0, True
    val = float(txt)
    if not math.isfinite(val) or val < -3.0 - 1e-9 or val > 3.0 + 1e-9:
        raise ValueError(f"{axis_name} hors plage [-3, +3] : {val}.")
    return val, False


def _parse_esm_z(raw: Any) -> int | None:
    if raw is None:
        return None
    txt = str(raw).strip().upper()
    if txt in ("", "NA", "NONE"):
        return None
    if txt.startswith("Z"):
        txt = txt[1:]
    z_val = int(txt)
    if z_val < 0 or z_val > 5:
        raise ValueError(f"horizon_objet_Z hors [Z0..Z5] : {raw!r}.")
    return z_val


def _read_esm_rows(csv_source: str | Path | Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if isinstance(csv_source, (str, Path)):
        path = Path(csv_source)
        if not path.is_file():
            raise FileNotFoundError(f"Fichier ESM introuvable : {path}")
        raw_text = path.read_text(encoding="utf-8-sig")
        lines = [ln for ln in raw_text.splitlines() if ln.strip()]
        if not lines:
            raise ValueError(f"Fichier ESM vide : {path}")
        first = lines[0]
        delimiter = ";" if first.count(";") > first.count(",") else ","
        reader = csv.DictReader(lines, delimiter=delimiter)
        if reader.fieldnames is None:
            raise ValueError(f"En-tête CSV manquant dans {path}")
        missing = [c for c in ESM_REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"Colonnes ESM manquantes dans {path} : {missing}")
        return [dict(r) for r in reader]

    rows = [dict(r) for r in csv_source]
    if not rows:
        raise ValueError("La séquence d'observations ESM est vide.")
    for col in ESM_REQUIRED_COLUMNS:
        if col not in rows[0]:
            raise ValueError(f"Colonne ESM manquante : {col}")
    return rows


def map_esm_to_base86(
    csv_source: str | Path | Sequence[Mapping[str, Any]],
    *,
    base86_xlsx: Path | None = DEFAULT_BASE86_XLSX,
    group_by_participant: bool = True,
    return_metadata: bool = False,
) -> Any:
    """
    Convertit un fichier CSV (ou une liste de dictionnaires) conforme au gabarit
    ESM (`esm_normothymie_template.csv`) en trajectoires `[(t, X_t, Y_t, Z_t), ...]`
    validées sur la géométrie Base 86 et directement consommables par
    `normothymie_metrics.py`.

    La projection repose uniquement sur `(revisabilite_X_cont, controllabilite_Y_cont,
    horizon_objet_Z)` via `project_continuous_to_base86`, de manière non circulaire
    vis-à-vis de `terme_choisi_base86` et de `intensite_subjective`.
    """
    rows = _read_esm_rows(csv_source)
    anchors_info: dict[str, Any] | None = None
    if base86_xlsx is not None and Path(base86_xlsx).is_file():
        anchors_info = load_base86_anchors(Path(base86_xlsx))

    grouped_obs: dict[str, list[dict[str, Any]]] = {}
    n_missed = 0

    for row in rows:
        pid = str(row["participant_id"]).strip()
        if not pid:
            raise ValueError("participant_id vide dans les données ESM.")
        z_val = _parse_esm_z(row.get("horizon_objet_Z"))
        if z_val is None:
            n_missed += 1
            continue

        x_cont, x_ns = _parse_esm_axis(row.get("revisabilite_X_cont"), "revisabilite_X_cont")
        y_cont, y_ns = _parse_esm_axis(row.get("controllabilite_Y_cont"), "controllabilite_Y_cont")
        x86, y86, z86 = project_continuous_to_base86(x_cont, y_cont, z_val)
        validate_base86_point(x86, y86, z86, allow_k1_mesh=False)

        raw_int = str(row.get("intensite_subjective") or "").strip()
        intensite = (
            float(raw_int)
            if raw_int != "" and raw_int.upper() not in ("NA", "NS")
            else None
        )
        terme = str(row.get("terme_choisi_base86") or "").strip()

        grouped_obs.setdefault(pid, []).append({
            "timestamp": str(row["signal_timestamp"]).strip(),
            "coord": (x86, y86, z86),
            "x_ns": x_ns,
            "y_ns": y_ns,
            "intensite": intensite,
            "terme_choisi": terme,
            "contexte_code": str(row.get("contexte_code") or "").strip(),
        })

    if not grouped_obs:
        raise ValueError("Aucune observation ESM exploitable après filtrage des signaux manqués.")

    trajectories: dict[str, list[tuple[int, int, int, int]]] = {}
    participant_meta: dict[str, dict[str, Any]] = {}

    for pid, obs_list in grouped_obs.items():
        obs_sorted = sorted(obs_list, key=lambda o: o["timestamp"])
        traj: list[tuple[int, int, int, int]] = []
        n_exact_term = 0
        n_term_checked = 0
        zs_int: list[float] = []
        intens_vals: list[float] = []

        for t_idx, obs in enumerate(obs_sorted):
            x86, y86, z86 = obs["coord"]
            traj.append((t_idx, x86, y86, z86))
            if anchors_info is not None and obs["terme_choisi"]:
                t_norm = obs["terme_choisi"].lower()
                if t_norm in anchors_info["by_term_norm"]:
                    n_term_checked += 1
                    if anchors_info["by_term_norm"][t_norm]["coord"] == (x86, y86, z86):
                        n_exact_term += 1
            if obs["intensite"] is not None:
                zs_int.append(float(z86))
                intens_vals.append(float(obs["intensite"]))

        validate_trajectory(traj, allow_k1_mesh=False)
        trajectories[pid] = traj

        corr_z_int: float | None = None
        if len(zs_int) >= 3:
            z_arr = np.asarray(zs_int, dtype=float)
            i_arr = np.asarray(intens_vals, dtype=float)
            zc = z_arr - float(np.mean(z_arr))
            ic = i_arr - float(np.mean(i_arr))
            denom = math.sqrt(float(np.sum(zc * zc)) * float(np.sum(ic * ic)))
            if denom > 1e-15:
                corr_z_int = float(np.sum(zc * ic)) / denom

        participant_meta[pid] = {
            "n_observations": len(traj),
            "n_non_saillant_X": sum(1 for o in obs_sorted if o["x_ns"]),
            "n_non_saillant_Y": sum(1 for o in obs_sorted if o["y_ns"]),
            "n_termes_reconnus_base86": n_term_checked,
            "concordance_projection_terme": (
                (n_exact_term / n_term_checked) if n_term_checked > 0 else None
            ),
            "corr_Z_intensite_subjective": corr_z_int,
        }

    result: Any
    if group_by_participant:
        result = trajectories
    else:
        if len(trajectories) != 1:
            raise ValueError(
                "group_by_participant=False requiert exactement 1 participant "
                f"(trouvé : {list(trajectories.keys())})."
            )
        result = next(iter(trajectories.values()))

    if return_metadata:
        meta = {
            "n_participants": len(trajectories),
            "n_missed_signals": n_missed,
            "participants": participant_meta,
        }
        return result, meta
    return result
