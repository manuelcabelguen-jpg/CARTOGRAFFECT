#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe A4 — Export final assaini de la Base 86 Clinique (Z ∈ {0..5}) :
  1. Classeur Excel formaté à 8 onglets : `data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`
  2. Payloads JSON web déterministes :
       - `exports/cartograffect_bassins_86.json`
       - `exports/search_index_86.json`
  3. Bilan machine : `reports/bilan_micro_passe_a4.json`

Ne modifie jamais les fichiers formels (Lean 4 / Rocq / Agda / Dafny / SMT / TLA+),
les données brutes ni les livrables des Micro-passes A1–A3.
Cet outil est un support heuristique de granularité clinique et non un instrument diagnostique.

Politique FAIR4RS : en l'absence des fichiers sources A3 dans `--a3-dir`, affiche
`[SKIP]` propre (code 0, ou 1 si `--require-inputs`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[0]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_base86_clinique import (  # noqa: E402
    DEFAULT_INPUT_XLSX,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_REPORTS_DIR,
    _configure_stdio,
    _rel_posix,
    _write_text_atomic,
)
from scripts.decouple_antagonism_base86 import (  # noqa: E402
    ALLOWED_ALIGNEMENT_GEO_LEXICAL,
    BASE86_A3_FIELDNAMES,
    CORRESP_46_A3_FIELDNAMES,
    EXPECTED_46_SYMMETRY_COUNTS,
    FORBIDDEN_LEGACY_CONFLICT_STATUSES,
    PAIRES_LEXICALES_A3_FIELDNAMES,
    PONDERATION_VAD_SCHEMA,
    _fr_sort_key,
    antagonist_point,
    classify_symmetry_base86,
)
from scripts.repatriate_z67_base86 import (  # noqa: E402
    ALLOWED_MODULATEURS_CLINIQUES,
    CENTRAL_ANCHOR_IDS,
    DEFAULT_RULES_A2_JSON,
)

DEFAULT_EXCEL_OUTPUT = REPO_ROOT / "data" / "CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx"
DEFAULT_EXPORTS_DIR = REPO_ROOT / "exports"
DEFAULT_EXPORT_METADATA_JSON = REPO_ROOT / "config" / "base86_export_metadata.json"

REQUIRED_EXPORT_METADATA_KEYS: tuple[str, ...] = (
    "license_display",
    "avertissement_clinique",
    "excel_notice_banner",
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

REQUIRED_A3_CSVS = (
    "base86_grille_active_a3.csv",
    "lexicon_86_ancres_a3.csv",
    "03_46_Correspondances_Base86.csv",
    "paires_lexicales_symetriques_a3.csv",
    "modulateurs_dispositionnels.csv",
    "modulateurs_dispositionnels_paires_35.csv",
    "quarantine_non_affectif_a2_complet.csv",
    "archive_hors_clinique_z67.csv",
)

SHEET_NAMES: tuple[str, ...] = (
    "00_Synthese_Base86",
    "01_Bassins_Cliniques_Actifs",
    "02_46_Correspondances_Base86",
    "03_Paires_Lexicales_Base86",
    "04_Modulateurs_Set4_70",
    "05_Journal_Rapatriements_Z67",
    "06_Quarantaine_Non_Affectif",
    "07_Archive_Hors_Clinique_Z67",
)

JOURNAL_Z67_FIELDNAMES: list[str] = [
    "id_global",
    "terme_fr",
    "terme_fr_norm",
    "registre_origine_176",
    "Z_origine",
    "ancre_origine_176_id",
    "ancre_origine_176",
    "subsector_origine",
    "ancre_86_id",
    "ancre_86_label",
    "coord_86",
    "X_86",
    "Y_86",
    "Z_86",
    "subsector_cible",
    "modulateur_clinique",
    "override_subsector",
    "origine_regle",
    "justification_repatriation",
    "antagoniste_regulateur_86_label",
    "type_symetrie_base86",
    "antonyme_lexical_fr",
    "pair_id_lexical",
    "alignement_geo_lexical",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
]

QUARANTINE_EXPORT_FIELDNAMES: list[str] = [
    "id_global",
    "id_source_registre",
    "terme_fr",
    "terme_fr_norm",
    "categorie_grammaticale",
    "registre_lexicon",
    "ensemble_principal",
    "sous_categorie",
    "perimetre_quarantaine",
    "Z",
    "X_crown",
    "Y_crown",
    "type_geom",
    "subsector_17_v3",
    "ancre_176_id",
    "ancre_176_label",
    "motif_quarantaine",
    "categorie_quarantaine",
    "sous_motif_quarantaine",
    "source_regle_quarantaine",
    "justification_clinique",
    "sources",
    "dima_classe_principale",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "termes_en_sources",
]

ARCHIVE_EXPORT_FIELDNAMES: list[str] = [
    "id_global",
    "id_source_registre",
    "terme_fr",
    "terme_fr_norm",
    "categorie_grammaticale",
    "registre_lexicon",
    "ensemble_principal",
    "sous_categorie",
    "Z",
    "X_crown",
    "Y_crown",
    "type_geom",
    "subsector_17_v3",
    "ancre_176_id",
    "ancre_176_label",
    "categorie_archive",
    "origine_regle",
    "justification_archive",
    "sources",
    "dima_classe_principale",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "termes_en_sources",
]

STATUT_RANK: dict[str, int] = {
    "ANCRE_86": 0,
    "COMPLEMENT_Z05": 1,
    "RAPATRIE_Z67": 2,
}

INT_FIELDS = frozenset({
    "ancre_86_id",
    "X_86",
    "Y_86",
    "Z_86",
    "antagoniste_regulateur_86_id",
    "ancre_origine_176_id",
    "Z_origine",
    "ordre_correspondance",
    "ordre_origine_92",
    "ancre_A_id",
    "ancre_B_id",
    "nb_bassin_A",
    "nb_complement_z05_A",
    "nb_rapatrie_z67_A",
    "nb_nrc_vad_A",
    "nb_bassin_B",
    "nb_complement_z05_B",
    "nb_rapatrie_z67_B",
    "nb_nrc_vad_B",
    "ancre_86_a_id",
    "ancre_86_b_id",
    "Z",
    "X_crown",
    "Y_crown",
    "ancre_176_id",
})

FLOAT_FIELDS = frozenset({
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "nrc_valence_moy_pond_A",
    "nrc_arousal_moy_pond_A",
    "nrc_dominance_moy_pond_A",
    "nrc_valence_moy_pond_B",
    "nrc_arousal_moy_pond_B",
    "nrc_dominance_moy_pond_B",
    "nrc_valence_a",
    "nrc_valence_b",
    "delta_nrc_valence",
    "valence_a",
    "valence_b",
    "delta_valence",
})

BOOL_FIELDS = frozenset({"override_subsector"})


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in {"true", "1", "yes", "oui"}:
        return True
    if s in {"false", "0", "no", "non", ""}:
        return False
    raise ValueError(f"Valeur booléenne invalide : {val!r}")


def _clean_value(key: str, raw: Any) -> Any:
    if raw is None:
        return None
    if isinstance(raw, str):
        s = raw.strip()
        if s == "":
            return None
        if key in BOOL_FIELDS:
            return _parse_bool(s)
        if key in INT_FIELDS:
            return int(float(s))
        if key in FLOAT_FIELDS:
            return float(s)
        return s
    if key in BOOL_FIELDS:
        return _parse_bool(raw)
    if key in INT_FIELDS:
        return int(raw)
    if key in FLOAT_FIELDS:
        return float(raw)
    return raw


def _read_typed_csv(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=";")
        cols = list(reader.fieldnames or [])
        rows: list[dict[str, Any]] = []
        for raw_row in reader:
            rows.append({col: _clean_value(col, raw_row.get(col)) for col in cols})
        return cols, rows


def _pct(num: int, den: int) -> float:
    if den <= 0:
        return 0.0
    return round((100.0 * num) / den, 1)


def _has_nrc_vad(row: dict[str, Any]) -> bool:
    return (
        row.get("nrc_valence") is not None
        and row.get("nrc_arousal") is not None
        and row.get("nrc_dominance") is not None
    )


def _has_fancat(row: dict[str, Any]) -> bool:
    return (
        row.get("fancat_valence_mean") is not None
        and row.get("fancat_arousal_mean") is not None
    )


def _build_dashboard_metrics(
    active_rows: list[dict[str, Any]],
    ancres_rows: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    paires_lex_rows: list[dict[str, Any]],
    mod_rows: list[dict[str, Any]],
    mod_paires_rows: list[dict[str, Any]],
    journal_rows: list[dict[str, Any]],
    quarantine_rows: list[dict[str, Any]],
    archive_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    by_statut = Counter(str(r["statut_bassin"]) for r in active_rows)
    by_anchor_count = Counter(int(r["ancre_86_id"]) for r in active_rows)

    z_stats: list[dict[str, Any]] = []
    for z in range(6):
        z_rows = [r for r in active_rows if int(r["Z_86"]) == z]
        z_ancs = [a for a in ancres_rows if int(a["Z_86"]) == z]
        n_anc = len(z_ancs)
        n_comp = sum(1 for r in z_rows if r["statut_bassin"] == "COMPLEMENT_Z05")
        n_rap = sum(1 for r in z_rows if r["statut_bassin"] == "RAPATRIE_Z67")
        n_pop = sum(1 for a in z_ancs if by_anchor_count[int(a["ancre_86_id"])] > 1)
        if z <= 2 and n_pop == 0:
            n_empty = 0
            cov_pct: float | None = None
        else:
            n_empty = n_anc - n_pop
            cov_pct = _pct(n_pop, n_anc)
        z_stats.append({
            "strate_z": f"Z{z}",
            "ancres_86": n_anc,
            "complements_z05": n_comp,
            "rapatries_z67": n_rap,
            "total_actifs": len(z_rows),
            "part_actifs_pct": _pct(len(z_rows), len(active_rows)),
            "ancres_peuplees": n_pop,
            "ancres_vides": n_empty,
            "couverture_bassins_pct": cov_pct,
        })

    ancres_canoniques_pures_z012 = sum(
        1
        for a in ancres_rows
        if int(a["Z_86"]) <= 2 and by_anchor_count[int(a["ancre_86_id"])] == 1
    )
    ancres_prototypiques_pures_z2 = sum(
        1
        for a in ancres_rows
        if int(a["Z_86"]) == 2 and by_anchor_count[int(a["ancre_86_id"])] == 1
    )
    ancres_peuplables = len(ancres_rows) - ancres_canoniques_pures_z012
    total_pop = sum(x["ancres_peuplees"] for x in z_stats)
    total_empty = sum(x["ancres_vides"] for x in z_stats)

    psy_rows: list[dict[str, Any]] = []
    for label, subset in (
        ("ANCRE_86", [r for r in active_rows if r["statut_bassin"] == "ANCRE_86"]),
        ("COMPLEMENT_Z05", [r for r in active_rows if r["statut_bassin"] == "COMPLEMENT_Z05"]),
        ("RAPATRIE_Z67", [r for r in active_rows if r["statut_bassin"] == "RAPATRIE_Z67"]),
        ("TOTAL_ACTIFS", active_rows),
    ):
        n_tot = len(subset)
        n_nrc = sum(1 for r in subset if _has_nrc_vad(r))
        n_fan = sum(1 for r in subset if _has_fancat(r))
        n_uni = sum(1 for r in subset if _has_nrc_vad(r) or _has_fancat(r))
        n_both = sum(1 for r in subset if _has_nrc_vad(r) and _has_fancat(r))
        psy_rows.append({
            "categorie": label,
            "effectif": n_tot,
            "nrc_vad_complet": n_nrc,
            "nrc_vad_pct": _pct(n_nrc, n_tot),
            "fancat_complet": n_fan,
            "fancat_pct": _pct(n_fan, n_tot),
            "union_normes": n_uni,
            "union_normes_pct": _pct(n_uni, n_tot),
            "double_couverture": n_both,
        })

    vad_coh = Counter(str(r["coherence_valence_ancre"]) for r in active_rows)
    periph_anc_eval = [
        a for a in ancres_rows if a["coherence_valence_ancre"] in {"COHERENT", "DISCORDANT"}
    ]
    periph_anc_ok = [
        a for a in periph_anc_eval if a["coherence_valence_ancre"] == "COHERENT"
    ]

    return {
        "total_noyau_source": len(active_rows) + len(quarantine_rows) + len(archive_rows),
        "actifs_total": len(active_rows),
        "ancres_86": by_statut["ANCRE_86"],
        "complements_z05": by_statut["COMPLEMENT_Z05"],
        "rapatries_z67": by_statut["RAPATRIE_Z67"],
        "rapatries_override": sum(1 for r in journal_rows if r["override_subsector"]),
        "quarantaine_total": len(quarantine_rows),
        "quarantaine_z05_set4": sum(
            1 for r in quarantine_rows if r["motif_quarantaine"] == "non_affectif_set4_sur_grille"
        ),
        "quarantaine_z05_bruit": sum(
            1
            for r in quarantine_rows
            if int(r["Z"]) <= 5 and r["motif_quarantaine"] != "non_affectif_set4_sur_grille"
        ),
        "quarantaine_z67": sum(1 for r in quarantine_rows if int(r["Z"]) > 5),
        "archive_z67_total": len(archive_rows),
        "archive_z6": sum(1 for r in archive_rows if int(r["Z"]) == 6),
        "archive_z7": sum(1 for r in archive_rows if int(r["Z"]) == 7),
        "modulateurs_set4_entrees": len(mod_rows),
        "modulateurs_set4_paires": len(mod_paires_rows),
        "ancres_peuplees": total_pop,
        "ancres_vides": total_empty,
        "ancres_canoniques_pures_z012": ancres_canoniques_pures_z012,
        "ancres_prototypiques_pures_z2": ancres_prototypiques_pures_z2,
        "ancres_peuplables": ancres_peuplables,
        "couverture_bassins_pct": _pct(total_pop, ancres_peuplables),
        "z_stats": z_stats,
        "psy_rows": psy_rows,
        "corresp_46_sym": dict(Counter(str(r["type_symetrie_base86"]) for r in corresp_rows)),
        "paires_lex_137_align": dict(Counter(str(r["alignement_geo_lexical"]) for r in paires_lex_rows)),
        "liens_lex_unidir": sum(
            1
            for r in active_rows
            if r.get("antonyme_lexical_fr") is not None and r.get("pair_id_lexical") is None
        ),
        "sans_antonyme_lex": sum(
            1 for r in active_rows if r.get("antonyme_lexical_fr") is None
        ),
        "vad_coherence": dict(vad_coh),
        "periph_anc_eval": len(periph_anc_eval),
        "periph_anc_ok": len(periph_anc_ok),
        "modulateurs_cliniques": dict(
            sorted(Counter(str(r["modulateur_clinique"]) for r in journal_rows).items())
        ),
        "quarantaine_par_motif": dict(
            sorted(Counter(str(r["motif_quarantaine"]) for r in quarantine_rows).items())
        ),
    }


def _style_header_row(ws: Any, row_idx: int, col_count: int, fill_hex: str = "0F172A") -> None:
    fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
    font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    ws.row_dimensions[row_idx].height = 24
    for col_idx in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.fill = fill
        cell.font = font
        cell.alignment = align
        cell.border = border


def _autosize_columns(
    ws: Any,
    col_names: list[str],
    rows: list[dict[str, Any]],
    min_width: int = 10,
    max_width: int = 44,
    wide_cols: set[str] | None = None,
) -> None:
    wide_cols = wide_cols or set()
    sample_rows = rows[:200]
    for col_idx, name in enumerate(col_names, start=1):
        best = len(name) + 3
        for r in sample_rows:
            val = r.get(name)
            if val is None:
                continue
            s = str(val)
            if "\n" in s:
                s = max(s.splitlines(), key=len)
            best = max(best, len(s) + 2)
        cap = 60 if name in wide_cols else max_width
        ws.column_dimensions[get_column_letter(col_idx)].width = max(min_width, min(best, cap))


def _write_table_sheet(
    wb: openpyxl.Workbook,
    title: str,
    tab_color: str,
    fieldnames: list[str],
    rows: list[dict[str, Any]],
    row_style_fn: Any = None,
    wrap_cols: set[str] | None = None,
) -> None:
    ws = wb.create_sheet(title=title)
    ws.sheet_properties.tabColor = tab_color
    ws.views.sheetView[0].showGridLines = True

    ws.append(fieldnames)
    _style_header_row(ws, 1, len(fieldnames))

    thin = Side(border_style="thin", color="E2E8F0")
    cell_border = Border(left=thin, right=thin, top=thin, bottom=thin)
    base_font = Font(name="Calibri", size=10, color="0F172A")
    wrap_cols = wrap_cols or set()

    for r_idx, row in enumerate(rows, start=2):
        values = [row.get(col) for col in fieldnames]
        ws.append(values)
        custom_fill = None
        custom_font = None
        if row_style_fn is not None:
            custom_fill, custom_font = row_style_fn(r_idx, row)

        for c_idx, col_name in enumerate(fieldnames, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.border = cell_border
            cell.font = custom_font if custom_font is not None else base_font
            if custom_fill is not None:
                cell.fill = custom_fill
            cell.alignment = Alignment(
                vertical="top" if col_name in wrap_cols else "center",
                wrap_text=(col_name in wrap_cols),
            )
            val = row.get(col_name)
            if isinstance(val, float):
                cell.number_format = "0.0000" if abs(val) < 10 else "0.00"

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(fieldnames))}{max(1, len(rows) + 1)}"
    _autosize_columns(ws, fieldnames, rows, wide_cols=wrap_cols)


def _write_synthese_sheet(
    wb: openpyxl.Workbook,
    metrics: dict[str, Any],
    export_meta: dict[str, Any] | None = None,
) -> None:
    meta = export_meta if export_meta is not None else _load_export_metadata()
    ws = wb.create_sheet(title="00_Synthese_Base86")
    ws.sheet_properties.tabColor = "0F172A"
    ws.views.sheetView[0].showGridLines = True

    title_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    notice_fill = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
    notice_font = Font(name="Calibri", size=10, italic=True, color="1E3A8A")
    sec_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    sec_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    tbl_hdr_fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
    tbl_hdr_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    total_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    total_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    data_font = Font(name="Calibri", size=10, color="0F172A")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    max_col = 9
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value="CARTOGRAFFECT — BASE 86 CLINIQUE (Z ∈ {0..5}) — TABLEAU DE BORD")
    c1.fill = title_fill
    c1.font = title_font
    c1.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c2 = ws.cell(
        row=2,
        column=1,
        value=str(meta["excel_notice_banner"]),
    )
    c2.fill = notice_fill
    c2.font = notice_font
    c2.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 24

    row_cursor = 4

    def _add_section_banner(text: str) -> None:
        nonlocal row_cursor
        ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=max_col)
        cell = ws.cell(row=row_cursor, column=1, value=text)
        cell.fill = sec_fill
        cell.font = sec_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[row_cursor].height = 22
        row_cursor += 1

    def _add_table(headers: list[str], data_rows: list[list[Any]], total_row_indices: set[int] | None = None) -> None:
        nonlocal row_cursor
        total_row_indices = total_row_indices or set()
        for ci, h in enumerate(headers, start=1):
            c = ws.cell(row=row_cursor, column=ci, value=h)
            c.fill = tbl_hdr_fill
            c.font = tbl_hdr_font
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
        ws.row_dimensions[row_cursor].height = 22
        row_cursor += 1

        for idx, vals in enumerate(data_rows):
            is_tot = idx in total_row_indices
            for ci, val in enumerate(vals, start=1):
                c = ws.cell(row=row_cursor, column=ci, value=val)
                c.font = total_font if is_tot else data_font
                if is_tot:
                    c.fill = total_fill
                c.border = border
                c.alignment = Alignment(
                    horizontal="right" if isinstance(val, (int, float)) else "left",
                    vertical="center",
                    wrap_text=True,
                )
                if isinstance(val, float):
                    c.number_format = "0.0"
            ws.row_dimensions[row_cursor].height = 20
            row_cursor += 1
        row_cursor += 1

    # Bloc 1 : Conservation
    _add_section_banner("1. BILAN DE CONSERVATION DU NOYAU SOURCE (677 ENTRÉES) & MODULATEURS HORS GRILLE")
    tot_src = metrics["total_noyau_source"]
    b1_rows = [
        ["Noyau source (02_Noyau_Grille_176_677)", tot_src, 100.0, "Ensemble de départ Z ∈ {0..7} (176 ancres + 501 compléments)"],
        ["Bassins cliniques actifs (Z ∈ {0..5})", metrics["actifs_total"], _pct(metrics["actifs_total"], tot_src), "Onglet 01_Bassins_Cliniques_Actifs (100 % assaini)"],
        ["  dont Ancres LEXICON_86", metrics["ancres_86"], _pct(metrics["ancres_86"], tot_src), "6 opérateurs centraux (0,0,Z) + 80 ancres périphériques"],
        ["  dont Compléments natifs Z0–Z5", metrics["complements_z05"], _pct(metrics["complements_z05"], tot_src), "Compléments conservés après purge A1 (376, dont 10 réinjectés Z0–Z1 et 68 réinjectés Z2 -> Z3–Z5)"],
        ["  dont Rapatriements cliniques Z6–Z7", metrics["rapatries_z67"], _pct(metrics["rapatries_z67"], tot_src), f"Projetés vers Z ∈ {{3..5}} (dont {metrics['rapatries_override']} overrides subsector)"],
        ["Quarantaine non affective & bruit lexical", metrics["quarantaine_total"], _pct(metrics["quarantaine_total"], tot_src), f"{metrics['quarantaine_z05_set4']} Set4 Z<=5 + {metrics['quarantaine_z05_bruit']} bruit Z<=5 + {metrics['quarantaine_z67']} non-affectif/méta Z6–Z7"],
        ["Archive hors champ clinique (Z = 6–7)", metrics["archive_z67_total"], _pct(metrics["archive_z67_total"], tot_src), f"Termes ontologiques/mystiques/contemplatifs ({metrics['archive_z6']} Z6 + {metrics['archive_z7']} Z7)"],
        ["TOTAL RÉCONCILIÉ (Actifs + Quarantaine + Archive)", tot_src, 100.0, "Delta = 0 ; 677 id_global uniques ; 677 terme_fr_norm uniques"],
        ["Modulateurs dispositionnels hors grille (Set 4)", metrics["modulateurs_set4_entrees"], None, f"{metrics['modulateurs_set4_paires']} paires réciproques découplées des coordonnées (X, Y, Z)"],
    ]
    _add_table(["Ensemble / Strate", "Effectif", "Part_Noyau_Pct", "Détail / Traçabilité"], b1_rows, total_row_indices={7})

    # Bloc 2 : Strates Z & couverture bassins
    _add_section_banner("2. EFFECTIFS PAR STRATE Z (Z = 0..5) & TAUX DE COUVERTURE DES 86 BASSINS")
    canonical_z_labels = {
        "Z0": "Ancre canonique (veille)",
        "Z1": "Ancre canonique (surprise)",
        "Z2": "Prototypes purs",
    }
    b2_rows = [
        [
            r["strate_z"],
            r["ancres_86"],
            r["complements_z05"],
            r["rapatries_z67"],
            r["total_actifs"],
            r["part_actifs_pct"],
            r["ancres_peuplees"],
            r["ancres_vides"],
            r["couverture_bassins_pct"] if r["couverture_bassins_pct"] is not None else canonical_z_labels.get(r["strate_z"], "Canonique pur"),
        ]
        for r in metrics["z_stats"]
    ]
    b2_rows.append([
        f"TOTAL Z0–Z5 ({metrics['ancres_peuplables']} éligibles Z3–Z5 + {metrics['ancres_canoniques_pures_z012']} ancres canoniques Z0–Z2)",
        metrics["ancres_86"],
        metrics["complements_z05"],
        metrics["rapatries_z67"],
        metrics["actifs_total"],
        100.0,
        metrics["ancres_peuplees"],
        metrics["ancres_vides"],
        metrics["couverture_bassins_pct"],
    ])
    b2_rows.append([
        "  dont Socle canonique pur Z0–Z2 (0 satellite)",
        metrics["ancres_canoniques_pures_z012"],
        0,
        0,
        metrics["ancres_canoniques_pures_z012"],
        _pct(metrics["ancres_canoniques_pures_z012"], metrics["actifs_total"]),
        0,
        0,
        "Socle canonique pur Z0–Z2",
    ])
    b2_rows.append([
        "Référence historique (Brut -> A1 -> A4)",
        86,
        None,
        None,
        None,
        None,
        68,
        18,
        79.1,
    ])
    _add_table(
        [
            "Strate_Z",
            "Ancres_86",
            "Complements_Z05",
            "Rapatries_Z67",
            "Total_Actifs",
            "Part_Actifs_Pct",
            "Ancres_Peuplees",
            "Ancres_Vides",
            "Taux_Couverture_Bassins_Pct",
        ],
        b2_rows,
        total_row_indices={6},
    )

    # Bloc 3 : Couverture NRC-VAD & FANCat
    _add_section_banner("3. COUVERTURE PSYCHOMÉTRIQUE NRC-VAD / FANCat & CONTRÔLE DE VALENCE HÉDONIQUE")
    b3_rows = [
        [
            r["categorie"],
            r["effectif"],
            r["nrc_vad_complet"],
            r["nrc_vad_pct"],
            r["fancat_complet"],
            r["fancat_pct"],
            r["union_normes"],
            r["union_normes_pct"],
            r["double_couverture"],
        ]
        for r in metrics["psy_rows"]
    ]
    _add_table(
        [
            "Sous_Ensemble",
            "Effectif",
            "NRC_VAD_Complet",
            "NRC_VAD_Pct",
            "FANCat_Complet",
            "FANCat_Pct",
            "Au_Moins_Une_Norme",
            "Union_Pct",
            "Double_Couverture",
        ],
        b3_rows,
        total_row_indices={3},
    )
    vad_c = metrics["vad_coherence"]
    b3b_rows = [
        ["Ancres périphériques évaluables (|V| >= 0.15) cohérentes", metrics["periph_anc_ok"], metrics["periph_anc_eval"], _pct(metrics["periph_anc_ok"], metrics["periph_anc_eval"])],
        ["Termes actifs COHERENT (|V| >= 0.15)", vad_c.get("COHERENT", 0), metrics["actifs_total"], _pct(vad_c.get("COHERENT", 0), metrics["actifs_total"])],
        ["Termes actifs DISCORDANT (audit VAD)", vad_c.get("DISCORDANT", 0), metrics["actifs_total"], _pct(vad_c.get("DISCORDANT", 0), metrics["actifs_total"])],
        ["Termes actifs NEUTRE_ABS_LT_015 / CENTRE / SANS_NRC", vad_c.get("NEUTRE_ABS_LT_015", 0) + vad_c.get("ANCRE_CENTRALE_AUTO_DUALE", 0) + vad_c.get("SANS_NRC_VALENCE", 0), metrics["actifs_total"], _pct(vad_c.get("NEUTRE_ABS_LT_015", 0) + vad_c.get("ANCRE_CENTRALE_AUTO_DUALE", 0) + vad_c.get("SANS_NRC_VALENCE", 0), metrics["actifs_total"])],
    ]
    _add_table(["Contrôle hédonique & Valence NRC (|V| >= 0.15)", "Effectif", "Référence", "Taux_Pct"], b3b_rows)

    # Bloc 4 : Symétrie régulatrice & Repère lexical
    _add_section_banner("4. SYMÉTRIE RÉGULATRICE (46 CORRESPONDANCES) & PAIRES LEXICALES RÉCIPROQUES (137 PAIRES)")
    sym_c = metrics["corresp_46_sym"]
    lex_c = metrics["paires_lex_137_align"]
    b4_rows = [
        ["Correspondances — AUTO_DUAL_CENTRE", sym_c.get("AUTO_DUAL_CENTRE", 0), "Involutivité stricte f(f(p))=p : 100.0 %"],
        ["Correspondances — AXIAL_INVERSION_CENTRALE", sym_c.get("AXIAL_INVERSION_CENTRALE", 0), "Inversion axiale (-X, -Y, Z)"],
        ["Correspondances — DIAGONAL_INVERSION_CENTRALE", sym_c.get("DIAGONAL_INVERSION_CENTRALE", 0), "Inversion diagonale (-X, -Y, Z)"],
        ["Correspondances — CONTROLATERAL_DIRECT_Td", sym_c.get("CONTROLATERAL_DIRECT_Td", 0), "Symétrie controlatérale directe (Y, X, Z)"],
        ["Correspondances — CONTROLATERAL_INVERSE_Ti", sym_c.get("CONTROLATERAL_INVERSE_Ti", 0), "Symétrie controlatérale inverse (-Y, -X, Z)"],
        ["TOTAL CORRESPONDANCES BASE 86", sum(sym_c.values()), "46 correspondances couvrant les 86 bassins (582 termes)"],
        ["Paires lexicales — EXACT_LEXICON_86", lex_c.get("EXACT_LEXICON_86", 0), f"Paires entre ancres Base 86 conjuguées ({2 * lex_c.get('EXACT_LEXICON_86', 0)} lignes)"],
        ["Paires lexicales — ALIGNEMENT_ISOMORPHE", lex_c.get("ALIGNEMENT_ISOMORPHE", 0), f"Compléments alignés sur pôles régulateurs conjugués ({2 * lex_c.get('ALIGNEMENT_ISOMORPHE', 0)} lignes)"],
        ["Paires lexicales — DIVERGENCE_SEMANTIQUE_DOCUMENTEE", lex_c.get("DIVERGENCE_SEMANTIQUE_DOCUMENTEE", 0), f"Antonymie lexicale divergeant de la symétrie régulatrice ({2 * lex_c.get('DIVERGENCE_SEMANTIQUE_DOCUMENTEE', 0)} lignes)"],
        ["TOTAL PAIRES LEXICALES SYMÉTRIQUES", sum(lex_c.values()), f"{2 * sum(lex_c.values())} lignes appariées (+ {metrics['liens_lex_unidir']} unidirectionnels, {metrics['sans_antonyme_lex']} sans antonyme)"],
    ]
    _add_table(["Catégorie structurelle", "Nombre", "Observation"], b4_rows, total_row_indices={5, 9})

    # Bloc 5 : Rapatriements & Quarantaine
    _add_section_banner("5. BILAN DES RAPATRIEMENTS Z6–Z7 (120) & DES PURGES / QUARANTAINES (44)")
    b5_rows: list[list[Any]] = []
    for mod_name, cnt in metrics["modulateurs_cliniques"].items():
        b5_rows.append([f"Rapatriement Z6–Z7 — {mod_name}", cnt, _pct(cnt, metrics["rapatries_z67"]), "Modulateur clinique sur 120 rapatriés"])
    for motif, cnt in metrics["quarantaine_par_motif"].items():
        b5_rows.append([f"Quarantaine — {motif}", cnt, _pct(cnt, metrics["quarantaine_total"]), "Exclu des tables actives (traçabilité onglet 06)"])
    _add_table(["Catégorie rapatriement / quarantaine", "Effectif", "Part_Sous_Ensemble_Pct", "Périmètre"], b5_rows)

    widths = [44, 14, 16, 16, 14, 14, 16, 14, 24]
    for ci, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A3"


def _build_excel_workbook(
    excel_path: Path,
    active_rows: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    paires_lex_rows: list[dict[str, Any]],
    mod_rows: list[dict[str, Any]],
    journal_rows: list[dict[str, Any]],
    quarantine_rows: list[dict[str, Any]],
    archive_rows: list[dict[str, Any]],
    metrics: dict[str, Any],
    export_meta: dict[str, Any] | None = None,
) -> None:
    wb = openpyxl.Workbook()
    # Supprime l'onglet par défaut avant de créer les 8 onglets nommés
    default_ws = wb.active
    wb.remove(default_ws)

    wb.properties.title = "CARTOGRAFFECT — Base 86 Clinique (Z0-Z5)"
    wb.properties.creator = "CARTOGRAFFECT Base 86 Pipeline (A4)"

    _write_synthese_sheet(wb, metrics, export_meta=export_meta)

    fill_anchor = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
    font_anchor = Font(name="Calibri", size=10, bold=True, color="1E3A8A")
    fill_rap = PatternFill(start_color="FFFBEB", end_color="FFFBEB", fill_type="solid")
    font_rap = Font(name="Calibri", size=10, color="92400E")

    def _style_active(_r_idx: int, row: dict[str, Any]) -> tuple[Any, Any]:
        sb = row["statut_bassin"]
        if sb == "ANCRE_86":
            return fill_anchor, font_anchor
        if sb == "RAPATRIE_Z67":
            return fill_rap, font_rap
        return None, None

    _write_table_sheet(
        wb,
        "01_Bassins_Cliniques_Actifs",
        "1D4ED8",
        BASE86_A3_FIELDNAMES,
        active_rows,
        row_style_fn=_style_active,
        wrap_cols={"justification_repatriation", "termes_en_sources"},
    )

    _write_table_sheet(
        wb,
        "02_46_Correspondances_Base86",
        "0F766E",
        CORRESP_46_A3_FIELDNAMES,
        corresp_rows,
        wrap_cols={"termes_bassin_A", "termes_bassin_B"},
    )

    fill_exact = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
    fill_isom = PatternFill(start_color="F0F9FF", end_color="F0F9FF", fill_type="solid")
    fill_div = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")

    def _style_pair(_r_idx: int, row: dict[str, Any]) -> tuple[Any, Any]:
        al = row["alignement_geo_lexical"]
        if al == "EXACT_LEXICON_86":
            return fill_exact, None
        if al == "ALIGNEMENT_ISOMORPHE":
            return fill_isom, None
        if al == "DIVERGENCE_SEMANTIQUE_DOCUMENTEE":
            return fill_div, None
        return None, None

    _write_table_sheet(
        wb,
        "03_Paires_Lexicales_Base86",
        "0369A1",
        PAIRES_LEXICALES_A3_FIELDNAMES,
        paires_lex_rows,
        row_style_fn=_style_pair,
    )

    fill_pair_alt = PatternFill(start_color="F5F3FF", end_color="F5F3FF", fill_type="solid")

    def _style_mod(r_idx: int, _row: dict[str, Any]) -> tuple[Any, Any]:
        pair_group = ((r_idx - 2) // 2) % 2
        if pair_group == 1:
            return fill_pair_alt, None
        return None, None

    mod_cols = list(mod_rows[0].keys()) if mod_rows else []
    _write_table_sheet(
        wb,
        "04_Modulateurs_Set4_70",
        "6D28D9",
        mod_cols,
        mod_rows,
        row_style_fn=_style_mod,
        wrap_cols={"termes_en_sources"},
    )

    fill_override = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    font_override = Font(name="Calibri", size=10, bold=True, color="92400E")

    def _style_journal(_r_idx: int, row: dict[str, Any]) -> tuple[Any, Any]:
        if row.get("override_subsector"):
            return fill_override, font_override
        return None, None

    _write_table_sheet(
        wb,
        "05_Journal_Rapatriements_Z67",
        "D97706",
        JOURNAL_Z67_FIELDNAMES,
        journal_rows,
        row_style_fn=_style_journal,
        wrap_cols={"justification_repatriation"},
    )

    fill_quar_z67 = PatternFill(start_color="FEF2F2", end_color="FEF2F2", fill_type="solid")

    def _style_quar(_r_idx: int, row: dict[str, Any]) -> tuple[Any, Any]:
        if row.get("perimetre_quarantaine") == "Z6_Z7":
            return fill_quar_z67, None
        return None, None

    _write_table_sheet(
        wb,
        "06_Quarantaine_Non_Affectif",
        "DC2626",
        QUARANTINE_EXPORT_FIELDNAMES,
        quarantine_rows,
        row_style_fn=_style_quar,
        wrap_cols={"justification_clinique", "termes_en_sources"},
    )

    _write_table_sheet(
        wb,
        "07_Archive_Hors_Clinique_Z67",
        "475569",
        ARCHIVE_EXPORT_FIELDNAMES,
        archive_rows,
        wrap_cols={"justification_archive", "termes_en_sources"},
    )

    excel_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = excel_path.with_suffix(".xlsx.tmp")
    if tmp_path.exists():
        tmp_path.unlink()
    try:
        wb.save(tmp_path)
    finally:
        wb.close()
    os.replace(tmp_path, excel_path)


def _build_web_payloads(
    active_rows: list[dict[str, Any]],
    ancres_rows: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, int]]:
    by_anchor_members: dict[int, list[dict[str, Any]]] = {}
    for row in active_rows:
        aid = int(row["ancre_86_id"])
        by_anchor_members.setdefault(aid, []).append(row)

    bassins_payload: dict[str, Any] = {}
    ancres_sorted = sorted(ancres_rows, key=lambda r: int(r["ancre_86_id"]))

    for anc in ancres_sorted:
        aid = int(anc["ancre_86_id"])
        members = sorted(
            by_anchor_members.get(aid, []),
            key=lambda r: (
                STATUT_RANK[str(r["statut_bassin"])],
                _fr_sort_key(str(r["terme_fr"])),
            ),
        )
        bassin_list = [
            {
                "terme_fr": str(m["terme_fr"]),
                "terme_fr_norm": str(m["terme_fr_norm"]),
                "statut_bassin": str(m["statut_bassin"]),
                "modulateur_clinique": m.get("modulateur_clinique"),
                "antonyme_lexical_fr": m.get("antonyme_lexical_fr"),
                "alignement_geo_lexical": str(m["alignement_geo_lexical"]),
                "nrc_vad": {
                    "v": m.get("nrc_valence"),
                    "a": m.get("nrc_arousal"),
                    "d": m.get("nrc_dominance"),
                },
            }
            for m in members
        ]

        bassins_payload[str(aid)] = {
            "ancre_86_id": aid,
            "coord": {
                "x": int(anc["X_86"]),
                "y": int(anc["Y_86"]),
                "z": int(anc["Z_86"]),
            },
            "label_fr": str(anc["terme_fr"]),
            "type_geom": str(anc["type_geom"]),
            "subsector_17_v3": str(anc["subsector_17_v3"]),
            "antagoniste_regulateur": {
                "id": int(anc["antagoniste_regulateur_86_id"]),
                "label_fr": str(anc["antagoniste_regulateur_86_label"]),
                "type_symetrie": str(anc["type_symetrie_base86"]),
            },
            "bassin_clinique": bassin_list,
        }

    search_index: dict[str, int] = {}
    for row in sorted(active_rows, key=lambda r: _fr_sort_key(str(r["terme_fr_norm"]))):
        t_norm = str(row["terme_fr_norm"])
        search_index[t_norm] = int(row["ancre_86_id"])

    return bassins_payload, search_index


def _check_raw_677_parity(
    raw_xlsx: Path,
    all_ids: set[str],
    all_norms: set[str],
) -> bool:
    if not raw_xlsx.is_file():
        return False
    wb = openpyxl.load_workbook(raw_xlsx, read_only=True, data_only=True)
    try:
        ws = wb["02_Noyau_Grille_176_677"]
        it = ws.iter_rows(values_only=True)
        hdr = [str(c) for c in next(it)]
        idx_id = hdr.index("id_global")
        idx_norm = hdr.index("terme_fr_norm")
        raw_ids: set[str] = set()
        raw_norms: set[str] = set()
        for row in it:
            if all(v is None for v in row):
                continue
            raw_ids.add(str(row[idx_id]).strip())
            raw_norms.add(str(row[idx_norm]).strip().lower())
    finally:
        wb.close()

    if raw_ids != all_ids:
        raise AssertionError("Divergence id_global entre livrables A4 et 02_Noyau_Grille_176_677")
    if raw_norms != all_norms:
        raise AssertionError("Divergence terme_fr_norm entre livrables A4 et 02_Noyau_Grille_176_677")
    return True


def _validate_invariants(
    active_rows: list[dict[str, Any]],
    ancres_rows: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    paires_lex_rows: list[dict[str, Any]],
    mod_rows: list[dict[str, Any]],
    mod_paires_rows: list[dict[str, Any]],
    journal_rows: list[dict[str, Any]],
    quarantine_rows: list[dict[str, Any]],
    archive_rows: list[dict[str, Any]],
    bassins_payload: dict[str, Any],
    search_index: dict[str, int],
    raw_xlsx: Path | None,
) -> dict[str, bool]:
    # 1. Exact 86 anchors
    anc_by_id = {int(a["ancre_86_id"]): a for a in ancres_rows}
    anc_coords = {(int(a["X_86"]), int(a["Y_86"]), int(a["Z_86"])) for a in ancres_rows}
    geom_ok = True
    for a in ancres_rows:
        x, y, z = int(a["X_86"]), int(a["Y_86"]), int(a["Z_86"])
        if not (0 <= z <= 5):
            geom_ok = False
        elif z <= 1 or a["type_geom"] == "Centre":
            if not (x == 0 and y == 0):
                geom_ok = False
        elif abs(x) + abs(y) != 2 * z - 2:
            geom_ok = False

    exact_86_ok = (
        len(ancres_rows) == 86
        and set(anc_by_id.keys()) == set(range(1, 87))
        and len(anc_coords) == 86
        and all(a["registre_lexicon"] == "LEXICON_86" for a in ancres_rows)
        and geom_ok
    )

    # 2. Zero Z6-Z7 leakage
    zero_z67_ok = (
        all(0 <= int(r["Z_86"]) <= 5 for r in active_rows)
        and all(0 <= int(c["Z_86"]) <= 5 for c in corresp_rows)
        and all(0 <= int(node["coord"]["z"]) <= 5 for node in bassins_payload.values())
        and all(1 <= int(v) <= 86 for v in search_index.values())
    )

    # 2bis. Couronne prototypique pure Z=2 et socle canonique Z <= 2 (strictement 11 ancres, 0 satellite)
    z2_pure_ok = (
        sum(1 for r in active_rows if int(r["Z_86"]) == 2) == 9
        and all(
            r["statut_bassin"] == "ANCRE_86"
            for r in active_rows
            if int(r["Z_86"]) == 2
        )
        and all(
            len(node["bassin_clinique"]) == 1
            for node in bassins_payload.values()
            if int(node["coord"]["z"]) == 2
        )
    )
    z012_pure_ok = (
        sum(1 for r in active_rows if int(r["Z_86"]) == 0) == 1
        and sum(1 for r in active_rows if int(r["Z_86"]) == 1) == 1
        and sum(1 for r in active_rows if int(r["Z_86"]) == 2) == 9
        and all(
            r["statut_bassin"] == "ANCRE_86"
            for r in active_rows
            if int(r["Z_86"]) <= 2
        )
        and all(
            len(node["bassin_clinique"]) == 1
            for node in bassins_payload.values()
            if int(node["coord"]["z"]) <= 2
        )
    )
    zero_inhib_y_pos_ok = all(
        int(r["Y_86"]) <= 0
        for r in active_rows
        if r.get("modulateur_clinique") == "inhibition_motrice"
    )

    # 3. Zero non-affective leakage
    active_ids = {str(r["id_global"]) for r in active_rows}
    quar_ids = {str(r["id_global"]) for r in quarantine_rows}
    arch_ids = {str(r["id_global"]) for r in archive_rows}
    mod_ids = {str(r["id_global"]) for r in mod_rows}
    zero_non_aff_ok = (
        all(r["ensemble_principal"] != "4_RESTANT_NON_CLASSE" for r in active_rows)
        and len(active_ids & quar_ids) == 0
        and len(active_ids & arch_ids) == 0
        and len(active_ids & mod_ids) == 0
        and not (
            {"Z", "X_crown", "Y_crown", "ancre_176_id", "sur_grille_176"}
            & (set(mod_rows[0].keys()) if mod_rows else set())
        )
    )

    # 4. Involution on 46 correspondences & 86 anchors
    invol_ok = len(corresp_rows) == 46 and dict(
        Counter(str(c["type_symetrie_base86"]) for c in corresp_rows)
    ) == EXPECTED_46_SYMMETRY_COUNTS
    for c in corresp_rows:
        aid_a = int(c["ancre_A_id"])
        aid_b = int(c["ancre_B_id"])
        anc_a = anc_by_id[aid_a]
        anc_b = anc_by_id[aid_b]
        pa = (int(anc_a["X_86"]), int(anc_a["Y_86"]), int(anc_a["Z_86"]))
        pb = (int(anc_b["X_86"]), int(anc_b["Y_86"]), int(anc_b["Z_86"]))
        if antagonist_point(*pa) != pb or antagonist_point(*pb) != pa:
            invol_ok = False
        if pa[2] != pb[2] or pa[2] != int(c["Z_86"]):
            invol_ok = False
        if (abs(pa[0]) + abs(pa[1])) != (abs(pb[0]) + abs(pb[1])):
            invol_ok = False
        if classify_symmetry_base86(pa[0], pa[1]) != str(c["type_symetrie_base86"]):
            invol_ok = False

    # 5. Lexical pairs symmetry
    by_lex_pid: dict[str, list[dict[str, Any]]] = {}
    for r in active_rows:
        pid = r.get("pair_id_lexical")
        if pid:
            by_lex_pid.setdefault(str(pid), []).append(r)

    lex_sym_ok = (
        len(by_lex_pid) == len(paires_lex_rows) == 137
        and all(
            len(pair_rows) == 2
            and pair_rows[0]["id_global"] != pair_rows[1]["id_global"]
            and pair_rows[0]["antonyme_lexical_fr"] == pair_rows[1]["terme_fr_norm"]
            and pair_rows[1]["antonyme_lexical_fr"] == pair_rows[0]["terme_fr_norm"]
            and pair_rows[0]["alignement_geo_lexical"] == pair_rows[1]["alignement_geo_lexical"]
            and pair_rows[0]["alignement_geo_lexical"] in ALLOWED_ALIGNEMENT_GEO_LEXICAL
            for pair_rows in by_lex_pid.values()
        )
    )

    # 6. Conservation 677
    all_rows_677 = active_rows + quarantine_rows + archive_rows
    all_ids = {str(r["id_global"]) for r in all_rows_677}
    all_norms = {str(r["terme_fr_norm"]) for r in all_rows_677}
    conservation_ok = (
        len(active_rows) == 582
        and len(quarantine_rows) == 44
        and len(archive_rows) == 51
        and len(all_rows_677) == 677
        and len(all_ids) == 677
        and len(all_norms) == 677
        and len(quar_ids & arch_ids) == 0
    )
    if raw_xlsx is not None and raw_xlsx.is_file():
        _check_raw_677_parity(raw_xlsx, all_ids, all_norms)

    # 7. Modulators & journal & zero legacy conflict strings
    mod_journal_ok = (
        len(mod_rows) == 70
        and len(mod_paires_rows) == 35
        and len(journal_rows) == 120
        and sum(1 for r in journal_rows if r["override_subsector"]) == 23
        and all(r["modulateur_clinique"] in ALLOWED_MODULATEURS_CLINIQUES for r in journal_rows)
        and all(r["Z_origine"] in {6, 7} and 3 <= r["Z_86"] <= 5 for r in journal_rows)
    )

    zero_legacy_ok = True
    for table in (active_rows, corresp_rows, paires_lex_rows, mod_rows, journal_rows, quarantine_rows, archive_rows):
        for row in table:
            for val in row.values():
                if val is None:
                    continue
                sval = str(val)
                if any(bad in sval for bad in FORBIDDEN_LEGACY_CONFLICT_STATUSES):
                    zero_legacy_ok = False

    web_ok = (
        list(bassins_payload.keys()) == [str(i) for i in range(1, 87)]
        and sum(len(n["bassin_clinique"]) for n in bassins_payload.values()) == 582
        and len(search_index) == 582
        and set(search_index.keys()) == {str(r["terme_fr_norm"]) for r in active_rows}
    )

    checks = {
        "exact_86_anchors": exact_86_ok,
        "couronne_prototypique_z2_ancres_seules": z2_pure_ok,
        "socle_canonique_z012_ancres_seules": z012_pure_ok,
        "zero_inhibition_motrice_y_positif": zero_inhib_y_pos_ok,
        "zero_z6_z7_leakage": zero_z67_ok,
        "zero_non_affective_leakage": zero_non_aff_ok,
        "involution_base86_100pct": invol_ok,
        "lexical_pairs_symmetry_100pct": lex_sym_ok,
        "conservation_677_exacte": conservation_ok,
        "modulateurs_70_et_journal_120": mod_journal_ok,
        "zero_legacy_conflict_strings": zero_legacy_ok,
        "web_payload_and_search_index_ok": web_ok,
    }
    failed = [k for k, ok in checks.items() if not ok]
    if failed:
        raise AssertionError(f"Critère(s) Go/No-Go A4 en échec : {failed}")
    return checks


def export_base86_clinique_a4(
    a3_dir: Path = DEFAULT_OUTPUT_DIR,
    rules_a2_json: Path = DEFAULT_RULES_A2_JSON,
    excel_output: Path = DEFAULT_EXCEL_OUTPUT,
    exports_dir: Path = DEFAULT_EXPORTS_DIR,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    raw_xlsx: Path | None = DEFAULT_INPUT_XLSX,
    require_inputs: bool = False,
    export_metadata_json: Path = DEFAULT_EXPORT_METADATA_JSON,
) -> dict[str, Any] | None:
    """Exécute la Micro-passe A4 et retourne le bilan JSON, ou None si [SKIP]."""
    missing_inputs = [
        fn for fn in REQUIRED_A3_CSVS if not (a3_dir / fn).is_file()
    ]
    if not rules_a2_json.is_file():
        missing_inputs.append(_rel_posix(rules_a2_json))
    if not export_metadata_json.is_file():
        missing_inputs.append(_rel_posix(export_metadata_json))

    if missing_inputs:
        msg = (
            f"[SKIP] Fichier(s) requis absent(s) dans {_rel_posix(a3_dir)} : "
            f"{missing_inputs}. Exécuter d'abord scripts/decouple_antagonism_base86.py."
        )
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    _, active_raw = _read_typed_csv(a3_dir / "base86_grille_active_a3.csv")
    _, ancres_raw = _read_typed_csv(a3_dir / "lexicon_86_ancres_a3.csv")
    _, corresp_raw = _read_typed_csv(a3_dir / "03_46_Correspondances_Base86.csv")
    _, paires_lex_raw = _read_typed_csv(a3_dir / "paires_lexicales_symetriques_a3.csv")
    _, mod_raw = _read_typed_csv(a3_dir / "modulateurs_dispositionnels.csv")
    _, mod_paires_raw = _read_typed_csv(a3_dir / "modulateurs_dispositionnels_paires_35.csv")
    _, quar_raw = _read_typed_csv(a3_dir / "quarantine_non_affectif_a2_complet.csv")
    _, arch_raw = _read_typed_csv(a3_dir / "archive_hors_clinique_z67.csv")

    rules_a2 = json.loads(rules_a2_json.read_text(encoding="utf-8"))
    repat_rule_by_id = {
        str(e["id_global"]): e for e in rules_a2.get("repatriations", [])
    }

    # Tris déterministes
    active_rows = sorted(
        active_raw,
        key=lambda r: (
            int(r["Z_86"]),
            int(r["ancre_86_id"]),
            STATUT_RANK[str(r["statut_bassin"])],
            _fr_sort_key(str(r["terme_fr"])),
        ),
    )
    ancres_rows = sorted(
        ancres_raw,
        key=lambda r: (int(r["Z_86"]), int(r["ancre_86_id"])),
    )
    corresp_rows = sorted(corresp_raw, key=lambda r: int(r["ordre_correspondance"]))
    paires_lex_rows = sorted(paires_lex_raw, key=lambda r: str(r["pair_id_lexical"]))
    mod_rows = sorted(
        mod_raw,
        key=lambda r: (
            str(r["pair_id_involutif"]),
            str(r["pole_cote"]),
            str(r["id_global"]),
        ),
    )

    journal_rows: list[dict[str, Any]] = []
    for r in active_rows:
        if r["statut_bassin"] != "RAPATRIE_Z67":
            continue
        gid = str(r["id_global"])
        rule = repat_rule_by_id.get(gid, {})
        journal_rows.append({
            "id_global": gid,
            "terme_fr": r["terme_fr"],
            "terme_fr_norm": r["terme_fr_norm"],
            "registre_origine_176": r["registre_origine_176"],
            "Z_origine": r["Z_origine"],
            "ancre_origine_176_id": r["ancre_origine_176_id"],
            "ancre_origine_176": r["ancre_origine_176"],
            "subsector_origine": r["subsector_origine"],
            "ancre_86_id": r["ancre_86_id"],
            "ancre_86_label": r["ancre_86_label"],
            "coord_86": r["coord_86"],
            "X_86": r["X_86"],
            "Y_86": r["Y_86"],
            "Z_86": r["Z_86"],
            "subsector_cible": r["subsector_17_v3"],
            "modulateur_clinique": r["modulateur_clinique"],
            "override_subsector": bool(r["override_subsector"]),
            "origine_regle": rule.get("origine_regle"),
            "justification_repatriation": r["justification_repatriation"],
            "antagoniste_regulateur_86_label": r["antagoniste_regulateur_86_label"],
            "type_symetrie_base86": r["type_symetrie_base86"],
            "antonyme_lexical_fr": r["antonyme_lexical_fr"],
            "pair_id_lexical": r["pair_id_lexical"],
            "alignement_geo_lexical": r["alignement_geo_lexical"],
            "nrc_valence": r["nrc_valence"],
            "nrc_arousal": r["nrc_arousal"],
            "nrc_dominance": r["nrc_dominance"],
        })
    journal_rows.sort(
        key=lambda r: (
            int(r["Z_origine"]),
            int(r["ancre_86_id"]),
            not bool(r["override_subsector"]),
            _fr_sort_key(str(r["terme_fr"])),
        )
    )

    quarantine_rows: list[dict[str, Any]] = []
    for r in quar_raw:
        q = {col: r.get(col) for col in QUARANTINE_EXPORT_FIELDNAMES if col != "perimetre_quarantaine"}
        q["perimetre_quarantaine"] = "Z0_Z5" if int(r["Z"]) <= 5 else "Z6_Z7"
        quarantine_rows.append(q)
    quarantine_rows.sort(
        key=lambda r: (
            str(r["perimetre_quarantaine"]),
            str(r["motif_quarantaine"]),
            int(r["Z"]),
            str(r["id_global"]),
        )
    )

    archive_rows: list[dict[str, Any]] = [
        {col: r.get(col) for col in ARCHIVE_EXPORT_FIELDNAMES}
        for r in arch_raw
    ]
    archive_rows.sort(
        key=lambda r: (int(r["Z"]), str(r["categorie_archive"]), str(r["id_global"]))
    )

    bassins_payload, search_index = _build_web_payloads(active_rows, ancres_rows)

    go_nogo = _validate_invariants(
        active_rows=active_rows,
        ancres_rows=ancres_rows,
        corresp_rows=corresp_rows,
        paires_lex_rows=paires_lex_rows,
        mod_rows=mod_rows,
        mod_paires_rows=mod_paires_raw,
        journal_rows=journal_rows,
        quarantine_rows=quarantine_rows,
        archive_rows=archive_rows,
        bassins_payload=bassins_payload,
        search_index=search_index,
        raw_xlsx=raw_xlsx,
    )

    metrics = _build_dashboard_metrics(
        active_rows=active_rows,
        ancres_rows=ancres_rows,
        corresp_rows=corresp_rows,
        paires_lex_rows=paires_lex_rows,
        mod_rows=mod_rows,
        mod_paires_rows=mod_paires_raw,
        journal_rows=journal_rows,
        quarantine_rows=quarantine_rows,
        archive_rows=archive_rows,
    )

    export_meta = _load_export_metadata(export_metadata_json)

    # Écriture des livrables finaux
    _build_excel_workbook(
        excel_path=excel_output,
        active_rows=active_rows,
        corresp_rows=corresp_rows,
        paires_lex_rows=paires_lex_rows,
        mod_rows=mod_rows,
        journal_rows=journal_rows,
        quarantine_rows=quarantine_rows,
        archive_rows=archive_rows,
        metrics=metrics,
        export_meta=export_meta,
    )

    bassins_json_path = exports_dir / "cartograffect_bassins_86.json"
    search_json_path = exports_dir / "search_index_86.json"
    bassins_text = json.dumps(bassins_payload, indent=2, ensure_ascii=False) + "\n"
    search_text = json.dumps(search_index, indent=2, ensure_ascii=False) + "\n"
    _write_text_atomic(bassins_json_path, bassins_text)
    _write_text_atomic(search_json_path, search_text)

    bilan: dict[str, Any] = {
        "micro_passe": "A4",
        "statut_global": "GO_PASS",
        "license_data_and_tables": str(export_meta["license_display"]),
        "avertissement_clinique": str(export_meta["avertissement_clinique"]),
        "sources_a3_dir": _rel_posix(a3_dir),
        "rules_a2": _rel_posix(rules_a2_json),
        "effectifs": {
            "noyau_source": metrics["total_noyau_source"],
            "actifs_base86": metrics["actifs_total"],
            "ancres_86": metrics["ancres_86"],
            "complements_z05": metrics["complements_z05"],
            "rapatries_z67": metrics["rapatries_z67"],
            "rapatries_override_subsector": metrics["rapatries_override"],
            "quarantaine_totale": metrics["quarantaine_total"],
            "archive_hors_clinique_z67": metrics["archive_z67_total"],
            "modulateurs_set4_entrees": metrics["modulateurs_set4_entrees"],
            "modulateurs_set4_paires": metrics["modulateurs_set4_paires"],
            "correspondances_46": len(corresp_rows),
            "paires_lexicales_symetriques": len(paires_lex_rows),
            "ancres_peuplees": metrics["ancres_peuplees"],
            "ancres_vides": metrics["ancres_vides"],
            "ancres_canoniques_pures_z012": metrics["ancres_canoniques_pures_z012"],
            "ancres_prototypiques_pures_z2": metrics["ancres_prototypiques_pures_z2"],
            "ancres_peuplables": metrics["ancres_peuplables"],
            "couverture_bassins_pct": metrics["couverture_bassins_pct"],
        },
        "couverture_psychometrique": metrics["psy_rows"],
        "go_nogo": go_nogo,
        "livrables": {
            "classeur_excel": _rel_posix(excel_output),
            "payload_bassins_86_json": _rel_posix(bassins_json_path),
            "payload_bassins_86_sha256": hashlib.sha256(bassins_text.encode("utf-8")).hexdigest(),
            "search_index_86_json": _rel_posix(search_json_path),
            "search_index_86_sha256": hashlib.sha256(search_text.encode("utf-8")).hexdigest(),
        },
    }
    out_bilan_json = reports_dir / "bilan_micro_passe_a4.json"
    _write_text_atomic(out_bilan_json, json.dumps(bilan, indent=2, ensure_ascii=False) + "\n")
    return bilan


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Micro-passe A4 : Export Excel 8 onglets Base 86 Clinique & payloads JSON web."
    )
    parser.add_argument("--a3-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--rules-a2", type=Path, default=DEFAULT_RULES_A2_JSON)
    parser.add_argument("--excel-output", type=Path, default=DEFAULT_EXCEL_OUTPUT)
    parser.add_argument("--exports-dir", type=Path, default=DEFAULT_EXPORTS_DIR)
    parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    parser.add_argument("--raw-xlsx", type=Path, default=DEFAULT_INPUT_XLSX)
    parser.add_argument("--export-metadata", type=Path, default=DEFAULT_EXPORT_METADATA_JSON)
    parser.add_argument("--require-inputs", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        bilan = export_base86_clinique_a4(
            a3_dir=args.a3_dir,
            rules_a2_json=args.rules_a2,
            excel_output=args.excel_output,
            exports_dir=args.exports_dir,
            reports_dir=args.reports_dir,
            raw_xlsx=args.raw_xlsx,
            require_inputs=args.require_inputs,
            export_metadata_json=args.export_metadata,
        )
    except FileNotFoundError as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[NO-GO] {exc}", file=sys.stderr)
        return 2

    if bilan is None:
        return 0
    eff = bilan["effectifs"]
    print("=" * 76)
    print("CARTOGRAFFECT — MICRO-PASSE A4 : EXPORT BASE 86 CLINIQUE & PAYLOAD WEB")
    print("=" * 76)
    print(
        f"Conservation       : {eff['actifs_base86']} actifs + {eff['quarantaine_totale']} quarantaine "
        f"+ {eff['archive_hors_clinique_z67']} archive = {eff['noyau_source']}"
    )
    print(
        f"Bassins Base 86    : {eff['ancres_86']} ancres ({eff['ancres_peuplees']} peuplées / "
        f"{eff['ancres_vides']} vides -> {eff['couverture_bassins_pct']}%)"
    )
    print(f"Classeur Excel     : {bilan['livrables']['classeur_excel']} (8 onglets)")
    print(
        f"Payloads JSON web  : {bilan['livrables']['payload_bassins_86_json']} | "
        f"{bilan['livrables']['search_index_86_json']}"
    )
    print("Critères Go / No-Go :")
    for k, ok in bilan["go_nogo"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {k}")
    print("=" * 76)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
