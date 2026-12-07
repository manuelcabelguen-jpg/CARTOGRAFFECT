#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe A1 — Extraction de la Base 86 clinique (Z ∈ {0..5}),
purge des compléments non affectifs et quarantaine du bruit lexical.

Lit strictement les 4 onglets requis de
`CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx` :
  - `02_Noyau_Grille_176_677`
  - `03_92_Correspondances_176`
  - `12_Paires_Involutives_169`
  - `13_Restant_Set4_1464`

Ne modifie jamais les fichiers Lean 4 / prouveurs formels ni les données brutes.
Politique FAIR4RS : en l'absence du classeur source dans `--input`, affiche
`[SKIP]` propre (code 0, ou 1 si `--require-raw`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any

import openpyxl

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[0]

DEFAULT_INPUT_XLSX = (
    REPO_ROOT
    / "data"
    / "raw"
    / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE"
    / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx"
)
DEFAULT_RULES_JSON = REPO_ROOT / "config" / "rules_noise_filter_z05.json"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "data" / "processed" / "base86_clinique"
DEFAULT_REPORTS_DIR = REPO_ROOT / "reports"

REQUIRED_SHEETS = (
    "02_Noyau_Grille_176_677",
    "03_92_Correspondances_176",
    "12_Paires_Involutives_169",
    "13_Restant_Set4_1464",
)

EXPECTED_PURGE_SET4_IDS = frozenset({
    "CARTO_0045",
    "CARTO_0047",
    "CARTO_0083",
    "CARTO_0085",
    "CARTO_0099",
    "CARTO_0107",
    "CARTO_0109",
    "CARTO_0111",
    "CARTO_0225",
    "CARTO_0259",
    "CARTO_0261",
    "CARTO_0263",
    "CARTO_0276",
    "CARTO_0318",
    "CARTO_0386",
    "CARTO_0388",
    "CARTO_0571",
    "CARTO_0572",
    "CARTO_0575",
    "CARTO_0576",
    "CARTO_0600",
    "CARTO_0609",
})

PROTECTED_ANCHOR_IDS = frozenset({"CARTO_0415", "CARTO_0416"})

EXCLUDED_GRID_COLS_MODULATEURS = frozenset({
    "sur_grille_176",
    "couche_z_indicative",
    "pole_moteur_ou_centre",
    "Z",
    "X_crown",
    "Y_crown",
    "type_geom",
    "subsector_17_v3",
    "ancre_176_id",
    "ancre_176_label",
    "antagoniste_176_id",
    "antagoniste_176_label",
})

EXCLUDED_GRID_COLS_MODULATEURS_PAIRES = frozenset({
    "ancre_a_label",
    "Z_a",
    "ancre_b_label",
    "Z_b",
})

QUARANTINE_EXTRA_COLS = (
    "motif_quarantaine",
    "categorie_quarantaine",
    "sous_motif_quarantaine",
    "source_regle_quarantaine",
    "justification_clinique",
)

AUDIT_FIELDNAMES = [
    "id_global",
    "terme_fr",
    "terme_fr_norm",
    "Z",
    "ancre_176_id",
    "ancre_176_label",
    "ensemble_principal",
    "sous_categorie",
    "sources",
    "dima_classe_principale",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "pair_id_involutif",
    "longueur_terme",
    "flag_suffixe_isme",
    "flag_mot_court_le4",
    "flag_dima_unique_sans_vad",
    "criteres_audit",
    "decision_clinique_manuelle",
]


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.name


def _write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


def _format_csv_cell(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _write_csv_atomic(
    path: Path, fieldnames: list[str], rows: list[dict[str, Any]]
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=fieldnames,
            delimiter=";",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _format_csv_cell(row.get(k)) for k in fieldnames})
    os.replace(tmp_path, path)


def _sqlite_col_type(values: list[Any]) -> str:
    non_null = [v for v in values if v is not None and v != ""]
    if not non_null:
        return "TEXT"
    if all(isinstance(v, int) and not isinstance(v, bool) for v in non_null):
        return "INTEGER"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in non_null):
        return "REAL"
    return "TEXT"


def _write_sqlite_atomic(
    db_path: Path, tables: list[tuple[str, list[str], list[dict[str, Any]]]]
) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_suffix(db_path.suffix + ".tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    conn = sqlite3.connect(str(tmp_path))
    try:
        cur = conn.cursor()
        for table_name, fieldnames, rows in tables:
            col_defs: list[str] = []
            for col in fieldnames:
                ctype = _sqlite_col_type([r.get(col) for r in rows])
                col_defs.append(f'"{col}" {ctype}')
            cur.execute(f'CREATE TABLE "{table_name}" ({", ".join(col_defs)})')
            placeholders = ", ".join("?" for _ in fieldnames)
            quoted_cols = ", ".join(f'"{c}"' for c in fieldnames)
            sql = f'INSERT INTO "{table_name}" ({quoted_cols}) VALUES ({placeholders})'
            payload = [
                tuple(
                    int(r[c])
                    if isinstance(r.get(c), bool)
                    else r.get(c)
                    for c in fieldnames
                )
                for r in rows
            ]
            cur.executemany(sql, payload)
        conn.commit()
    finally:
        conn.close()

    os.replace(tmp_path, db_path)


def _read_excel_sheets(
    xlsx_path: Path,
) -> tuple[dict[str, list[str]], dict[str, list[dict[str, Any]]]]:
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        missing = [s for s in REQUIRED_SHEETS if s not in wb.sheetnames]
        if missing:
            raise ValueError(
                f"Onglet(s) manquant(s) dans {xlsx_path.name} : {missing}"
            )
        headers: dict[str, list[str]] = {}
        sheets_data: dict[str, list[dict[str, Any]]] = {}
        for sheet_name in REQUIRED_SHEETS:
            ws = wb[sheet_name]
            it = ws.iter_rows(values_only=True)
            raw_header = next(it, None)
            if raw_header is None:
                raise ValueError(f"Onglet vide : {sheet_name}")
            cols = [str(c) for c in raw_header]
            headers[sheet_name] = cols
            rows: list[dict[str, Any]] = []
            for raw_row in it:
                if all(v is None for v in raw_row):
                    continue
                rows.append(dict(zip(cols, raw_row)))
            sheets_data[sheet_name] = rows
        return headers, sheets_data
    finally:
        wb.close()


def _load_noise_rules(rules_path: Path) -> dict[str, Any]:
    if not rules_path.is_file():
        raise FileNotFoundError(f"Fichier de règles absent : {rules_path}")
    data = json.loads(rules_path.read_text(encoding="utf-8"))
    if "categories" not in data or "audit_heuristics" not in data:
        raise ValueError(f"Schéma invalide dans {rules_path}")
    return data


def _build_modulateurs_schema(noyau_cols: list[str]) -> list[str]:
    cols: list[str] = []
    for col in noyau_cols:
        if col in EXCLUDED_GRID_COLS_MODULATEURS:
            continue
        if col == "couple_prototypique_176":
            cols.append("couple_dispositionnel")
        else:
            cols.append(col)
        if col == "registre_lexicon":
            cols.append("registre_source")
    return cols


def _build_modulateurs_paires_schema(paires_cols: list[str]) -> list[str]:
    cols: list[str] = []
    for col in paires_cols:
        if col in EXCLUDED_GRID_COLS_MODULATEURS_PAIRES:
            continue
        cols.append(col)
        if col == "registre_paire":
            cols.append("registre_paire_source")
    return cols


def _build_audit_candidates(
    active_complements: list[dict[str, Any]],
    heuristics: dict[str, Any],
) -> list[dict[str, Any]]:
    suffixes = tuple(str(s).lower() for s in heuristics.get("suffixes", ["isme"]))
    max_len = int(heuristics.get("max_short_word_length", 4))
    single_src = str(heuristics.get("single_source_without_vad", "DIMA")).strip()

    candidates: list[dict[str, Any]] = []
    for row in sorted(active_complements, key=lambda r: (int(r["Z"]), str(r["id_global"]))):
        terme = str(row["terme_fr"]).strip()
        terme_lower = terme.lower()
        sources = str(row.get("sources") or "").strip()

        flag_isme = any(terme_lower.endswith(sfx) for sfx in suffixes)
        flag_short = len(terme) <= max_len
        no_nrc_vad = (
            row.get("nrc_valence") is None
            and row.get("nrc_arousal") is None
            and row.get("nrc_dominance") is None
        )
        flag_dima_no_vad = (sources == single_src) and no_nrc_vad

        if not (flag_isme or flag_short or flag_dima_no_vad):
            continue

        criteres: list[str] = []
        if flag_isme:
            criteres.append("suffixe_isme")
        if flag_short:
            criteres.append("mot_court_le4")
        if flag_dima_no_vad:
            criteres.append("source_unique_DIMA_sans_VAD")

        candidates.append({
            "id_global": row["id_global"],
            "terme_fr": terme,
            "terme_fr_norm": row["terme_fr_norm"],
            "Z": int(row["Z"]),
            "ancre_176_id": int(row["ancre_176_id"]),
            "ancre_176_label": row["ancre_176_label"],
            "ensemble_principal": row["ensemble_principal"],
            "sous_categorie": row["sous_categorie"],
            "sources": sources,
            "dima_classe_principale": row.get("dima_classe_principale"),
            "nrc_valence": row.get("nrc_valence"),
            "nrc_arousal": row.get("nrc_arousal"),
            "nrc_dominance": row.get("nrc_dominance"),
            "fancat_valence_mean": row.get("fancat_valence_mean"),
            "fancat_arousal_mean": row.get("fancat_arousal_mean"),
            "pair_id_involutif": row.get("pair_id_involutif"),
            "longueur_terme": len(terme),
            "flag_suffixe_isme": int(flag_isme),
            "flag_mot_court_le4": int(flag_short),
            "flag_dima_unique_sans_vad": int(flag_dima_no_vad),
            "criteres_audit": "|".join(criteres),
            "decision_clinique_manuelle": "",
        })
    return candidates


def _rebuild_correspondances_z05(
    corr_rows: list[dict[str, Any]],
    active_z05: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_anchor_comp: dict[int, list[str]] = {}
    for row in active_z05:
        if row["registre_lexicon"] == "COMPLEMENT_176":
            aid = int(row["ancre_176_id"])
            by_anchor_comp.setdefault(aid, []).append(str(row["terme_fr"]))

    rebuilt: list[dict[str, Any]] = []
    for raw in corr_rows:
        if int(raw["Z"]) > 5:
            continue
        row = dict(raw)
        id_a = int(row["id_A"])
        id_b = int(row["id_B"])
        comp_a = sorted(by_anchor_comp.get(id_a, []))
        row["nb_complement_A"] = len(comp_a)
        row["nb_total_A"] = 1 + len(comp_a)
        row["termes_complementaires_A"] = " | ".join(comp_a) if comp_a else None

        if id_a == id_b:
            row["nb_complement_B"] = len(comp_a)
            row["nb_total_B"] = 1 + len(comp_a)
            row["termes_complementaires_B"] = "(auto-dual)"
        else:
            comp_b = sorted(by_anchor_comp.get(id_b, []))
            row["nb_complement_B"] = len(comp_b)
            row["nb_total_B"] = 1 + len(comp_b)
            row["termes_complementaires_B"] = " | ".join(comp_b) if comp_b else None

        rebuilt.append(row)
    return rebuilt


def _rebuild_paires_z05(
    paires_rows: list[dict[str, Any]],
    active_terms_norm: set[str],
    quarantine_terms_norm: set[str],
) -> tuple[list[dict[str, Any]], int]:
    paires_z05: list[dict[str, Any]] = []
    excluded_z67 = 0

    for raw in paires_rows:
        if raw["registre_paire"] != "AFFECTIF_COMPLEMENT_176":
            continue
        za = int(raw["Z_a"])
        zb = int(raw["Z_b"])
        if za > 5 and zb > 5:
            excluded_z67 += 1
            continue

        ta = str(raw["terme_a"]).strip().lower()
        tb = str(raw["terme_b"]).strip().lower()
        qa = ta in quarantine_terms_norm
        qb = tb in quarantine_terms_norm

        if (za <= 5) != (zb <= 5):
            statut = (
                "TRANSFRONTALIERE_ET_QUARANTAINE"
                if (qa or qb)
                else "TRANSFRONTALIERE_Z05_Z67"
            )
        elif qa or qb:
            statut = "ORPHELINE_PAR_QUARANTAINE"
        elif ta in active_terms_norm and tb in active_terms_norm:
            statut = "ACTIVE_Z05_COMPLETE"
        else:
            raise ValueError(
                f"Paire {raw['pair_id_involutif']} impossible à classer : {ta} / {tb}"
            )

        row = dict(raw)
        row["pole_a_en_quarantaine"] = int(qa)
        row["pole_b_en_quarantaine"] = int(qb)
        row["statut_paire_z05"] = statut
        paires_z05.append(row)

    return paires_z05, excluded_z67


def build_base86_clinique(
    input_xlsx: Path = DEFAULT_INPUT_XLSX,
    rules_json: Path = DEFAULT_RULES_JSON,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    require_raw: bool = False,
) -> dict[str, Any] | None:
    """Exécute la Micro-passe A1 et retourne le bilan JSON, ou None si [SKIP]."""
    if not input_xlsx.is_file():
        msg = (
            f"[SKIP] Fichier source absent : {_rel_posix(input_xlsx)}. "
            "Voir DATA_PROVENANCE.md pour la reconstitution locale."
        )
        print(msg)
        if require_raw:
            raise FileNotFoundError(msg)
        return None

    rules = _load_noise_rules(rules_json)
    headers, sheets = _read_excel_sheets(input_xlsx)

    noyau_cols = headers["02_Noyau_Grille_176_677"]
    corr_cols = headers["03_92_Correspondances_176"]
    paires_cols = headers["12_Paires_Involutives_169"]
    set4_cols = headers["13_Restant_Set4_1464"]

    noyau_all = sheets["02_Noyau_Grille_176_677"]
    corr_all = sheets["03_92_Correspondances_176"]
    paires_all = sheets["12_Paires_Involutives_169"]
    set4_all = sheets["13_Restant_Set4_1464"]

    # Filtrage strict Z in {0, 1, 2, 3, 4, 5}
    noyau_z05 = [dict(r) for r in noyau_all if 0 <= int(r["Z"]) <= 5]
    noyau_z67 = [r for r in noyau_all if int(r["Z"]) > 5]
    if len(noyau_z05) != 500:
        raise ValueError(
            f"Effectif Z<=5 inattendu : {len(noyau_z05)} (attendu 500)"
        )

    by_id_z05 = {str(r["id_global"]): r for r in noyau_z05}
    if len(by_id_z05) != 500:
        raise ValueError("Identifiants id_global dupliqués sur Z<=5")

    # -------------------------------------------------------------------------
    # TÂCHE 1 : Socle des 86 ancres intangibles (LEXICON_176 -> LEXICON_86)
    # -------------------------------------------------------------------------
    ancres_86: list[dict[str, Any]] = []
    for r in noyau_z05:
        if r["registre_lexicon"] != "LEXICON_176":
            continue
        row = dict(r)
        row["registre_lexicon"] = "LEXICON_86"
        if row["id_global"] in PROTECTED_ANCHOR_IDS:
            row["ensemble_principal"] = "LEXICON_86_REFERENCE"
        elif row["ensemble_principal"] == "LEXICON_176_REFERENCE":
            row["ensemble_principal"] = "LEXICON_86_REFERENCE"
        ancres_86.append(row)

    ancres_86.sort(key=lambda r: (int(r["Z"]), int(r["ancre_176_id"])))
    anchor_ids_set = {str(r["id_global"]) for r in ancres_86}

    # -------------------------------------------------------------------------
    # TÂCHE 2 : Purge des 22 compléments non affectifs sur Z <= 5
    # -------------------------------------------------------------------------
    quarantine_rows: list[dict[str, Any]] = []
    quarantined_ids: set[str] = set()

    purge_set4 = [
        r
        for r in noyau_z05
        if r["registre_lexicon"] == "COMPLEMENT_176"
        and r["ensemble_principal"] == "4_RESTANT_NON_CLASSE"
    ]
    purge_set4_ids = {str(r["id_global"]) for r in purge_set4}
    if purge_set4_ids != EXPECTED_PURGE_SET4_IDS:
        raise ValueError(
            "Divergence sur les 22 compléments 4_RESTANT_NON_CLASSE : "
            f"manquants={sorted(EXPECTED_PURGE_SET4_IDS - purge_set4_ids)}, "
            f"en_trop={sorted(purge_set4_ids - EXPECTED_PURGE_SET4_IDS)}"
        )

    for r in sorted(purge_set4, key=lambda x: (int(x["Z"]), str(x["id_global"]))):
        qrow = dict(r)
        qrow["motif_quarantaine"] = "non_affectif_set4_sur_grille"
        qrow["categorie_quarantaine"] = "non_affectif_set4_sur_grille"
        qrow["sous_motif_quarantaine"] = str(r.get("sous_categorie") or "")
        qrow["source_regle_quarantaine"] = "purge_set4_sur_grille_z05"
        qrow["justification_clinique"] = (
            "Complément COMPLEMENT_176 classé 4_RESTANT_NON_CLASSE sur Z<=5 "
            "déplacé hors grille active"
        )
        quarantine_rows.append(qrow)
        quarantined_ids.add(str(r["id_global"]))

    # -------------------------------------------------------------------------
    # TÂCHE 3 : Quarantaine contrôlée du bruit lexical DIMA/NRC en Z <= 5
    # -------------------------------------------------------------------------
    noise_counts_by_cat: dict[str, int] = {}
    for cat in rules["categories"]:
        cat_id = str(cat["id"])
        motif = str(cat["motif_quarantaine"])
        cat_count = 0
        for entry in cat["entries"]:
            gid = str(entry["id_global"])
            expected_term = str(entry["terme_fr"]).strip()
            if gid in anchor_ids_set or gid in PROTECTED_ANCHOR_IDS:
                raise ValueError(
                    f"Garde-fou déclenché : la règle '{cat_id}' tente de "
                    f"quarantainer une ancre protégée ({gid})"
                )
            if gid not in by_id_z05:
                raise ValueError(
                    f"Entrée absente de Z<=5 dans '{cat_id}' : {gid}"
                )
            src_row = by_id_z05[gid]
            if src_row["registre_lexicon"] != "COMPLEMENT_176":
                raise ValueError(
                    f"Entrée {gid} n'est pas COMPLEMENT_176 : "
                    f"{src_row['registre_lexicon']}"
                )
            if gid in quarantined_ids:
                raise ValueError(
                    f"Doublon de quarantaine détecté pour {gid}"
                )
            actual_term = str(src_row["terme_fr"]).strip()
            if actual_term != expected_term:
                raise ValueError(
                    f"Libellé inattendu pour {gid} : '{actual_term}' != '{expected_term}'"
                )

            qrow = dict(src_row)
            qrow["motif_quarantaine"] = motif
            qrow["categorie_quarantaine"] = cat_id
            qrow["sous_motif_quarantaine"] = str(entry["sous_motif"])
            qrow["source_regle_quarantaine"] = _rel_posix(rules_json)
            qrow["justification_clinique"] = str(entry["justification"])
            quarantine_rows.append(qrow)
            quarantined_ids.add(gid)
            cat_count += 1
        noise_counts_by_cat[cat_id] = cat_count

    quarantine_rows.sort(
        key=lambda r: (
            str(r["motif_quarantaine"]),
            int(r["Z"]),
            str(r["id_global"]),
        )
    )

    active_complements = [
        dict(r)
        for r in noyau_z05
        if r["registre_lexicon"] == "COMPLEMENT_176"
        and str(r["id_global"]) not in quarantined_ids
    ]
    active_z05 = ancres_86 + active_complements
    active_z05.sort(key=lambda r: (int(r["Z"]), int(r["ancre_176_id"]), str(r["id_global"])))

    audit_candidates = _build_audit_candidates(
        active_complements, rules["audit_heuristics"]
    )

    # -------------------------------------------------------------------------
    # TÂCHE 4 : Préservation des 70 dispositions hors grille (DISPOSITION_SET4)
    # -------------------------------------------------------------------------
    modulateurs_cols = _build_modulateurs_schema(set4_cols)
    modulateurs_rows: list[dict[str, Any]] = []
    for r in set4_all:
        if r["registre_lexicon"] != "DISPOSITION_SET4":
            continue
        mrow = {
            c: r.get(c)
            for c in modulateurs_cols
            if c not in {"registre_source", "couple_dispositionnel"}
        }
        mrow["registre_lexicon"] = "MODULATEURS_DISPOSITIONNELS"
        mrow["registre_source"] = "DISPOSITION_SET4"
        mrow["couple_dispositionnel"] = r.get("couple_prototypique_176")
        modulateurs_rows.append(mrow)
    modulateurs_rows.sort(
        key=lambda r: (str(r["pair_id_involutif"]), str(r["id_global"]))
    )

    modulateurs_paires_cols = _build_modulateurs_paires_schema(paires_cols)
    modulateurs_paires_rows: list[dict[str, Any]] = []
    for r in paires_all:
        if r["registre_paire"] != "DISPOSITION_SET4":
            continue
        prow = {
            c: r.get(c)
            for c in modulateurs_paires_cols
            if c != "registre_paire_source"
        }
        prow["registre_paire"] = "MODULATEURS_DISPOSITIONNELS"
        prow["registre_paire_source"] = "DISPOSITION_SET4"
        modulateurs_paires_rows.append(prow)
    modulateurs_paires_rows.sort(key=lambda r: str(r["pair_id_involutif"]))

    # -------------------------------------------------------------------------
    # Tables dérivées de cohérence sur Z <= 5
    # -------------------------------------------------------------------------
    corresp_46 = _rebuild_correspondances_z05(corr_all, active_z05)

    active_terms_norm = {str(r["terme_fr_norm"]).strip().lower() for r in active_z05}
    quarantine_terms_norm = {
        str(r["terme_fr_norm"]).strip().lower() for r in quarantine_rows
    }
    paires_z05, excluded_paires_z67 = _rebuild_paires_z05(
        paires_all, active_terms_norm, quarantine_terms_norm
    )
    paires_z05_cols = list(paires_cols) + [
        "pole_a_en_quarantaine",
        "pole_b_en_quarantaine",
        "statut_paire_z05",
    ]

    # -------------------------------------------------------------------------
    # Assertions Go / No-Go bloquantes
    # -------------------------------------------------------------------------
    ancres_non_classe = [
        r["id_global"]
        for r in ancres_86
        if r["ensemble_principal"] == "4_RESTANT_NON_CLASSE"
    ]
    comp_non_classe = [
        r["id_global"]
        for r in active_complements
        if r["ensemble_principal"] == "4_RESTANT_NON_CLASSE"
    ]
    protected_ok = all(
        any(
            a["id_global"] == pid and a["ensemble_principal"] == "LEXICON_86_REFERENCE"
            for a in ancres_86
        )
        for pid in PROTECTED_ANCHOR_IDS
    )
    centres_86 = [r for r in ancres_86 if r["type_geom"] == "Centre"]
    periph_86 = [r for r in ancres_86 if r["type_geom"] != "Centre"]

    active_ids = {str(r["id_global"]) for r in active_z05}
    all_z05_ids = set(by_id_z05.keys())

    # Somme des nb_total sur les 86 positions uniques de correspondances_46
    anchor_totals: dict[int, int] = {}
    for c in corresp_46:
        anchor_totals[int(c["id_A"])] = int(c["nb_total_A"])
        anchor_totals[int(c["id_B"])] = int(c["nb_total_B"])

    spatial_forbidden_cols = {"Z", "X_crown", "Y_crown", "ancre_176_id", "sur_grille_176"}
    mod_spatial_overlap = spatial_forbidden_cols & set(modulateurs_cols)
    mod_pair_spatial_overlap = {"Z_a", "Z_b", "ancre_a_label", "ancre_b_label"} & set(
        modulateurs_paires_cols
    )

    go_nogo_checks = {
        "exactement_86_ancres_lexicon_86": len(ancres_86) == 86,
        "ancres_6_centres_plus_80_peripheriques": (
            len(centres_86) == 6 and len(periph_86) == 80
        ),
        "ancres_uniques_coordonnees_et_ids": (
            len({r["id_global"] for r in ancres_86}) == 86
            and len({r["terme_fr_norm"] for r in ancres_86}) == 86
            and len({int(r["ancre_176_id"]) for r in ancres_86}) == 86
            and len({(int(r["X_crown"]), int(r["Y_crown"]), int(r["Z"])) for r in ancres_86}) == 86
        ),
        "zero_ancre_4_restant_non_classe": len(ancres_non_classe) == 0,
        "carto_0415_0416_proteges_lexicon_86_reference": protected_ok,
        "exactement_22_complements_set4_purges": len(purge_set4) == 22,
        "zero_complement_4_restant_sur_grille_active": len(comp_non_classe) == 0,
        "exactement_16_bruits_lexicaux_quarantaines": sum(noise_counts_by_cat.values()) == 16,
        "aucune_perte_silencieuse_z05_egal_500": (
            len(active_z05) + len(quarantine_rows) == 500
            and len(active_ids & quarantined_ids) == 0
            and (active_ids | quarantined_ids) == all_z05_ids
        ),
        "bornage_strict_z_0_5": all(0 <= int(r["Z"]) <= 5 for r in active_z05),
        "correspondances_46_coherentes_avec_462_actifs": (
            len(corresp_46) == 46
            and len(anchor_totals) == 86
            and sum(anchor_totals.values()) == len(active_z05)
        ),
        "dispositions_70_et_35_paires_decouplees_xyz": (
            len(modulateurs_rows) == 70
            and len(modulateurs_paires_rows) == 35
            and len(mod_spatial_overlap) == 0
            and len(mod_pair_spatial_overlap) == 0
        ),
        "audit_candidats_non_supprimes_de_grille_active": {
            str(r["id_global"]) for r in audit_candidates
        }.issubset(active_ids),
    }

    failed_checks = [k for k, ok in go_nogo_checks.items() if not ok]
    if failed_checks:
        raise AssertionError(f"Critère(s) Go/No-Go en échec : {failed_checks}")

    # -------------------------------------------------------------------------
    # Écriture des livrables (CSV, SQLite, JSON)
    # -------------------------------------------------------------------------
    quarantine_cols = list(noyau_cols) + list(QUARANTINE_EXTRA_COLS)

    out_active_csv = output_dir / "base86_grille_active_z05.csv"
    out_ancres_csv = output_dir / "lexicon_86_ancres.csv"
    out_quar_csv = output_dir / "quarantine_non_affectif.csv"
    out_mod_csv = output_dir / "modulateurs_dispositionnels.csv"
    out_mod_paires_csv = output_dir / "modulateurs_dispositionnels_paires_35.csv"
    out_corr_csv = output_dir / "correspondances_46_prototypes_z05.csv"
    out_paires_csv = output_dir / "paires_involutives_z05.csv"
    out_sqlite = output_dir / "base86_clinique.sqlite"
    out_audit_csv = reports_dir / "audit_noise_candidates_z05.csv"
    out_bilan_json = reports_dir / "bilan_micro_passe_a1.json"

    _write_csv_atomic(out_active_csv, noyau_cols, active_z05)
    _write_csv_atomic(out_ancres_csv, noyau_cols, ancres_86)
    _write_csv_atomic(out_quar_csv, quarantine_cols, quarantine_rows)
    _write_csv_atomic(out_mod_csv, modulateurs_cols, modulateurs_rows)
    _write_csv_atomic(out_mod_paires_csv, modulateurs_paires_cols, modulateurs_paires_rows)
    _write_csv_atomic(out_corr_csv, corr_cols, corresp_46)
    _write_csv_atomic(out_paires_csv, paires_z05_cols, paires_z05)
    _write_csv_atomic(out_audit_csv, AUDIT_FIELDNAMES, audit_candidates)

    _write_sqlite_atomic(
        out_sqlite,
        [
            ("base86_grille_active_z05", noyau_cols, active_z05),
            ("lexicon_86_ancres", noyau_cols, ancres_86),
            ("quarantine_non_affectif", quarantine_cols, quarantine_rows),
            ("modulateurs_dispositionnels", modulateurs_cols, modulateurs_rows),
            (
                "modulateurs_dispositionnels_paires_35",
                modulateurs_paires_cols,
                modulateurs_paires_rows,
            ),
            ("correspondances_46_prototypes_z05", corr_cols, corresp_46),
            ("paires_involutives_z05", paires_z05_cols, paires_z05),
            ("audit_noise_candidates_z05", AUDIT_FIELDNAMES, audit_candidates),
        ],
    )

    # -------------------------------------------------------------------------
    # Construction du bilan chiffré complet
    # -------------------------------------------------------------------------
    by_z_summary: dict[str, dict[str, int]] = {}
    for z in range(6):
        z_str = f"Z{z}"
        n_anc = sum(1 for r in ancres_86 if int(r["Z"]) == z)
        n_comp_act = sum(1 for r in active_complements if int(r["Z"]) == z)
        n_q_set4 = sum(
            1
            for r in quarantine_rows
            if int(r["Z"]) == z
            and r["motif_quarantaine"] == "non_affectif_set4_sur_grille"
        )
        n_q_noise = sum(
            1
            for r in quarantine_rows
            if int(r["Z"]) == z
            and r["motif_quarantaine"] != "non_affectif_set4_sur_grille"
        )
        by_z_summary[z_str] = {
            "source_total_z": n_anc + n_comp_act + n_q_set4 + n_q_noise,
            "lexicon_86_ancres": n_anc,
            "complements_actifs": n_comp_act,
            "grille_active_totale": n_anc + n_comp_act,
            "quarantaine_set4": n_q_set4,
            "quarantaine_bruit": n_q_noise,
            "quarantaine_totale": n_q_set4 + n_q_noise,
        }

    ens_active_counts = dict(
        sorted(Counter(str(r["ensemble_principal"]) for r in active_z05).items())
    )
    ens_ancres_counts = dict(
        sorted(Counter(str(r["ensemble_principal"]) for r in ancres_86).items())
    )
    quar_by_motif = dict(
        sorted(Counter(str(r["motif_quarantaine"]) for r in quarantine_rows).items())
    )
    paires_by_statut = dict(
        sorted(Counter(str(r["statut_paire_z05"]) for r in paires_z05).items())
    )

    bilan: dict[str, Any] = {
        "micro_passe": "A1",
        "statut_global": "GO_PASS",
        "source_xlsx": _rel_posix(input_xlsx),
        "regles_bruit": _rel_posix(rules_json),
        "perimetre_source": {
            "noyau_total_176_677": len(noyau_all),
            "noyau_z05": len(noyau_z05),
            "hors_perimetre_z67_exclus": len(noyau_z67),
            "hors_perimetre_z67_ancres": sum(
                1 for r in noyau_z67 if r["registre_lexicon"] == "LEXICON_176"
            ),
            "hors_perimetre_z67_complements": sum(
                1 for r in noyau_z67 if r["registre_lexicon"] == "COMPLEMENT_176"
            ),
            "set4_total": len(set4_all),
            "set4_disposition": len(modulateurs_rows),
            "set4_restant_hors_grille": sum(
                1
                for r in set4_all
                if r["registre_lexicon"] == "RESTANT_SET4_HORS_GRILLE"
            ),
        },
        "reconciliation_z05": {
            "nb_actifs_z05": len(active_z05),
            "dont_ancres_lexicon_86": len(ancres_86),
            "dont_complements_actifs": len(active_complements),
            "nb_quarantaine_z05": len(quarantine_rows),
            "somme_actifs_plus_quarantaine": len(active_z05) + len(quarantine_rows),
            "repartition_par_couche_z": by_z_summary,
        },
        "ancres_lexicon_86": {
            "total": len(ancres_86),
            "centres": len(centres_86),
            "peripheriques": len(periph_86),
            "ensembles": ens_ancres_counts,
            "ancres_protegees_normalisees": sorted(PROTECTED_ANCHOR_IDS),
        },
        "ensembles_grille_active_z05": ens_active_counts,
        "quarantaine_z05": {
            "total": len(quarantine_rows),
            "par_motif": quar_by_motif,
            "detail_bruit_par_categorie": noise_counts_by_cat,
        },
        "audit_bruit_candidats_z05": {
            "total_candidats_revue_manuelle": len(audit_candidates),
            "flag_suffixe_isme": sum(
                int(r["flag_suffixe_isme"]) for r in audit_candidates
            ),
            "flag_mot_court_le4": sum(
                int(r["flag_mot_court_le4"]) for r in audit_candidates
            ),
            "flag_dima_unique_sans_vad": sum(
                int(r["flag_dima_unique_sans_vad"]) for r in audit_candidates
            ),
            "suppression_automatique": 0,
        },
        "modulateurs_dispositionnels": {
            "total_entrees": len(modulateurs_rows),
            "total_paires_involutives": len(modulateurs_paires_rows),
            "decouple_xyz": True,
        },
        "correspondances_et_paires_z05": {
            "correspondances_prototypes_z05": len(corresp_46),
            "paires_affectives_touchant_z05": len(paires_z05),
            "paires_affectives_exclues_z67": excluded_paires_z67,
            "paires_par_statut_z05": paires_by_statut,
        },
        "go_nogo": go_nogo_checks,
        "livrables": {
            "base86_grille_active_z05_csv": _rel_posix(out_active_csv),
            "lexicon_86_ancres_csv": _rel_posix(out_ancres_csv),
            "quarantine_non_affectif_csv": _rel_posix(out_quar_csv),
            "modulateurs_dispositionnels_csv": _rel_posix(out_mod_csv),
            "modulateurs_dispositionnels_paires_35_csv": _rel_posix(out_mod_paires_csv),
            "correspondances_46_prototypes_z05_csv": _rel_posix(out_corr_csv),
            "paires_involutives_z05_csv": _rel_posix(out_paires_csv),
            "base86_clinique_sqlite": _rel_posix(out_sqlite),
            "audit_noise_candidates_z05_csv": _rel_posix(out_audit_csv),
            "bilan_micro_passe_a1_json": _rel_posix(out_bilan_json),
        },
    }

    _write_text_atomic(
        out_bilan_json,
        json.dumps(bilan, indent=2, ensure_ascii=False) + "\n",
    )
    return bilan


def _print_bilan(bilan: dict[str, Any]) -> None:
    rec = bilan["reconciliation_z05"]
    per = bilan["perimetre_source"]
    anc = bilan["ancres_lexicon_86"]
    qua = bilan["quarantaine_z05"]
    aud = bilan["audit_bruit_candidats_z05"]
    mod = bilan["modulateurs_dispositionnels"]
    cp = bilan["correspondances_et_paires_z05"]

    print("=" * 76)
    print("CARTOGRAFFECT — MICRO-PASSE A1 : EXTRACTION BASE 86 & PURGE NON AFFECTIVE")
    print("=" * 76)
    print(f"Source Excel      : {bilan['source_xlsx']}")
    print(f"Règles bruit JSON : {bilan['regles_bruit']}")
    print(
        f"Périmètre source  : {per['noyau_total_176_677']} noyau -> "
        f"{per['noyau_z05']} sur Z<=5 | "
        f"{per['hors_perimetre_z67_exclus']} exclus Z>5 "
        f"({per['hors_perimetre_z67_ancres']} ancres + "
        f"{per['hors_perimetre_z67_complements']} compléments)"
    )
    print("-" * 76)
    print(
        f"Réconciliation Z<=5 : {rec['nb_actifs_z05']} actifs "
        f"({rec['dont_ancres_lexicon_86']} LEXICON_86 + "
        f"{rec['dont_complements_actifs']} COMPLEMENT_176) + "
        f"{rec['nb_quarantaine_z05']} quarantaine = "
        f"{rec['somme_actifs_plus_quarantaine']} / 500"
    )
    print("  Couche | Source | Ancres86 | Comp.Actifs | Actifs | Quar.Set4 | Quar.Bruit")
    for z_key, vals in rec["repartition_par_couche_z"].items():
        print(
            f"  {z_key:<6} | {vals['source_total_z']:>6} | "
            f"{vals['lexicon_86_ancres']:>8} | "
            f"{vals['complements_actifs']:>11} | "
            f"{vals['grille_active_totale']:>6} | "
            f"{vals['quarantaine_set4']:>9} | "
            f"{vals['quarantaine_bruit']:>10}"
        )
    print("-" * 76)
    print(
        f"Socle LEXICON_86  : {anc['total']} ancres "
        f"({anc['centres']} centres + {anc['peripheriques']} périphériques) | "
        f"ensembles={anc['ensembles']}"
    )
    print(f"Grille active ens.: {bilan['ensembles_grille_active_z05']}")
    print(
        f"Quarantaine ({qua['total']})  : {qua['par_motif']} | "
        f"bruit={qua['detail_bruit_par_categorie']}"
    )
    print(
        f"Audit bruit Z<=5  : {aud['total_candidats_revue_manuelle']} candidats "
        f"(-isme={aud['flag_suffixe_isme']}, <=4={aud['flag_mot_court_le4']}, "
        f"DIMA_sans_VAD={aud['flag_dima_unique_sans_vad']}, suppression_auto=0)"
    )
    print(
        f"Modulateurs Disp. : {mod['total_entrees']} entrées / "
        f"{mod['total_paires_involutives']} paires (découplées X/Y/Z)"
    )
    print(
        f"Corresp. & Paires : {cp['correspondances_prototypes_z05']} corresp. prototypes | "
        f"{cp['paires_affectives_touchant_z05']} paires Z<=5 ({cp['paires_par_statut_z05']})"
    )
    print("-" * 76)
    print("Critères Go / No-Go :")
    for k, ok in bilan["go_nogo"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {k}")
    print("=" * 76)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Micro-passe A1 : Extraction Base 86 (Z<=5) & Purge Non Affective."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_XLSX)
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES_JSON)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    parser.add_argument("--require-raw", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        bilan = build_base86_clinique(
            input_xlsx=args.input,
            rules_json=args.rules,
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
