#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Classement et export structuré des groupes d'antagonismes et correspondances
prototypiques (677 termes unifiés : 176 Lexicon 176 + 501 Complément, plus
les 35 paires de dispositions hors grille 176).

Arborescence générée dans `--output-dir` (par défaut
`data/raw/groupes_antagonismes_prototypiques/`) :
  - `00_INDEX_GROUPES_ET_CORRESPONDANCES.md`
  - `00_SYNTHESE_677_TOUS_GROUPES.csv`
  - `00_TABLE_CORRESPONDANCES_92_PROTOTYPES_176.csv`
  - `00_PAIRES_LEXICALES_CROISEES_A_ARBITRER.csv`
  - `00_CLASSEUR_GROUPES_PROTOTYPIQUES.xlsx` (9 onglets)
  - `01_AUTO_DUAL_CENTRE_Axe_0_0_Z/`
  - `02_AXIAL_INVERSION_CENTRALE/`
  - `03_DIAGONAL_INVERSION_CENTRALE/`
  - `04_CONTROLATERAL_DIRECT_Td/`
  - `05_CONTROLATERAL_INVERSE_Ti/`
  - `06_DISPOSITIONS_HORS_GRILLE_176/`

Politique FAIR4RS : en l'absence de `lexicon_complementaire_176.sqlite` dans
`--raw-dir`, affiche `[SKIP]` propre (code 0, ou 1 si `--require-raw`).
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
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
    ENSEMBLE_2_NEUTRALITE,
    ENSEMBLE_3_ESH,
    normalize_text,
)

# =============================================================================
# 1. DÉFINITIONS STRUCTURELLES DES GROUPES GÉOMÉTRIQUES & SOUS-GROUPES (OPTION 1A)
# =============================================================================


@dataclass(frozen=True)
class GroupDef:
    type_antagonisme: str
    folder_name: str
    all_csv_name: str
    sheet_name: str
    operator_formula: str
    description: str


@dataclass(frozen=True)
class OppositeSubgroupDef:
    code: str
    type_antagonisme: str
    group_folder: str
    subfolder_name: str
    all_csv_name: str
    pole_a_subsector: str
    pole_a_csv_name: str
    pole_a_label: str
    pole_b_subsector: str
    pole_b_csv_name: str
    pole_b_label: str
    corresp_csv_name: str


GROUP_DEFS: tuple[GroupDef, ...] = (
    GroupDef(
        type_antagonisme="AUTO_DUAL_CENTRE",
        folder_name="01_AUTO_DUAL_CENTRE_Axe_0_0_Z",
        all_csv_name="00_AUTO_DUAL_CENTRE_tous.csv",
        sheet_name="2_Auto_Dual_Centre",
        operator_formula="(0, 0, Z) -> (0, 0, Z)",
        description="Axe central auto-dual (8 strates Z0..Z7 : neutralité pure et opérateurs centraux).",
    ),
    GroupDef(
        type_antagonisme="AXIAL_INVERSION_CENTRALE",
        folder_name="02_AXIAL_INVERSION_CENTRALE",
        all_csv_name="00_AXIAL_INVERSION_CENTRALE_tous.csv",
        sheet_name="3_Axial",
        operator_formula="(X, Y, Z) -> (-X, -Y, Z) sur X=0 ou Y=0",
        description="Axes cardinaux : Joie/Tristesse (0, +/-Y) et Courage/Peur (+/-X, 0).",
    ),
    GroupDef(
        type_antagonisme="DIAGONAL_INVERSION_CENTRALE",
        folder_name="03_DIAGONAL_INVERSION_CENTRALE",
        all_csv_name="00_DIAGONAL_INVERSION_CENTRALE_tous.csv",
        sheet_name="4_Diagonal",
        operator_formula="(X, Y, Z) -> (-X, -Y, Z) sur |X|=|Y|>0",
        description="Diagonales principales : Colère/Calme (-k,+k <-> +k,-k) et Désir/Dégoût (+k,+k <-> -k,-k).",
    ),
    GroupDef(
        type_antagonisme="CONTROLATERAL_DIRECT_Td",
        folder_name="04_CONTROLATERAL_DIRECT_Td",
        all_csv_name="00_CONTROLATERAL_DIRECT_Td_tous.csv",
        sheet_name="5_Controlateral_Td",
        operator_formula="(X, Y, Z) -> (Y, X, Z) avec X*Y < 0 (Q2 <-> Q4)",
        description="Symétrie controlatérale directe entre Q2 (-,+) et Q4 (+,-).",
    ),
    GroupDef(
        type_antagonisme="CONTROLATERAL_INVERSE_Ti",
        folder_name="05_CONTROLATERAL_INVERSE_Ti",
        all_csv_name="00_CONTROLATERAL_INVERSE_Ti_tous.csv",
        sheet_name="6_Controlateral_Ti",
        operator_formula="(X, Y, Z) -> (-Y, -X, Z) avec X*Y > 0 (Q1 <-> Q3)",
        description="Symétrie controlatérale inverse entre Q1 (+,+) et Q3 (-,-).",
    ),
)

GROUP_BY_TYPE: dict[str, GroupDef] = {g.type_antagonisme: g for g in GROUP_DEFS}

CENTRAL_STRATA_FILES: dict[int, tuple[str, str]] = {
    0: ("Z0_Point_de_Veille.csv", "Point de Veille (auto-dual)"),
    1: ("Z1_Surprise.csv", "Surprise (auto-dual)"),
    2: ("Z2_Anticipation.csv", "Anticipation (auto-dual)"),
    3: ("Z3_Emoi.csv", "Émoi (auto-dual)"),
    4: ("Z4_Reserve.csv", "Réserve (auto-dual)"),
    5: ("Z5_Recul.csv", "Recul (auto-dual)"),
    6: ("Z6_Saisissement.csv", "Saisissement (auto-dual)"),
    7: ("Z7_Suspension.csv", "Suspension (auto-dual)"),
}

OPPOSITE_SUBGROUP_DEFS: tuple[OppositeSubgroupDef, ...] = (
    OppositeSubgroupDef(
        code="Joie_vs_Tristesse",
        type_antagonisme="AXIAL_INVERSION_CENTRALE",
        group_folder="02_AXIAL_INVERSION_CENTRALE",
        subfolder_name="01_Joie_vs_Tristesse",
        all_csv_name="00_Joie_vs_Tristesse_tous.csv",
        pole_a_subsector="axialControlPos",
        pole_a_csv_name="A_Pole_Joie_ControlPos.csv",
        pole_a_label="Pôle Joie (axialControlPos, X=0, Y>0)",
        pole_b_subsector="axialControlNeg",
        pole_b_csv_name="B_Pole_Tristesse_ControlNeg.csv",
        pole_b_label="Pôle Tristesse (axialControlNeg, X=0, Y<0)",
        corresp_csv_name="correspondances_par_strate_Z2_Z7.csv",
    ),
    OppositeSubgroupDef(
        code="Courage_vs_Peur",
        type_antagonisme="AXIAL_INVERSION_CENTRALE",
        group_folder="02_AXIAL_INVERSION_CENTRALE",
        subfolder_name="02_Courage_vs_Peur",
        all_csv_name="00_Courage_vs_Peur_tous.csv",
        pole_a_subsector="axialExpectationPos",
        pole_a_csv_name="A_Pole_Courage_ExpectPos.csv",
        pole_a_label="Pôle Courage (axialExpectationPos, X>0, Y=0)",
        pole_b_subsector="axialExpectationNeg",
        pole_b_csv_name="B_Pole_Peur_ExpectNeg.csv",
        pole_b_label="Pôle Peur (axialExpectationNeg, X<0, Y=0)",
        corresp_csv_name="correspondances_par_strate_Z2_Z7.csv",
    ),
    OppositeSubgroupDef(
        code="Colere_vs_Calme",
        type_antagonisme="DIAGONAL_INVERSION_CENTRALE",
        group_folder="03_DIAGONAL_INVERSION_CENTRALE",
        subfolder_name="01_Colere_vs_Calme",
        all_csv_name="00_Colere_vs_Calme_tous.csv",
        pole_a_subsector="diagonalAgenticConfront",
        pole_a_csv_name="A_Pole_Colere_Confrontation.csv",
        pole_a_label="Pôle Colère / Confrontation (diagonalAgenticConfront, -k,+k)",
        pole_b_subsector="diagonalAccommodation",
        pole_b_csv_name="B_Pole_Calme_Accommodation.csv",
        pole_b_label="Pôle Calme / Accommodation (diagonalAccommodation, +k,-k)",
        corresp_csv_name="correspondances_par_strate_Z2_Z7.csv",
    ),
    OppositeSubgroupDef(
        code="Desir_vs_Degout",
        type_antagonisme="DIAGONAL_INVERSION_CENTRALE",
        group_folder="03_DIAGONAL_INVERSION_CENTRALE",
        subfolder_name="02_Desir_vs_Degout",
        all_csv_name="00_Desir_vs_Degout_tous.csv",
        pole_a_subsector="diagonalSynergyPos",
        pole_a_csv_name="A_Pole_Desir_SynergiePos.csv",
        pole_a_label="Pôle Désir / Synergie positive (diagonalSynergyPos, +k,+k)",
        pole_b_subsector="diagonalSynergyNeg",
        pole_b_csv_name="B_Pole_Degout_SynergieNeg.csv",
        pole_b_label="Pôle Dégoût / Synergie négative (diagonalSynergyNeg, -k,-k)",
        corresp_csv_name="correspondances_par_strate_Z2_Z7.csv",
    ),
    OppositeSubgroupDef(
        code="Affrontement_Q2_vs_Accommodation_Receptive_Q4",
        type_antagonisme="CONTROLATERAL_DIRECT_Td",
        group_folder="04_CONTROLATERAL_DIRECT_Td",
        subfolder_name="01_Affrontement_Q2_vs_Accommodation_Receptive_Q4",
        all_csv_name="00_Affrontement_vs_Accommodation_Receptive_tous.csv",
        pole_a_subsector="lateralAgenticConfront",
        pole_a_csv_name="A_Affrontement_Agentique_Q2.csv",
        pole_a_label="Pôle Affrontement agentique Q2 (lateralAgenticConfront)",
        pole_b_subsector="lateralReceptiveAccomm",
        pole_b_csv_name="B_Accommodation_Receptive_Q4.csv",
        pole_b_label="Pôle Accommodation réceptive Q4 (lateralReceptiveAccomm)",
        corresp_csv_name="correspondances_par_strate_Z3_Z7.csv",
    ),
    OppositeSubgroupDef(
        code="Contestation_Alerte_Q2_vs_Accommodation_Secondaire_Q4",
        type_antagonisme="CONTROLATERAL_DIRECT_Td",
        group_folder="04_CONTROLATERAL_DIRECT_Td",
        subfolder_name="02_Contestation_Alerte_Q2_vs_Accommodation_Secondaire_Q4",
        all_csv_name="00_Contestation_Alerte_vs_Accommodation_Secondaire_tous.csv",
        pole_a_subsector="lateralActiveContest",
        pole_a_csv_name="A_Contestation_Alerte_Q2.csv",
        pole_a_label="Pôle Contestation & alerte Q2 (lateralActiveContest)",
        pole_b_subsector="lateralSecondaryAccomm",
        pole_b_csv_name="B_Accommodation_Secondaire_Q4.csv",
        pole_b_label="Pôle Accommodation secondaire Q4 (lateralSecondaryAccomm)",
        corresp_csv_name="correspondances_par_strate_Z3_Z7.csv",
    ),
    OppositeSubgroupDef(
        code="Synergie_Approche_Q1_vs_Fermeture_Epistemique_Q3",
        type_antagonisme="CONTROLATERAL_INVERSE_Ti",
        group_folder="05_CONTROLATERAL_INVERSE_Ti",
        subfolder_name="01_Synergie_Approche_Q1_vs_Fermeture_Epistemique_Q3",
        all_csv_name="00_Synergie_Approche_vs_Fermeture_Epistemique_tous.csv",
        pole_a_subsector="lateralApproachSynergy",
        pole_a_csv_name="A_Synergie_Approche_Q1.csv",
        pole_a_label="Pôle Synergie d'approche Q1 (lateralApproachSynergy)",
        pole_b_subsector="lateralEpistemicClosure",
        pole_b_csv_name="B_Fermeture_Epistemique_Q3.csv",
        pole_b_label="Pôle Fermeture épistémique Q3 (lateralEpistemicClosure)",
        corresp_csv_name="correspondances_par_strate_Z3_Z7.csv",
    ),
    OppositeSubgroupDef(
        code="Maitrise_Epistemique_Q1_vs_Detresse_Aversive_Q3",
        type_antagonisme="CONTROLATERAL_INVERSE_Ti",
        group_folder="05_CONTROLATERAL_INVERSE_Ti",
        subfolder_name="02_Maitrise_Epistemique_Q1_vs_Detresse_Aversive_Q3",
        all_csv_name="00_Maitrise_Epistemique_vs_Detresse_Aversive_tous.csv",
        pole_a_subsector="lateralEpistemicMastery",
        pole_a_csv_name="A_Maitrise_Epistemique_Q1.csv",
        pole_a_label="Pôle Maîtrise épistémique Q1 (lateralEpistemicMastery)",
        pole_b_subsector="lateralAversiveDistress",
        pole_b_csv_name="B_Detresse_Aversive_Q3.csv",
        pole_b_label="Pôle Détresse aversive Q3 (lateralAversiveDistress)",
        corresp_csv_name="correspondances_par_strate_Z3_Z7.csv",
    ),
)

SUBSECTOR_TO_SUBGROUP_POLE: dict[str, tuple[str, str, OppositeSubgroupDef | None]] = {
    "centralOperator": ("Centre_Axe_0_0_Z", "CENTRE", None),
}
for _sg in OPPOSITE_SUBGROUP_DEFS:
    SUBSECTOR_TO_SUBGROUP_POLE[_sg.pole_a_subsector] = (_sg.code, "POLE_A", _sg)
    SUBSECTOR_TO_SUBGROUP_POLE[_sg.pole_b_subsector] = (_sg.code, "POLE_B", _sg)

UNIFIED_FIELDNAMES = [
    "id_unifie",
    "source_registre",
    "groupe_antagonisme",
    "sous_groupe_prototypique",
    "couple_prototypique_176",
    "pole_cote",
    "Z",
    "X_crown",
    "Y_crown",
    "type_geom",
    "subsector_17_v3",
    "terme_fr",
    "terme_fr_norm",
    "ensemble_principal",
    "sous_categorie",
    "ancre_176_id",
    "ancre_176_label",
    "antagoniste_176_id",
    "antagoniste_176_label",
    "statut_antagonisme_lexical",
    "antagoniste_lexical_fr",
    "pair_id_involutif",
    "coherence_groupe_paire_lexicale",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "sources",
    "dima_classe_principale",
]

CORRESP_FIELDNAMES = [
    "ordre_correspondance",
    "groupe_antagonisme",
    "sous_groupe_prototypique",
    "Z",
    "couple_prototypique_176",
    "id_A",
    "prototype_A",
    "coord_A",
    "subsector_A",
    "nb_total_A",
    "nb_complement_A",
    "termes_complementaires_A",
    "id_B",
    "prototype_B",
    "coord_B",
    "subsector_B",
    "nb_total_B",
    "nb_complement_B",
    "termes_complementaires_B",
]

CENTRAL_CORRESP_FIELDNAMES = [
    "Z",
    "id_centre_176",
    "prototype_centre_176",
    "coord",
    "nb_total",
    "nb_lexicon_176",
    "nb_neutralite_set2",
    "nb_emotions_centrales_set3",
    "nb_autres",
    "termes_neutralite_set2",
    "termes_emotions_centrales_set3",
    "termes_autres",
]

CROSS_PAIR_FIELDNAMES = [
    "pair_id_involutif",
    "terme_a",
    "groupe_a",
    "sous_groupe_a",
    "ancre_a_label",
    "Z_a",
    "valence_a",
    "terme_b",
    "groupe_b",
    "sous_groupe_b",
    "ancre_b_label",
    "Z_b",
    "valence_b",
    "source_antagonisme",
    "delta_valence",
    "coherence_polarite_vad",
]

SET4_PAIR_FIELDNAMES = [
    "pair_id_involutif",
    "terme_a",
    "sous_categorie_a",
    "valence_a",
    "terme_b",
    "sous_categorie_b",
    "valence_b",
    "source_antagonisme",
    "delta_valence",
    "coherence_polarite_vad",
]


# =============================================================================
# 2. UTILITAIRES ATOMIQUES & NORMALISATION
# =============================================================================


def _write_csv_atomic(
    path: Path,
    rows: list[dict[str, Any]],
    fieldnames: list[str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.tmp")
    if tmp.exists():
        tmp.unlink()
    with tmp.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=fieldnames,
            delimiter=";",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)
    if path.exists():
        path.unlink()
    tmp.replace(path)


def _write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    if tmp.exists():
        tmp.unlink()
    tmp.write_text(content, encoding="utf-8")
    if path.exists():
        path.unlink()
    tmp.replace(path)


def _normalize_lex176_row(raw: dict[str, Any]) -> dict[str, Any]:
    """Unifie les clés issues de `load_lexicon176()` (en mémoire) et de SQLite."""
    id_int = int(raw["id_int"] if "id_int" in raw else raw["id"])
    z_int = int(raw["Z_int"] if "Z_int" in raw else raw["Z"])
    x_int = int(raw["X_int"] if "X_int" in raw else raw["X_crown"])
    y_int = int(raw["Y_int"] if "Y_int" in raw else raw["Y_crown"])
    ant_id_int = int(
        raw["antagonist_id_int"] if "antagonist_id_int" in raw else raw["antagonist_id"]
    )
    label_fr = str(raw["label_fr"])
    return {
        "id_int": id_int,
        "Z_int": z_int,
        "X_int": x_int,
        "Y_int": y_int,
        "antagonist_id_int": ant_id_int,
        "antagonist_label": str(raw["antagonist_label"]),
        "label_fr": label_fr,
        "label_norm": str(raw.get("label_norm") or normalize_text(label_fr)),
        "layer_scope": str(raw["layer_scope"]),
        "type_geom": str(raw["type_geom"]),
        "subsector_17_v3": str(raw["subsector_17_v3"]),
        "type_antagonisme": str(raw["type_antagonisme"]),
    }


def _fmt_val(v: Any) -> Any:
    return "" if v is None else v


def _build_prototype_couples(
    lex176_normed: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[int, tuple[int, str]]]:
    """
    Regroupe les 176 emplacements du Lexicon 176 en 92 correspondances uniques :
      - 8 opérateurs centraux auto-duaux `(0,0,Z)`
      - 84 couples d'opposés `prototype_A <-> prototype_B` (A dans POLE_A, B dans POLE_B)
    Retourne `(couples_list, slot_info_by_lex176_id)`.
    """
    by_id = {item["id_int"]: item for item in lex176_normed}
    group_rank = {g.type_antagonisme: i for i, g in enumerate(GROUP_DEFS)}
    subgroup_rank = {"Centre_Axe_0_0_Z": 0}
    for i, sg in enumerate(OPPOSITE_SUBGROUP_DEFS, start=1):
        subgroup_rank[sg.code] = i

    seen_ids: set[int] = set()
    couples: list[dict[str, Any]] = []

    for item in lex176_normed:
        lid = item["id_int"]
        if lid in seen_ids:
            continue
        ant_id = item["antagonist_id_int"]
        ant = by_id[ant_id]
        sub_code, pole, _ = SUBSECTOR_TO_SUBGROUP_POLE[item["subsector_17_v3"]]

        if pole == "CENTRE":
            seen_ids.add(lid)
            couples.append(
                {
                    "groupe_antagonisme": item["type_antagonisme"],
                    "sous_groupe_prototypique": sub_code,
                    "Z": item["Z_int"],
                    "couple_prototypique_176": f"{item['label_fr']} (auto-dual)",
                    "item_A": item,
                    "item_B": item,
                    "is_centre": True,
                }
            )
            continue

        if pole == "POLE_A":
            item_a, item_b = item, ant
        else:
            item_a, item_b = ant, item

        sub_b, pole_b, _ = SUBSECTOR_TO_SUBGROUP_POLE[item_b["subsector_17_v3"]]
        if sub_b != sub_code or pole_b != "POLE_B":
            raise AssertionError(
                f"Rupture de polarité 176 entre {item_a['label_fr']!r} et {item_b['label_fr']!r}"
            )
        seen_ids.add(item_a["id_int"])
        seen_ids.add(item_b["id_int"])
        couples.append(
            {
                "groupe_antagonisme": item_a["type_antagonisme"],
                "sous_groupe_prototypique": sub_code,
                "Z": item_a["Z_int"],
                "couple_prototypique_176": f"{item_a['label_fr']} ↔ {item_b['label_fr']}",
                "item_A": item_a,
                "item_B": item_b,
                "is_centre": False,
            }
        )

    couples.sort(
        key=lambda c: (
            group_rank[c["groupe_antagonisme"]],
            subgroup_rank[c["sous_groupe_prototypique"]],
            c["Z"],
            c["item_A"]["id_int"],
        )
    )

    slot_info_by_id: dict[int, tuple[int, str]] = {}
    for idx, c in enumerate(couples, start=1):
        c["ordre_correspondance"] = idx
        slot_info_by_id[c["item_A"]["id_int"]] = (idx, c["couple_prototypique_176"])
        slot_info_by_id[c["item_B"]["id_int"]] = (idx, c["couple_prototypique_176"])

    return couples, slot_info_by_id


def _load_from_sqlite(
    raw_dir: Path,
    repo_root: Path,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
] | None:
    comp_db = raw_dir / "lexicon_complementaire_176.sqlite"
    if not comp_db.is_file():
        return None

    conn = sqlite3.connect(str(comp_db))
    conn.row_factory = sqlite3.Row
    try:
        lex176_ref = [
            dict(r)
            for r in conn.execute("SELECT * FROM lexicon_176_reference ORDER BY id").fetchall()
        ]
        comp_rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM lexicon_complementaire_termes ORDER BY id_comp").fetchall()
        ]
        comp_pairs = [
            dict(r)
            for r in conn.execute("SELECT * FROM paires_antagonismes_involutifs ORDER BY pair_id_involutif").fetchall()
        ]
        set4_pairs = [
            dict(r)
            for r in conn.execute("SELECT * FROM antagonismes_set4_dispositions ORDER BY pair_id_involutif").fetchall()
        ]
    finally:
        conn.close()

    consolidated_rows: list[dict[str, Any]] = []
    main_db = raw_dir / "cartograffect_raw_consolidee.sqlite"
    if main_db.is_file():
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

    if not lex176_ref:
        lex176_ref, _, _ = load_lexicon176(repo_root)

    return lex176_ref, comp_rows, comp_pairs, set4_pairs, consolidated_rows


# =============================================================================
# 3. ASSEMBLAGE DES 677 TERMES UNIFIÉS & TABLES DE CORRESPONDANCE
# =============================================================================


def build_unified_rows_and_tables(
    lex176_ref: list[dict[str, Any]],
    comp_rows: list[dict[str, Any]],
    comp_pairs: list[dict[str, Any]],
    consolidated_rows: list[dict[str, Any]] | None = None,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """
    Construit la table unifiée des 677 termes, la table des 92 correspondances 176,
    la table de synthèse centrale Z0..Z7 et les paires lexicales croisées.
    """
    lex176_normed = [_normalize_lex176_row(r) for r in lex176_ref]
    couples, slot_info_by_id = _build_prototype_couples(lex176_normed)

    cons_by_norm: dict[str, dict[str, Any]] = {}
    for cr in consolidated_rows or []:
        t = cr.get("terme_fr_norm") or ""
        if t:
            cons_by_norm[t] = cr

    unified: list[dict[str, Any]] = []

    # 176 entrées Lexicon 176
    for item in lex176_normed:
        lid = item["id_int"]
        ordre_c, couple_lbl = slot_info_by_id[lid]
        sub_code, pole, _ = SUBSECTOR_TO_SUBGROUP_POLE[item["subsector_17_v3"]]
        cr = cons_by_norm.get(item["label_norm"], {})
        is_centre = pole == "CENTRE"
        unified.append(
            {
                "id_unifie": f"L176_{lid:04d}",
                "source_registre": "LEXICON_176",
                "groupe_antagonisme": item["type_antagonisme"],
                "sous_groupe_prototypique": sub_code,
                "couple_prototypique_176": couple_lbl,
                "pole_cote": pole,
                "Z": item["Z_int"],
                "X_crown": item["X_int"],
                "Y_crown": item["Y_int"],
                "type_geom": item["type_geom"],
                "subsector_17_v3": item["subsector_17_v3"],
                "terme_fr": item["label_fr"],
                "terme_fr_norm": item["label_norm"],
                "ensemble_principal": cr.get("ensemble_principal") or "LEXICON_176_REFERENCE",
                "sous_categorie": cr.get("sous_categorie") or item["layer_scope"],
                "ancre_176_id": lid,
                "ancre_176_label": item["label_fr"],
                "antagoniste_176_id": item["antagonist_id_int"],
                "antagoniste_176_label": item["antagonist_label"],
                "statut_antagonisme_lexical": "AUTO_DUAL_CENTRE" if is_centre else "LEXICON_176_EXACT",
                "antagoniste_lexical_fr": normalize_text(item["antagonist_label"]),
                "pair_id_involutif": f"L176_{min(lid, item['antagonist_id_int']):03d}",
                "coherence_groupe_paire_lexicale": "AUTO_DUAL_CENTRE" if is_centre else "COHERENT_LEXICON_176",
                "nrc_valence": _fmt_val(cr.get("nrc_valence")),
                "nrc_arousal": _fmt_val(cr.get("nrc_arousal")),
                "nrc_dominance": _fmt_val(cr.get("nrc_dominance")),
                "fancat_valence_mean": _fmt_val(cr.get("fancat_valence_mean")),
                "fancat_arousal_mean": _fmt_val(cr.get("fancat_arousal_mean")),
                "sources": cr.get("sources") or "Lexicon_176",
                "dima_classe_principale": cr.get("dima_classe_principale") or "",
                "_ordre_couple": ordre_c,
            }
        )

    # Noms communs complémentaires
    for row in comp_rows:
        anc_id = int(row["ancre_176_id"])
        ordre_c, couple_lbl = slot_info_by_id[anc_id]
        sub_code, pole, _ = SUBSECTOR_TO_SUBGROUP_POLE[row["subsector_17_v3"]]
        unified.append(
            {
                "id_unifie": row["id_comp"],
                "source_registre": "COMPLEMENT_176",
                "groupe_antagonisme": row["type_antagonisme"],
                "sous_groupe_prototypique": sub_code,
                "couple_prototypique_176": couple_lbl,
                "pole_cote": pole,
                "Z": int(row["Z_ancre"]),
                "X_crown": int(row["X_crown"]),
                "Y_crown": int(row["Y_crown"]),
                "type_geom": row["type_geom_ancre"],
                "subsector_17_v3": row["subsector_17_v3"],
                "terme_fr": row["terme_fr"],
                "terme_fr_norm": row["terme_fr_norm"],
                "ensemble_principal": row["ensemble_principal"],
                "sous_categorie": row["sous_categorie"],
                "ancre_176_id": anc_id,
                "ancre_176_label": row["ancre_176_label"],
                "antagoniste_176_id": int(row["antagoniste_176_id"]),
                "antagoniste_176_label": row["antagoniste_176_label"],
                "statut_antagonisme_lexical": row["statut_antagonisme_lexical"],
                "antagoniste_lexical_fr": row.get("antagoniste_lexical_fr") or "",
                "pair_id_involutif": row.get("pair_id_involutif") or "",
                "coherence_groupe_paire_lexicale": "",
                "nrc_valence": _fmt_val(row.get("nrc_valence")),
                "nrc_arousal": _fmt_val(row.get("nrc_arousal")),
                "nrc_dominance": _fmt_val(row.get("nrc_dominance")),
                "fancat_valence_mean": _fmt_val(row.get("fancat_valence_mean")),
                "fancat_arousal_mean": _fmt_val(row.get("fancat_arousal_mean")),
                "sources": row.get("sources") or "",
                "dima_classe_principale": row.get("dima_classe_principale") or "",
                "_ordre_couple": ordre_c,
            }
        )

    by_norm = {r["terme_fr_norm"]: r for r in unified}

    # Cohérence de groupe sur les paires lexicales du complément
    for r in unified:
        if r["source_registre"] == "LEXICON_176":
            continue
        st = r["statut_antagonisme_lexical"]
        if st == "AUTO_DUAL_CENTRE":
            r["coherence_groupe_paire_lexicale"] = "AUTO_DUAL_CENTRE"
        elif st == "PAIRE_INVOLUTIVE_EXACTE":
            partner = by_norm[r["antagoniste_lexical_fr"]]
            if (
                partner["sous_groupe_prototypique"] == r["sous_groupe_prototypique"]
                and partner["pole_cote"] != r["pole_cote"]
            ):
                r["coherence_groupe_paire_lexicale"] = "COHERENT_MEME_SOUS_GROUPE"
            elif partner["groupe_antagonisme"] == r["groupe_antagonisme"]:
                r["coherence_groupe_paire_lexicale"] = "COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG"
            else:
                r["coherence_groupe_paire_lexicale"] = "CROISEMENT_INTER_GROUPES_A_ARBITRER"
        else:
            r["coherence_groupe_paire_lexicale"] = "SANS_PAIRE_1A1_COMPLEMENT"

    pole_order = {"CENTRE": 0, "POLE_A": 1, "POLE_B": 2}
    source_order = {"LEXICON_176": 0, "COMPLEMENT_176": 1}
    unified.sort(
        key=lambda r: (
            r["Z"],
            r["_ordre_couple"],
            pole_order[r["pole_cote"]],
            source_order[r["source_registre"]],
            r["terme_fr_norm"],
        )
    )

    # Indexation des termes complémentaires par ancre_176_id
    comp_by_anchor: dict[int, list[str]] = defaultdict(list)
    total_by_anchor: dict[int, int] = Counter()
    for r in unified:
        aid = int(r["ancre_176_id"])
        total_by_anchor[aid] += 1
        if r["source_registre"] == "COMPLEMENT_176":
            comp_by_anchor[aid].append(r["terme_fr"])

    # Table des 92 correspondances (8 centres + 84 couples d'opposés)
    corresp_rows: list[dict[str, Any]] = []
    for c in couples:
        ia = c["item_A"]
        ib = c["item_B"]
        comp_a = sorted(comp_by_anchor.get(ia["id_int"], []), key=normalize_text)
        comp_b = sorted(comp_by_anchor.get(ib["id_int"], []), key=normalize_text)
        is_c = c["is_centre"]
        corresp_rows.append(
            {
                "ordre_correspondance": c["ordre_correspondance"],
                "groupe_antagonisme": c["groupe_antagonisme"],
                "sous_groupe_prototypique": c["sous_groupe_prototypique"],
                "Z": c["Z"],
                "couple_prototypique_176": c["couple_prototypique_176"],
                "id_A": ia["id_int"],
                "prototype_A": ia["label_fr"],
                "coord_A": f"({ia['X_int']},{ia['Y_int']},{ia['Z_int']})",
                "subsector_A": ia["subsector_17_v3"],
                "nb_total_A": total_by_anchor[ia["id_int"]],
                "nb_complement_A": len(comp_a),
                "termes_complementaires_A": " | ".join(comp_a),
                "id_B": ib["id_int"],
                "prototype_B": ib["label_fr"],
                "coord_B": f"({ib['X_int']},{ib['Y_int']},{ib['Z_int']})",
                "subsector_B": ib["subsector_17_v3"],
                "nb_total_B": total_by_anchor[ib["id_int"]],
                "nb_complement_B": len(comp_b),
                "termes_complementaires_B": "(auto-dual)" if is_c else " | ".join(comp_b),
            }
        )

    # Table centrale Z0..Z7
    central_rows = [r for r in unified if r["groupe_antagonisme"] == "AUTO_DUAL_CENTRE"]
    central_corresp_rows: list[dict[str, Any]] = []
    for z in range(8):
        c_match = [c for c in couples if c["is_centre"] and c["Z"] == z][0]["item_A"]
        z_rows = [r for r in central_rows if r["Z"] == z]
        l176_n = sum(1 for r in z_rows if r["source_registre"] == "LEXICON_176")
        neut = sorted(
            [r["terme_fr"] for r in z_rows if r["source_registre"] == "COMPLEMENT_176" and r["ensemble_principal"] == ENSEMBLE_2_NEUTRALITE],
            key=normalize_text,
        )
        emo = sorted(
            [r["terme_fr"] for r in z_rows if r["source_registre"] == "COMPLEMENT_176" and r["ensemble_principal"] == ENSEMBLE_3_ESH],
            key=normalize_text,
        )
        oth = sorted(
            [
                r["terme_fr"]
                for r in z_rows
                if r["source_registre"] == "COMPLEMENT_176"
                and r["ensemble_principal"] not in (ENSEMBLE_2_NEUTRALITE, ENSEMBLE_3_ESH)
            ],
            key=normalize_text,
        )
        central_corresp_rows.append(
            {
                "Z": z,
                "id_centre_176": c_match["id_int"],
                "prototype_centre_176": c_match["label_fr"],
                "coord": f"(0,0,{z})",
                "nb_total": len(z_rows),
                "nb_lexicon_176": l176_n,
                "nb_neutralite_set2": len(neut),
                "nb_emotions_centrales_set3": len(emo),
                "nb_autres": len(oth),
                "termes_neutralite_set2": " | ".join(neut),
                "termes_emotions_centrales_set3": " | ".join(emo),
                "termes_autres": " | ".join(oth),
            }
        )

    # Paires lexicales croisant deux groupes géométriques
    cross_pairs: list[dict[str, Any]] = []
    for p in comp_pairs:
        if p.get("type_paire") != "PAIRE_1A1":
            continue
        ra = by_norm[p["terme_a"]]
        rb = by_norm[p["terme_b"]]
        if ra["groupe_antagonisme"] != rb["groupe_antagonisme"]:
            cross_pairs.append(
                {
                    "pair_id_involutif": p["pair_id_involutif"],
                    "terme_a": p["terme_a"],
                    "groupe_a": ra["groupe_antagonisme"],
                    "sous_groupe_a": ra["sous_groupe_prototypique"],
                    "ancre_a_label": p["ancre_a_label"],
                    "Z_a": p["Z_a"],
                    "valence_a": _fmt_val(p.get("valence_a")),
                    "terme_b": p["terme_b"],
                    "groupe_b": rb["groupe_antagonisme"],
                    "sous_groupe_b": rb["sous_groupe_prototypique"],
                    "ancre_b_label": p["ancre_b_label"],
                    "Z_b": p["Z_b"],
                    "valence_b": _fmt_val(p.get("valence_b")),
                    "source_antagonisme": p["source_antagonisme"],
                    "delta_valence": _fmt_val(p.get("delta_valence")),
                    "coherence_polarite_vad": p["coherence_polarite_vad"],
                }
            )
    cross_pairs.sort(key=lambda r: r["pair_id_involutif"])

    return unified, corresp_rows, central_corresp_rows, cross_pairs, couples


# =============================================================================
# 4. ÉCRITURE DU CLASSEUR EXCEL & INDEX MARKDOWN
# =============================================================================


def _write_groups_xlsx(
    xlsx_path: Path,
    unified: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    cross_pairs: list[dict[str, Any]],
    set4_pairs: list[dict[str, Any]],
) -> None:
    wb = openpyxl.Workbook(write_only=True)
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def _styled_header(ws, cols: list[str]) -> list[WriteOnlyCell]:
        cells = []
        for col in cols:
            c = WriteOnlyCell(ws, value=col)
            c.fill = header_fill
            c.font = header_font
            cells.append(c)
        return cells

    ws_idx = wb.create_sheet("0_Index_Synthese")
    ws_idx.append(
        _styled_header(
            ws_idx,
            ["Groupe géométrique", "Sous-groupe prototypique", "Lexicon 176", "Complément", "Total unifié"],
        )
    )
    by_g_sg: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in unified:
        by_g_sg[(r["groupe_antagonisme"], r["sous_groupe_prototypique"])].append(r)

    for g in GROUP_DEFS:
        g_rows = [r for r in unified if r["groupe_antagonisme"] == g.type_antagonisme]
        g_l176 = sum(1 for r in g_rows if r["source_registre"] == "LEXICON_176")
        g_comp = len(g_rows) - g_l176
        ws_idx.append([g.type_antagonisme, "(TOTAL GROUPE)", g_l176, g_comp, len(g_rows)])
        if g.type_antagonisme == "AUTO_DUAL_CENTRE":
            s_rows = by_g_sg[(g.type_antagonisme, "Centre_Axe_0_0_Z")]
            s_l176 = sum(1 for r in s_rows if r["source_registre"] == "LEXICON_176")
            ws_idx.append([g.type_antagonisme, "Centre_Axe_0_0_Z", s_l176, len(s_rows) - s_l176, len(s_rows)])
        else:
            for sg in OPPOSITE_SUBGROUP_DEFS:
                if sg.type_antagonisme != g.type_antagonisme:
                    continue
                s_rows = by_g_sg[(g.type_antagonisme, sg.code)]
                s_l176 = sum(1 for r in s_rows if r["source_registre"] == "LEXICON_176")
                ws_idx.append([g.type_antagonisme, sg.code, s_l176, len(s_rows) - s_l176, len(s_rows)])

    tot_l176 = sum(1 for r in unified if r["source_registre"] == "LEXICON_176")
    ws_idx.append(["TOTAL_UNIFIE", "Tous groupes 01..05", tot_l176, len(unified) - tot_l176, len(unified)])
    ws_idx.append(["HORS_GRILLE_176", "Dispositions Set 4 (paires)", 0, 2 * len(set4_pairs), 2 * len(set4_pairs)])

    def _sheet(title: str, cols: list[str], rows: list[dict[str, Any]]) -> None:
        ws = wb.create_sheet(title)
        ws.append(_styled_header(ws, cols))
        for r in rows:
            ws.append([r.get(c, "") for c in cols])

    _sheet("1_92_Correspondances_176", CORRESP_FIELDNAMES, corresp_rows)
    for g in GROUP_DEFS:
        _sheet(
            g.sheet_name,
            UNIFIED_FIELDNAMES,
            [r for r in unified if r["groupe_antagonisme"] == g.type_antagonisme],
        )
    _sheet("7_Paires_Croisees_A_Arbitrer", CROSS_PAIR_FIELDNAMES, cross_pairs)
    _sheet("8_Dispositions_Set4", SET4_PAIR_FIELDNAMES, set4_pairs)

    tmp = xlsx_path.with_suffix(".xlsx.tmp")
    if tmp.exists():
        tmp.unlink()
    wb.save(tmp)
    if xlsx_path.exists():
        xlsx_path.unlink()
    tmp.replace(xlsx_path)


def _write_index_markdown(
    md_path: Path,
    unified: list[dict[str, Any]],
    corresp_rows: list[dict[str, Any]],
    central_corresp_rows: list[dict[str, Any]],
    cross_pairs: list[dict[str, Any]],
    set4_pairs: list[dict[str, Any]],
) -> None:
    tot_l176 = sum(1 for r in unified if r["source_registre"] == "LEXICON_176")
    tot_comp = len(unified) - tot_l176
    lines = [
        "# Classement des Groupes d'Antagonismes et Correspondances Prototypiques",
        "",
        "Répertoire de travail structuré réunissant de manière strictement partitionnée les "
        f"**{len(unified)} termes unifiés** (**{tot_l176}** prototypes du Lexicon 176 + **{tot_comp}** "
        f"noms communs complémentaires) ainsi que les **{len(set4_pairs)} paires de dispositions hors grille 176** (Set 4).",
        "",
        "## 1. Vue d'ensemble des 5 groupes géométriques + dossier Set 4",
        "",
        "| Dossier | Type d'antagonisme | Opérateur géométrique | L176 | Complément | Total |",
        "| :--- | :--- | :--- | ---: | ---: | ---: |",
    ]
    for g in GROUP_DEFS:
        g_rows = [r for r in unified if r["groupe_antagonisme"] == g.type_antagonisme]
        g_l176 = sum(1 for r in g_rows if r["source_registre"] == "LEXICON_176")
        lines.append(
            f"| `{g.folder_name}/` | `{g.type_antagonisme}` | `{g.operator_formula}` | "
            f"{g_l176} | {len(g_rows) - g_l176} | **{len(g_rows)}** |"
        )
    lines.append(
        f"| `06_DISPOSITIONS_HORS_GRILLE_176/` | `DISPOSITIONS_SET4` | Paires hors grille 176 | "
        f"0 | {2 * len(set4_pairs)} | **{len(set4_pairs)} paires** |"
    )

    lines.extend(
        [
            "",
            "## 2. Groupe 01 — Axe central auto-dual `(0, 0, Z)` (`AUTO_DUAL_CENTRE`)",
            "",
            "| Strate | Prototype 176 `(0,0,Z)` | Fichier | Total | L176 | Neutralité (Set 2) | Émotions/Sentiments/Humeurs (Set 3) | Autres |",
            "| :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in central_corresp_rows:
        z = int(row["Z"])
        fname, _ = CENTRAL_STRATA_FILES[z]
        lines.append(
            f"| `Z{z}` | **{row['prototype_centre_176']}** | `{fname}` | {row['nb_total']} | "
            f"{row['nb_lexicon_176']} | {row['nb_neutralite_set2']} | {row['nb_emotions_centrales_set3']} | {row['nb_autres']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Groupes 02 à 05 — Sous-groupes et pôles de correspondance prototypique",
            "",
            "| Dossier / Sous-dossier | Pôle A ↔ Pôle B | Couples 176 | Total termes | Pôle A | Pôle B |",
            "| :--- | :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for sg in OPPOSITE_SUBGROUP_DEFS:
        sg_rows = [r for r in unified if r["sous_groupe_prototypique"] == sg.code]
        n_a = sum(1 for r in sg_rows if r["pole_cote"] == "POLE_A")
        n_b = sum(1 for r in sg_rows if r["pole_cote"] == "POLE_B")
        n_c = sum(1 for c in corresp_rows if c["sous_groupe_prototypique"] == sg.code)
        lines.append(
            f"| `{sg.group_folder}/{sg.subfolder_name}/` | `{sg.pole_a_subsector}` ↔ `{sg.pole_b_subsector}` | "
            f"{n_c} | **{len(sg_rows)}** | {n_a} | {n_b} |"
        )

    coh_counts = Counter(
        r["coherence_groupe_paire_lexicale"]
        for r in unified
        if r["source_registre"] == "COMPLEMENT_176"
    )
    lines.extend(
        [
            "",
            "## 4. Cohérence entre ancres géométriques 176 et paires lexicales",
            "",
            "| Statut de cohérence (Complément 501) | Effectif |",
            "| :--- | ---: |",
        ]
    )
    for k, v in sorted(coh_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| `{k}` | {v} |")

    lines.extend(
        [
            "",
            f"- Paires `PAIRE_1A1` croisant deux groupes géométriques distincts : **{len(cross_pairs)}** "
            "(isolées dans `00_PAIRES_LEXICALES_CROISEES_A_ARBITRER.csv` et l'onglet `7_Paires_Croisees_A_Arbitrer`).",
            "",
            "## 5. Fichiers transversaux à la racine du dossier",
            "",
            "- `00_INDEX_GROUPES_ET_CORRESPONDANCES.md` (ce guide)",
            "- `00_SYNTHESE_677_TOUS_GROUPES.csv` (table complète des 677 termes)",
            "- `00_TABLE_CORRESPONDANCES_92_PROTOTYPES_176.csv` (vue côte à côte des 8 centres + 84 couples d'opposés = 176 emplacements)",
            "- `00_PAIRES_LEXICALES_CROISEES_A_ARBITRER.csv` (audit des paires inter-groupes)",
            "- `00_CLASSEUR_GROUPES_PROTOTYPIQUES.xlsx` (classeur Excel 9 onglets)",
        ]
    )
    _write_text_atomic(md_path, "\n".join(lines) + "\n")


# =============================================================================
# 5. EXPORT COMPLET DE L'ARBORESCENCE
# =============================================================================


def export_prototypical_groups(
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
    """
    Exporte le dossier structuré des groupes d'antagonismes et correspondances
    prototypiques dans `output_dir` (par défaut `raw_dir / "groupes_antagonismes_prototypiques"`).
    """
    out_dir = output_dir or (raw_dir / "groupes_antagonismes_prototypiques")

    if lex176_ref is None or comp_rows is None or comp_pairs is None or set4_pairs is None:
        loaded = _load_from_sqlite(raw_dir=raw_dir, repo_root=repo_root)
        if loaded is None:
            print(
                "[SKIP] Base complémentaire SQLite absente dans le dossier raw "
                f"({(raw_dir / 'lexicon_complementaire_176.sqlite').name}). "
                "Exécuter d'abord build_consolidated_raw_db.py ou build_complementary_lexicon176.py."
            )
            return 1 if require_raw else 0
        lex176_ref, comp_rows, comp_pairs, set4_pairs, loaded_cons = loaded
        if consolidated_rows is None:
            consolidated_rows = loaded_cons

    unified, corresp_rows, central_corresp_rows, cross_pairs, _ = build_unified_rows_and_tables(
        lex176_ref=lex176_ref,
        comp_rows=comp_rows,
        comp_pairs=comp_pairs,
        consolidated_rows=consolidated_rows,
    )

    out_dir.mkdir(parents=True, exist_ok=True)

    # Fichiers maîtres à la racine
    _write_csv_atomic(out_dir / "00_SYNTHESE_677_TOUS_GROUPES.csv", unified, UNIFIED_FIELDNAMES)
    _write_csv_atomic(out_dir / "00_TABLE_CORRESPONDANCES_92_PROTOTYPES_176.csv", corresp_rows, CORRESP_FIELDNAMES)
    _write_csv_atomic(out_dir / "00_PAIRES_LEXICALES_CROISEES_A_ARBITRER.csv", cross_pairs, CROSS_PAIR_FIELDNAMES)
    _write_groups_xlsx(
        out_dir / "00_CLASSEUR_GROUPES_PROTOTYPIQUES.xlsx",
        unified=unified,
        corresp_rows=corresp_rows,
        cross_pairs=cross_pairs,
        set4_pairs=set4_pairs,
    )
    _write_index_markdown(
        out_dir / "00_INDEX_GROUPES_ET_CORRESPONDANCES.md",
        unified=unified,
        corresp_rows=corresp_rows,
        central_corresp_rows=central_corresp_rows,
        cross_pairs=cross_pairs,
        set4_pairs=set4_pairs,
    )

    # Groupe 01 : Axe central auto-dual (0,0,Z)
    g1 = GROUP_BY_TYPE["AUTO_DUAL_CENTRE"]
    g1_dir = out_dir / g1.folder_name
    g1_rows = [r for r in unified if r["groupe_antagonisme"] == g1.type_antagonisme]
    _write_csv_atomic(g1_dir / g1.all_csv_name, g1_rows, UNIFIED_FIELDNAMES)
    _write_csv_atomic(
        g1_dir / "00_neutralite_pure_axe_Z.csv",
        [r for r in g1_rows if r["ensemble_principal"] == ENSEMBLE_2_NEUTRALITE],
        UNIFIED_FIELDNAMES,
    )
    _write_csv_atomic(
        g1_dir / "correspondances_axe_0_0_Z0_Z7.csv",
        central_corresp_rows,
        CENTRAL_CORRESP_FIELDNAMES,
    )
    for z, (fname, _) in CENTRAL_STRATA_FILES.items():
        _write_csv_atomic(
            g1_dir / fname,
            [r for r in g1_rows if r["Z"] == z],
            UNIFIED_FIELDNAMES,
        )

    # Groupes 02 à 05 : dossiers principaux + sous-groupes opposés
    for g in GROUP_DEFS[1:]:
        g_dir = out_dir / g.folder_name
        g_rows = [r for r in unified if r["groupe_antagonisme"] == g.type_antagonisme]
        _write_csv_atomic(g_dir / g.all_csv_name, g_rows, UNIFIED_FIELDNAMES)

    for sg in OPPOSITE_SUBGROUP_DEFS:
        sg_dir = out_dir / sg.group_folder / sg.subfolder_name
        sg_rows = [r for r in unified if r["sous_groupe_prototypique"] == sg.code]
        pole_a_rows = [r for r in sg_rows if r["pole_cote"] == "POLE_A"]
        pole_b_rows = [r for r in sg_rows if r["pole_cote"] == "POLE_B"]
        sg_corresp = [c for c in corresp_rows if c["sous_groupe_prototypique"] == sg.code]
        _write_csv_atomic(sg_dir / sg.all_csv_name, sg_rows, UNIFIED_FIELDNAMES)
        _write_csv_atomic(sg_dir / sg.pole_a_csv_name, pole_a_rows, UNIFIED_FIELDNAMES)
        _write_csv_atomic(sg_dir / sg.pole_b_csv_name, pole_b_rows, UNIFIED_FIELDNAMES)
        _write_csv_atomic(sg_dir / sg.corresp_csv_name, sg_corresp, CORRESP_FIELDNAMES)

    # Groupe 06 : Dispositions hors grille 176 (Set 4)
    g6_dir = out_dir / "06_DISPOSITIONS_HORS_GRILLE_176"
    _write_csv_atomic(g6_dir / "paires_dispositions_set4.csv", set4_pairs, SET4_PAIR_FIELDNAMES)

    print(
        f"[OK] Dossier des groupes prototypiques exporté dans {out_dir.name}/ : "
        f"{len(unified)} termes unifiés répartis sur {len(corresp_rows)} correspondances 176 "
        f"+ {len(set4_pairs)} paires Set 4."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Exporte les groupes d'antagonismes et correspondances prototypiques dans data/raw/groupes_antagonismes_prototypiques/."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=REPO_ROOT / "data" / "raw",
        help="Dossier contenant lexicon_complementaire_176.sqlite.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Dossier de sortie (par défaut <raw-dir>/groupes_antagonismes_prototypiques).",
    )
    parser.add_argument(
        "--require-raw",
        action="store_true",
        help="Échoue (code 1) au lieu de [SKIP] si lexicon_complementaire_176.sqlite est absent.",
    )
    args = parser.parse_args(argv)
    return export_prototypical_groups(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
        require_raw=args.require_raw,
    )


if __name__ == "__main__":
    raise SystemExit(main())
