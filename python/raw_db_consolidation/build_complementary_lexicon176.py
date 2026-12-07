#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Générateur déterministe de la base complémentaire au Lexicon 176 :
  - Établit les antagonismes (géométriques Lean 4 / Option 1A + involutifs 1-à-1)
    sur les noms communs français consolidés absents de `Cartograffect/Lexicon176.lean`.
  - Produit dans `--output-dir` (par défaut `data/raw/`) :
      1. `lexicon_complementaire_176.csv`
      2. `lexicon_complementaire_176_paires_involutives.csv`
      3. `lexicon_complementaire_176.sqlite`
      4. `lexicon_complementaire_176.xlsx` (7 onglets)
      5. `RAPPORT_ANTAGONISMES_COMPLEMENT_176.md`

Politique FAIR4RS : en l'absence de `cartograffect_raw_consolidee.sqlite`
dans `--raw-dir`, affiche `[SKIP]` propre (code 0, ou 1 si `--require-raw`).
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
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

from python.raw_db_consolidation.antagonism_rules import (  # noqa: E402
    COMPLEMENTARY_AFFECTIVE_PAIRS,
    COMPLEMENTARY_PAIR_MAP,
    SET4_DISPOSITION_PAIRS,
    classify_subsector_v3,
    compute_term_antagonism_fields,
    load_lexicon176,
    resolve_lexicon176_anchor,
)
from python.raw_db_consolidation.build_reduced_categorical_db import (  # noqa: E402
    build_reduced_categorical_db,
)
from python.raw_db_consolidation.classification_rules import (  # noqa: E402
    ENSEMBLE_4_RESTANT,
)
from python.raw_db_consolidation.export_prototypical_groups import (  # noqa: E402
    export_prototypical_groups,
)

COMPLEMENT_FIELDNAMES = [
    "id_comp",
    "terme_fr",
    "terme_fr_norm",
    "categorie_grammaticale",
    "provenance_complement",
    "ensemble_principal",
    "sous_categorie",
    "Z_ancre",
    "ancre_176_id",
    "ancre_176_label",
    "type_geom_ancre",
    "X_crown",
    "Y_crown",
    "subsector_17_v3",
    "type_antagonisme",
    "antagoniste_176_id",
    "antagoniste_176_label",
    "statut_antagonisme_lexical",
    "antagoniste_lexical_fr",
    "source_antagonisme_lexical",
    "pair_id_involutif",
    "sources",
    "dima_classe_principale",
    "dima_antonymie",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "termes_en_sources",
]

PAIR_FIELDNAMES = [
    "pair_id_involutif",
    "type_paire",
    "terme_a",
    "ensemble_a",
    "ancre_a_label",
    "Z_a",
    "valence_a",
    "terme_b",
    "ensemble_b",
    "ancre_b_label",
    "Z_b",
    "valence_b",
    "type_antagonisme_geometrique",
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


def _float_or_none(val: Any) -> float | None:
    if val in (None, ""):
        return None
    return float(val)


def _compute_vad_coherence(
    val_a: float | None,
    val_b: float | None,
    is_auto_dual: bool = False,
) -> tuple[Any, str]:
    if is_auto_dual:
        return 0.0, "AUTO_DUAL_NEUTRALITE"
    if val_a is None or val_b is None:
        return "", "VAD_INCOMPLET"
    delta = round(val_a - val_b, 4)
    if val_a * val_b <= 0:
        return delta, "OPPOSITION_VALENCE_COHERENTE"
    return delta, "MEME_SIGNE_A_EXAMINER"


def _write_csv_deterministic(
    path: Path,
    rows: list[dict[str, Any]],
    fieldnames: list[str],
) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=fieldnames,
            delimiter=";",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def compute_partner_anchor_overrides(
    fr_by_norm: dict[str, dict[str, Any]],
    lex176_by_norm: dict[str, dict[str, Any]],
    lex176_by_id: dict[int, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    Calcule les ancres géométriques Lexicon 176 pour les partenaires issus de
    `4_RESTANT_NON_CLASSE` appartenant à `COMPLEMENTARY_AFFECTIVE_PAIRS` en
    inversant l'ancre de leur partenaire affectif via `antagonistPoint`.
    """
    overrides: dict[str, dict[str, Any]] = {}
    for term_a, term_b, _ in COMPLEMENTARY_AFFECTIVE_PAIRS:
        row_a = fr_by_norm[term_a]
        row_b = fr_by_norm[term_b]
        for target_row, partner_row in ((row_a, row_b), (row_b, row_a)):
            if target_row["ensemble_principal"] == ENSEMBLE_4_RESTANT:
                partner_anchor = resolve_lexicon176_anchor(partner_row, lex176_by_norm)
                if partner_anchor is None:
                    raise AssertionError(
                        f"Partenaire {partner_row['terme_fr_norm']!r} sans ancre 176"
                    )
                overrides[target_row["terme_fr_norm"]] = lex176_by_id[
                    partner_anchor["antagonist_id_int"]
                ]
    return overrides


def build_complementary_dataset(
    consolidated_rows: list[dict[str, Any]],
    dima_ant_by_lem: dict[str, str],
    repo_root: Path = REPO_ROOT,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """
    Construit :
      - `lex176_ref`: les 176 entrées enrichies du Lexicon 176
      - `comp_rows`: noms communs FR complémentaires (0 chevauchement avec 176)
      - `comp_pairs`: table des paires involutives 1-à-1 + auto-duaux neutres
      - `set4_pairs`: table des paires involutives de dispositions (Ensemble 4)
    """
    lex176_ref, lex176_by_norm, lex176_by_id = load_lexicon176(repo_root)
    fr_rows = [r for r in consolidated_rows if r.get("terme_fr_norm")]
    fr_by_norm = {r["terme_fr_norm"]: r for r in fr_rows}

    anchor_overrides = compute_partner_anchor_overrides(
        fr_by_norm=fr_by_norm,
        lex176_by_norm=lex176_by_norm,
        lex176_by_id=lex176_by_id,
    )

    comp_rows: list[dict[str, Any]] = []
    for row in fr_rows:
        t = row["terme_fr_norm"]
        if t in lex176_by_norm:
            continue
        is_aff_or_neut = row["ensemble_principal"] != ENSEMBLE_4_RESTANT
        is_set4_partner = t in COMPLEMENTARY_PAIR_MAP
        if not (is_aff_or_neut or is_set4_partner):
            continue

        ant_info = compute_term_antagonism_fields(
            row=row,
            lex176_by_norm=lex176_by_norm,
            anchor_override_by_term=anchor_overrides,
        )
        anc_id = int(ant_info["ancre_176_id"])
        anc = lex176_by_id[anc_id]
        provenance = (
            "affectif_ou_neutre_hors_176"
            if is_aff_or_neut
            else "partenaire_antonyme_set4"
        )
        comp_rows.append(
            {
                "terme_fr": row["terme_fr"],
                "terme_fr_norm": t,
                "categorie_grammaticale": "NOM",
                "provenance_complement": provenance,
                "ensemble_principal": row["ensemble_principal"],
                "sous_categorie": row["sous_categorie"],
                "Z_ancre": anc["Z_int"],
                "ancre_176_id": anc["id_int"],
                "ancre_176_label": anc["label_fr"],
                "type_geom_ancre": anc["type_geom"],
                "X_crown": anc["X_int"],
                "Y_crown": anc["Y_int"],
                "subsector_17_v3": classify_subsector_v3(anc["X_int"], anc["Y_int"]),
                "type_antagonisme": anc["type_antagonisme"],
                "antagoniste_176_id": anc["antagonist_id_int"],
                "antagoniste_176_label": anc["antagonist_label"],
                "statut_antagonisme_lexical": ant_info["statut_antagonisme_lexical"],
                "antagoniste_lexical_fr": ant_info["antagoniste_lexical_fr"],
                "source_antagonisme_lexical": ant_info["source_antagonisme_lexical"],
                "pair_id_involutif": ant_info["pair_id_involutif"],
                "sources": row["sources"],
                "dima_classe_principale": row["dima_classe_principale"],
                "dima_antonymie": dima_ant_by_lem.get(t, ""),
                "nrc_valence": row["nrc_valence"],
                "nrc_arousal": row["nrc_arousal"],
                "nrc_dominance": row["nrc_dominance"],
                "fancat_valence_mean": row["fancat_valence_mean"],
                "fancat_arousal_mean": row["fancat_arousal_mean"],
                "termes_en_sources": row["termes_en_sources"],
            }
        )

    comp_rows.sort(
        key=lambda r: (
            int(r["Z_ancre"]),
            int(r["ancre_176_id"]),
            r["ensemble_principal"],
            r["terme_fr_norm"],
        )
    )
    for idx, row in enumerate(comp_rows, start=1):
        row["id_comp"] = f"COMP_{idx:04d}"

    # Assertions bloquantes : disjonction 176 + involutivité stricte
    comp_by_norm = {r["terme_fr_norm"]: r for r in comp_rows}
    overlap = set(comp_by_norm) & set(lex176_by_norm)
    if overlap:
        raise AssertionError(f"Chevauchement interdit avec Lexicon 176 : {sorted(overlap)}")

    for r in comp_rows:
        st = r["statut_antagonisme_lexical"]
        t = r["terme_fr_norm"]
        ant = r["antagoniste_lexical_fr"]
        if st == "PAIRE_INVOLUTIVE_EXACTE":
            if ant not in comp_by_norm:
                raise AssertionError(f"Cible paire absente pour {t!r} -> {ant!r}")
            partner = comp_by_norm[ant]
            if partner["antagoniste_lexical_fr"] != t:
                raise AssertionError(f"Rupture involutivité sur {t!r} <-> {ant!r}")
            if partner["pair_id_involutif"] != r["pair_id_involutif"]:
                raise AssertionError(f"Incohérence pair_id sur {t!r} <-> {ant!r}")
        elif st == "AUTO_DUAL_CENTRE":
            if ant != t:
                raise AssertionError(f"Rupture auto-dualité sur {t!r}: {ant!r}")

    # Construction de la table des paires involutives + auto-duaux
    comp_pairs: list[dict[str, Any]] = []
    for idx, (term_a, term_b, src) in enumerate(COMPLEMENTARY_AFFECTIVE_PAIRS, start=1):
        pid = f"PAIR_COMP_{idx:03d}"
        ra = comp_by_norm[term_a]
        rb = comp_by_norm[term_b]
        va = _float_or_none(ra["nrc_valence"])
        vb = _float_or_none(rb["nrc_valence"])
        delta, coh = _compute_vad_coherence(va, vb, is_auto_dual=False)
        comp_pairs.append(
            {
                "pair_id_involutif": pid,
                "type_paire": "PAIRE_1A1",
                "terme_a": term_a,
                "ensemble_a": ra["ensemble_principal"],
                "ancre_a_label": ra["ancre_176_label"],
                "Z_a": ra["Z_ancre"],
                "valence_a": "" if va is None else va,
                "terme_b": term_b,
                "ensemble_b": rb["ensemble_principal"],
                "ancre_b_label": rb["ancre_176_label"],
                "Z_b": rb["Z_ancre"],
                "valence_b": "" if vb is None else vb,
                "type_antagonisme_geometrique": ra["type_antagonisme"],
                "source_antagonisme": src,
                "delta_valence": delta,
                "coherence_polarite_vad": coh,
            }
        )

    for r in comp_rows:
        if r["statut_antagonisme_lexical"] == "AUTO_DUAL_CENTRE":
            t = r["terme_fr_norm"]
            va = _float_or_none(r["nrc_valence"])
            delta, coh = _compute_vad_coherence(va, va, is_auto_dual=True)
            comp_pairs.append(
                {
                    "pair_id_involutif": r["pair_id_involutif"],
                    "type_paire": "AUTO_DUAL_CENTRE",
                    "terme_a": t,
                    "ensemble_a": r["ensemble_principal"],
                    "ancre_a_label": r["ancre_176_label"],
                    "Z_a": r["Z_ancre"],
                    "valence_a": "" if va is None else va,
                    "terme_b": t,
                    "ensemble_b": r["ensemble_principal"],
                    "ancre_b_label": r["ancre_176_label"],
                    "Z_b": r["Z_ancre"],
                    "valence_b": "" if va is None else va,
                    "type_antagonisme_geometrique": r["type_antagonisme"],
                    "source_antagonisme": r["source_antagonisme_lexical"],
                    "delta_valence": delta,
                    "coherence_polarite_vad": coh,
                }
            )

    comp_pairs.sort(key=lambda r: (r["type_paire"], r["pair_id_involutif"]))

    # Table dédiée aux paires de dispositions Ensemble 4
    set4_pairs: list[dict[str, Any]] = []
    for idx, (term_a, term_b, src) in enumerate(SET4_DISPOSITION_PAIRS, start=1):
        pid = f"PAIR_SET4_{idx:03d}"
        ra = fr_by_norm[term_a]
        rb = fr_by_norm[term_b]
        va = _float_or_none(ra["nrc_valence"])
        vb = _float_or_none(rb["nrc_valence"])
        delta, coh = _compute_vad_coherence(va, vb, is_auto_dual=False)
        set4_pairs.append(
            {
                "pair_id_involutif": pid,
                "terme_a": term_a,
                "sous_categorie_a": ra["sous_categorie"],
                "valence_a": "" if va is None else va,
                "terme_b": term_b,
                "sous_categorie_b": rb["sous_categorie"],
                "valence_b": "" if vb is None else vb,
                "source_antagonisme": src,
                "delta_valence": delta,
                "coherence_polarite_vad": coh,
            }
        )

    return lex176_ref, comp_rows, comp_pairs, set4_pairs


def _write_complementary_sqlite(
    db_path: Path,
    lex176_ref: list[dict[str, Any]],
    comp_rows: list[dict[str, Any]],
    comp_pairs: list[dict[str, Any]],
    set4_pairs: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> None:
    tmp_path = db_path.with_suffix(".sqlite.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    conn = sqlite3.connect(str(tmp_path))
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            PRAGMA journal_mode=OFF;
            PRAGMA synchronous=OFF;

            CREATE TABLE lexicon_176_reference (
                id INTEGER PRIMARY KEY,
                Z INTEGER NOT NULL,
                layer_scope TEXT NOT NULL,
                label_fr TEXT NOT NULL,
                label_norm TEXT UNIQUE NOT NULL,
                type_geom TEXT NOT NULL,
                X_crown INTEGER NOT NULL,
                Y_crown INTEGER NOT NULL,
                subsector_17_v3 TEXT NOT NULL,
                antagonist_id INTEGER NOT NULL,
                antagonist_label TEXT NOT NULL,
                type_antagonisme TEXT NOT NULL
            );

            CREATE TABLE lexicon_complementaire_termes (
                id_comp TEXT PRIMARY KEY,
                terme_fr TEXT NOT NULL,
                terme_fr_norm TEXT UNIQUE NOT NULL,
                categorie_grammaticale TEXT NOT NULL,
                provenance_complement TEXT NOT NULL,
                ensemble_principal TEXT NOT NULL,
                sous_categorie TEXT NOT NULL,
                Z_ancre INTEGER NOT NULL,
                ancre_176_id INTEGER NOT NULL,
                ancre_176_label TEXT NOT NULL,
                type_geom_ancre TEXT NOT NULL,
                X_crown INTEGER NOT NULL,
                Y_crown INTEGER NOT NULL,
                subsector_17_v3 TEXT NOT NULL,
                type_antagonisme TEXT NOT NULL,
                antagoniste_176_id INTEGER NOT NULL,
                antagoniste_176_label TEXT NOT NULL,
                statut_antagonisme_lexical TEXT NOT NULL,
                antagoniste_lexical_fr TEXT,
                source_antagonisme_lexical TEXT,
                pair_id_involutif TEXT,
                sources TEXT NOT NULL,
                dima_classe_principale TEXT,
                dima_antonymie TEXT,
                nrc_valence REAL,
                nrc_arousal REAL,
                nrc_dominance REAL,
                fancat_valence_mean REAL,
                fancat_arousal_mean REAL,
                termes_en_sources TEXT
            );

            CREATE TABLE paires_antagonismes_involutifs (
                pair_id_involutif TEXT PRIMARY KEY,
                type_paire TEXT NOT NULL,
                terme_a TEXT NOT NULL,
                ensemble_a TEXT NOT NULL,
                ancre_a_label TEXT NOT NULL,
                Z_a INTEGER NOT NULL,
                valence_a REAL,
                terme_b TEXT NOT NULL,
                ensemble_b TEXT NOT NULL,
                ancre_b_label TEXT NOT NULL,
                Z_b INTEGER NOT NULL,
                valence_b REAL,
                type_antagonisme_geometrique TEXT NOT NULL,
                source_antagonisme TEXT NOT NULL,
                delta_valence REAL,
                coherence_polarite_vad TEXT NOT NULL
            );

            CREATE TABLE antagonismes_set4_dispositions (
                pair_id_involutif TEXT PRIMARY KEY,
                terme_a TEXT NOT NULL,
                sous_categorie_a TEXT NOT NULL,
                valence_a REAL,
                terme_b TEXT NOT NULL,
                sous_categorie_b TEXT NOT NULL,
                valence_b REAL,
                source_antagonisme TEXT NOT NULL,
                delta_valence REAL,
                coherence_polarite_vad TEXT NOT NULL
            );

            CREATE TABLE audit_metadata (
                cle TEXT PRIMARY KEY,
                valeur TEXT NOT NULL
            );
            """
        )

        cur.executemany(
            """
            INSERT INTO lexicon_176_reference (
                id, Z, layer_scope, label_fr, label_norm, type_geom,
                X_crown, Y_crown, subsector_17_v3, antagonist_id, antagonist_label,
                type_antagonisme
            ) VALUES (
                :id_int, :Z_int, :layer_scope, :label_fr, :label_norm, :type_geom,
                :X_int, :Y_int, :subsector_17_v3, :antagonist_id_int, :antagonist_label,
                :type_antagonisme
            )
            """,
            lex176_ref,
        )

        def _num_or_none(row: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
            out = dict(row)
            for k in keys:
                if out[k] == "":
                    out[k] = None
            return out

        cur.executemany(
            """
            INSERT INTO lexicon_complementaire_termes (
                id_comp, terme_fr, terme_fr_norm, categorie_grammaticale,
                provenance_complement, ensemble_principal, sous_categorie,
                Z_ancre, ancre_176_id, ancre_176_label, type_geom_ancre,
                X_crown, Y_crown, subsector_17_v3, type_antagonisme, antagoniste_176_id,
                antagoniste_176_label, statut_antagonisme_lexical,
                antagoniste_lexical_fr, source_antagonisme_lexical,
                pair_id_involutif, sources, dima_classe_principale, dima_antonymie,
                nrc_valence, nrc_arousal, nrc_dominance,
                fancat_valence_mean, fancat_arousal_mean, termes_en_sources
            ) VALUES (
                :id_comp, :terme_fr, :terme_fr_norm, :categorie_grammaticale,
                :provenance_complement, :ensemble_principal, :sous_categorie,
                :Z_ancre, :ancre_176_id, :ancre_176_label, :type_geom_ancre,
                :X_crown, :Y_crown, :subsector_17_v3, :type_antagonisme, :antagoniste_176_id,
                :antagoniste_176_label, :statut_antagonisme_lexical,
                :antagoniste_lexical_fr, :source_antagonisme_lexical,
                :pair_id_involutif, :sources, :dima_classe_principale, :dima_antonymie,
                :nrc_valence, :nrc_arousal, :nrc_dominance,
                :fancat_valence_mean, :fancat_arousal_mean, :termes_en_sources
            )
            """,
            [
                _num_or_none(
                    r,
                    (
                        "nrc_valence",
                        "nrc_arousal",
                        "nrc_dominance",
                        "fancat_valence_mean",
                        "fancat_arousal_mean",
                    ),
                )
                for r in comp_rows
            ],
        )

        cur.executemany(
            """
            INSERT INTO paires_antagonismes_involutifs (
                pair_id_involutif, type_paire, terme_a, ensemble_a, ancre_a_label,
                Z_a, valence_a, terme_b, ensemble_b, ancre_b_label, Z_b, valence_b,
                type_antagonisme_geometrique, source_antagonisme,
                delta_valence, coherence_polarite_vad
            ) VALUES (
                :pair_id_involutif, :type_paire, :terme_a, :ensemble_a, :ancre_a_label,
                :Z_a, :valence_a, :terme_b, :ensemble_b, :ancre_b_label, :Z_b, :valence_b,
                :type_antagonisme_geometrique, :source_antagonisme,
                :delta_valence, :coherence_polarite_vad
            )
            """,
            [_num_or_none(r, ("valence_a", "valence_b", "delta_valence")) for r in comp_pairs],
        )

        cur.executemany(
            """
            INSERT INTO antagonismes_set4_dispositions (
                pair_id_involutif, terme_a, sous_categorie_a, valence_a,
                terme_b, sous_categorie_b, valence_b,
                source_antagonisme, delta_valence, coherence_polarite_vad
            ) VALUES (
                :pair_id_involutif, :terme_a, :sous_categorie_a, :valence_a,
                :terme_b, :sous_categorie_b, :valence_b,
                :source_antagonisme, :delta_valence, :coherence_polarite_vad
            )
            """,
            [_num_or_none(r, ("valence_a", "valence_b", "delta_valence")) for r in set4_pairs],
        )

        cur.executemany(
            "INSERT INTO audit_metadata (cle, valeur) VALUES (?, ?)",
            [
                (k, json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v)
                for k, v in metadata.items()
            ],
        )

        cur.executescript(
            """
            CREATE INDEX idx_comp_statut ON lexicon_complementaire_termes(statut_antagonisme_lexical);
            CREATE INDEX idx_comp_ancre ON lexicon_complementaire_termes(ancre_176_id);
            CREATE INDEX idx_comp_ens ON lexicon_complementaire_termes(ensemble_principal);

            CREATE VIEW v_comp_paires_1a1 AS
                SELECT * FROM lexicon_complementaire_termes
                WHERE statut_antagonisme_lexical = 'PAIRE_INVOLUTIVE_EXACTE';

            CREATE VIEW v_comp_auto_duaux AS
                SELECT * FROM lexicon_complementaire_termes
                WHERE statut_antagonisme_lexical = 'AUTO_DUAL_CENTRE';

            CREATE VIEW v_comp_antagoniste_176 AS
                SELECT * FROM lexicon_complementaire_termes
                WHERE statut_antagonisme_lexical = 'ANTAGONISTE_DANS_LEXICON_176';

            CREATE VIEW v_comp_ancre_seule AS
                SELECT * FROM lexicon_complementaire_termes
                WHERE statut_antagonisme_lexical = 'ANCRE_GEOMETRIQUE_176_UNIQUEMENT';

            CREATE VIEW v_comp_set1_set2 AS
                SELECT * FROM lexicon_complementaire_termes
                WHERE ensemble_principal IN ('1_AFFECT_MOTEUR_PREDICTIF', '2_NEUTRALITE');

            CREATE VIEW v_union_lexicon176_et_complement AS
                SELECT
                    printf('L176_%04d', id) AS id_unifie,
                    'LEXICON_176' AS source_registre,
                    label_fr AS terme_fr,
                    label_norm AS terme_fr_norm,
                    Z AS Z,
                    X_crown AS X_crown,
                    Y_crown AS Y_crown,
                    type_geom AS type_geom,
                    type_antagonisme AS type_antagonisme,
                    label_fr AS ancre_176_label,
                    antagonist_label AS antagoniste_176_label,
                    CASE WHEN type_geom = 'Centre' THEN 'AUTO_DUAL_CENTRE' ELSE 'LEXICON_176_EXACT' END AS statut_antagonisme_lexical,
                    lower(antagonist_label) AS antagoniste_lexical_fr,
                    printf('L176_%03d', MIN(id, antagonist_id)) AS pair_id_involutif
                FROM lexicon_176_reference
                UNION ALL
                SELECT
                    id_comp AS id_unifie,
                    'COMPLEMENT_176' AS source_registre,
                    terme_fr AS terme_fr,
                    terme_fr_norm AS terme_fr_norm,
                    Z_ancre AS Z,
                    X_crown AS X_crown,
                    Y_crown AS Y_crown,
                    type_geom_ancre AS type_geom,
                    type_antagonisme AS type_antagonisme,
                    ancre_176_label AS ancre_176_label,
                    antagoniste_176_label AS antagoniste_176_label,
                    statut_antagonisme_lexical AS statut_antagonisme_lexical,
                    antagoniste_lexical_fr AS antagoniste_lexical_fr,
                    pair_id_involutif AS pair_id_involutif
                FROM lexicon_complementaire_termes;
            """
        )
        conn.commit()
    finally:
        conn.close()

    if db_path.exists():
        db_path.unlink()
    tmp_path.replace(db_path)


def _write_complementary_xlsx(
    xlsx_path: Path,
    lex176_ref: list[dict[str, Any]],
    comp_rows: list[dict[str, Any]],
    comp_pairs: list[dict[str, Any]],
    set4_pairs: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> None:
    wb = openpyxl.Workbook(write_only=True)
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws_syn = wb.create_sheet("0_Synthese")

    def _styled_header(ws, cols: list[str]) -> list[WriteOnlyCell]:
        out = []
        for c in cols:
            cell = WriteOnlyCell(ws, value=c)
            cell.fill = header_fill
            cell.font = header_font
            out.append(cell)
        return out

    ws_syn.append(_styled_header(ws_syn, ["Section", "Indicateur", "Valeur", "Commentaire"]))
    ws_syn.append(["Référence", "Entrées Lexicon 176 (vérifiées Lean 4)", len(lex176_ref), "0 terme partagé avec le complément"])
    ws_syn.append(["Complément", "Total noms communs complémentaires au 176", len(comp_rows), "100 % noms communs français"])
    ws_syn.append(["Union sans doublon", "Total Lexicon 176 + Complément", len(lex176_ref) + len(comp_rows), "Vue SQL v_union_lexicon176_et_complement"])
    ws_syn.append(["Involutivité", "Paires 1-à-1 + Auto-duaux (table paires)", len(comp_pairs), "A(A(x)) = x vérifié"])
    ws_syn.append(["Dispositions Set 4", "Paires involutives hors affectif strict", len(set4_pairs), "Table antagonismes_set4_dispositions"])

    for k, v in sorted(metadata["statut_counts"].items()):
        ws_syn.append(["Statut antagonisme", k, v, ""])
    for k, v in sorted(metadata["provenance_counts"].items()):
        ws_syn.append(["Provenance", k, v, ""])
    for k, v in sorted(metadata["vad_coherence_counts"].items()):
        ws_syn.append(["Cohérence VAD (paires)", k, v, ""])

    def _sheet(title: str, cols: list[str], rows: list[dict[str, Any]]) -> None:
        ws = wb.create_sheet(title)
        ws.append(_styled_header(ws, cols))
        for r in rows:
            ws.append([r[c] for c in cols])

    _sheet("1_Complement_Complet", COMPLEMENT_FIELDNAMES, comp_rows)
    _sheet(
        "2_Paires_Involutives_1a1",
        PAIR_FIELDNAMES,
        [p for p in comp_pairs if p["type_paire"] == "PAIRE_1A1"],
    )
    _sheet(
        "3_Auto_Dual_Neutralite",
        COMPLEMENT_FIELDNAMES,
        [r for r in comp_rows if r["statut_antagonisme_lexical"] == "AUTO_DUAL_CENTRE"],
    )
    _sheet(
        "4_Antagoniste_Dans_176",
        COMPLEMENT_FIELDNAMES,
        [r for r in comp_rows if r["statut_antagonisme_lexical"] == "ANTAGONISTE_DANS_LEXICON_176"],
    )
    _sheet(
        "5_Ancre_Geometrique_Seule",
        COMPLEMENT_FIELDNAMES,
        [r for r in comp_rows if r["statut_antagonisme_lexical"] == "ANCRE_GEOMETRIQUE_176_UNIQUEMENT"],
    )

    ref_cols = [
        "id_int", "Z_int", "layer_scope", "label_fr", "type_geom",
        "X_int", "Y_int", "subsector_17_v3", "antagonist_id_int",
        "antagonist_label", "type_antagonisme",
    ]
    _sheet("6_Reference_Lexicon_176", ref_cols, lex176_ref)

    tmp_xlsx = xlsx_path.with_suffix(".xlsx.tmp")
    wb.save(tmp_xlsx)
    if xlsx_path.exists():
        xlsx_path.unlink()
    tmp_xlsx.replace(xlsx_path)


def _write_complementary_report(
    report_path: Path,
    lex176_ref: list[dict[str, Any]],
    comp_rows: list[dict[str, Any]],
    comp_pairs: list[dict[str, Any]],
    set4_pairs: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> None:
    paires_1a1 = [p for p in comp_pairs if p["type_paire"] == "PAIRE_1A1"]
    lines = [
        "# Rapport d'Antagonismes et Base Complémentaire au Lexicon 176",
        "",
        "Extension strictement disjointe de `Cartograffect/Lexicon176.lean` construite selon le formalisme géométrique involutif certifié Lean 4 / Option 1A (`A(A(P)) = P`) et des paires lexicales involutives 1-à-1.",
        "",
        "## 1. Synthèse quantitative",
        "",
        f"- **Lexicon 176 de référence :** `{len(lex176_ref)}` entrées (vérification géométrique `176/176` sans écart)",
        f"- **Lexique complémentaire (0 terme en commun avec le 176) :** `{len(comp_rows)}` noms communs français",
        f"  - `affectif_ou_neutre_hors_176` : `{metadata['provenance_counts'].get('affectif_ou_neutre_hors_176', 0)}`",
        f"  - `partenaire_antonyme_set4` (fermeture exacte de paires) : `{metadata['provenance_counts'].get('partenaire_antonyme_set4', 0)}`",
        f"- **Union sans doublon (`v_union_lexicon176_et_complement`) :** `{len(lex176_ref) + len(comp_rows)}` termes distincts",
        f"- **Paires involutives 1-à-1 dans le complément :** `{len(paires_1a1)}` paires (`{2 * len(paires_1a1)}` termes)",
        f"- **Paires involutives de dispositions (Ensemble 4, table dédiée) :** `{len(set4_pairs)}` paires (`{2 * len(set4_pairs)}` termes)",
        "",
        "## 2. Répartition par statut d'antagonisme lexical",
        "",
        "| Statut d'antagonisme | Effectif | Exemples |",
        "| :--- | ---: | :--- |",
    ]
    for statut, cnt in sorted(metadata["statut_counts"].items(), key=lambda kv: (-kv[1], kv[0])):
        ex = [
            f"{r['terme_fr_norm']} ↔ {r['antagoniste_lexical_fr'] or r['antagoniste_176_label']}"
            for r in comp_rows
            if r["statut_antagonisme_lexical"] == statut
        ][:4]
        lines.append(f"| `{statut}` | {cnt} | {', '.join(ex)} |")

    lines.extend(
        [
            "",
            "## 3. Cohérence de polarité NRC-VAD sur les paires involutives",
            "",
            "| Statut VAD | Paires complémentaires | Paires Set 4 |",
            "| :--- | ---: | ---: |",
        ]
    )
    s4_vad = Counter(r["coherence_polarite_vad"] for r in set4_pairs)
    all_vad_keys = sorted(set(metadata["vad_coherence_counts"]) | set(s4_vad))
    for k in all_vad_keys:
        lines.append(
            f"| `{k}` | {metadata['vad_coherence_counts'].get(k, 0)} | {s4_vad.get(k, 0)} |"
        )

    lines.extend(
        [
            "",
            "## 4. Fichiers générés",
            "",
            "- `lexicon_complementaire_176.csv`",
            "- `lexicon_complementaire_176_paires_involutives.csv`",
            "- `lexicon_complementaire_176.sqlite`",
            "- `lexicon_complementaire_176.xlsx` (7 onglets)",
            "- `RAPPORT_ANTAGONISMES_COMPLEMENT_176.md`",
            "- `groupes_antagonismes_prototypiques/` (arborescence par groupe, sous-groupe prototypique et pôle)",
            "- `CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE/` (base maîtresse réduite complète : 2 141 noms communs FR uniques)",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_complementary_lexicon176(
    raw_dir: Path,
    output_dir: Path | None = None,
    require_raw: bool = False,
    repo_root: Path = REPO_ROOT,
    consolidated_rows: list[dict[str, Any]] | None = None,
    dima_ant_by_lem: dict[str, str] | None = None,
) -> int:
    """Point d'entrée principal (appelable en mémoire ou via CLI SQLite)."""
    out_dir = output_dir or raw_dir
    sqlite_src = raw_dir / "cartograffect_raw_consolidee.sqlite"

    if consolidated_rows is None or dima_ant_by_lem is None:
        if not sqlite_src.is_file():
            print(
                "[SKIP] Base consolidée SQLite absente dans le dossier raw "
                f"({sqlite_src.name}). Consulter DATA_PROVENANCE.md ou exécuter d'abord "
                "build_consolidated_raw_db.py."
            )
            return 1 if require_raw else 0

        conn = sqlite3.connect(str(sqlite_src))
        conn.row_factory = sqlite3.Row
        try:
            consolidated_rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM termes_consolides WHERE terme_fr_norm != ''"
                ).fetchall()
            ]
            dima_map: dict[str, set[str]] = defaultdict(set)
            for dr in conn.execute(
                "SELECT lemme_norm, antonymie FROM source_dima_normalise WHERE part_disc = 'NOM' AND antonymie != ''"
            ).fetchall():
                dima_map[dr["lemme_norm"]].add(dr["antonymie"])
            dima_ant_by_lem = {k: " | ".join(sorted(v)) for k, v in dima_map.items()}
        finally:
            conn.close()

    out_dir.mkdir(parents=True, exist_ok=True)
    lex176_ref, comp_rows, comp_pairs, set4_pairs = build_complementary_dataset(
        consolidated_rows=consolidated_rows,
        dima_ant_by_lem=dima_ant_by_lem,
        repo_root=repo_root,
    )

    metadata: dict[str, Any] = {
        "lexicon176_count": len(lex176_ref),
        "complementary_count": len(comp_rows),
        "union_count": len(lex176_ref) + len(comp_rows),
        "complementary_pairs_count": len(comp_pairs),
        "set4_pairs_count": len(set4_pairs),
        "statut_counts": dict(sorted(Counter(r["statut_antagonisme_lexical"] for r in comp_rows).items())),
        "provenance_counts": dict(sorted(Counter(r["provenance_complement"] for r in comp_rows).items())),
        "vad_coherence_counts": dict(sorted(Counter(r["coherence_polarite_vad"] for r in comp_pairs).items())),
    }

    _write_complementary_sqlite(
        out_dir / "lexicon_complementaire_176.sqlite",
        lex176_ref=lex176_ref,
        comp_rows=comp_rows,
        comp_pairs=comp_pairs,
        set4_pairs=set4_pairs,
        metadata=metadata,
    )
    _write_csv_deterministic(
        out_dir / "lexicon_complementaire_176.csv",
        comp_rows,
        COMPLEMENT_FIELDNAMES,
    )
    _write_csv_deterministic(
        out_dir / "lexicon_complementaire_176_paires_involutives.csv",
        comp_pairs,
        PAIR_FIELDNAMES,
    )
    _write_complementary_xlsx(
        out_dir / "lexicon_complementaire_176.xlsx",
        lex176_ref=lex176_ref,
        comp_rows=comp_rows,
        comp_pairs=comp_pairs,
        set4_pairs=set4_pairs,
        metadata=metadata,
    )
    _write_complementary_report(
        out_dir / "RAPPORT_ANTAGONISMES_COMPLEMENT_176.md",
        lex176_ref=lex176_ref,
        comp_rows=comp_rows,
        comp_pairs=comp_pairs,
        set4_pairs=set4_pairs,
        metadata=metadata,
    )
    export_prototypical_groups(
        raw_dir=raw_dir,
        output_dir=out_dir / "groupes_antagonismes_prototypiques",
        require_raw=require_raw,
        repo_root=repo_root,
        lex176_ref=lex176_ref,
        comp_rows=comp_rows,
        comp_pairs=comp_pairs,
        set4_pairs=set4_pairs,
        consolidated_rows=consolidated_rows,
    )
    build_reduced_categorical_db(
        raw_dir=raw_dir,
        output_dir=out_dir / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE",
        require_raw=require_raw,
        repo_root=repo_root,
        lex176_ref=lex176_ref,
        comp_rows=comp_rows,
        comp_pairs=comp_pairs,
        set4_pairs=set4_pairs,
        consolidated_rows=consolidated_rows,
    )

    p1 = sum(1 for p in comp_pairs if p["type_paire"] == "PAIRE_1A1")
    print(
        f"[OK] Base complémentaire au Lexicon 176 générée : {len(comp_rows)} termes "
        f"(0 doublon avec 176 ; union = {len(lex176_ref) + len(comp_rows)} ; "
        f"{p1} paires 1-à-1 ; {len(set4_pairs)} paires Set 4)."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Génère la base complémentaire au Lexicon 176 et ses antagonismes dans data/raw/."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=REPO_ROOT / "data" / "raw",
        help="Dossier contenant cartograffect_raw_consolidee.sqlite.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Dossier de sortie (par défaut identique à --raw-dir).",
    )
    parser.add_argument(
        "--require-raw",
        action="store_true",
        help="Échoue (code 1) au lieu de [SKIP] si la base consolidée est absente.",
    )
    args = parser.parse_args(argv)
    return build_complementary_lexicon176(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
        require_raw=args.require_raw,
    )


if __name__ == "__main__":
    raise SystemExit(main())
