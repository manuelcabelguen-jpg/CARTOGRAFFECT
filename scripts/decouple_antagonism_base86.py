#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe A3 — Découplage strict entre l'antagonisme régulateur géométrique
(Base 86, 100 % involutif) et l'antonymie lexicale sémantique (informative).

Reconstruit en mémoire l'état consolidé de la Micro-passe A2 (582 actifs en
Z_86 ∈ {0..5}) sans modifier les fichiers Lean 4, les données brutes, les règles
config ni les livrables des Micro-passes A1 et A2.

Politique FAIR4RS : en l'absence du classeur source dans `--input`, affiche
`[SKIP]` propre (code 0, ou 1 si `--require-raw`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys
from typing import Any
import unicodedata

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[0]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_base86_clinique import (  # noqa: E402
    DEFAULT_INPUT_XLSX,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_REPORTS_DIR,
    DEFAULT_RULES_JSON as DEFAULT_RULES_A1_JSON,
    _configure_stdio,
    _load_noise_rules,
    _read_excel_sheets,
    _rel_posix,
    _write_csv_atomic,
    _write_sqlite_atomic,
    _write_text_atomic,
)
from scripts.repatriate_z67_base86 import (  # noqa: E402
    DEFAULT_RULES_A2_JSON,
    DEFAULT_RULES_Z01_JSON,
    DEFAULT_RULES_Z2_JSON,
    _audit_and_repair_pairs,
    _load_a2_rules,
    _load_z01_rules,
    _load_z2_rules,
    _make_active_row_z05,
    _make_reinjected_z2_row,
    _make_repatriated_row,
    _reconstruct_a1_state,
    _validate_a2_rules,
    _validate_z01_rules,
    _validate_z2_rules,
)

VALENCE_THRESHOLD = 0.15

BASSIN_VAD_WEIGHTS: dict[str, float] = {
    "ANCRE_86": 2.0,
    "COMPLEMENT_Z05": 1.0,
    "RAPATRIE_Z67": 0.5,
}
PONDERATION_VAD_SCHEMA = "ANCRE_86:2.0|COMPLEMENT_Z05:1.0|RAPATRIE_Z67:0.5"

ALLOWED_SYMMETRY_TYPES = frozenset({
    "AUTO_DUAL_CENTRE",
    "AXIAL_INVERSION_CENTRALE",
    "DIAGONAL_INVERSION_CENTRALE",
    "CONTROLATERAL_DIRECT_Td",
    "CONTROLATERAL_INVERSE_Ti",
})

ALLOWED_ALIGNEMENT_GEO_LEXICAL = frozenset({
    "EXACT_LEXICON_86",
    "ALIGNEMENT_ISOMORPHE",
    "DIVERGENCE_SEMANTIQUE_DOCUMENTEE",
    "AUTO_DUAL_CENTRE",
    "SANS_ANTONYME_LEXICAL",
})

ALIGNEMENT_RANK: dict[str, int] = {
    "EXACT_LEXICON_86": 0,
    "ALIGNEMENT_ISOMORPHE": 1,
    "DIVERGENCE_SEMANTIQUE_DOCUMENTEE": 2,
}

LEGACY_AMBIGUOUS_COLS = frozenset({
    "groupe_antagonisme",
    "type_antagonisme",
    "couple_prototypique_176",
    "Z",
    "X_crown",
    "Y_crown",
    "ancre_176_id",
    "ancre_176_label",
    "antagoniste_176_id",
    "antagoniste_176_label",
    "statut_antagonisme_lexical",
    "antagoniste_lexical_fr",
    "pair_id_involutif",
    "coherence_groupe_paire_lexicale",
    "sur_grille_176",
})

FORBIDDEN_LEGACY_CONFLICT_STATUSES = (
    "CROISEMENT_INTER_GROUPES_A_ARBITRER",
    "COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG",
)

EXPECTED_46_SYMMETRY_COUNTS: dict[str, int] = {
    "AUTO_DUAL_CENTRE": 6,
    "AXIAL_INVERSION_CENTRALE": 8,
    "DIAGONAL_INVERSION_CENTRALE": 8,
    "CONTROLATERAL_DIRECT_Td": 12,
    "CONTROLATERAL_INVERSE_Ti": 12,
}

BASE86_A3_FIELDNAMES: list[str] = [
    # Identité (13)
    "id_global",
    "id_source_registre",
    "terme_fr",
    "terme_fr_norm",
    "categorie_grammaticale",
    "registre_lexicon",
    "statut_bassin",
    "ensemble_principal",
    "sous_categorie",
    "couche_z_indicative",
    "pole_moteur_ou_centre",
    "regle_appliquee",
    "statut_traduction",
    # Bloc A — Symétrie régulatrice formelle Base 86 (15)
    "ancre_86_id",
    "ancre_86_label",
    "coord_86",
    "X_86",
    "Y_86",
    "Z_86",
    "antagoniste_regulateur_86_id",
    "antagoniste_regulateur_86_label",
    "antagoniste_regulateur_coord_86",
    "type_symetrie_base86",
    "type_geom",
    "subsector_17_v3",
    "sous_groupe_prototypique",
    "couple_regulateur_86",
    "pole_cote",
    # Bloc B — Repère lexical sémantique (3)
    "antonyme_lexical_fr",
    "pair_id_lexical",
    "alignement_geo_lexical",
    # VAD + contrôle hédonique (10)
    "sources",
    "dima_classe_principale",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "termes_en_sources",
    "polarite_hedonique_ancre",
    "coherence_valence_ancre",
    # Traçabilité A2 (9)
    "registre_origine_176",
    "ancre_origine_176_id",
    "ancre_origine_176",
    "Z_origine",
    "subsector_origine",
    "modulateur_clinique",
    "override_subsector",
    "justification_repatriation",
    "pair_id_involutif_origine",
]

CORRESP_46_A3_FIELDNAMES: list[str] = [
    "ordre_correspondance",
    "ordre_origine_92",
    "type_symetrie_base86",
    "sous_groupe_prototypique",
    "Z_86",
    "couple_regulateur_86",
    "ancre_A_id",
    "ancre_A_label",
    "coord_A",
    "subsector_A",
    "polarite_hedonique_A",
    "nb_bassin_A",
    "nb_complement_z05_A",
    "nb_rapatrie_z67_A",
    "termes_bassin_A",
    "nb_nrc_vad_A",
    "nrc_valence_moy_pond_A",
    "nrc_arousal_moy_pond_A",
    "nrc_dominance_moy_pond_A",
    "ancre_B_id",
    "ancre_B_label",
    "coord_B",
    "subsector_B",
    "polarite_hedonique_B",
    "nb_bassin_B",
    "nb_complement_z05_B",
    "nb_rapatrie_z67_B",
    "termes_bassin_B",
    "nb_nrc_vad_B",
    "nrc_valence_moy_pond_B",
    "nrc_arousal_moy_pond_B",
    "nrc_dominance_moy_pond_B",
    "ponderation_vad_schema",
]

PAIRES_LEXICALES_A3_FIELDNAMES: list[str] = [
    "pair_id_lexical",
    "alignement_geo_lexical",
    "pair_id_involutif_origine",
    "id_global_a",
    "terme_a",
    "statut_bassin_a",
    "ancre_86_a_id",
    "ancre_86_a_label",
    "coord_86_a",
    "antagoniste_reg_a_label",
    "nrc_valence_a",
    "id_global_b",
    "terme_b",
    "statut_bassin_b",
    "ancre_86_b_id",
    "ancre_86_b_label",
    "coord_86_b",
    "antagoniste_reg_b_label",
    "nrc_valence_b",
    "delta_nrc_valence",
]

AUDIT_VAD_FIELDNAMES: list[str] = [
    "id_global",
    "terme_fr",
    "statut_bassin",
    "ancre_86_id",
    "ancre_86_label",
    "coord_86",
    "type_symetrie_base86",
    "subsector_17_v3",
    "polarite_hedonique_ancre",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "sources",
    "termes_en_sources",
    "coherence_valence_ancre",
    "diagnostic_discordance",
]


def antagonist_point(x: int, y: int, z: int) -> tuple[int, int, int]:
    """Miroir exact de `antagonistPoint` dans `Cartograffect/AffectiveMatrix.lean`."""
    if x == 0 or y == 0 or abs(x) == abs(y):
        return (-x, -y, z)
    if (x > 0 and y < 0) or (x < 0 and y > 0):
        return (y, x, z)
    return (-y, -x, z)


def classify_symmetry_base86(x: int, y: int) -> str:
    """Classe la symétrie géométrique Base 86 d'une coordonnée `(X, Y)`."""
    if x == 0 and y == 0:
        return "AUTO_DUAL_CENTRE"
    if x == 0 or y == 0:
        return "AXIAL_INVERSION_CENTRALE"
    if abs(x) == abs(y):
        return "DIAGONAL_INVERSION_CENTRALE"
    if (x > 0 and y < 0) or (x < 0 and y > 0):
        return "CONTROLATERAL_DIRECT_Td"
    return "CONTROLATERAL_INVERSE_Ti"


def compute_hedonic_polarity(x: int, y: int) -> str:
    """Règle de primauté hédonique lexicographique de l'Axe X (`AffectiveMatrix.lean`)."""
    if x > 0:
        return "POSITIVE"
    if x < 0:
        return "NEGATIVE"
    if y > 0:
        return "POSITIVE"
    if y < 0:
        return "NEGATIVE"
    return "NEUTRE"


def _format_coord(x: int, y: int, z: int) -> str:
    return f"({x},{y},{z})"


def _fr_sort_key(term: str) -> tuple[str, str, str]:
    """Tri alphabétique français déterministe indépendant de la locale OS."""
    decomposed = unicodedata.normalize("NFD", term)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return (stripped.lower(), term.casefold(), term)


def _float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _weighted_vad_mean(rows: list[dict[str, Any]], col: str) -> float | None:
    """Moyenne pondérée par statut de bassin (`ANCRE_86=2.0`, `COMPLEMENT_Z05=1.0`, `RAPATRIE_Z67=0.5`)."""
    num = 0.0
    den = 0.0
    for row in rows:
        val = _float_or_none(row.get(col))
        if val is None:
            continue
        w = BASSIN_VAD_WEIGHTS[str(row["statut_bassin"])]
        num += w * val
        den += w
    if den == 0.0:
        return None
    return round(num / den, 4)


def _reconstruct_a2_state(
    input_xlsx: Path,
    rules_a1_json: Path,
    rules_a2_json: Path,
    rules_z2_json: Path = DEFAULT_RULES_Z2_JSON,
    rules_z01_json: Path = DEFAULT_RULES_Z01_JSON,
) -> dict[str, Any]:
    """Reconstruit en mémoire l'état consolidé A2 sans modifier aucun fichier A1/A2."""
    rules_a1 = _load_noise_rules(rules_a1_json)
    rules_a2 = _load_a2_rules(rules_a2_json)
    rules_z2 = _load_z2_rules(rules_z2_json)
    rules_z01 = _load_z01_rules(rules_z01_json)
    headers, sheets = _read_excel_sheets(input_xlsx)

    noyau_all = sheets["02_Noyau_Grille_176_677"]
    corr_all = sheets["03_92_Correspondances_176"]
    paires_all = sheets["12_Paires_Involutives_169"]
    set4_all = sheets["13_Restant_Set4_1464"]
    set4_cols = headers["13_Restant_Set4_1464"]
    paires_cols = headers["12_Paires_Involutives_169"]

    noyau_z05 = [dict(r) for r in noyau_all if 0 <= int(r["Z"]) <= 5]
    noyau_z67 = [dict(r) for r in noyau_all if int(r["Z"]) > 5]

    raw_z05_coh = Counter(str(r.get("coherence_groupe_paire_lexicale") or "") for r in noyau_z05)

    a1_state = _reconstruct_a1_state(
        noyau_z05,
        rules_a1,
        rules_a1_json,
        set4_all,
        set4_cols,
        paires_all,
        paires_cols,
    )
    ancres_86 = a1_state["ancres_86"]
    ancres_by_id = {int(a["ancre_176_id"]): a for a in ancres_86}

    repat_by_id, quar_z67_by_id, arch_z67_by_id = _validate_a2_rules(
        rules_a2, noyau_z67, ancres_86
    )
    reinject_z2_by_id = _validate_z2_rules(rules_z2, a1_state["active_comp_a1"], ancres_86)
    reinject_z01_by_id = _validate_z01_rules(rules_z01, a1_state["active_comp_a1"], ancres_86)

    active_a2: list[dict[str, Any]] = []
    for a in ancres_86:
        active_a2.append(_make_active_row_z05(a, is_anchor=True))
    for c in a1_state["active_comp_a1"]:
        gid = str(c["id_global"])
        if gid in reinject_z2_by_id:
            z2_rule = reinject_z2_by_id[gid]
            target_anc = ancres_by_id[int(z2_rule["ancre_86_id"])]
            active_a2.append(_make_reinjected_z2_row(c, z2_rule, target_anc))
        elif gid in reinject_z01_by_id:
            z01_rule = reinject_z01_by_id[gid]
            target_anc = ancres_by_id[int(z01_rule["ancre_86_id"])]
            active_a2.append(_make_reinjected_z2_row(c, z01_rule, target_anc))
        else:
            active_a2.append(_make_active_row_z05(c, is_anchor=False))

    quar_z67_rows: list[dict[str, Any]] = []
    arch_z67_rows: list[dict[str, Any]] = []
    for src in noyau_z67:
        gid = str(src["id_global"])
        if gid in repat_by_id:
            rule = repat_by_id[gid]
            target_anc = ancres_by_id[int(rule["ancre_86_id"])]
            active_a2.append(_make_repatriated_row(src, rule, target_anc))
        elif gid in quar_z67_by_id:
            qrule = quar_z67_by_id[gid]
            qrow = dict(src)
            qrow["motif_quarantaine"] = str(qrule["motif_quarantaine"])
            qrow["categorie_quarantaine"] = str(qrule["motif_quarantaine"])
            qrow["sous_motif_quarantaine"] = str(qrule["sous_motif"])
            qrow["source_regle_quarantaine"] = _rel_posix(rules_a2_json)
            qrow["justification_clinique"] = str(qrule["justification_clinique"])
            quar_z67_rows.append(qrow)
        else:
            arule = arch_z67_by_id[gid]
            arow = dict(src)
            arow["categorie_archive"] = str(arule["categorie_archive"])
            arow["origine_regle"] = str(arule["origine_regle"])
            arow["justification_archive"] = str(arule["justification_clinique"])
            arch_z67_rows.append(arow)

    active_a2.sort(
        key=lambda r: (
            int(r["Z_86"]),
            int(r["ancre_86_id"]),
            0 if r["statut_bassin"] == "ANCRE_86" else (1 if r["statut_bassin"] == "COMPLEMENT_Z05" else 2),
            str(r["id_global"]),
        )
    )

    _, _, ruptures_log = _audit_and_repair_pairs(
        active_a2=active_a2,
        paires_all=paires_all,
        noyau_z67=noyau_z67,
        quar_a1_rows=a1_state["quarantine_a1"],
        quar_z67_rows=quar_z67_rows,
        arch_z67_rows=arch_z67_rows,
    )

    a2_coh = Counter(str(r.get("coherence_groupe_paire_lexicale") or "") for r in active_a2)
    legacy_diagnostics = {
        "noyau_z05_brut": {
            "total": len(noyau_z05),
            "CROISEMENT_INTER_GROUPES_A_ARBITRER": raw_z05_coh.get("CROISEMENT_INTER_GROUPES_A_ARBITRER", 0),
            "COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG": raw_z05_coh.get(
                "COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG", 0
            ),
        },
        "grille_active_a2": {
            "total": len(active_a2),
            "CROISEMENT_INTER_GROUPES_A_ARBITRER": a2_coh.get("CROISEMENT_INTER_GROUPES_A_ARBITRER", 0),
            "COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG": a2_coh.get(
                "COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG", 0
            ),
        },
    }

    return {
        "active_a2": active_a2,
        "ancres_86": ancres_86,
        "corr_all": corr_all,
        "modulateurs_cols": a1_state["modulateurs_cols"],
        "modulateurs_rows": a1_state["modulateurs_rows"],
        "modulateurs_paires_cols": a1_state["modulateurs_paires_cols"],
        "modulateurs_paires_rows": a1_state["modulateurs_paires_rows"],
        "ruptures_log": ruptures_log,
        "legacy_diagnostics": legacy_diagnostics,
    }


def _evaluate_vad_coherence(
    x: int,
    y: int,
    nrc_valence: float | None,
) -> tuple[str, str]:
    """Retourne `(polarite_hedonique_ancre, coherence_valence_ancre)`."""
    pol = compute_hedonic_polarity(x, y)
    if nrc_valence is None:
        return pol, "SANS_NRC_VALENCE"
    if abs(nrc_valence) < VALENCE_THRESHOLD:
        return pol, "NEUTRE_ABS_LT_015"
    if pol == "NEUTRE":
        return pol, "ANCRE_CENTRALE_AUTO_DUALE"
    if (pol == "POSITIVE" and nrc_valence > 0) or (pol == "NEGATIVE" and nrc_valence < 0):
        return pol, "COHERENT"
    return pol, "DISCORDANT"


def _build_vad_diagnostic_text(row: dict[str, Any]) -> str:
    pol = str(row["polarite_hedonique_ancre"])
    val = float(row["nrc_valence"])
    anc = str(row["ancre_86_label"])
    coord = str(row["coord_86"])
    return (
        f"Terme '{row['terme_fr']}' ({row['statut_bassin']}) dans bassin '{anc}' {coord} : "
        f"polarite_hedonique_ancre={pol} mais nrc_valence={val:+.4f} (|V|>={VALENCE_THRESHOLD:.2f})."
    )


def _build_correspondances_46_a3(
    corr_all: list[dict[str, Any]],
    active_a3: list[dict[str, Any]],
    anchors_by_id: dict[int, dict[str, Any]],
    reg_ant_by_anchor_id: dict[int, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Construit la table canonique des 46 correspondances de la Base 86."""
    by_anchor_rows: dict[int, list[dict[str, Any]]] = {}
    for row in active_a3:
        by_anchor_rows.setdefault(int(row["ancre_86_id"]), []).append(row)

    corr_rows_z05 = [raw for raw in corr_all if int(raw["Z"]) <= 5]
    if len(corr_rows_z05) != 46:
        raise ValueError(f"Effectif inattendu de correspondances Z<=5 : {len(corr_rows_z05)} (attendu 46)")

    corresp_46: list[dict[str, Any]] = []
    for idx, raw in enumerate(corr_rows_z05, start=1):
        id_a = int(raw["id_A"])
        id_b = int(raw["id_B"])
        anc_a = anchors_by_id[id_a]
        anc_b = anchors_by_id[id_b]

        if int(reg_ant_by_anchor_id[id_a]["ancre_176_id"]) != id_b:
            raise ValueError(f"Incohérence correspondance {id_a} -> {id_b}")
        if int(reg_ant_by_anchor_id[id_b]["ancre_176_id"]) != id_a:
            raise ValueError(f"Incohérence correspondance inverse {id_b} -> {id_a}")

        sym_a = classify_symmetry_base86(int(anc_a["X_crown"]), int(anc_a["Y_crown"]))
        if sym_a != str(raw["groupe_antagonisme"]):
            raise ValueError(
                f"Type de symétrie discordant pour ({id_a}, {id_b}) : {sym_a} != {raw['groupe_antagonisme']}"
            )

        rows_a = sorted(by_anchor_rows.get(id_a, []), key=lambda r: _fr_sort_key(str(r["terme_fr"])))
        terms_a = [str(r["terme_fr"]) for r in rows_a]
        n_z05_a = sum(1 for r in rows_a if r["statut_bassin"] == "COMPLEMENT_Z05")
        n_z67_a = sum(1 for r in rows_a if r["statut_bassin"] == "RAPATRIE_Z67")
        n_vad_a = sum(1 for r in rows_a if r.get("nrc_valence") is not None)

        val_mean_a = _weighted_vad_mean(rows_a, "nrc_valence")
        aro_mean_a = _weighted_vad_mean(rows_a, "nrc_arousal")
        dom_mean_a = _weighted_vad_mean(rows_a, "nrc_dominance")

        if id_a == id_b:
            rows_b = rows_a
            terms_b_str = "(auto-dual)"
            n_bassin_b = len(rows_a)
            n_z05_b = n_z05_a
            n_z67_b = n_z67_a
            n_vad_b = n_vad_a
            val_mean_b = val_mean_a
            aro_mean_b = aro_mean_a
            dom_mean_b = dom_mean_a
        else:
            rows_b = sorted(by_anchor_rows.get(id_b, []), key=lambda r: _fr_sort_key(str(r["terme_fr"])))
            terms_b = [str(r["terme_fr"]) for r in rows_b]
            terms_b_str = " | ".join(terms_b)
            n_bassin_b = len(rows_b)
            n_z05_b = sum(1 for r in rows_b if r["statut_bassin"] == "COMPLEMENT_Z05")
            n_z67_b = sum(1 for r in rows_b if r["statut_bassin"] == "RAPATRIE_Z67")
            n_vad_b = sum(1 for r in rows_b if r.get("nrc_valence") is not None)
            val_mean_b = _weighted_vad_mean(rows_b, "nrc_valence")
            aro_mean_b = _weighted_vad_mean(rows_b, "nrc_arousal")
            dom_mean_b = _weighted_vad_mean(rows_b, "nrc_dominance")

        corresp_46.append({
            "ordre_correspondance": idx,
            "ordre_origine_92": int(raw["ordre_correspondance"]),
            "type_symetrie_base86": sym_a,
            "sous_groupe_prototypique": str(anc_a["sous_groupe_prototypique"]),
            "Z_86": int(anc_a["Z"]),
            "couple_regulateur_86": str(anc_a["couple_prototypique_176"]),
            "ancre_A_id": id_a,
            "ancre_A_label": str(anc_a["terme_fr"]),
            "coord_A": _format_coord(int(anc_a["X_crown"]), int(anc_a["Y_crown"]), int(anc_a["Z"])),
            "subsector_A": str(anc_a["subsector_17_v3"]),
            "polarite_hedonique_A": compute_hedonic_polarity(int(anc_a["X_crown"]), int(anc_a["Y_crown"])),
            "nb_bassin_A": len(rows_a),
            "nb_complement_z05_A": n_z05_a,
            "nb_rapatrie_z67_A": n_z67_a,
            "termes_bassin_A": " | ".join(terms_a),
            "nb_nrc_vad_A": n_vad_a,
            "nrc_valence_moy_pond_A": val_mean_a,
            "nrc_arousal_moy_pond_A": aro_mean_a,
            "nrc_dominance_moy_pond_A": dom_mean_a,
            "ancre_B_id": id_b,
            "ancre_B_label": str(anc_b["terme_fr"]),
            "coord_B": _format_coord(int(anc_b["X_crown"]), int(anc_b["Y_crown"]), int(anc_b["Z"])),
            "subsector_B": str(anc_b["subsector_17_v3"]),
            "polarite_hedonique_B": compute_hedonic_polarity(int(anc_b["X_crown"]), int(anc_b["Y_crown"])),
            "nb_bassin_B": n_bassin_b,
            "nb_complement_z05_B": n_z05_b,
            "nb_rapatrie_z67_B": n_z67_b,
            "termes_bassin_B": terms_b_str,
            "nb_nrc_vad_B": n_vad_b,
            "nrc_valence_moy_pond_B": val_mean_b,
            "nrc_arousal_moy_pond_B": aro_mean_b,
            "nrc_dominance_moy_pond_B": dom_mean_b,
            "ponderation_vad_schema": PONDERATION_VAD_SCHEMA,
        })

    return corresp_46


def _no_forbidden_status_in_tables(tables: list[list[dict[str, Any]]]) -> tuple[bool, bool]:
    """Vérifie 0 occurrence des anciens statuts ambigus dans toutes les cellules des tables."""
    has_croisement = False
    has_meme_groupe = False
    for rows in tables:
        for row in rows:
            for val in row.values():
                if val is None:
                    continue
                sval = str(val)
                if FORBIDDEN_LEGACY_CONFLICT_STATUSES[0] in sval:
                    has_croisement = True
                if FORBIDDEN_LEGACY_CONFLICT_STATUSES[1] in sval:
                    has_meme_groupe = True
    return (not has_croisement, not has_meme_groupe)


def _build_markdown_report(bilan: dict[str, Any]) -> str:
    diag = bilan["diagnostics_legacy_avant_a3"]
    ba = bilan["bloc_a_symetrie_regulatrice"]
    bb = bilan["bloc_b_repere_lexical"]
    corr = bilan["correspondances_46_base86"]
    vad = bilan["controle_valence_vad"]

    lines = [
        "# Rapport Micro-passe A3 — Découplage Antagonisme Régulateur / Antonymie Lexicale",
        "",
        f"- **Statut global** : `{bilan['statut_global']}`",
        f"- **Grille active Base 86** : `{bilan['nb_actifs_a3']}` termes (`Z_86 ∈ {{0..5}}`)",
        "",
        "## 1. Suppression des conflits historiques par découplage orthogonal",
        "",
        "| Source / État | `CROISEMENT_INTER_GROUPES_A_ARBITRER` | `COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG` |",
        "|---|---:|---:|",
        f"| Noyau brut `Z <= 5` (500 lignes) | {diag['noyau_z05_brut']['CROISEMENT_INTER_GROUPES_A_ARBITRER']} | {diag['noyau_z05_brut']['COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG']} |",
        f"| Grille active A2 avant A3 (582 lignes) | {diag['grille_active_a2']['CROISEMENT_INTER_GROUPES_A_ARBITRER']} | {diag['grille_active_a2']['COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG']} |",
        "| **Grille active A3 (582 lignes)** | **0** | **0** |",
        "",
        "## 2. Bloc A — Symétrie régulatrice formelle Base 86 (100 % involutive)",
        "",
        f"- **Involutivité stricte vérifiée** : `{ba['involutivite_stricte_pct']} %` ({bilan['nb_actifs_a3']} / {bilan['nb_actifs_a3']})",
        "",
        "| `type_symetrie_base86` | Termes actifs |",
        "|---|---:|",
    ]
    for k, v in ba["repartition_type_symetrie"].items():
        lines.append(f"| `{k}` | {v} |")

    lines.extend([
        "",
        "## 3. Bloc B — Repère lexical sémantique (informatif, non géométrique)",
        "",
        f"- **Paires lexicales symétriques internes (`pair_id_lexical`)** : `{bb['nb_paires_lexicales_symetriques']}` ({bb['nb_lignes_avec_pair_id_lexical']} lignes)",
        f"- **Antonymes lexicaux unidirectionnels conservés à titre informatif** : `{bb['nb_liens_unidirectionnels_sans_pair_id']}`",
        f"- **Sans antonyme lexical** : `{bb['nb_sans_antonyme_lexical']}`",
        "",
        "| `alignement_geo_lexical` | Termes actifs | Paires symétriques (`pair_id_lexical`) |",
        "|---|---:|---:|",
    ])
    for k, v in bb["repartition_alignement_geo_lexical"].items():
        np = bb["paires_symetriques_par_alignement"].get(k, 0)
        lines.append(f"| `{k}` | {v} | {np} |")

    lines.extend([
        "",
        "## 4. Correspondances canoniques `03_46_Correspondances_Base86`",
        "",
        f"- **Total correspondances** : `{corr['total_correspondances']}` (attendu `46` = `6 + 8 + 8 + 12 + 12`)",
        f"- **Pondération VAD bassin** : `{corr['ponderation_vad_schema']}`",
        "",
        "| `type_symetrie_base86` | Correspondances |",
        "|---|---:|",
    ])
    for k, v in corr["repartition_type_symetrie"].items():
        lines.append(f"| `{k}` | {v} |")

    lines.extend([
        "",
        "## 5. Contrôle hédonique et cohérence VAD (`coherence_valence_ancre`, seuil `|V| >= 0.15`)",
        "",
        "| `coherence_valence_ancre` | Effectif |",
        "|---|---:|",
    ])
    for k, v in vad["repartition_coherence_valence_ancre"].items():
        lines.append(f"| `{k}` | {v} |")

    lines.extend([
        "",
        f"- **Ancres périphériques évaluables (`|V| >= 0.15`) cohérentes** : `{vad['ancres_peripheriques_coherentes']} / {vad['ancres_peripheriques_evaluables']}`",
        f"- **Discordances signalées dans `reports/audit_vad_discordances.csv`** : `{vad['nb_discordances']}`",
        "",
    ])
    return "\n".join(lines)


def decouple_antagonism_base86(
    input_xlsx: Path = DEFAULT_INPUT_XLSX,
    rules_a1_json: Path = DEFAULT_RULES_A1_JSON,
    rules_a2_json: Path = DEFAULT_RULES_A2_JSON,
    rules_z2_json: Path = DEFAULT_RULES_Z2_JSON,
    rules_z01_json: Path = DEFAULT_RULES_Z01_JSON,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    require_raw: bool = False,
) -> dict[str, Any] | None:
    """Exécute la Micro-passe A3 et retourne le bilan JSON, ou None si [SKIP]."""
    if not input_xlsx.is_file():
        msg = (
            f"[SKIP] Fichier source absent : {_rel_posix(input_xlsx)}. "
            "Voir DATA_PROVENANCE.md pour la reconstitution locale."
        )
        print(msg)
        if require_raw:
            raise FileNotFoundError(msg)
        return None

    a2_state = _reconstruct_a2_state(input_xlsx, rules_a1_json, rules_a2_json, rules_z2_json, rules_z01_json)
    active_a2: list[dict[str, Any]] = a2_state["active_a2"]
    ancres_86: list[dict[str, Any]] = a2_state["ancres_86"]
    corr_all: list[dict[str, Any]] = a2_state["corr_all"]

    # -------------------------------------------------------------------------
    # Indexation et certification géométrique des 86 ancres (Bloc A)
    # -------------------------------------------------------------------------
    anchors_by_id: dict[int, dict[str, Any]] = {int(a["ancre_176_id"]): a for a in ancres_86}
    anchors_by_coord: dict[tuple[int, int, int], dict[str, Any]] = {
        (int(a["X_crown"]), int(a["Y_crown"]), int(a["Z"])): a for a in ancres_86
    }
    if len(anchors_by_id) != 86 or len(anchors_by_coord) != 86:
        raise ValueError("Les 86 ancres Base 86 ne sont pas bijectives par ID et coordonnées.")

    reg_ant_by_anchor_id: dict[int, dict[str, Any]] = {}
    for aid, anc in anchors_by_id.items():
        x, y, z = int(anc["X_crown"]), int(anc["Y_crown"]), int(anc["Z"])
        ant_coord = antagonist_point(x, y, z)
        if ant_coord not in anchors_by_coord:
            raise ValueError(f"Coordonnée antagoniste absente de la Base 86 : {ant_coord}")
        ant_anc = anchors_by_coord[ant_coord]
        if int(anc["antagoniste_176_id"]) != int(ant_anc["ancre_176_id"]):
            raise ValueError(
                f"Divergence Lean4 antagonistPoint pour ancre {aid} ({anc['terme_fr']}) : "
                f"CSV={anc['antagoniste_176_id']} != Lean4={ant_anc['ancre_176_id']}"
            )
        sym = classify_symmetry_base86(x, y)
        if sym != str(anc["type_antagonisme"]):
            raise ValueError(
                f"Type de symétrie discordant pour ancre {aid} : {sym} != {anc['type_antagonisme']}"
            )
        reg_ant_by_anchor_id[aid] = ant_anc

    # -------------------------------------------------------------------------
    # Construction des 582 lignes A3 : Bloc A + nettoyage Bloc B + contrôle VAD
    # -------------------------------------------------------------------------
    active_a3: list[dict[str, Any]] = []
    for src in active_a2:
        aid = int(src["ancre_86_id"])
        anc = anchors_by_id[aid]
        reg_ant = reg_ant_by_anchor_id[aid]

        x_86 = int(anc["X_crown"])
        y_86 = int(anc["Y_crown"])
        z_86 = int(anc["Z"])
        ant_x = int(reg_ant["X_crown"])
        ant_y = int(reg_ant["Y_crown"])
        ant_z = int(reg_ant["Z"])
        sym_type = classify_symmetry_base86(x_86, y_86)

        t_norm = str(src["terme_fr_norm"]).strip().lower()
        raw_ant = str(src.get("antagoniste_lexical_fr") or "").strip().lower()
        if not raw_ant:
            antonyme_lex: str | None = None
        elif raw_ant == t_norm:
            if sym_type != "AUTO_DUAL_CENTRE":
                raise ValueError(
                    f"Auto-antonyme lexical détecté hors opérateur central : {src['id_global']} ({t_norm})"
                )
            antonyme_lex = None
        else:
            antonyme_lex = raw_ant

        nrc_val = _float_or_none(src.get("nrc_valence"))
        pol_hed, coh_vad = _evaluate_vad_coherence(x_86, y_86, nrc_val)

        row_a3: dict[str, Any] = {
            # Identité
            "id_global": str(src["id_global"]),
            "id_source_registre": str(src["id_source_registre"]),
            "terme_fr": str(src["terme_fr"]),
            "terme_fr_norm": t_norm,
            "categorie_grammaticale": str(src["categorie_grammaticale"]),
            "registre_lexicon": str(src["registre_lexicon"]),
            "statut_bassin": str(src["statut_bassin"]),
            "ensemble_principal": str(src["ensemble_principal"]),
            "sous_categorie": str(src["sous_categorie"]),
            "couche_z_indicative": src.get("couche_z_indicative"),
            "pole_moteur_ou_centre": src.get("pole_moteur_ou_centre"),
            "regle_appliquee": src.get("regle_appliquee"),
            "statut_traduction": src.get("statut_traduction"),
            # Bloc A
            "ancre_86_id": aid,
            "ancre_86_label": str(anc["terme_fr"]),
            "coord_86": _format_coord(x_86, y_86, z_86),
            "X_86": x_86,
            "Y_86": y_86,
            "Z_86": z_86,
            "antagoniste_regulateur_86_id": int(reg_ant["ancre_176_id"]),
            "antagoniste_regulateur_86_label": str(reg_ant["terme_fr"]),
            "antagoniste_regulateur_coord_86": _format_coord(ant_x, ant_y, ant_z),
            "type_symetrie_base86": sym_type,
            "type_geom": str(anc["type_geom"]),
            "subsector_17_v3": str(anc["subsector_17_v3"]),
            "sous_groupe_prototypique": str(anc["sous_groupe_prototypique"]),
            "couple_regulateur_86": str(anc["couple_prototypique_176"]),
            "pole_cote": str(anc["pole_cote"]),
            # Bloc B (complété en passe 2)
            "antonyme_lexical_fr": antonyme_lex,
            "pair_id_lexical": None,
            "alignement_geo_lexical": "",
            # VAD + contrôle hédonique
            "sources": src.get("sources"),
            "dima_classe_principale": src.get("dima_classe_principale"),
            "nrc_valence": _float_or_none(src.get("nrc_valence")),
            "nrc_arousal": _float_or_none(src.get("nrc_arousal")),
            "nrc_dominance": _float_or_none(src.get("nrc_dominance")),
            "fancat_valence_mean": _float_or_none(src.get("fancat_valence_mean")),
            "fancat_arousal_mean": _float_or_none(src.get("fancat_arousal_mean")),
            "termes_en_sources": src.get("termes_en_sources"),
            "polarite_hedonique_ancre": pol_hed,
            "coherence_valence_ancre": coh_vad,
            # Traçabilité A2
            "registre_origine_176": str(src["registre_origine_176"]),
            "ancre_origine_176_id": int(src["ancre_origine_176_id"]),
            "ancre_origine_176": str(src["ancre_origine_176"]),
            "Z_origine": int(src["Z_origine"]),
            "subsector_origine": str(src["subsector_origine"]),
            "modulateur_clinique": src.get("modulateur_clinique"),
            "override_subsector": bool(src["override_subsector"]),
            "justification_repatriation": src.get("justification_repatriation"),
            "pair_id_involutif_origine": src.get("pair_id_involutif_origine"),
        }
        active_a3.append(row_a3)

    active_by_norm: dict[str, dict[str, Any]] = {str(r["terme_fr_norm"]): r for r in active_a3}
    if len(active_by_norm) != len(active_a3):
        raise ValueError("Doublons de terme_fr_norm détectés dans la base active.")

    # Passe 2 Bloc B : alignement_geo_lexical + paires lexicales symétriques internes
    for row in active_a3:
        ant = row["antonyme_lexical_fr"]
        if ant is None:
            row["alignement_geo_lexical"] = (
                "AUTO_DUAL_CENTRE"
                if row["type_symetrie_base86"] == "AUTO_DUAL_CENTRE"
                else "SANS_ANTONYME_LEXICAL"
            )
            continue

        partner = active_by_norm.get(str(ant))
        if partner is None:
            row["alignement_geo_lexical"] = "DIVERGENCE_SEMANTIQUE_DOCUMENTEE"
            continue

        reg_ant_id = int(row["antagoniste_regulateur_86_id"])
        partner_anc_id = int(partner["ancre_86_id"])
        if (
            row["statut_bassin"] == "ANCRE_86"
            and partner["statut_bassin"] == "ANCRE_86"
            and partner_anc_id == reg_ant_id
        ):
            row["alignement_geo_lexical"] = "EXACT_LEXICON_86"
        elif partner_anc_id == reg_ant_id:
            row["alignement_geo_lexical"] = "ALIGNEMENT_ISOMORPHE"
        else:
            row["alignement_geo_lexical"] = "DIVERGENCE_SEMANTIQUE_DOCUMENTEE"

    seen_pair_keys: set[tuple[str, str]] = set()
    reciprocal_pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for row in active_a3:
        ant = row["antonyme_lexical_fr"]
        if ant is None:
            continue
        partner = active_by_norm.get(str(ant))
        if partner is None:
            continue
        gid_a = str(row["id_global"])
        gid_b = str(partner["id_global"])
        if gid_a == gid_b:
            continue
        if partner["antonyme_lexical_fr"] != row["terme_fr_norm"]:
            continue
        key = (gid_a, gid_b) if gid_a < gid_b else (gid_b, gid_a)
        if key not in seen_pair_keys:
            seen_pair_keys.add(key)
            ra, rb = (row, partner) if gid_a < gid_b else (partner, row)
            reciprocal_pairs.append((ra, rb))

    reciprocal_pairs.sort(
        key=lambda pair: (
            ALIGNEMENT_RANK[str(pair[0]["alignement_geo_lexical"])],
            str(pair[0]["id_global"]),
            str(pair[1]["id_global"]),
        )
    )

    paires_lex_a3: list[dict[str, Any]] = []
    for idx, (ra, rb) in enumerate(reciprocal_pairs, start=1):
        pid = f"LEX_{idx:03d}"
        if ra["alignement_geo_lexical"] != rb["alignement_geo_lexical"]:
            raise ValueError(
                f"Alignement asymétrique sur paire réciproque {ra['terme_fr']} / {rb['terme_fr']}"
            )
        ra["pair_id_lexical"] = pid
        rb["pair_id_lexical"] = pid

        va = _float_or_none(ra.get("nrc_valence"))
        vb = _float_or_none(rb.get("nrc_valence"))
        delta_v = round(abs(va - vb), 4) if (va is not None and vb is not None) else None

        paires_lex_a3.append({
            "pair_id_lexical": pid,
            "alignement_geo_lexical": ra["alignement_geo_lexical"],
            "pair_id_involutif_origine": ra.get("pair_id_involutif_origine"),
            "id_global_a": ra["id_global"],
            "terme_a": ra["terme_fr"],
            "statut_bassin_a": ra["statut_bassin"],
            "ancre_86_a_id": ra["ancre_86_id"],
            "ancre_86_a_label": ra["ancre_86_label"],
            "coord_86_a": ra["coord_86"],
            "antagoniste_reg_a_label": ra["antagoniste_regulateur_86_label"],
            "nrc_valence_a": va,
            "id_global_b": rb["id_global"],
            "terme_b": rb["terme_fr"],
            "statut_bassin_b": rb["statut_bassin"],
            "ancre_86_b_id": rb["ancre_86_id"],
            "ancre_86_b_label": rb["ancre_86_label"],
            "coord_86_b": rb["coord_86"],
            "antagoniste_reg_b_label": rb["antagoniste_regulateur_86_label"],
            "nrc_valence_b": vb,
            "delta_nrc_valence": delta_v,
        })

    # Ancres A3 triées par (Z_86, ancre_86_id)
    ancres_a3 = sorted(
        [dict(r) for r in active_a3 if r["statut_bassin"] == "ANCRE_86"],
        key=lambda r: (int(r["Z_86"]), int(r["ancre_86_id"])),
    )

    # -------------------------------------------------------------------------
    # Table 03_46_Correspondances_Base86
    # -------------------------------------------------------------------------
    corresp_46 = _build_correspondances_46_a3(
        corr_all=corr_all,
        active_a3=active_a3,
        anchors_by_id=anchors_by_id,
        reg_ant_by_anchor_id=reg_ant_by_anchor_id,
    )

    # -------------------------------------------------------------------------
    # Audit VAD discordances (reports/audit_vad_discordances.csv)
    # -------------------------------------------------------------------------
    vad_discordances: list[dict[str, Any]] = []
    for row in active_a3:
        if row["coherence_valence_ancre"] != "DISCORDANT":
            continue
        vad_discordances.append({
            "id_global": row["id_global"],
            "terme_fr": row["terme_fr"],
            "statut_bassin": row["statut_bassin"],
            "ancre_86_id": row["ancre_86_id"],
            "ancre_86_label": row["ancre_86_label"],
            "coord_86": row["coord_86"],
            "type_symetrie_base86": row["type_symetrie_base86"],
            "subsector_17_v3": row["subsector_17_v3"],
            "polarite_hedonique_ancre": row["polarite_hedonique_ancre"],
            "nrc_valence": row["nrc_valence"],
            "nrc_arousal": row["nrc_arousal"],
            "nrc_dominance": row["nrc_dominance"],
            "fancat_valence_mean": row["fancat_valence_mean"],
            "fancat_arousal_mean": row["fancat_arousal_mean"],
            "sources": row["sources"],
            "termes_en_sources": row["termes_en_sources"],
            "coherence_valence_ancre": row["coherence_valence_ancre"],
            "diagnostic_discordance": _build_vad_diagnostic_text(row),
        })
    vad_discordances.sort(
        key=lambda r: (int(r["coord_86"].strip("()").split(",")[2]), int(r["ancre_86_id"]), str(r["id_global"]))
    )

    # -------------------------------------------------------------------------
    # Critères Go / No-Go bloquants
    # -------------------------------------------------------------------------
    active_by_id_global = {str(r["id_global"]): r for r in active_a3}
    a2_by_id_global = {str(r["id_global"]): r for r in active_a2}

    bloc_a_invol = all(
        int(reg_ant_by_anchor_id[int(r["antagoniste_regulateur_86_id"])]["ancre_176_id"])
        == int(r["ancre_86_id"])
        and antagonist_point(
            *antagonist_point(int(r["X_86"]), int(r["Y_86"]), int(r["Z_86"]))
        )
        == (int(r["X_86"]), int(r["Y_86"]), int(r["Z_86"]))
        for r in active_a3
    )

    bloc_a_heritage = all(
        int(r["X_86"]) == int(anchors_by_id[int(r["ancre_86_id"])]["X_crown"])
        and int(r["Y_86"]) == int(anchors_by_id[int(r["ancre_86_id"])]["Y_crown"])
        and int(r["Z_86"]) == int(anchors_by_id[int(r["ancre_86_id"])]["Z"])
        and r["coord_86"]
        == _format_coord(
            int(anchors_by_id[int(r["ancre_86_id"])]["X_crown"]),
            int(anchors_by_id[int(r["ancre_86_id"])]["Y_crown"]),
            int(anchors_by_id[int(r["ancre_86_id"])]["Z"]),
        )
        and int(r["antagoniste_regulateur_86_id"])
        == int(reg_ant_by_anchor_id[int(r["ancre_86_id"])]["ancre_176_id"])
        and r["antagoniste_regulateur_86_label"]
        == str(reg_ant_by_anchor_id[int(r["ancre_86_id"])]["terme_fr"])
        and r["type_symetrie_base86"]
        == classify_symmetry_base86(int(r["X_86"]), int(r["Y_86"]))
        for r in active_a3
    )

    by_lex_pid: dict[str, list[dict[str, Any]]] = {}
    for r in active_a3:
        pid = r.get("pair_id_lexical")
        if pid:
            by_lex_pid.setdefault(str(pid), []).append(r)

    bloc_b_sym = len(by_lex_pid) == len(paires_lex_a3) and all(
        len(pair_rows) == 2
        and pair_rows[0]["id_global"] != pair_rows[1]["id_global"]
        and pair_rows[0]["antonyme_lexical_fr"] == pair_rows[1]["terme_fr_norm"]
        and pair_rows[1]["antonyme_lexical_fr"] == pair_rows[0]["terme_fr_norm"]
        and pair_rows[0]["alignement_geo_lexical"] == pair_rows[1]["alignement_geo_lexical"]
        for pair_rows in by_lex_pid.values()
    )

    bloc_b_domain = all(
        r["alignement_geo_lexical"] in ALLOWED_ALIGNEMENT_GEO_LEXICAL for r in active_a3
    )

    corr_sym_counts = dict(Counter(str(c["type_symetrie_base86"]) for c in corresp_46))
    corr_anchor_totals: dict[int, int] = {}
    for c in corresp_46:
        corr_anchor_totals[int(c["ancre_A_id"])] = int(c["nb_bassin_A"])
        corr_anchor_totals[int(c["ancre_B_id"])] = int(c["nb_bassin_B"])

    no_crois, no_meme_grp = _no_forbidden_status_in_tables([
        active_a3,
        ancres_a3,
        corresp_46,
        paires_lex_a3,
        vad_discordances,
        a2_state["modulateurs_rows"],
        a2_state["modulateurs_paires_rows"],
        a2_state["ruptures_log"],
    ])

    preserved_cols_check = all(
        active_by_id_global[gid]["nrc_valence"] == _float_or_none(a2_by_id_global[gid].get("nrc_valence"))
        and active_by_id_global[gid]["nrc_arousal"] == _float_or_none(a2_by_id_global[gid].get("nrc_arousal"))
        and active_by_id_global[gid]["nrc_dominance"] == _float_or_none(a2_by_id_global[gid].get("nrc_dominance"))
        and active_by_id_global[gid]["fancat_valence_mean"]
        == _float_or_none(a2_by_id_global[gid].get("fancat_valence_mean"))
        and active_by_id_global[gid]["fancat_arousal_mean"]
        == _float_or_none(a2_by_id_global[gid].get("fancat_arousal_mean"))
        for gid in active_by_id_global
    )

    go_nogo = {
        "bloc_a_involutivite_stricte_100_pct": bloc_a_invol,
        "bloc_a_heritage_exact_ancre_86_et_lean4": bloc_a_heritage,
        "bloc_b_paires_lexicales_100_pct_symetriques_et_internes": bloc_b_sym,
        "bloc_b_domaine_alignement_valide": bloc_b_domain,
        "correspondances_46_exactement_6_8_8_12_12": (
            len(corresp_46) == 46 and corr_sym_counts == EXPECTED_46_SYMMETRY_COUNTS
        ),
        "correspondances_46_somme_bassins_egale_actifs": (
            len(corr_anchor_totals) == 86 and sum(corr_anchor_totals.values()) == len(active_a3)
        ),
        "couronne_prototypique_z2_ancres_seules": (
            sum(1 for r in active_a3 if int(r["Z_86"]) == 2) == 9
            and all(
                str(r["statut_bassin"]) == "ANCRE_86"
                for r in active_a3
                if int(r["Z_86"]) == 2
            )
        ),
        "socle_canonique_z012_ancres_seules": (
            sum(1 for r in active_a3 if int(r["Z_86"]) == 0) == 1
            and sum(1 for r in active_a3 if int(r["Z_86"]) == 1) == 1
            and sum(1 for r in active_a3 if int(r["Z_86"]) == 2) == 9
            and all(
                str(r["statut_bassin"]) == "ANCRE_86"
                for r in active_a3
                if int(r["Z_86"]) <= 2
            )
        ),
        "zero_inhibition_motrice_y_positif": all(
            int(r["Y_86"]) <= 0
            for r in active_a3
            if r.get("modulateur_clinique") == "inhibition_motrice"
        ),
        "zero_occurrence_croisement_inter_groupes": no_crois,
        "zero_occurrence_coherent_meme_groupe_autre_sg": no_meme_grp,
        "colonnes_ambigues_legacy_supprimees": len(LEGACY_AMBIGUOUS_COLS & set(BASE86_A3_FIELDNAMES)) == 0,
        "preservation_vad_integrale": preserved_cols_check,
        "audit_vad_discordances_coherente": (
            len(vad_discordances) == sum(1 for r in active_a3 if r["coherence_valence_ancre"] == "DISCORDANT")
        ),
    }

    failed = [k for k, ok in go_nogo.items() if not ok]
    if failed:
        raise AssertionError(f"Critère(s) Go/No-Go A3 en échec : {failed}")

    # -------------------------------------------------------------------------
    # Écriture atomique des livrables A3 (sans modifier A1/A2)
    # -------------------------------------------------------------------------
    out_active_csv = output_dir / "base86_grille_active_a3.csv"
    out_ancres_csv = output_dir / "lexicon_86_ancres_a3.csv"
    out_corr_csv = output_dir / "03_46_Correspondances_Base86.csv"
    out_paires_lex_csv = output_dir / "paires_lexicales_symetriques_a3.csv"
    out_sqlite = output_dir / "base86_clinique_a3.sqlite"
    out_audit_vad_csv = reports_dir / "audit_vad_discordances.csv"
    out_bilan_json = reports_dir / "bilan_micro_passe_a3.json"
    out_rapport_md = reports_dir / "rapport_micro_passe_a3.md"

    _write_csv_atomic(out_active_csv, BASE86_A3_FIELDNAMES, active_a3)
    _write_csv_atomic(out_ancres_csv, BASE86_A3_FIELDNAMES, ancres_a3)
    _write_csv_atomic(out_corr_csv, CORRESP_46_A3_FIELDNAMES, corresp_46)
    _write_csv_atomic(out_paires_lex_csv, PAIRES_LEXICALES_A3_FIELDNAMES, paires_lex_a3)
    _write_csv_atomic(out_audit_vad_csv, AUDIT_VAD_FIELDNAMES, vad_discordances)

    _write_sqlite_atomic(
        out_sqlite,
        [
            ("base86_grille_active_a3", BASE86_A3_FIELDNAMES, active_a3),
            ("lexicon_86_ancres_a3", BASE86_A3_FIELDNAMES, ancres_a3),
            ("03_46_Correspondances_Base86", CORRESP_46_A3_FIELDNAMES, corresp_46),
            ("paires_lexicales_symetriques_a3", PAIRES_LEXICALES_A3_FIELDNAMES, paires_lex_a3),
            ("audit_vad_discordances", AUDIT_VAD_FIELDNAMES, vad_discordances),
            ("modulateurs_dispositionnels", a2_state["modulateurs_cols"], a2_state["modulateurs_rows"]),
            (
                "modulateurs_dispositionnels_paires_35",
                a2_state["modulateurs_paires_cols"],
                a2_state["modulateurs_paires_rows"],
            ),
            (
                "paires_involutives_ruptures_log",
                list(a2_state["ruptures_log"][0].keys()) if a2_state["ruptures_log"] else [],
                a2_state["ruptures_log"],
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # Construction du bilan JSON et du rapport Markdown
    # -------------------------------------------------------------------------
    periph_anchors_eval = [
        r for r in ancres_a3 if r["coherence_valence_ancre"] in {"COHERENT", "DISCORDANT"}
    ]
    periph_anchors_ok = [
        r for r in periph_anchors_eval if r["coherence_valence_ancre"] == "COHERENT"
    ]

    bilan: dict[str, Any] = {
        "micro_passe": "A3",
        "statut_global": "GO_PASS",
        "source_xlsx": _rel_posix(input_xlsx),
        "regles_a1": _rel_posix(rules_a1_json),
        "regles_a2": _rel_posix(rules_a2_json),
        "regles_z01": _rel_posix(rules_z01_json),
        "regles_z2": _rel_posix(rules_z2_json),
        "nb_actifs_a3": len(active_a3),
        "repartition_statut_bassin": dict(sorted(Counter(str(r["statut_bassin"]) for r in active_a3).items())),
        "diagnostics_legacy_avant_a3": a2_state["legacy_diagnostics"],
        "bloc_a_symetrie_regulatrice": {
            "involutivite_stricte_pct": 100.0,
            "repartition_type_symetrie": dict(
                sorted(Counter(str(r["type_symetrie_base86"]) for r in active_a3).items())
            ),
        },
        "bloc_b_repere_lexical": {
            "nb_paires_lexicales_symetriques": len(paires_lex_a3),
            "nb_lignes_avec_pair_id_lexical": 2 * len(paires_lex_a3),
            "nb_liens_unidirectionnels_sans_pair_id": sum(
                1 for r in active_a3 if r["antonyme_lexical_fr"] is not None and r["pair_id_lexical"] is None
            ),
            "nb_sans_antonyme_lexical": sum(
                1 for r in active_a3 if r["antonyme_lexical_fr"] is None
            ),
            "repartition_alignement_geo_lexical": dict(
                sorted(Counter(str(r["alignement_geo_lexical"]) for r in active_a3).items())
            ),
            "paires_symetriques_par_alignement": dict(
                sorted(Counter(str(p["alignement_geo_lexical"]) for p in paires_lex_a3).items())
            ),
        },
        "correspondances_46_base86": {
            "total_correspondances": len(corresp_46),
            "repartition_type_symetrie": dict(sorted(corr_sym_counts.items())),
            "ponderation_vad_schema": PONDERATION_VAD_SCHEMA,
            "somme_nb_bassin_86_poles": sum(corr_anchor_totals.values()),
        },
        "controle_valence_vad": {
            "seuil_abs_valence": VALENCE_THRESHOLD,
            "repartition_coherence_valence_ancre": dict(
                sorted(Counter(str(r["coherence_valence_ancre"]) for r in active_a3).items())
            ),
            "ancres_peripheriques_evaluables": len(periph_anchors_eval),
            "ancres_peripheriques_coherentes": len(periph_anchors_ok),
            "nb_discordances": len(vad_discordances),
        },
        "go_nogo": go_nogo,
        "livrables": {
            "base86_grille_active_a3_csv": _rel_posix(out_active_csv),
            "lexicon_86_ancres_a3_csv": _rel_posix(out_ancres_csv),
            "correspondances_46_base86_csv": _rel_posix(out_corr_csv),
            "paires_lexicales_symetriques_a3_csv": _rel_posix(out_paires_lex_csv),
            "base86_clinique_a3_sqlite": _rel_posix(out_sqlite),
            "audit_vad_discordances_csv": _rel_posix(out_audit_vad_csv),
            "bilan_micro_passe_a3_json": _rel_posix(out_bilan_json),
            "rapport_micro_passe_a3_md": _rel_posix(out_rapport_md),
        },
    }

    _write_text_atomic(out_bilan_json, json.dumps(bilan, indent=2, ensure_ascii=False) + "\n")
    _write_text_atomic(out_rapport_md, _build_markdown_report(bilan))
    return bilan


def _print_bilan(bilan: dict[str, Any]) -> None:
    ba = bilan["bloc_a_symetrie_regulatrice"]
    bb = bilan["bloc_b_repere_lexical"]
    corr = bilan["correspondances_46_base86"]
    vad = bilan["controle_valence_vad"]
    print("=" * 76)
    print("CARTOGRAFFECT — MICRO-PASSE A3 : DÉCOUPLAGE RÉGULATEUR / LEXICAL")
    print("=" * 76)
    print(f"Grille active A3   : {bilan['nb_actifs_a3']} actifs ({bilan['repartition_statut_bassin']})")
    print(f"Bloc A (Base 86)   : involutivité={ba['involutivite_stricte_pct']}% | {ba['repartition_type_symetrie']}")
    print(
        f"Bloc B (Lexical)   : {bb['nb_paires_lexicales_symetriques']} paires symétriques "
        f"| {bb['repartition_alignement_geo_lexical']}"
    )
    print(f"Correspondances 46 : {corr['total_correspondances']} ({corr['repartition_type_symetrie']})")
    print(
        f"Contrôle VAD       : {vad['repartition_coherence_valence_ancre']} "
        f"| discordances={vad['nb_discordances']}"
    )
    print("Critères Go / No-Go :")
    for k, ok in bilan["go_nogo"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {k}")
    print("=" * 76)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Micro-passe A3 : Découplage antagonisme régulateur / antonymie lexicale."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_XLSX)
    parser.add_argument("--rules-a1", type=Path, default=DEFAULT_RULES_A1_JSON)
    parser.add_argument("--rules-a2", type=Path, default=DEFAULT_RULES_A2_JSON)
    parser.add_argument("--rules-z01", type=Path, default=DEFAULT_RULES_Z01_JSON)
    parser.add_argument("--rules-z2", type=Path, default=DEFAULT_RULES_Z2_JSON)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    parser.add_argument("--require-raw", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        bilan = decouple_antagonism_base86(
            input_xlsx=args.input,
            rules_a1_json=args.rules_a1,
            rules_a2_json=args.rules_a2,
            rules_z2_json=args.rules_z2,
            rules_z01_json=args.rules_z01,
            output_dir=args.output_dir,
            reports_dir=args.reports_dir,
            require_raw=args.require_raw,
        )
    except FileNotFoundError as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[NO-GO] {exc}", file=sys.stderr)
        return 2

    if bilan is None:
        return 0
    _print_bilan(bilan)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
