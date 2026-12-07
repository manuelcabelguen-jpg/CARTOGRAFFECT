#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests bloquants pour l'export structuré des groupes d'antagonismes et correspondances prototypiques."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import sys

import openpyxl
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.raw_db_consolidation.antagonism_rules import (  # noqa: E402
    classify_subsector_v3,
    compute_lexicon176_antagonist_point,
    load_lexicon176,
)
from python.raw_db_consolidation.export_prototypical_groups import (  # noqa: E402
    CENTRAL_STRATA_FILES,
    GROUP_DEFS,
    OPPOSITE_SUBGROUP_DEFS,
    SUBSECTOR_TO_SUBGROUP_POLE,
    _build_prototype_couples,
    _normalize_lex176_row,
    export_prototypical_groups,
)

RAW_DIR = REPO_ROOT / "data" / "raw"
COMP_SQLITE = RAW_DIR / "lexicon_complementaire_176.sqlite"
GROUPS_DIR = RAW_DIR / "groupes_antagonismes_prototypiques"


def _has_comp_sqlite() -> bool:
    return COMP_SQLITE.is_file()


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_skip_when_sqlite_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Comportement [SKIP] propre (code 0, ou 1 avec --require-raw) si SQLite absent."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    rc = export_prototypical_groups(
        raw_dir=empty_dir, output_dir=tmp_path / "out", require_raw=False
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "[SKIP]" in out

    rc_req = export_prototypical_groups(
        raw_dir=empty_dir, output_dir=tmp_path / "out", require_raw=True
    )
    assert rc_req == 1


def test_group_definitions_cover_all_17_subsectors() -> None:
    """Vérifie sans données raw que les 17 sous-secteurs Option 1A et 92 correspondances 176 sont bijectifs."""
    lex176_ref, _, _ = load_lexicon176(REPO_ROOT)
    normed = [_normalize_lex176_row(r) for r in lex176_ref]
    all_subsectors_176 = {r["subsector_17_v3"] for r in normed}
    assert len(all_subsectors_176) == 17
    assert set(SUBSECTOR_TO_SUBGROUP_POLE) == all_subsectors_176

    couples, slot_info = _build_prototype_couples(normed)
    assert len(couples) == 92
    assert sum(1 for c in couples if c["is_centre"]) == 8
    assert sum(1 for c in couples if not c["is_centre"]) == 84
    assert len(slot_info) == 176


@pytest.mark.skipif(
    not _has_comp_sqlite(),
    reason="Base complémentaire absente localement dans data/raw/ (FAIR4RS)",
)
def test_exported_tree_partition_and_symmetry() -> None:
    """Vérifie la partition exacte, l'arborescence, la symétrie A<->B et les 9 onglets Excel."""
    assert GROUPS_DIR.is_dir()

    synth_path = GROUPS_DIR / "00_SYNTHESE_677_TOUS_GROUPES.csv"
    corresp_path = GROUPS_DIR / "00_TABLE_CORRESPONDANCES_92_PROTOTYPES_176.csv"
    cross_path = GROUPS_DIR / "00_PAIRES_LEXICALES_CROISEES_A_ARBITRER.csv"
    index_md = GROUPS_DIR / "00_INDEX_GROUPES_ET_CORRESPONDANCES.md"
    xlsx_path = GROUPS_DIR / "00_CLASSEUR_GROUPES_PROTOTYPIQUES.xlsx"

    for p in (synth_path, corresp_path, cross_path, index_md, xlsx_path):
        assert p.is_file(), f"Fichier manquant : {p}"

    synth_rows = _read_csv(synth_path)
    assert len(synth_rows) == 677
    assert len({r["terme_fr_norm"] for r in synth_rows}) == 677
    assert sum(1 for r in synth_rows if r["source_registre"] == "LEXICON_176") == 176
    assert sum(1 for r in synth_rows if r["source_registre"] == "COMPLEMENT_176") == 501

    # Somme exacte des 5 groupes géométriques
    expected_counts = {
        "AUTO_DUAL_CENTRE": 60,
        "AXIAL_INVERSION_CENTRALE": 84,
        "DIAGONAL_INVERSION_CENTRALE": 167,
        "CONTROLATERAL_DIRECT_Td": 182,
        "CONTROLATERAL_INVERSE_Ti": 184,
    }
    seen_ids_by_group: set[str] = set()
    for g in GROUP_DEFS:
        g_rows = _read_csv(GROUPS_DIR / g.folder_name / g.all_csv_name)
        assert len(g_rows) == expected_counts[g.type_antagonisme]
        seen_ids_by_group.update(r["id_unifie"] for r in g_rows)
    assert len(seen_ids_by_group) == 677

    # Groupe 01 : strates Z0..Z7 + neutralité pure
    g1_dir = GROUPS_DIR / "01_AUTO_DUAL_CENTRE_Axe_0_0_Z"
    z_sum = 0
    for _, (fname, _) in CENTRAL_STRATA_FILES.items():
        fpath = g1_dir / fname
        assert fpath.is_file()
        z_sum += len(_read_csv(fpath))
    assert z_sum == 60
    neut_rows = _read_csv(g1_dir / "00_neutralite_pure_axe_Z.csv")
    assert len(neut_rows) >= 22
    assert all(r["ensemble_principal"] == "2_NEUTRALITE" for r in neut_rows)
    assert len(_read_csv(g1_dir / "correspondances_axe_0_0_Z0_Z7.csv")) == 8

    # Table globale des 92 correspondances 176
    corresp_rows = _read_csv(corresp_path)
    assert len(corresp_rows) == 92
    covered_176_ids: set[int] = set()
    for cr in corresp_rows:
        covered_176_ids.add(int(cr["id_A"]))
        covered_176_ids.add(int(cr["id_B"]))
    assert covered_176_ids == set(range(1, 177))

    # Groupes 02 à 05 : sous-groupes opposés et cohérence géométrique A <-> B
    sg_corresp_total = 0
    for sg in OPPOSITE_SUBGROUP_DEFS:
        sg_dir = GROUPS_DIR / sg.group_folder / sg.subfolder_name
        all_rows = _read_csv(sg_dir / sg.all_csv_name)
        pole_a = _read_csv(sg_dir / sg.pole_a_csv_name)
        pole_b = _read_csv(sg_dir / sg.pole_b_csv_name)
        sg_corresp = _read_csv(sg_dir / sg.corresp_csv_name)
        sg_corresp_total += len(sg_corresp)

        assert len(pole_a) + len(pole_b) == len(all_rows)
        ids_a = {r["id_unifie"] for r in pole_a}
        ids_b = {r["id_unifie"] for r in pole_b}
        assert (ids_a & ids_b) == set()
        assert (ids_a | ids_b) == {r["id_unifie"] for r in all_rows}

        for ra in pole_a:
            assert ra["subsector_17_v3"] == sg.pole_a_subsector
            (ax, ay, _), t_ant = compute_lexicon176_antagonist_point(
                int(ra["X_crown"]), int(ra["Y_crown"]), int(ra["Z"])
            )
            assert t_ant == sg.type_antagonisme
            assert classify_subsector_v3(ax, ay) == sg.pole_b_subsector

        for rb in pole_b:
            assert rb["subsector_17_v3"] == sg.pole_b_subsector
            (bx, by, _), t_ant = compute_lexicon176_antagonist_point(
                int(rb["X_crown"]), int(rb["Y_crown"]), int(rb["Z"])
            )
            assert t_ant == sg.type_antagonisme
            assert classify_subsector_v3(bx, by) == sg.pole_a_subsector

    assert sg_corresp_total == 84

    # Groupe 06 : Set 4 dispositions hors grille
    s4_rows = _read_csv(GROUPS_DIR / "06_DISPOSITIONS_HORS_GRILLE_176" / "paires_dispositions_set4.csv")
    assert len(s4_rows) == 35

    # Classeur Excel 9 onglets
    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    try:
        assert wb.sheetnames == [
            "0_Index_Synthese",
            "1_92_Correspondances_176",
            "2_Auto_Dual_Centre",
            "3_Axial",
            "4_Diagonal",
            "5_Controlateral_Td",
            "6_Controlateral_Ti",
            "7_Paires_Croisees_A_Arbitrer",
            "8_Dispositions_Set4",
        ]
    finally:
        wb.close()


@pytest.mark.skipif(
    not _has_comp_sqlite(),
    reason="Base complémentaire absente localement dans data/raw/ (FAIR4RS)",
)
def test_export_sha256_idempotence(tmp_path: Path) -> None:
    """Deux exécutions successives doivent produire des .csv et .md strictement identiques (SHA-256)."""
    out_a = tmp_path / "run_a"
    out_b = tmp_path / "run_b"
    assert export_prototypical_groups(raw_dir=RAW_DIR, output_dir=out_a, require_raw=True) == 0
    assert export_prototypical_groups(raw_dir=RAW_DIR, output_dir=out_b, require_raw=True) == 0

    files_a = sorted(
        p.relative_to(out_a)
        for p in out_a.rglob("*")
        if p.is_file() and p.suffix in {".csv", ".md"}
    )
    files_b = sorted(
        p.relative_to(out_b)
        for p in out_b.rglob("*")
        if p.is_file() and p.suffix in {".csv", ".md"}
    )
    assert files_a == files_b
    assert len(files_a) >= 40
    for rel in files_a:
        assert _sha256(out_a / rel) == _sha256(out_b / rel), f"Divergence SHA-256 sur {rel}"
