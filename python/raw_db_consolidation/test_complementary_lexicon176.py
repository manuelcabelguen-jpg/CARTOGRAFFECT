#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Suite de tests bloquante pour les antagonismes et le lexique complémentaire au Lexicon 176."""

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

from python.raw_db_consolidation.antagonism_rules import (  # noqa: E402
    compute_lexicon176_antagonist_point,
    load_lexicon176,
)
from python.raw_db_consolidation.build_complementary_lexicon176 import (  # noqa: E402
    build_complementary_lexicon176,
)
from python.raw_db_consolidation.classification_rules import normalize_text  # noqa: E402

RAW_DIR = REPO_ROOT / "data" / "raw"
MAIN_SQLITE = RAW_DIR / "cartograffect_raw_consolidee.sqlite"
COMP_SQLITE = RAW_DIR / "lexicon_complementaire_176.sqlite"
COMP_CSV = RAW_DIR / "lexicon_complementaire_176.csv"
PAIRS_CSV = RAW_DIR / "lexicon_complementaire_176_paires_involutives.csv"
COMP_XLSX = RAW_DIR / "lexicon_complementaire_176.xlsx"
COMP_REPORT = RAW_DIR / "RAPPORT_ANTAGONISMES_COMPLEMENT_176.md"


def _has_consolidated_sqlite() -> bool:
    return MAIN_SQLITE.is_file()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_skip_when_consolidated_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Comportement [SKIP] propre (code 0) si cartograffect_raw_consolidee.sqlite est absent."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    rc = build_complementary_lexicon176(
        raw_dir=empty_dir, output_dir=tmp_path / "out", require_raw=False
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "[SKIP]" in out

    rc_req = build_complementary_lexicon176(
        raw_dir=empty_dir, output_dir=tmp_path / "out", require_raw=True
    )
    assert rc_req == 1


def test_lexicon176_lean4_antagonism_alignment() -> None:
    """Vérifie sans fichier raw que `compute_lexicon176_antagonist_point` colle 176/176 à Lexicon 176."""
    lex176_ref, by_norm, by_id = load_lexicon176(REPO_ROOT)
    assert len(lex176_ref) == 176
    assert len(by_norm) == 176
    assert len(by_id) == 176

    for item in lex176_ref:
        ant_coord, t_ant = compute_lexicon176_antagonist_point(
            item["X_int"], item["Y_int"], item["Z_int"]
        )
        ant_item = by_id[item["antagonist_id_int"]]
        assert (ant_item["X_int"], ant_item["Y_int"], ant_item["Z_int"]) == ant_coord
        assert item["type_antagonisme"] == t_ant
        # Involutivité A(A(P)) = P
        assert ant_item["antagonist_id_int"] == item["id_int"]


@pytest.mark.skipif(
    not _has_consolidated_sqlite(),
    reason="Base consolidée absente localement dans data/raw/ (FAIR4RS)",
)
def test_complementary_disjointness_involutivity_and_nouns() -> None:
    """Vérifie disjonction 176, involutivité 1-à-1, pureté noms communs et exclusion des concrets."""
    assert COMP_SQLITE.is_file()
    _, lex176_by_norm, _ = load_lexicon176(REPO_ROOT)
    lex176_norms = set(lex176_by_norm)

    conn = sqlite3.connect(str(COMP_SQLITE))
    conn_main = sqlite3.connect(str(MAIN_SQLITE))
    try:
        comp_rows = conn.execute(
            "SELECT * FROM lexicon_complementaire_termes"
        ).fetchall()
        cols = [d[0] for d in conn.execute("SELECT * FROM lexicon_complementaire_termes LIMIT 1").description]
        idx_norm = cols.index("terme_fr_norm")
        idx_cat = cols.index("categorie_grammaticale")
        idx_stat = cols.index("statut_antagonisme_lexical")
        idx_ant = cols.index("antagoniste_lexical_fr")
        idx_pid = cols.index("pair_id_involutif")

        comp_by_norm = {r[idx_norm]: r for r in comp_rows}
        assert len(comp_rows) == len(comp_by_norm) >= 480

        # 0 chevauchement avec les 176 libellés du Lexicon 176
        assert (set(comp_by_norm) & lex176_norms) == set()

        # Union SQL exacte 176 + N_comp sans doublon
        union_rows = conn.execute(
            "SELECT terme_fr_norm FROM v_union_lexicon176_et_complement"
        ).fetchall()
        union_norms = [normalize_text(r[0]) for r in union_rows]
        assert len(union_rows) == 176 + len(comp_rows)
        assert len(set(union_norms)) == 176 + len(comp_rows)

        # Pureté noms communs
        assert all(r[idx_cat] == "NOM" for r in comp_rows)
        assert all(
            (" " not in r[idx_norm])
            and ("'" not in r[idx_norm])
            and ("\u2019" not in r[idx_norm])
            for r in comp_rows
        )
        assert "agitation" in comp_by_norm
        assert "agité" not in comp_by_norm

        ag_row = dict(zip(cols, comp_by_norm["agitation"]))
        assert ag_row["ancre_176_label"] == "Fébrilité"
        assert ag_row["antagoniste_176_label"] == "Contemplation"
        assert ag_row["type_antagonisme"] == "CONTROLATERAL_DIRECT_Td"
        assert ag_row["statut_antagonisme_lexical"] == "PAIRE_INVOLUTIVE_EXACTE"
        assert ag_row["antagoniste_lexical_fr"] == "décontraction"

        # Involutivité stricte sur PAIRE_INVOLUTIVE_EXACTE et AUTO_DUAL_CENTRE
        for r in comp_rows:
            t = r[idx_norm]
            st = r[idx_stat]
            ant = r[idx_ant]
            pid = r[idx_pid]
            if st == "PAIRE_INVOLUTIVE_EXACTE":
                assert ant in comp_by_norm, f"Partenaire manquant : {t!r} -> {ant!r}"
                p = comp_by_norm[ant]
                assert p[idx_ant] == t
                assert p[idx_pid] == pid
            elif st == "AUTO_DUAL_CENTRE":
                assert ant == t

        # Involutivité des paires Set 4 (dispositions)
        s4_pairs = conn.execute(
            "SELECT terme_a, terme_b FROM antagonismes_set4_dispositions"
        ).fetchall()
        assert len(s4_pairs) >= 30
        s4_seen: set[str] = set()
        for a, b in s4_pairs:
            assert a != b
            assert a not in s4_seen and b not in s4_seen
            s4_seen.update((a, b))
            ra = conn_main.execute(
                "SELECT statut_antagonisme_lexical, antagoniste_lexical_fr FROM termes_consolides WHERE terme_fr_norm=?",
                (a,),
            ).fetchone()
            rb = conn_main.execute(
                "SELECT statut_antagonisme_lexical, antagoniste_lexical_fr FROM termes_consolides WHERE terme_fr_norm=?",
                (b,),
            ).fetchone()
            assert ra == ("PAIRE_INVOLUTIVE_SET4_DISPOSITION", b)
            assert rb == ("PAIRE_INVOLUTIVE_SET4_DISPOSITION", a)

        # Noms concrets absents du complément et tagués NON_APPLICABLE_CONCRET en base principale
        for concretes in ("abeille", "abricot", "bocal", "poteau", "tabouret", "zoo"):
            assert concretes not in comp_by_norm
            st_m = conn_main.execute(
                "SELECT statut_antagonisme_lexical FROM termes_consolides WHERE terme_fr_norm=?",
                (concretes,),
            ).fetchone()
            assert st_m == ("NON_APPLICABLE_CONCRET",)
    finally:
        conn.close()
        conn_main.close()


@pytest.mark.skipif(
    not _has_consolidated_sqlite(),
    reason="Base consolidée absente localement dans data/raw/ (FAIR4RS)",
)
def test_complementary_csv_excel_parity_and_sha256_idempotence(tmp_path: Path) -> None:
    """Vérifie parité CSV/SQLite/Excel (7 onglets) et idempotence SHA-256."""
    assert COMP_CSV.is_file() and PAIRS_CSV.is_file() and COMP_XLSX.is_file() and COMP_REPORT.is_file()

    conn = sqlite3.connect(str(COMP_SQLITE))
    try:
        n_comp = conn.execute("SELECT COUNT(*) FROM lexicon_complementaire_termes").fetchone()[0]
        n_pairs_all = conn.execute("SELECT COUNT(*) FROM paires_antagonismes_involutifs").fetchone()[0]
        n_pairs_1a1 = conn.execute(
            "SELECT COUNT(*) FROM paires_antagonismes_involutifs WHERE type_paire='PAIRE_1A1'"
        ).fetchone()[0]
        n_auto = conn.execute("SELECT COUNT(*) FROM v_comp_auto_duaux").fetchone()[0]
        n_ant176 = conn.execute("SELECT COUNT(*) FROM v_comp_antagoniste_176").fetchone()[0]
        n_anc_seule = conn.execute("SELECT COUNT(*) FROM v_comp_ancre_seule").fetchone()[0]
    finally:
        conn.close()

    with COMP_CSV.open("r", encoding="utf-8-sig") as fh:
        csv_comp = list(csv.DictReader(fh, delimiter=";"))
    assert len(csv_comp) == n_comp

    with PAIRS_CSV.open("r", encoding="utf-8-sig") as fh:
        csv_pairs = list(csv.DictReader(fh, delimiter=";"))
    assert len(csv_pairs) == n_pairs_all

    wb = openpyxl.load_workbook(COMP_XLSX, read_only=True, data_only=True)
    assert set(wb.sheetnames) == {
        "0_Synthese",
        "1_Complement_Complet",
        "2_Paires_Involutives_1a1",
        "3_Auto_Dual_Neutralite",
        "4_Antagoniste_Dans_176",
        "5_Ancre_Geometrique_Seule",
        "6_Reference_Lexicon_176",
    }
    assert sum(1 for _ in wb["1_Complement_Complet"].iter_rows(values_only=True)) - 1 == n_comp
    assert sum(1 for _ in wb["2_Paires_Involutives_1a1"].iter_rows(values_only=True)) - 1 == n_pairs_1a1
    assert sum(1 for _ in wb["3_Auto_Dual_Neutralite"].iter_rows(values_only=True)) - 1 == n_auto
    assert sum(1 for _ in wb["4_Antagoniste_Dans_176"].iter_rows(values_only=True)) - 1 == n_ant176
    assert sum(1 for _ in wb["5_Ancre_Geometrique_Seule"].iter_rows(values_only=True)) - 1 == n_anc_seule
    assert sum(1 for _ in wb["6_Reference_Lexicon_176"].iter_rows(values_only=True)) - 1 == 176
    wb.close()

    out2 = tmp_path / "idemp_comp"
    rc = build_complementary_lexicon176(raw_dir=RAW_DIR, output_dir=out2, require_raw=True)
    assert rc == 0
    for p in (COMP_CSV, PAIRS_CSV, COMP_REPORT):
        assert _sha256(p) == _sha256(out2 / p.name), f"Non-idempotence sur {p.name}"
