#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests bloquants pour la base de données complète réduite et organisée par catégories."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import sqlite3
import sys

import openpyxl
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.raw_db_consolidation.build_reduced_categorical_db import (  # noqa: E402
    MASTER_REDUCED_FIELDNAMES,
    build_reduced_categorical_db,
)

RAW_DIR = REPO_ROOT / "data" / "raw"
MAIN_SQLITE = RAW_DIR / "cartograffect_raw_consolidee.sqlite"
COMP_SQLITE = RAW_DIR / "lexicon_complementaire_176.sqlite"
REDUCED_DIR = RAW_DIR / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE"


def _has_sources() -> bool:
    return MAIN_SQLITE.is_file() and COMP_SQLITE.is_file()


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_skip_when_sources_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Comportement [SKIP] propre (code 0, ou 1 avec --require-raw) si SQLite absent."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    rc = build_reduced_categorical_db(
        raw_dir=empty_dir, output_dir=tmp_path / "out", require_raw=False
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "[SKIP]" in out

    rc_req = build_reduced_categorical_db(
        raw_dir=empty_dir, output_dir=tmp_path / "out", require_raw=True
    )
    assert rc_req == 1


@pytest.mark.skipif(
    not _has_sources(),
    reason="Bases SQLite sources absentes localement dans data/raw/ (FAIR4RS)",
)
def test_reduced_db_partitions_counts_and_purity() -> None:
    """Vérifie parité SQLite/CSV/XLSX, réconciliation exacte des 3 partitions, pureté NOM et directives."""
    assert REDUCED_DIR.is_dir()

    db_path = REDUCED_DIR / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.sqlite"
    csv_all_path = REDUCED_DIR / "CARTOGRAFFECT_BASE_REDUITE_COMPLETE_2141.csv"
    csv_grid_path = REDUCED_DIR / "CARTOGRAFFECT_NOYAU_GRILLE_176_677.csv"
    xlsx_path = REDUCED_DIR / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx"
    md_path = REDUCED_DIR / "LISEZMOI_BASE_REDUITE_CATEGORIELLE.md"

    for p in (db_path, csv_all_path, csv_grid_path, xlsx_path, md_path):
        assert p.is_file(), f"Livrable manquant : {p}"

    csv_all = _read_csv(csv_all_path)
    csv_grid = _read_csv(csv_grid_path)
    assert len(csv_all) == 2141
    assert len(csv_grid) == 677
    assert list(csv_all[0].keys()) == MASTER_REDUCED_FIELDNAMES

    norms = [r["terme_fr_norm"] for r in csv_all]
    assert len(set(norms)) == 2141
    assert all(r["categorie_grammaticale"] == "NOM" for r in csv_all)
    assert all(
        (" " not in r["terme_fr_norm"] or r["terme_fr_norm"] == "point de veille")
        and ("'" not in r["terme_fr_norm"])
        and ("\u2019" not in r["terme_fr_norm"])
        for r in csv_all
    )

    by_norm = {r["terme_fr_norm"]: r for r in csv_all}
    # Directives de classement antérieures
    assert by_norm["homéostasie"]["ensemble_principal"] == "4_RESTANT_NON_CLASSE"
    assert by_norm["émotion"]["ensemble_principal"] == "4_RESTANT_NON_CLASSE"
    assert by_norm["aplomb"]["ensemble_principal"] == "3_EMOTION_SENTIMENT_HUMEUR"
    assert by_norm["aplomb"]["sous_categorie"] == "EMOTION"
    assert by_norm["détachement"]["ensemble_principal"] == "3_EMOTION_SENTIMENT_HUMEUR"
    assert by_norm["détachement"]["sous_categorie"] == "HUMEUR"
    assert "agitation" in by_norm
    assert "agité" not in by_norm

    # Vérifications SQLite (5 tables + 15 vues)
    conn = sqlite3.connect(str(db_path))
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert {
            "base_reduite_complete",
            "correspondances_92_prototypes_176",
            "paires_antagonismes_involutifs",
            "paires_lexicales_croisees_a_arbitrer",
            "synthese_categorielle",
        }.issubset(tables)

        assert conn.execute("SELECT COUNT(*) FROM base_reduite_complete").fetchone()[0] == 2141
        assert conn.execute("SELECT COUNT(*) FROM correspondances_92_prototypes_176").fetchone()[0] == 92
        assert conn.execute("SELECT COUNT(*) FROM paires_antagonismes_involutifs").fetchone()[0] == 169
        assert conn.execute("SELECT COUNT(*) FROM paires_lexicales_croisees_a_arbitrer").fetchone()[0] == 37

        # Partition 1 : ensemble_principal
        ens_counts = dict(
            conn.execute(
                "SELECT ensemble_principal, COUNT(*) FROM base_reduite_complete GROUP BY ensemble_principal"
            ).fetchall()
        )
        assert ens_counts == {
            "1_AFFECT_MOTEUR_PREDICTIF": 33,
            "2_NEUTRALITE": 33,
            "3_EMOTION_SENTIMENT_HUMEUR": 561,
            "4_RESTANT_NON_CLASSE": 1493,
            "LEXICON_176_REFERENCE": 21,
        }
        assert sum(ens_counts.values()) == 2141

        # Partition 2 : registre_lexicon
        reg_counts = dict(
            conn.execute(
                "SELECT registre_lexicon, COUNT(*) FROM base_reduite_complete GROUP BY registre_lexicon"
            ).fetchall()
        )
        assert reg_counts == {
            "LEXICON_176": 176,
            "COMPLEMENT_176": 501,
            "DISPOSITION_SET4": 70,
            "RESTANT_SET4_HORS_GRILLE": 1394,
        }
        assert sum(reg_counts.values()) == 2141

        # Partition 3 : groupe_antagonisme
        grp_counts = dict(
            conn.execute(
                "SELECT groupe_antagonisme, COUNT(*) FROM base_reduite_complete GROUP BY groupe_antagonisme"
            ).fetchall()
        )
        assert grp_counts == {
            "01_AUTO_DUAL_CENTRE": 60,
            "02_AXIAL_INVERSION_CENTRALE": 84,
            "03_DIAGONAL_INVERSION_CENTRALE": 167,
            "04_CONTROLATERAL_DIRECT_Td": 182,
            "05_CONTROLATERAL_INVERSE_Ti": 184,
            "06_DISPOSITIONS_HORS_GRILLE_176": 70,
            "07_RESTANT_NON_CLASSE_HORS_GRILLE": 1394,
        }
        assert sum(grp_counts.values()) == 2141

        # 15 vues SQL
        expected_view_counts = {
            "v_noyau_grille_176": 677,
            "v_ensemble_1_moteur_predictif": 33,
            "v_ensemble_2_neutralite": 33,
            "v_ensemble_3_emotions_sentiments_humeurs": 561,
            "v_3a_emotions": 200,
            "v_3b_sentiments": 244,
            "v_3c_humeurs": 117,
            "v_ensemble_4_restant": 1493,
            "v_groupe_01_auto_dual_centre": 60,
            "v_groupe_02_axial": 84,
            "v_groupe_03_diagonal": 167,
            "v_groupe_04_controlateral_td": 182,
            "v_groupe_05_controlateral_ti": 184,
            "v_groupe_06_dispositions_set4": 70,
            "v_groupe_07_restant_hors_grille": 1394,
        }
        for vname, expected_n in expected_view_counts.items():
            got = conn.execute(f"SELECT COUNT(*) FROM {vname}").fetchone()[0]
            assert got == expected_n, f"Vue {vname}: attendu {expected_n}, lu {got}"
    finally:
        conn.close()

    # Classeur Excel (14 onglets)
    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    try:
        assert wb.sheetnames == [
            "00_Synthese_Generale",
            "01_Base_Complete_2141",
            "02_Noyau_Grille_176_677",
            "03_92_Correspondances_176",
            "04_Ens1_Moteur_Predictif",
            "05_Ens2_Neutralite",
            "06_Ens3_Emotions_Sentiments",
            "07_G1_Auto_Dual_Centre",
            "08_G2_Axial",
            "09_G3_Diagonal",
            "10_G4_Controlateral_Td",
            "11_G5_Controlateral_Ti",
            "12_Paires_Involutives_169",
            "13_Restant_Set4_1464",
        ]
    finally:
        wb.close()


@pytest.mark.skipif(
    not _has_sources(),
    reason="Bases SQLite sources absentes localement dans data/raw/ (FAIR4RS)",
)
def test_reduced_db_sha256_idempotence(tmp_path: Path) -> None:
    """Deux exécutions successives doivent produire des .csv et .md strictement identiques (SHA-256)."""
    out_a = tmp_path / "run_a"
    out_b = tmp_path / "run_b"
    assert build_reduced_categorical_db(raw_dir=RAW_DIR, output_dir=out_a, require_raw=True) == 0
    assert build_reduced_categorical_db(raw_dir=RAW_DIR, output_dir=out_b, require_raw=True) == 0

    for fname in (
        "CARTOGRAFFECT_BASE_REDUITE_COMPLETE_2141.csv",
        "CARTOGRAFFECT_NOYAU_GRILLE_176_677.csv",
        "LISEZMOI_BASE_REDUITE_CATEGORIELLE.md",
    ):
        assert _sha256(out_a / fname) == _sha256(out_b / fname), f"Divergence SHA-256 sur {fname}"
