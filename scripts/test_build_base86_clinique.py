#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests bloquants pour la Micro-passe A1 (`scripts/build_base86_clinique.py`)."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_base86_clinique import (  # noqa: E402
    DEFAULT_INPUT_XLSX,
    DEFAULT_RULES_JSON,
    EXPECTED_PURGE_SET4_IDS,
    build_base86_clinique,
    main as cli_main,
)


def _has_source_xlsx() -> bool:
    return DEFAULT_INPUT_XLSX.is_file()


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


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
        "--rules",
        str(DEFAULT_RULES_JSON),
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
        "--rules",
        str(DEFAULT_RULES_JSON),
        "--output-dir",
        str(tmp_path / "out"),
        "--reports-dir",
        str(tmp_path / "rep"),
        "--require-raw",
    ])
    assert rc_req == 1


@pytest.mark.skipif(
    not _has_source_xlsx(),
    reason="Classeur source CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx absent localement",
)
def test_build_base86_clinique_end_to_end(tmp_path: Path) -> None:
    """Vérifie tous les critères Go/No-Go et la réconciliation exacte A1."""
    out_dir = tmp_path / "out"
    rep_dir = tmp_path / "reports"

    bilan = build_base86_clinique(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_json=DEFAULT_RULES_JSON,
        output_dir=out_dir,
        reports_dir=rep_dir,
        require_raw=True,
    )
    assert bilan is not None
    assert bilan["statut_global"] == "GO_PASS"
    assert all(bilan["go_nogo"].values())

    active_rows = _read_csv(out_dir / "base86_grille_active_z05.csv")
    ancres_rows = _read_csv(out_dir / "lexicon_86_ancres.csv")
    quar_rows = _read_csv(out_dir / "quarantine_non_affectif.csv")
    mod_rows = _read_csv(out_dir / "modulateurs_dispositionnels.csv")
    mod_paires_rows = _read_csv(out_dir / "modulateurs_dispositionnels_paires_35.csv")
    corr_rows = _read_csv(out_dir / "correspondances_46_prototypes_z05.csv")
    paires_rows = _read_csv(out_dir / "paires_involutives_z05.csv")
    audit_rows = _read_csv(rep_dir / "audit_noise_candidates_z05.csv")

    # 1. Socle des 86 ancres
    assert len(ancres_rows) == 86
    assert all(r["registre_lexicon"] == "LEXICON_86" for r in ancres_rows)
    assert all(0 <= int(r["Z"]) <= 5 for r in ancres_rows)
    assert all(r["ensemble_principal"] != "4_RESTANT_NON_CLASSE" for r in ancres_rows)
    assert sum(1 for r in ancres_rows if r["type_geom"] == "Centre") == 6
    assert sum(1 for r in ancres_rows if r["type_geom"] != "Centre") == 80

    by_id_ancres = {r["id_global"]: r for r in ancres_rows}
    for pid, expected_label in (("CARTO_0415", "Injustice"), ("CARTO_0416", "Justice")):
        assert pid in by_id_ancres
        assert by_id_ancres[pid]["terme_fr"] == expected_label
        assert by_id_ancres[pid]["ensemble_principal"] == "LEXICON_86_REFERENCE"

    # 2 & 3. Grille active + Quarantaine = 500 (0 perte silencieuse)
    assert len(active_rows) == 462
    assert len(quar_rows) == 38
    assert len(active_rows) + len(quar_rows) == 500
    assert all(0 <= int(r["Z"]) <= 5 for r in active_rows)
    assert all(r["ensemble_principal"] != "4_RESTANT_NON_CLASSE" for r in active_rows)

    active_ids = {r["id_global"] for r in active_rows}
    quar_ids = {r["id_global"] for r in quar_rows}
    assert len(active_ids & quar_ids) == 0

    set4_quar = [
        r for r in quar_rows if r["motif_quarantaine"] == "non_affectif_set4_sur_grille"
    ]
    assert len(set4_quar) == 22
    assert {r["id_global"] for r in set4_quar} == set(EXPECTED_PURGE_SET4_IDS)

    noise_quar = [
        r for r in quar_rows if r["motif_quarantaine"] != "non_affectif_set4_sur_grille"
    ]
    assert len(noise_quar) == 16
    expected_noise_ids = {
        "CARTO_0360", "CARTO_0346", "CARTO_0322",
        "CARTO_0326", "CARTO_0327", "CARTO_0331", "CARTO_0584",
        "CARTO_0193", "CARTO_0178", "CARTO_0176", "CARTO_0030",
        "CARTO_0231", "CARTO_0232", "CARTO_0534", "CARTO_0540", "CARTO_0061",
    }
    assert {r["id_global"] for r in noise_quar} == expected_noise_ids

    # 3b. Audit candidats (sans suppression automatique)
    assert len(audit_rows) == 146
    assert {r["id_global"] for r in audit_rows}.issubset(active_ids)
    assert sum(int(r["flag_suffixe_isme"]) for r in audit_rows) == 8
    assert sum(int(r["flag_mot_court_le4"]) for r in audit_rows) == 8
    assert sum(int(r["flag_dima_unique_sans_vad"]) for r in audit_rows) == 132

    # 4. Modulateurs dispositionnels découplés de (X, Y, Z)
    assert len(mod_rows) == 70
    assert len(mod_paires_rows) == 35
    assert all(r["registre_lexicon"] == "MODULATEURS_DISPOSITIONNELS" for r in mod_rows)
    assert all(r["registre_paire"] == "MODULATEURS_DISPOSITIONNELS" for r in mod_paires_rows)
    assert {"Z", "X_crown", "Y_crown", "ancre_176_id"}.isdisjoint(mod_rows[0].keys())
    assert {"Z_a", "Z_b", "ancre_a_label", "ancre_b_label"}.isdisjoint(mod_paires_rows[0].keys())

    # 5. Correspondances et paires Z<=5 + SQLite
    assert len(corr_rows) == 46
    assert len(paires_rows) == 120

    conn = sqlite3.connect(str(out_dir / "base86_clinique.sqlite"))
    try:
        assert conn.execute("SELECT COUNT(*) FROM base86_grille_active_z05").fetchone()[0] == 462
        assert conn.execute("SELECT COUNT(*) FROM lexicon_86_ancres").fetchone()[0] == 86
        assert conn.execute("SELECT COUNT(*) FROM quarantine_non_affectif").fetchone()[0] == 38
        assert conn.execute("SELECT COUNT(*) FROM modulateurs_dispositionnels").fetchone()[0] == 70
        assert conn.execute("SELECT COUNT(*) FROM modulateurs_dispositionnels_paires_35").fetchone()[0] == 35
        assert conn.execute("SELECT COUNT(*) FROM audit_noise_candidates_z05").fetchone()[0] == 146
    finally:
        conn.close()


@pytest.mark.skipif(
    not _has_source_xlsx(),
    reason="Classeur source CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx absent localement",
)
def test_determinism_and_anchor_guard(tmp_path: Path) -> None:
    """Vérifie le déterminisme bit-à-bit des CSV/JSON et le refus si une règle cible une ancre."""
    out1 = tmp_path / "run1"
    rep1 = tmp_path / "rep1"
    out2 = tmp_path / "run2"
    rep2 = tmp_path / "rep2"

    build_base86_clinique(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_json=DEFAULT_RULES_JSON,
        output_dir=out1,
        reports_dir=rep1,
        require_raw=True,
    )
    build_base86_clinique(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_json=DEFAULT_RULES_JSON,
        output_dir=out2,
        reports_dir=rep2,
        require_raw=True,
    )

    for fname in (
        "base86_grille_active_z05.csv",
        "lexicon_86_ancres.csv",
        "quarantine_non_affectif.csv",
        "modulateurs_dispositionnels.csv",
        "modulateurs_dispositionnels_paires_35.csv",
        "correspondances_46_prototypes_z05.csv",
        "paires_involutives_z05.csv",
    ):
        assert _sha256(out1 / fname) == _sha256(out2 / fname)

    assert _sha256(rep1 / "audit_noise_candidates_z05.csv") == _sha256(
        rep2 / "audit_noise_candidates_z05.csv"
    )
    assert _sha256(rep1 / "bilan_micro_passe_a1.json") == _sha256(
        rep2 / "bilan_micro_passe_a1.json"
    )

    # Garde-fou : une règle tentant de cibler CARTO_0415 doit échouer immédiatement
    bad_rules = json.loads(DEFAULT_RULES_JSON.read_text(encoding="utf-8"))
    bad_rules["categories"][0]["entries"].append({
        "id_global": "CARTO_0415",
        "terme_fr": "Injustice",
        "sous_motif": "test_interdit",
        "justification": "Test garde-fou",
    })
    bad_rules_path = tmp_path / "bad_rules.json"
    bad_rules_path.write_text(json.dumps(bad_rules), encoding="utf-8")

    with pytest.raises(ValueError, match="ancre protégée"):
        build_base86_clinique(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_json=bad_rules_path,
            output_dir=tmp_path / "bad_out",
            reports_dir=tmp_path / "bad_rep",
            require_raw=True,
        )
