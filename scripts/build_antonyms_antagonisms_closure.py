#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Constructeur FAIR4RS de l'Atlas Involutif Clos (880 entrées, 100 % pairé en
antagonismes régulateurs et antonymes lexicaux, géométrie pure L1).

Ne modifie jamais les fichiers formels (Lean 4, Rocq, Agda, Dafny, Z3, TLA+),
ni `data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`, ni `config/normothymic_mesh_k1.json`,
ni `config/probabilistic_llm_atlas.json`.

Génère de façon 100 % déterministe :
  - `config/antonyms_antagonisms_closure.json`
  - `data/processed/base86_cloture_involutive/cartograffect_atlas_involutif_clos.csv`
  - `data/processed/base86_cloture_involutive/cartograffect_paires_involutives_completes.csv`
  - `data/processed/base86_cloture_involutive/cartograffect_atlas_involutif_clos.xlsx`
  - `reports/cloture_antonymes_antagonismes.json`
  - `reports/cloture_antonymes_antagonismes.md`

Politique FAIR4RS : en l'absence des fichiers sources requis, affiche `[SKIP]`
propre (code 0, ou 1 si `--require-inputs`).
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

from python.antonyms_antagonisms_closure import (  # noqa: E402
    DEFAULT_BASE86_XLSX,
    DEFAULT_CURATION_JSON,
    DEFAULT_PROB_ATLAS_JSON,
    build_closure_dataset,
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

DEFAULT_OUT_DIR = REPO_ROOT / "data" / "processed" / "base86_cloture_involutive"
DEFAULT_CLOSURE_JSON = REPO_ROOT / "config" / "antonyms_antagonisms_closure.json"
DEFAULT_ATLAS_CSV = DEFAULT_OUT_DIR / "cartograffect_atlas_involutif_clos.csv"
DEFAULT_PAIRES_CSV = DEFAULT_OUT_DIR / "cartograffect_paires_involutives_completes.csv"
DEFAULT_OUT_XLSX = DEFAULT_OUT_DIR / "cartograffect_atlas_involutif_clos.xlsx"
DEFAULT_REPORT_JSON = REPO_ROOT / "reports" / "cloture_antonymes_antagonismes.json"
DEFAULT_REPORT_MD = REPO_ROOT / "reports" / "cloture_antonymes_antagonismes.md"

ATLAS_CLOS_CSV_FIELDNAMES: list[str] = [
    "id",
    "terme_fr",
    "terme_fr_norm",
    "is_anchor",
    "statut_atlas",
    "origine",
    "origine_cloture",
    "alignement_cloture",
    "ancre_86_id",
    "ancre_label_fr",
    "type_symetrie_base86",
    "z",
    "px",
    "py",
    "pz",
    "edge",
    "antagoniste_geometrique_fr",
    "antagoniste_ancre_id",
    "antonyme_lexical_fr",
    "p_top1",
    "entropie_H_norm",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "justification_llm",
]

PAIRES_CLOS_CSV_FIELDNAMES: list[str] = [
    "pair_id",
    "niveau",
    "z",
    "type_symetrie",
    "origine_pairage",
    "terme_a",
    "ancre_a_id",
    "ancre_a_label",
    "px_a",
    "py_a",
    "edge_a",
    "terme_b",
    "ancre_b_id",
    "ancre_b_label",
    "px_b",
    "py_b",
    "edge_b",
    "v_pos",
    "v_neg",
    "delta_v",
    "pair_id_lexical_base582",
    "justification",
]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _entries_to_csv_rows(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
            "origine_cloture": e.get("origine_cloture") or "",
            "alignement_cloture": e.get("alignement_cloture") or "",
            "ancre_86_id": e["ancre_86_id"],
            "ancre_label_fr": e["ancre_label_fr"],
            "type_symetrie_base86": e.get("type_symetrie_base86") or "",
            "z": e["z"],
            "px": e["px"],
            "py": e["py"],
            "pz": e["pz"],
            "edge": e["edge"],
            "antagoniste_geometrique_fr": e.get("antagoniste_geometrique_fr") or "",
            "antagoniste_ancre_id": e.get("antagoniste_ancre_id"),
            "antonyme_lexical_fr": e.get("antonyme_lexical_fr") or "",
            "p_top1": e["p_top1"],
            "entropie_H_norm": e["entropie_H_norm"],
            "nrc_valence": vad.get("v"),
            "nrc_arousal": vad.get("a"),
            "nrc_dominance": vad.get("d"),
            "justification_llm": e.get("justification_llm") or "",
        })
    return rows


def _pairs_to_csv_rows(dataset: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    anc_by_id = {e["ancre_86_id"]: e for e in dataset["entrees"] if e["is_anchor"]}
    for ap in dataset["paires_ancres_40"]:
        ea = anc_by_id[ap["ancre_a_id"]]
        eb = anc_by_id[ap["ancre_b_id"]]
        rows.append({
            "pair_id": ap["pair_id"],
            "niveau": "ANCRE_CANONIQUE_40",
            "z": ap["z"],
            "type_symetrie": ap["type_symetrie"],
            "origine_pairage": "EXACT_LEXICON_86",
            "terme_a": ap["terme_a"],
            "ancre_a_id": ap["ancre_a_id"],
            "ancre_a_label": ea["ancre_label_fr"],
            "px_a": ea["px"],
            "py_a": ea["py"],
            "edge_a": ea["edge"],
            "terme_b": ap["terme_b"],
            "ancre_b_id": ap["ancre_b_id"],
            "ancre_b_label": eb["ancre_label_fr"],
            "px_b": eb["px"],
            "py_b": eb["py"],
            "edge_b": eb["edge"],
            "v_pos": ap["v_pos"],
            "v_neg": ap["v_neg"],
            "delta_v": ap["delta_v"],
            "pair_id_lexical_base582": ap["pair_id"],
            "justification": "Correspondance canonique formelle Base 86.",
        })
    for sp in dataset["paires_peripheriques"]:
        rows.append({
            "pair_id": sp["pair_id"],
            "niveau": "SATELLITE_PERIPHERIQUE",
            "z": sp["z"],
            "type_symetrie": sp["type_symetrie"],
            "origine_pairage": sp["origine_pairage"],
            "terme_a": sp["terme_a"],
            "ancre_a_id": sp["ancre_a_id"],
            "ancre_a_label": sp["ancre_a_label"],
            "px_a": sp["px_a"],
            "py_a": sp["py_a"],
            "edge_a": sp["edge_a"],
            "terme_b": sp["terme_b"],
            "ancre_b_id": sp["ancre_b_id"],
            "ancre_b_label": sp["ancre_b_label"],
            "px_b": sp["px_b"],
            "py_b": sp["py_b"],
            "edge_b": sp["edge_b"],
            "v_pos": sp["v_pos"],
            "v_neg": sp["v_neg"],
            "delta_v": sp["delta_v"],
            "pair_id_lexical_base582": sp.get("pair_id_lexical_base582") or "",
            "justification": sp["justification"],
        })
    return rows


def _style_header_row(ws: openpyxl.worksheet.worksheet.Worksheet, ncols: int) -> None:
    fill = PatternFill("solid", fgColor="1E293B")
    font = Font(color="FFFFFF", bold=True, size=10)
    for col_idx in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.freeze_panes = "A2"


def _write_closure_xlsx_atomic(
    out_xlsx: Path,
    dataset: dict[str, Any],
    atlas_rows: list[dict[str, Any]],
    pair_rows: list[dict[str, Any]],
) -> None:
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_xlsx.with_suffix(".tmp.xlsx")
    wb = openpyxl.Workbook()
    wb.properties.created = datetime(2026, 1, 1, 0, 0)
    wb.properties.modified = datetime(2026, 1, 1, 0, 0)
    try:
        inv = dataset["invariants"]
        vad = dataset["audit_vad"]

        # Onglet 0 : Synthèse
        ws0 = wb.active
        ws0.title = "00_Synthese_Cloture_Involutive"
        ws0.append(["CARTOGRAFFECT — CLÔTURE INVOLUTIVE ET LEXICALE INTÉGRALE (BASE 86)"])
        ws0.append([dataset["avertissement_heuristique"]])
        ws0.append([])
        ws0.append(["Indicateur", "Valeur", "Commentaire"])
        summary_rows = [
            ("Total entrées atlas clos", inv["total_entrees"], f"Base 714 + {inv['miroirs_peripheriques_ajoutes']} miroirs ajoutés"),
            ("Ancres canoniques / Sanctuaire Z <= 2", f"{inv['ancres']} / {inv['satellites_z012']} sat.", "0 satellite sur les 11 ancres canoniques #1..#11"),
            ("Paires périphériques involutives (ancres / sats)", f"{inv['paires_ancres_peripheriques']} / {inv['paires_satellites_peripheriques']}", "Bijection stricte f(f(p)) = p ; 0 satellite orphelin"),
            ("Déséquilibre périphérique total (avant -> après)", f"{inv['desequilibre_total_avant_714']} -> {inv['desequilibre_total_apres_clos']}", "Effectif strictement égal n(A) == n(B) sur les 36 couples Z3..Z5"),
            ("Origine paires satellites (Base 582 / Interne 714 / Miroirs)", f"{inv['paires_isomorphes_base582']} / {inv['paires_internes_atlas714']} / {inv['miroirs_peripheriques_ajoutes']}", "207 paires sur stock existant + 166 miroirs dédiés"),
            ("Miroirs ajoutés (Set4 2141 / A5 dédup / LLM)", f"{inv['miroirs_origine_2141_set4']} / {inv['miroirs_origine_a5_deduplique']} / {inv['miroirs_origine_lexique_llm']}", f"{inv['miroirs_avec_nrc_vad']}/{inv['miroirs_peripheriques_ajoutes']} avec normes NRC-VAD"),
            ("Antonymes centraux (5 ancres + 48 satellites)", f"{inv['antonymes_centraux_couverts']} / {inv['antonymes_centraux_attendus']}", f"Dont {inv['antonymes_centraux_dans_atlas_clos']} pointant dans l'atlas clos"),
            ("Divergences tracées en double lien", inv["divergences_tracees_double_lien"], "55 divergences Base 582 + 2 isomorphes reclassées"),
            ("Collisions (doublons / modulateurs Set 4)", f"{inv['doublons_lexicaux']} / {inv['collisions_modulateurs_set4']}", "Unicité lexicale stricte à 100 %"),
            ("Erreur L1 max / Erreur miroir max", f"{inv['max_l1_err']} / {inv['max_mirror_err']}", "Exactitude L1 et involutive machine (< 1e-12)"),
            ("Barycentre normalisé global", str(inv["barycentre_normalise_global"]), "Par strate Z0..Z5 = (0.0, 0.0)"),
            ("Concordance NRC-VAD globale (ΔV > 0)", f"{vad['global_peripherie']['taux_concordance_pct']}% (n={vad['global_peripherie']['n_paires_avec_vad']})", f"ΔV médian={vad['global_peripherie']['delta_v_median']}, Wilcoxon p={vad['global_peripherie']['wilcoxon_p']}"),
            ("Concordance NRC-VAD miroirs ajoutés", f"{vad['miroirs_ajoutes_166']['taux_concordance_pct']}% (n={vad['miroirs_ajoutes_166']['n_paires_avec_vad']})", f"ΔV médian={vad['miroirs_ajoutes_166']['delta_v_median']}, Wilcoxon p={vad['miroirs_ajoutes_166']['wilcoxon_p']}"),
        ]
        for r in summary_rows:
            ws0.append(list(r))
        ws0.column_dimensions["A"].width = 48
        ws0.column_dimensions["B"].width = 24
        ws0.column_dimensions["C"].width = 62

        # Onglet 1 : Atlas complet
        ws1 = wb.create_sheet("01_Atlas_Involutif_Complet")
        ws1.append(ATLAS_CLOS_CSV_FIELDNAMES)
        for row in atlas_rows:
            ws1.append([row[k] for k in ATLAS_CLOS_CSV_FIELDNAMES])
        _style_header_row(ws1, len(ATLAS_CLOS_CSV_FIELDNAMES))

        # Onglet 2 : Paires involutives périphériques + ancres
        ws2 = wb.create_sheet("02_Paires_Involutives_Periph")
        ws2.append(PAIRES_CLOS_CSV_FIELDNAMES)
        for row in pair_rows:
            ws2.append([row[k] for k in PAIRES_CLOS_CSV_FIELDNAMES])
        _style_header_row(ws2, len(PAIRES_CLOS_CSV_FIELDNAMES))

        # Onglet 3 : 166 Miroirs ajoutés à valider
        ws3 = wb.create_sheet("03_Miroirs_Ajoutes_A_Valider")
        mir_cols = [
            "id", "terme_fr", "ancre_86_id", "ancre_label_fr", "z", "origine",
            "antagoniste_geometrique_fr", "antagoniste_ancre_id", "terme_en_ref",
            "v", "a", "d", "p_top1", "entropie_H_norm", "justification_llm",
        ]
        ws3.append(mir_cols)
        for m in dataset["miroirs_ajoutes"]:
            vad_m = m["nrc_vad"]
            ws3.append([
                m["id"], m["terme_fr"], m["ancre_86_id"], m["ancre_label_fr"], m["z"],
                m["origine"], m["antagoniste_geometrique_fr"], m["antagoniste_ancre_id"],
                m.get("terme_en_ref") or "", vad_m.get("v"), vad_m.get("a"), vad_m.get("d"),
                m["p_top1"], m["entropie_H_norm"], m["justification_llm"],
            ])
        _style_header_row(ws3, len(mir_cols))

        # Onglet 4 : 53 Antonymes centraux
        ws4 = wb.create_sheet("04_Antonymes_Centraux_48_Plus")
        cen_cols = [
            "terme_fr", "ancre_86_id", "is_anchor", "antonyme_lexical_fr",
            "antonyme_dans_atlas_clos", "terme_en_ref_antonyme", "justification_clinique",
        ]
        ws4.append(cen_cols)
        for c in dataset["antonymes_centraux"]:
            ws4.append([
                c["terme_fr"], c["ancre_86_id"], c["is_anchor"], c["antonyme_lexical_fr"],
                c["antonyme_dans_atlas_clos"], c["terme_en_ref_antonyme"], c["justification_clinique"],
            ])
        _style_header_row(ws4, len(cen_cols))

        # Onglet 5 : Divergences double lien
        ws5 = wb.create_sheet("05_Divergences_Double_Lien")
        div_cols = [
            "pair_id_base582", "statut_divergence", "terme_a", "bassin_a", "antagoniste_involutif_a",
            "terme_b", "bassin_b", "antagoniste_involutif_b",
        ]
        ws5.append(div_cols)
        for d in dataset["divergences_double_lien"]:
            ws5.append([d[k] for k in div_cols])
        _style_header_row(ws5, len(div_cols))

        wb.save(tmp_path)
    finally:
        wb.close()
    os.replace(tmp_path, out_xlsx)


def _render_report_md(report: dict[str, Any]) -> str:
    inv = report["invariants"]
    vad = report["audit_vad"]
    lines: list[str] = [
        "# Clôture intégrale des antonymes et antagonismes régulateurs (Base 86)",
        "",
        f"> **Gouvernance** : {report['avertissement_heuristique']}",
        f"> Mode : `{report['mode']}` · Statut : `{report['statut_validation']}` · Sans modification des fichiers formels ni du classeur source `CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`.",
        "",
        "## 1. Synthèse de la fermeture involutive et lexicale",
        "",
        "| Indicateur | Avant (Atlas 714) | Après (Atlas Involutif Clos) |",
        "|---|---:|---:|",
        f"| Effectif total | {inv['entrees_base_714']} | {inv['total_entrees']} |",
        f"| Satellites Z <= 2 (sanctuaire) | 0 | {inv['satellites_z012']} |",
        f"| Satellites périphériques Z3–Z5 | 580 | {inv['satellites_peripheriques_z35']} |",
        f"| Paires satellites involutives 1-pour-1 | 40 isomorphes Base 582 | {inv['paires_satellites_peripheriques']} ({inv['paires_isomorphes_base582']} Base 582 + {inv['paires_internes_atlas714']} internes + {inv['miroirs_peripheriques_ajoutes']} miroirs) |",
        f"| Déséquilibre total sur 36 couples Z3–Z5 (`Σ|nA-nB|`) | {inv['desequilibre_total_avant_714']} | {inv['desequilibre_total_apres_clos']} |",
        f"| Satellites périphériques orphelins | 500 | {inv['orphelins_peripheriques_apres']} |",
        f"| Termes centraux avec antonyme lexical (`5 ancres + 48 sat.`) | 2 | {inv['antonymes_centraux_couverts']} / {inv['antonymes_centraux_attendus']} ({inv['antonymes_centraux_dans_atlas_clos']} internes à l'atlas) |",
        f"| Divergences tracées en double lien | 55 (+2 reclassements) | {inv['divergences_tracees_double_lien']} |",
        f"| Collisions (doublons / modulateurs Set 4) | 0 / 0 | {inv['doublons_lexicaux']} / {inv['collisions_modulateurs_set4']} |",
        f"| Erreur L1 max / Erreur miroir max | — | `{inv['max_l1_err']}` / `{inv['max_mirror_err']}` |",
        f"| Barycentre normalisé global | — | `{inv['barycentre_normalise_global']}` |",
        "",
        "## 2. Audit psychométrique NRC-VAD (opposition de valence `ΔV = V_pos - V_neg`)",
        "",
        "| Sous-ensemble | N paires (avec VAD) | Concordance signe (`ΔV > 0`) | `ΔV` médian | Statistique Wilcoxon | Valeur p bilatérale |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key in (
        "global_peripherie",
        "ancres_40",
        "satellites_toutes_paires",
        "base86_isomorphe_exact",
        "pairage_interne_atlas714",
        "miroirs_ajoutes_166",
    ):
        st = vad[key]
        lines.append(
            f"| {st['groupe']} | {st['n_paires_avec_vad']} | {st['taux_concordance_pct']}% ({st['n_concordance_signe']}/{st['n_paires_avec_vad']}) | {st['delta_v_median']} | {st['wilcoxon_stat']} | `{st['wilcoxon_p']}` |"
        )

    lines.extend([
        "",
        "## 3. Équilibrage des 36 paires périphériques `Z ∈ {3, 4, 5}`",
        "",
        "| Strate | Symétrie | Couple régulateur | Avant (`nA` vs `nB`, diff) | Après (`nA == nB`) | Isomorphes 582 / Internes 714 / Miroirs |",
        "|---|---|---|---:|---:|---:|",
    ])
    for c in report["couverture_36_paires"]:
        lines.append(
            f"| Z{c['z']} | {c['type_symetrie']} | #{c['ancre_a_id']} {c['ancre_a_label']} ↔ #{c['ancre_b_id']} {c['ancre_b_label']} | {c['sat_a_avant_714']} vs {c['sat_b_avant_714']} (diff {c['desequilibre_avant_714']}) | **{c['sat_a_apres_clos']} == {c['sat_b_apres_clos']}** | {c['paires_isomorphes_582']} / {c['paires_internes_714']} / {c['miroirs_ajoutes']} |"
        )
    lines.append("")
    return "\n".join(lines)


def build_and_export_closure(
    *,
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    prob_atlas_json: Path = DEFAULT_PROB_ATLAS_JSON,
    curation_json: Path = DEFAULT_CURATION_JSON,
    corpus_2141_csv: Path = DEFAULT_CORPUS_2141_CSV,
    nrc_vad_txt: Path = DEFAULT_NRC_VAD_TXT,
    out_closure_json: Path = DEFAULT_CLOSURE_JSON,
    out_atlas_csv: Path = DEFAULT_ATLAS_CSV,
    out_paires_csv: Path = DEFAULT_PAIRES_CSV,
    out_xlsx: Path = DEFAULT_OUT_XLSX,
    out_report_json: Path = DEFAULT_REPORT_JSON,
    out_report_md: Path = DEFAULT_REPORT_MD,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    """Exécute la fermeture intégrale et exporte tous les livrables de manière atomique."""
    missing = [p for p in (base86_xlsx, prob_atlas_json, curation_json) if not p.exists()]
    if missing:
        if require_inputs:
            raise FileNotFoundError(f"Entrees manquantes: {[_rel_posix(m) for m in missing]}")
        print(f"[SKIP] Entrees absentes pour build_antonyms_antagonisms_closure: {[_rel_posix(m) for m in missing]}")
        return None

    dataset = build_closure_dataset(
        base86_xlsx=base86_xlsx,
        prob_atlas_json=prob_atlas_json,
        curation_json=curation_json,
        corpus_2141_csv=corpus_2141_csv,
        nrc_vad_txt=nrc_vad_txt,
    )

    _write_text_atomic(
        out_closure_json,
        json.dumps(dataset, ensure_ascii=False, indent=2) + "\n",
    )

    atlas_csv_rows = _entries_to_csv_rows(dataset["entrees"])
    pair_csv_rows = _pairs_to_csv_rows(dataset)
    _write_csv_atomic(out_atlas_csv, ATLAS_CLOS_CSV_FIELDNAMES, atlas_csv_rows)
    _write_csv_atomic(out_paires_csv, PAIRES_CLOS_CSV_FIELDNAMES, pair_csv_rows)
    _write_closure_xlsx_atomic(out_xlsx, dataset, atlas_csv_rows, pair_csv_rows)

    report = {
        "schema_version": dataset["schema_version"],
        "mode": dataset["mode"],
        "statut_validation": dataset["statut_validation"],
        "avertissement_heuristique": dataset["avertissement_heuristique"],
        "invariants": dataset["invariants"],
        "audit_vad": dataset["audit_vad"],
        "couverture_36_paires": dataset["couverture_36_paires"],
        "divergences_double_lien": dataset["divergences_double_lien"],
        "livrables": {
            "closure_json": _rel_posix(out_closure_json),
            "atlas_csv": _rel_posix(out_atlas_csv),
            "paires_csv": _rel_posix(out_paires_csv),
            "xlsx": _rel_posix(out_xlsx),
            "report_md": _rel_posix(out_report_md),
        },
    }
    _write_text_atomic(
        out_report_json,
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
    )
    _write_text_atomic(out_report_md, _render_report_md(report))

    return {
        "closure_json_sha256": _sha256_file(out_closure_json),
        "atlas_csv_sha256": _sha256_file(out_atlas_csv),
        "paires_csv_sha256": _sha256_file(out_paires_csv),
        "report_json_sha256": _sha256_file(out_report_json),
        "report_md_sha256": _sha256_file(out_report_md),
        "invariants": dataset["invariants"],
        "audit_vad": dataset["audit_vad"],
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Fermeture intégrale des antonymes et antagonismes Base 86.")
    parser.add_argument("--base86-xlsx", type=Path, default=DEFAULT_BASE86_XLSX)
    parser.add_argument("--prob-atlas", type=Path, default=DEFAULT_PROB_ATLAS_JSON)
    parser.add_argument("--curation-json", type=Path, default=DEFAULT_CURATION_JSON)
    parser.add_argument("--closure-json", type=Path, default=DEFAULT_CLOSURE_JSON)
    parser.add_argument("--atlas-csv", type=Path, default=DEFAULT_ATLAS_CSV)
    parser.add_argument("--paires-csv", type=Path, default=DEFAULT_PAIRES_CSV)
    parser.add_argument("--out-xlsx", type=Path, default=DEFAULT_OUT_XLSX)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--require-inputs", action="store_true")
    args = parser.parse_args(argv)

    try:
        res = build_and_export_closure(
            base86_xlsx=args.base86_xlsx,
            prob_atlas_json=args.prob_atlas,
            curation_json=args.curation_json,
            out_closure_json=args.closure_json,
            out_atlas_csv=args.atlas_csv,
            out_paires_csv=args.paires_csv,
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
        f"[OK] Atlas Involutif Clos : {inv['total_entrees']} entrées · "
        f"{inv['paires_satellites_peripheriques']} paires périphériques · "
        f"{inv['orphelins_peripheriques_apres']} orphelins · "
        f"{inv['antonymes_centraux_couverts']}/{inv['antonymes_centraux_attendus']} centraux · "
        f"max_l1_err={inv['max_l1_err']} · SHA256={res['closure_json_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
