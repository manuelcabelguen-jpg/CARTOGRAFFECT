#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests bloquants pour la Micro-passe A3 (`scripts/decouple_antagonism_base86.py`)."""

from __future__ import annotations

from collections import Counter
import csv
import hashlib
from pathlib import Path
import sqlite3
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_base86_clinique import (  # noqa: E402
    DEFAULT_INPUT_XLSX,
    DEFAULT_RULES_JSON as DEFAULT_RULES_A1_JSON,
)
from scripts.decouple_antagonism_base86 import (  # noqa: E402
    ALLOWED_ALIGNEMENT_GEO_LEXICAL,
    BASSIN_VAD_WEIGHTS,
    EXPECTED_46_SYMMETRY_COUNTS,
    FORBIDDEN_LEGACY_CONFLICT_STATUSES,
    antagonist_point,
    classify_symmetry_base86,
    compute_hedonic_polarity,
    decouple_antagonism_base86,
    main as cli_main,
)
from scripts.repatriate_z67_base86 import (  # noqa: E402
    DEFAULT_RULES_A2_JSON,
    repatriate_z67_base86,
)


def _has_source_xlsx() -> bool:
    return DEFAULT_INPUT_XLSX.is_file()


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=";")
        return list(reader.fieldnames or []), list(reader)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_skip_when_source_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Comportement FAIR4RS [SKIP] propre quand le classeur source est absent."""
    missing_xlsx = tmp_path / "absent.xlsx"
    rc = cli_main([
        "--input",
        str(missing_xlsx),
        "--rules-a1",
        str(DEFAULT_RULES_A1_JSON),
        "--rules-a2",
        str(DEFAULT_RULES_A2_JSON),
        "--output-dir",
        str(tmp_path / "out"),
        "--reports-dir",
        str(tmp_path / "rep"),
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "[SKIP]" in out

    rc_req = cli_main([
        "--input",
        str(missing_xlsx),
        "--rules-a1",
        str(DEFAULT_RULES_A1_JSON),
        "--rules-a2",
        str(DEFAULT_RULES_A2_JSON),
        "--output-dir",
        str(tmp_path / "out"),
        "--reports-dir",
        str(tmp_path / "rep"),
        "--require-raw",
    ])
    assert rc_req == 1


def test_math_helpers_involution_and_hedonic_primacy() -> None:
    """Vérifie l'involutivité Lean 4, la symétrie Base 86 et la primauté hédonique Axe X."""
    canonical_pairs = [
        ((0, 2, 2), (0, -2, 2), "AXIAL_INVERSION_CENTRALE"),
        ((-2, 0, 2), (2, 0, 2), "AXIAL_INVERSION_CENTRALE"),
        ((-1, 1, 2), (1, -1, 2), "DIAGONAL_INVERSION_CENTRALE"),
        ((1, 1, 2), (-1, -1, 2), "DIAGONAL_INVERSION_CENTRALE"),
        ((-1, 5, 4), (5, -1, 4), "CONTROLATERAL_DIRECT_Td"),
        ((1, 7, 5), (-7, -1, 5), "CONTROLATERAL_INVERSE_Ti"),
    ]
    for p, expected_ant, expected_sym in canonical_pairs:
        assert antagonist_point(*p) == expected_ant
        assert antagonist_point(*expected_ant) == p
        assert classify_symmetry_base86(p[0], p[1]) == expected_sym
        assert classify_symmetry_base86(expected_ant[0], expected_ant[1]) == expected_sym

    for z in range(6):
        c = (0, 0, z)
        assert antagonist_point(*c) == c
        assert classify_symmetry_base86(0, 0) == "AUTO_DUAL_CENTRE"

    # Primauté hédonique lexicographique de l'Axe X
    assert compute_hedonic_polarity(5, -1) == "POSITIVE"
    assert compute_hedonic_polarity(1, 1) == "POSITIVE"
    assert compute_hedonic_polarity(-1, 5) == "NEGATIVE"
    assert compute_hedonic_polarity(-7, -1) == "NEGATIVE"
    assert compute_hedonic_polarity(0, 2) == "POSITIVE"
    assert compute_hedonic_polarity(0, -2) == "NEGATIVE"
    assert compute_hedonic_polarity(0, 0) == "NEUTRE"


@pytest.mark.skipif(
    not _has_source_xlsx(),
    reason="Classeur source CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx absent localement",
)
def test_decouple_antagonism_end_to_end(tmp_path: Path) -> None:
    """Vérifie tous les critères Go/No-Go A3, l'involutivité, le Bloc B et la cohérence VAD."""
    out_dir = tmp_path / "out_a3"
    rep_dir = tmp_path / "rep_a3"
    a2_out_dir = tmp_path / "out_a2"
    a2_rep_dir = tmp_path / "rep_a2"

    repatriate_z67_base86(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_a1_json=DEFAULT_RULES_A1_JSON,
        rules_a2_json=DEFAULT_RULES_A2_JSON,
        output_dir=a2_out_dir,
        reports_dir=a2_rep_dir,
        require_raw=True,
    )
    bilan = decouple_antagonism_base86(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_a1_json=DEFAULT_RULES_A1_JSON,
        rules_a2_json=DEFAULT_RULES_A2_JSON,
        output_dir=out_dir,
        reports_dir=rep_dir,
        require_raw=True,
    )
    assert bilan is not None
    assert bilan["statut_global"] == "GO_PASS"
    assert all(bilan["go_nogo"].values())

    active_cols, active_rows = _read_csv(out_dir / "base86_grille_active_a3.csv")
    ancres_cols, ancres_rows = _read_csv(out_dir / "lexicon_86_ancres_a3.csv")
    corr_cols, corr_rows = _read_csv(out_dir / "03_46_Correspondances_Base86.csv")
    paires_cols, paires_rows = _read_csv(out_dir / "paires_lexicales_symetriques_a3.csv")
    vad_cols, vad_rows = _read_csv(rep_dir / "audit_vad_discordances.csv")
    _, a2_rows = _read_csv(a2_out_dir / "base86_grille_active_a2.csv")

    # 1. Effectifs exacts et pureté socle canonique Z <= 2 (Z0=1, Z1=1, Z2=9)
    assert len(active_rows) == 582
    assert sum(1 for r in active_rows if r["statut_bassin"] == "ANCRE_86") == 86
    assert sum(1 for r in active_rows if r["statut_bassin"] == "COMPLEMENT_Z05") == 376
    assert sum(1 for r in active_rows if r["statut_bassin"] == "RAPATRIE_Z67") == 120
    for z_val, exp_cnt in ((0, 1), (1, 1), (2, 9)):
        z_rows = [r for r in active_rows if int(r["Z_86"]) == z_val]
        assert len(z_rows) == exp_cnt
        assert all(r["statut_bassin"] == "ANCRE_86" for r in z_rows)
    assert all(
        int(r["Y_86"]) < 0
        for r in active_rows
        if r.get("modulateur_clinique") == "inhibition_motrice"
    )
    assert len(ancres_rows) == 86
    assert len(corr_rows) == 46
    assert dict(Counter(r["type_symetrie_base86"] for r in corr_rows)) == EXPECTED_46_SYMMETRY_COUNTS
    assert len(paires_rows) == 137
    assert len(vad_rows) == 22

    # 2. Absence des colonnes ambiguës legacy et 0 occurrence résiduelle des anciens statuts
    forbidden_cols = {
        "statut_antagonisme_lexical",
        "antagoniste_lexical_fr",
        "pair_id_involutif",
        "coherence_groupe_paire_lexicale",
    }
    assert forbidden_cols.isdisjoint(set(active_cols))
    assert forbidden_cols.isdisjoint(set(ancres_cols))

    for csv_name in (
        out_dir / "base86_grille_active_a3.csv",
        out_dir / "lexicon_86_ancres_a3.csv",
        out_dir / "03_46_Correspondances_Base86.csv",
        out_dir / "paires_lexicales_symetriques_a3.csv",
        rep_dir / "audit_vad_discordances.csv",
    ):
        raw_txt = csv_name.read_text(encoding="utf-8-sig")
        for forbidden_status in FORBIDDEN_LEGACY_CONFLICT_STATUSES:
            assert forbidden_status not in raw_txt

    # 3. Bloc A : 100 % involutif + héritage exact + concordance Lean 4
    anchors_by_id = {int(r["ancre_86_id"]): r for r in ancres_rows}
    anchors_by_coord = {
        (int(r["X_86"]), int(r["Y_86"]), int(r["Z_86"])): r for r in ancres_rows
    }
    assert len(anchors_by_id) == 86
    assert len(anchors_by_coord) == 86

    for r in active_rows:
        aid = int(r["ancre_86_id"])
        anc = anchors_by_id[aid]
        x, y, z = int(anc["X_86"]), int(anc["Y_86"]), int(anc["Z_86"])
        ant_coord = antagonist_point(x, y, z)
        ant_anc = anchors_by_coord[ant_coord]
        assert int(r["X_86"]) == x
        assert int(r["Y_86"]) == y
        assert int(r["Z_86"]) == z
        assert r["coord_86"] == f"({x},{y},{z})"
        assert int(r["antagoniste_regulateur_86_id"]) == int(ant_anc["ancre_86_id"])
        assert r["antagoniste_regulateur_86_label"] == ant_anc["terme_fr"]
        assert r["antagoniste_regulateur_coord_86"] == f"({ant_coord[0]},{ant_coord[1]},{ant_coord[2]})"
        assert r["type_symetrie_base86"] == classify_symmetry_base86(x, y)
        # Double application involutive
        ant_of_ant = anchors_by_id[int(ant_anc["antagoniste_regulateur_86_id"])]
        assert int(ant_of_ant["ancre_86_id"]) == aid

    # Cas canoniques cités dans le cahier des charges (après réinjection Z2 -> Z3..Z5)
    by_norm = {r["terme_fr_norm"].strip().lower(): r for r in active_rows}
    hargne = by_norm["hargne"]
    assert hargne["ancre_86_label"] == "Haine"
    assert hargne["coord_86"] == "(-1,5,4)"
    assert hargne["antagoniste_regulateur_86_label"] == "Affection"
    assert hargne["antagoniste_regulateur_coord_86"] == "(5,-1,4)"
    assert hargne["antonyme_lexical_fr"] == "tendresse"
    assert hargne["alignement_geo_lexical"] == "ALIGNEMENT_ISOMORPHE"

    courroux = by_norm["courroux"]
    assert courroux["ancre_86_label"] == "Exaspération"
    assert courroux["coord_86"] == "(-2,2,3)"
    assert courroux["antagoniste_regulateur_86_label"] == "Détente"
    assert courroux["antagoniste_regulateur_coord_86"] == "(2,-2,3)"
    assert courroux["antonyme_lexical_fr"] == "tranquillité"
    assert courroux["alignement_geo_lexical"] == "ALIGNEMENT_ISOMORPHE"

    gaiete = by_norm["gaieté"]
    maussaderie = by_norm["maussaderie"]
    assert gaiete["antonyme_lexical_fr"] == "maussaderie"
    assert maussaderie["antonyme_lexical_fr"] == "gaieté"
    assert gaiete["pair_id_lexical"] == maussaderie["pair_id_lexical"] != ""
    assert gaiete["alignement_geo_lexical"] == "DIVERGENCE_SEMANTIQUE_DOCUMENTEE"

    motivation = by_norm["motivation"]
    demotivation = by_norm["démotivation"]
    assert motivation["antonyme_lexical_fr"] == "démotivation"
    assert motivation["pair_id_lexical"] == demotivation["pair_id_lexical"] != ""
    assert motivation["alignement_geo_lexical"] == "DIVERGENCE_SEMANTIQUE_DOCUMENTEE"

    ressentiment = by_norm["ressentiment"]
    reconnaissance = by_norm["reconnaissance"]
    assert ressentiment["ancre_86_label"] == "Haine"
    assert reconnaissance["ancre_86_label"] == "Affection"
    assert ressentiment["pair_id_lexical"] == reconnaissance["pair_id_lexical"] != ""
    assert ressentiment["alignement_geo_lexical"] == "ALIGNEMENT_ISOMORPHE"

    # 4. Bloc B : symétrie stricte et appartenance interne de tous les pair_id_lexical
    by_lex_pid: dict[str, list[dict[str, str]]] = {}
    for r in active_rows:
        assert r["alignement_geo_lexical"] in ALLOWED_ALIGNEMENT_GEO_LEXICAL
        pid = r["pair_id_lexical"].strip()
        if pid:
            by_lex_pid.setdefault(pid, []).append(r)
        if r["type_symetrie_base86"] == "AUTO_DUAL_CENTRE":
            assert r["antonyme_lexical_fr"] != r["terme_fr_norm"]

    assert len(by_lex_pid) == 137
    for pid, pair_rows in by_lex_pid.items():
        assert len(pair_rows) == 2, f"{pid} a {len(pair_rows)} lignes"
        a, b = pair_rows[0], pair_rows[1]
        assert a["id_global"] != b["id_global"]
        assert a["antonyme_lexical_fr"] == b["terme_fr_norm"]
        assert b["antonyme_lexical_fr"] == a["terme_fr_norm"]
        assert a["alignement_geo_lexical"] == b["alignement_geo_lexical"]

    # 5. Recalcul indépendant des moyennes pondérées VAD sur 5 bassins représentatifs
    by_anchor_rows: dict[int, list[dict[str, str]]] = {}
    for r in active_rows:
        by_anchor_rows.setdefault(int(r["ancre_86_id"]), []).append(r)

    corr_by_anchor: dict[int, tuple[dict[str, str], str]] = {}
    for c in corr_rows:
        corr_by_anchor[int(c["ancre_A_id"])] = (c, "A")
        corr_by_anchor[int(c["ancre_B_id"])] = (c, "B")
    assert len(corr_by_anchor) == 86

    for anchor_label in ("Joie", "Colère", "Désir", "Affection", "Ouverture"):
        anc_id = int(by_norm[anchor_label.lower()]["ancre_86_id"])
        crow, side = corr_by_anchor[anc_id]
        b_rows = by_anchor_rows[anc_id]
        assert int(crow[f"nb_bassin_{side}"]) == len(b_rows)
        for metric in ("valence", "arousal", "dominance"):
            num = 0.0
            den = 0.0
            for br in b_rows:
                v_str = br[f"nrc_{metric}"].strip()
                if v_str:
                    w = BASSIN_VAD_WEIGHTS[br["statut_bassin"]]
                    num += w * float(v_str)
                    den += w
            csv_val = crow[f"nrc_{metric}_moy_pond_{side}"].strip()
            if den == 0.0:
                assert csv_val == ""
            else:
                assert float(csv_val) == pytest.approx(round(num / den, 4), abs=1e-6)

    # 6. Préservation intégrale VAD vs A2, absence des colonnes E/I et cohérence ancres périphériques
    removed_ie_cols = {"A_ring", "beta_EI", "ei_regime"}
    removed_ie_corr_cols = {
        "A_ring_A",
        "beta_EI_A",
        "ei_regime_A",
        "A_ring_B",
        "beta_EI_B",
        "ei_regime_B",
    }
    assert removed_ie_cols.isdisjoint(set(active_cols))
    assert removed_ie_cols.isdisjoint(set(ancres_cols))
    assert removed_ie_cols.isdisjoint(set(vad_cols))
    assert removed_ie_corr_cols.isdisjoint(set(corr_cols))

    a2_by_id = {r["id_global"]: r for r in a2_rows}
    for r in active_rows:
        prev = a2_by_id[r["id_global"]]
        for col in (
            "nrc_valence",
            "nrc_arousal",
            "nrc_dominance",
            "fancat_valence_mean",
            "fancat_arousal_mean",
        ):
            val_a3 = r[col].strip()
            val_a2 = prev[col].strip()
            if val_a2 == "":
                assert val_a3 == ""
            else:
                assert float(val_a3) == pytest.approx(float(val_a2), abs=1e-9)

    periph_eval = [
        r for r in ancres_rows if r["coherence_valence_ancre"] in {"COHERENT", "DISCORDANT"}
    ]
    assert len(periph_eval) == 73
    assert all(r["coherence_valence_ancre"] == "COHERENT" for r in periph_eval)

    # 7. Vérification SQLite (double-quotage de "03_46_Correspondances_Base86")
    conn = sqlite3.connect(str(out_dir / "base86_clinique_a3.sqlite"))
    try:
        assert conn.execute('SELECT COUNT(*) FROM "base86_grille_active_a3"').fetchone()[0] == 582
        assert conn.execute('SELECT COUNT(*) FROM "lexicon_86_ancres_a3"').fetchone()[0] == 86
        assert conn.execute('SELECT COUNT(*) FROM "03_46_Correspondances_Base86"').fetchone()[0] == 46
        assert conn.execute('SELECT COUNT(*) FROM "paires_lexicales_symetriques_a3"').fetchone()[0] == 137
        assert conn.execute('SELECT COUNT(*) FROM "audit_vad_discordances"').fetchone()[0] == 22

        tables = [
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        ]
        for tbl in tables:
            t_rows = conn.execute(f'SELECT * FROM "{tbl}"').fetchall()
            for row in t_rows:
                for cell in row:
                    if cell is not None:
                        s = str(cell)
                        for forbidden_status in FORBIDDEN_LEGACY_CONFLICT_STATUSES:
                            assert forbidden_status not in s
    finally:
        conn.close()


@pytest.mark.skipif(
    not _has_source_xlsx(),
    reason="Classeur source CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx absent localement",
)
def test_determinism_bit_for_bit(tmp_path: Path) -> None:
    """Vérifie le déterminisme bit-à-bit de tous les livrables A3."""
    out1, rep1 = tmp_path / "run1", tmp_path / "rep1"
    out2, rep2 = tmp_path / "run2", tmp_path / "rep2"

    decouple_antagonism_base86(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_a1_json=DEFAULT_RULES_A1_JSON,
        rules_a2_json=DEFAULT_RULES_A2_JSON,
        output_dir=out1,
        reports_dir=rep1,
        require_raw=True,
    )
    decouple_antagonism_base86(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_a1_json=DEFAULT_RULES_A1_JSON,
        rules_a2_json=DEFAULT_RULES_A2_JSON,
        output_dir=out2,
        reports_dir=rep2,
        require_raw=True,
    )

    for fname in (
        "base86_grille_active_a3.csv",
        "lexicon_86_ancres_a3.csv",
        "03_46_Correspondances_Base86.csv",
        "paires_lexicales_symetriques_a3.csv",
    ):
        assert _sha256(out1 / fname) == _sha256(out2 / fname)

    for rname in (
        "audit_vad_discordances.csv",
        "bilan_micro_passe_a3.json",
        "rapport_micro_passe_a3.md",
    ):
        assert _sha256(rep1 / rname) == _sha256(rep2 / rname)
