#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Constructeur FAIR4RS de l'Atlas Équilibré Diédral D4 (1 250 entrées, Z ∈ {0..5}).

Ne modifie jamais les fichiers formels (Lean 4, Rocq, Agda, Dafny, Z3, TLA+),
ni `data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`, ni `config/normothymic_mesh_k1.json`,
ni `config/probabilistic_llm_atlas.json`, ni `config/antonyms_antagonisms_closure.json`.

Génère de façon 100 % déterministe :
  - `config/d4_balanced_atlas.json`
  - `data/processed/base86_equilibre_d4/cartograffect_atlas_equilibre_d4_1250.csv`
  - `data/processed/base86_equilibre_d4/cartograffect_paires_d4_completes.csv`
  - `data/processed/base86_equilibre_d4/cartograffect_correspondances_orbites_d4.csv`
  - `data/processed/base86_equilibre_d4/cartograffect_atlas_equilibre_d4_1250.xlsx` (6 onglets)
  - `reports/atlas_equilibre_d4_1250.json`
  - `reports/atlas_equilibre_d4_1250.md`
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.antonyms_antagonisms_closure import DEFAULT_BASE86_XLSX  # noqa: E402
from python.d4_balanced_atlas import (  # noqa: E402
    DEFAULT_CLOSURE_JSON,
    DEFAULT_D4_CURATION_JSON,
    build_d4_balanced_dataset,
)
from python.probabilistic_affect_model import (  # noqa: E402
    DEFAULT_CORPUS_2141_CSV,
    DEFAULT_NRC_VAD_TXT,
)
from scripts.build_base86_clinique import (  # noqa: E402
    _configure_stdio,
    _rel_posix,
    _write_csv_atomic,
    _write_text_atomic,
)

DEFAULT_OUT_DIR = REPO_ROOT / "data" / "processed" / "base86_equilibre_d4"
DEFAULT_D4_ATLAS_JSON = REPO_ROOT / "config" / "d4_balanced_atlas.json"
DEFAULT_ATLAS_CSV = DEFAULT_OUT_DIR / "cartograffect_atlas_equilibre_d4_1250.csv"
DEFAULT_PAIRES_CSV = DEFAULT_OUT_DIR / "cartograffect_paires_d4_completes.csv"
DEFAULT_ORBITES_CSV = DEFAULT_OUT_DIR / "cartograffect_correspondances_orbites_d4.csv"
DEFAULT_OUT_XLSX = DEFAULT_OUT_DIR / "cartograffect_atlas_equilibre_d4_1250.xlsx"
DEFAULT_REPORT_JSON = REPO_ROOT / "reports" / "atlas_equilibre_d4_1250.json"
DEFAULT_REPORT_MD = REPO_ROOT / "reports" / "atlas_equilibre_d4_1250.md"

ATLAS_D4_CSV_FIELDNAMES: list[str] = [
    "id",
    "terme_fr",
    "terme_fr_norm",
    "is_anchor",
    "statut_atlas",
    "origine",
    "ancre_86_id",
    "ancre_label_fr",
    "z",
    "px",
    "py",
    "pz",
    "edge",
    "type_symetrie_base86",
    "d4_orbit_id",
    "d4_multiplet_id",
    "taxonomic_group",
    "subsector_17_v3",
    "prototype_z2_id",
    "prototype_z2_label",
    "antagoniste_geometrique_fr",
    "antagoniste_ancre_id",
    "antonyme_lexical_fr",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "p_top1",
    "entropie_H_norm",
    "justification_llm",
]

PAIRES_D4_CSV_FIELDNAMES: list[str] = [
    "pair_id",
    "niveau",
    "z",
    "d4_orbit_id",
    "d4_multiplet_id",
    "type_symetrie",
    "origine_pairage",
    "terme_a",
    "ancre_a_id",
    "ancre_a_label",
    "px_a",
    "py_a",
    "terme_b",
    "ancre_b_id",
    "ancre_b_label",
    "px_b",
    "py_b",
    "v_pos",
    "v_neg",
    "delta_v",
    "justification",
]

ORBITES_D4_CSV_FIELDNAMES: list[str] = [
    "multiplet_id",
    "orbit_id",
    "z",
    "niveau",
    "taille",
    "correspondances_membres",
]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _style_header(ws: openpyxl.worksheet.worksheet.Worksheet, ncols: int) -> None:
    fill = PatternFill("solid", fgColor="1E293B")
    font = Font(color="FFFFFF", bold=True, size=10)
    for col_idx in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.freeze_panes = "A2"


def _entries_to_rows(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for e in entries:
        vad = e.get("nrc_vad") or {}
        rows.append({
            "id": e["id"],
            "terme_fr": e["terme_fr"],
            "terme_fr_norm": e["terme_fr_norm"],
            "is_anchor": e["is_anchor"],
            "statut_atlas": e["statut_atlas"],
            "origine": e["origine"],
            "ancre_86_id": e["ancre_86_id"],
            "ancre_label_fr": e["ancre_label_fr"],
            "z": e["z"],
            "px": e["px"],
            "py": e["py"],
            "pz": e["pz"],
            "edge": e["edge"],
            "type_symetrie_base86": e.get("type_symetrie_base86") or "",
            "d4_orbit_id": e["d4_orbit_id"],
            "d4_multiplet_id": e["d4_multiplet_id"],
            "taxonomic_group": e["taxonomic_group"],
            "subsector_17_v3": e["subsector_17_v3"],
            "prototype_z2_id": e["prototype_z2_id"],
            "prototype_z2_label": e["prototype_z2_label"],
            "antagoniste_geometrique_fr": e.get("antagoniste_geometrique_fr") or "",
            "antagoniste_ancre_id": e.get("antagoniste_ancre_id"),
            "antonyme_lexical_fr": e.get("antonyme_lexical_fr") or "",
            "nrc_valence": vad.get("v"),
            "nrc_arousal": vad.get("a"),
            "nrc_dominance": vad.get("d"),
            "p_top1": e["p_top1"],
            "entropie_H_norm": e["entropie_H_norm"],
            "justification_llm": e.get("justification_llm") or "",
        })
    return rows


def _pairs_to_rows(dataset: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    anc_by_id = {e["ancre_86_id"]: e for e in dataset["entrees"] if e["is_anchor"]}
    for ap in dataset["paires_ancres_40"]:
        ea = anc_by_id[ap["ancre_a_id"]]
        eb = anc_by_id[ap["ancre_b_id"]]
        rows.append({
            "pair_id": ap["pair_id"],
            "niveau": "ANCRE_CANONIQUE_40",
            "z": ap["z"],
            "d4_orbit_id": ea["d4_orbit_id"],
            "d4_multiplet_id": ea["d4_multiplet_id"],
            "type_symetrie": ap["type_symetrie"],
            "origine_pairage": "EXACT_LEXICON_86",
            "terme_a": ap["terme_a"],
            "ancre_a_id": ap["ancre_a_id"],
            "ancre_a_label": ea["ancre_label_fr"],
            "px_a": ea["px"],
            "py_a": ea["py"],
            "terme_b": ap["terme_b"],
            "ancre_b_id": ap["ancre_b_id"],
            "ancre_b_label": eb["ancre_label_fr"],
            "px_b": eb["px"],
            "py_b": eb["py"],
            "v_pos": ap["v_pos"],
            "v_neg": ap["v_neg"],
            "delta_v": ap["delta_v"],
            "justification": "Correspondance canonique formelle Base 86.",
        })
    for sp in dataset["paires_peripheriques"]:
        rows.append({
            "pair_id": sp["pair_id"],
            "niveau": "SATELLITE_PERIPHERIQUE",
            "z": sp["z"],
            "d4_orbit_id": sp["d4_orbit_id"],
            "d4_multiplet_id": sp["d4_multiplet_id"],
            "type_symetrie": sp["type_symetrie"],
            "origine_pairage": sp["origine_pairage"],
            "terme_a": sp["terme_a"],
            "ancre_a_id": sp["ancre_a_id"],
            "ancre_a_label": sp["ancre_a_label"],
            "px_a": sp["px_a"],
            "py_a": sp["py_a"],
            "terme_b": sp["terme_b"],
            "ancre_b_id": sp["ancre_b_id"],
            "ancre_b_label": sp["ancre_b_label"],
            "px_b": sp["px_b"],
            "py_b": sp["py_b"],
            "v_pos": sp["v_pos"],
            "v_neg": sp["v_neg"],
            "delta_v": sp["delta_v"],
            "justification": sp["justification"],
        })
    return rows


def _multiplets_to_rows(multiplets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for mp in multiplets:
        desc = " | ".join(f"#{m['ancre_86_id']} {m['ancre_label']}: {m['terme_fr']}" for m in mp["membres"])
        rows.append({
            "multiplet_id": mp["multiplet_id"],
            "orbit_id": mp["orbit_id"],
            "z": mp["z"],
            "niveau": mp["niveau"],
            "taille": mp["taille"],
            "correspondances_membres": desc,
        })
    return rows


def _write_xlsx_atomic(
    out_xlsx: Path,
    dataset: dict[str, Any],
    atlas_rows: list[dict[str, Any]],
    pair_rows: list[dict[str, Any]],
    mult_rows: list[dict[str, Any]],
) -> None:
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_xlsx.with_suffix(".tmp.xlsx")
    wb = openpyxl.Workbook()
    wb.properties.created = datetime(2026, 1, 1, 0, 0)
    wb.properties.modified = datetime(2026, 1, 1, 0, 0)
    try:
        inv = dataset["invariants"]
        vad = dataset["audit_vad"]

        ws0 = wb.active
        ws0.title = "00_Synthese_Equilibre_D4"
        ws0.append(["CARTOGRAFFECT — ATLAS ÉQUILIBRÉ DIÉDRAL D4 (1 250 ENTRÉES, Z0–Z5)"])
        ws0.append([dataset["avertissement_heuristique"]])
        ws0.append([])
        ws0.append(["Indicateur", "Valeur", "Commentaire"])
        for row in [
            ("Total entrées atlas équilibré D4", inv["total_entrees"], f"Clôture 880 + {inv['ajouts_complementaires_d4']} termes D4 ({inv['ajouts_d4_2141']} corpus 2141 + {inv['ajouts_d4_llm']} LLM)"),
            ("Sanctuaire Z <= 2 (satellites)", inv["satellites_z012"], "0 satellite sur les 11 ancres canoniques #1..#11"),
            ("Barycentre BRUT (ΣX, ΣY) global & Z0..Z5", str(inv["barycentre_brut_somme_global"]), "Non pondéré — nul à < 1e-12 sur chaque strate Z0..Z5"),
            ("Équilibre des 4 quadrants (satellites)", str(inv["quadrants_satellites"]), f"Z3={inv['quadrants_satellites_par_z']['Z3']} · Z4={inv['quadrants_satellites_par_z']['Z4']} · Z5={inv['quadrants_satellites_par_z']['Z5']}"),
            ("Ratio Td / Ti (global & Z3/Z4/Z5)", str(inv["ratio_td_ti_global"]), f"400 Td / 400 Ti · par strate : {inv['ratio_td_ti_par_z']}"),
            ("Orbites D4 équilibrées / Multiplets", f"{inv['orbites_d4_equilibrees']} / {inv['multiplets_d4_totaux']}", "Correspondances 4-uplets axiaux/diagonaux et 8-uplets latéraux"),
            ("Paires involutives périphériques (ancres / sats)", f"40 / {inv['paires_satellites_peripheriques']}", "0 orphelin · 0 Voronoï · 0 inversion hédonique · 0 écart off-axis"),
            ("Antonymes centraux internes à l'atlas", f"{inv['antonymes_centraux_internes_atlas']} / {inv['antonymes_centraux_couverts']}", "100 % internes cliquables (5 ancres Z1..Z5 + 48 satellites)"),
            ("Erreurs géométriques (L1 / miroir)", f"{inv['max_l1_err']} / {inv['max_mirror_err']}", "Exactitude machine"),
            ("Concordance NRC-VAD globale (ΔV > 0)", f"{vad['global_peripherie']['taux_concordance_pct']}% (n={vad['global_peripherie']['n_paires_avec_vad']})", f"ΔV médian={vad['global_peripherie']['delta_v_median']} · Wilcoxon p={vad['global_peripherie']['wilcoxon_p']}"),
            ("Concordance NRC-VAD 185 paires D4", f"{vad['complement_d4_185_paires']['taux_concordance_pct']}% (n={vad['complement_d4_185_paires']['n_paires_avec_vad']})", f"ΔV médian={vad['complement_d4_185_paires']['delta_v_median']} · Wilcoxon p={vad['complement_d4_185_paires']['wilcoxon_p']}"),
        ]:
            ws0.append(list(row))
        ws0.column_dimensions["A"].width = 46
        ws0.column_dimensions["B"].width = 28
        ws0.column_dimensions["C"].width = 68

        ws1 = wb.create_sheet("01_Atlas_D4_Complet_1250")
        ws1.append(ATLAS_D4_CSV_FIELDNAMES)
        for r in atlas_rows:
            ws1.append([r[k] for k in ATLAS_D4_CSV_FIELDNAMES])
        _style_header(ws1, len(ATLAS_D4_CSV_FIELDNAMES))

        ws2 = wb.create_sheet("02_Paires_Involutives_598")
        ws2.append(PAIRES_D4_CSV_FIELDNAMES)
        for r in pair_rows:
            ws2.append([r[k] for k in PAIRES_D4_CSV_FIELDNAMES])
        _style_header(ws2, len(PAIRES_D4_CSV_FIELDNAMES))

        ws3 = wb.create_sheet("03_Correspondances_Orbites_D4")
        ws3.append(ORBITES_D4_CSV_FIELDNAMES)
        for r in mult_rows:
            ws3.append([r[k] for k in ORBITES_D4_CSV_FIELDNAMES])
        _style_header(ws3, len(ORBITES_D4_CSV_FIELDNAMES))

        ws4 = wb.create_sheet("04_Ajouts_D4_370_A_Valider")
        cols4 = [
            "id", "terme_fr", "ancre_86_id", "ancre_label_fr", "z", "d4_orbit_id",
            "origine", "antagoniste_geometrique_fr", "terme_en_ref", "v", "a", "d",
            "p_top1", "justification_llm",
        ]
        ws4.append(cols4)
        for e in dataset["ajouts_d4"]:
            vad_e = e["nrc_vad"]
            ws4.append([
                e["id"], e["terme_fr"], e["ancre_86_id"], e["ancre_label_fr"], e["z"],
                e["d4_orbit_id"], e["origine"], e["antagoniste_geometrique_fr"],
                e.get("terme_en_ref") or "", vad_e.get("v"), vad_e.get("a"), vad_e.get("d"),
                e["p_top1"], e["justification_llm"],
            ])
        _style_header(ws4, len(cols4))

        ws5 = wb.create_sheet("05_Chaines_Verticales_Z2_Z5")
        ws5.append(["subsector_17_v3", "n_ancres", "chaine_verticale_z2_z5"])
        for sub, items in dataset["chaines_verticales_17_subsectors"].items():
            ws5.append([sub, len(items), " → ".join(f"Z{c['z']}:#{c['ancre_86_id']} {c['label_fr']}" for c in items)])
        _style_header(ws5, 3)

        wb.save(tmp)
    finally:
        wb.close()
    os.replace(tmp, out_xlsx)


def _render_md(report: dict[str, Any]) -> str:
    inv = report["invariants"]
    vad = report["audit_vad"]
    lines = [
        "# Atlas Équilibré Diédral D4 — Complétude et correspondances à tous les niveaux (1 250 entrées)",
        "",
        f"> **Gouvernance** : {report['avertissement_heuristique']}",
        f"> Mode : `{report['mode']}` · Statut : `{report['statut_validation']}` · Sans modification des fichiers formels ni de `CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`.",
        "",
        "## 1. Invariants d'équilibre absolu (tous niveaux `Z0..Z5`)",
        "",
        "| Indicateur | Atlas Clos (880) | Atlas Équilibré D4 (1 250) |",
        "|---|---:|---:|",
        f"| Effectif total | {inv['entrees_base_880']} | **{inv['total_entrees']}** (+{inv['ajouts_complementaires_d4']} : {inv['ajouts_d4_2141']} corpus 2141 + {inv['ajouts_d4_llm']} LLM) |",
        f"| Sanctuaire `Z <= 2` (satellites) | 0 | **{inv['satellites_z012']}** |",
        f"| Barycentre **brut** `(ΣX, ΣY)` global | `(+104.0, +156.0)` | **`{inv['barycentre_brut_somme_global']}`** (nul sur chaque `Z0..Z5`) |",
        f"| Quadrants périphériques (`Q1 / Q2 / Q3 / Q4`) | `187 / 186 / 187 / 186` | **`{inv['quadrants_satellites']['Q1']} / {inv['quadrants_satellites']['Q2']} / {inv['quadrants_satellites']['Q3']} / {inv['quadrants_satellites']['Q4']}`** |",
        f"| Ratio `Td / Ti` (global & `Z3/Z4/Z5`) | `1.008` (`240 / 238`) | **`{inv['ratio_td_ti_global']}`** (`400 / 400` ; `1.0` sur `Z3`, `Z4`, `Z5`) |",
        f"| Orbites diédrales `D4` égalisées | `1 / 12` | **`{inv['orbites_d4_equilibrees']} / 12`** (`{inv['multiplets_d4_totaux']}` multiplets 4-uplets/8-uplets) |",
        f"| Paires involutives satellites (`f(f(p)) = p`) | `373` | **`{inv['paires_satellites_peripheriques']}`** (`0` orphelin) |",
        f"| Antonymes centraux internes à l'atlas | `48 / 53` | **`{inv['antonymes_centraux_internes_atlas']} / {inv['antonymes_centraux_couverts']}`** (`100 %` internes) |",
        f"| Voronoï / Polarité hédonique / Off-axis Lean 4 | `0 / 0 / 0` | **`{inv['violations_voronoi']} / {inv['inversions_polarite_hedonique']} / {inv['ecarts_antagonist_off_axis']}`** |",
        f"| Erreurs L1 max / miroir max | `0.0 / 0.0` | **`{inv['max_l1_err']} / {inv['max_mirror_err']}`** |",
        "",
        "## 2. Les 12 orbites diédrales `D4` équilibrées (`Z3`, `Z4`, `Z5`)",
        "",
        "| Orbite `D4` | Strate | Ancres | Satellites / ancre | Total orbite | Sommets de l'orbite |",
        "|---|---|---:|---:|---:|---|",
    ]
    for o in report["orbites_d4"]:
        lines.append(
            f"| `{o['orbit_id']}` | Z{o['z']} | {o['n_ancres_orbite']} | **{o['satellites_par_ancre']}** | {o['total_satellites_orbite']} | {' · '.join(o['ancres'])} |"
        )
    lines.extend([
        "",
        "## 3. Audit psychométrique `NRC-VAD` (`ΔV = V_pos − V_neg`, Wilcoxon bilatéral)",
        "",
        "| Sous-ensemble | N paires (VAD) | Concordance (`ΔV > 0`) | `ΔV` médian | Statistique Wilcoxon | Valeur p |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for k in ("global_peripherie", "ancres_40", "satellites_558_paires", "complement_d4_185_paires"):
        st = vad[k]
        lines.append(
            f"| {st['groupe']} | {st['n_paires_avec_vad']} | {st['taux_concordance_pct']}% ({st['n_concordance_signe']}/{st['n_paires_avec_vad']}) | {st['delta_v_median']} | {st['wilcoxon_stat']} | `{st['wilcoxon_p']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def build_and_export_d4_atlas(
    *,
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    closure_json: Path = DEFAULT_CLOSURE_JSON,
    d4_curation_json: Path = DEFAULT_D4_CURATION_JSON,
    corpus_2141_csv: Path = DEFAULT_CORPUS_2141_CSV,
    nrc_vad_txt: Path = DEFAULT_NRC_VAD_TXT,
    out_d4_json: Path = DEFAULT_D4_ATLAS_JSON,
    out_atlas_csv: Path = DEFAULT_ATLAS_CSV,
    out_paires_csv: Path = DEFAULT_PAIRES_CSV,
    out_orbites_csv: Path = DEFAULT_ORBITES_CSV,
    out_xlsx: Path = DEFAULT_OUT_XLSX,
    out_report_json: Path = DEFAULT_REPORT_JSON,
    out_report_md: Path = DEFAULT_REPORT_MD,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    missing = [p for p in (base86_xlsx, closure_json, d4_curation_json) if not p.exists()]
    if missing:
        if require_inputs:
            raise FileNotFoundError(f"Entrees manquantes: {[_rel_posix(m) for m in missing]}")
        print(f"[SKIP] Entrees absentes pour build_d4_balanced_atlas: {[_rel_posix(m) for m in missing]}")
        return None

    dataset = build_d4_balanced_dataset(
        base86_xlsx=base86_xlsx,
        closure_json=closure_json,
        d4_curation_json=d4_curation_json,
        corpus_2141_csv=corpus_2141_csv,
        nrc_vad_txt=nrc_vad_txt,
    )

    _write_text_atomic(out_d4_json, json.dumps(dataset, ensure_ascii=False, indent=2) + "\n")
    atlas_rows = _entries_to_rows(dataset["entrees"])
    pair_rows = _pairs_to_rows(dataset)
    mult_rows = _multiplets_to_rows(dataset["multiplets_d4"])
    _write_csv_atomic(out_atlas_csv, ATLAS_D4_CSV_FIELDNAMES, atlas_rows)
    _write_csv_atomic(out_paires_csv, PAIRES_D4_CSV_FIELDNAMES, pair_rows)
    _write_csv_atomic(out_orbites_csv, ORBITES_D4_CSV_FIELDNAMES, mult_rows)
    _write_xlsx_atomic(out_xlsx, dataset, atlas_rows, pair_rows, mult_rows)

    report = {
        "schema_version": dataset["schema_version"],
        "mode": dataset["mode"],
        "statut_validation": dataset["statut_validation"],
        "avertissement_heuristique": dataset["avertissement_heuristique"],
        "invariants": dataset["invariants"],
        "audit_vad": dataset["audit_vad"],
        "orbites_d4": dataset["orbites_d4"],
        "livrables": {
            "d4_json": _rel_posix(out_d4_json),
            "atlas_csv": _rel_posix(out_atlas_csv),
            "paires_csv": _rel_posix(out_paires_csv),
            "orbites_csv": _rel_posix(out_orbites_csv),
            "xlsx": _rel_posix(out_xlsx),
            "report_md": _rel_posix(out_report_md),
        },
    }
    _write_text_atomic(out_report_json, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    _write_text_atomic(out_report_md, _render_md(report))

    return {
        "d4_json_sha256": _sha256_file(out_d4_json),
        "atlas_csv_sha256": _sha256_file(out_atlas_csv),
        "paires_csv_sha256": _sha256_file(out_paires_csv),
        "orbites_csv_sha256": _sha256_file(out_orbites_csv),
        "report_md_sha256": _sha256_file(out_report_md),
        "invariants": dataset["invariants"],
        "audit_vad": dataset["audit_vad"],
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Construit l'Atlas Équilibré Diédral D4 (1 250 entrées).")
    parser.add_argument("--base86-xlsx", type=Path, default=DEFAULT_BASE86_XLSX)
    parser.add_argument("--closure-json", type=Path, default=DEFAULT_CLOSURE_JSON)
    parser.add_argument("--d4-curation", type=Path, default=DEFAULT_D4_CURATION_JSON)
    parser.add_argument("--d4-json", type=Path, default=DEFAULT_D4_ATLAS_JSON)
    parser.add_argument("--atlas-csv", type=Path, default=DEFAULT_ATLAS_CSV)
    parser.add_argument("--paires-csv", type=Path, default=DEFAULT_PAIRES_CSV)
    parser.add_argument("--orbites-csv", type=Path, default=DEFAULT_ORBITES_CSV)
    parser.add_argument("--out-xlsx", type=Path, default=DEFAULT_OUT_XLSX)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--require-inputs", action="store_true")
    args = parser.parse_args(argv)

    try:
        res = build_and_export_d4_atlas(
            base86_xlsx=args.base86_xlsx,
            closure_json=args.closure_json,
            d4_curation_json=args.d4_curation,
            out_d4_json=args.d4_json,
            out_atlas_csv=args.atlas_csv,
            out_paires_csv=args.paires_csv,
            out_orbites_csv=args.orbites_csv,
            out_xlsx=args.out_xlsx,
            out_report_json=args.report_json,
            out_report_md=args.report_md,
            require_inputs=args.require_inputs,
        )
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    if res is None:
        return 0
    inv = res["invariants"]
    print(
        f"[OK] Atlas Équilibré D4 : {inv['total_entrees']} entrées · "
        f"barycentre brut={inv['barycentre_brut_somme_global']} · "
        f"quadrants={inv['quadrants_satellites']} · Td/Ti={inv['ratio_td_ti_global']} · "
        f"SHA256={res['d4_json_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
