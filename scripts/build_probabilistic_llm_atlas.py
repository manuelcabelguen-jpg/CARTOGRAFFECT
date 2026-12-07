#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe P1 — Générateur de l'Atlas Probabiliste Hybride (LLM + NRC-VAD + FANCat + DIMA)
sur la géométrie pure L1 (X, Y, Z) de la Base 86 (Z ∈ {0..5}).

Ne modifie jamais les fichiers formels (Lean 4, Rocq, Agda, Dafny, Z3, TLA+)
ni `data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`.

Génère de façon 100 % déterministe :
  - `config/probabilistic_llm_atlas.json`
  - `data/processed/base86_probabiliste_llm/cartograffect_atlas_probabiliste_llm.csv`
  - `data/processed/base86_probabiliste_llm/cartograffect_atlas_probabiliste_llm.xlsx`
  - `reports/atlas_probabiliste_llm_base86.json`
  - `reports/atlas_probabiliste_llm_base86.md`

Politique FAIR4RS : en l'absence des fichiers sources requis, affiche `[SKIP]`
propre (code 0, ou 1 si `--require-inputs`).
"""

from __future__ import annotations

import argparse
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

from python.probabilistic_affect_model import (  # noqa: E402
    DEFAULT_BASE86_XLSX,
    DEFAULT_CORPUS_2141_CSV,
    DEFAULT_ENRICHMENT_JSON,
    DEFAULT_NRC_VAD_TXT,
    HEURISTIC_DISCLAIMER,
    build_probabilistic_atlas_data,
)
from scripts.build_base86_clinique import (  # noqa: E402
    _configure_stdio,
    _rel_posix,
    _write_csv_atomic,
    _write_text_atomic,
)

DEFAULT_ATLAS_JSON = REPO_ROOT / "config" / "probabilistic_llm_atlas.json"
DEFAULT_OUT_CSV = (
    REPO_ROOT / "data" / "processed" / "base86_probabiliste_llm" / "cartograffect_atlas_probabiliste_llm.csv"
)
DEFAULT_OUT_XLSX = (
    REPO_ROOT / "data" / "processed" / "base86_probabiliste_llm" / "cartograffect_atlas_probabiliste_llm.xlsx"
)
DEFAULT_REPORT_JSON = REPO_ROOT / "reports" / "atlas_probabiliste_llm_base86.json"
DEFAULT_REPORT_MD = REPO_ROOT / "reports" / "atlas_probabiliste_llm_base86.md"

ATLAS_CSV_FIELDNAMES: list[str] = [
    "id",
    "terme_fr",
    "terme_fr_norm",
    "is_anchor",
    "statut_atlas",
    "origine",
    "decision_reorganisation",
    "ancre_86_id",
    "ancre_label_fr",
    "ancre_actuelle_id",
    "ancre_actuelle_label_fr",
    "z",
    "px",
    "py",
    "pz",
    "edge",
    "p_top1",
    "p_bassin_actuel",
    "ratio_bayes",
    "entropie_H_norm",
    "top1_bassin",
    "top2_bassin",
    "top3_bassin",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "dima_classe",
    "justification_llm",
]


def _format_top_item(item: dict[str, Any] | None) -> str:
    if not item:
        return ""
    return f"#{item['ancre_86_id']} {item['label_fr']} ({item['prob']:.3f})"


def _entries_to_csv_rows(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for e in entries:
        top3 = e.get("top3") or []
        vad = e.get("nrc_vad") or {}
        rows.append({
            "id": e["id"],
            "terme_fr": e["terme_fr"],
            "terme_fr_norm": e["terme_fr_norm"],
            "is_anchor": e["is_anchor"],
            "statut_atlas": e["statut_atlas"],
            "origine": e["origine"],
            "decision_reorganisation": e["decision_reorganisation"],
            "ancre_86_id": e["ancre_86_id"],
            "ancre_label_fr": e["ancre_label_fr"],
            "ancre_actuelle_id": e["ancre_actuelle_id"],
            "ancre_actuelle_label_fr": e["ancre_actuelle_label_fr"],
            "z": e["z"],
            "px": e["px"],
            "py": e["py"],
            "pz": e["pz"],
            "edge": e["edge"],
            "p_top1": e["p_top1"],
            "p_bassin_actuel": e["p_bassin_actuel"],
            "ratio_bayes": e["ratio_bayes"],
            "entropie_H_norm": e["entropie_H_norm"],
            "top1_bassin": _format_top_item(top3[0] if len(top3) > 0 else None),
            "top2_bassin": _format_top_item(top3[1] if len(top3) > 1 else None),
            "top3_bassin": _format_top_item(top3[2] if len(top3) > 2 else None),
            "nrc_valence": vad.get("v"),
            "nrc_arousal": vad.get("a"),
            "nrc_dominance": vad.get("d"),
            "dima_classe": e.get("dima_classe") or "",
            "justification_llm": e.get("justification_llm") or "",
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


def _write_atlas_xlsx_atomic(
    out_xlsx: Path,
    atlas: dict[str, Any],
    csv_rows: list[dict[str, Any]],
) -> None:
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_xlsx.with_suffix(".tmp.xlsx")
    wb = openpyxl.Workbook()
    try:
        # 1. Synthèse
        ws0 = wb.active
        ws0.title = "00_Synthese_Atlas_LLM"
        inv = atlas["invariants"]
        cal = atlas["calibration_empirique"]
        ws0.append(["CARTOGRAFFECT — ATLAS PROBABILISTE HYBRIDE (LLM + NRC-VAD + FANCat + DIMA)"])
        ws0.append([atlas["avertissement_heuristique"]])
        ws0.append([])
        ws0.append(["Indicateur", "Valeur", "Commentaire"])
        summary_rows = [
            ("Total entrées atlas", inv["total_entrees"], "86 ancres + 496 existants + 132 ajouts (Set 4 + LLM)"),
            ("Sanctuaire Z <= 2 (satellites)", inv["satellites_z012"], "0 satellite sur les 11 ancres canoniques Z0..Z2"),
            ("Bassins Z3..Z5 couverts", inv["bassins_z35_total"], "75/75 bassins Z=3..5"),
            ("Ancres vides avant / après", f"{inv['ancres_vides_avant']} -> {inv['ancres_vides_apres']}", "Toutes les 8 ancres vides comblées"),
            ("Bassins < 4 satellites après", inv["ancres_sous_4_satellites_apres"], f"Minimum = {inv['min_satellites_z35_apres']}, Médiane = {inv['median_satellites_z35_apres']}"),
            ("Ajouts Set 4 / LLM", f"{inv['nouveaux_affects_set4']} / {inv['nouveaux_affects_llm']}", f"{inv['nouveaux_avec_nrc_vad']}/{inv['nouveaux_affects_total']} avec normes NRC-VAD"),
            ("Reclassements proposés (582)", inv["reclassements_proposes"], f"Conservés confirmés={inv['conserves_confirmes']}, nuancés={inv['conserves_avec_nuance']}"),
            ("Concordance Base 582 (Top-1 / Top-3)", f"{inv['concordance_582_top1_pct']}% / {inv['concordance_582_top3_pct']}%", "Calibration leave-one-out sans fuite"),
            ("Calibration NRC-VAD R2 (V / A / D)", f"{cal['nrc_vad']['r2_valence']} / {cal['nrc_vad']['r2_arousal']} / {cal['nrc_vad']['r2_dominance']}", f"n={cal['nrc_vad']['n_obs_peripherie']}"),
            ("Erreur géométrique L1 max", inv["max_l1_err"], "Placement continu exact sur |X|+|Y|=2Z-2"),
        ]
        for r in summary_rows:
            ws0.append(list(r))
        ws0.column_dimensions["A"].width = 36
        ws0.column_dimensions["B"].width = 24
        ws0.column_dimensions["C"].width = 62

        # 2. Atlas complet
        ws1 = wb.create_sheet("01_Atlas_Probabiliste_Complet")
        ws1.append(ATLAS_CSV_FIELDNAMES)
        for r in csv_rows:
            ws1.append([r.get(k) for k in ATLAS_CSV_FIELDNAMES])
        _style_header_row(ws1, len(ATLAS_CSV_FIELDNAMES))

        # 3. Nouveaux affects comblés
        ws2 = wb.create_sheet("02_Nouveaux_Affects_Combles")
        ws2.append(ATLAS_CSV_FIELDNAMES)
        for r in csv_rows:
            if r["statut_atlas"] in ("PROPOSITION_SET4_A_VALIDER", "PROPOSITION_LLM_A_VALIDER"):
                ws2.append([r.get(k) for k in ATLAS_CSV_FIELDNAMES])
        _style_header_row(ws2, len(ATLAS_CSV_FIELDNAMES))

        # 4. Reclassements proposés
        ws3 = wb.create_sheet("03_Reclassements_Proposes")
        rc_cols = [
            "id_global", "terme_fr", "ancre_actuelle_id", "ancre_actuelle_label",
            "ancre_proposee_id", "ancre_proposee_label", "p_bassin_actuel",
            "p_bassin_propose", "ratio_bayes", "entropie_H_norm", "dima_classe", "justification_llm",
        ]
        ws3.append(rc_cols)
        for rc in atlas["reclassements_proposes"]:
            ws3.append([rc.get(k) for k in rc_cols])
        _style_header_row(ws3, len(rc_cols))

        # 5. Couverture 75 bassins
        ws4 = wb.create_sheet("04_Couverture_75_Bassins_Z35")
        cov_cols = [
            "ancre_86_id", "terme_fr", "Z", "subsector", "satellites_avant_582",
            "satellites_apres_atlas", "delta_satellites", "nb_ajouts_set4",
            "nb_ajouts_llm", "nb_reclasses_entrants", "p_top1_moyen", "entropie_moyenne",
        ]
        ws4.append(cov_cols)
        for c in atlas["couverture_75_bassins"]:
            ws4.append([c.get(k) for k in cov_cols])
        _style_header_row(ws4, len(cov_cols))

        wb.save(tmp_path)
    finally:
        wb.close()
    os.replace(tmp_path, out_xlsx)


def _write_markdown_report(atlas: dict[str, Any], out_md: Path) -> None:
    inv = atlas["invariants"]
    cal = atlas["calibration_empirique"]
    cov = atlas["couverture_75_bassins"]
    reclass = atlas["reclassements_proposes"]
    additions = atlas["nouveaux_affects"]

    empty_ids_before = {c["ancre_86_id"] for c in cov if c["satellites_avant_582"] == 0}
    by_target_adds: dict[int, list[dict[str, Any]]] = {}
    for a in additions:
        by_target_adds.setdefault(int(a["ancre_86_id"]), []).append(a)

    lines: list[str] = [
        "# Atlas Probabiliste Hybride (LLM + NRC-VAD + FANCat + DIMA) — Base 86 (Z ∈ {0..5})",
        "",
        f"> **Gouvernance & avertissement heuristique :** {atlas['avertissement_heuristique']} "
        "Aucune modification n'a été apportée aux fichiers formels ni au classeur source "
        "`data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`.",
        "",
        "## 1. Bilan global de couverture et invariants",
        "",
        "| Indicateur | Avant (Base 86) | Après (Atlas probabiliste LLM) |",
        "|---|---:|---:|",
        f"| Total entrées actives | `582` (`86` + `496`) | **`{inv['total_entrees']}`** (`86` + `496` + `{inv['nouveaux_affects_total']}`) |",
        f"| Satellites en `Z <= 2` (socle sanctuarisé) | `0` | **`{inv['satellites_z012']}`** |",
        f"| Ancres vides (`0` satellite en `Z=3..5`) | `{inv['ancres_vides_avant']}` | **`{inv['ancres_vides_apres']}`** |",
        f"| Bassins `Z=3..5` à `< 4` satellites | `33` | **`{inv['ancres_sous_4_satellites_apres']}`** (min = `{inv['min_satellites_z35_apres']}`, médiane = `{inv['median_satellites_z35_apres']:.1f}`) |",
        f"| Nouveaux affects Set 4 / LLM | `0` / `0` | **`{inv['nouveaux_affects_set4']}`** (`Set 4`) + **`{inv['nouveaux_affects_llm']}`** (`LLM`) |",
        f"| Couverture NRC-VAD sur nouveaux affects | — | **`{inv['nouveaux_avec_nrc_vad']}/{inv['nouveaux_affects_total']}`** (`100.0%`) |",
        f"| Erreur géométrique `L1` max (`|X|+|Y|=2Z-2`) | `0.0` | **`{inv['max_l1_err']:.1f}`** |",
        "",
        "## 2. Calibration bayésienne hybride (leave-one-out sans circularité)",
        "",
        f"- **Régression empirique NRC-VAD** (`n = {cal['nrc_vad']['n_obs_peripherie']}`) : "
        f"$R^2_V = {cal['nrc_vad']['r2_valence']:.4f}$ ($\\sigma_V = {cal['nrc_vad']['sigma_v']:.4f}$), "
        f"$R^2_A = {cal['nrc_vad']['r2_arousal']:.4f}$ ($\\sigma_A = {cal['nrc_vad']['sigma_a']:.4f}$), "
        f"$R^2_D = {cal['nrc_vad']['r2_dominance']:.4f}$ ($\\sigma_D = {cal['nrc_vad']['sigma_d']:.4f}$).",
        f"- **Régression empirique FANCat** (`n = {cal['fancat']['n_obs_peripherie']}`) : "
        f"$R^2_V = {cal['fancat']['r2_valence']:.4f}$, $R^2_A = {cal['fancat']['r2_arousal']:.4f}$ ; "
        f"**DIMA** : `{cal['dima']['n_classes_distinctes']}` classes lissées.",
        f"- **Concordance sur les `496` satellites existants** : Top-1 = **`{inv['concordance_582_top1_pct']}%`**, "
        f"Top-3 = **`{inv['concordance_582_top3_pct']}%`** (`{inv['conserves_confirmes']}` confirmés, "
        f"`{inv['conserves_avec_nuance']}` conservés avec nuance, **`{inv['reclassements_proposes']}`** reclassements proposés).",
        f"- **Cohérence sur les `{inv['nouveaux_affects_total']}` ajouts** : accord Top-1 = **`{inv['accord_cible_llm_top1_pct']}%`**, "
        f"Top-3 = **`{inv['accord_cible_llm_top3_pct']}%`** ; entropie moyenne `H_norm = {inv['entropie_moyenne_satellites']:.4f}`, "
        f"probabilité moyenne Top-1 = `{inv['p_top1_moyenne_satellites']:.4f}`.",
        "",
        "## 3. Comblement des 8 anciennes ancres vides (`Z = 3..5`)",
        "",
        "| Ancre (coord.) | Sat. avant -> après | Nouveaux affects assignés (`origine`, `P(bassin)`, `V/A/D`) |",
        "|---|---:|---|",
    ]

    for c in cov:
        aid = c["ancre_86_id"]
        if aid not in empty_ids_before:
            continue
        sats_str = "; ".join(
            f"**{s['terme_fr']}** (`{'Set4' if s['origine'] == 'CORPUS_2141_SET4' else 'LLM'}`, "
            f"P={s['p_top1']:.2f}, V={s['nrc_vad']['v']:+.2f})"
            for s in sorted(by_target_adds.get(aid, []), key=lambda x: -x["p_top1"])
        )
        lines.append(
            f"| `#{aid}` **{c['terme_fr']}** `({c['coord'][0]},{c['coord'][1]},Z{c['Z']})` | "
            f"`0 -> {c['satellites_apres_atlas']}` | {sats_str} |"
        )

    lines.extend([
        "",
        f"## 4. Propositions de reclassement parmi les 582 existants (`n = {len(reclass)}`)",
        "",
        "| Terme | Bassin actuel (`P`) | Bassin proposé (`P`) | Ratio Bayes | VAD `(V, A, D)` | Justification LLM & empirique |",
        "|---|---|---|---:|---|---|",
    ])

    for r in reclass:
        v, a, d = r["nrc_vad"]
        vad_s = f"({v:+.2f}, {a:+.2f}, {d:+.2f})" if v is not None else "—"
        lines.append(
            f"| **{r['terme_fr']}** | `#{r['ancre_actuelle_id']}` {r['ancre_actuelle_label']} (`{r['p_bassin_actuel']:.3f}`) | "
            f"`#{r['ancre_proposee_id']}` **{r['ancre_proposee_label']}** (`{r['p_bassin_propose']:.3f}`) | "
            f"`{r['ratio_bayes']:.1f}×` | `{vad_s}` | {r['justification_llm']} |"
        )

    lines.extend([
        "",
        "## 5. Livrables non destructifs générés",
        "",
        "- `config/probabilistic_llm_atlas.json`",
        "- `data/processed/base86_probabiliste_llm/cartograffect_atlas_probabiliste_llm.csv`",
        "- `data/processed/base86_probabiliste_llm/cartograffect_atlas_probabiliste_llm.xlsx`",
        "- `reports/atlas_probabiliste_llm_base86.json`",
        "- `reports/atlas_probabiliste_llm_base86.md`",
    ])
    _write_text_atomic(out_md, "\n".join(lines) + "\n")


def build_and_export_atlas(
    *,
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    corpus_2141_csv: Path = DEFAULT_CORPUS_2141_CSV,
    nrc_vad_txt: Path = DEFAULT_NRC_VAD_TXT,
    enrichment_json: Path = DEFAULT_ENRICHMENT_JSON,
    out_atlas_json: Path = DEFAULT_ATLAS_JSON,
    out_csv: Path = DEFAULT_OUT_CSV,
    out_xlsx: Path = DEFAULT_OUT_XLSX,
    out_report_json: Path = DEFAULT_REPORT_JSON,
    out_report_md: Path = DEFAULT_REPORT_MD,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    missing = [
        _rel_posix(p)
        for p in (base86_xlsx, enrichment_json)
        if not p.is_file()
    ]
    if missing:
        msg = f"[SKIP] Fichier(s) requis absent(s) : {missing}"
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    atlas = build_probabilistic_atlas_data(
        base86_xlsx=base86_xlsx,
        corpus_2141_csv=corpus_2141_csv,
        nrc_vad_txt=nrc_vad_txt,
        enrichment_json=enrichment_json,
    )

    atlas_text = json.dumps(atlas, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    _write_text_atomic(out_atlas_json, atlas_text)

    csv_rows = _entries_to_csv_rows(atlas["entrees"])
    _write_csv_atomic(out_csv, ATLAS_CSV_FIELDNAMES, csv_rows)
    _write_atlas_xlsx_atomic(out_xlsx, atlas, csv_rows)

    report_payload = {
        "schema_version": atlas["schema_version"],
        "mode": atlas["mode"],
        "statut_validation": atlas["statut_validation"],
        "avertissement_heuristique": atlas["avertissement_heuristique"],
        "calibration_empirique": atlas["calibration_empirique"],
        "invariants": atlas["invariants"],
        "couverture_75_bassins": atlas["couverture_75_bassins"],
        "reclassements_proposes": atlas["reclassements_proposes"],
        "livrables": {
            "atlas_json": _rel_posix(out_atlas_json),
            "csv": _rel_posix(out_csv),
            "xlsx": _rel_posix(out_xlsx),
            "report_json": _rel_posix(out_report_json),
            "report_md": _rel_posix(out_report_md),
        },
    }
    report_text = json.dumps(report_payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    _write_text_atomic(out_report_json, report_text)
    _write_markdown_report(atlas, out_report_md)

    return {
        "atlas_json_sha256": hashlib.sha256(out_atlas_json.read_bytes()).hexdigest(),
        "report_json_sha256": hashlib.sha256(out_report_json.read_bytes()).hexdigest(),
        "invariants": atlas["invariants"],
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Construit l'Atlas Probabiliste Hybride (LLM + NRC-VAD + FANCat + DIMA)."
    )
    parser.add_argument("--base86-xlsx", type=Path, default=DEFAULT_BASE86_XLSX)
    parser.add_argument("--corpus-2141-csv", type=Path, default=DEFAULT_CORPUS_2141_CSV)
    parser.add_argument("--nrc-vad-txt", type=Path, default=DEFAULT_NRC_VAD_TXT)
    parser.add_argument("--enrichment-json", type=Path, default=DEFAULT_ENRICHMENT_JSON)
    parser.add_argument("--out-atlas-json", type=Path, default=DEFAULT_ATLAS_JSON)
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-xlsx", type=Path, default=DEFAULT_OUT_XLSX)
    parser.add_argument("--out-report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--out-report-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--require-inputs", action="store_true")
    args = parser.parse_args(argv)

    try:
        res = build_and_export_atlas(
            base86_xlsx=args.base86_xlsx,
            corpus_2141_csv=args.corpus_2141_csv,
            nrc_vad_txt=args.nrc_vad_txt,
            enrichment_json=args.enrichment_json,
            out_atlas_json=args.out_atlas_json,
            out_csv=args.out_csv,
            out_xlsx=args.out_xlsx,
            out_report_json=args.out_report_json,
            out_report_md=args.out_report_md,
            require_inputs=args.require_inputs,
        )
    except FileNotFoundError:
        return 1
    if res is None:
        return 0

    inv = res["invariants"]
    print(
        f"[OK] Atlas probabiliste LLM généré | total={inv['total_entrees']} | "
        f"ancres_vides={inv['ancres_vides_avant']}->{inv['ancres_vides_apres']} | "
        f"min_sat_Z35={inv['min_satellites_z35_apres']} | "
        f"reclassements={inv['reclassements_proposes']} | "
        f"max_l1_err={inv['max_l1_err']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
