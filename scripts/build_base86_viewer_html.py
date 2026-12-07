#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Générateur du visualiseur HTML autonome Base 86 Clinique (Z ∈ {0..5}, 582 termes)
sur la géométrie discrète exacte en couronnes L1 (2D / 3D).

Lit les artefacts consolidés :
  - `exports/cartograffect_bassins_86.json`
  - `exports/search_index_86.json`
  - `data/processed/base86_clinique/modulateurs_dispositionnels_paires_35.csv`

Produit de façon 100 % autonome et déterministe (zéro CDN, zéro `fetch()`,
zéro chemin local Windows, zéro horodatage) :
  - `exports/cartograffect_bassins_86_viewer.html`
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import html as html_lib
import json
from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[0]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.dyadic_sub_anchors import SCHEMA_VERSION as INTERMEDIATE_SCHEMA_VERSION  # noqa: E402
from scripts.audit_symetrie_parallele_vs_central import (  # noqa: E402
    classify_isomorphic_sat_mode,
)
from scripts.build_base86_clinique import (  # noqa: E402
    _configure_stdio,
    _rel_posix,
    _write_text_atomic,
)

DEFAULT_BASSINS_JSON = REPO_ROOT / "exports" / "cartograffect_bassins_86.json"
DEFAULT_SEARCH_JSON = REPO_ROOT / "exports" / "search_index_86.json"
DEFAULT_MOD_PAIRS_CSV = (
    REPO_ROOT
    / "data"
    / "processed"
    / "base86_clinique"
    / "modulateurs_dispositionnels_paires_35.csv"
)
DEFAULT_HTML_OUT = REPO_ROOT / "exports" / "cartograffect_bassins_86_viewer.html"
DEFAULT_A5_CATALOG_JSON = REPO_ROOT / "reports" / "catalogue_antonymes_a5_a_valider.json"
DEFAULT_EXPORT_METADATA_JSON = REPO_ROOT / "config" / "base86_export_metadata.json"
DEFAULT_NORMOTHYMIC_MESH_JSON = REPO_ROOT / "config" / "normothymic_mesh_k1.json"
DEFAULT_PROB_ATLAS_JSON = REPO_ROOT / "config" / "probabilistic_llm_atlas.json"
DEFAULT_CLOSURE_ATLAS_JSON = REPO_ROOT / "config" / "antonyms_antagonisms_closure.json"
DEFAULT_D4_ATLAS_JSON = REPO_ROOT / "config" / "d4_balanced_atlas.json"
DEFAULT_INTERMEDIATE_ANCHORS_JSON = REPO_ROOT / "config" / "intermediate_anchors_z35.json"
DEFAULT_HTML_TEMPLATE_PATH = THIS_DIR / "viewer_template_base86.html"

REQUIRED_EXPORT_METADATA_KEYS: tuple[str, ...] = (
    "license_display",
    "avertissement_clinique_viewer",
)


def _load_export_metadata(
    metadata_json: Path = DEFAULT_EXPORT_METADATA_JSON,
) -> dict[str, Any]:
    """Charge les métadonnées déclaratives d'export Base 86 depuis `config/`."""
    data = json.loads(metadata_json.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED_EXPORT_METADATA_KEYS if not str(data.get(k, "")).strip()]
    if missing:
        raise ValueError(
            f"Clé(s) requise(s) manquante(s) dans {_rel_posix(metadata_json)} : {missing}"
        )
    return data


def _hedonic_polarity(x: int, y: int) -> str:
    if x > 0 or (x == 0 and y > 0):
        return "POS"
    if x < 0 or (x == 0 and y < 0):
        return "NEG"
    return "CENTRE"


def _compute_structure_summary(
    bassins: dict[str, Any],
    export_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    meta = export_meta if export_meta is not None else _load_export_metadata()
    nodes = [bassins[str(i)] for i in range(1, 87)]
    by_id = {int(n["ancre_86_id"]): n for n in nodes}

    by_z: dict[str, dict[str, Any]] = {}
    for z in range(6):
        zn = [n for n in nodes if int(n["coord"]["z"]) == z]
        by_z[f"Z{z}"] = {
            "n_ancres": len(zn),
            "n_termes": sum(len(n["bassin_clinique"]) for n in zn),
            "crown_radius": 0 if z <= 1 else 2 * z - 2,
            "sum_X": sum(int(n["coord"]["x"]) for n in zn),
            "sum_Y": sum(int(n["coord"]["y"]) for n in zn),
        }

    pairs_all_46: list[dict[str, Any]] = []
    seen_pairs: set[tuple[int, int]] = set()
    for n in nodes:
        aid = int(n["ancre_86_id"])
        bid = int(n["antagoniste_regulateur"]["id"])
        key = (min(aid, bid), max(aid, bid))
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        na, nb = by_id[key[0]], by_id[key[1]]
        pairs_all_46.append({
            "id_a": key[0],
            "label_a": str(na["label_fr"]),
            "id_b": key[1],
            "label_b": str(nb["label_fr"]),
            "z": int(na["coord"]["z"]),
            "type_symetrie": str(na["antagoniste_regulateur"]["type_symetrie"]),
        })

    symmetry_counts_46 = dict(
        sorted(Counter(p["type_symetrie"] for p in pairs_all_46).items())
    )
    pairs_periph_40 = sorted(
        (p for p in pairs_all_46 if p["z"] >= 2 and p["id_a"] != p["id_b"]),
        key=lambda p: (p["z"], p["id_a"]),
    )

    empty_anchors = []
    canonical_pure_z012 = []
    prototypical_pure_z2 = []
    for n in nodes:
        z_val = int(n["coord"]["z"])
        ant = n["antagoniste_regulateur"]
        entry_info = {
            "id": int(n["ancre_86_id"]),
            "label_fr": str(n["label_fr"]),
            "z": z_val,
            "polarite": _hedonic_polarity(int(n["coord"]["x"]), int(n["coord"]["y"])),
            "antagoniste_id": int(ant["id"]),
            "antagoniste_label": str(ant["label_fr"]),
        }
        if z_val <= 2 and len(n["bassin_clinique"]) == 1:
            canonical_pure_z012.append(entry_info)
        if z_val == 2 and len(n["bassin_clinique"]) == 1:
            prototypical_pure_z2.append(entry_info)
        elif len(n["bassin_clinique"]) == 1 and z_val >= 3:
            empty_anchors.append(entry_info)

    term_to_anchor: dict[str, tuple[int, dict[str, Any]]] = {}
    for n in nodes:
        aid = int(n["ancre_86_id"])
        for m in n["bassin_clinique"]:
            term_to_anchor[str(m["terme_fr_norm"])] = (aid, m)

    iso_sat_pairs_count = 0
    iso_sat_modes: Counter[str] = Counter()
    seen_iso_sat: set[tuple[str, str]] = set()
    for n in nodes:
        if n["type_geom"] == "Centre":
            continue
        ant_id = int(n["antagoniste_regulateur"]["id"])
        for m in n["bassin_clinique"]:
            if m["statut_bassin"] == "ANCRE_86":
                continue
            if m["alignement_geo_lexical"] != "ALIGNEMENT_ISOMORPHE":
                continue
            lex = m.get("antonyme_lexical_fr")
            if not lex or lex not in term_to_anchor:
                continue
            target_aid, target_m = term_to_anchor[str(lex)]
            if (
                target_aid == ant_id
                and target_m["statut_bassin"] != "ANCRE_86"
                and target_m.get("antonyme_lexical_fr") == m["terme_fr_norm"]
            ):
                pair_key = tuple(sorted((str(m["terme_fr_norm"]), str(lex))))
                if pair_key not in seen_iso_sat:
                    seen_iso_sat.add(pair_key)
                    iso_sat_pairs_count += 1
                    mode, _ = classify_isomorphic_sat_mode(
                        int(n["coord"]["x"]),
                        int(n["coord"]["y"]),
                        str(m["terme_fr_norm"]),
                        str(target_m["terme_fr_norm"]),
                    )
                    iso_sat_modes[mode] += 1

    pol_counts = Counter()
    statut_counts = Counter()
    mod_counts = Counter()
    v_vals: list[float] = []
    sum_x_582 = 0.0
    sum_y_582 = 0.0
    n_terms = 0
    for n in nodes:
        k = len(n["bassin_clinique"])
        x, y = int(n["coord"]["x"]), int(n["coord"]["y"])
        pol = _hedonic_polarity(x, y)
        pol_counts[pol] += k
        sum_x_582 += k * x
        sum_y_582 += k * y
        n_terms += k
        for m in n["bassin_clinique"]:
            statut_counts[str(m["statut_bassin"])] += 1
            if m.get("modulateur_clinique"):
                mod_counts[str(m["modulateur_clinique"])] += 1
            v = m["nrc_vad"].get("v")
            if v is not None:
                v_vals.append(float(v))

    bary_582_crown = [
        round(sum_x_582 / n_terms, 4) if n_terms else 0.0,
        round(sum_y_582 / n_terms, 4) if n_terms else 0.0,
    ]

    return {
        "schema_version": "1.0.0",
        "license": str(meta["license_display"]),
        "avertissement_clinique": str(meta["avertissement_clinique_viewer"]),
        "by_z": by_z,
        "symmetry_counts_46": symmetry_counts_46,
        "pairs_periph_40": pairs_periph_40,
        "iso_sat_pairs_count": iso_sat_pairs_count,
        "iso_sat_modes": dict(sorted(iso_sat_modes.items())),
        "empty_anchors": empty_anchors,
        "canonical_pure_z012": canonical_pure_z012,
        "prototypical_pure_z2": prototypical_pure_z2,
        "statut_counts": dict(sorted(statut_counts.items())),
        "mod_counts": dict(sorted(mod_counts.items())),
        "lexical_balance": {
            "pos": pol_counts["POS"],
            "neg": pol_counts["NEG"],
            "centre": pol_counts["CENTRE"],
            "total": sum(pol_counts.values()),
            "mean_v": round(sum(v_vals) / len(v_vals), 4) if v_vals else None,
            "n_nrc_v": len(v_vals),
            "barycenter_582_crown": bary_582_crown,
        },
    }


def _load_mod_pairs(csv_path: Path) -> list[dict[str, Any]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=";")
        pairs: list[dict[str, Any]] = []
        for row in reader:
            def _f(val: Any) -> float | None:
                if val is None or str(val).strip() == "":
                    return None
                return round(float(val), 4)

            pairs.append({
                "pair_id": str(row["pair_id_involutif"]).strip(),
                "terme_a": str(row["terme_a"]).strip(),
                "cat_a": str(row["categorie_ou_ensemble_a"]).strip(),
                "val_a": _f(row.get("valence_a")),
                "terme_b": str(row["terme_b"]).strip(),
                "cat_b": str(row["categorie_ou_ensemble_b"]).strip(),
                "val_b": _f(row.get("valence_b")),
                "delta_v": _f(row.get("delta_valence")),
                "source": str(row.get("source_antagonisme") or "").strip(),
            })
        return pairs


def _load_a5_mirror_map(a5_catalog_json: Path | None) -> dict[str, dict[str, Any]]:
    if not a5_catalog_json or not a5_catalog_json.is_file():
        return {}
    payload = json.loads(a5_catalog_json.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for entry in payload.get("entrees", []):
        if entry.get("statut_pairage") != "PROPOSITION_A5":
            continue
        key = f"{entry['ancre_86_id']}::{entry['terme_fr_norm']}"
        out[key] = {
            "antonyme_propose_fr": entry["antonyme_propose_fr"],
            "antonyme_propose_norm": entry["antonyme_propose_norm"],
            "statut_source_a5": entry["statut_source_a5"],
            "niveau_source": entry["niveau_source"],
            "antonyme_existant_582": entry.get("antonyme_existant_582"),
            "antonyme_perdu_rupture": entry.get("antonyme_perdu_rupture"),
            "mode_miroir": entry["mode_miroir"],
            "mx": entry["mx"],
            "my": entry["my"],
            "encadrement_source": entry["encadrement_source"],
            "encadrement_miroir": entry["encadrement_miroir"],
            "justification_clinique": entry.get("justification_clinique", ""),
        }
    return out


def _has_non_null_vad(vad: Any) -> bool:
    return isinstance(vad, dict) and any(vad.get(k) is not None for k in ("v", "a", "d"))


def _load_probabilistic_atlas_payload(prob_atlas_json: Path | None) -> dict[str, Any]:
    if not prob_atlas_json or not prob_atlas_json.is_file():
        return {}
    raw = json.loads(prob_atlas_json.read_text(encoding="utf-8"))
    compact_entries: list[dict[str, Any]] = []
    for e in raw.get("entrees", []):
        item: dict[str, Any] = {
            "id": e["id"],
            "terme_fr": e["terme_fr"],
            "terme_fr_norm": e["terme_fr_norm"],
            "statut_atlas": e["statut_atlas"],
            "ancre_86_id": int(e["ancre_86_id"]),
            "ancre_actuelle_id": int(e["ancre_actuelle_id"]),
            "z": int(e["z"]),
            "px": float(e["px"]),
            "py": float(e["py"]),
            "pz": int(e["pz"]),
            "p_top1": float(e.get("p_top1", 0.0)),
            "p_bassin_actuel": float(e.get("p_bassin_actuel", 0.0)),
            "ratio_bayes": float(e.get("ratio_bayes", 1.0)),
            "entropie_H_norm": float(e.get("entropie_H_norm", 0.0)),
        }
        if e.get("is_anchor"):
            item["is_anchor"] = True
        if e.get("origine"):
            item["origine"] = e["origine"]
        if e.get("decision_reorganisation"):
            item["decision"] = e["decision_reorganisation"]
        if e.get("edge"):
            item["edge"] = e["edge"]
        if e.get("top3"):
            item["top3"] = e["top3"]
        if _has_non_null_vad(e.get("nrc_vad")):
            item["nrc_vad"] = e["nrc_vad"]
        if e.get("dima_classe"):
            item["dima_classe"] = e["dima_classe"]
        if e.get("modulateur_clinique"):
            item["modulateur_clinique"] = e["modulateur_clinique"]
        if e.get("justification_llm"):
            item["justification_llm"] = e["justification_llm"]
        compact_entries.append(item)
    return {
        "avertissement_heuristique": raw.get("avertissement_heuristique", ""),
        "invariants": raw.get("invariants", {}),
        "entrees": compact_entries,
    }


def _load_closure_atlas_payload(closure_atlas_json: Path | None) -> dict[str, Any]:
    if not closure_atlas_json or not closure_atlas_json.is_file():
        return {}
    raw = json.loads(closure_atlas_json.read_text(encoding="utf-8"))
    compact_entries: list[dict[str, Any]] = []
    for e in raw.get("entrees", []):
        aid = int(e["ancre_86_id"])
        ant_aid = int(e["antagoniste_ancre_id"]) if e.get("antagoniste_ancre_id") is not None else aid
        item: dict[str, Any] = {
            "id": e["id"],
            "terme_fr": e["terme_fr"],
            "terme_fr_norm": e["terme_fr_norm"],
            "statut_atlas": e["statut_atlas"],
            "ancre_86_id": aid,
            "z": int(e["z"]),
            "px": float(e["px"]),
            "py": float(e["py"]),
            "pz": int(e["pz"]),
        }
        if e.get("is_anchor"):
            item["is_anchor"] = True
        if e.get("origine"):
            item["origine"] = e["origine"]
        if e.get("origine_cloture"):
            item["origine_cloture"] = e["origine_cloture"]
        if e.get("alignement_cloture"):
            item["alignement_cloture"] = e["alignement_cloture"]
        if e.get("edge"):
            item["edge"] = e["edge"]
        if e.get("type_symetrie_base86"):
            item["type_symetrie_base86"] = e["type_symetrie_base86"]
        if e.get("antagoniste_geometrique_fr"):
            item["antagoniste_geometrique_fr"] = e["antagoniste_geometrique_fr"]
        if e.get("antagoniste_geometrique_norm"):
            item["antagoniste_geometrique_norm"] = e["antagoniste_geometrique_norm"]
        if ant_aid != aid:
            item["antagoniste_ancre_id"] = ant_aid
        if e.get("antonyme_lexical_fr"):
            item["antonyme_lexical_fr"] = e["antonyme_lexical_fr"]
        if e.get("antonyme_lexical_norm"):
            item["antonyme_lexical_norm"] = e["antonyme_lexical_norm"]
        if e.get("antonyme_lexical_ancre_id") is not None:
            item["antonyme_lexical_ancre_id"] = e["antonyme_lexical_ancre_id"]
        if _has_non_null_vad(e.get("nrc_vad")):
            item["nrc_vad"] = e["nrc_vad"]
        if e.get("modulateur_clinique"):
            item["modulateur_clinique"] = e["modulateur_clinique"]
        if e.get("justification_llm"):
            item["justification_llm"] = e["justification_llm"]
        compact_entries.append(item)
    compact_pairs: list[dict[str, Any]] = []
    for p in raw.get("paires_peripheriques", []):
        compact_pairs.append({
            "aid": int(p["ancre_a_id"]),
            "bid": int(p["ancre_b_id"]),
            "z": int(p["z"]),
            "sym": p["type_symetrie"],
            "keyA": f"{int(p['ancre_a_id'])}::{p['terme_a_norm']}",
            "keyB": f"{int(p['ancre_b_id'])}::{p['terme_b_norm']}",
            "origine": p["origine_pairage"],
        })
    return {
        "avertissement_heuristique": raw.get("avertissement_heuristique", ""),
        "invariants": raw.get("invariants", {}),
        "entrees": compact_entries,
        "paires_peripheriques": compact_pairs,
    }


def _resolve_canonical_z2_prototype(
    z2_by_coord: dict[tuple[int, int], tuple[int, str]],
    anchor_node: dict[str, Any],
) -> tuple[int, str] | None:
    """Résout le prototype Z2 canonique Base 86 à partir des coordonnées `(x, y)` de l'ancre."""
    x = int(anchor_node["coord"]["x"])
    y = int(anchor_node["coord"]["y"])
    if x == 0 and y == 0:
        target_xy = (0, 0)
    elif abs(y) > abs(x):
        target_xy = (0, 2 if y > 0 else -2)
    elif abs(x) > abs(y):
        target_xy = (2 if x > 0 else -2, 0)
    else:
        target_xy = (1 if x > 0 else -1, 1 if y > 0 else -1)
    return z2_by_coord.get(target_xy)


def _load_d4_atlas_payload(
    d4_atlas_json: Path | None,
    bassins: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not d4_atlas_json or not d4_atlas_json.is_file():
        return {}
    raw = json.loads(d4_atlas_json.read_text(encoding="utf-8"))
    z2_by_coord: dict[tuple[int, int], tuple[int, str]] = {}
    if bassins:
        for n in bassins.values():
            if int(n["coord"]["z"]) == 2:
                z2_by_coord[(int(n["coord"]["x"]), int(n["coord"]["y"]))] = (
                    int(n["ancre_86_id"]),
                    str(n["label_fr"]),
                )
    compact_entries: list[dict[str, Any]] = []
    multiplet_groups: dict[str, list[str]] = {}
    chains_by_anchor: dict[str, list[Any]] = {}
    anchor_meta: dict[str, dict[str, Any]] = {}
    for e in raw.get("entrees", []):
        aid = int(e["ancre_86_id"])
        aid_str = str(aid)
        key = f"{aid}::{e['terme_fr_norm']}"
        mid = str(e.get("d4_multiplet_id") or "")
        if mid and not mid.endswith("__CENTRE"):
            multiplet_groups.setdefault(mid, []).append(key)
        if aid_str not in chains_by_anchor and e.get("chaine_verticale_z2_z5"):
            chains_by_anchor[aid_str] = e["chaine_verticale_z2_z5"]
        if aid_str not in anchor_meta:
            am: dict[str, Any] = {}
            if e.get("d4_orbit_id"):
                am["d4_orbit_id"] = e["d4_orbit_id"]
            canon_proto = (
                _resolve_canonical_z2_prototype(z2_by_coord, bassins[aid_str])
                if bassins and aid_str in bassins
                else None
            )
            if canon_proto is not None:
                am["prototype_z2_id"] = canon_proto[0]
                am["prototype_z2_label"] = canon_proto[1]
            else:
                if e.get("prototype_z2_id") is not None:
                    am["prototype_z2_id"] = e["prototype_z2_id"]
                if e.get("prototype_z2_label"):
                    am["prototype_z2_label"] = e["prototype_z2_label"]
            if e.get("type_symetrie_base86"):
                am["type_symetrie_base86"] = e["type_symetrie_base86"]
            anchor_meta[aid_str] = am
        ant_aid = int(e["antagoniste_ancre_id"]) if e.get("antagoniste_ancre_id") is not None else aid
        item: dict[str, Any] = {
            "id": e["id"],
            "terme_fr": e["terme_fr"],
            "terme_fr_norm": e["terme_fr_norm"],
            "statut_atlas": e["statut_atlas"],
            "ancre_86_id": aid,
            "z": int(e["z"]),
            "px": float(e["px"]),
            "py": float(e["py"]),
            "pz": int(e["pz"]),
        }
        if e.get("is_anchor"):
            item["is_anchor"] = True
        if e.get("origine"):
            item["origine"] = e["origine"]
        if e.get("origine_cloture"):
            item["origine_cloture"] = e["origine_cloture"]
        if e.get("alignement_cloture"):
            item["alignement_cloture"] = e["alignement_cloture"]
        if e.get("edge"):
            item["edge"] = e["edge"]
        if e.get("antagoniste_geometrique_fr"):
            item["antagoniste_geometrique_fr"] = e["antagoniste_geometrique_fr"]
        if e.get("antagoniste_geometrique_norm"):
            item["antagoniste_geometrique_norm"] = e["antagoniste_geometrique_norm"]
        if ant_aid != aid:
            item["antagoniste_ancre_id"] = ant_aid
        if e.get("antonyme_lexical_fr"):
            item["antonyme_lexical_fr"] = e["antonyme_lexical_fr"]
        if e.get("antonyme_lexical_norm"):
            item["antonyme_lexical_norm"] = e["antonyme_lexical_norm"]
        if e.get("antonyme_lexical_ancre_id") is not None:
            item["antonyme_lexical_ancre_id"] = e["antonyme_lexical_ancre_id"]
        if _has_non_null_vad(e.get("nrc_vad")):
            item["nrc_vad"] = e["nrc_vad"]
        if e.get("modulateur_clinique"):
            item["modulateur_clinique"] = e["modulateur_clinique"]
        if e.get("justification_llm"):
            item["justification_llm"] = e["justification_llm"]
        if mid:
            item["d4_multiplet_id"] = mid
        compact_entries.append(item)
    compact_pairs: list[dict[str, Any]] = []
    for p in raw.get("paires_peripheriques", []):
        compact_pairs.append({
            "aid": int(p["ancre_a_id"]),
            "bid": int(p["ancre_b_id"]),
            "z": int(p["z"]),
            "sym": p["type_symetrie"],
            "keyA": f"{int(p['ancre_a_id'])}::{p['terme_a_norm']}",
            "keyB": f"{int(p['ancre_b_id'])}::{p['terme_b_norm']}",
            "origine": p["origine_pairage"],
        })
    multiplets_map = {
        mid: keys
        for mid, keys in multiplet_groups.items()
        if len(keys) in (4, 8)
    }
    return {
        "avertissement_heuristique": raw.get("avertissement_heuristique", ""),
        "invariants": raw.get("invariants", {}),
        "chains_by_anchor": chains_by_anchor,
        "anchor_meta": anchor_meta,
        "entrees": compact_entries,
        "paires_peripheriques": compact_pairs,
        "multiplets_map": multiplets_map,
    }


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def _load_intermediate_anchors_payload(interm_json: Path | None) -> dict[str, Any]:
    if not interm_json or not interm_json.is_file():
        return {
            "schema_version": INTERMEDIATE_SCHEMA_VERSION,
            "avertissement_heuristique": "",
            "perimeter_topology": {"strata": [3, 4, 5], "by_z": {}, "neighbors_by_anchor": {}},
            "invariants": {"total_satellites_z35": 0, "counts_by_role": {"satellite": 0, "intermediate_anchor": 0}},
            "satellites": {},
        }
    raw = json.loads(interm_json.read_text(encoding="utf-8"))
    compact_sats: dict[str, dict[str, Any]] = {}
    for s in raw.get("satellites", []):
        topo = s["coords_topo"]
        calib = s.get("coords_calib") or topo
        item: dict[str, Any] = {
            "id": s["id"],
            "terme_fr": s["terme_fr"],
            "ancre_86_id": int(s["ancre_86_id"]),
            "strata_z": int(s["strata_z"]),
            "edge": s["edge"],
            "is_central": bool(s["is_central"]),
            "role": s["role"],
            "coords_topo": {"x": topo["x"], "y": topo["y"]},
            "lexical_audit_flag": s["lexical_audit_flag"],
            "involutive_operator": s["involutive_operator"],
            "involutive_partner_norm": s["involutive_partner_norm"],
            "d4_orbit_id": s["d4_orbit_id"],
            "d4_multiplet_id": s["d4_multiplet_id"],
        }
        if s.get("edge_anchors") is not None:
            item["edge_anchors"] = s["edge_anchors"]
        if s.get("edge_t") is not None:
            item["edge_t"] = s["edge_t"]
        if (
            round(float(calib["x"]), 6) != round(float(topo["x"]), 6)
            or round(float(calib["y"]), 6) != round(float(topo["y"]), 6)
            or int(calib.get("z", s["strata_z"])) != int(topo.get("z", s["strata_z"]))
        ):
            item["coords_calib"] = calib
        if s.get("involutive_partner_anchor_id") is not None:
            item["involutive_partner_anchor_id"] = s["involutive_partner_anchor_id"]
        if s.get("d4_homologue_ops"):
            item["d4_homologue_ops"] = s["d4_homologue_ops"]
        compact_sats[str(s["terme_fr_norm"])] = item
    topo = raw.get("perimeter_topology") or {}
    return {
        "schema_version": raw.get("schema_version", INTERMEDIATE_SCHEMA_VERSION),
        "avertissement_heuristique": raw.get("avertissement_heuristique", ""),
        "perimeter_topology": {
            "strata": topo.get("strata", [3, 4, 5]),
            "by_z": topo.get("by_z", {}),
            "neighbors_by_anchor": topo.get("neighbors_by_anchor", {}),
        },
        "invariants": raw.get("invariants", {}),
        "satellites": compact_sats,
    }


def build_base86_viewer_html(
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    search_json: Path = DEFAULT_SEARCH_JSON,
    mod_pairs_csv: Path = DEFAULT_MOD_PAIRS_CSV,
    html_output: Path = DEFAULT_HTML_OUT,
    require_inputs: bool = False,
    a5_catalog_json: Path | None = DEFAULT_A5_CATALOG_JSON,
    export_metadata_json: Path = DEFAULT_EXPORT_METADATA_JSON,
    normothymic_mesh_json: Path = DEFAULT_NORMOTHYMIC_MESH_JSON,
    probabilistic_atlas_json: Path | None = DEFAULT_PROB_ATLAS_JSON,
    closure_atlas_json: Path | None = DEFAULT_CLOSURE_ATLAS_JSON,
    d4_atlas_json: Path | None = DEFAULT_D4_ATLAS_JSON,
    intermediate_anchors_json: Path | None = DEFAULT_INTERMEDIATE_ANCHORS_JSON,
) -> dict[str, Any] | None:
    missing = [
        _rel_posix(p)
        for p in (bassins_json, search_json, mod_pairs_csv, export_metadata_json, normothymic_mesh_json)
        if not p.is_file()
    ]
    if missing:
        msg = f"[SKIP] Fichier(s) requis absent(s) : {missing}"
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    export_meta = _load_export_metadata(export_metadata_json)
    bassins = json.loads(bassins_json.read_text(encoding="utf-8"))
    search_idx = json.loads(search_json.read_text(encoding="utf-8"))
    mod_pairs = _load_mod_pairs(mod_pairs_csv)
    a5_mirrors = _load_a5_mirror_map(a5_catalog_json)
    normothymic_mesh = json.loads(normothymic_mesh_json.read_text(encoding="utf-8"))
    mesh_k1_total = int(normothymic_mesh.get("invariants", {}).get("total_entrees", 158))
    prob_atlas = _load_probabilistic_atlas_payload(probabilistic_atlas_json)
    closure_atlas = _load_closure_atlas_payload(closure_atlas_json)
    d4_atlas = _load_d4_atlas_payload(d4_atlas_json, bassins=bassins)
    interm_data = _load_intermediate_anchors_payload(intermediate_anchors_json)
    interm_sats = interm_data.get("satellites", {})
    interm_promoted_count = sum(
        1 for s in interm_sats.values() if s.get("role") == "intermediate_anchor"
    )
    simple_noun_count = sum(
        1 for s in interm_sats.values() if s.get("lexical_audit_flag") == "valid_affective_noun"
    )

    structure = _compute_structure_summary(bassins, export_meta=export_meta)
    prob_llm_total = len(prob_atlas.get("entrees", []))
    closure_total = len(closure_atlas.get("entrees", []))
    d4_total = len(d4_atlas.get("entrees", []))

    template_text = DEFAULT_HTML_TEMPLATE_PATH.read_text(encoding="utf-8")
    by_z = structure["by_z"]
    sc = structure["statut_counts"]
    mc = structure["mod_counts"]
    total_terms = sum(sc.values())
    html = (
        template_text
        .replace("__EMPTY_COUNT__", str(len(structure["empty_anchors"])))
        .replace("__MESH_K1_TOTAL__", str(mesh_k1_total))
        .replace("__PROB_LLM_TOTAL__", str(prob_llm_total))
        .replace("__CLOSURE_TOTAL__", str(closure_total))
        .replace("__D4_TOTAL__", str(d4_total))
        .replace("__INTERMEDIATE_COUNT__", str(interm_promoted_count))
        .replace("__SIMPLE_NOUN_COUNT__", str(simple_noun_count))
        .replace("__ANCHOR_COUNT__", str(sc.get("ANCRE_86", 86)))
        .replace("__NATIVE_COUNT__", str(sc.get("COMPLEMENT_Z05", 376)))
        .replace("__EXT_COUNT__", str(sc.get("RAPATRIE_Z67", 120)))
        .replace("__TOTAL_COUNT__", str(total_terms))
        .replace("__MOD_INTENSITE__", str(mc.get("intensite_paroxystique", 0)))
        .replace("__MOD_CHRONIC__", str(mc.get("chronicisation_thymique", 0)))
        .replace("__MOD_CIBLE__", str(mc.get("cible_therapeutique", 0)))
        .replace("__MOD_INHIB__", str(mc.get("inhibition_motrice", 0)))
        .replace("__MOD_SPEC__", str(mc.get("specialisation_relationnelle", 0)))
        .replace("__MOD_ALERTE__", str(mc.get("alerte_somatique", 0)))
        .replace("__Z0_COUNT__", str(by_z["Z0"]["n_termes"]))
        .replace("__Z1_COUNT__", str(by_z["Z1"]["n_termes"]))
        .replace("__Z2_COUNT__", str(by_z["Z2"]["n_termes"]))
        .replace("__Z3_COUNT__", str(by_z["Z3"]["n_termes"]))
        .replace("__Z4_COUNT__", str(by_z["Z4"]["n_termes"]))
        .replace("__Z5_COUNT__", str(by_z["Z5"]["n_termes"]))
        .replace("__EXPORT_LICENSE_HTML__", html_lib.escape(str(export_meta["license_display"])))
        .replace("__BASSINS_JSON__", _safe_json_for_script(bassins))
        .replace("__SEARCH_JSON__", _safe_json_for_script(search_idx))
        .replace("__MOD_PAIRS_JSON__", _safe_json_for_script(mod_pairs))
        .replace("__STRUCTURE_JSON__", _safe_json_for_script(structure))
        .replace("__A5_MIRROR_JSON__", _safe_json_for_script(a5_mirrors))
        .replace("__NORMOTHYMIC_MESH_K1_JSON__", _safe_json_for_script(normothymic_mesh))
        .replace("__PROBABILISTIC_LLM_ATLAS_JSON__", _safe_json_for_script(prob_atlas))
        .replace("__CLOSURE_ATLAS_JSON__", _safe_json_for_script(closure_atlas))
        .replace("__D4_ATLAS_JSON__", _safe_json_for_script(d4_atlas))
        .replace("__INTERMEDIATE_ANCHORS_Z35_JSON__", _safe_json_for_script(interm_data))
    )
    _write_text_atomic(html_output, html)
    sha = hashlib.sha256(html_output.read_bytes()).hexdigest()
    return {
        "html_output": _rel_posix(html_output),
        "bytes": html_output.stat().st_size,
        "sha256": sha,
        "anchors": len(bassins),
        "terms": len(search_idx),
        "mod_pairs": len(mod_pairs),
        "a5_mirrors": len(a5_mirrors),
        "normothymic_mesh_pairs": len(normothymic_mesh.get("paires_satellites", [])),
        "prob_llm_total": prob_llm_total,
        "closure_total": closure_total,
        "d4_total": d4_total,
        "enriched_satellites_z35": len(interm_sats),
        "intermediate_anchors_promoted": interm_promoted_count,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Génère le visualiseur HTML autonome Base 86 Clinique (Couronnes L1 2D/3D)."
    )
    parser.add_argument("--bassins-json", type=Path, default=DEFAULT_BASSINS_JSON)
    parser.add_argument("--search-json", type=Path, default=DEFAULT_SEARCH_JSON)
    parser.add_argument("--mod-pairs-csv", type=Path, default=DEFAULT_MOD_PAIRS_CSV)
    parser.add_argument("--a5-catalog", type=Path, default=DEFAULT_A5_CATALOG_JSON)
    parser.add_argument("--export-metadata", type=Path, default=DEFAULT_EXPORT_METADATA_JSON)
    parser.add_argument("--normothymic-mesh", type=Path, default=DEFAULT_NORMOTHYMIC_MESH_JSON)
    parser.add_argument("--probabilistic-atlas", type=Path, default=DEFAULT_PROB_ATLAS_JSON)
    parser.add_argument("--closure-atlas", type=Path, default=DEFAULT_CLOSURE_ATLAS_JSON)
    parser.add_argument("--d4-atlas", type=Path, default=DEFAULT_D4_ATLAS_JSON)
    parser.add_argument("--intermediate-anchors", type=Path, default=DEFAULT_INTERMEDIATE_ANCHORS_JSON)
    parser.add_argument("--output", type=Path, default=DEFAULT_HTML_OUT)
    parser.add_argument("--require-inputs", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        res = build_base86_viewer_html(
            bassins_json=args.bassins_json,
            search_json=args.search_json,
            mod_pairs_csv=args.mod_pairs_csv,
            html_output=args.output,
            require_inputs=args.require_inputs,
            a5_catalog_json=args.a5_catalog,
            export_metadata_json=args.export_metadata,
            normothymic_mesh_json=args.normothymic_mesh,
            probabilistic_atlas_json=args.probabilistic_atlas,
            closure_atlas_json=args.closure_atlas,
            d4_atlas_json=args.d4_atlas,
            intermediate_anchors_json=args.intermediate_anchors,
        )
    except FileNotFoundError as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 1

    if res is None:
        return 0
    print(
        f"WROTE {res['html_output']} ({res['bytes']} bytes, sha256={res['sha256'][:16]}...) "
        f"[{res['anchors']} ancres, {res['terms']} termes Base 86, {res['d4_total']} termes D4, "
        f"{res['mod_pairs']} paires Set 4, {res['enriched_satellites_z35']} satellites Z3–Z5 enrichis, "
        f"{res['intermediate_anchors_promoted']} ancres intermédiaires promues]"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
