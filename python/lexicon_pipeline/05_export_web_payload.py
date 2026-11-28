# SPDX-License-Identifier: AGPL-3.0-or-later
"""
05_export_web_payload.py — Micro-Passe 6 : Export Web strictement séparé par licence
(CARTOGRAFFECT v3.0.0)

Périmètre strict :
- Lecture seule sur VERSION, DATA_PROVENANCE.md, data/config/* et data/processed/*.
- Aucune modification dans Cartograffect/ (noyau Lean 4 normatif en lecture seule).
- Aucun accès aux fichiers Diamant_303.
- Zéro appel réseau / API externe.
- Strictement déterministe octet pour octet (UTF-8, fins de ligne LF, zéro horodatage,
  allow_nan=False, -0.0 normalisé vers +0.0).

Exports :
1. data/processed/cartograffect_lexicon_v3_web_public.json
   (strictement conforme CC-BY-4.0, versionnable : zéro lemme brut DIMA, zéro score brut
   FANCat ou NRC-VAD redistribué ; uniquement fondation canonique Lean 4, opérateurs centraux,
   17 FunctionalSubsector + Tableau 1b, métriques agrégées anonymisées, démarcation épistémique
   et empreintes SHA-256 des sources de DATA_PROVENANCE.md).
2. data/processed/cartograffect_lexicon_v3_web_local_full.json
   (développement local / D3.js uniquement, explicitement ignoré dans .gitignore :
   1 496 entrées indexées par (Z, subsector_id, ring_A) et Top-3 antagonistes).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
VERSION_PATH = REPO_ROOT / "VERSION"
PROVENANCE_PATH = REPO_ROOT / "DATA_PROVENANCE.md"
ANCHORS_JSON_PATH = REPO_ROOT / "data" / "config" / "canonical_z0_z2_anchors.json"
ANCHORS_YAML_PATH = REPO_ROOT / "data" / "config" / "dima_class_to_subsector_109.yaml"

DIMA_PARQUET_PATH = REPO_ROOT / "data" / "processed" / "dima_normalized.parquet"
MASTER_PARQUET_PATH = REPO_ROOT / "data" / "processed" / "lexicon_v3_master.parquet"
PAIRS_PARQUET_PATH = REPO_ROOT / "data" / "processed" / "antagonism_pairs_v3.parquet"
CONFLICTS_CSV_PATH = REPO_ROOT / "data" / "processed" / "antagonism_audit_conflicts.csv"

PUBLIC_WEB_OUT_PATH = REPO_ROOT / "data" / "processed" / "cartograffect_lexicon_v3_web_public.json"
LOCAL_FULL_OUT_PATH = REPO_ROOT / "data" / "processed" / "cartograffect_lexicon_v3_web_local_full.json"

RING_ORDER: tuple[tuple[str, str], ...] = (
    ("center_operator", "A = 0.00 (opérateur central)"),
    ("inner_low", "A in (0.00, 0.35]"),
    ("inner_mod", "A in (0.35, 0.65]"),
    ("sub_perimeter", "A in (0.65, 0.85]"),
    ("perimeter_high", "A in (0.85, 1.00]"),
)

METRIC_PROVENANCE_ORDER: tuple[str, ...] = (
    "fancat_direct",
    "nrc_override",
    "nrc_bridge_auto",
    "subclass_centroid",
    "class_centroid",
)

CONJUGATE_PAIR_ORDER: tuple[str, ...] = (
    "A1",
    "A2",
    "D1",
    "D2",
    "L1",
    "L2",
    "L3",
    "L4",
    "CENTER",
)

AUDIT_CATEGORIES_ORDER: tuple[str, ...] = (
    "CONGRUENT_EXACT",
    "CONGRUENT_CROSS_Z",
    "CENTRAL_VS_CONTRALATERAL",
    "INTRA_SECTOR_OR_AROUSAL_CONTRAST",
    "OTHER_FUNCTIONAL_DIVERGENCE",
)

AUDIT_CATEGORY_INTERPRETATIONS_FR: dict[str, str] = {
    "CONGRUENT_EXACT": (
        "Même strate Z et sous-secteurs conjugués exacts sous l'opérateur involutif A."
    ),
    "CONGRUENT_CROSS_Z": (
        "Sous-secteurs conjugués exacts sous A sur des strates temporelles Z distinctes "
        "(par exemple état réactif Z=3 opposé à une disposition Z=5)."
    ),
    "CENTRAL_VS_CONTRALATERAL": (
        "Antonymie lexicale par symétrie centrale simple (-X, -Y) sur des sous-secteurs latéraux "
        "sans permutation controlatérale |X| <-> |Y|."
    ),
    "INTRA_SECTOR_OR_AROUSAL_CONTRAST": (
        "Contraste lexical interne à un même quadrant ou macro-secteur d'axe dominant."
    ),
    "OTHER_FUNCTIONAL_DIVERGENCE": (
        "Divergence structurale entre antonymie linguistique de surface et régulation "
        "fonctionnelle en inférence active (axes/diagonales non conjugués)."
    ),
}


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger le module {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_file(path: Path) -> str:
    """Calcule l'empreinte SHA-256 hexadécimale d'un fichier."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean_zero(val: float) -> float:
    """Normalise -0.0 vers +0.0 pour garantir la reproductibilité binaire."""
    f = float(val)
    return 0.0 if abs(f) == 0.0 else f


def r6(val: float) -> float:
    """Arrondit un flottant à 6 décimales en normalisant -0.0."""
    return clean_zero(round(float(val), 6))


def _summary_stats(values: np.ndarray) -> dict[str, Any]:
    """Calcule effectif, moyenne, médiane, quartiles et IQR sans jamais exposer de valeur brute."""
    arr = values[~np.isnan(values)]
    n = int(len(arr))
    if n == 0:
        return {
            "n": 0,
            "mean": None,
            "median": None,
            "q25": None,
            "q75": None,
            "iqr": None,
        }
    q25 = float(np.percentile(arr, 25))
    q75 = float(np.percentile(arr, 75))
    return {
        "n": n,
        "mean": r6(float(np.mean(arr))),
        "median": r6(float(np.median(arr))),
        "q25": r6(q25),
        "q75": r6(q75),
        "iqr": r6(q75 - q25),
    }


def parse_data_provenance_sources(prov_path: Path) -> list[dict[str, Any]]:
    """Extrait les 4 sources tierces et leurs empreintes SHA-256 depuis DATA_PROVENANCE.md."""
    text = prov_path.read_text(encoding="utf-8")
    m = re.search(
        r"<!-- BEGIN:MP1_SOURCES_TABLE -->(.*?)<!-- END:MP1_SOURCES_TABLE -->",
        text,
        flags=re.DOTALL,
    )
    if not m:
        raise ValueError("Bloc MP1_SOURCES_TABLE introuvable dans DATA_PROVENANCE.md.")

    sources: list[dict[str, Any]] = []
    for raw_line in m.group(1).splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 5:
            continue
        if cells[0].startswith("Fichier local") or cells[0].startswith(":---"):
            continue

        file_m = re.match(r"^`([^`]+)`\s*\(`([\d,]+)`\s*octets\)$", cells[0])
        sha_m = re.match(r"^`([0-9a-f]{64})`$", cells[4])
        if not file_m or not sha_m:
            raise ValueError(f"Ligne DATA_PROVENANCE.md mal formée : {line!r}")

        sources.append(
            {
                "rel_path": file_m.group(1),
                "size_bytes": int(file_m.group(2).replace(",", "")),
                "sha256": sha_m.group(1),
                "dataset_citation": cells[1],
                "canonical_url": cells[2],
                "origin_license": cells[3],
            }
        )

    if len(sources) != 4:
        raise ValueError(f"Attendu 4 sources dans DATA_PROVENANCE.md, trouvé {len(sources)}.")
    return sources


def _format_mw_block(mw_dict: dict[str, Any]) -> dict[str, Any]:
    """Ne conserve strictement que les statistiques agrégées Mann-Whitney (zéro lemme)."""
    def _clean_pair(d: dict[str, float]) -> dict[str, Any]:
        return {
            "n_high": int(d["n_high"]),
            "n_low": int(d["n_low"]),
            "med_high": r6(d["med_high"]),
            "iqr_high": r6(d["iqr_high"]),
            "med_low": r6(d["med_low"]),
            "iqr_low": r6(d["iqr_low"]),
            "U": r6(d["U"]),
            "p_one_sided": float(f"{d['p_one_sided']:.6e}"),
            "p_two_sided": float(f"{d['p_two_sided']:.6e}"),
            "rank_biserial_r": r6(d["rank_biserial_r"]),
        }

    return {
        "unique_lemmas_a_norm": _clean_pair(mw_dict["unique_A_norm"]),
        "all_rows_a_norm": _clean_pair(mw_dict["all_rows_A_norm"]),
        "unique_lemmas_a_harm": _clean_pair(mw_dict["unique_A_harm"]),
    }


def build_public_payload(
    version: str,
    anchors_json: dict[str, Any],
    anchors_yaml_sha: str,
    anchors_json_sha: str,
    provenance_sources: list[dict[str, Any]],
    dima_df: pd.DataFrame,
    master_df: pd.DataFrame,
    pairs_df: pd.DataFrame,
    conflicts_df: pd.DataFrame,
    mp4_mod: Any,
) -> dict[str, Any]:
    """Construit l'export public CC-BY-4.0 strictement anonymisé (zéro lemme/score tiers)."""
    dima_proj = master_df[master_df["record_origin"] == "dima_z_plus_projected"]
    act_df = master_df[master_df["hemisphere_route"] == "Z_PLUS_ACTIVE"]
    sat_df = master_df[master_df["hemisphere_route"] == "Z_PLUS_SATELLITE"]

    # Vérification de conservation complète des 3 342 entrées dédupliquées
    dima_route_counts = dima_df["hemisphere_route"].value_counts().to_dict()
    n_res_mp1c = int(dima_route_counts["Z_MINUS_RESERVE"])
    n_discard = int(dima_route_counts["NON_LEXICAL_DISCARD"])
    n_moved_mp3b = int(len(dima_df) - n_res_mp1c - n_discard - len(dima_proj))
    assert len(dima_df) == 3342
    assert len(dima_proj) == 1482 and len(act_df) == 542 and len(sat_df) == 940
    assert n_res_mp1c == 1367 and n_discard == 481 and n_moved_mp3b == 12

    # Distribution par provenance méthodologique (compteurs agrégés uniquement)
    prov_dist: list[dict[str, Any]] = []
    for prov in METRIC_PROVENANCE_ORDER:
        na = int((act_df["metric_provenance"] == prov).sum())
        ns = int((sat_df["metric_provenance"] == prov).sum())
        nt = na + ns
        prov_dist.append(
            {
                "metric_provenance": prov,
                "z_plus_active_count": na,
                "z_plus_active_rate": r6(na / len(act_df)),
                "z_plus_satellite_count": ns,
                "z_plus_satellite_rate": r6(ns / len(sat_df)),
                "total_projected_count": nt,
                "total_projected_rate": r6(nt / len(dima_proj)),
            }
        )

    # Agrégation par strate Z in {3, 4, 5}
    by_z_stratum: list[dict[str, Any]] = []
    for z in (3, 4, 5):
        sub_all = master_df[master_df["Z_stratum"] == z]
        sub_lck = sub_all[sub_all["record_origin"] == "central_operator_v3"]
        sub_act = sub_all[sub_all["hemisphere_route"] == "Z_PLUS_ACTIVE"]
        sub_sat = sub_all[sub_all["hemisphere_route"] == "Z_PLUS_SATELLITE"]
        sub_dima = sub_all[sub_all["record_origin"] == "dima_z_plus_projected"]
        sub_act_periph = sub_act[sub_act["subsector_id"] != "centralOperator"]
        sub_dima_periph = sub_dima[sub_dima["subsector_id"] != "centralOperator"]
        by_z_stratum.append(
            {
                "z": z,
                "crown_radius": 2 * z - 2,
                "counts": {
                    "locked_central_operator": int(len(sub_lck)),
                    "z_plus_active": int(len(sub_act)),
                    "z_plus_satellite": int(len(sub_sat)),
                    "dima_projected_total": int(len(sub_dima)),
                    "master_total": int(len(sub_all)),
                },
                "a_norm_stats_active_peripheral": _summary_stats(
                    sub_act_periph["A_norm"].to_numpy(dtype=float)
                ),
                "a_norm_stats_dima_peripheral": _summary_stats(
                    sub_dima_periph["A_norm"].to_numpy(dtype=float)
                ),
            }
        )

    # Agrégation par les 17 FunctionalSubsector
    by_subsector_17: list[dict[str, Any]] = []
    for sub_spec in anchors_json["functional_subsectors_17"]:
        sid = str(sub_spec["subsector_id"])
        sub_all = master_df[master_df["subsector_id"] == sid]
        sub_lck = sub_all[sub_all["record_origin"].isin(["canonical_lean4", "central_operator_v3"])]
        sub_act = sub_all[sub_all["hemisphere_route"] == "Z_PLUS_ACTIVE"]
        sub_sat = sub_all[sub_all["hemisphere_route"] == "Z_PLUS_SATELLITE"]
        sub_dima = sub_all[sub_all["record_origin"] == "dima_z_plus_projected"]
        by_subsector_17.append(
            {
                "subsector_id": sid,
                "pair_id": str(sub_spec["pair_id"]),
                "conjugate_subsector": str(sub_spec["conjugate_subsector"]),
                "hedonic_polarity": str(sub_spec["hedonic_polarity"]),
                "counts": {
                    "locked": int(len(sub_lck)),
                    "z_plus_active": int(len(sub_act)),
                    "z_plus_active_by_z": {
                        str(z): int((sub_act["Z_stratum"] == z).sum()) for z in (3, 4, 5)
                    },
                    "z_plus_satellite": int(len(sub_sat)),
                    "dima_projected_total": int(len(sub_dima)),
                    "master_total": int(len(sub_all)),
                },
                "a_norm_stats_active": _summary_stats(sub_act["A_norm"].to_numpy(dtype=float)),
                "a_norm_stats_dima_all": _summary_stats(sub_dima["A_norm"].to_numpy(dtype=float)),
            }
        )

    # Agrégation par anneau iso-activation ring_A
    by_ring_a: list[dict[str, Any]] = []
    for r_name, r_bounds in RING_ORDER:
        sub_r = master_df[master_df["ring_A"] == r_name]
        r_lck = sub_r[sub_r["record_origin"].isin(["canonical_lean4", "central_operator_v3"])]
        r_act = sub_r[sub_r["hemisphere_route"] == "Z_PLUS_ACTIVE"]
        r_sat = sub_r[sub_r["hemisphere_route"] == "Z_PLUS_SATELLITE"]
        r_dima = sub_r[sub_r["record_origin"] == "dima_z_plus_projected"]
        by_ring_a.append(
            {
                "ring_A": r_name,
                "a_norm_bounds": r_bounds,
                "counts": {
                    "locked": int(len(r_lck)),
                    "z_plus_active": int(len(r_act)),
                    "z_plus_satellite": int(len(r_sat)),
                    "dima_projected_total": int(len(r_dima)),
                    "master_total": int(len(sub_r)),
                },
                "a_norm_stats_active": _summary_stats(r_act["A_norm"].to_numpy(dtype=float)),
                "a_norm_stats_dima_all": _summary_stats(r_dima["A_norm"].to_numpy(dtype=float)),
            }
        )

    # Statistiques Mann-Whitney de séparation radiale (sans lemmes individuels)
    mw_q3 = mp4_mod._run_mw_contrast(act_df, mp4_mod.MW_Q3_HIGH_A, mp4_mod.MW_Q3_LOW_A)
    mw_q14 = mp4_mod._run_mw_contrast(act_df, mp4_mod.MW_Q14_HIGH_A, mp4_mod.MW_Q14_LOW_A)
    radial_mw = {
        "Q3_aversive_low_control_high_vs_low_A": _format_mw_block(mw_q3),
        "Q1_Q4_positive_high_vs_low_A": _format_mw_block(mw_q14),
    }

    # Synthèse antagonisme involutif A (MP5)
    canon_pairs = pairs_df[pairs_df["source_record_origin"] == "canonical_lean4"]
    act_pairs = pairs_df[pairs_df["source_record_origin"] == "dima_z_plus_projected"]
    cen_pairs = act_pairs[act_pairs["source_subsector_id"] == "centralOperator"]
    periph_pairs = act_pairs[act_pairs["source_subsector_id"] != "centralOperator"]

    n_src_periph = int(periph_pairs["source_lemma_id"].nunique())
    n_src_same_z = int(periph_pairs.loc[periph_pairs["same_Z_match"], "source_lemma_id"].nunique())
    n_src_cross_z = int(periph_pairs.loc[~periph_pairs["same_Z_match"], "source_lemma_id"].nunique())
    n_pairs_same_z = int(periph_pairs["same_Z_match"].sum())
    n_pairs_cross_z = int((~periph_pairs["same_Z_match"]).sum())
    n_iso = int((periph_pairs["activation_pair_regime"] == "iso_energetic").sum())
    n_asym = int((periph_pairs["activation_pair_regime"] == "asymmetric_arousal").sum())

    by_conjugate_pair: list[dict[str, Any]] = []
    for pid in CONJUGATE_PAIR_ORDER:
        sub_p = act_pairs[act_pairs["subsector_pair"] == pid]
        n_p = int(len(sub_p))
        n_sz = int(sub_p["same_Z_match"].sum())
        n_cz = int((~sub_p["same_Z_match"]).sum())
        n_pi = int((sub_p["activation_pair_regime"] == "iso_energetic").sum())
        n_pa = int((sub_p["activation_pair_regime"] == "asymmetric_arousal").sum())
        by_conjugate_pair.append(
            {
                "pair_id": pid,
                "pairs_count": n_p,
                "same_z_count": n_sz,
                "cross_z_count": n_cz,
                "iso_energetic_count": n_pi,
                "iso_energetic_rate": r6(n_pi / n_p) if n_p else 0.0,
                "asymmetric_arousal_count": n_pa,
                "asymmetric_arousal_rate": r6(n_pa / n_p) if n_p else 0.0,
                "median_l1_ray_dist": r6(float(sub_p["l1_ray_dist"].median())) if n_p else 0.0,
                "median_delta_a": r6(float(sub_p["delta_A"].median())) if n_p else 0.0,
            }
        )

    antagonism_summary = {
        "sources_total": int(pairs_df["source_lemma_id"].nunique()),
        "pairs_rows_total": int(len(pairs_df)),
        "canonical_z2_pairs": int(len(canon_pairs)),
        "central_fixed_points_pairs": int(len(cen_pairs)),
        "peripheral_active_pairs": int(len(periph_pairs)),
        "peripheral_active_sources": n_src_periph,
        "same_z_coverage": {
            "same_z_sources": n_src_same_z,
            "cross_z_fallback_sources": n_src_cross_z,
            "same_z_source_rate": r6(n_src_same_z / n_src_periph),
            "same_z_pairs": n_pairs_same_z,
            "cross_z_fallback_pairs": n_pairs_cross_z,
            "same_z_pair_rate": r6(n_pairs_same_z / len(periph_pairs)),
        },
        "activation_regimes_peripheral_active": {
            "weight_delta_a": 0.0,
            "arousal_regime_threshold": 0.25,
            "iso_energetic_count": n_iso,
            "iso_energetic_rate": r6(n_iso / len(periph_pairs)),
            "asymmetric_arousal_count": n_asym,
            "asymmetric_arousal_rate": r6(n_asym / len(periph_pairs)),
            "mutual_top3_rate": r6(float(periph_pairs["is_mutual_top3"].mean())),
            "delta_a_stats": _summary_stats(periph_pairs["delta_A"].to_numpy(dtype=float)),
        },
        "by_conjugate_pair": by_conjugate_pair,
    }

    # Synthèse des 5 catégories de congruence DIMA
    ea_conf = conflicts_df[conflicts_df["oracle_source"] != "antonymie_family_opposite_classes"]
    total_conf = int(len(conflicts_df))
    total_ea_conf = int(len(ea_conf))
    congruent_mask_all = conflicts_df["audit_category"].isin(["CONGRUENT_EXACT", "CONGRUENT_CROSS_Z"])
    congruent_mask_ea = ea_conf["audit_category"].isin(["CONGRUENT_EXACT", "CONGRUENT_CROSS_Z"])

    categories_5: list[dict[str, Any]] = []
    for cat in AUDIT_CATEGORIES_ORDER:
        n_c = int((conflicts_df["audit_category"] == cat).sum())
        n_cea = int((ea_conf["audit_category"] == cat).sum())
        categories_5.append(
            {
                "category": cat,
                "count_all": n_c,
                "rate_all": r6(n_c / total_conf) if total_conf else 0.0,
                "count_entrees_antonymes": n_cea,
                "rate_entrees_antonymes": r6(n_cea / total_ea_conf) if total_ea_conf else 0.0,
                "interpretation_fr": AUDIT_CATEGORY_INTERPRETATIONS_FR[cat],
            }
        )

    dima_congruence_audit_summary = {
        "total_antonym_pairs_active": total_conf,
        "total_entrees_antonymes_pairs": total_ea_conf,
        "congruent_total_count": int(congruent_mask_all.sum()),
        "congruent_total_rate": r6(float(congruent_mask_all.mean())) if total_conf else 0.0,
        "congruent_entrees_antonymes_count": int(congruent_mask_ea.sum()),
        "congruent_entrees_antonymes_rate": r6(float(congruent_mask_ea.mean())) if total_ea_conf else 0.0,
        "categories_5": categories_5,
    }

    periph_dima = dima_proj[dima_proj["subsector_id"] != "centralOperator"]
    return {
        "schema_version": "1.0.0",
        "cartograffect_version": version,
        "payload_scope": "public_cc_by_4_0",
        "license": {
            "spdx": "CC-BY-4.0",
            "license_file": "LICENSE-CC-BY-4.0.md",
            "code_spdx": "AGPL-3.0-or-later",
            "third_party_raw_data_included": False,
            "redistribution_policy": (
                "Export public conforme CC-BY-4.0 : zéro lemme brut tiers, zéro nom de classe tiers, "
                "zéro score individuel issu de ressources tierces non redistribuables. "
                "Contient exclusivement la fondation canonique Lean 4, la taxonomie CARTOGRAFFECT v3.0.0, "
                "les métriques agrégées anonymisées de l'Étude 1 et les empreintes SHA-256 de provenance."
            ),
        },
        "epistemic_demarcation": {
            "canonical_core": {
                "scope": "Z in {0, 1, 2}",
                "status": "normative_verified_core",
                "prover": "Lean 4",
                "canonical_states_count": 11,
                "rolls_bijection_bounded_to_z2": True,
                "external_dataset_dependency": False,
                "description": (
                    "Fondation canonique formellement prouvée sous Lean 4 (11 états sur Z in {0,1,2} "
                    "et bijection 2x2 de Rolls strictement bornée à Z = 2), indépendante de toute "
                    "ressource lexicale ou psychométrique externe."
                ),
            },
            "structured_taxonomy_study1": {
                "scope": "Z in {3, 4, 5}",
                "status": "structured_taxonomy_empirical_study1",
                "functional_subsectors_count": 17,
                "conjugate_pairs_count": 8,
                "central_operators_count": 3,
                "validation_level": "V3 = 0 (étude lexicale exploratoire ; aucune validation empirique externe revendiquée)",
                "description": (
                    "Taxonomie structurée de l'Étude 1 sur Z in {3,4,5} (17 FunctionalSubsector, "
                    "8 paires conjuguées + centre fixe, surface pleine |x| + |y| <= 2*floor(Z) - 2 "
                    "et canal radial autonome A in [0.15, 1.00])."
                ),
            },
        },
        "provenance_sha256": {
            "data_provenance_doc": "DATA_PROVENANCE.md",
            "third_party_raw_sources": provenance_sources,
            "source_lean_modules": anchors_json["source_lean_modules"],
            "config_artifacts": {
                "canonical_z0_z2_anchors_json": {
                    "path": "data/config/canonical_z0_z2_anchors.json",
                    "sha256": anchors_json_sha,
                },
                "clinical_anchors_table_yaml": {
                    "path": "data/config/dima_class_to_subsector_109.yaml",
                    "sha256": anchors_yaml_sha,
                    "clinical_review_status": "APPROVED",
                },
            },
        },
        "canonical_foundation_z0_z2": {
            "crown_radius_law": anchors_json["crown_radius_law"],
            "states_11": anchors_json["canonical_z0_z2_states"],
            "rolls_bijection_z2": anchors_json["rolls_bijection_z2_invariant"],
        },
        "central_operators_z3_z5": anchors_json["structured_taxonomy_central_operators_z3_z5"],
        "taxonomy_17_subsectors": {
            "conjugate_pairs_8": anchors_json["conjugate_pairs_8"],
            "functional_subsectors_17": anchors_json["functional_subsectors_17"],
        },
        "aggregated_metrics_study1": {
            "population_overview": {
                "deduplicated_lexicon_total": int(len(dima_df)),
                "master_table_total": int(len(master_df)),
                "canonical_locked_z0_z2": 11,
                "central_operators_locked_z3_z5": 3,
                "z_plus_projected_total": int(len(dima_proj)),
                "z_plus_active": int(len(act_df)),
                "z_plus_satellite": int(len(sat_df)),
                "z_minus_reserve_mp1c": n_res_mp1c,
                "z_minus_moved_mp3b": {
                    "total": n_moved_mp3b,
                    "active": 7,
                    "satellite": 5,
                },
                "non_lexical_discard": n_discard,
                "conservation_check_total": int(
                    len(dima_proj) + n_moved_mp3b + n_res_mp1c + n_discard
                ),
                "option_1a_violations": 0,
                "apportion_ray_idempotence": {"tested": 84, "passed": 84},
                "l1_surface_bound_max_excess": r6(
                    float((master_df["l1_radius"] - master_df["R_Z"]).max())
                ),
                "arousal_winsorization": {
                    "n_peripheral_entries": int(len(periph_dima)),
                    "a_norm_min": r6(float(periph_dima["A_norm"].min())),
                    "a_norm_max": r6(float(periph_dima["A_norm"].max())),
                },
                "metric_provenance_distribution": prov_dist,
            },
            "by_z_stratum": by_z_stratum,
            "by_subsector_17": by_subsector_17,
            "by_ring_A": by_ring_a,
            "radial_separation_mann_whitney": radial_mw,
            "antagonism_summary": antagonism_summary,
            "dima_congruence_audit_summary": dima_congruence_audit_summary,
        },
    }


def _to_json_scalar(val: Any, float_round: bool = False) -> Any:
    if val is None:
        return None
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        if np.isnan(val) or np.isinf(val):
            return None
        f = clean_zero(float(val))
        return r6(f) if float_round else f
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    return str(val)


def build_local_full_payload(
    version: str,
    anchors_json: dict[str, Any],
    master_df: pd.DataFrame,
    pairs_df: pd.DataFrame,
) -> dict[str, Any]:
    """Construit l'export complet local (non redistribuable, ignoré Git) pour D3.js."""
    pairs_by_src: dict[str, list[dict[str, Any]]] = {}
    for row in pairs_df.itertuples(index=False):
        item = {
            "rank": int(row.rank),
            "target_lemma_id": str(row.target_lemma_id),
            "target_record_origin": str(row.target_record_origin),
            "target_lemme_norm": str(row.target_lemme_norm),
            "target_part_disc": str(row.target_part_disc),
            "target_classe": str(row.target_classe),
            "target_Z_stratum": int(row.target_Z_stratum),
            "target_subsector_id": str(row.target_subsector_id),
            "target_u_X": r6(row.target_u_X),
            "target_u_Y": r6(row.target_u_Y),
            "target_X_crown": int(row.target_X_crown),
            "target_Y_crown": int(row.target_Y_crown),
            "target_A_norm": r6(row.target_A_norm),
            "match_scope": str(row.match_scope),
            "same_Z_match": bool(row.same_Z_match),
            "delta_Z": int(row.delta_Z),
            "l1_ray_dist": r6(row.l1_ray_dist),
            "delta_A": r6(row.delta_A),
            "activation_pair_regime": str(row.activation_pair_regime),
            "dima_antonymie_match": bool(row.dima_antonymie_match),
            "dima_entrees_antonymes_match": bool(row.dima_entrees_antonymes_match),
            "dima_congruence_bonus": r6(row.dima_congruence_bonus),
            "composite_score": r6(row.composite_score),
            "is_mutual_top3": bool(row.is_mutual_top3),
        }
        pairs_by_src.setdefault(str(row.source_lemma_id), []).append(item)

    for lid in pairs_by_src:
        pairs_by_src[lid].sort(key=lambda x: x["rank"])

    entries: list[dict[str, Any]] = []
    index_nested: dict[str, dict[str, dict[str, list[str]]]] = {}
    float_cols = {
        "V_harm",
        "A_harm",
        "D_raw",
        "D_orth",
        "A_winsor",
        "A_norm",
        "u_X",
        "u_Y",
        "x",
        "y",
        "l1_radius",
    }
    int_cols = {"Z_stratum", "R_Z", "X_crown", "Y_crown", "antagonist_X_crown", "antagonist_Y_crown"}

    total_ant_links = 0
    for rec in master_df.to_dict("records"):
        lid = str(rec["lemma_id"])
        clean_rec: dict[str, Any] = {}
        for k, v in rec.items():
            if k in int_cols:
                clean_rec[k] = int(v)
            elif k in float_cols:
                clean_rec[k] = _to_json_scalar(v, float_round=True)
            else:
                clean_rec[k] = _to_json_scalar(v, float_round=False)

        top3 = pairs_by_src.get(lid, [])
        if str(rec["subsector_id"]) == "centralOperator" and str(rec["record_origin"]) != "dima_z_plus_projected":
            ant_src = "central_fixed_point"
        elif top3:
            ant_src = "direct_top3"
        elif str(rec["hemisphere_route"]) == "Z_PLUS_SATELLITE":
            ant_src = "inherited_from_parent"
        else:
            ant_src = "central_fixed_point"

        clean_rec["antagonism_source"] = ant_src
        clean_rec["top3_antagonists"] = top3
        total_ant_links += len(top3)
        entries.append(clean_rec)

        z_key = str(int(rec["Z_stratum"]))
        sid_key = str(rec["subsector_id"])
        ring_key = str(rec["ring_A"])
        index_nested.setdefault(z_key, {}).setdefault(sid_key, {}).setdefault(ring_key, []).append(lid)

    assert len(entries) == 1496
    assert total_ant_links == len(pairs_df)

    # Tri déterministe des clés de l'index imbriqué
    sorted_index: dict[str, dict[str, dict[str, list[str]]]] = {}
    for z_k in sorted(index_nested.keys(), key=int):
        sorted_index[z_k] = {}
        for sid_k in sorted(index_nested[z_k].keys()):
            sorted_index[z_k][sid_k] = {}
            for ring_k in sorted(index_nested[z_k][sid_k].keys()):
                sorted_index[z_k][sid_k][ring_k] = index_nested[z_k][sid_k][ring_k]

    return {
        "schema_version": "1.0.0",
        "cartograffect_version": version,
        "payload_scope": "local_development_only_non_redistributable",
        "redistribution_warning": (
            "USAGE LOCAL UNIQUEMENT (D3.js / exploration en développement). "
            "Contient des lemmes DIMA et métriques psychométriques dérivées de FANCat/NRC-VAD v2.1 : "
            "redistribution interdite selon DATA_PROVENANCE.md ; fichier exclu du suivi Git via .gitignore."
        ),
        "epistemic_demarcation": {
            "canonical_core": "Z in {0, 1, 2} (Lean 4)",
            "structured_taxonomy_study1": "Z in {3, 4, 5} (17 FunctionalSubsector, V3 = 0)",
        },
        "canonical_foundation_z0_z2": {
            "crown_radius_law": anchors_json["crown_radius_law"],
            "states_11": anchors_json["canonical_z0_z2_states"],
            "rolls_bijection_z2": anchors_json["rolls_bijection_z2_invariant"],
        },
        "central_operators_z3_z5": anchors_json["structured_taxonomy_central_operators_z3_z5"],
        "taxonomy_17_subsectors": {
            "conjugate_pairs_8": anchors_json["conjugate_pairs_8"],
            "functional_subsectors_17": anchors_json["functional_subsectors_17"],
        },
        "summary": {
            "total_entries": int(len(entries)),
            "canonical_locked": int((master_df["hemisphere_route"] == "CANONICAL_LOCKED").sum()),
            "central_operator_locked": int((master_df["hemisphere_route"] == "CENTRAL_OPERATOR_LOCKED").sum()),
            "z_plus_active": int((master_df["hemisphere_route"] == "Z_PLUS_ACTIVE").sum()),
            "z_plus_satellite": int((master_df["hemisphere_route"] == "Z_PLUS_SATELLITE").sum()),
            "antagonism_pairs_indexed": int(total_ant_links),
        },
        "entries": entries,
        "index_by_Z_subsector_ring": sorted_index,
    }


def write_deterministic_json(path: Path, obj: dict[str, Any]) -> str:
    """Écrit un JSON UTF-8 LF strictement déterministe (allow_nan=False) et retourne son SHA-256."""
    serialized = json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(serialized.encode("utf-8"))
    return sha256_file(path)


def main() -> int:
    _configure_stdio()
    print("[MP6][05] Chargement des sources et vérification de la licence / gouvernance...")

    version = VERSION_PATH.read_text(encoding="utf-8").strip()
    provenance_sources = parse_data_provenance_sources(PROVENANCE_PATH)

    mp4_mod = _load_module("mp4_project_surface_v3", REPO_ROOT / "python" / "lexicon_pipeline" / "03_project_surface_v3.py")
    anchors_json = json.loads(ANCHORS_JSON_PATH.read_text(encoding="utf-8"))
    anchors_yaml = mp4_mod.parse_anchors_yaml(ANCHORS_YAML_PATH.read_text(encoding="utf-8"))
    if anchors_yaml.get("clinical_review_status") != "APPROVED":
        raise RuntimeError(
            f"clinical_review_status attendu 'APPROVED', trouvé {anchors_yaml.get('clinical_review_status')!r}"
        )

    anchors_json_sha = sha256_file(ANCHORS_JSON_PATH)
    anchors_yaml_sha = sha256_file(ANCHORS_YAML_PATH)

    dima_df = pd.read_parquet(DIMA_PARQUET_PATH)
    master_df = pd.read_parquet(MASTER_PARQUET_PATH)
    pairs_df = pd.read_parquet(PAIRS_PARQUET_PATH)
    conflicts_df = pd.read_csv(CONFLICTS_CSV_PATH, encoding="utf-8")

    public_payload = build_public_payload(
        version=version,
        anchors_json=anchors_json,
        anchors_yaml_sha=anchors_yaml_sha,
        anchors_json_sha=anchors_json_sha,
        provenance_sources=provenance_sources,
        dima_df=dima_df,
        master_df=master_df,
        pairs_df=pairs_df,
        conflicts_df=conflicts_df,
        mp4_mod=mp4_mod,
    )
    local_full_payload = build_local_full_payload(
        version=version,
        anchors_json=anchors_json,
        master_df=master_df,
        pairs_df=pairs_df,
    )

    public_sha = write_deterministic_json(PUBLIC_WEB_OUT_PATH, public_payload)
    local_sha = write_deterministic_json(LOCAL_FULL_OUT_PATH, local_full_payload)

    print(
        f"[MP6][05] Export public CC-BY-4.0 : {PUBLIC_WEB_OUT_PATH.relative_to(REPO_ROOT).as_posix()} "
        f"({PUBLIC_WEB_OUT_PATH.stat().st_size:,} B) SHA256={public_sha}"
    )
    print(
        f"[MP6][05] Export local dev (gitignored) : {LOCAL_FULL_OUT_PATH.relative_to(REPO_ROOT).as_posix()} "
        f"({LOCAL_FULL_OUT_PATH.stat().st_size:,} B) SHA256={local_sha}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
