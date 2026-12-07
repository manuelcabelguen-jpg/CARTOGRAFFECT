#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Générateur déterministe de la base de données complète réduite et organisée
selon toutes les directives de classement catégoriel de CARTOGRAFFECT.

Réunit en un unique jeu cohérent de **2 141 noms communs français uniques** :
  - le noyau sur la grille Lexicon 176 (**677** termes : **176** Lexicon 176 + **501** complément),
  - les dispositions involutives hors grille 176 (**70** termes = **35** paires Set 4),
  - les noms communs français restants non classés (**1 394** termes).

Produit dans `--output-dir` (par défaut
`data/raw/CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE/`) :
  1. `CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.sqlite` (5 tables, 15 vues SQL)
  2. `CARTOGRAFFECT_BASE_REDUITE_COMPLETE_2141.csv`
  3. `CARTOGRAFFECT_NOYAU_GRILLE_176_677.csv`
  4. `CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx` (14 onglets)
  5. `LISEZMOI_BASE_REDUITE_CATEGORIELLE.md`

Politique FAIR4RS : en l'absence des bases SQLite sources dans `--raw-dir`,
affiche `[SKIP]` propre (code 0, ou 1 si `--require-raw`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from pathlib import Path
import sqlite3
import sys
from typing import Any

import openpyxl
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.raw_db_consolidation.antagonism_rules import load_lexicon176  # noqa: E402
from python.raw_db_consolidation.classification_rules import (  # noqa: E402
    ENSEMBLE_1_MOTEUR,
    ENSEMBLE_2_NEUTRALITE,
    ENSEMBLE_3_ESH,
    ENSEMBLE_4_RESTANT,
)
from python.raw_db_consolidation.export_prototypical_groups import (  # noqa: E402
    CORRESP_FIELDNAMES,
    CROSS_PAIR_FIELDNAMES,
    _write_csv_atomic,
    _write_text_atomic,
    build_unified_rows_and_tables,
)

# =============================================================================
# 1. SCHÉMA DE LA BASE MAÎTRESSE RÉDUITE (39 COLONNES)
# =============================================================================

MASTER_REDUCED_FIELDNAMES = [
    "id_global",
    "id_source_registre",
    "terme_fr",
    "terme_fr_norm",
    "categorie_grammaticale",
    "registre_lexicon",
    "sur_grille_176",
    "ensemble_principal",
    "sous_categorie",
    "couche_z_indicative",
    "pole_moteur_ou_centre",
    "regle_appliquee",
    "statut_traduction",
    "groupe_antagonisme",
    "type_antagonisme",
    "sous_groupe_prototypique",
    "couple_prototypique_176",
    "pole_cote",
    "Z",
    "X_crown",
    "Y_crown",
    "type_geom",
    "subsector_17_v3",
    "ancre_176_id",
    "ancre_176_label",
    "antagoniste_176_id",
    "antagoniste_176_label",
    "statut_antagonisme_lexical",
    "antagoniste_lexical_fr",
    "pair_id_involutif",
    "coherence_groupe_paire_lexicale",
    "sources",
    "dima_classe_principale",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "termes_en_sources",
]

ALL_PAIRS_FIELDNAMES = [
    "pair_id_involutif",
    "registre_paire",
    "type_paire",
    "terme_a",
    "categorie_ou_ensemble_a",
    "ancre_a_label",
    "Z_a",
    "valence_a",
    "terme_b",
    "categorie_ou_ensemble_b",
    "ancre_b_label",
    "Z_b",
    "valence_b",
    "type_antagonisme_geometrique",
    "source_antagonisme",
    "delta_valence",
    "coherence_polarite_vad",
]

SYNTHESE_FIELDNAMES = [
    "axe_partition",
    "modalite",
    "effectif",
    "dont_sur_grille_176",
    "dont_hors_grille_176",
]

GROUPE_BY_TYPE_ANTAGONISME = {
    "AUTO_DUAL_CENTRE": "01_AUTO_DUAL_CENTRE",
    "AXIAL_INVERSION_CENTRALE": "02_AXIAL_INVERSION_CENTRALE",
    "DIAGONAL_INVERSION_CENTRALE": "03_DIAGONAL_INVERSION_CENTRALE",
    "CONTROLATERAL_DIRECT_Td": "04_CONTROLATERAL_DIRECT_Td",
    "CONTROLATERAL_INVERSE_Ti": "05_CONTROLATERAL_INVERSE_Ti",
}

GROUPE_RANK = {
    "01_AUTO_DUAL_CENTRE": 1,
    "02_AXIAL_INVERSION_CENTRALE": 2,
    "03_DIAGONAL_INVERSION_CENTRALE": 3,
    "04_CONTROLATERAL_DIRECT_Td": 4,
    "05_CONTROLATERAL_INVERSE_Ti": 5,
    "06_DISPOSITIONS_HORS_GRILLE_176": 6,
    "07_RESTANT_NON_CLASSE_HORS_GRILLE": 7,
}

POLE_ORDER = {
    "CENTRE": 0,
    "POLE_A": 1,
    "POLE_B": 2,
    "PAIR_A_SET4": 3,
    "PAIR_B_SET4": 4,
    "HORS_GRILLE": 5,
}

REGISTRE_ORDER = {
    "LEXICON_176": 0,
    "COMPLEMENT_176": 1,
    "DISPOSITION_SET4": 2,
    "RESTANT_SET4_HORS_GRILLE": 3,
}


# =============================================================================
# 2. CHARGEMENT DES SOURCES SQLITE
# =============================================================================


def _load_sources_from_sqlite(
    raw_dir: Path,
    repo_root: Path,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
] | None:
    main_db = raw_dir / "cartograffect_raw_consolidee.sqlite"
    comp_db = raw_dir / "lexicon_complementaire_176.sqlite"
    if not (main_db.is_file() and comp_db.is_file()):
        return None

    conn_main = sqlite3.connect(str(main_db))
    conn_main.row_factory = sqlite3.Row
    try:
        consolidated_rows = [
            dict(r)
            for r in conn_main.execute(
                "SELECT * FROM termes_consolides WHERE terme_fr_norm != ''"
            ).fetchall()
        ]
    finally:
        conn_main.close()

    conn_comp = sqlite3.connect(str(comp_db))
    conn_comp.row_factory = sqlite3.Row
    try:
        lex176_ref = [
            dict(r)
            for r in conn_comp.execute("SELECT * FROM lexicon_176_reference ORDER BY id").fetchall()
        ]
        comp_rows = [
            dict(r)
            for r in conn_comp.execute("SELECT * FROM lexicon_complementaire_termes ORDER BY id_comp").fetchall()
        ]
        comp_pairs = [
            dict(r)
            for r in conn_comp.execute("SELECT * FROM paires_antagonismes_involutifs ORDER BY pair_id_involutif").fetchall()
        ]
        set4_pairs = [
            dict(r)
            for r in conn_comp.execute("SELECT * FROM antagonismes_set4_dispositions ORDER BY pair_id_involutif").fetchall()
        ]
    finally:
        conn_comp.close()

    if not lex176_ref:
        lex176_ref, _, _ = load_lexicon176(repo_root)

    return lex176_ref, comp_rows, comp_pairs, set4_pairs, consolidated_rows


def _fmt(v: Any) -> Any:
    return "" if v is None else v


def _num_or_none(val: Any, as_int: bool = False) -> Any:
    if val in (None, ""):
        return None
    return int(val) if as_int else float(val)


# =============================================================================
# 3. ASSEMBLAGE COMPLET & VÉRIFICATIONS BLOQUANTES
# =============================================================================


def assemble_reduced_categorical_dataset(
    lex176_ref: list[dict[str, Any]],
    comp_rows: list[dict[str, Any]],
    comp_pairs: list[dict[str, Any]],
    set4_pairs: list[dict[str, Any]],
    consolidated_rows: list[dict[str, Any]],
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """
    Assemble les 2 141 noms communs FR uniques et les tables associées :
      - `master_rows` (2 141 lignes)
      - `corresp_rows` (92 correspondances 176)
      - `all_pairs` (169 paires involutives : 113 + 21 + 35)
      - `cross_pairs` (37 paires lexicales croisant deux groupes)
      - `synthese_rows` (comptages multi-axes)
    """
    unified, corresp_rows, _, cross_pairs, _ = build_unified_rows_and_tables(
        lex176_ref=lex176_ref,
        comp_rows=comp_rows,
        comp_pairs=comp_pairs,
        consolidated_rows=consolidated_rows,
    )

    cons_by_norm: dict[str, dict[str, Any]] = {}
    for cr in consolidated_rows:
        t = cr.get("terme_fr_norm") or ""
        if t:
            cons_by_norm[t] = cr

    comp_by_norm = {r["terme_fr_norm"]: r for r in comp_rows}

    # Indexation des 35 paires de dispositions Set 4 (70 termes)
    set4_partner_info: dict[str, dict[str, Any]] = {}
    for p in set4_pairs:
        ta = p["terme_a"]
        tb = p["terme_b"]
        pid = p["pair_id_involutif"]
        couple = f"{ta} ↔ {tb}"
        set4_partner_info[ta] = {
            "partner": tb,
            "pair_id": pid,
            "couple": couple,
            "pole": "PAIR_A_SET4",
        }
        set4_partner_info[tb] = {
            "partner": ta,
            "pair_id": pid,
            "couple": couple,
            "pole": "PAIR_B_SET4",
        }

    master_rows: list[dict[str, Any]] = []
    seen_grid_norms: set[str] = set()

    # 1. Noyau grille 176 (677 termes)
    for ur in unified:
        t = ur["terme_fr_norm"]
        seen_grid_norms.add(t)
        cr = cons_by_norm.get(t, {})
        comp_r = comp_by_norm.get(t, {})
        type_ant = ur["groupe_antagonisme"]
        master_rows.append(
            {
                "id_source_registre": ur["id_unifie"],
                "terme_fr": ur["terme_fr"],
                "terme_fr_norm": t,
                "categorie_grammaticale": "NOM",
                "registre_lexicon": ur["source_registre"],
                "sur_grille_176": 1,
                "ensemble_principal": ur["ensemble_principal"],
                "sous_categorie": ur["sous_categorie"],
                "couche_z_indicative": cr.get("couche_z_indicative") or f"Z{ur['Z']}",
                "pole_moteur_ou_centre": cr.get("pole_moteur_ou_centre") or "",
                "regle_appliquee": cr.get("regle_appliquee") or "lexicon_176_reference",
                "statut_traduction": cr.get("statut_traduction") or "lexicon_176_natif_fr",
                "groupe_antagonisme": GROUPE_BY_TYPE_ANTAGONISME[type_ant],
                "type_antagonisme": type_ant,
                "sous_groupe_prototypique": ur["sous_groupe_prototypique"],
                "couple_prototypique_176": ur["couple_prototypique_176"],
                "pole_cote": ur["pole_cote"],
                "Z": int(ur["Z"]),
                "X_crown": int(ur["X_crown"]),
                "Y_crown": int(ur["Y_crown"]),
                "type_geom": ur["type_geom"],
                "subsector_17_v3": ur["subsector_17_v3"],
                "ancre_176_id": int(ur["ancre_176_id"]),
                "ancre_176_label": ur["ancre_176_label"],
                "antagoniste_176_id": int(ur["antagoniste_176_id"]),
                "antagoniste_176_label": ur["antagoniste_176_label"],
                "statut_antagonisme_lexical": ur["statut_antagonisme_lexical"],
                "antagoniste_lexical_fr": ur["antagoniste_lexical_fr"],
                "pair_id_involutif": ur["pair_id_involutif"],
                "coherence_groupe_paire_lexicale": ur["coherence_groupe_paire_lexicale"],
                "sources": ur["sources"],
                "dima_classe_principale": ur["dima_classe_principale"],
                "nrc_valence": _fmt(ur["nrc_valence"]),
                "nrc_arousal": _fmt(ur["nrc_arousal"]),
                "nrc_dominance": _fmt(ur["nrc_dominance"]),
                "fancat_valence_mean": _fmt(ur["fancat_valence_mean"]),
                "fancat_arousal_mean": _fmt(ur["fancat_arousal_mean"]),
                "termes_en_sources": cr.get("termes_en_sources") or comp_r.get("termes_en_sources") or "",
                "_sort_z": int(ur["Z"]),
                "_sort_couple": int(ur["_ordre_couple"]),
                "_sort_pair_id": ur["pair_id_involutif"],
            }
        )

    # 2. Termes FR hors grille 176 (Ensemble 4 hors grille : Set 4 dispositions + restant)
    set4_disp_idx = 0
    set4_rest_idx = 0
    for t_norm in sorted(cons_by_norm):
        if t_norm in seen_grid_norms:
            continue
        cr = cons_by_norm[t_norm]
        s4 = set4_partner_info.get(t_norm)
        if s4 is not None:
            set4_disp_idx += 1
            id_src = f"SET4_DISP_{set4_disp_idx:04d}"
            reg_lex = "DISPOSITION_SET4"
            groupe_ant = "06_DISPOSITIONS_HORS_GRILLE_176"
            type_ant = "DISPOSITION_INVOLUTIVE_SET4"
            sous_grp = "Dispositions_Involutives_Set4"
            couple = s4["couple"]
            pole = s4["pole"]
            statut_lex = "PAIRE_DISPOSITION_SET4"
            ant_lex = s4["partner"]
            pair_id = s4["pair_id"]
            coh = "PAIRE_DISPOSITION_SET4"
        else:
            set4_rest_idx += 1
            id_src = f"SET4_REST_{set4_rest_idx:04d}"
            reg_lex = "RESTANT_SET4_HORS_GRILLE"
            groupe_ant = "07_RESTANT_NON_CLASSE_HORS_GRILLE"
            type_ant = "HORS_GRILLE_NON_ANTAGONIQUE"
            sous_grp = "Restant_Non_Classe_Set4"
            couple = ""
            pole = "HORS_GRILLE"
            statut_lex = "NON_APPLICABLE_SET4"
            ant_lex = ""
            pair_id = ""
            coh = "HORS_GRILLE"

        master_rows.append(
            {
                "id_source_registre": id_src,
                "terme_fr": cr["terme_fr"],
                "terme_fr_norm": t_norm,
                "categorie_grammaticale": cr.get("categorie_grammaticale") or "NOM",
                "registre_lexicon": reg_lex,
                "sur_grille_176": 0,
                "ensemble_principal": cr["ensemble_principal"],
                "sous_categorie": cr["sous_categorie"],
                "couche_z_indicative": cr.get("couche_z_indicative") or "HORS_Z",
                "pole_moteur_ou_centre": cr.get("pole_moteur_ou_centre") or "",
                "regle_appliquee": cr.get("regle_appliquee") or "",
                "statut_traduction": cr.get("statut_traduction") or "",
                "groupe_antagonisme": groupe_ant,
                "type_antagonisme": type_ant,
                "sous_groupe_prototypique": sous_grp,
                "couple_prototypique_176": couple,
                "pole_cote": pole,
                "Z": "",
                "X_crown": "",
                "Y_crown": "",
                "type_geom": "Hors_Grille",
                "subsector_17_v3": "",
                "ancre_176_id": "",
                "ancre_176_label": "",
                "antagoniste_176_id": "",
                "antagoniste_176_label": "",
                "statut_antagonisme_lexical": statut_lex,
                "antagoniste_lexical_fr": ant_lex,
                "pair_id_involutif": pair_id,
                "coherence_groupe_paire_lexicale": coh,
                "sources": cr.get("sources") or "",
                "dima_classe_principale": cr.get("dima_classe_principale") or "",
                "nrc_valence": _fmt(cr.get("nrc_valence")),
                "nrc_arousal": _fmt(cr.get("nrc_arousal")),
                "nrc_dominance": _fmt(cr.get("nrc_dominance")),
                "fancat_valence_mean": _fmt(cr.get("fancat_valence_mean")),
                "fancat_arousal_mean": _fmt(cr.get("fancat_arousal_mean")),
                "termes_en_sources": cr.get("termes_en_sources") or "",
                "_sort_z": 99,
                "_sort_couple": 9999,
                "_sort_pair_id": pair_id,
            }
        )

    master_rows.sort(
        key=lambda r: (
            GROUPE_RANK[r["groupe_antagonisme"]],
            r["_sort_z"],
            r["_sort_couple"],
            r["_sort_pair_id"],
            POLE_ORDER[r["pole_cote"]],
            REGISTRE_ORDER[r["registre_lexicon"]],
            r["terme_fr_norm"],
        )
    )
    for idx, r in enumerate(master_rows, start=1):
        r["id_global"] = f"CARTO_{idx:04d}"

    # Assertions bloquantes d'intégrité
    norms = [r["terme_fr_norm"] for r in master_rows]
    if len(master_rows) != len(set(norms)):
        raise AssertionError("Doublons détectés dans la base réduite unifiée !")
    if sum(1 for r in master_rows if r["sur_grille_176"] == 1) != 176 + len(comp_rows):
        raise AssertionError("Effectif sur_grille_176 != 176 + complement !")
    if sum(1 for r in master_rows if r["registre_lexicon"] == "DISPOSITION_SET4") != 2 * len(set4_pairs):
        raise AssertionError("Effectif DISPOSITION_SET4 != 2 * len(set4_pairs) !")

    # Table unifiée des 169 paires involutives
    all_pairs: list[dict[str, Any]] = []
    for p in comp_pairs:
        all_pairs.append(
            {
                "pair_id_involutif": p["pair_id_involutif"],
                "registre_paire": "AFFECTIF_COMPLEMENT_176",
                "type_paire": p["type_paire"],
                "terme_a": p["terme_a"],
                "categorie_ou_ensemble_a": p["ensemble_a"],
                "ancre_a_label": p["ancre_a_label"],
                "Z_a": int(p["Z_a"]),
                "valence_a": _fmt(p.get("valence_a")),
                "terme_b": p["terme_b"],
                "categorie_ou_ensemble_b": p["ensemble_b"],
                "ancre_b_label": p["ancre_b_label"],
                "Z_b": int(p["Z_b"]),
                "valence_b": _fmt(p.get("valence_b")),
                "type_antagonisme_geometrique": p["type_antagonisme_geometrique"],
                "source_antagonisme": p["source_antagonisme"],
                "delta_valence": _fmt(p.get("delta_valence")),
                "coherence_polarite_vad": p["coherence_polarite_vad"],
            }
        )
    for p in set4_pairs:
        all_pairs.append(
            {
                "pair_id_involutif": p["pair_id_involutif"],
                "registre_paire": "DISPOSITION_SET4",
                "type_paire": "PAIRE_DISPOSITION_SET4",
                "terme_a": p["terme_a"],
                "categorie_ou_ensemble_a": p["sous_categorie_a"],
                "ancre_a_label": "",
                "Z_a": "",
                "valence_a": _fmt(p.get("valence_a")),
                "terme_b": p["terme_b"],
                "categorie_ou_ensemble_b": p["sous_categorie_b"],
                "ancre_b_label": "",
                "Z_b": "",
                "valence_b": _fmt(p.get("valence_b")),
                "type_antagonisme_geometrique": "DISPOSITION_INVOLUTIVE_SET4",
                "source_antagonisme": p["source_antagonisme"],
                "delta_valence": _fmt(p.get("delta_valence")),
                "coherence_polarite_vad": p["coherence_polarite_vad"],
            }
        )
    all_pairs.sort(key=lambda r: (r["registre_paire"], r["type_paire"], r["pair_id_involutif"]))

    # Synthèse catégorielle multi-axes
    synthese_rows: list[dict[str, Any]] = []
    for axe_label, key in (
        ("ensemble_principal", "ensemble_principal"),
        ("registre_lexicon", "registre_lexicon"),
        ("groupe_antagonisme", "groupe_antagonisme"),
        ("sous_groupe_prototypique", "sous_groupe_prototypique"),
    ):
        buckets: dict[str, list[dict[str, Any]]] = {}
        for r in master_rows:
            buckets.setdefault(str(r[key]), []).append(r)
        for mod in sorted(buckets):
            rows_m = buckets[mod]
            on_g = sum(1 for r in rows_m if r["sur_grille_176"] == 1)
            synthese_rows.append(
                {
                    "axe_partition": axe_label,
                    "modalite": mod,
                    "effectif": len(rows_m),
                    "dont_sur_grille_176": on_g,
                    "dont_hors_grille_176": len(rows_m) - on_g,
                }
            )

    return master_rows, corresp_rows, all_pairs, cross_pairs, synthese_rows


# =============================================================================
# 4. ÉCRITURE SQLITE / EXCEL / MARKDOWN
# =============================================================================


def _write_reduced_sqlite(
    db_path: Path,
    master_rows: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    all_pairs: list[dict[str, Any]],
    cross_pairs: list[dict[str, Any]],
    synthese_rows: list[dict[str, Any]],
) -> None:
    tmp = db_path.with_suffix(".sqlite.tmp")
    if tmp.exists():
        tmp.unlink()

    conn = sqlite3.connect(str(tmp))
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            PRAGMA journal_mode=OFF;
            PRAGMA synchronous=OFF;

            CREATE TABLE base_reduite_complete (
                id_global TEXT PRIMARY KEY,
                id_source_registre TEXT UNIQUE NOT NULL,
                terme_fr TEXT NOT NULL,
                terme_fr_norm TEXT UNIQUE NOT NULL,
                categorie_grammaticale TEXT NOT NULL,
                registre_lexicon TEXT NOT NULL,
                sur_grille_176 INTEGER NOT NULL,
                ensemble_principal TEXT NOT NULL,
                sous_categorie TEXT NOT NULL,
                couche_z_indicative TEXT NOT NULL,
                pole_moteur_ou_centre TEXT,
                regle_appliquee TEXT,
                statut_traduction TEXT,
                groupe_antagonisme TEXT NOT NULL,
                type_antagonisme TEXT NOT NULL,
                sous_groupe_prototypique TEXT NOT NULL,
                couple_prototypique_176 TEXT,
                pole_cote TEXT NOT NULL,
                Z INTEGER,
                X_crown INTEGER,
                Y_crown INTEGER,
                type_geom TEXT NOT NULL,
                subsector_17_v3 TEXT,
                ancre_176_id INTEGER,
                ancre_176_label TEXT,
                antagoniste_176_id INTEGER,
                antagoniste_176_label TEXT,
                statut_antagonisme_lexical TEXT NOT NULL,
                antagoniste_lexical_fr TEXT,
                pair_id_involutif TEXT,
                coherence_groupe_paire_lexicale TEXT NOT NULL,
                sources TEXT,
                dima_classe_principale TEXT,
                nrc_valence REAL,
                nrc_arousal REAL,
                nrc_dominance REAL,
                fancat_valence_mean REAL,
                fancat_arousal_mean REAL,
                termes_en_sources TEXT
            );

            CREATE TABLE correspondances_92_prototypes_176 (
                ordre_correspondance INTEGER PRIMARY KEY,
                groupe_antagonisme TEXT NOT NULL,
                sous_groupe_prototypique TEXT NOT NULL,
                Z INTEGER NOT NULL,
                couple_prototypique_176 TEXT NOT NULL,
                id_A INTEGER NOT NULL,
                prototype_A TEXT NOT NULL,
                coord_A TEXT NOT NULL,
                subsector_A TEXT NOT NULL,
                nb_total_A INTEGER NOT NULL,
                nb_complement_A INTEGER NOT NULL,
                termes_complementaires_A TEXT,
                id_B INTEGER NOT NULL,
                prototype_B TEXT NOT NULL,
                coord_B TEXT NOT NULL,
                subsector_B TEXT NOT NULL,
                nb_total_B INTEGER NOT NULL,
                nb_complement_B INTEGER NOT NULL,
                termes_complementaires_B TEXT
            );

            CREATE TABLE paires_antagonismes_involutifs (
                pair_id_involutif TEXT PRIMARY KEY,
                registre_paire TEXT NOT NULL,
                type_paire TEXT NOT NULL,
                terme_a TEXT NOT NULL,
                categorie_ou_ensemble_a TEXT NOT NULL,
                ancre_a_label TEXT,
                Z_a INTEGER,
                valence_a REAL,
                terme_b TEXT NOT NULL,
                categorie_ou_ensemble_b TEXT NOT NULL,
                ancre_b_label TEXT,
                Z_b INTEGER,
                valence_b REAL,
                type_antagonisme_geometrique TEXT NOT NULL,
                source_antagonisme TEXT NOT NULL,
                delta_valence REAL,
                coherence_polarite_vad TEXT NOT NULL
            );

            CREATE TABLE paires_lexicales_croisees_a_arbitrer (
                pair_id_involutif TEXT PRIMARY KEY,
                terme_a TEXT NOT NULL,
                groupe_a TEXT NOT NULL,
                sous_groupe_a TEXT NOT NULL,
                ancre_a_label TEXT NOT NULL,
                Z_a INTEGER NOT NULL,
                valence_a REAL,
                terme_b TEXT NOT NULL,
                groupe_b TEXT NOT NULL,
                sous_groupe_b TEXT NOT NULL,
                ancre_b_label TEXT NOT NULL,
                Z_b INTEGER NOT NULL,
                valence_b REAL,
                source_antagonisme TEXT NOT NULL,
                delta_valence REAL,
                coherence_polarite_vad TEXT NOT NULL
            );

            CREATE TABLE synthese_categorielle (
                axe_partition TEXT NOT NULL,
                modalite TEXT NOT NULL,
                effectif INTEGER NOT NULL,
                dont_sur_grille_176 INTEGER NOT NULL,
                dont_hors_grille_176 INTEGER NOT NULL,
                PRIMARY KEY (axe_partition, modalite)
            );
            """
        )

        int_cols = ("Z", "X_crown", "Y_crown", "ancre_176_id", "antagoniste_176_id")
        float_cols = (
            "nrc_valence",
            "nrc_arousal",
            "nrc_dominance",
            "fancat_valence_mean",
            "fancat_arousal_mean",
        )
        sql_master = []
        for r in master_rows:
            out = {k: r[k] for k in MASTER_REDUCED_FIELDNAMES}
            for k in int_cols:
                out[k] = _num_or_none(out[k], as_int=True)
            for k in float_cols:
                out[k] = _num_or_none(out[k], as_int=False)
            sql_master.append(out)

        cur.executemany(
            f"""
            INSERT INTO base_reduite_complete ({", ".join(MASTER_REDUCED_FIELDNAMES)})
            VALUES ({", ".join(f":{k}" for k in MASTER_REDUCED_FIELDNAMES)})
            """,
            sql_master,
        )

        cur.executemany(
            f"""
            INSERT INTO correspondances_92_prototypes_176 ({", ".join(CORRESP_FIELDNAMES)})
            VALUES ({", ".join(f":{k}" for k in CORRESP_FIELDNAMES)})
            """,
            corresp_rows,
        )

        sql_pairs = []
        for p in all_pairs:
            out = dict(p)
            out["Z_a"] = _num_or_none(out["Z_a"], as_int=True)
            out["Z_b"] = _num_or_none(out["Z_b"], as_int=True)
            for k in ("valence_a", "valence_b", "delta_valence"):
                out[k] = _num_or_none(out[k], as_int=False)
            sql_pairs.append(out)

        cur.executemany(
            f"""
            INSERT INTO paires_antagonismes_involutifs ({", ".join(ALL_PAIRS_FIELDNAMES)})
            VALUES ({", ".join(f":{k}" for k in ALL_PAIRS_FIELDNAMES)})
            """,
            sql_pairs,
        )

        sql_cross = []
        for cp in cross_pairs:
            out = dict(cp)
            out["Z_a"] = _num_or_none(out["Z_a"], as_int=True)
            out["Z_b"] = _num_or_none(out["Z_b"], as_int=True)
            for k in ("valence_a", "valence_b", "delta_valence"):
                out[k] = _num_or_none(out[k], as_int=False)
            sql_cross.append(out)

        cur.executemany(
            f"""
            INSERT INTO paires_lexicales_croisees_a_arbitrer ({", ".join(CROSS_PAIR_FIELDNAMES)})
            VALUES ({", ".join(f":{k}" for k in CROSS_PAIR_FIELDNAMES)})
            """,
            sql_cross,
        )

        cur.executemany(
            f"""
            INSERT INTO synthese_categorielle ({", ".join(SYNTHESE_FIELDNAMES)})
            VALUES ({", ".join(f":{k}" for k in SYNTHESE_FIELDNAMES)})
            """,
            synthese_rows,
        )

        cur.executescript(
            """
            CREATE INDEX idx_brc_ensemble ON base_reduite_complete(ensemble_principal);
            CREATE INDEX idx_brc_groupe ON base_reduite_complete(groupe_antagonisme);
            CREATE INDEX idx_brc_registre ON base_reduite_complete(registre_lexicon);
            CREATE INDEX idx_brc_z ON base_reduite_complete(Z);

            CREATE VIEW v_noyau_grille_176 AS
                SELECT * FROM base_reduite_complete WHERE sur_grille_176 = 1;
            CREATE VIEW v_ensemble_1_moteur_predictif AS
                SELECT * FROM base_reduite_complete WHERE ensemble_principal = '1_AFFECT_MOTEUR_PREDICTIF';
            CREATE VIEW v_ensemble_2_neutralite AS
                SELECT * FROM base_reduite_complete WHERE ensemble_principal = '2_NEUTRALITE';
            CREATE VIEW v_ensemble_3_emotions_sentiments_humeurs AS
                SELECT * FROM base_reduite_complete WHERE ensemble_principal = '3_EMOTION_SENTIMENT_HUMEUR';
            CREATE VIEW v_3a_emotions AS
                SELECT * FROM base_reduite_complete WHERE ensemble_principal = '3_EMOTION_SENTIMENT_HUMEUR' AND sous_categorie = 'EMOTION';
            CREATE VIEW v_3b_sentiments AS
                SELECT * FROM base_reduite_complete WHERE ensemble_principal = '3_EMOTION_SENTIMENT_HUMEUR' AND sous_categorie = 'SENTIMENT';
            CREATE VIEW v_3c_humeurs AS
                SELECT * FROM base_reduite_complete WHERE ensemble_principal = '3_EMOTION_SENTIMENT_HUMEUR' AND sous_categorie = 'HUMEUR';
            CREATE VIEW v_ensemble_4_restant AS
                SELECT * FROM base_reduite_complete WHERE ensemble_principal = '4_RESTANT_NON_CLASSE';
            CREATE VIEW v_groupe_01_auto_dual_centre AS
                SELECT * FROM base_reduite_complete WHERE groupe_antagonisme = '01_AUTO_DUAL_CENTRE';
            CREATE VIEW v_groupe_02_axial AS
                SELECT * FROM base_reduite_complete WHERE groupe_antagonisme = '02_AXIAL_INVERSION_CENTRALE';
            CREATE VIEW v_groupe_03_diagonal AS
                SELECT * FROM base_reduite_complete WHERE groupe_antagonisme = '03_DIAGONAL_INVERSION_CENTRALE';
            CREATE VIEW v_groupe_04_controlateral_td AS
                SELECT * FROM base_reduite_complete WHERE groupe_antagonisme = '04_CONTROLATERAL_DIRECT_Td';
            CREATE VIEW v_groupe_05_controlateral_ti AS
                SELECT * FROM base_reduite_complete WHERE groupe_antagonisme = '05_CONTROLATERAL_INVERSE_Ti';
            CREATE VIEW v_groupe_06_dispositions_set4 AS
                SELECT * FROM base_reduite_complete WHERE groupe_antagonisme = '06_DISPOSITIONS_HORS_GRILLE_176';
            CREATE VIEW v_groupe_07_restant_hors_grille AS
                SELECT * FROM base_reduite_complete WHERE groupe_antagonisme = '07_RESTANT_NON_CLASSE_HORS_GRILLE';
            """
        )
        conn.commit()
    finally:
        conn.close()

    if db_path.exists():
        db_path.unlink()
    tmp.replace(db_path)


def _write_reduced_xlsx(
    xlsx_path: Path,
    master_rows: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    all_pairs: list[dict[str, Any]],
    synthese_rows: list[dict[str, Any]],
) -> None:
    wb = openpyxl.Workbook(write_only=True)
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def _styled_header(ws, cols: list[str]) -> list[WriteOnlyCell]:
        out = []
        for col in cols:
            c = WriteOnlyCell(ws, value=col)
            c.fill = header_fill
            c.font = header_font
            out.append(c)
        return out

    def _sheet(title: str, cols: list[str], rows: list[dict[str, Any]]) -> None:
        ws = wb.create_sheet(title)
        ws.append(_styled_header(ws, cols))
        for r in rows:
            ws.append([r.get(c, "") for c in cols])

    _sheet("00_Synthese_Generale", SYNTHESE_FIELDNAMES, synthese_rows)
    _sheet("01_Base_Complete_2141", MASTER_REDUCED_FIELDNAMES, master_rows)
    _sheet(
        "02_Noyau_Grille_176_677",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["sur_grille_176"] == 1],
    )
    _sheet("03_92_Correspondances_176", CORRESP_FIELDNAMES, corresp_rows)
    _sheet(
        "04_Ens1_Moteur_Predictif",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["ensemble_principal"] == ENSEMBLE_1_MOTEUR],
    )
    _sheet(
        "05_Ens2_Neutralite",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["ensemble_principal"] == ENSEMBLE_2_NEUTRALITE],
    )
    _sheet(
        "06_Ens3_Emotions_Sentiments",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["ensemble_principal"] == ENSEMBLE_3_ESH],
    )
    _sheet(
        "07_G1_Auto_Dual_Centre",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["groupe_antagonisme"] == "01_AUTO_DUAL_CENTRE"],
    )
    _sheet(
        "08_G2_Axial",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["groupe_antagonisme"] == "02_AXIAL_INVERSION_CENTRALE"],
    )
    _sheet(
        "09_G3_Diagonal",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["groupe_antagonisme"] == "03_DIAGONAL_INVERSION_CENTRALE"],
    )
    _sheet(
        "10_G4_Controlateral_Td",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["groupe_antagonisme"] == "04_CONTROLATERAL_DIRECT_Td"],
    )
    _sheet(
        "11_G5_Controlateral_Ti",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["groupe_antagonisme"] == "05_CONTROLATERAL_INVERSE_Ti"],
    )
    _sheet("12_Paires_Involutives_169", ALL_PAIRS_FIELDNAMES, all_pairs)
    _sheet(
        "13_Restant_Set4_1464",
        MASTER_REDUCED_FIELDNAMES,
        [r for r in master_rows if r["sur_grille_176"] == 0],
    )

    tmp = xlsx_path.with_suffix(".xlsx.tmp")
    if tmp.exists():
        tmp.unlink()
    wb.save(tmp)
    if xlsx_path.exists():
        xlsx_path.unlink()
    tmp.replace(xlsx_path)


def _write_readme_md(
    md_path: Path,
    master_rows: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    all_pairs: list[dict[str, Any]],
    cross_pairs: list[dict[str, Any]],
) -> None:
    on_grid = sum(1 for r in master_rows if r["sur_grille_176"] == 1)
    off_grid = len(master_rows) - on_grid
    ens_counts = Counter(r["ensemble_principal"] for r in master_rows)
    reg_counts = Counter(r["registre_lexicon"] for r in master_rows)
    grp_counts = Counter(r["groupe_antagonisme"] for r in master_rows)

    lines = [
        "# CARTOGRAFFECT — Base de Données Complète Réduite et Organisée par Catégories",
        "",
        f"Base maîtresse unique réunissant **{len(master_rows)} noms communs français uniques** "
        f"(**{on_grid}** sur la grille géométrique Lexicon 176 + **{off_grid}** noms communs de l'Ensemble 4 hors grille), "
        "après réduction complète des corpus bruts (suppression des 19 161 termes anglais non traduits et des 34 040 non-noms).",
        "",
        "## 1. Réconciliation des trois partitions exactes (somme = " + str(len(master_rows)) + ")",
        "",
        "### 1.1 Par registre Lexicon 176",
        "",
        "| Registre | Effectif | Rôle |",
        "| :--- | ---: | :--- |",
    ]
    for reg in ("LEXICON_176", "COMPLEMENT_176", "DISPOSITION_SET4", "RESTANT_SET4_HORS_GRILLE"):
        lines.append(f"| `{reg}` | {reg_counts[reg]} | {'Sur grille 176' if reg in ('LEXICON_176', 'COMPLEMENT_176') else 'Hors grille 176 (Ensemble 4)'} |")

    lines.extend(
        [
            "",
            "### 1.2 Par ensemble fonctionnel (`ensemble_principal`)",
            "",
            "| Ensemble | Effectif |",
            "| :--- | ---: |",
        ]
    )
    for k in (
        ENSEMBLE_1_MOTEUR,
        ENSEMBLE_2_NEUTRALITE,
        ENSEMBLE_3_ESH,
        ENSEMBLE_4_RESTANT,
        "LEXICON_176_REFERENCE",
    ):
        lines.append(f"| `{k}` | {ens_counts[k]} |")

    lines.extend(
        [
            "",
            "### 1.3 Par groupe géométrique d'antagonisme (`groupe_antagonisme`)",
            "",
            "| Groupe d'antagonisme | Effectif |",
            "| :--- | ---: |",
        ]
    )
    for grp in sorted(GROUPE_RANK, key=lambda g: GROUPE_RANK[g]):
        lines.append(f"| `{grp}` | {grp_counts[grp]} |")

    lines.extend(
        [
            "",
            "## 2. Livrables du dossier",
            "",
            f"- `CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.sqlite` — Base SQLite relationnelle (**5 tables** : `base_reduite_complete` [{len(master_rows)}], `correspondances_92_prototypes_176` [{len(corresp_rows)}], `paires_antagonismes_involutifs` [{len(all_pairs)}], `paires_lexicales_croisees_a_arbitrer` [{len(cross_pairs)}], `synthese_categorielle` ; et **15 vues SQL** prêtes à requêter).",
            f"- `CARTOGRAFFECT_BASE_REDUITE_COMPLETE_2141.csv` — Table maîtresse à plat ({len(master_rows)} lignes × {len(MASTER_REDUCED_FIELDNAMES)} colonnes, UTF-8 BOM, `;`).",
            f"- `CARTOGRAFFECT_NOYAU_GRILLE_176_677.csv` — Sous-ensemble actif sur la grille Lexicon 176 ({on_grid} lignes × {len(MASTER_REDUCED_FIELDNAMES)} colonnes).",
            "- `CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx` — Classeur Excel à **14 onglets** regroupant synthèse, base complète, ensembles, groupes géométriques et paires involutives.",
            "- `LISEZMOI_BASE_REDUITE_CATEGORIELLE.md` — Ce fichier de documentation.",
        ]
    )
    _write_text_atomic(md_path, "\n".join(lines) + "\n")


# =============================================================================
# 5. POINT D'ENTRÉE PRINCIPAL & CLI
# =============================================================================


def build_reduced_categorical_db(
    raw_dir: Path,
    output_dir: Path | None = None,
    require_raw: bool = False,
    repo_root: Path = REPO_ROOT,
    lex176_ref: list[dict[str, Any]] | None = None,
    comp_rows: list[dict[str, Any]] | None = None,
    comp_pairs: list[dict[str, Any]] | None = None,
    set4_pairs: list[dict[str, Any]] | None = None,
    consolidated_rows: list[dict[str, Any]] | None = None,
) -> int:
    """Construit la base réduite et organisée dans `output_dir` (par défaut `raw_dir/CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE`)."""
    out_dir = output_dir or (raw_dir / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE")

    if (
        lex176_ref is None
        or comp_rows is None
        or comp_pairs is None
        or set4_pairs is None
        or consolidated_rows is None
    ):
        loaded = _load_sources_from_sqlite(raw_dir=raw_dir, repo_root=repo_root)
        if loaded is None:
            print(
                "[SKIP] Bases SQLite sources absentes dans le dossier raw "
                "(cartograffect_raw_consolidee.sqlite / lexicon_complementaire_176.sqlite). "
                "Exécuter d'abord build_consolidated_raw_db.py."
            )
            return 1 if require_raw else 0
        lex176_ref, comp_rows, comp_pairs, set4_pairs, consolidated_rows = loaded

    master_rows, corresp_rows, all_pairs, cross_pairs, synthese_rows = (
        assemble_reduced_categorical_dataset(
            lex176_ref=lex176_ref,
            comp_rows=comp_rows,
            comp_pairs=comp_pairs,
            set4_pairs=set4_pairs,
            consolidated_rows=consolidated_rows,
        )
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_reduced_sqlite(
        out_dir / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.sqlite",
        master_rows=master_rows,
        corresp_rows=corresp_rows,
        all_pairs=all_pairs,
        cross_pairs=cross_pairs,
        synthese_rows=synthese_rows,
    )
    _write_csv_atomic(
        out_dir / "CARTOGRAFFECT_BASE_REDUITE_COMPLETE_2141.csv",
        master_rows,
        MASTER_REDUCED_FIELDNAMES,
    )
    _write_csv_atomic(
        out_dir / "CARTOGRAFFECT_NOYAU_GRILLE_176_677.csv",
        [r for r in master_rows if r["sur_grille_176"] == 1],
        MASTER_REDUCED_FIELDNAMES,
    )
    _write_reduced_xlsx(
        out_dir / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx",
        master_rows=master_rows,
        corresp_rows=corresp_rows,
        all_pairs=all_pairs,
        synthese_rows=synthese_rows,
    )
    _write_readme_md(
        out_dir / "LISEZMOI_BASE_REDUITE_CATEGORIELLE.md",
        master_rows=master_rows,
        corresp_rows=corresp_rows,
        all_pairs=all_pairs,
        cross_pairs=cross_pairs,
    )

    on_grid = sum(1 for r in master_rows if r["sur_grille_176"] == 1)
    print(
        f"[OK] Base de données complète réduite exportée dans {out_dir.name}/ : "
        f"{len(master_rows)} noms communs FR uniques ({on_grid} sur grille 176 + "
        f"{len(master_rows) - on_grid} hors grille) ; {len(all_pairs)} paires involutives."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Génère la base de données complète réduite et organisée par catégories."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=REPO_ROOT / "data" / "raw",
        help="Dossier contenant les bases SQLite consolidée et complémentaire.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Dossier de sortie (par défaut <raw-dir>/CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE).",
    )
    parser.add_argument(
        "--require-raw",
        action="store_true",
        help="Échoue (code 1) au lieu de [SKIP] si les SQLite sources sont absents.",
    )
    args = parser.parse_args(argv)
    return build_reduced_categorical_db(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
        require_raw=args.require_raw,
    )


if __name__ == "__main__":
    raise SystemExit(main())
