#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe N1 — Audit des manques de symétrie et construction du sous-maillage
normothymique équilibré (quota uniforme k = 1, 158 entrées, barycentre (0, 0)).

Lit strictement `data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx` (`01_Bassins_Cliniques_Actifs`,
`02_46_Correspondances_Base86`, `03_Paires_Lexicales_Base86`) et optionnellement
`reports/catalogue_antonymes_a5_a_valider.json` sans jamais modifier les fichiers
formels ni les 582 entrées sources.

Génère de façon 100 % déterministe :
  - `reports/audit_normothymic_mesh_k1.csv`
  - `config/normothymic_mesh_k1.json`

Politique FAIR4RS : en l'absence du classeur source, affiche `[SKIP]` propre
(code 0, ou 1 si `--require-inputs`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import openpyxl

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[0]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_base86_clinique import (  # noqa: E402
    _configure_stdio,
    _rel_posix,
    _write_csv_atomic,
    _write_text_atomic,
)
from scripts.decouple_antagonism_base86 import (  # noqa: E402
    antagonist_point,
    classify_symmetry_base86,
)

DEFAULT_BASE86_XLSX = REPO_ROOT / "data" / "CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx"
DEFAULT_A5_CATALOG_JSON = REPO_ROOT / "reports" / "catalogue_antonymes_a5_a_valider.json"
DEFAULT_AUDIT_CSV = REPO_ROOT / "reports" / "audit_normothymic_mesh_k1.csv"
DEFAULT_CONFIG_JSON = REPO_ROOT / "config" / "normothymic_mesh_k1.json"

EDGE_OFFSET_T = 0.3125  # 5/16 exact dyadic float (|delta| = 0 sur l'arête L1)

SYM_SHORT_MAP: dict[str, str] = {
    "AXIAL_INVERSION_CENTRALE": "AXIAL",
    "DIAGONAL_INVERSION_CENTRALE": "DIAGONAL",
    "CONTROLATERAL_DIRECT_Td": "Td",
    "CONTROLATERAL_INVERSE_Ti": "Ti",
}

INVOLUTIVE_OP_LABEL: dict[str, str] = {
    "AXIAL": "(-X,-Y,Z)",
    "DIAGONAL": "(-X,-Y,Z)",
    "Td": "(Y,X,Z)",
    "Ti": "(-Y,-X,Z)",
}

EXPECTED_QUOTAS_GLOBAL: dict[str, int] = {
    "AXIAL": 6,
    "DIAGONAL": 6,
    "Td": 12,
    "Ti": 12,
}

EXPECTED_QUOTAS_BY_Z: dict[int, dict[str, int]] = {
    3: {"AXIAL": 2, "DIAGONAL": 2, "Td": 2, "Ti": 2},
    4: {"AXIAL": 2, "DIAGONAL": 2, "Td": 4, "Ti": 4},
    5: {"AXIAL": 2, "DIAGONAL": 2, "Td": 6, "Ti": 6},
}

EXPECTED_STRATA_TOTALS: dict[int, dict[str, int]] = {
    0: {"ancres": 1, "satellites": 0, "total": 1},
    1: {"ancres": 1, "satellites": 0, "total": 1},
    2: {"ancres": 9, "satellites": 0, "total": 9},
    3: {"ancres": 17, "satellites": 16, "total": 33},
    4: {"ancres": 25, "satellites": 24, "total": 49},
    5: {"ancres": 33, "satellites": 32, "total": 65},
}

AUDIT_CSV_FIELDNAMES: list[str] = [
    "pair_canon_id",
    "ordre_correspondance",
    "Z",
    "type_symetrie",
    "type_symetrie_base86",
    "ancre_A_id",
    "ancre_A",
    "coord_A",
    "ancre_B_id",
    "ancre_B",
    "coord_B",
    "nb_satellites_A_582",
    "nb_satellites_B_582",
    "nb_paires_isomorphes_existantes",
    "meilleure_paire_existante",
    "statut_quota_k1",
    "paire_k1_retenue",
    "terme_A_k1",
    "terme_B_k1",
    "present_A_base582",
    "present_B_base582",
    "nrc_v_A",
    "nrc_v_B",
    "delta_v",
    "origine",
    "justification",
]

# Fallback déterministe si le catalogue A5 n'est pas présent localement
FALLBACK_EMPTY_ANCHOR_PROPOSALS: dict[tuple[int, int], tuple[str, str, str]] = {
    (13, 14): (
        "gaieté",
        "fadeur",
        "Sur Z3 Enthousiasme↔Ennui, la gaieté enjouée répond à la fadeur terne (proposition clinique à valider).",
    ),
    (34, 49): (
        "cupidité",
        "charité",
        "Sur Z4 Envie↔Admiration, à la cupidité envieuse répond la charité désintéressée (proposition clinique à valider).",
    ),
    (41, 47): (
        "stase",
        "vivacité",
        "Sur Z4 Vide↔Épanouissement, à la stase vide répond la vivacité épanouie (proposition clinique à valider).",
    ),
    (59, 74): (
        "cuirasse",
        "hypersensibilité",
        "Sur Z5 Invulnérabilité↔Vulnérabilité, à la cuirasse impassible répond l'hypersensibilité (proposition clinique à valider).",
    ),
    (62, 80): (
        "désillusionnement",
        "attirance",
        "Sur Z5 Désenchantement↔Enchantement, au désillusionnement répond l'attirance enchantée (proposition clinique à valider).",
    ),
    (63, 81): (
        "sévérité",
        "indulgence",
        "Sur Z5 Intolérance↔Tolérance, à la sévérité répond l'indulgence tolérante (proposition clinique à valider).",
    ),
    (64, 82): (
        "Révolte",
        "équité",
        "Sur Z5 Injustice↔Justice, à la révolte face à l'injustice répond l'équité (proposition clinique à valider).",
    ),
    (67, 73): (
        "constance",
        "hâte",
        "Sur Z5 Patience↔Impatience, à la constance patiente répond la hâte fébrile (proposition clinique à valider).",
    ),
}


def _clean_zero(val: float) -> float:
    return 0.0 if abs(val) < 1e-12 else float(val)


def _float_or_none(val: Any) -> float | None:
    if val is None or val == "":
        return None
    return float(val)


def _norm(text: str) -> str:
    return str(text).strip().lower()


def _edge_of_point(px: float, py: float) -> str:
    if px < 0 and py > 0:
        return "NW"
    if px > 0 and py < 0:
        return "SE"
    if px > 0 and py > 0:
        return "NE"
    if px < 0 and py < 0:
        return "SW"
    return "CENTRE"


def apply_k1_involution(
    px: float,
    py: float,
    pz: int,
    sym_short: str,
) -> tuple[float, float, int]:
    """Applique l'opérateur involutif exact correspondant au type de symétrie."""
    if sym_short in ("AXIAL", "DIAGONAL"):
        return _clean_zero(-px), _clean_zero(-py), pz
    if sym_short == "Td":
        return _clean_zero(py), _clean_zero(px), pz
    if sym_short == "Ti":
        return _clean_zero(-py), _clean_zero(-px), pz
    raise ValueError(f"Type de symétrie k=1 inconnu : {sym_short}")


def compute_k1_satellite_coords(
    xa: int,
    ya: int,
    xb: int,
    yb: int,
    z: int,
    sym_short: str,
    t: float = EDGE_OFFSET_T,
) -> tuple[tuple[float, float], tuple[float, float], str, str]:
    """
    Calcule les coordonnées L1 exactes `(pa, pb, edge_a, edge_b)` d'une paire satellite `k = 1`.

    Garantit :
      - `|px| + |py| == 2*z - 2` (delta = 0, sur l'arête L1 exacte)
      - un créneau symétrique de part et d'autre de chaque ancre (`d_L1(sat, ancre) = 2*t`)
      - `apply_k1_involution(pa, z, sym_short) == (pb, z)`
      - préservation exacte du barycentre `(0, 0)` par strate et globalement.
    """
    radius = 2 * z - 2
    if sym_short == "AXIAL":
        if xa == 0:
            pa = (t, radius - t) if ya > 0 else (-t, -radius + t)
        else:
            pa = (radius - t, -t) if xa > 0 else (-radius + t, t)
    elif sym_short == "DIAGONAL":
        if xa * ya < 0:
            pa = (xa + t, ya + t) if xa < 0 else (xa - t, ya - t)
        else:
            pa = (xa - t, ya + t) if xa > 0 else (xa + t, ya - t)
    elif sym_short == "Td":
        u = xa + ya
        u_new = u - 2.0 * t if u > 0 else u + 2.0 * t
        if xa < 0:
            pa = ((u_new - radius) / 2.0, (u_new + radius) / 2.0)
        else:
            pa = ((u_new + radius) / 2.0, (u_new - radius) / 2.0)
    elif sym_short == "Ti":
        v = ya - xa
        v_new = v - 2.0 * t if v > 0 else v + 2.0 * t
        if xa > 0:
            pa = ((radius - v_new) / 2.0, (radius + v_new) / 2.0)
        else:
            pa = ((-radius - v_new) / 2.0, (-radius + v_new) / 2.0)
    else:
        raise ValueError(f"Type de symétrie k=1 inconnu : {sym_short}")

    pa_clean = (_clean_zero(pa[0]), _clean_zero(pa[1]))
    pb_x, pb_y, _ = apply_k1_involution(pa_clean[0], pa_clean[1], z, sym_short)
    pb_clean = (pb_x, pb_y)

    # Garde de cohérence : B est bien à distance 2*t de son ancre (xb, yb)
    d_b = abs(pb_clean[0] - xb) + abs(pb_clean[1] - yb)
    if abs(d_b - 2.0 * t) > 1e-9:
        raise ValueError(
            f"Satellite B {pb_clean} trop éloigné de son ancre ({xb},{yb}) : d_L1={d_b}"
        )

    return pa_clean, pb_clean, _edge_of_point(*pa_clean), _edge_of_point(*pb_clean)


def _read_excel_sheets(
    xlsx_path: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        def read_sheet(sheet_name: str) -> list[dict[str, Any]]:
            ws = wb[sheet_name]
            it = ws.iter_rows(values_only=True)
            hdr = [str(c) for c in next(it)]
            rows: list[dict[str, Any]] = []
            for raw in it:
                if all(v is None for v in raw):
                    continue
                rows.append(dict(zip(hdr, raw)))
            return rows

        active_rows = read_sheet("01_Bassins_Cliniques_Actifs")
        corresp_rows = (
            read_sheet("02_46_Correspondances_Base86")
            if "02_46_Correspondances_Base86" in wb.sheetnames
            else []
        )
        paires_rows = read_sheet("03_Paires_Lexicales_Base86")
    finally:
        wb.close()
    return active_rows, corresp_rows, paires_rows


def _load_a5_propositions_by_anchor(
    a5_catalog_json: Path | None,
) -> dict[int, list[dict[str, Any]]]:
    if not a5_catalog_json or not a5_catalog_json.is_file():
        return {}
    payload = json.loads(a5_catalog_json.read_text(encoding="utf-8"))
    by_anchor: dict[int, list[dict[str, Any]]] = {}
    for entry in payload.get("entrees", []):
        if entry.get("statut_pairage") == "PROPOSITION_A5":
            by_anchor.setdefault(int(entry["ancre_86_id"]), []).append(entry)
    return by_anchor


def _extract_36_canonical_pairs(
    active_rows: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
) -> tuple[dict[int, dict[str, Any]], list[dict[str, Any]]]:
    anchors_by_id: dict[int, dict[str, Any]] = {}
    for row in active_rows:
        if row.get("statut_bassin") == "ANCRE_86":
            anchors_by_id[int(row["ancre_86_id"])] = row
    if len(anchors_by_id) != 86:
        raise ValueError(f"Attendu 86 ancres ANCRE_86, obtenu {len(anchors_by_id)}")

    pairs_36: list[dict[str, Any]] = []
    if corresp_rows:
        for c in corresp_rows:
            z_val = int(c["Z_86"])
            aid = int(c["ancre_A_id"])
            bid = int(c["ancre_B_id"])
            if z_val in (3, 4, 5) and aid != bid:
                sym_full = str(c["type_symetrie_base86"])
                pairs_36.append({
                    "ordre_correspondance": int(c["ordre_correspondance"]),
                    "z": z_val,
                    "type_symetrie_base86": sym_full,
                    "type_symetrie": SYM_SHORT_MAP[sym_full],
                    "ancre_A_id": aid,
                    "ancre_B_id": bid,
                })
    else:
        seen: set[tuple[int, int]] = set()
        ordre = 0
        for aid, anc in sorted(anchors_by_id.items()):
            z_val = int(anc["Z_86"])
            bid = int(anc["antagoniste_regulateur_86_id"])
            if z_val in (3, 4, 5) and aid != bid:
                key = (min(aid, bid), max(aid, bid))
                if key in seen:
                    continue
                seen.add(key)
                ordre += 1
                sym_full = str(anc["type_symetrie_base86"])
                pairs_36.append({
                    "ordre_correspondance": ordre,
                    "z": z_val,
                    "type_symetrie_base86": sym_full,
                    "type_symetrie": SYM_SHORT_MAP[sym_full],
                    "ancre_A_id": key[0],
                    "ancre_B_id": key[1],
                })

    if len(pairs_36) != 36:
        raise ValueError(f"Attendu 36 paires périphériques Z3..Z5, obtenu {len(pairs_36)}")

    pairs_36.sort(key=lambda p: (p["z"], p["type_symetrie"], p["ancre_A_id"]))
    for p in pairs_36:
        p["pair_canon_id"] = f"CANON_Z{p['z']}_{p['ordre_correspondance']:02d}"
    return anchors_by_id, pairs_36


def _select_best_isomorphic_pair(
    isos: list[dict[str, Any]],
    aid: int,
) -> tuple[dict[str, Any], str, str, float | None, float | None]:
    def score_key(p: dict[str, Any]) -> tuple[int, int, float, int, float, str]:
        va = _float_or_none(p.get("nrc_valence_a"))
        vb = _float_or_none(p.get("nrc_valence_b"))
        both_vad = 1 if (va is not None and vb is not None) else 0
        opp_sign = 1 if (both_vad and va * vb < 0) else 0
        abs_dv = abs(va - vb) if both_vad else -1.0
        one_vad = 1 if (va is not None or vb is not None) else 0
        max_abs_v = max(abs(va) if va is not None else -1.0, abs(vb) if vb is not None else -1.0)
        return (-both_vad, -opp_sign, -abs_dv, -one_vad, -max_abs_v, str(p["pair_id_lexical"]))

    best = sorted(isos, key=score_key)[0]
    if int(best["ancre_86_a_id"]) == aid:
        return (
            best,
            str(best["terme_a"]),
            str(best["terme_b"]),
            _float_or_none(best.get("nrc_valence_a")),
            _float_or_none(best.get("nrc_valence_b")),
        )
    return (
        best,
        str(best["terme_b"]),
        str(best["terme_a"]),
        _float_or_none(best.get("nrc_valence_b")),
        _float_or_none(best.get("nrc_valence_a")),
    )


def _select_internal_582_candidate(
    aid: int,
    bid: int,
    sats_a: list[dict[str, Any]],
    sats_b: list[dict[str, Any]],
    a5_by_anchor: dict[int, list[dict[str, Any]]],
    used_terms: set[str],
) -> tuple[str, str, str, str]:
    by_norm_a = {_norm(r["terme_fr_norm"]): r for r in sats_a}
    by_norm_b = {_norm(r["terme_fr_norm"]): r for r in sats_b}

    # Priorité (a1) : appariement interne Base 582 documenté (A5 N1 réciproque)
    n1_cands: list[tuple[int, int, float, str, str, str, str, str]] = []
    for e in a5_by_anchor.get(aid, []):
        if e.get("niveau_source") != "NIVEAU_1_INTERNE_582":
            continue
        tn_a = _norm(e["terme_fr_norm"])
        tn_b = _norm(e["antonyme_propose_norm"])
        if tn_a in used_terms or tn_b in used_terms:
            continue
        ra = by_norm_a.get(tn_a)
        rb = by_norm_b.get(tn_b)
        if ra and rb:
            va = _float_or_none(ra.get("nrc_valence"))
            vb = _float_or_none(rb.get("nrc_valence"))
            bv = 1 if (va is not None and vb is not None) else 0
            opp = 1 if (bv and va * vb < 0) else 0
            dv = abs(va - vb) if bv else -1.0
            n1_cands.append((
                -bv,
                -opp,
                -dv,
                tn_a,
                tn_b,
                str(ra["terme_fr"]),
                str(rb["terme_fr"]),
                str(e.get("justification_clinique") or "Appariement interne réciproque Base 582."),
            ))
    if n1_cands:
        n1_cands.sort()
        top = n1_cands[0]
        return top[5], top[6], "PAIRE_INTERNE_582_A5_N1", top[7]

    # Priorité (a2) : association clinique miroir tirée des bassins A et B de la base 582
    mirror_cands: list[tuple[int, int, int, float, str, str, str, str]] = []
    for ra in sats_a:
        tn_a = _norm(ra["terme_fr_norm"])
        if tn_a in used_terms:
            continue
        for rb in sats_b:
            tn_b = _norm(rb["terme_fr_norm"])
            if tn_b in used_terms or tn_b == tn_a:
                continue
            va = _float_or_none(ra.get("nrc_valence"))
            vb = _float_or_none(rb.get("nrc_valence"))
            bv = 1 if (va is not None and vb is not None) else 0
            opp = 1 if (bv and va * vb < 0) else 0
            dv = abs(va - vb) if bv else -1.0
            non_parox = int(
                ra.get("modulateur_clinique") != "intensite_paroxystique"
                and rb.get("modulateur_clinique") != "intensite_paroxystique"
            )
            mirror_cands.append((
                -bv,
                -opp,
                -non_parox,
                -dv,
                tn_a,
                tn_b,
                str(ra["terme_fr"]),
                str(rb["terme_fr"]),
            ))
    if not mirror_cands:
        raise ValueError(f"Aucune paire interne 582 disponible pour ({aid}, {bid})")
    mirror_cands.sort()
    top_m = mirror_cands[0]
    justif = (
        f"Association clinique miroir interne Base 582 entre bassins #{aid} et #{bid} "
        "(priorité double couverture NRC-VAD, opposition de valence et modération normothymique)."
    )
    return top_m[6], top_m[7], "PAIRE_INTERNE_582_MIROIR", justif


def _select_clinical_proposal_candidate(
    aid: int,
    bid: int,
    anc_a: dict[str, Any],
    anc_b: dict[str, Any],
    sats_a: list[dict[str, Any]],
    sats_b: list[dict[str, Any]],
    a5_by_anchor: dict[int, list[dict[str, Any]]],
    used_terms: set[str],
) -> tuple[str, str, str, str]:
    pop_is_a = bool(sats_a)
    pop_id = aid if pop_is_a else bid
    pop_anc = anc_a if pop_is_a else anc_b
    pop_sats = sats_a if pop_is_a else sats_b
    pop_pol = str(pop_anc["polarite_hedonique_ancre"])
    by_norm_p = {_norm(r["terme_fr_norm"]): r for r in pop_sats}

    cands: list[tuple[int, int, int, float, int, str, str, str, str, str]] = []
    for e in a5_by_anchor.get(pop_id, []):
        cand_norm = _norm(e["antonyme_propose_norm"])
        tn_p = _norm(e["terme_fr_norm"])
        if cand_norm in used_terms or tn_p in used_terms or cand_norm == tn_p:
            continue
        rp = by_norm_p.get(tn_p)
        if not rp:
            continue
        vp = _float_or_none(rp.get("nrc_valence"))
        has_v = 1 if vp is not None else 0
        coh = 1 if (
            has_v
            and ((pop_pol == "POSITIVE" and vp > 0) or (pop_pol == "NEGATIVE" and vp < 0))
        ) else 0
        non_parox = int(rp.get("modulateur_clinique") != "intensite_paroxystique")
        abs_v = abs(vp) if has_v else -1.0
        is_n2 = int(e.get("niveau_source") == "NIVEAU_2_CORPUS_2141")
        cands.append((
            -non_parox,
            -has_v,
            -coh,
            -abs_v,
            -is_n2,
            tn_p,
            cand_norm,
            str(rp["terme_fr"]),
            str(e["antonyme_propose_fr"]),
            str(e.get("justification_clinique") or ""),
        ))

    if cands:
        cands.sort()
        top = cands[0]
        tp, tm, justif = top[7], top[8], top[9]
        ta, tb = (tp, tm) if pop_is_a else (tm, tp)
        return ta, tb, "PROPOSITION_CLINIQUE_A_VALIDER", justif

    pair_key = (min(aid, bid), max(aid, bid))
    if pair_key in FALLBACK_EMPTY_ANCHOR_PROPOSALS:
        t_min, t_max, justif = FALLBACK_EMPTY_ANCHOR_PROPOSALS[pair_key]
        ta, tb = (t_min, t_max) if aid == pair_key[0] else (t_max, t_min)
        return ta, tb, "PROPOSITION_CLINIQUE_A_VALIDER", justif
    raise ValueError(f"Aucune proposition clinique disponible pour ({aid}, {bid})")


def _vad_dict(row: dict[str, Any] | None) -> dict[str, float | None]:
    if row is None:
        return {"v": None, "a": None, "d": None}
    return {
        "v": _float_or_none(row.get("nrc_valence")),
        "a": _float_or_none(row.get("nrc_arousal")),
        "d": _float_or_none(row.get("nrc_dominance")),
    }


def build_normothymic_mesh_k1(
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    a5_catalog_json: Path | None = DEFAULT_A5_CATALOG_JSON,
    audit_csv_out: Path = DEFAULT_AUDIT_CSV,
    config_json_out: Path = DEFAULT_CONFIG_JSON,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    """Construit l'audit CSV et la table figée `normothymic_mesh_k1.json` (158 entrées)."""
    if not base86_xlsx.is_file():
        msg = f"[SKIP] Classeur source absent : {_rel_posix(base86_xlsx)}"
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    active_rows, corresp_rows, paires_rows = _read_excel_sheets(base86_xlsx)
    a5_by_anchor = _load_a5_propositions_by_anchor(a5_catalog_json)
    anchors_by_id, pairs_36 = _extract_36_canonical_pairs(active_rows, corresp_rows)

    by_anchor_sats: dict[int, list[dict[str, Any]]] = {aid: [] for aid in range(1, 87)}
    by_anchor_term_norm: dict[tuple[int, str], dict[str, Any]] = {}
    for row in active_rows:
        aid = int(row["ancre_86_id"])
        by_anchor_term_norm[(aid, _norm(row["terme_fr_norm"]))] = row
        if row.get("statut_bassin") != "ANCRE_86":
            by_anchor_sats[aid].append(row)

    iso_by_canon: dict[tuple[int, int], list[dict[str, Any]]] = {}
    total_iso_pairs = 0
    for p in paires_rows:
        if p.get("alignement_geo_lexical") != "ALIGNEMENT_ISOMORPHE":
            continue
        total_iso_pairs += 1
        pa_id = int(p["ancre_86_a_id"])
        pb_id = int(p["ancre_86_b_id"])
        iso_by_canon.setdefault((min(pa_id, pb_id), max(pa_id, pb_id)), []).append(p)
    if total_iso_pairs != 42:
        raise ValueError(f"Attendu 42 paires ALIGNEMENT_ISOMORPHE, obtenu {total_iso_pairs}")

    used_terms: set[str] = {_norm(anc["terme_fr_norm"]) for anc in anchors_by_id.values()}
    if len(used_terms) != 86:
        raise ValueError(f"Les 86 ancres ne sont pas toutes distinctes ({len(used_terms)})")

    audit_rows: list[dict[str, Any]] = []
    config_pairs: list[dict[str, Any]] = []
    mesh_points: list[tuple[int, float, float]] = [
        (int(anc["Z_86"]), float(anc["X_86"]), float(anc["Y_86"]))
        for anc in anchors_by_id.values()
    ]
    max_l1_err = 0.0

    for p in pairs_36:
        aid = int(p["ancre_A_id"])
        bid = int(p["ancre_B_id"])
        z_val = int(p["z"])
        sym_short = str(p["type_symetrie"])
        sym_full = str(p["type_symetrie_base86"])
        anc_a = anchors_by_id[aid]
        anc_b = anchors_by_id[bid]
        xa, ya = int(anc_a["X_86"]), int(anc_a["Y_86"])
        xb, yb = int(anc_b["X_86"]), int(anc_b["Y_86"])
        sats_a = by_anchor_sats[aid]
        sats_b = by_anchor_sats[bid]

        canon_key = (min(aid, bid), max(aid, bid))
        isos = iso_by_canon.get(canon_key, [])

        if isos:
            best_iso, ta, tb, _, _ = _select_best_isomorphic_pair(isos, aid)
            best_existing_str = f"{ta} ↔ {tb}"
            statut_quota = "COUVERT_EXACT"
            origine = "ISOMORPHE_582_EXACT"
            justif = (
                f"Paire isomorphe réciproque active ({best_iso['pair_id_lexical']}), "
                "sélectionnée selon double couverture NRC-VAD, opposition de signe et |ΔV| maximal."
            )
            present_a = True
            present_b = True
        else:
            best_existing_str = ""
            statut_quota = "A_COMPLETER_CANDIDAT"
            if sats_a and sats_b:
                ta, tb, origine, justif = _select_internal_582_candidate(
                    aid, bid, sats_a, sats_b, a5_by_anchor, used_terms
                )
                present_a = True
                present_b = True
            else:
                ta, tb, origine, justif = _select_clinical_proposal_candidate(
                    aid, bid, anc_a, anc_b, sats_a, sats_b, a5_by_anchor, used_terms
                )
                present_a = (aid, _norm(ta)) in by_anchor_term_norm
                present_b = (bid, _norm(tb)) in by_anchor_term_norm

        tn_a = _norm(ta)
        tn_b = _norm(tb)
        if tn_a in used_terms or tn_b in used_terms or tn_a == tn_b:
            raise ValueError(f"Collision lexicale k=1 détectée : {ta} <-> {tb}")
        used_terms.add(tn_a)
        used_terms.add(tn_b)

        row_a = by_anchor_term_norm.get((aid, tn_a))
        row_b = by_anchor_term_norm.get((bid, tn_b))
        vad_a = _vad_dict(row_a)
        vad_b = _vad_dict(row_b)
        va, vb = vad_a["v"], vad_b["v"]
        delta_v = round(abs(va - vb), 4) if (va is not None and vb is not None) else None

        pa, pb, edge_a, edge_b = compute_k1_satellite_coords(xa, ya, xb, yb, z_val, sym_short)
        radius = 2 * z_val - 2
        max_l1_err = max(
            max_l1_err,
            abs(abs(pa[0]) + abs(pa[1]) - radius),
            abs(abs(pb[0]) + abs(pb[1]) - radius),
        )
        # Involutivité stricte f(f(p)) == p
        if apply_k1_involution(*apply_k1_involution(*pa, z_val, sym_short), sym_short) != (*pa, z_val):
            raise ValueError(f"Échec involutivité sur {ta}")
        if apply_k1_involution(*apply_k1_involution(*pb, z_val, sym_short), sym_short) != (*pb, z_val):
            raise ValueError(f"Échec involutivité sur {tb}")
        if antagonist_point(xa, ya, z_val) != (xb, yb, z_val):
            raise ValueError(f"Ancre antagoniste discordante pour {aid} <-> {bid}")

        mesh_points.append((z_val, pa[0], pa[1]))
        mesh_points.append((z_val, pb[0], pb[1]))

        audit_rows.append({
            "pair_canon_id": p["pair_canon_id"],
            "ordre_correspondance": p["ordre_correspondance"],
            "Z": z_val,
            "type_symetrie": sym_short,
            "type_symetrie_base86": sym_full,
            "ancre_A_id": aid,
            "ancre_A": str(anc_a["terme_fr"]),
            "coord_A": f"({xa},{ya},{z_val})",
            "ancre_B_id": bid,
            "ancre_B": str(anc_b["terme_fr"]),
            "coord_B": f"({xb},{yb},{z_val})",
            "nb_satellites_A_582": len(sats_a),
            "nb_satellites_B_582": len(sats_b),
            "nb_paires_isomorphes_existantes": len(isos),
            "meilleure_paire_existante": best_existing_str,
            "statut_quota_k1": statut_quota,
            "paire_k1_retenue": f"{ta} ↔ {tb}",
            "terme_A_k1": ta,
            "terme_B_k1": tb,
            "present_A_base582": present_a,
            "present_B_base582": present_b,
            "nrc_v_A": va,
            "nrc_v_B": vb,
            "delta_v": delta_v,
            "origine": origine,
            "justification": justif,
        })

        config_pairs.append({
            "pair_canon_id": p["pair_canon_id"],
            "ordre_correspondance": p["ordre_correspondance"],
            "z": z_val,
            "type_symetrie": sym_short,
            "type_symetrie_base86": sym_full,
            "operateur_involutif": INVOLUTIVE_OP_LABEL[sym_short],
            "statut_quota_k1": statut_quota,
            "origine": origine,
            "justification": justif,
            "ancre_a": {
                "id": aid,
                "label_fr": str(anc_a["terme_fr"]),
                "coord": [xa, ya, z_val],
            },
            "ancre_b": {
                "id": bid,
                "label_fr": str(anc_b["terme_fr"]),
                "coord": [xb, yb, z_val],
            },
            "satellite_a": {
                "terme_fr": ta,
                "terme_fr_norm": tn_a,
                "ancre_86_id": aid,
                "present_dans_base_582": present_a,
                "statut_bassin_source": str(row_a["statut_bassin"]) if row_a else "PROPOSITION_CLINIQUE_A_VALIDER",
                "modulateur_clinique": row_a.get("modulateur_clinique") if row_a else None,
                "px": pa[0],
                "py": pa[1],
                "pz": z_val,
                "edge": edge_a,
                "nrc_vad": vad_a,
            },
            "satellite_b": {
                "terme_fr": tb,
                "terme_fr_norm": tn_b,
                "ancre_86_id": bid,
                "present_dans_base_582": present_b,
                "statut_bassin_source": str(row_b["statut_bassin"]) if row_b else "PROPOSITION_CLINIQUE_A_VALIDER",
                "modulateur_clinique": row_b.get("modulateur_clinique") if row_b else None,
                "px": pb[0],
                "py": pb[1],
                "pz": z_val,
                "edge": edge_b,
                "nrc_vad": vad_b,
            },
            "delta_v": delta_v,
        })

    # Vérifications bloquantes des invariants avant écriture
    if len(config_pairs) != 36 or len(used_terms) != 158 or len(mesh_points) != 158:
        raise ValueError("Effectif maillage k=1 différent de 158 entrées / 36 paires.")

    quotas_global = dict(sorted(Counter(cp["type_symetrie"] for cp in config_pairs).items()))
    if quotas_global != EXPECTED_QUOTAS_GLOBAL:
        raise ValueError(f"Quotas globaux invalides : {quotas_global}")

    par_strate_z: dict[str, dict[str, Any]] = {}
    for z_val in range(6):
        anc_z = sum(1 for anc in anchors_by_id.values() if int(anc["Z_86"]) == z_val)
        pairs_z = [cp for cp in config_pairs if cp["z"] == z_val]
        sat_z = 2 * len(pairs_z)
        tot_z = anc_z + sat_z
        exp = EXPECTED_STRATA_TOTALS[z_val]
        if (anc_z, sat_z, tot_z) != (exp["ancres"], exp["satellites"], exp["total"]):
            raise ValueError(f"Effectif strate Z{z_val} invalide : {(anc_z, sat_z, tot_z)}")
        if z_val in EXPECTED_QUOTAS_BY_Z:
            qz = dict(sorted(Counter(cp["type_symetrie"] for cp in pairs_z).items()))
            if qz != EXPECTED_QUOTAS_BY_Z[z_val]:
                raise ValueError(f"Quotas strate Z{z_val} invalides : {qz}")
        pts_z = [(px, py) for pz, px, py in mesh_points if pz == z_val]
        sx_z = sum(px for px, _ in pts_z)
        sy_z = sum(py for _, py in pts_z)
        if abs(sx_z) >= 1e-12 or abs(sy_z) >= 1e-12:
            raise ValueError(f"Barycentre Z{z_val} non nul : ({sx_z}, {sy_z})")
        par_strate_z[f"Z{z_val}"] = {
            "ancres": anc_z,
            "satellites": sat_z,
            "total": tot_z,
            "paires_satellites": len(pairs_z),
            "sum_x": _clean_zero(sx_z),
            "sum_y": _clean_zero(sy_z),
        }

    sum_x = _clean_zero(sum(px for _, px, _ in mesh_points))
    sum_y = _clean_zero(sum(py for _, _, py in mesh_points))
    mean_x = _clean_zero(sum_x / len(mesh_points))
    mean_y = _clean_zero(sum_y / len(mesh_points))
    if abs(mean_x) >= 1e-12 or abs(mean_y) >= 1e-12 or max_l1_err >= 1e-12:
        raise ValueError(
            f"Invariant géométrique violé : mean=({mean_x}, {mean_y}), max_l1_err={max_l1_err}"
        )

    origin_counts = dict(sorted(Counter(cp["origine"] for cp in config_pairs).items()))
    statut_counts = dict(sorted(Counter(cp["statut_quota_k1"] for cp in config_pairs).items()))

    config_payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "mode": "MAILLAGE_NORMOTHYMIQUE_K1",
        "quota_k": 1,
        "statut_validation": "A_VALIDER_HUMAIN",
        "edge_offset_t": EDGE_OFFSET_T,
        "source_workbook": _rel_posix(base86_xlsx),
        "invariants": {
            "total_entrees": 158,
            "ancres": 86,
            "ancres_sanctuarisees_z012": 11,
            "satellites_z012": 0,
            "satellites_z345": 72,
            "paires_satellites_z345": 36,
            "quotas_symetrie": quotas_global,
            "ratio_td_ti": round(quotas_global["Td"] / quotas_global["Ti"], 6),
            "par_strate_z": par_strate_z,
            "sum_x": sum_x,
            "sum_y": sum_y,
            "mean_x": mean_x,
            "mean_y": mean_y,
            "max_l1_err": round(max_l1_err, 12),
            "repartition_statuts": statut_counts,
            "repartition_origines": origin_counts,
        },
        "paires_satellites": config_pairs,
    }

    _write_csv_atomic(audit_csv_out, AUDIT_CSV_FIELDNAMES, audit_rows)
    _write_text_atomic(
        config_json_out, json.dumps(config_payload, ensure_ascii=False, indent=2) + "\n"
    )

    return {
        "audit_csv": _rel_posix(audit_csv_out),
        "audit_csv_sha256": hashlib.sha256(audit_csv_out.read_bytes()).hexdigest(),
        "config_json": _rel_posix(config_json_out),
        "config_json_sha256": hashlib.sha256(config_json_out.read_bytes()).hexdigest(),
        "invariants": config_payload["invariants"],
        "audit_rows": audit_rows,
        "config_payload": config_payload,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit et construction du maillage normothymique k=1 (158 entrées, barycentre (0, 0))."
    )
    parser.add_argument("--base86-xlsx", type=Path, default=DEFAULT_BASE86_XLSX)
    parser.add_argument("--a5-catalog", type=Path, default=DEFAULT_A5_CATALOG_JSON)
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV)
    parser.add_argument("--config-json", type=Path, default=DEFAULT_CONFIG_JSON)
    parser.add_argument("--require-inputs", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        res = build_normothymic_mesh_k1(
            base86_xlsx=args.base86_xlsx,
            a5_catalog_json=args.a5_catalog,
            audit_csv_out=args.audit_csv,
            config_json_out=args.config_json,
            require_inputs=args.require_inputs,
        )
    except FileNotFoundError as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 1

    if res is None:
        return 0
    inv = res["invariants"]
    print(
        f"WROTE {res['audit_csv']} & {res['config_json']} "
        f"[{inv['total_entrees']} entrées ({inv['ancres']}+{inv['satellites_z345']}), "
        f"bary=({inv['mean_x']:.2f}, {inv['mean_y']:.2f}), "
        f"ratio_Td_Ti={inv['ratio_td_ti']:.2f}, origines={inv['repartition_origines']}]"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
