#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests bloquants pour la Micro-passe A2 (`scripts/repatriate_z67_base86.py`)."""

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

from scripts.repatriate_z67_base86 import (  # noqa: E402
    ALLOWED_MODULATEURS_CLINIQUES,
    CENTRAL_ANCHOR_IDS,
    DEFAULT_INPUT_XLSX,
    DEFAULT_RULES_A1_JSON,
    DEFAULT_RULES_A2_JSON,
    DEFAULT_RULES_Z01_JSON,
    DEFAULT_RULES_Z2_JSON,
    main as cli_main,
    repatriate_z67_base86,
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


@pytest.mark.skipif(
    not _has_source_xlsx(),
    reason="Classeur source CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx absent localement",
)
def test_repatriate_z67_end_to_end(tmp_path: Path) -> None:
    """Vérifie tous les critères Go/No-Go, l'involution active et les effectifs A2."""
    out_dir = tmp_path / "out"
    rep_dir = tmp_path / "reports"

    bilan = repatriate_z67_base86(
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

    active_rows = _read_csv(out_dir / "base86_grille_active_a2.csv")
    arch_rows = _read_csv(out_dir / "archive_hors_clinique_z67.csv")
    quar_z67_rows = _read_csv(out_dir / "quarantine_non_affectif_z67.csv")
    quar_all_rows = _read_csv(out_dir / "quarantine_non_affectif_a2_complet.csv")
    corr_rows = _read_csv(out_dir / "correspondances_46_prototypes_a2_base86.csv")
    paires_rows = _read_csv(out_dir / "paires_involutives_a2_base86.csv")
    paires_l176_rows = _read_csv(out_dir / "paires_ancres_l176_z67_audit.csv")
    ruptures_rows = _read_csv(out_dir / "paires_involutives_ruptures_log.csv")

    # 1. Effectifs exacts A2 (582 actifs + 44 quarantaine + 51 archive = 677)
    assert len(active_rows) == 582
    assert sum(1 for r in active_rows if r["statut_bassin"] == "ANCRE_86") == 86
    assert sum(1 for r in active_rows if r["statut_bassin"] == "COMPLEMENT_Z05") == 376
    assert sum(1 for r in active_rows if r["statut_bassin"] == "RAPATRIE_Z67") == 120
    assert len(quar_z67_rows) == 6
    assert len(quar_all_rows) == 44
    assert len(arch_rows) == 51
    assert len(active_rows) + len(quar_all_rows) + len(arch_rows) == 677
    assert len(corr_rows) == 46
    assert len(paires_rows) == 134
    assert len(paires_l176_rows) == 46
    assert len(ruptures_rows) == 47

    # 2. Bornage strict Z_86 in {0..5}, ancres Base 86 valides, modulateurs et overrides
    anchors = [r for r in active_rows if r["statut_bassin"] == "ANCRE_86"]
    anchors_by_id = {int(r["ancre_176_id"]): r for r in anchors}
    assert len(anchors_by_id) == 86

    for r in active_rows:
        z86 = int(r["Z_86"])
        assert 0 <= z86 <= 5
        assert int(r["Z"]) == z86
        aid = int(r["ancre_86_id"])
        assert aid in anchors_by_id
        anc = anchors_by_id[aid]
        assert r["ancre_86_label"] == anc["terme_fr"]
        assert int(r["X_86"]) == int(anc["X_crown"])
        assert int(r["Y_86"]) == int(anc["Y_crown"])
        assert r["ensemble_principal"] != "4_RESTANT_NON_CLASSE"

    repat_rows = [r for r in active_rows if r["statut_bassin"] == "RAPATRIE_Z67"]
    assert len(repat_rows) == 120
    for r in repat_rows:
        assert 3 <= int(r["Z_86"]) <= 5
        assert int(r["Z_origine"]) in (6, 7)
        assert r["modulateur_clinique"] in ALLOWED_MODULATEURS_CLINIQUES
        assert r["ancre_origine_176"] != ""
        same_sub = r["subsector_origine"] == r["subsector_17_v3"]
        if same_sub:
            assert r["override_subsector"] == "False"
        else:
            assert r["override_subsector"] == "True"
            assert r["justification_repatriation"].strip() != ""

    # Pureté du socle canonique Z0, Z1, Z2 (Z0=1, Z1=1, Z2=9, 0 satellite)
    for z_val, expected_cnt in ((0, 1), (1, 1), (2, 9)):
        z_rows = [r for r in active_rows if int(r["Z_86"]) == z_val]
        assert len(z_rows) == expected_cnt
        assert all(r["statut_bassin"] == "ANCRE_86" for r in z_rows)

    reinjected_z01 = [
        r for r in active_rows
        if r["statut_bassin"] == "COMPLEMENT_Z05" and int(r["Z_origine"]) in (0, 1)
    ]
    assert len(reinjected_z01) == 10
    assert all(3 <= int(r["Z_86"]) <= 5 and r["justification_repatriation"].strip() != "" for r in reinjected_z01)

    reinjected_z2 = [
        r for r in active_rows
        if r["statut_bassin"] == "COMPLEMENT_Z05" and int(r["Z_origine"]) == 2
    ]
    assert len(reinjected_z2) == 68
    assert all(3 <= int(r["Z_86"]) <= 5 and r["justification_repatriation"].strip() != "" for r in reinjected_z2)

    # Cohérence clinique UI1 : Sidération/stupeur en #22 Effroi, excitabilité en #18 Euphorie, 0 inhibition_motrice sur Y > 0
    by_id_active = {r["id_global"]: r for r in active_rows}
    assert int(by_id_active["CARTO_0489"]["ancre_86_id"]) == 22
    assert int(by_id_active["CARTO_0491"]["ancre_86_id"]) == 22
    assert int(by_id_active["CARTO_0460"]["ancre_86_id"]) == 18
    assert all(
        int(r["Y_86"]) < 0
        for r in active_rows
        if r.get("modulateur_clinique") == "inhibition_motrice"
    )

    # 3. Vérification indépendante de l'involution active (0 lien vers archivé/inexistant)
    active_norms = {r["terme_fr_norm"].strip().lower() for r in active_rows}
    archived_or_quar_norms = {
        r["terme_fr_norm"].strip().lower() for r in arch_rows + quar_all_rows
    }
    assert active_norms.isdisjoint(archived_or_quar_norms)

    by_pid: dict[str, list[dict[str, str]]] = {}
    for r in active_rows:
        pid = r["pair_id_involutif"].strip()
        if pid:
            by_pid.setdefault(pid, []).append(r)
            ant = r["antagoniste_lexical_fr"].strip().lower()
            assert ant in active_norms
            assert ant not in archived_or_quar_norms

    for pid, rows in by_pid.items():
        if pid.startswith("CENTRE_") or (
            len(rows) == 1
            and int(rows[0]["ancre_86_id"]) in CENTRAL_ANCHOR_IDS
            and rows[0]["statut_bassin"] == "ANCRE_86"
        ):
            assert len(rows) == 1
            assert rows[0]["antagoniste_lexical_fr"].strip().lower() == rows[0]["terme_fr_norm"].strip().lower()
        else:
            assert len(rows) == 2
            a, b = rows[0], rows[1]
            assert a["antagoniste_lexical_fr"].strip().lower() == b["terme_fr_norm"].strip().lower()
            assert b["antagoniste_lexical_fr"].strip().lower() == a["terme_fr_norm"].strip().lower()

    for p in paires_rows:
        if p["statut_paire_a2"] == "PAIRE_ACTIVE_BASE86":
            assert p["lien_actif_base86"] == "1"
            assert p["terme_a"].strip().lower() in active_norms
            assert p["terme_b"].strip().lower() in active_norms
            assert p["pair_id_involutif"] in by_pid
        else:
            assert p["lien_actif_base86"] == "0"
            assert p["pair_id_involutif"] not in by_pid

    for p in paires_l176_rows:
        if p["statut_paire_a2"] == "PAIRE_ACTIVE_BASE86":
            assert p["lien_actif_base86"] == "1"
            assert p["terme_a"].strip().lower() in active_norms
            assert p["terme_b"].strip().lower() in active_norms
            assert p["pair_id_involutif"] in by_pid
        else:
            assert p["lien_actif_base86"] == "0"
            assert p["pair_id_involutif"] not in by_pid

    # 4. Ancres vides : 18/86 brut -> 21/86 A1 -> 8/75 peuplables A2 (+ 11 ancres canoniques Z0-Z2 pures)
    anc_cmp = bilan["comparaison_ancres_vides"]
    assert anc_cmp["avant_a1_brut_z05"]["nb_ancres_vides"] == 18
    assert anc_cmp["apres_a1_clinique_z05"]["nb_ancres_vides"] == 21
    assert anc_cmp["apres_a2_clinique_base86"]["nb_ancres_vides"] == 8
    assert anc_cmp["apres_a2_clinique_base86"]["total_ancres_peuplables"] == 75
    assert anc_cmp["apres_a2_clinique_base86"]["nb_ancres_canoniques_pures_z012"] == 11
    assert anc_cmp["apres_a2_clinique_base86"]["nb_ancres_prototypiques_pures_z2"] == 9
    assert len(anc_cmp["ancres_nouvellement_peuplees_a2"]) == 13

    # 5. Vérification SQLite
    conn = sqlite3.connect(str(out_dir / "base86_clinique_a2.sqlite"))
    try:
        assert conn.execute("SELECT COUNT(*) FROM base86_grille_active_a2").fetchone()[0] == 582
        assert conn.execute("SELECT COUNT(*) FROM archive_hors_clinique_z67").fetchone()[0] == 51
        assert conn.execute("SELECT COUNT(*) FROM quarantine_non_affectif_z67").fetchone()[0] == 6
        assert conn.execute("SELECT COUNT(*) FROM quarantine_non_affectif_a2_complet").fetchone()[0] == 44
        assert conn.execute("SELECT COUNT(*) FROM paires_involutives_a2_base86").fetchone()[0] == 134
        assert conn.execute("SELECT COUNT(*) FROM paires_ancres_l176_z67_audit").fetchone()[0] == 46
        assert conn.execute("SELECT COUNT(*) FROM paires_involutives_ruptures_log").fetchone()[0] == 47
    finally:
        conn.close()


@pytest.mark.skipif(
    not _has_source_xlsx(),
    reason="Classeur source CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE.xlsx absent localement",
)
def test_determinism_and_guardrails(tmp_path: Path) -> None:
    """Vérifie le déterminisme bit-à-bit et les 4 garde-fous de validation A2."""
    out1, rep1 = tmp_path / "run1", tmp_path / "rep1"
    out2, rep2 = tmp_path / "run2", tmp_path / "rep2"

    repatriate_z67_base86(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_a1_json=DEFAULT_RULES_A1_JSON,
        rules_a2_json=DEFAULT_RULES_A2_JSON,
        output_dir=out1,
        reports_dir=rep1,
        require_raw=True,
    )
    repatriate_z67_base86(
        input_xlsx=DEFAULT_INPUT_XLSX,
        rules_a1_json=DEFAULT_RULES_A1_JSON,
        rules_a2_json=DEFAULT_RULES_A2_JSON,
        output_dir=out2,
        reports_dir=rep2,
        require_raw=True,
    )

    for fname in (
        "base86_grille_active_a2.csv",
        "archive_hors_clinique_z67.csv",
        "quarantine_non_affectif_z67.csv",
        "quarantine_non_affectif_a2_complet.csv",
        "correspondances_46_prototypes_a2_base86.csv",
        "paires_involutives_a2_base86.csv",
        "paires_ancres_l176_z67_audit.csv",
        "paires_involutives_ruptures_log.csv",
    ):
        assert _sha256(out1 / fname) == _sha256(out2 / fname)

    for rname in ("bilan_micro_passe_a2.json", "rapport_micro_passe_a2.md"):
        assert _sha256(rep1 / rname) == _sha256(rep2 / rname)

    base_rules = json.loads(DEFAULT_RULES_A2_JSON.read_text(encoding="utf-8"))

    # Garde-fou 1 : changement de subsector sans override_subsector=True
    bad_ovr = json.loads(json.dumps(base_rules))
    for entry in bad_ovr["repatriations"]:
        if entry["override_subsector"]:
            entry["override_subsector"] = False
            break
    p1 = tmp_path / "bad_ovr.json"
    p1.write_text(json.dumps(bad_ovr), encoding="utf-8")
    with pytest.raises(ValueError, match="subsector_17_v3"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=p1,
            output_dir=tmp_path / "o1",
            reports_dir=tmp_path / "r1",
            require_raw=True,
        )

    # Garde-fou 2 : modulateur clinique hors liste autorisée
    bad_mod = json.loads(json.dumps(base_rules))
    bad_mod["repatriations"][0]["modulateur_clinique"] = "modulateur_invente"
    p2 = tmp_path / "bad_mod.json"
    p2.write_text(json.dumps(bad_mod), encoding="utf-8")
    with pytest.raises(ValueError, match="Modulateur clinique invalide"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=p2,
            output_dir=tmp_path / "o2",
            reports_dir=tmp_path / "r2",
            require_raw=True,
        )

    # Garde-fou 3 : omission d'une ligne Z6-Z7
    bad_missing = json.loads(json.dumps(base_rules))
    bad_missing["archive_hors_clinique_z67"].pop()
    p3 = tmp_path / "bad_missing.json"
    p3.write_text(json.dumps(bad_missing), encoding="utf-8")
    with pytest.raises(ValueError, match="Partition Z6-Z7 incomplète"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=p3,
            output_dir=tmp_path / "o3",
            reports_dir=tmp_path / "r3",
            require_raw=True,
        )

    # Garde-fou 4 : ciblage d'une ancre Z0/Z1 (Point de Veille id=1, Z=0)
    bad_z0 = json.loads(json.dumps(base_rules))
    bad_z0["repatriations"][0].update({
        "ancre_86_id": 1,
        "ancre_86_label": "Point de Veille",
        "subsector_cible": "centralOperator",
        "X_86": 0,
        "Y_86": 0,
        "Z_86": 0,
    })
    p4 = tmp_path / "bad_z0.json"
    p4.write_text(json.dumps(bad_z0), encoding="utf-8")
    with pytest.raises(ValueError, match="Couche cible hors Z"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=p4,
            output_dir=tmp_path / "o4",
            reports_dir=tmp_path / "r4",
            require_raw=True,
        )

    # Garde-fou 5 : ciblage d'une ancre prototypique Z2 (Colère id=8, Z=2) dans rules_a2
    bad_z2_target = json.loads(json.dumps(base_rules))
    bad_z2_target["repatriations"][0].update({
        "ancre_86_id": 8,
        "ancre_86_label": "Colère",
        "subsector_cible": "diagonalAgenticConfront",
        "X_86": -1,
        "Y_86": 1,
        "Z_86": 2,
    })
    p5 = tmp_path / "bad_z2_target.json"
    p5.write_text(json.dumps(bad_z2_target), encoding="utf-8")
    with pytest.raises(ValueError, match="Couche cible hors Z"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=p5,
            output_dir=tmp_path / "o5",
            reports_dir=tmp_path / "r5",
            require_raw=True,
        )

    # Garde-fou 6 : omission d'un complément Z2 ou ciblage d'une ancre Z2 dans rules_z2
    base_z2_rules = json.loads(DEFAULT_RULES_Z2_JSON.read_text(encoding="utf-8"))
    bad_z2_missing = json.loads(json.dumps(base_z2_rules))
    bad_z2_missing["reinjections"].pop()
    p6 = tmp_path / "bad_z2_missing.json"
    p6.write_text(json.dumps(bad_z2_missing), encoding="utf-8")
    with pytest.raises(ValueError, match="Partition compléments Z=2 incomplète"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=DEFAULT_RULES_A2_JSON,
            rules_z2_json=p6,
            output_dir=tmp_path / "o6",
            reports_dir=tmp_path / "r6",
            require_raw=True,
        )

    bad_z2_loop = json.loads(json.dumps(base_z2_rules))
    bad_z2_loop["reinjections"][0].update({
        "ancre_86_id": 3,
        "ancre_86_label": "Anticipation",
        "subsector_cible": "centralOperator",
        "X_86": 0,
        "Y_86": 0,
        "Z_86": 2,
    })
    p7 = tmp_path / "bad_z2_loop.json"
    p7.write_text(json.dumps(bad_z2_loop), encoding="utf-8")
    with pytest.raises(ValueError, match="Couche cible hors Z"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=DEFAULT_RULES_A2_JSON,
            rules_z2_json=p7,
            output_dir=tmp_path / "o7",
            reports_dir=tmp_path / "r7",
            require_raw=True,
        )

    # Garde-fou 7 : rules_z01 incomplet, ciblant Z<=2, et inhibition_motrice sur Y > 0
    base_z01_rules = json.loads(DEFAULT_RULES_Z01_JSON.read_text(encoding="utf-8"))
    bad_z01_missing = json.loads(json.dumps(base_z01_rules))
    bad_z01_missing["reinjections"].pop()
    p8 = tmp_path / "bad_z01_missing.json"
    p8.write_text(json.dumps(bad_z01_missing), encoding="utf-8")
    with pytest.raises(ValueError, match="Partition compléments Z"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=DEFAULT_RULES_A2_JSON,
            rules_z01_json=p8,
            output_dir=tmp_path / "o8",
            reports_dir=tmp_path / "r8",
            require_raw=True,
        )

    bad_z01_loop = json.loads(json.dumps(base_z01_rules))
    bad_z01_loop["reinjections"][0].update({
        "ancre_86_id": 2,
        "ancre_86_label": "Surprise",
        "subsector_cible": "centralOperator",
        "X_86": 0,
        "Y_86": 0,
        "Z_86": 1,
    })
    p9 = tmp_path / "bad_z01_loop.json"
    p9.write_text(json.dumps(bad_z01_loop), encoding="utf-8")
    with pytest.raises(ValueError, match="Couche cible hors Z"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=DEFAULT_RULES_A2_JSON,
            rules_z01_json=p9,
            output_dir=tmp_path / "o9",
            reports_dir=tmp_path / "r9",
            require_raw=True,
        )

    bad_inhib = json.loads(json.dumps(base_rules))
    for entry in bad_inhib["repatriations"]:
        if entry["modulateur_clinique"] == "inhibition_motrice":
            entry.update({
                "ancre_86_id": 21,
                "ancre_86_label": "Panique",
                "subsector_cible": "lateralActiveContest",
                "X_86": -3,
                "Y_86": 1,
                "Z_86": 3,
                "override_subsector": entry["subsector_origine"] != "lateralActiveContest",
            })
            break
    p10 = tmp_path / "bad_inhib.json"
    p10.write_text(json.dumps(bad_inhib), encoding="utf-8")
    with pytest.raises(ValueError, match="inhibition_motrice sur Y > 0"):
        repatriate_z67_base86(
            input_xlsx=DEFAULT_INPUT_XLSX,
            rules_a1_json=DEFAULT_RULES_A1_JSON,
            rules_a2_json=p10,
            output_dir=tmp_path / "o10",
            reports_dir=tmp_path / "r10",
            require_raw=True,
        )
