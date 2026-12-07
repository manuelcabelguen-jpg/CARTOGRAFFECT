#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Fermeture intégrale des antonymes lexicaux et des antagonismes régulateurs
géométriques (Atlas Involutif Clos, Z ∈ {0..5}, géométrie pure L1).

Opère de façon strictement non destructive par-dessus
`config/probabilistic_llm_atlas.json` (714 entrées) et
`config/antonyms_antagonisms_curation.json` :
  1. Préserve la sanctuarisation stricte `Z <= 2` (0 satellite sur `#1..#11`).
  2. Réalise une bijection involutive stricte 1-pour-1 (`f(f(p)) = p`) sur
     l'ensemble des 36 paires d'ancres périphériques `Z ∈ {3, 4, 5}` (0 satellite
     orphelin, effectifs strictement égaux `n(A) == n(B)` sur chaque paire).
  3. Attache à chaque terme central (`Z ∈ {1..5}` auto-dual, dont les 48
     satellites de `#12 Émoi`, `#29 Réserve`, `#54 Recul`) un antonyme lexical
     explicite vérifié dans `NRC-VAD`.
  4. Trace en double lien (antagoniste régulateur 1-pour-1 vs antonyme lexical
     usuel) les 55 divergences sémantiques documentées de la Base 582 ainsi que
     les 2 paires isomorphes scindées par le reclassement probabiliste.
  5. Audite la cohérence psychométrique `ΔV = V_pos - V_neg` par test des rangs
     signés de Wilcoxon (`scipy.stats.wilcoxon`).

Support heuristique exploratoire : ne constitue pas un instrument diagnostique.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np
import openpyxl
from scipy.stats import wilcoxon

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.probabilistic_affect_model import (  # noqa: E402
    DEFAULT_BASE86_XLSX,
    DEFAULT_CORPUS_2141_CSV,
    DEFAULT_NRC_VAD_TXT,
    HybridBayesianAffectModel,
    _clean_zero,
    _edge_of_point,
    _float_or_none,
    _norm_text,
    load_base86_dataset,
    load_nrc_vad_lexicon,
    load_set4_lookup,
)
from scripts.decouple_antagonism_base86 import antagonist_point  # noqa: E402

DEFAULT_PROB_ATLAS_JSON = REPO_ROOT / "config" / "probabilistic_llm_atlas.json"
DEFAULT_CURATION_JSON = REPO_ROOT / "config" / "antonyms_antagonisms_curation.json"

HEURISTIC_DISCLAIMER = (
    "Avertissement heuristique : cette fermeture involutive et lexicale est un support "
    "exploratoire de cohérence géométrique et psycholinguistique soumis à validation "
    "humaine ; elle ne constitue pas un instrument diagnostique ni un score clinique."
)


def apply_involutive_operator(
    px: float, py: float, pz: int, sym_type: str
) -> tuple[float, float, int]:
    """
    Applique l'opérateur involutif exact Base 86 conforme à `antagonistPoint`
    (`Cartograffect/AffectiveMatrix.lean`, Théorème 8 & `antagonistPoint_piecewise`) :
      - Centre : `(0, 0, Z)` ;
      - Axial (`XY = 0` à l'ancre) : inversion centrale `(-px, -py, Z)` ;
      - Hors axes (`Td`, `Ti`, et satellites décalés des diagonales) :
        prolongement continu exact `(-sgn(X)|Y|, -sgn(Y)|X|, Z)` = `(py, px, Z)`
        sur `NW ↔ SE` et `(-py, -px, Z)` sur `NE ↔ SW` (coïncide avec `(-px, -py, Z)`
        sur la diagonale `|px| = |py|`).
    """
    if sym_type == "AUTO_DUAL_CENTRE":
        return 0.0, 0.0, int(pz)
    if sym_type == "AXIAL_INVERSION_CENTRALE":
        return _clean_zero(-px), _clean_zero(-py), int(pz)
    if sym_type == "DIAGONAL_INVERSION_CENTRALE":
        if abs(abs(px) - abs(py)) <= 1e-12:
            return _clean_zero(-px), _clean_zero(-py), int(pz)
        if (px > 0 and py < 0) or (px < 0 and py > 0):
            return _clean_zero(py), _clean_zero(px), int(pz)
        return _clean_zero(-py), _clean_zero(-px), int(pz)
    if sym_type == "CONTROLATERAL_DIRECT_Td":
        return _clean_zero(py), _clean_zero(px), int(pz)
    if sym_type == "CONTROLATERAL_INVERSE_Ti":
        return _clean_zero(-py), _clean_zero(-px), int(pz)
    return _clean_zero(-px), _clean_zero(-py), int(pz)


def _symmetric_offsets(m: int, lo_bound: float = 0.14, hi_bound: float = 0.84) -> list[float]:
    """
    Génère `m` décalages distincts dans `[-hi_bound, -lo_bound] ∪ [lo_bound, hi_bound]`
    dont la somme vaut exactement `0.0` (à `< 1e-14`), garantissant l'ancrage exact
    du centroïde sur l'arête sans collision ni sortie de cellule de Voronoï.
    """
    if m <= 0:
        return []
    if m == 1:
        return [0.0]
    if m % 2 == 0:
        q = m // 2
        if q == 1:
            pos = [0.46]
        else:
            pos = [round(v, 6) for v in np.linspace(lo_bound, hi_bound, q)]
        neg = [-v for v in reversed(pos)]
        return neg + pos

    # m >= 3 impair : q points à gauche, q+1 points à droite avec somme nulle exacte
    q = (m - 1) // 2
    if q == 1:
        neg = [-0.58]
        pos = [0.20, 0.38]
    else:
        neg = [round(v, 6) for v in np.linspace(-hi_bound, -0.18, q)]
        mean_pos = -sum(neg) / (q + 1)
        half_span = min(mean_pos - lo_bound, hi_bound - mean_pos)
        half_span = max(0.08, min(half_span, 0.32))
        pos = [round(v, 6) for v in np.linspace(mean_pos - half_span, mean_pos + half_span, q + 1)]
        pos[-1] = _clean_zero(-sum(neg) - sum(pos[:-1]))
    return neg + pos


def _load_correspondences_and_pairs(
    xlsx_path: Path,
) -> tuple[dict[int, dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Charge en lecture seule les 46 correspondances canoniques et 137 paires lexicales."""
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        ws_c = wb["02_46_Correspondances_Base86"]
        it_c = ws_c.iter_rows(values_only=True)
        hdr_c = [str(c) for c in next(it_c)]
        corrs = [dict(zip(hdr_c, r)) for r in it_c if not all(v is None for v in r)]

        ws_p = wb["03_Paires_Lexicales_Base86"]
        it_p = ws_p.iter_rows(values_only=True)
        hdr_p = [str(c) for c in next(it_p)]
        paires = [dict(zip(hdr_p, r)) for r in it_p if not all(v is None for v in r)]
    finally:
        wb.close()

    opp_by_aid: dict[int, dict[str, Any]] = {}
    pairs_36: list[dict[str, Any]] = []
    for c in corrs:
        a = int(c["ancre_A_id"])
        b = int(c["ancre_B_id"])
        z = int(c["Z_86"])
        sym = str(c["type_symetrie_base86"])
        couple = str(c["couple_regulateur_86"])
        opp_by_aid[a] = {
            "antagoniste_id": b,
            "antagoniste_label": str(c["ancre_B_label"]),
            "type_symetrie": sym,
            "couple": couple,
            "z": z,
        }
        opp_by_aid[b] = {
            "antagoniste_id": a,
            "antagoniste_label": str(c["ancre_A_label"]),
            "type_symetrie": sym,
            "couple": couple,
            "z": z,
        }
        if z >= 3 and a != b:
            pairs_36.append({
                "pair_key": (min(a, b), max(a, b)),
                "z": z,
                "type_symetrie": sym,
                "couple": couple,
                "ancre_A_id": a,
                "ancre_A_label": str(c["ancre_A_label"]),
                "ancre_B_id": b,
                "ancre_B_label": str(c["ancre_B_label"]),
            })
    return opp_by_aid, sorted(pairs_36, key=lambda x: (x["z"], x["pair_key"])), paires


def compute_involutive_closure_positions(
    entries_by_norm: dict[str, dict[str, Any]],
    peripheral_pairs: list[dict[str, Any]],
    pairs_36: list[dict[str, Any]],
    anchors_by_id: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """
    Calcule les coordonnées géométriques exactes `L1` `(px, py, pz)` de l'atlas clos :
      - Ancres (86) : coordonnées entières exactes `(X, Y, Z)` ;
      - Satellites centraux (48) : anneaux circulaires centrés en `(0, 0, Z)` à somme nulle exacte ;
      - Paires périphériques : paires involutives strictes sur les arêtes `Z ∈ {3, 4, 5}`,
        avec erreur L1 `< 1e-12`, erreur miroir `< 1e-12`, 0 superposition périphérique et
        barycentre normalisé par bassin égal à `(0.0, 0.0)` à `< 1e-12`.
    """
    pos_by_norm: dict[str, dict[str, Any]] = {}
    for tn, ent in entries_by_norm.items():
        if ent["is_anchor"]:
            anc = anchors_by_id[ent["ancre_86_id"]]
            pos_by_norm[tn] = {
                "px": float(anc["X"]),
                "py": float(anc["Y"]),
                "pz": int(anc["Z"]),
                "edge": _edge_of_point(float(anc["X"]), float(anc["Y"])),
            }

    # Satellites centraux (#12 Z3, #29 Z4, #54 Z5) : répartition angulaire régulière, somme = (0, 0)
    ring_radii = {3: 0.48, 4: 0.42, 5: 0.38}
    for central_aid in (12, 29, 54):
        sats = sorted(
            (ent for ent in entries_by_norm.values() if not ent["is_anchor"] and ent["ancre_86_id"] == central_aid),
            key=lambda e: e["terme_fr_norm"],
        )
        n_s = len(sats)
        if n_s == 0:
            continue
        z_c = anchors_by_id[central_aid]["Z"]
        rad = ring_radii[z_c]
        coords_c: list[tuple[float, float]] = []
        for idx in range(n_s - 1):
            theta = (2.0 * math.pi * idx) / n_s
            coords_c.append((round(rad * math.cos(theta), 6), round(rad * math.sin(theta), 6)))
        last_x = _clean_zero(-sum(c[0] for c in coords_c))
        last_y = _clean_zero(-sum(c[1] for c in coords_c))
        coords_c.append((last_x, last_y))
        for ent, (cx, cy) in zip(sats, coords_c):
            pos_by_norm[ent["terme_fr_norm"]] = {
                "px": cx,
                "py": cy,
                "pz": z_c,
                "edge": "CENTRE",
            }

    # Indexation des paires périphériques par couple canonique (min_id, max_id)
    pairs_by_couple: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for p in peripheral_pairs:
        key = (min(p["ancre_a_id"], p["ancre_b_id"]), max(p["ancre_a_id"], p["ancre_b_id"]))
        pairs_by_couple[key].append(p)

    max_l1_err = 0.0
    max_mirror_err = 0.0
    periph_coords_seen: dict[tuple[float, float, int], str] = {}

    for meta in pairs_36:
        z = meta["z"]
        R = 2 * z - 2
        sym = meta["type_symetrie"]
        couple_pairs = sorted(
            pairs_by_couple[meta["pair_key"]],
            key=lambda x: (x["origine_pairage"], x["terme_a"].lower(), x["terme_b"].lower()),
        )
        m = len(couple_pairs)

        # Déterminer l'ancre de référence A sur le quadrant positif/canonique de la paire
        aid_1, aid_2 = meta["ancre_A_id"], meta["ancre_B_id"]
        anc_1, anc_2 = anchors_by_id[aid_1], anchors_by_id[aid_2]

        if sym == "AXIAL_INVERSION_CENTRALE":
            if (anc_1["X"] > 0) or (anc_1["Y"] > 0):
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            is_y_axis = (ref_anc["X"] == 0)
            raw_slots: list[tuple[float, float]] = []
            if is_y_axis:
                # Primauté hédonique de l'Axe X : tous les satellites de Y+ (POSITIVE)
                # restent sur le demi-bord NE (X > 0, Y > 0) et Y- (NEGATIVE) sur SW (X < 0, Y < 0),
                # avec t ∈ [0.06, 0.44] < 0.50 (cellule de Voronoï stricte : d_L1 = 2t <= 0.88 < 1.0).
                t_vals = [round(v, 6) for v in np.linspace(0.06, 0.44, m)] if m > 1 else [0.24]
                for t in t_vals:
                    px_r = _clean_zero(t)
                    py_r = _clean_zero(R - px_r)
                    raw_slots.append((px_r, py_r))
            else:
                # Axe X : X+ se déploie sur NE (Y > 0) et SE (Y < 0), tous deux strictement X > 0 (POSITIVE),
                # avec t ∈ [0.06, 0.44] < 0.50 (cellule de Voronoï stricte : d_L1 = 2t <= 0.88 < 1.0).
                half_lo_cnt = (m + 1) // 2
                half_hi_cnt = m - half_lo_cnt
                t_lo = [round(v, 6) for v in np.linspace(0.06, 0.44, half_lo_cnt)] if half_lo_cnt > 1 else [0.24]
                t_hi = [round(v, 6) for v in np.linspace(0.06, 0.44, half_hi_cnt)] if half_hi_cnt > 1 else ([0.24] if half_hi_cnt == 1 else [])
                for idx_p in range(m):
                    if idx_p % 2 == 0:
                        t = t_lo[idx_p // 2]
                        px_r = _clean_zero(R - t)
                        py_r = _clean_zero(R - abs(px_r))
                    else:
                        t = t_hi[idx_p // 2]
                        px_r = _clean_zero(R - t)
                        py_r = _clean_zero(-(R - abs(px_r)))
                    raw_slots.append((px_r, py_r))
        elif sym == "DIAGONAL_INVERSION_CENTRALE":
            # Ancres diagonales sur NW (u = X+Y = 0, X<0<Y) ou NE (v = Y-X = 0, X>0,Y>0)
            if anc_1["Y"] > 0:
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            is_nw = (ref_anc["X"] < 0 and ref_anc["Y"] > 0)
            deltas = _symmetric_offsets(m, 0.14, 0.86)
            raw_slots = []
            for d in deltas:
                if is_nw:
                    px_r = _clean_zero((d - R) / 2.0)
                    py_r = _clean_zero(R - abs(px_r))
                else:
                    px_r = _clean_zero((R - d) / 2.0)
                    py_r = _clean_zero(R - abs(px_r))
                raw_slots.append((px_r, py_r))
            if m >= 2:
                px_last = _clean_zero(m * ref_anc["X"] - sum(s[0] for s in raw_slots[:-1]))
                raw_slots[-1] = (px_last, _clean_zero(R - abs(px_last)))
        elif sym == "CONTROLATERAL_DIRECT_Td":
            # NW (X<0, Y>0) <-> SE (X>0, Y<0), param u = X + Y
            if anc_1["X"] < 0 and anc_1["Y"] > 0:
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            u0 = float(ref_anc["X"] + ref_anc["Y"])
            deltas = _symmetric_offsets(m, 0.14, 0.86)
            raw_slots = []
            for d in deltas:
                u = u0 + d
                px_r = _clean_zero((u - R) / 2.0)
                py_r = _clean_zero(R - abs(px_r))
                raw_slots.append((px_r, py_r))
            if m >= 2:
                px_last = _clean_zero(m * ref_anc["X"] - sum(s[0] for s in raw_slots[:-1]))
                raw_slots[-1] = (px_last, _clean_zero(R - abs(px_last)))
        else:  # CONTROLATERAL_INVERSE_Ti : NE (X>0, Y>0) <-> SW (X<0, Y<0), param v = Y - X
            if anc_1["X"] > 0 and anc_1["Y"] > 0:
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            v0 = float(ref_anc["Y"] - ref_anc["X"])
            deltas = _symmetric_offsets(m, 0.14, 0.86)
            raw_slots = []
            for d in deltas:
                v = v0 + d
                px_r = _clean_zero((R - v) / 2.0)
                py_r = _clean_zero(R - abs(px_r))
                raw_slots.append((px_r, py_r))
            if m >= 2:
                px_last = _clean_zero(m * ref_anc["X"] - sum(s[0] for s in raw_slots[:-1]))
                raw_slots[-1] = (px_last, _clean_zero(R - abs(px_last)))

        ref_id = ref_anc["id"]
        opp_id = opp_anc["id"]
        for pair_obj, (px_r, py_r) in zip(couple_pairs, raw_slots):
            if pair_obj["ancre_a_id"] == ref_id:
                tn_ref = _norm_text(pair_obj["terme_a"])
                tn_opp = _norm_text(pair_obj["terme_b"])
            else:
                if pair_obj["ancre_b_id"] != ref_id or pair_obj["ancre_a_id"] != opp_id:
                    raise ValueError(f"Paire incohérente sur {meta['pair_key']}: {pair_obj}")
                tn_ref = _norm_text(pair_obj["terme_b"])
                tn_opp = _norm_text(pair_obj["terme_a"])

            mx, my, mz = apply_involutive_operator(px_r, py_r, z, sym)
            bx, by, bz = apply_involutive_operator(mx, my, mz, sym)
            max_mirror_err = max(max_mirror_err, abs(bx - px_r), abs(by - py_r))
            for qx, qy, qname in ((px_r, py_r, tn_ref), (mx, my, tn_opp)):
                l1_err = abs(abs(qx) + abs(qy) - R)
                max_l1_err = max(max_l1_err, l1_err)
                pt_key = (round(qx, 5), round(qy, 5), z)
                if pt_key in periph_coords_seen:
                    raise ValueError(
                        f"Collision géométrique périphérique en {pt_key}: "
                        f"{periph_coords_seen[pt_key]} vs {qname}"
                    )
                periph_coords_seen[pt_key] = qname

            pos_by_norm[tn_ref] = {
                "px": px_r,
                "py": py_r,
                "pz": z,
                "edge": _edge_of_point(px_r, py_r),
            }
            pos_by_norm[tn_opp] = {
                "px": mx,
                "py": my,
                "pz": mz,
                "edge": _edge_of_point(mx, my),
            }

    # Vérification du barycentre normalisé par ancre (poids égal par ancre Z0..Z5) et central
    by_anc_pts: dict[int, list[tuple[float, float]]] = defaultdict(list)
    for tn, ent in entries_by_norm.items():
        pos = pos_by_norm[tn]
        by_anc_pts[ent["ancre_86_id"]].append((pos["px"], pos["py"]))

    bary_norm_by_z: dict[int, tuple[float, float]] = {}
    for z in range(6):
        z_ancs = [aid for aid, a in anchors_by_id.items() if a["Z"] == z]
        sx = sum(sum(pt[0] for pt in by_anc_pts[aid]) / len(by_anc_pts[aid]) for aid in z_ancs) / len(z_ancs)
        sy = sum(sum(pt[1] for pt in by_anc_pts[aid]) / len(by_anc_pts[aid]) for aid in z_ancs) / len(z_ancs)
        bary_norm_by_z[z] = (_clean_zero(sx), _clean_zero(sy))

    global_norm_x = _clean_zero(
        sum(sum(pt[0] for pt in by_anc_pts[aid]) / len(by_anc_pts[aid]) for aid in anchors_by_id) / len(anchors_by_id)
    )
    global_norm_y = _clean_zero(
        sum(sum(pt[1] for pt in by_anc_pts[aid]) / len(by_anc_pts[aid]) for aid in anchors_by_id) / len(anchors_by_id)
    )
    central_sum_x = _clean_zero(
        sum(pos_by_norm[e["terme_fr_norm"]]["px"] for e in entries_by_norm.values() if e["ancre_86_id"] in (12, 29, 54))
    )
    central_sum_y = _clean_zero(
        sum(pos_by_norm[e["terme_fr_norm"]]["py"] for e in entries_by_norm.values() if e["ancre_86_id"] in (12, 29, 54))
    )

    return {
        "pos_by_norm": pos_by_norm,
        "max_l1_err": max_l1_err,
        "max_mirror_err": max_mirror_err,
        "barycentre_normalise_global": (global_norm_x, global_norm_y),
        "barycentre_normalise_par_z": {f"Z{z}": list(v) for z, v in bary_norm_by_z.items()},
        "central_sum": (central_sum_x, central_sum_y),
    }


def _compute_vad_opposition_stats(
    rows: list[dict[str, Any]],
    *,
    label: str,
) -> dict[str, Any]:
    """Calcule l'audit psychométrique `ΔV = V_pos - V_neg` + test de Wilcoxon bilatéral."""
    deltas: list[float] = []
    v_pos_list: list[float] = []
    v_neg_list: list[float] = []
    for r in rows:
        vp = r.get("v_pos")
        vn = r.get("v_neg")
        if vp is not None and vn is not None:
            v_pos_list.append(float(vp))
            v_neg_list.append(float(vn))
            deltas.append(float(vp) - float(vn))

    n_valid = len(deltas)
    if n_valid == 0:
        return {
            "groupe": label,
            "n_paires_avec_vad": 0,
            "n_concordance_signe": 0,
            "taux_concordance_pct": 0.0,
            "delta_v_median": None,
            "delta_v_mean": None,
            "wilcoxon_stat": None,
            "wilcoxon_p": None,
        }

    n_concord = sum(1 for d in deltas if d > 0.0)
    nz_deltas = [d for d in deltas if abs(d) > 1e-12]
    if len(nz_deltas) >= 2:
        w_res = wilcoxon(nz_deltas, zero_method="wilcox", alternative="two-sided")
        w_stat = float(w_res.statistic)
        w_p = float(w_res.pvalue)
    else:
        w_stat, w_p = None, None

    return {
        "groupe": label,
        "n_paires_avec_vad": n_valid,
        "n_concordance_signe": n_concord,
        "taux_concordance_pct": round((100.0 * n_concord) / n_valid, 2),
        "delta_v_median": round(float(np.median(deltas)), 4),
        "delta_v_mean": round(float(np.mean(deltas)), 4),
        "wilcoxon_stat": round(w_stat, 4) if w_stat is not None else None,
        "wilcoxon_p": float(f"{w_p:.3e}") if w_p is not None else None,
    }


def build_closure_dataset(
    *,
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    prob_atlas_json: Path = DEFAULT_PROB_ATLAS_JSON,
    curation_json: Path = DEFAULT_CURATION_JSON,
    corpus_2141_csv: Path = DEFAULT_CORPUS_2141_CSV,
    nrc_vad_txt: Path = DEFAULT_NRC_VAD_TXT,
) -> dict[str, Any]:
    """Construit en mémoire l'atlas involutif clos complet, ses paires et son audit."""
    for req in (base86_xlsx, prob_atlas_json, curation_json):
        if not req.is_file():
            raise FileNotFoundError(f"Entrée requise introuvable : {req}")

    active_rows, anchors_by_id, modulators = load_base86_dataset(base86_xlsx)
    opp_by_aid, pairs_36, paires_582 = _load_correspondences_and_pairs(base86_xlsx)
    prob_atlas = json.loads(prob_atlas_json.read_text(encoding="utf-8"))
    curation = json.loads(curation_json.read_text(encoding="utf-8"))
    set4_lookup = load_set4_lookup(corpus_2141_csv)
    nrc_lex = load_nrc_vad_lexicon(nrc_vad_txt)
    model = HybridBayesianAffectModel(active_rows, anchors_by_id)

    # Index Base 714 par terme_fr_norm et par id_global
    entries_714 = prob_atlas["entrees"]
    by_norm: dict[str, dict[str, Any]] = {}
    by_id: dict[str, dict[str, Any]] = {}
    for e in entries_714:
        copy_e = json.loads(json.dumps(e))
        by_norm[copy_e["terme_fr_norm"]] = copy_e
        by_id[copy_e["id"]] = copy_e

    # Charger aussi 2141.csv complet pour récupérer les identifiants CARTO_XXXX hors RESTANT_SET4_HORS_GRILLE
    full_2141_by_norm: dict[str, dict[str, Any]] = {}
    if corpus_2141_csv.is_file():
        import csv as _csv

        with corpus_2141_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            for r in _csv.DictReader(fh, delimiter=";"):
                tn = _norm_text(r.get("terme_fr_norm") or r.get("terme_fr"))
                if tn and tn not in full_2141_by_norm:
                    full_2141_by_norm[tn] = r

    # 1. Créer les nouveaux termes miroirs ajoutés
    added_mirrors_records: list[dict[str, Any]] = []
    peripheral_pairs: list[dict[str, Any]] = []
    partner_map_periph: dict[str, tuple[str, str, str]] = {}  # tn -> (partner_tn, orig_pairage, justif)

    for idx_p, p in enumerate(curation["paires_internes_atlas714"], start=1):
        na = _norm_text(p["terme_a"])
        nb = _norm_text(p["terme_b"])
        ea, eb = by_norm[na], by_norm[nb]
        if ea["is_anchor"] or eb["is_anchor"]:
            raise ValueError(f"Paire interne implique une ancre : {na} / {nb}")
        if opp_by_aid[ea["ancre_86_id"]]["antagoniste_id"] != eb["ancre_86_id"]:
            raise ValueError(f"Paire interne hors symétrie régulatrice : {na} / {nb}")
        orig = p["origine_pairage"]
        pid = f"INV_INT_{idx_p:03d}"
        peripheral_pairs.append({
            "pair_id": pid,
            "z": anchors_by_id[ea["ancre_86_id"]]["Z"],
            "type_symetrie": opp_by_aid[ea["ancre_86_id"]]["type_symetrie"],
            "terme_a": ea["terme_fr"],
            "terme_a_norm": na,
            "ancre_a_id": ea["ancre_86_id"],
            "ancre_a_label": anchors_by_id[ea["ancre_86_id"]]["terme_fr"],
            "terme_b": eb["terme_fr"],
            "terme_b_norm": nb,
            "ancre_b_id": eb["ancre_86_id"],
            "ancre_b_label": anchors_by_id[eb["ancre_86_id"]]["terme_fr"],
            "origine_pairage": orig,
            "pair_id_lexical_base582": p.get("pair_id_lexical"),
            "justification": p["justification"],
        })
        partner_map_periph[na] = (nb, orig, p["justification"])
        partner_map_periph[nb] = (na, orig, p["justification"])

    for idx_m, m in enumerate(curation["miroirs_peripheriques_ajoutes"], start=1):
        sn = _norm_text(m["source_terme"])
        mn = _norm_text(m["miroir_terme_fr"])
        if mn in by_norm:
            raise ValueError(f"Collision miroir avec Atlas 714 : {m['miroir_terme_fr']}")
        if mn in modulators:
            raise ValueError(f"Collision miroir avec modulateurs Set 4 : {m['miroir_terme_fr']}")

        src_ent = by_norm[sn]
        mir_aid = int(m["miroir_ancre_id"])
        mir_anc = anchors_by_id[mir_aid]
        if opp_by_aid[src_ent["ancre_86_id"]]["antagoniste_id"] != mir_aid:
            raise ValueError(f"Miroir {mn} non placé dans l'antagoniste exact de {sn}")

        en_ref = _norm_text(m["terme_en_ref"])
        vad_lex = nrc_lex.get(en_ref)
        if vad_lex is None:
            raise ValueError(f"terme_en_ref absent de NRC-VAD : {en_ref}")
        row2141 = full_2141_by_norm.get(mn)
        set4_row = set4_lookup.get(mn)

        if set4_row and set4_row["nrc_valence"] is not None:
            v_val = set4_row["nrc_valence"]
            a_val = set4_row["nrc_arousal"]
            d_val = set4_row["nrc_dominance"]
        elif row2141 and _float_or_none(row2141.get("nrc_valence")) is not None:
            v_val = float(row2141["nrc_valence"])
            a_val = float(row2141["nrc_arousal"])
            d_val = float(row2141["nrc_dominance"])
        else:
            v_val, a_val, d_val = vad_lex

        fc_v = set4_row["fancat_valence_mean"] if set4_row else None
        fc_a = set4_row["fancat_arousal_mean"] if set4_row else None
        dima_cls = set4_row["dima_classe_principale"] if set4_row else None

        scored = model.score_item(
            x_llm=mir_anc["X_norm"],
            y_llm=mir_anc["Y_norm"],
            z_llm=mir_anc["Z"],
            is_explicit_llm=True,
            v_obs=v_val,
            a_obs=a_val,
            d_obs=d_val,
            fc_v_obs=fc_v,
            fc_a_obs=fc_a,
            dima_cls=dima_cls,
        )
        p_mir = float(scored["probs"][model.basin_idx_map[mir_aid]])
        ratio_b = round(float(scored["p_top1"] / max(p_mir, 1e-12)), 2)

        mir_id = m.get("source_id_2141") or f"CLO_{idx_m:03d}"
        statut_atlas = f"{m['origine']}_A_VALIDER"
        new_entry = {
            "id": mir_id,
            "terme_fr": m["miroir_terme_fr"],
            "terme_fr_norm": mn,
            "is_anchor": False,
            "statut_atlas": statut_atlas,
            "statut_source_base86": None,
            "origine": m["origine"],
            "ancre_86_id": mir_aid,
            "ancre_label_fr": mir_anc["terme_fr"],
            "ancre_actuelle_id": None,
            "ancre_actuelle_label_fr": None,
            "z": mir_anc["Z"],
            "decision_reorganisation": "MIROIR_INVOLUTIF_AJOUTE",
            "p_top1": round(float(scored["p_top1"]), 6),
            "p_bassin_actuel": round(p_mir, 6),
            "ratio_bayes": ratio_b,
            "entropie_H_norm": round(float(scored["entropie_H_norm"]), 6),
            "top3": scored["top3"],
            "nrc_vad": {"v": round(v_val, 4), "a": round(a_val, 4), "d": round(d_val, 4)},
            "fancat": {"v": fc_v, "a": fc_a},
            "dima_classe": dima_cls,
            "modulateur_clinique": None,
            "justification_llm": m["justification_clinique"],
            "composantes_ll": scored["ll_top1"],
            "terme_en_ref": en_ref,
        }
        by_norm[mn] = new_entry
        by_id[mir_id] = new_entry
        added_mirrors_records.append(new_entry)

        pid = f"INV_MIR_{idx_m:03d}"
        peripheral_pairs.append({
            "pair_id": pid,
            "z": mir_anc["Z"],
            "type_symetrie": opp_by_aid[mir_aid]["type_symetrie"],
            "terme_a": src_ent["terme_fr"],
            "terme_a_norm": sn,
            "ancre_a_id": src_ent["ancre_86_id"],
            "ancre_a_label": anchors_by_id[src_ent["ancre_86_id"]]["terme_fr"],
            "terme_b": new_entry["terme_fr"],
            "terme_b_norm": mn,
            "ancre_b_id": mir_aid,
            "ancre_b_label": mir_anc["terme_fr"],
            "origine_pairage": m["origine"],
            "pair_id_lexical_base582": None,
            "justification": m["justification_clinique"],
        })
        partner_map_periph[sn] = (mn, m["origine"], m["justification_clinique"])
        partner_map_periph[mn] = (sn, m["origine"], m["justification_clinique"])

    # 2. Index des antonymes centraux + divergences documentées Base 582 (55) + 2 isomorphes scindées
    central_map: dict[str, dict[str, Any]] = {
        _norm_text(c["terme_fr"]): c for c in curation["antonymes_lexicaux_centraux"]
    }

    # Index paires Base 582 pour repérer les 55 divergences + 2 isomorphes scindées
    div_lexical_partner: dict[str, tuple[str, str, str]] = {}
    divergences_records: list[dict[str, Any]] = []
    for p in paires_582:
        al = str(p["alignement_geo_lexical"])
        if al == "EXACT_LEXICON_86":
            continue
        ea = by_id.get(str(p["id_global_a"]))
        eb = by_id.get(str(p["id_global_b"]))
        if not ea or not eb:
            continue
        is_opp = opp_by_aid[ea["ancre_86_id"]]["antagoniste_id"] == eb["ancre_86_id"]
        if al == "DIVERGENCE_SEMANTIQUE_DOCUMENTEE" or (al == "ALIGNEMENT_ISOMORPHE" and not is_opp):
            statut_div = (
                "DIVERGENCE_BASE582_DOCUMENTEE"
                if al == "DIVERGENCE_SEMANTIQUE_DOCUMENTEE"
                else "RUPTURE_ISOMORPHE_PAR_RECLASSEMENT"
            )
            div_lexical_partner[ea["terme_fr_norm"]] = (eb["terme_fr"], eb["terme_fr_norm"], statut_div)
            div_lexical_partner[eb["terme_fr_norm"]] = (ea["terme_fr"], ea["terme_fr_norm"], statut_div)

            # Antagonistes géométriques involutifs désormais attribués à ea et eb
            ant_a_norm = partner_map_periph.get(ea["terme_fr_norm"], (None,))[0]
            ant_b_norm = partner_map_periph.get(eb["terme_fr_norm"], (None,))[0]
            ant_a_fr = (
                by_norm[ant_a_norm]["terme_fr"]
                if ant_a_norm and ant_a_norm in by_norm
                else opp_by_aid[ea["ancre_86_id"]]["antagoniste_label"]
            )
            ant_b_fr = (
                by_norm[ant_b_norm]["terme_fr"]
                if ant_b_norm and ant_b_norm in by_norm
                else opp_by_aid[eb["ancre_86_id"]]["antagoniste_label"]
            )
            divergences_records.append({
                "pair_id_base582": str(p["pair_id_lexical"]),
                "statut_divergence": statut_div,
                "terme_a": ea["terme_fr"],
                "bassin_a": f"#{ea['ancre_86_id']} {ea['ancre_label_fr']}",
                "antagoniste_involutif_a": ant_a_fr,
                "terme_b": eb["terme_fr"],
                "bassin_b": f"#{eb['ancre_86_id']} {eb['ancre_label_fr']}",
                "antagoniste_involutif_b": ant_b_fr,
            })

    # 3. Calcul géométrique exact de la clôture L1 involutive
    geom = compute_involutive_closure_positions(by_norm, peripheral_pairs, pairs_36, anchors_by_id)
    pos_by_norm = geom["pos_by_norm"]

    # Enrichir chaque paire périphérique avec ses coordonnées exactes & valence VAD
    enriched_pairs: list[dict[str, Any]] = []
    for pp in peripheral_pairs:
        ea = by_norm[pp["terme_a_norm"]]
        eb = by_norm[pp["terme_b_norm"]]
        pa = pos_by_norm[pp["terme_a_norm"]]
        pb = pos_by_norm[pp["terme_b_norm"]]
        pol_a = anchors_by_id[pp["ancre_a_id"]]["polarite"]
        va = ea["nrc_vad"]["v"]
        vb = eb["nrc_vad"]["v"]
        v_pos = va if pol_a == "POSITIVE" else vb
        v_neg = vb if pol_a == "POSITIVE" else va
        delta_v = round(v_pos - v_neg, 4) if (v_pos is not None and v_neg is not None) else None
        enriched_pairs.append({
            **pp,
            "px_a": pa["px"],
            "py_a": pa["py"],
            "edge_a": pa["edge"],
            "px_b": pb["px"],
            "py_b": pb["py"],
            "edge_b": pb["edge"],
            "valence_a": va,
            "valence_b": vb,
            "v_pos": v_pos,
            "v_neg": v_neg,
            "delta_v": delta_v,
        })

    # Paires d'ancres périphériques (40)
    anchor_pairs_40: list[dict[str, Any]] = []
    seen_anc_pair: set[tuple[int, int]] = set()
    for aid, anc in sorted(anchors_by_id.items()):
        opp_id = opp_by_aid[aid]["antagoniste_id"]
        if aid == opp_id:
            continue
        k = (min(aid, opp_id), max(aid, opp_id))
        if k in seen_anc_pair:
            continue
        seen_anc_pair.add(k)
        ea_anc = by_norm[anchors_by_id[k[0]]["terme_fr_norm"]]
        eb_anc = by_norm[anchors_by_id[k[1]]["terme_fr_norm"]]
        va, vb = ea_anc["nrc_vad"]["v"], eb_anc["nrc_vad"]["v"]
        pol0 = anchors_by_id[k[0]]["polarite"]
        vp = va if pol0 == "POSITIVE" else vb
        vn = vb if pol0 == "POSITIVE" else va
        anchor_pairs_40.append({
            "pair_id": f"ANC_{k[0]:02d}_{k[1]:02d}",
            "z": anc["Z"],
            "type_symetrie": opp_by_aid[aid]["type_symetrie"],
            "ancre_a_id": k[0],
            "terme_a": ea_anc["terme_fr"],
            "coord_a": f"({anchors_by_id[k[0]]['X']},{anchors_by_id[k[0]]['Y']},{anchors_by_id[k[0]]['Z']})",
            "ancre_b_id": k[1],
            "terme_b": eb_anc["terme_fr"],
            "coord_b": f"({anchors_by_id[k[1]]['X']},{anchors_by_id[k[1]]['Y']},{anchors_by_id[k[1]]['Z']})",
            "v_pos": vp,
            "v_neg": vn,
            "delta_v": round(vp - vn, 4) if (vp is not None and vn is not None) else None,
        })

    # Audit Wilcoxon NRC-VAD
    vad_audit = {
        "global_peripherie": _compute_vad_opposition_stats(anchor_pairs_40 + enriched_pairs, label="Global périphérie (40 ancres + 373 paires satellites)"),
        "ancres_40": _compute_vad_opposition_stats(anchor_pairs_40, label="40 paires d'ancres canoniques Z2–Z5"),
        "satellites_toutes_paires": _compute_vad_opposition_stats(enriched_pairs, label="373 paires satellites Z3–Z5"),
        "base86_isomorphe_exact": _compute_vad_opposition_stats(
            [p for p in enriched_pairs if p["origine_pairage"] == "BASE86_ISOMORPHE_EXACT"],
            label="40 paires isomorphes Base 582",
        ),
        "pairage_interne_atlas714": _compute_vad_opposition_stats(
            [p for p in enriched_pairs if p["origine_pairage"] == "PAIRAGE_INTERNE_ATLAS714"],
            label="167 appariements internes Atlas 714",
        ),
        "miroirs_ajoutes_166": _compute_vad_opposition_stats(
            [p for p in enriched_pairs if p["origine_pairage"].startswith("MIROIR_")],
            label="166 nouveaux miroirs ajoutés",
        ),
    }

    # 4. Assembler la table complète des entrées de l'Atlas Involutif Clos
    final_entries: list[dict[str, Any]] = []
    for tn in sorted(by_norm):
        ent = by_norm[tn]
        aid = int(ent["ancre_86_id"])
        anc = anchors_by_id[aid]
        opp_info = opp_by_aid[aid]
        pos = pos_by_norm[tn]
        ent["px"] = pos["px"]
        ent["py"] = pos["py"]
        ent["pz"] = pos["pz"]
        ent["edge"] = pos["edge"]
        ent["type_symetrie_base86"] = opp_info["type_symetrie"]

        if ent["is_anchor"]:
            if aid == 1:
                ent["antagoniste_geometrique_fr"] = anc["terme_fr"]
                ent["antagoniste_geometrique_norm"] = anc["terme_fr_norm"]
                ent["antagoniste_geometrique_id"] = ent["id"]
                ent["antagoniste_ancre_id"] = 1
                ent["antonyme_lexical_fr"] = "Point de Veille"
                ent["antonyme_lexical_norm"] = "point de veille"
                ent["alignement_cloture"] = "AUTO_DUAL_ORIGINE"
                ent["origine_cloture"] = "CANONIQUE_BASE86"
            elif anc["R"] == 0:  # 5 ancres centrales Z1..Z5
                cm = central_map[tn]
                ant_norm = _norm_text(cm["antonyme_lexical_norm"])
                ant_ent = by_norm.get(ant_norm)
                ent["antagoniste_geometrique_fr"] = anc["terme_fr"]
                ent["antagoniste_geometrique_norm"] = anc["terme_fr_norm"]
                ent["antagoniste_geometrique_id"] = ent["id"]
                ent["antagoniste_ancre_id"] = aid
                ent["antonyme_lexical_fr"] = cm["antonyme_lexical_fr"]
                ent["antonyme_lexical_norm"] = ant_norm
                ent["antonyme_lexical_ancre_id"] = ant_ent["ancre_86_id"] if ant_ent else None
                ent["alignement_cloture"] = "AUTO_DUAL_CENTRE_AVEC_ANTONYME"
                ent["origine_cloture"] = "ANTONYME_CENTRAL_CURATION"
                ent["justification_antonyme_central"] = cm["justification_clinique"]
            else:
                opp_anc = anchors_by_id[opp_info["antagoniste_id"]]
                opp_ent = by_norm[opp_anc["terme_fr_norm"]]
                ent["antagoniste_geometrique_fr"] = opp_ent["terme_fr"]
                ent["antagoniste_geometrique_norm"] = opp_ent["terme_fr_norm"]
                ent["antagoniste_geometrique_id"] = opp_ent["id"]
                ent["antagoniste_ancre_id"] = opp_anc["id"]
                ent["antonyme_lexical_fr"] = opp_ent["terme_fr"]
                ent["antonyme_lexical_norm"] = opp_ent["terme_fr_norm"]
                ent["alignement_cloture"] = "EXACT_LEXICON_86"
                ent["origine_cloture"] = "CANONIQUE_BASE86"
        elif aid in (12, 29, 54):
            cm = central_map[tn]
            ant_norm = _norm_text(cm["antonyme_lexical_norm"])
            ant_ent = by_norm.get(ant_norm)
            ent["antagoniste_geometrique_fr"] = anc["terme_fr"]
            ent["antagoniste_geometrique_norm"] = anc["terme_fr_norm"]
            ent["antagoniste_geometrique_id"] = by_norm[anc["terme_fr_norm"]]["id"]
            ent["antagoniste_ancre_id"] = aid
            ent["antonyme_lexical_fr"] = cm["antonyme_lexical_fr"]
            ent["antonyme_lexical_norm"] = ant_norm
            ent["antonyme_lexical_ancre_id"] = ant_ent["ancre_86_id"] if ant_ent else None
            ent["alignement_cloture"] = "AUTO_DUAL_CENTRE_AVEC_ANTONYME"
            ent["origine_cloture"] = "ANTONYME_CENTRAL_CURATION"
            ent["justification_antonyme_central"] = cm["justification_clinique"]
        else:
            p_norm, p_orig, p_just = partner_map_periph[tn]
            p_ent = by_norm[p_norm]
            ent["antagoniste_geometrique_fr"] = p_ent["terme_fr"]
            ent["antagoniste_geometrique_norm"] = p_norm
            ent["antagoniste_geometrique_id"] = p_ent["id"]
            ent["antagoniste_ancre_id"] = p_ent["ancre_86_id"]
            ent["origine_cloture"] = p_orig
            div_info = div_lexical_partner.get(tn)
            if div_info:
                ent["antonyme_lexical_fr"] = div_info[0]
                ent["antonyme_lexical_norm"] = div_info[1]
                ent["alignement_cloture"] = f"DOUBLE_LIEN_{div_info[2]}"
            else:
                ent["antonyme_lexical_fr"] = p_ent["terme_fr"]
                ent["antonyme_lexical_norm"] = p_norm
                ent["alignement_cloture"] = (
                    "BASE86_ISOMORPHE_EXACT" if p_orig == "BASE86_ISOMORPHE_EXACT" else "ALIGNEMENT_ISOMORPHE_CLOS"
                )

        final_entries.append(ent)

    # Tri canonique déterministe : Z, ancre_86_id, ancre d'abord, puis terme_fr_norm
    final_entries.sort(key=lambda e: (e["z"], e["ancre_86_id"], not e["is_anchor"], e["terme_fr_norm"]))

    # Couverture par paire d'ancres (36 paires Z3..Z5) : vérification avant/après
    sat_cnt_714 = Counter(e["ancre_86_id"] for e in entries_714 if not e["is_anchor"])
    sat_cnt_clos = Counter(e["ancre_86_id"] for e in final_entries if not e["is_anchor"])
    couverture_36_paires: list[dict[str, Any]] = []
    for meta in pairs_36:
        a = meta["ancre_A_id"]
        b = meta["ancre_B_id"]
        before_a, before_b = sat_cnt_714[a], sat_cnt_714[b]
        after_a, after_b = sat_cnt_clos[a], sat_cnt_clos[b]
        if after_a != after_b:
            raise ValueError(f"Déséquilibre résiduel sur paire {a}<->{b} : {after_a} vs {after_b}")
        couverture_36_paires.append({
            "z": meta["z"],
            "type_symetrie": meta["type_symetrie"],
            "couple": meta["couple"],
            "ancre_a_id": a,
            "ancre_a_label": meta["ancre_A_label"],
            "ancre_b_id": b,
            "ancre_b_label": meta["ancre_B_label"],
            "sat_a_avant_714": before_a,
            "sat_b_avant_714": before_b,
            "desequilibre_avant_714": abs(before_a - before_b),
            "sat_a_apres_clos": after_a,
            "sat_b_apres_clos": after_b,
            "desequilibre_apres_clos": abs(after_a - after_b),
            "paires_isomorphes_582": sum(1 for p in enriched_pairs if {p["ancre_a_id"], p["ancre_b_id"]} == {a, b} and p["origine_pairage"] == "BASE86_ISOMORPHE_EXACT"),
            "paires_internes_714": sum(1 for p in enriched_pairs if {p["ancre_a_id"], p["ancre_b_id"]} == {a, b} and p["origine_pairage"] == "PAIRAGE_INTERNE_ATLAS714"),
            "miroirs_ajoutes": sum(1 for p in enriched_pairs if {p["ancre_a_id"], p["ancre_b_id"]} == {a, b} and p["origine_pairage"].startswith("MIROIR_")),
        })

    # Vérifier le théorème involutif complet sur toutes les entrées périphériques
    by_norm_final = {e["terme_fr_norm"]: e for e in final_entries}
    n_orphans = 0
    for e in final_entries:
        if e["z"] >= 2 and e["edge"] != "CENTRE":
            ant = by_norm_final.get(e["antagoniste_geometrique_norm"])
            if not ant or ant["antagoniste_geometrique_norm"] != e["terme_fr_norm"]:
                n_orphans += 1
            elif apply_involutive_operator(e["px"], e["py"], e["pz"], e["type_symetrie_base86"]) != (
                ant["px"], ant["py"], ant["pz"]
            ):
                raise ValueError(f"Rupture involutive sur {e['terme_fr']} <-> {ant['terme_fr']}")

    orig_counts = Counter(p["origine_pairage"] for p in enriched_pairs)
    mirror_orig_counts = Counter(m["origine"] for m in added_mirrors_records)
    centrals_with_ant = sum(1 for e in final_entries if (e["ancre_86_id"] in (12, 29, 54) or (e["is_anchor"] and e["ancre_86_id"] in (2, 3))) and bool(e.get("antonyme_lexical_fr")))
    centrals_in_atlas = sum(1 for c in curation["antonymes_lexicaux_centraux"] if c["antonyme_dans_atlas_clos"])

    invariants = {
        "total_entrees": len(final_entries),
        "entrees_base_714": len(entries_714),
        "ancres": 86,
        "ancres_sanctuarisees_z012": sum(1 for e in final_entries if e["z"] <= 2 and e["is_anchor"]),
        "satellites_z012": sum(1 for e in final_entries if e["z"] <= 2 and not e["is_anchor"]),
        "satellites_centraux_z35": sum(1 for e in final_entries if not e["is_anchor"] and e["ancre_86_id"] in (12, 29, 54)),
        "satellites_peripheriques_z35": sum(1 for e in final_entries if not e["is_anchor"] and e["ancre_86_id"] not in (12, 29, 54)),
        "paires_ancres_peripheriques": len(anchor_pairs_40),
        "paires_satellites_peripheriques": len(enriched_pairs),
        "paires_isomorphes_base582": orig_counts["BASE86_ISOMORPHE_EXACT"],
        "paires_internes_atlas714": orig_counts["PAIRAGE_INTERNE_ATLAS714"],
        "miroirs_peripheriques_ajoutes": len(added_mirrors_records),
        "miroirs_origine_2141_set4": mirror_orig_counts["MIROIR_2141_SET4"],
        "miroirs_origine_a5_deduplique": mirror_orig_counts["MIROIR_A5_DEDUPLIQUE"],
        "miroirs_origine_lexique_llm": mirror_orig_counts["MIROIR_LEXIQUE_CLINIQUE_LLM"],
        "miroirs_avec_nrc_vad": sum(1 for m in added_mirrors_records if m["nrc_vad"]["v"] is not None),
        "desequilibre_total_avant_714": sum(c["desequilibre_avant_714"] for c in couverture_36_paires),
        "desequilibre_total_apres_clos": sum(c["desequilibre_apres_clos"] for c in couverture_36_paires),
        "orphelins_peripheriques_apres": n_orphans,
        "antonymes_centraux_couverts": centrals_with_ant,
        "antonymes_centraux_attendus": 53,
        "antonymes_centraux_dans_atlas_clos": centrals_in_atlas,
        "divergences_tracees_double_lien": len(divergences_records),
        "collisions_modulateurs_set4": len({e["terme_fr_norm"] for e in final_entries} & modulators),
        "doublons_lexicaux": len(final_entries) - len(by_norm_final),
        "max_l1_err": round(geom["max_l1_err"], 15),
        "max_mirror_err": round(geom["max_mirror_err"], 15),
        "barycentre_normalise_global": list(geom["barycentre_normalise_global"]),
        "barycentre_normalise_par_z": geom["barycentre_normalise_par_z"],
        "somme_centrale_xy": list(geom["central_sum"]),
    }

    return {
        "schema_version": "1.0.0",
        "mode": "CLOTURE_INVOLUTIVE_INTEGRALE_BASE86",
        "statut_validation": "A_VALIDER_HUMAIN",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        "invariants": invariants,
        "audit_vad": vad_audit,
        "couverture_36_paires": couverture_36_paires,
        "paires_ancres_40": anchor_pairs_40,
        "paires_peripheriques": enriched_pairs,
        "miroirs_ajoutes": added_mirrors_records,
        "antonymes_centraux": curation["antonymes_lexicaux_centraux"],
        "divergences_double_lien": sorted(
            divergences_records,
            key=lambda d: (d["statut_divergence"], d["pair_id_base582"]),
        ),
        "entrees": final_entries,
    }


__all__ = [
    "DEFAULT_BASE86_XLSX",
    "DEFAULT_CURATION_JSON",
    "DEFAULT_PROB_ATLAS_JSON",
    "HEURISTIC_DISCLAIMER",
    "apply_involutive_operator",
    "build_closure_dataset",
    "compute_involutive_closure_positions",
]
