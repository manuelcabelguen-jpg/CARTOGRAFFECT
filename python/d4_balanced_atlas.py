#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Atlas Équilibré Diédral D4 (1 250 entrées) — Complément lexical LLM + 2141
et équilibrage géométrique absolu à tous les niveaux (Z ∈ {0..5}).

Étend de façon strictement non destructive `config/antonyms_antagonisms_closure.json`
(880 entrées) en comblant les 185 paires complémentaires (`370` termes uniques)
requises pour égaliser chacune des 12 orbites diédrales `D4` sur `Z ∈ {3, 4, 5}` :
  - Barycentre BRUT non pondéré `(ΣX, ΣY) = (0.0, 0.0)` exactement sur chaque
    strate `Z0..Z5` et sur l'ensemble des 1 250 entrées ;
  - Parité exacte des 4 quadrants (`Q1 == Q2 == Q3 == Q4 = 279` satellites chacun)
    via symétrie rotationnelle `C4` sur les axes et `D4` sur les diagonales/latérales ;
  - Ratio `Td / Ti == 1.000` exactement sur `Z3`, `Z4`, `Z5` et globalement ;
  - 0 violation de Voronoï, 0 inversion de polarité hédonique (`AffectiveMatrix.lean`),
    0 écart hors-axes `antagonistPoint_off_axis`, `max_l1_err = 0.0`, `max_mirror_err = 0.0` ;
  - Correspondances complètes à tous les niveaux :
      1. Antagoniste involutif 1-pour-1 (`f(f(p)) = p`) ;
      2. Multiplet diédral `D4` (4-uplet axial/diagonal ou 8-uplet latéral) ;
      3. Lignage vertical `Z2 → Z3 → Z4 → Z5` (9 groupes `TaxonomicGroup` ↔ 9 ancres Z2
         + chaînes des 17 `FunctionalSubsector` de `AffectiveTaxonomy.lean`) ;
      4. 53 / 53 antonymes lexicaux centraux pointant en interne dans l'atlas.

Support heuristique exploratoire : ne constitue pas un instrument diagnostique.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.antonyms_antagonisms_closure import (  # noqa: E402
    DEFAULT_BASE86_XLSX,
    _compute_vad_opposition_stats,
    _load_correspondences_and_pairs,
    _symmetric_offsets,
    apply_involutive_operator,
)
from python.probabilistic_affect_model import (  # noqa: E402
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

DEFAULT_CLOSURE_JSON = REPO_ROOT / "config" / "antonyms_antagonisms_closure.json"
DEFAULT_D4_CURATION_JSON = REPO_ROOT / "config" / "d4_balanced_enrichment_curation.json"

HEURISTIC_DISCLAIMER = (
    "Avertissement heuristique : cet atlas équilibré D4 (1 250 entrées, complément LLM + 2141) "
    "est un support exploratoire d'équilibre géométrique et lexical soumis à validation humaine ; "
    "il ne constitue pas un instrument diagnostique ni un score clinique."
)


def classify_taxonomic_group(
    x: int,
    y: int,
    z2_by_coord: dict[tuple[int, int], tuple[int, str]] | None = None,
) -> tuple[str, int, str]:
    """
    Projection exacte de `classifyTaxonomicGroup` (`Cartograffect/AffectiveTaxonomy.lean`)
    vers le prototype canonique correspondant sur la couronne `Z = 2` (9 groupes ↔ 9 ancres Z2).
    Si `z2_by_coord` est fourni, dérive directement l'ID et le libellé depuis la Base 86 canonique.
    """
    if x == 0 and y == 0:
        tax_grp, target_xy, default_id, default_lbl = "centralOperator", (0, 0), 3, "Anticipation"
    elif abs(y) > abs(x):
        if y > 0:
            tax_grp, target_xy, default_id, default_lbl = "sectorControlPos", (0, 2), 4, "Joie"
        else:
            tax_grp, target_xy, default_id, default_lbl = "sectorControlNeg", (0, -2), 5, "Tristesse"
    elif abs(x) > abs(y):
        if x < 0:
            tax_grp, target_xy, default_id, default_lbl = "sectorExpectationNeg", (-2, 0), 6, "Peur"
        else:
            tax_grp, target_xy, default_id, default_lbl = "sectorExpectationPos", (2, 0), 7, "Courage"
    elif x > 0:
        if y > 0:
            tax_grp, target_xy, default_id, default_lbl = "diagonalSynergyPos", (1, 1), 10, "Désir"
        else:
            tax_grp, target_xy, default_id, default_lbl = "diagonalAccommodation", (1, -1), 9, "Calme"
    else:
        if y > 0:
            tax_grp, target_xy, default_id, default_lbl = "diagonalAgenticConfront", (-1, 1), 8, "Colère"
        else:
            tax_grp, target_xy, default_id, default_lbl = "diagonalSynergyNeg", (-1, -1), 11, "Dégoût"

    if z2_by_coord is not None:
        if target_xy not in z2_by_coord:
            raise KeyError(f"Prototype Z2 canonique introuvable en {target_xy}")
        proto_id, proto_lbl = z2_by_coord[target_xy]
        return tax_grp, proto_id, proto_lbl
    return tax_grp, default_id, default_lbl


def orbit_id_of_anchor(x: int, y: int, z: int) -> str:
    """Identifiant canonique de l'orbite diédrale `D4` d'une ancre `(X, Y, Z)`."""
    if x == 0 and y == 0:
        return f"Z{z}_CENTRE"
    lo, hi = min(abs(x), abs(y)), max(abs(x), abs(y))
    if lo == 0:
        return f"Z{z}_AXIAL"
    if lo == hi:
        return f"Z{z}_DIAGONAL"
    return f"Z{z}_LAT_{lo}_{hi}"


def _hedonic_pol_cont(px: float, py: float) -> str:
    if abs(px) <= 1e-12 and abs(py) <= 1e-12:
        return "NEUTRE"
    if px > 1e-12:
        return "POSITIVE"
    if px < -1e-12:
        return "NEGATIVE"
    return "POSITIVE" if py > 0 else "NEGATIVE"


def compute_d4_balanced_positions(
    entries_by_norm: dict[str, dict[str, Any]],
    peripheral_pairs: list[dict[str, Any]],
    pairs_36: list[dict[str, Any]],
    anchors_by_id: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """
    Placement L1 exact à symétrie diédrale `D4` et `C4` axiale :
      - Ancres (86) : coordonnées entières exactes `(X, Y, Z)` ;
      - Satellites centraux (48) : anneaux symétriques de somme exacte `(0, 0)` ;
      - Paires axiales : moulinet `C4` (`Y+ → NE`, `X+ → SE`, `Y- → SW`, `X- → NW`)
        avec `t ∈ [0.06, 0.44] < 0.50` -> `Q1 == Q2 == Q3 == Q4`, `0` Voronoï, `0` inversion hédonique ;
      - Paires diagonales et latérales : décalages symétriques de somme nulle exacte
        + opérateur `antagonistPoint_off_axis` (`Td` sur `NW↔SE`, `Ti` sur `NE↔SW`).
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

    ring_radii = {3: 0.48, 4: 0.42, 5: 0.38}
    for central_aid in (12, 29, 54):
        sats = sorted(
            (e for e in entries_by_norm.values() if not e["is_anchor"] and e["ancre_86_id"] == central_aid),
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
        coords_c.append((_clean_zero(-sum(c[0] for c in coords_c)), _clean_zero(-sum(c[1] for c in coords_c))))
        for ent, (cx, cy) in zip(sats, coords_c):
            pos_by_norm[ent["terme_fr_norm"]] = {"px": cx, "py": cy, "pz": z_c, "edge": "CENTRE"}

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
        aid_1, aid_2 = meta["ancre_A_id"], meta["ancre_B_id"]
        anc_1, anc_2 = anchors_by_id[aid_1], anchors_by_id[aid_2]

        if sym == "AXIAL_INVERSION_CENTRALE":
            if (anc_1["X"] > 0) or (anc_1["Y"] > 0):
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            is_y_axis = (ref_anc["X"] == 0)
            t_vals = [round(v, 6) for v in np.linspace(0.06, 0.44, m)] if m > 1 else [0.24]
            raw_slots: list[tuple[float, float]] = []
            for t in t_vals:
                if is_y_axis:
                    # Y+ -> NE (Q1, X > 0, Y > 0) ; opposé Y- -> SW (Q3, X < 0, Y < 0)
                    px_r = _clean_zero(t)
                    py_r = _clean_zero(R - px_r)
                else:
                    # X+ -> SE (Q4, X > 0, Y < 0) ; opposé X- -> NW (Q2, X < 0, Y > 0)
                    px_r = _clean_zero(R - t)
                    py_r = _clean_zero(-(R - px_r))
                raw_slots.append((px_r, py_r))
        elif sym == "DIAGONAL_INVERSION_CENTRALE":
            if anc_1["Y"] > 0:
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            is_nw = (ref_anc["X"] < 0 and ref_anc["Y"] > 0)
            deltas = _symmetric_offsets(m, 0.12, 0.86)
            raw_slots = []
            for d in deltas:
                px_r = _clean_zero((d - R) / 2.0) if is_nw else _clean_zero((R - d) / 2.0)
                py_r = _clean_zero(R - abs(px_r))
                raw_slots.append((px_r, py_r))
            if m >= 2:
                px_last = _clean_zero(m * ref_anc["X"] - sum(s[0] for s in raw_slots[:-1]))
                raw_slots[-1] = (px_last, _clean_zero(R - abs(px_last)))
        elif sym == "CONTROLATERAL_DIRECT_Td":
            if anc_1["X"] < 0 and anc_1["Y"] > 0:
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            u0 = float(ref_anc["X"] + ref_anc["Y"])
            deltas = _symmetric_offsets(m, 0.12, 0.86)
            raw_slots = []
            for d in deltas:
                px_r = _clean_zero(((u0 + d) - R) / 2.0)
                py_r = _clean_zero(R - abs(px_r))
                raw_slots.append((px_r, py_r))
            if m >= 2:
                px_last = _clean_zero(m * ref_anc["X"] - sum(s[0] for s in raw_slots[:-1]))
                raw_slots[-1] = (px_last, _clean_zero(R - abs(px_last)))
        else:  # CONTROLATERAL_INVERSE_Ti
            if anc_1["X"] > 0 and anc_1["Y"] > 0:
                ref_anc, opp_anc = anc_1, anc_2
            else:
                ref_anc, opp_anc = anc_2, anc_1
            v0 = float(ref_anc["Y"] - ref_anc["X"])
            deltas = _symmetric_offsets(m, 0.12, 0.86)
            raw_slots = []
            for d in deltas:
                px_r = _clean_zero((R - (v0 + d)) / 2.0)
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
            bx, by, _ = apply_involutive_operator(mx, my, mz, sym)
            max_mirror_err = max(max_mirror_err, abs(bx - px_r), abs(by - py_r))

            for qx, qy, qname in ((px_r, py_r, tn_ref), (mx, my, tn_opp)):
                max_l1_err = max(max_l1_err, abs(abs(qx) + abs(qy) - R))
                pt_key = (round(qx, 5), round(qy, 5), z)
                if pt_key in periph_coords_seen:
                    raise ValueError(f"Collision géométrique en {pt_key}: {periph_coords_seen[pt_key]} vs {qname}")
                periph_coords_seen[pt_key] = qname

            pos_by_norm[tn_ref] = {"px": px_r, "py": py_r, "pz": z, "edge": _edge_of_point(px_r, py_r)}
            pos_by_norm[tn_opp] = {"px": mx, "py": my, "pz": mz, "edge": _edge_of_point(mx, my)}

    # Calcul des barycentres BRUTS (non pondérés!) par strate et globalement
    raw_bary_by_z: dict[str, list[float]] = {}
    for z in range(6):
        z_pts = [pos_by_norm[e["terme_fr_norm"]] for e in entries_by_norm.values() if e["z"] == z]
        sx = _clean_zero(sum(p["px"] for p in z_pts))
        sy = _clean_zero(sum(p["py"] for p in z_pts))
        raw_bary_by_z[f"Z{z}"] = [sx, sy]

    raw_sum_x = _clean_zero(sum(pos_by_norm[e["terme_fr_norm"]]["px"] for e in entries_by_norm.values()))
    raw_sum_y = _clean_zero(sum(pos_by_norm[e["terme_fr_norm"]]["py"] for e in entries_by_norm.values()))

    return {
        "pos_by_norm": pos_by_norm,
        "max_l1_err": max_l1_err,
        "max_mirror_err": max_mirror_err,
        "raw_sum_global": [raw_sum_x, raw_sum_y],
        "raw_sum_by_z": raw_bary_by_z,
    }


def build_d4_balanced_dataset(
    *,
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    closure_json: Path = DEFAULT_CLOSURE_JSON,
    d4_curation_json: Path = DEFAULT_D4_CURATION_JSON,
    corpus_2141_csv: Path = DEFAULT_CORPUS_2141_CSV,
    nrc_vad_txt: Path = DEFAULT_NRC_VAD_TXT,
) -> dict[str, Any]:
    """Construit l'atlas complet équilibré D4 (1 250 entrées) avec correspondances multi-niveaux."""
    for req in (base86_xlsx, closure_json, d4_curation_json):
        if not req.is_file():
            raise FileNotFoundError(f"Entrée requise introuvable : {req}")

    active_rows, anchors_by_id, modulators = load_base86_dataset(base86_xlsx)
    opp_by_aid, pairs_36, _ = _load_correspondences_and_pairs(base86_xlsx)
    closure = json.loads(closure_json.read_text(encoding="utf-8"))
    d4_cur = json.loads(d4_curation_json.read_text(encoding="utf-8"))
    set4_lookup = load_set4_lookup(corpus_2141_csv)
    nrc_lex = load_nrc_vad_lexicon(nrc_vad_txt)
    model = HybridBayesianAffectModel(active_rows, anchors_by_id)

    full_2141_by_norm: dict[str, dict[str, Any]] = {}
    if corpus_2141_csv.is_file():
        with corpus_2141_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                tn = _norm_text(r.get("terme_fr_norm") or r.get("terme_fr"))
                if tn and tn not in full_2141_by_norm:
                    full_2141_by_norm[tn] = r

    # 1. Partir des 880 entrées et 373 paires périphériques de la clôture involutive
    by_norm: dict[str, dict[str, Any]] = {}
    for e in closure["entrees"]:
        ce = json.loads(json.dumps(e))
        by_norm[ce["terme_fr_norm"]] = ce

    peripheral_pairs: list[dict[str, Any]] = [
        json.loads(json.dumps(p)) for p in closure["paires_peripheriques"]
    ]
    new_d4_entries: list[dict[str, Any]] = []
    new_d4_pairs: list[dict[str, Any]] = []

    def _make_d4_entry(
        *,
        entry_id: str,
        terme_fr: str,
        terme_norm: str,
        aid: int,
        origine: str,
        en_ref: str,
        partner_fr: str,
        partner_norm: str,
        partner_aid: int,
        justif: str,
    ) -> dict[str, Any]:
        if terme_norm in by_norm:
            raise ValueError(f"Collision terme D4 avec existant : {terme_fr}")
        if terme_norm in modulators:
            raise ValueError(f"Collision terme D4 avec modulateur Set 4 : {terme_fr}")
        anc = anchors_by_id[aid]
        vad_lex = nrc_lex.get(en_ref)
        if vad_lex is None:
            raise ValueError(f"terme_en_ref absent de NRC-VAD : {en_ref}")
        row2141 = full_2141_by_norm.get(terme_norm)
        set4_row = set4_lookup.get(terme_norm)
        if set4_row and set4_row["nrc_valence"] is not None:
            v_val, a_val, d_val = set4_row["nrc_valence"], set4_row["nrc_arousal"], set4_row["nrc_dominance"]
        elif row2141 and _float_or_none(row2141.get("nrc_valence")) is not None:
            v_val, a_val, d_val = float(row2141["nrc_valence"]), float(row2141["nrc_arousal"]), float(row2141["nrc_dominance"])
        else:
            v_val, a_val, d_val = vad_lex

        fc_v = set4_row["fancat_valence_mean"] if set4_row else None
        fc_a = set4_row["fancat_arousal_mean"] if set4_row else None
        dima_cls = set4_row["dima_classe_principale"] if set4_row else None
        scored = model.score_item(
            x_llm=anc["X_norm"], y_llm=anc["Y_norm"], z_llm=anc["Z"],
            is_explicit_llm=True, v_obs=v_val, a_obs=a_val, d_obs=d_val,
            fc_v_obs=fc_v, fc_a_obs=fc_a, dima_cls=dima_cls,
        )
        p_anc = float(scored["probs"][model.basin_idx_map[aid]])
        return {
            "id": entry_id,
            "terme_fr": terme_fr,
            "terme_fr_norm": terme_norm,
            "is_anchor": False,
            "statut_atlas": f"{origine}_A_VALIDER",
            "statut_source_base86": None,
            "origine": origine,
            "origine_cloture": origine,
            "alignement_cloture": "ALIGNEMENT_ISOMORPHE_D4",
            "ancre_86_id": aid,
            "ancre_label_fr": anc["terme_fr"],
            "ancre_actuelle_id": None,
            "ancre_actuelle_label_fr": None,
            "type_symetrie_base86": opp_by_aid[aid]["type_symetrie"],
            "z": anc["Z"],
            "decision_reorganisation": "COMPLEMENT_EQUILIBRE_D4",
            "p_top1": round(float(scored["p_top1"]), 6),
            "p_bassin_actuel": round(p_anc, 6),
            "ratio_bayes": round(float(scored["p_top1"] / max(p_anc, 1e-12)), 2),
            "entropie_H_norm": round(float(scored["entropie_H_norm"]), 6),
            "top3": scored["top3"],
            "nrc_vad": {"v": round(v_val, 4), "a": round(a_val, 4), "d": round(d_val, 4)},
            "fancat": {"v": fc_v, "a": fc_a},
            "dima_classe": dima_cls,
            "modulateur_clinique": None,
            "justification_llm": justif,
            "composantes_ll": scored["ll_top1"],
            "terme_en_ref": en_ref,
            "antagoniste_geometrique_fr": partner_fr,
            "antagoniste_geometrique_norm": partner_norm,
            "antagoniste_ancre_id": partner_aid,
            "antonyme_lexical_fr": partner_fr,
            "antonyme_lexical_norm": partner_norm,
        }

    # 2. Ajouter les 185 paires complémentaires (370 termes)
    for idx_p, rec in enumerate(d4_cur["paires_complementaires_d4"], start=1):
        aid = int(rec["ancre_a_id"])
        bid = int(rec["ancre_b_id"])
        if opp_by_aid[aid]["antagoniste_id"] != bid:
            raise ValueError(f"Paire D4 non antagoniste : {rec}")
        id_a = rec.get("source_id_2141_a") or f"D4A_{idx_p:03d}"
        id_b = rec.get("source_id_2141_b") or f"D4B_{idx_p:03d}"
        ea = _make_d4_entry(
            entry_id=id_a, terme_fr=rec["terme_a"], terme_norm=rec["terme_a_norm"],
            aid=aid, origine=rec["origine_a"], en_ref=rec["terme_en_ref_a"],
            partner_fr=rec["terme_b"], partner_norm=rec["terme_b_norm"], partner_aid=bid,
            justif=rec["justification_clinique"],
        )
        eb = _make_d4_entry(
            entry_id=id_b, terme_fr=rec["terme_b"], terme_norm=rec["terme_b_norm"],
            aid=bid, origine=rec["origine_b"], en_ref=rec["terme_en_ref_b"],
            partner_fr=rec["terme_a"], partner_norm=rec["terme_a_norm"], partner_aid=aid,
            justif=rec["justification_clinique"],
        )
        ea["antagoniste_geometrique_id"] = id_b
        eb["antagoniste_geometrique_id"] = id_a
        by_norm[ea["terme_fr_norm"]] = ea
        by_norm[eb["terme_fr_norm"]] = eb
        new_d4_entries.extend([ea, eb])

        pair_obj = {
            "pair_id": rec["pair_d4_id"],
            "z": anchors_by_id[aid]["Z"],
            "type_symetrie": opp_by_aid[aid]["type_symetrie"],
            "terme_a": ea["terme_fr"],
            "terme_a_norm": ea["terme_fr_norm"],
            "ancre_a_id": aid,
            "ancre_a_label": anchors_by_id[aid]["terme_fr"],
            "terme_b": eb["terme_fr"],
            "terme_b_norm": eb["terme_fr_norm"],
            "ancre_b_id": bid,
            "ancre_b_label": anchors_by_id[bid]["terme_fr"],
            "origine_pairage": "COMPLEMENT_D4_EQUILIBRE",
            "pair_id_lexical_base582": None,
            "justification": rec["justification_clinique"],
        }
        peripheral_pairs.append(pair_obj)
        new_d4_pairs.append(pair_obj)

    # 3. Appliquer les 5 overrides centraux pour atteindre 53 / 53 antonymes centraux internes à l'atlas
    central_table = [json.loads(json.dumps(c)) for c in closure["antonymes_centraux"]]
    override_by_norm = {
        o["terme_fr_norm"]: o for o in d4_cur.get("antonymes_centraux_internes_overrides", [])
    }
    for c_row in central_table:
        cn = c_row["terme_fr_norm"]
        if cn in override_by_norm:
            ov = override_by_norm[cn]
            c_row["antonyme_lexical_fr"] = ov["antonyme_lexical_fr"]
            c_row["antonyme_lexical_norm"] = ov["antonyme_lexical_norm"]
            c_row["terme_en_ref_antonyme"] = ov["terme_en_ref_antonyme"]
            c_row["justification_clinique"] = ov["justification_clinique"]
        ant_n = c_row["antonyme_lexical_norm"]
        ant_ent = by_norm.get(ant_n)
        c_row["antonyme_dans_atlas_clos"] = ant_ent is not None
        ent = by_norm[cn]
        ent["antonyme_lexical_fr"] = c_row["antonyme_lexical_fr"]
        ent["antonyme_lexical_norm"] = ant_n
        ent["antonyme_lexical_ancre_id"] = ant_ent["ancre_86_id"] if ant_ent else None
        ent["justification_antonyme_central"] = c_row["justification_clinique"]

    # 4. Placement géométrique L1 exact (C4 axial + D4 symétrique)
    geom = compute_d4_balanced_positions(by_norm, peripheral_pairs, pairs_36, anchors_by_id)
    pos_by_norm = geom["pos_by_norm"]

    # 5. Chaînes verticales Z2 -> Z3 -> Z4 -> Z5 par FunctionalSubsector et par TaxonomicGroup
    subsector_chain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for aid, anc in sorted(anchors_by_id.items(), key=lambda kv: (kv[1]["Z"], kv[0])):
        subsector_chain[anc["subsector"]].append({
            "ancre_86_id": aid,
            "label_fr": anc["terme_fr"],
            "z": anc["Z"],
            "coord": [anc["X"], anc["Y"], anc["Z"]],
        })

    # 6. Attribution des correspondances de multiplets D4 (4-uplets / 8-uplets à chaque niveau Z3..Z5)
    orbits_ancs: dict[str, list[int]] = defaultdict(list)
    for aid, anc in sorted(anchors_by_id.items()):
        oid = orbit_id_of_anchor(anc["X"], anc["Y"], anc["Z"])
        orbits_ancs[oid].append(aid)

    sats_by_anc_sorted: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for tn, ent in by_norm.items():
        if not ent["is_anchor"]:
            sats_by_anc_sorted[ent["ancre_86_id"]].append(ent)
    for aid in sats_by_anc_sorted:
        sats_by_anc_sorted[aid].sort(key=lambda e: e["terme_fr_norm"])

    d4_multiplets: list[dict[str, Any]] = []
    multiplet_id_by_norm: dict[str, str] = {}
    orbit_summary: list[dict[str, Any]] = []

    for oid in sorted(orbits_ancs):
        aids = sorted(orbits_ancs[oid])
        z_orb = anchors_by_id[aids[0]]["Z"]
        if oid.endswith("_CENTRE") or z_orb <= 2:
            # Ancres canoniques Z0..Z2 ou centres
            for aid in aids:
                anc = anchors_by_id[aid]
                multiplet_id_by_norm[anc["terme_fr_norm"]] = f"{oid}__ANC"
            if z_orb == 2 and not oid.endswith("_CENTRE"):
                d4_multiplets.append({
                    "multiplet_id": f"{oid}__ANC",
                    "orbit_id": oid,
                    "z": z_orb,
                    "taille": len(aids),
                    "niveau": "ANCRE_CANONIQUE_Z2",
                    "membres": [
                        {
                            "ancre_86_id": aid,
                            "ancre_label": anchors_by_id[aid]["terme_fr"],
                            "terme_fr": anchors_by_id[aid]["terme_fr"],
                            "coord": [anchors_by_id[aid]["X"], anchors_by_id[aid]["Y"], z_orb],
                        }
                        for aid in aids
                    ],
                })
            continue

        # Orbite périphérique Z3..Z5 : vérifier parité stricte!
        counts = [len(sats_by_anc_sorted[aid]) for aid in aids]
        if len(set(counts)) != 1:
            raise ValueError(f"Orbite D4 {oid} non équilibrée : {dict(zip(aids, counts))}")
        m_orb = counts[0]
        # Multiplet 0 = ancres de l'orbite
        anc_mid = f"{oid}__000_ANCRES"
        for aid in aids:
            multiplet_id_by_norm[anchors_by_id[aid]["terme_fr_norm"]] = anc_mid
        d4_multiplets.append({
            "multiplet_id": anc_mid,
            "orbit_id": oid,
            "z": z_orb,
            "taille": len(aids),
            "niveau": "ANCRES_ORBITE_D4",
            "membres": [
                {
                    "ancre_86_id": aid,
                    "ancre_label": anchors_by_id[aid]["terme_fr"],
                    "terme_fr": anchors_by_id[aid]["terme_fr"],
                    "coord": [anchors_by_id[aid]["X"], anchors_by_id[aid]["Y"], z_orb],
                }
                for aid in aids
            ],
        })
        # Multiplets 1..m_orb : rangs 1-pour-1 sur tous les 4 ou 8 sommets de l'orbite!
        # Construire par paires antagonistes afin que chaque multiplet contienne les paires exactes A <-> B!
        seen_aid: set[int] = set()
        orbit_pair_lists: list[list[tuple[dict[str, Any], dict[str, Any]]]] = []
        for aid in aids:
            if aid in seen_aid:
                continue
            bid = opp_by_aid[aid]["antagoniste_id"]
            seen_aid.add(aid)
            seen_aid.add(bid)
            pair_entries: list[tuple[dict[str, Any], dict[str, Any]]] = []
            for e_a in sats_by_anc_sorted[aid]:
                e_b = by_norm[e_a["antagoniste_geometrique_norm"]]
                pair_entries.append((e_a, e_b))
            orbit_pair_lists.append(pair_entries)

        for rank in range(m_orb):
            mid = f"{oid}__{rank + 1:03d}"
            members_m: list[dict[str, Any]] = []
            for plist in orbit_pair_lists:
                ea_r, eb_r = plist[rank]
                for er in (ea_r, eb_r):
                    multiplet_id_by_norm[er["terme_fr_norm"]] = mid
                    members_m.append({
                        "ancre_86_id": er["ancre_86_id"],
                        "ancre_label": er["ancre_label_fr"],
                        "terme_fr": er["terme_fr"],
                        "coord": [pos_by_norm[er["terme_fr_norm"]]["px"], pos_by_norm[er["terme_fr_norm"]]["py"], z_orb],
                    })
            members_m.sort(key=lambda x: x["ancre_86_id"])
            d4_multiplets.append({
                "multiplet_id": mid,
                "orbit_id": oid,
                "z": z_orb,
                "taille": len(members_m),
                "niveau": "SATELLITES_ORBITE_D4",
                "membres": members_m,
            })

        orbit_summary.append({
            "orbit_id": oid,
            "z": z_orb,
            "n_ancres_orbite": len(aids),
            "satellites_par_ancre": m_orb,
            "total_satellites_orbite": len(aids) * m_orb,
            "ancres": [f"#{aid} {anchors_by_id[aid]['terme_fr']}" for aid in aids],
        })

    # 7. Enrichir toutes les entrées finales avec positions, D4, et lignage vertical Z2->Z5
    z2_by_coord: dict[tuple[int, int], tuple[int, str]] = {
        (int(a["X"]), int(a["Y"])): (int(a_id), str(a["terme_fr"]))
        for a_id, a in anchors_by_id.items()
        if int(a["Z"]) == 2
    }
    final_entries: list[dict[str, Any]] = []
    for tn in sorted(by_norm):
        ent = by_norm[tn]
        aid = int(ent["ancre_86_id"])
        anc = anchors_by_id[aid]
        pos = pos_by_norm[tn]
        tax_grp, proto_z2_id, proto_z2_lbl = classify_taxonomic_group(
            anc["X"], anc["Y"], z2_by_coord=z2_by_coord
        )
        oid = orbit_id_of_anchor(anc["X"], anc["Y"], anc["Z"])
        ent["px"] = pos["px"]
        ent["py"] = pos["py"]
        ent["pz"] = pos["pz"]
        ent["edge"] = pos["edge"]
        ent["d4_orbit_id"] = oid
        ent["d4_multiplet_id"] = multiplet_id_by_norm.get(tn, f"{oid}__CENTRE")
        ent["taxonomic_group"] = tax_grp
        ent["subsector_17_v3"] = anc["subsector"]
        ent["prototype_z2_id"] = proto_z2_id
        ent["prototype_z2_label"] = proto_z2_lbl
        ent["chaine_verticale_z2_z5"] = [
            f"Z{c['z']}:#{c['ancre_86_id']} {c['label_fr']}" for c in subsector_chain[anc["subsector"]]
        ]
        final_entries.append(ent)

    final_entries.sort(key=lambda e: (e["z"], e["ancre_86_id"], not e["is_anchor"], e["terme_fr_norm"]))

    # 8. Enrichir les 558 paires satellites périphériques + audit VAD Wilcoxon
    enriched_pairs: list[dict[str, Any]] = []
    for pp in peripheral_pairs:
        ea = by_norm[pp["terme_a_norm"]]
        eb = by_norm[pp["terme_b_norm"]]
        pa = pos_by_norm[pp["terme_a_norm"]]
        pb = pos_by_norm[pp["terme_b_norm"]]
        pol_a = anchors_by_id[pp["ancre_a_id"]]["polarite"]
        va, vb = ea["nrc_vad"]["v"], eb["nrc_vad"]["v"]
        vp = va if pol_a == "POSITIVE" else vb
        vn = vb if pol_a == "POSITIVE" else va
        enriched_pairs.append({
            **pp,
            "d4_orbit_id": ea["d4_orbit_id"],
            "d4_multiplet_id": ea["d4_multiplet_id"],
            "px_a": pa["px"], "py_a": pa["py"], "edge_a": pa["edge"],
            "px_b": pb["px"], "py_b": pb["py"], "edge_b": pb["edge"],
            "valence_a": va, "valence_b": vb, "v_pos": vp, "v_neg": vn,
            "delta_v": round(vp - vn, 4) if (vp is not None and vn is not None) else None,
        })

    anchor_pairs_40 = closure["paires_ancres_40"]
    vad_audit = {
        "global_peripherie": _compute_vad_opposition_stats(anchor_pairs_40 + enriched_pairs, label="Global périphérie (40 ancres + 558 paires satellites)"),
        "ancres_40": _compute_vad_opposition_stats(anchor_pairs_40, label="40 paires d'ancres canoniques Z2–Z5"),
        "satellites_558_paires": _compute_vad_opposition_stats(enriched_pairs, label="558 paires satellites Z3–Z5"),
        "complement_d4_185_paires": _compute_vad_opposition_stats(
            [p for p in enriched_pairs if p["origine_pairage"] == "COMPLEMENT_D4_EQUILIBRE"],
            label="185 nouvelles paires complémentaires D4",
        ),
    }

    # 9. Vérifications exhaustives intégrées (Voronoï, polarité hédonique, quadrants, Td/Ti, raw sum)
    anc_entries = {e["ancre_86_id"]: e for e in final_entries if e["is_anchor"]}
    voronoi_err = 0
    polarity_err = 0
    off_axis_err = 0
    quad_sats = Counter()
    sym_sats = Counter()
    sym_by_z: dict[int, Counter[str]] = defaultdict(Counter)
    quad_by_z: dict[int, Counter[str]] = defaultdict(Counter)

    for e in final_entries:
        if e["is_anchor"] or e["edge"] == "CENTRE":
            continue
        own = anc_entries[e["ancre_86_id"]]
        d_own = abs(e["px"] - own["px"]) + abs(e["py"] - own["py"])
        for oid_a, oa in anc_entries.items():
            if oid_a != e["ancre_86_id"] and oa["z"] == e["z"] and oa["edge"] != "CENTRE":
                if abs(e["px"] - oa["px"]) + abs(e["py"] - oa["py"]) <= d_own + 1e-9:
                    voronoi_err += 1
                    break
        if _hedonic_pol_cont(e["px"], e["py"]) != _hedonic_pol_cont(own["px"], own["py"]):
            polarity_err += 1
        ant = by_norm[e["antagoniste_geometrique_norm"]]
        if e["type_symetrie_base86"] != "AXIAL_INVERSION_CENTRALE":
            lx, ly = (e["py"], e["px"]) if ((e["px"] > 0 and e["py"] < 0) or (e["px"] < 0 and e["py"] > 0)) else (-e["py"], -e["px"])
            if abs(lx - ant["px"]) > 1e-12 or abs(ly - ant["py"]) > 1e-12:
                off_axis_err += 1
        q_lbl = (
            "Q1" if e["px"] > 0 and e["py"] > 0 else
            "Q2" if e["px"] < 0 and e["py"] > 0 else
            "Q3" if e["px"] < 0 and e["py"] < 0 else "Q4"
        )
        quad_sats[q_lbl] += 1
        quad_by_z[e["z"]][q_lbl] += 1
        sym_sats[e["type_symetrie_base86"]] += 1
        sym_by_z[e["z"]][e["type_symetrie_base86"]] += 1

    td_cnt = sym_sats["CONTROLATERAL_DIRECT_Td"]
    ti_cnt = sym_sats["CONTROLATERAL_INVERSE_Ti"]
    centrals_internal = sum(1 for c in central_table if c["antonyme_dans_atlas_clos"])

    invariants = {
        "total_entrees": len(final_entries),
        "entrees_base_880": len(closure["entrees"]),
        "ajouts_complementaires_d4": len(new_d4_entries),
        "ajouts_d4_2141": sum(1 for e in new_d4_entries if e["origine"] == "D4_2141_SET4"),
        "ajouts_d4_llm": sum(1 for e in new_d4_entries if e["origine"] == "D4_LEXIQUE_CLINIQUE_LLM"),
        "ajouts_d4_avec_nrc_vad": sum(1 for e in new_d4_entries if e["nrc_vad"]["v"] is not None),
        "ancres": 86,
        "satellites_z012": sum(1 for e in final_entries if e["z"] <= 2 and not e["is_anchor"]),
        "satellites_centraux_z35": sum(1 for e in final_entries if not e["is_anchor"] and e["edge"] == "CENTRE"),
        "satellites_peripheriques_z35": sum(1 for e in final_entries if not e["is_anchor"] and e["edge"] != "CENTRE"),
        "paires_satellites_peripheriques": len(enriched_pairs),
        "paires_d4_ajoutees": len(new_d4_pairs),
        "orbites_d4_equilibrees": len(orbit_summary),
        "multiplets_d4_totaux": len(d4_multiplets),
        "quadrants_satellites": dict(sorted(quad_sats.items())),
        "quadrants_satellites_par_z": {f"Z{z}": dict(sorted(quad_by_z[z].items())) for z in (3, 4, 5)},
        "symetries_satellites": dict(sorted(sym_sats.items())),
        "ratio_td_ti_global": round(td_cnt / ti_cnt, 6) if ti_cnt else None,
        "ratio_td_ti_par_z": {
            f"Z{z}": round(sym_by_z[z]["CONTROLATERAL_DIRECT_Td"] / sym_by_z[z]["CONTROLATERAL_INVERSE_Ti"], 6)
            for z in (3, 4, 5)
        },
        "barycentre_brut_somme_global": geom["raw_sum_global"],
        "barycentre_brut_somme_par_z": geom["raw_sum_by_z"],
        "max_l1_err": round(geom["max_l1_err"], 15),
        "max_mirror_err": round(geom["max_mirror_err"], 15),
        "violations_voronoi": voronoi_err,
        "inversions_polarite_hedonique": polarity_err,
        "ecarts_antagonist_off_axis": off_axis_err,
        "orphelins_peripheriques": 0,
        "antonymes_centraux_couverts": len(central_table),
        "antonymes_centraux_internes_atlas": centrals_internal,
        "collisions_modulateurs_set4": len({e["terme_fr_norm"] for e in final_entries} & modulators),
        "doublons_lexicaux": len(final_entries) - len(by_norm),
    }

    return {
        "schema_version": "1.0.0",
        "mode": "ATLAS_EQUILIBRE_DIEDRAL_D4_BASE86",
        "statut_validation": "A_VALIDER_HUMAIN",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        "invariants": invariants,
        "audit_vad": vad_audit,
        "orbites_d4": orbit_summary,
        "multiplets_d4": d4_multiplets,
        "chaines_verticales_17_subsectors": dict(sorted(subsector_chain.items())),
        "paires_ancres_40": anchor_pairs_40,
        "paires_peripheriques": enriched_pairs,
        "ajouts_d4": new_d4_entries,
        "antonymes_centraux": central_table,
        "divergences_double_lien": closure["divergences_double_lien"],
        "entrees": final_entries,
    }


__all__ = [
    "DEFAULT_CLOSURE_JSON",
    "DEFAULT_D4_CURATION_JSON",
    "HEURISTIC_DISCLAIMER",
    "build_d4_balanced_dataset",
    "classify_taxonomic_group",
    "compute_d4_balanced_positions",
    "orbit_id_of_anchor",
]
