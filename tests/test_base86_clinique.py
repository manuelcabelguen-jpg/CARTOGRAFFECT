#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Suite de tests automatisés bloquants pour la Base 86 Clinique (Micro-passe A4).

Vérifie :
  - `test_exact_86_anchors`
  - `test_zero_z6_z7_leakage`
  - `test_zero_non_affective_leakage`
  - `test_involution_base86`
  - `test_lexical_pairs_symmetry`
  - `test_conservation_totals`
  ainsi que la structure des 8 onglets Excel, le payload JSON web, le journal des
  rapatriements Z6-Z7, les modulateurs Set 4, le déterminisme SHA-256 et le
  comportement FAIR4RS `[SKIP]`.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Iterator

import openpyxl
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_symetrie_parallele_vs_central import (  # noqa: E402
    DEFAULT_BASSINS_JSON,
    build_parallel_vs_central_audit,
)
from scripts.build_antonym_catalog_a5 import (  # noqa: E402
    DEFAULT_CSV_OUT as DEFAULT_A5_CSV_OUT,
    DEFAULT_JSON_OUT as DEFAULT_A5_JSON_OUT,
    DEFAULT_MD_OUT as DEFAULT_A5_MD_OUT,
    build_antonym_catalog_a5,
)
from scripts.build_base86_clinique import DEFAULT_INPUT_XLSX  # noqa: E402
from scripts.build_base86_viewer_html import (  # noqa: E402
    DEFAULT_HTML_OUT,
    build_base86_viewer_html,
)
from scripts.decouple_antagonism_base86 import (  # noqa: E402
    ALLOWED_ALIGNEMENT_GEO_LEXICAL,
    EXPECTED_46_SYMMETRY_COUNTS,
    FORBIDDEN_LEGACY_CONFLICT_STATUSES,
    antagonist_point,
    classify_symmetry_base86,
)
from scripts.export_base86_clinique_a4 import (  # noqa: E402
    DEFAULT_EXCEL_OUTPUT,
    DEFAULT_EXPORTS_DIR,
    DEFAULT_OUTPUT_DIR,
    SHEET_NAMES,
    export_base86_clinique_a4,
    main as cli_main,
)
from scripts.repatriate_z67_base86 import (  # noqa: E402
    ALLOWED_MODULATEURS_CLINIQUES,
    DEFAULT_RULES_A2_JSON,
)

BASSINS_JSON_PATH = DEFAULT_EXPORTS_DIR / "cartograffect_bassins_86.json"
SEARCH_INDEX_JSON_PATH = DEFAULT_EXPORTS_DIR / "search_index_86.json"
BILAN_A4_JSON_PATH = REPO_ROOT / "reports" / "bilan_micro_passe_a4.json"
USER_LEAK_TOKEN = "dr" + "cab"


def _read_sheet_dicts(wb: openpyxl.Workbook, sheet_name: str) -> tuple[list[str], list[dict[str, Any]]]:
    ws = wb[sheet_name]
    it = ws.iter_rows(values_only=True)
    header = [str(c) for c in next(it)]
    rows: list[dict[str, Any]] = []
    for raw in it:
        if all(v is None for v in raw):
            continue
        rows.append(dict(zip(header, raw)))
    return header, rows


@pytest.fixture(scope="module")
def workbook() -> Iterator[openpyxl.Workbook]:
    assert DEFAULT_EXCEL_OUTPUT.is_file(), f"Classeur manquant : {DEFAULT_EXCEL_OUTPUT}"
    wb = openpyxl.load_workbook(DEFAULT_EXCEL_OUTPUT, data_only=True)
    try:
        yield wb
    finally:
        wb.close()


@pytest.fixture(scope="module")
def bassins_payload() -> dict[str, Any]:
    assert BASSINS_JSON_PATH.is_file(), f"Payload JSON manquant : {BASSINS_JSON_PATH}"
    return json.loads(BASSINS_JSON_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def search_index() -> dict[str, int]:
    assert SEARCH_INDEX_JSON_PATH.is_file(), f"Index JSON manquant : {SEARCH_INDEX_JSON_PATH}"
    return json.loads(SEARCH_INDEX_JSON_PATH.read_text(encoding="utf-8"))


def test_exact_86_anchors(
    workbook: openpyxl.Workbook,
    bassins_payload: dict[str, Any],
) -> None:
    """Exactement 86 ancres LEXICON_86, coordonnées uniques, 0 <= Z <= 5, loi couronne L1."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    anchors = [r for r in active_rows if r["registre_lexicon"] == "LEXICON_86"]
    assert len(anchors) == 86
    assert [r for r in active_rows if r["statut_bassin"] == "ANCRE_86"] == anchors

    ids = {int(a["ancre_86_id"]) for a in anchors}
    assert ids == set(range(1, 87))

    coords = {(int(a["X_86"]), int(a["Y_86"]), int(a["Z_86"])) for a in anchors}
    assert len(coords) == 86

    centres = [a for a in anchors if a["type_geom"] == "Centre"]
    periph = [a for a in anchors if a["type_geom"] != "Centre"]
    assert len(centres) == 6
    assert len(periph) == 80

    for a in anchors:
        x, y, z = int(a["X_86"]), int(a["Y_86"]), int(a["Z_86"])
        assert 0 <= z <= 5
        if z <= 1 or a["type_geom"] == "Centre":
            assert (x, y) == (0, 0)
        else:
            assert abs(x) + abs(y) == 2 * z - 2

    # Parité avec le payload JSON web
    assert list(bassins_payload.keys()) == [str(i) for i in range(1, 87)]
    for a in anchors:
        aid = int(a["ancre_86_id"])
        node = bassins_payload[str(aid)]
        assert node["coord"] == {
            "x": int(a["X_86"]),
            "y": int(a["Y_86"]),
            "z": int(a["Z_86"]),
        }
        assert node["label_fr"] == a["terme_fr"]


def test_zero_z6_z7_leakage(
    workbook: openpyxl.Workbook,
    bassins_payload: dict[str, Any],
    search_index: dict[str, int],
) -> None:
    """0 ligne avec Z > 5 dans 01_Bassins_Cliniques_Actifs et dans les JSON exportés."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    _, corresp_rows = _read_sheet_dicts(workbook, "02_46_Correspondances_Base86")
    _, arch_rows = _read_sheet_dicts(workbook, "07_Archive_Hors_Clinique_Z67")
    _, quar_rows = _read_sheet_dicts(workbook, "06_Quarantaine_Non_Affectif")

    assert all(0 <= int(r["Z_86"]) <= 5 for r in active_rows)
    assert all(0 <= int(c["Z_86"]) <= 5 for c in corresp_rows)
    assert all(int(r["Z"]) in {6, 7} for r in arch_rows)

    for node in bassins_payload.values():
        assert 0 <= int(node["coord"]["z"]) <= 5
        assert 1 <= int(node["antagoniste_regulateur"]["id"]) <= 86

    valid_z_by_id = {int(k): int(v["coord"]["z"]) for k, v in bassins_payload.items()}
    for term_norm, aid in search_index.items():
        assert isinstance(term_norm, str) and term_norm
        assert aid in valid_z_by_id
        assert 0 <= valid_z_by_id[aid] <= 5

    archived_or_quarantined_norms = {
        str(r["terme_fr_norm"]).strip().lower() for r in arch_rows + quar_rows
    }
    assert archived_or_quarantined_norms.isdisjoint(set(search_index.keys()))
    json_norms = {
        m["terme_fr_norm"]
        for node in bassins_payload.values()
        for m in node["bassin_clinique"]
    }
    assert archived_or_quarantined_norms.isdisjoint(json_norms)


def test_zero_non_affective_leakage(
    workbook: openpyxl.Workbook,
    bassins_payload: dict[str, Any],
    search_index: dict[str, int],
) -> None:
    """0 ligne 4_RESTANT_NON_CLASSE ni terme quarantiné/dispositionnel dans les tables actives."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    _, quar_rows = _read_sheet_dicts(workbook, "06_Quarantaine_Non_Affectif")
    mod_cols, mod_rows = _read_sheet_dicts(workbook, "04_Modulateurs_Set4_70")

    assert all(r["ensemble_principal"] != "4_RESTANT_NON_CLASSE" for r in active_rows)

    active_ids = {str(r["id_global"]) for r in active_rows}
    active_norms = {str(r["terme_fr_norm"]).strip().lower() for r in active_rows}
    quar_ids = {str(r["id_global"]) for r in quar_rows}
    quar_norms = {str(r["terme_fr_norm"]).strip().lower() for r in quar_rows}
    mod_ids = {str(r["id_global"]) for r in mod_rows}
    mod_norms = {str(r["terme_fr_norm"]).strip().lower() for r in mod_rows}

    assert active_ids.isdisjoint(quar_ids)
    assert active_norms.isdisjoint(quar_norms)
    assert active_ids.isdisjoint(mod_ids)
    assert active_norms.isdisjoint(mod_norms)
    assert quar_norms.isdisjoint(set(search_index.keys()))
    assert mod_norms.isdisjoint(set(search_index.keys()))

    json_norms = {
        m["terme_fr_norm"]
        for node in bassins_payload.values()
        for m in node["bassin_clinique"]
    }
    assert quar_norms.isdisjoint(json_norms)

    forbidden_spatial_cols = {"Z", "X_crown", "Y_crown", "ancre_176_id", "sur_grille_176"}
    assert forbidden_spatial_cols.isdisjoint(set(mod_cols))


def test_involution_base86(
    workbook: openpyxl.Workbook,
    bassins_payload: dict[str, Any],
) -> None:
    """100 % des 46 correspondances satisfont f(f(p)) == p et conservent Z et le rayon L1."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    _, corresp_rows = _read_sheet_dicts(workbook, "02_46_Correspondances_Base86")

    assert len(corresp_rows) == 46
    assert dict(Counter(c["type_symetrie_base86"] for c in corresp_rows)) == EXPECTED_46_SYMMETRY_COUNTS

    anchors_by_id = {
        int(r["ancre_86_id"]): r
        for r in active_rows
        if r["statut_bassin"] == "ANCRE_86"
    }
    assert len(anchors_by_id) == 86

    for c in corresp_rows:
        id_a = int(c["ancre_A_id"])
        id_b = int(c["ancre_B_id"])
        anc_a = anchors_by_id[id_a]
        anc_b = anchors_by_id[id_b]
        pa = (int(anc_a["X_86"]), int(anc_a["Y_86"]), int(anc_a["Z_86"]))
        pb = (int(anc_b["X_86"]), int(anc_b["Y_86"]), int(anc_b["Z_86"]))

        assert antagonist_point(*pa) == pb
        assert antagonist_point(*pb) == pa
        assert antagonist_point(*antagonist_point(*pa)) == pa
        assert pa[2] == pb[2] == int(c["Z_86"])
        assert (abs(pa[0]) + abs(pa[1])) == (abs(pb[0]) + abs(pb[1]))
        assert classify_symmetry_base86(pa[0], pa[1]) == c["type_symetrie_base86"]
        assert classify_symmetry_base86(pb[0], pb[1]) == c["type_symetrie_base86"]

    # Vérification sur les 86 nœuds JSON et les 582 lignes actives
    for k, node in bassins_payload.items():
        aid = int(k)
        x, y, z = node["coord"]["x"], node["coord"]["y"], node["coord"]["z"]
        ant_id = int(node["antagoniste_regulateur"]["id"])
        ant_node = bassins_payload[str(ant_id)]
        ant_coord = (ant_node["coord"]["x"], ant_node["coord"]["y"], ant_node["coord"]["z"])
        assert antagonist_point(x, y, z) == ant_coord
        assert antagonist_point(*ant_coord) == (x, y, z)
        assert int(ant_node["antagoniste_regulateur"]["id"]) == aid
        assert ant_coord[2] == z
        assert (abs(x) + abs(y)) == (abs(ant_coord[0]) + abs(ant_coord[1]))

    for r in active_rows:
        p = (int(r["X_86"]), int(r["Y_86"]), int(r["Z_86"]))
        ant_id = int(r["antagoniste_regulateur_86_id"])
        anc_ant = anchors_by_id[ant_id]
        p_ant = (int(anc_ant["X_86"]), int(anc_ant["Y_86"]), int(anc_ant["Z_86"]))
        assert antagonist_point(*p) == p_ant
        assert antagonist_point(*p_ant) == p


def test_lexical_pairs_symmetry(workbook: openpyxl.Workbook) -> None:
    """100 % des pair_id_lexical sont bijectifs (cardinalité 2) et internes à la base active."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    _, paires_rows = _read_sheet_dicts(workbook, "03_Paires_Lexicales_Base86")

    by_id = {str(r["id_global"]): r for r in active_rows}
    by_norm = {str(r["terme_fr_norm"]): r for r in active_rows}
    by_pid: dict[str, list[dict[str, Any]]] = {}
    for r in active_rows:
        pid = r.get("pair_id_lexical")
        if pid:
            by_pid.setdefault(str(pid), []).append(r)

    assert len(by_pid) == len(paires_rows) == 137

    for pid, members in by_pid.items():
        assert len(members) == 2, f"Cardinalité != 2 pour {pid}"
        ra, rb = members[0], members[1]
        assert ra["id_global"] != rb["id_global"]
        assert ra["antonyme_lexical_fr"] == rb["terme_fr_norm"]
        assert rb["antonyme_lexical_fr"] == ra["terme_fr_norm"]
        assert ra["alignement_geo_lexical"] == rb["alignement_geo_lexical"]
        assert ra["alignement_geo_lexical"] in ALLOWED_ALIGNEMENT_GEO_LEXICAL

    expected_align = Counter(str(p["alignement_geo_lexical"]) for p in paires_rows)
    assert dict(expected_align) == {
        "EXACT_LEXICON_86": 40,
        "ALIGNEMENT_ISOMORPHE": 42,
        "DIVERGENCE_SEMANTIQUE_DOCUMENTEE": 55,
    }

    for p in paires_rows:
        pid = str(p["pair_id_lexical"])
        ra = by_id[str(p["id_global_a"])]
        rb = by_id[str(p["id_global_b"])]
        assert ra["pair_id_lexical"] == pid
        assert rb["pair_id_lexical"] == pid
        assert by_norm[str(ra["antonyme_lexical_fr"])]["id_global"] == rb["id_global"]
        assert by_norm[str(rb["antonyme_lexical_fr"])]["id_global"] == ra["id_global"]
        assert p["alignement_geo_lexical"] == ra["alignement_geo_lexical"] == rb["alignement_geo_lexical"]


def test_prototypical_crown_z2_anchors_only(
    workbook: openpyxl.Workbook,
    bassins_payload: dict[str, Any],
) -> None:
    """Vérifie Z0=1, Z1=1, Z2=9 (11 ancres canoniques pures et 0 satellite sur Z <= 2)."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    for z_val, expected_cnt in ((0, 1), (1, 1), (2, 9)):
        z_rows = [r for r in active_rows if int(r["Z_86"]) == z_val]
        assert len(z_rows) == expected_cnt
        assert all(r["statut_bassin"] == "ANCRE_86" for r in z_rows)

        z_nodes = [node for node in bassins_payload.values() if int(node["coord"]["z"]) == z_val]
        assert len(z_nodes) == expected_cnt
        assert all(len(node["bassin_clinique"]) == 1 for node in z_nodes)

    assert all(int(r["Z_86"]) >= 3 for r in active_rows if r["statut_bassin"] != "ANCRE_86")


def test_clinical_coherence_panique_effroi_and_inhibition_motrice(
    workbook: openpyxl.Workbook,
    bassins_payload: dict[str, Any],
) -> None:
    """Vérifie le placement clinique Sidération/stupeur/excitabilité et 0 inhibition_motrice sur Y > 0."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    by_norm = {str(r["terme_fr_norm"]).strip().lower(): r for r in active_rows}

    assert int(by_norm["sidération"]["ancre_86_id"]) == 22
    assert by_norm["sidération"]["ancre_86_label"] == "Effroi"
    assert int(by_norm["stupeur"]["ancre_86_id"]) == 22
    assert by_norm["stupeur"]["ancre_86_label"] == "Effroi"
    assert int(by_norm["excitabilité"]["ancre_86_id"]) == 18
    assert by_norm["excitabilité"]["ancre_86_label"] == "Euphorie"

    panique_norms = {m["terme_fr_norm"] for m in bassins_payload["21"]["bassin_clinique"]}
    effroi_norms = {m["terme_fr_norm"] for m in bassins_payload["22"]["bassin_clinique"]}
    euphorie_norms = {m["terme_fr_norm"] for m in bassins_payload["18"]["bassin_clinique"]}
    assert {"sidération", "stupeur", "excitabilité"}.isdisjoint(panique_norms)
    assert {"sidération", "stupeur"}.issubset(effroi_norms)
    assert "excitabilité" in euphorie_norms

    inhib_rows = [r for r in active_rows if r.get("modulateur_clinique") == "inhibition_motrice"]
    assert len(inhib_rows) == 11
    assert all(int(r["Y_86"]) < 0 for r in inhib_rows)


def test_conservation_totals(
    workbook: openpyxl.Workbook,
    bassins_payload: dict[str, Any],
    search_index: dict[str, int],
) -> None:
    """Actifs (582) + quarantaine (44) + archive (51) reconstituent exactement les 677 entrées."""
    _, active_rows = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    _, quar_rows = _read_sheet_dicts(workbook, "06_Quarantaine_Non_Affectif")
    _, arch_rows = _read_sheet_dicts(workbook, "07_Archive_Hors_Clinique_Z67")

    assert len(active_rows) == 582
    assert len(quar_rows) == 44
    assert len(arch_rows) == 51

    all_rows = active_rows + quar_rows + arch_rows
    assert len(all_rows) == 677

    ids_act = {str(r["id_global"]) for r in active_rows}
    ids_quar = {str(r["id_global"]) for r in quar_rows}
    ids_arch = {str(r["id_global"]) for r in arch_rows}
    assert ids_act.isdisjoint(ids_quar)
    assert ids_act.isdisjoint(ids_arch)
    assert ids_quar.isdisjoint(ids_arch)

    all_ids = [str(r["id_global"]) for r in all_rows]
    all_norms = [str(r["terme_fr_norm"]).strip().lower() for r in all_rows]
    assert len(set(all_ids)) == 677
    assert len(set(all_norms)) == 677

    # Conservation dans les payloads JSON web
    json_members = [
        m for node in bassins_payload.values() for m in node["bassin_clinique"]
    ]
    assert len(json_members) == 582
    assert len(search_index) == 582
    assert {m["terme_fr_norm"] for m in json_members} == set(search_index.keys())
    assert set(search_index.keys()) == {str(r["terme_fr_norm"]) for r in active_rows}

    # Parité exacte avec le classeur brut s'il est présent localement
    if DEFAULT_INPUT_XLSX.is_file():
        wb_raw = openpyxl.load_workbook(DEFAULT_INPUT_XLSX, read_only=True, data_only=True)
        try:
            ws = wb_raw["02_Noyau_Grille_176_677"]
            it = ws.iter_rows(values_only=True)
            hdr = [str(c) for c in next(it)]
            idx_id = hdr.index("id_global")
            idx_norm = hdr.index("terme_fr_norm")
            raw_ids = set()
            raw_norms = set()
            for raw in it:
                if all(v is None for v in raw):
                    continue
                raw_ids.add(str(raw[idx_id]).strip())
                raw_norms.add(str(raw[idx_norm]).strip().lower())
        finally:
            wb_raw.close()
        assert raw_ids == set(all_ids)
        assert raw_norms == set(all_norms)


def test_workbook_8_sheets_and_dashboard(workbook: openpyxl.Workbook) -> None:
    """Vérifie les 8 onglets exacts, 0 formule Excel non évaluée, et 0 statut legacy interdit."""
    assert tuple(workbook.sheetnames) == SHEET_NAMES

    ws_dash = workbook["00_Synthese_Base86"]
    dash_text_values: list[str] = []
    dash_numbers: list[int | float] = []
    for row in ws_dash.iter_rows(values_only=True):
        for val in row:
            if val is None:
                continue
            if isinstance(val, str):
                assert not val.startswith("="), f"Formule Excel interdite dans dashboard : {val}"
                dash_text_values.append(val)
            elif isinstance(val, (int, float)):
                dash_numbers.append(val)

    joined_dash = "\n".join(dash_text_values)
    assert "ne constitue pas un instrument diagnostique" in joined_dash.lower()
    assert "cc by-nc-sa 4.0" in joined_dash.lower()
    assert "cc-by-4.0" not in joined_dash.lower()
    for expected_num in (677, 582, 86, 376, 120, 44, 51, 70, 67, 8, 9, 11, 418, 60):
        assert expected_num in dash_numbers

    bilan_a4 = json.loads(BILAN_A4_JSON_PATH.read_text(encoding="utf-8"))
    assert "CC BY-NC-SA 4.0" in bilan_a4["license_data_and_tables"]
    assert "CC-BY-4.0" not in bilan_a4["license_data_and_tables"]

    # 0 occurrence des statuts de conflit legacy dans tous les onglets
    for sname in workbook.sheetnames:
        ws = workbook[sname]
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if val is None:
                    continue
                sval = str(val)
                for bad in FORBIDDEN_LEGACY_CONFLICT_STATUSES:
                    assert bad not in sval, f"Statut legacy interdit dans {sname} : {bad}"


def test_web_payload_schema_and_clinical_search(
    bassins_payload: dict[str, Any],
    search_index: dict[str, int],
) -> None:
    """Vérifie le schéma JSON attendu pour www.cartograffect.com et les requêtes cliniques types."""
    required_node_keys = {
        "ancre_86_id",
        "coord",
        "label_fr",
        "type_geom",
        "subsector_17_v3",
        "antagoniste_regulateur",
        "bassin_clinique",
    }
    required_member_keys = {
        "terme_fr",
        "terme_fr_norm",
        "statut_bassin",
        "modulateur_clinique",
        "antonyme_lexical_fr",
        "alignement_geo_lexical",
        "nrc_vad",
    }

    for k, node in bassins_payload.items():
        assert set(node.keys()) == required_node_keys
        assert isinstance(node["ancre_86_id"], int) and str(node["ancre_86_id"]) == k
        assert set(node["coord"].keys()) == {"x", "y", "z"}
        assert all(isinstance(node["coord"][ax], int) for ax in ("x", "y", "z"))
        assert set(node["antagoniste_regulateur"].keys()) == {"id", "label_fr", "type_symetrie"}
        assert isinstance(node["bassin_clinique"], list) and len(node["bassin_clinique"]) >= 1
        assert node["bassin_clinique"][0]["statut_bassin"] == "ANCRE_86"
        for m in node["bassin_clinique"]:
            assert set(m.keys()) == required_member_keys
            assert set(m["nrc_vad"].keys()) == {"v", "a", "d"}

    # Cas d'usage cliniques directs mentionnés dans le cahier des charges
    expected_lookups = {
        "cafard": (68, "Pessimisme"),
        "ressentiment": (35, "Haine"),
        "épuisement": (86, "Désintérêt"),
        "bouleversement": (12, "Émoi"),
    }
    for term_norm, (expected_id, expected_label) in expected_lookups.items():
        assert search_index[term_norm] == expected_id
        assert bassins_payload[str(expected_id)]["label_fr"] == expected_label
        assert any(
            m["terme_fr_norm"] == term_norm
            for m in bassins_payload[str(expected_id)]["bassin_clinique"]
        )

    # Scan zéro fuite locale dans les JSON
    win_path_re = re.compile(r"[A-Za-z]:[/\\]")
    for path in (BASSINS_JSON_PATH, SEARCH_INDEX_JSON_PATH, BILAN_A4_JSON_PATH):
        txt = path.read_text(encoding="utf-8")
        assert not win_path_re.search(txt), f"Chemin Windows détecté dans {path.name}"


def test_modulators_and_repatriation_journal(workbook: openpyxl.Workbook) -> None:
    """Vérifie les 70 modulateurs Set 4 (35 paires) et les 120 rapatriements Z6-Z7."""
    _, mod_rows = _read_sheet_dicts(workbook, "04_Modulateurs_Set4_70")
    assert len(mod_rows) == 70
    by_pair: dict[str, list[dict[str, Any]]] = {}
    for r in mod_rows:
        by_pair.setdefault(str(r["pair_id_involutif"]), []).append(r)
    assert len(by_pair) == 35
    for pid, pair in by_pair.items():
        assert len(pair) == 2, f"Paire Set4 incomplète : {pid}"
        assert pair[0]["antagoniste_lexical_fr"] == pair[1]["terme_fr_norm"]
        assert pair[1]["antagoniste_lexical_fr"] == pair[0]["terme_fr_norm"]

    _, journal_rows = _read_sheet_dicts(workbook, "05_Journal_Rapatriements_Z67")
    assert len(journal_rows) == 120
    overrides = [r for r in journal_rows if r["override_subsector"] is True]
    assert len(overrides) == 23
    for r in journal_rows:
        assert int(r["Z_origine"]) in {6, 7}
        assert 3 <= int(r["Z_86"]) <= 5
        assert r["modulateur_clinique"] in ALLOWED_MODULATEURS_CLINIQUES
        assert bool(str(r.get("origine_regle") or "").strip())
        if r["override_subsector"]:
            assert r["subsector_origine"] != r["subsector_cible"]
            assert bool(str(r.get("justification_repatriation") or "").strip())
        else:
            assert r["subsector_origine"] == r["subsector_cible"]


def test_a4_deterministic_json_and_fair4rs_skip(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Vérifie le déterminisme SHA-256 des JSON exportés et le mode [SKIP] FAIR4RS."""
    out_xlsx = tmp_path / "CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx"
    out_exports = tmp_path / "exports"
    out_reports = tmp_path / "reports"

    bilan = export_base86_clinique_a4(
        a3_dir=DEFAULT_OUTPUT_DIR,
        rules_a2_json=DEFAULT_RULES_A2_JSON,
        excel_output=out_xlsx,
        exports_dir=out_exports,
        reports_dir=out_reports,
        raw_xlsx=DEFAULT_INPUT_XLSX,
        require_inputs=True,
    )
    assert bilan is not None
    assert bilan["statut_global"] == "GO_PASS"
    assert all(bilan["go_nogo"].values())

    for fname, ref_path in (
        ("cartograffect_bassins_86.json", BASSINS_JSON_PATH),
        ("search_index_86.json", SEARCH_INDEX_JSON_PATH),
    ):
        sha_new = hashlib.sha256((out_exports / fname).read_bytes()).hexdigest()
        sha_ref = hashlib.sha256(ref_path.read_bytes()).hexdigest()
        assert sha_new == sha_ref, f"Non-déterminisme détecté sur {fname}"

    # Mode [SKIP] si --a3-dir vide
    empty_a3 = tmp_path / "empty_a3"
    empty_a3.mkdir()
    rc_skip = cli_main([
        "--a3-dir", str(empty_a3),
        "--excel-output", str(tmp_path / "skip.xlsx"),
        "--exports-dir", str(tmp_path / "skip_exp"),
        "--reports-dir", str(tmp_path / "skip_rep"),
    ])
    captured = capsys.readouterr()
    assert rc_skip == 0
    assert "[SKIP]" in captured.out

    rc_req = cli_main([
        "--a3-dir", str(empty_a3),
        "--excel-output", str(tmp_path / "skip.xlsx"),
        "--exports-dir", str(tmp_path / "skip_exp"),
        "--reports-dir", str(tmp_path / "skip_rep"),
        "--require-inputs",
    ])
    assert rc_req == 1


def test_no_radial_ie_artifacts_or_fields(workbook: openpyxl.Workbook) -> None:
    """Vérifie le retrait complet des artefacts, colonnes et vues de surface radiale I/E."""
    removed_paths = (
        REPO_ROOT / "python" / "lexicon176_radial",
        REPO_ROOT / "data" / "config" / "lexicon176_radial_A.csv",
        REPO_ROOT / "data" / "processed" / "lexicon176_radial_web.json",
        REPO_ROOT / "reports" / "diagnostic_equilibre_base86.json",
    )
    for p in removed_paths:
        assert not p.exists(), f"Artefact radial I/E toujours présent : {p}"

    active_cols, _ = _read_sheet_dicts(workbook, "01_Bassins_Cliniques_Actifs")
    corr_cols, _ = _read_sheet_dicts(workbook, "02_46_Correspondances_Base86")
    forbidden_cols = {
        "A_ring",
        "beta_EI",
        "ei_regime",
        "A_ring_A",
        "beta_EI_A",
        "ei_regime_A",
        "A_ring_B",
        "beta_EI_B",
        "ei_regime_B",
    }
    assert forbidden_cols.isdisjoint(set(active_cols))
    assert forbidden_cols.isdisjoint(set(corr_cols))

    viewer_path = DEFAULT_EXPORTS_DIR / "cartograffect_bassins_86_viewer.html"
    assert viewer_path.is_file(), f"Visualiseur HTML manquant : {viewer_path}"
    viewer_txt = viewer_path.read_text(encoding="utf-8")
    assert not re.search(r"(?<![A-Za-z0-9_])[A-Za-z]:[/\\]", viewer_txt), "Chemin local Windows détecté dans le viewer"
    assert USER_LEAK_TOKEN not in viewer_txt.lower(), "Identifiant local détecté dans le viewer"
    for forbidden_tok in (
        "A_ring",
        "beta_EI",
        "ei_regime",
        "radial2d",
        "radial3d",
        "Surface Radiale",
        "Anneaux E/I",
        "simZ5",
        "MaxEnt",
    ):
        assert forbidden_tok not in viewer_txt, f"Résidu radial I/E {forbidden_tok!r} dans le viewer"


def test_viewer_losange_alignment_and_determinism(tmp_path: Path) -> None:
    """Vérifie le déterminisme SHA-256 du visualiseur et le placement L1 en losanges."""
    out_html = tmp_path / "viewer_check.html"
    res = build_base86_viewer_html(html_output=out_html, require_inputs=True)
    assert res is not None
    assert DEFAULT_HTML_OUT.is_file(), f"Visualiseur manquant : {DEFAULT_HTML_OUT}"

    sha_new = hashlib.sha256(out_html.read_bytes()).hexdigest()
    sha_ref = hashlib.sha256(DEFAULT_HTML_OUT.read_bytes()).hexdigest()
    assert sha_new == sha_ref, "Non-déterminisme détecté sur le visualiseur HTML"

    viewer_txt = DEFAULT_HTML_OUT.read_text(encoding="utf-8")
    for required_tok in (
        "applyAntagonistContinuous",
        "pavaNonUniform",
        "buildContinuousEdgeLayout",
        "ISO_SAT_PAIRS",
        "CONTROLATERAL_PARALLELE_Td",
        "CONTROLATERAL_PARALLELE_Ti",
        "PARALLELE_AXIAL_X",
        "CONTROLATERAL_CENTRAL",
        '"iso_sat_pairs_count":42',
        "A5_MIRROR_MAP",
        "computeMirrorTarget",
        "framingAnchorsOnEdge",
        "chk-a5-mirrors",
        'data-q="fébrilité"',
    ):
        assert required_tok in viewer_txt, f"Symbole L1 manquant dans le visualiseur : {required_tok}"

    for obsolete_tok in ("LOSANGE_SLOTS", "delta: 0.38", "empty11", "2.399963229728653", "CC-BY-4.0"):
        assert obsolete_tok not in viewer_txt, f"Ancien placement ou licence obsolète dans le visualiseur : {obsolete_tok}"
    assert "CC BY-NC-SA 4.0" in viewer_txt


def test_viewer_ui1_node_collisions_and_wording() -> None:
    """Exécute le vérificateur Node.js UI1 : 0 collision SVG et wording/licence conformes."""
    verifier = REPO_ROOT / "scripts" / "verify_viewer_ui1.mjs"
    assert verifier.is_file(), f"Script Node.js manquant : {verifier}"
    proc = subprocess.run(
        ["node", str(verifier), str(DEFAULT_HTML_OUT)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"Échec verify_viewer_ui1.mjs :\n{proc.stdout}\n{proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["status"] == "PASS"
    assert all(sc["collisions"] == 0 for sc in payload["scenarios"])


def test_audit_symetrie_parallele_vs_central_determinism(tmp_path: Path) -> None:
    """Vérifie le déterminisme SHA-256 et les métriques de l'audit parallèle vs central."""
    res1 = build_parallel_vs_central_audit(
        bassins_json=DEFAULT_BASSINS_JSON,
        reports_dir=tmp_path / "r1",
        require_inputs=True,
    )
    res2 = build_parallel_vs_central_audit(
        bassins_json=DEFAULT_BASSINS_JSON,
        reports_dir=tmp_path / "r2",
        require_inputs=True,
    )
    assert res1 is not None and res2 is not None
    assert res1["json_sha256"] == res2["json_sha256"]
    assert res1["md_sha256"] == res2["md_sha256"]

    ref_json = REPO_ROOT / "reports" / "audit_symetrie_parallele_vs_central.json"
    ref_md = REPO_ROOT / "reports" / "audit_symetrie_parallele_vs_central.md"
    assert ref_json.is_file() and ref_md.is_file()
    assert hashlib.sha256(ref_json.read_bytes()).hexdigest() == res1["json_sha256"]
    assert hashlib.sha256(ref_md.read_bytes()).hexdigest() == res1["md_sha256"]

    rep = res1["report"]
    bench = {r["operateur"]: r for r in rep["ancres_laterales_benchmark"]}
    assert bench["CONTROLATERAL_PARALLELE_Td_Ti"]["correspondances_lexicales_exactes"] == 24
    assert bench["CONTROLATERAL_CENTRAL"]["correspondances_lexicales_exactes"] == 0

    iso_sum = rep["paires_satellites_isomorphes_resume"]
    assert iso_sum["total"] == 42
    assert iso_sum["par_mode"] == {
        "CONTROLATERAL_CENTRAL": 6,
        "CONTROLATERAL_PARALLELE_Td": 26,
        "CONTROLATERAL_PARALLELE_Ti": 9,
        "PARALLELE_AXIAL_X": 1,
    }
    assert rep["paires_divergentes_meme_z_resume"]["total"] == 23

    win_path_re = re.compile(r"[A-Za-z]:[/\\]")
    for p in (ref_json, ref_md):
        txt = p.read_text(encoding="utf-8")
        assert not win_path_re.search(txt), f"Chemin local détecté dans {p.name}"
        assert USER_LEAK_TOKEN not in txt.lower(), f"Identifiant local détecté dans {p.name}"

    assert build_parallel_vs_central_audit(
        bassins_json=tmp_path / "absent.json",
        reports_dir=tmp_path / "skip",
        require_inputs=False,
    ) is None


def test_antonym_catalog_a5_coverage_and_determinism(tmp_path: Path) -> None:
    """Vérifie la complétude A5 (448 satellites), les 8 ancres vides, fébrilité→relâchement et le déterminisme SHA-256."""
    res1 = build_antonym_catalog_a5(
        bassins_json=DEFAULT_BASSINS_JSON,
        json_out=tmp_path / "r1" / "cat.json",
        csv_out=tmp_path / "r1" / "cat.csv",
        md_out=tmp_path / "r1" / "cat.md",
        require_inputs=True,
    )
    res2 = build_antonym_catalog_a5(
        bassins_json=DEFAULT_BASSINS_JSON,
        json_out=tmp_path / "r2" / "cat.json",
        csv_out=tmp_path / "r2" / "cat.csv",
        md_out=tmp_path / "r2" / "cat.md",
        require_inputs=True,
    )
    assert res1 is not None and res2 is not None
    assert res1["hashes"] == res2["hashes"]

    for ref_p, h_key in (
        (DEFAULT_A5_JSON_OUT, "json_sha256"),
        (DEFAULT_A5_CSV_OUT, "csv_sha256"),
        (DEFAULT_A5_MD_OUT, "md_sha256"),
    ):
        assert ref_p.is_file(), f"Rapport A5 manquant : {ref_p}"
        assert hashlib.sha256(ref_p.read_bytes()).hexdigest() == res1["hashes"][h_key]
        txt = ref_p.read_text(encoding="utf-8")
        assert not re.search(r"(?<![A-Za-z0-9_])[A-Za-z]:[/\\]", txt), f"Chemin local détecté dans {ref_p.name}"
        assert USER_LEAK_TOKEN not in txt.lower(), f"Identifiant local détecté dans {ref_p.name}"

    payload = json.loads(DEFAULT_A5_JSON_OUT.read_text(encoding="utf-8"))
    summary = payload["resume"]
    assert summary["total_satellites_peripheriques"] == 448
    assert summary["isomorphes_reciproques"] == 84
    assert summary["propositions_a5"] == 364
    assert summary["max_l1_err"] == 0.0
    assert summary["max_mirror_l1_err"] == 0.0
    assert summary["ancres_vides_couvertes"] == [
        "Admiration",
        "Désenchantement",
        "Ennui",
        "Intolérance",
        "Invulnérabilité",
        "Justice",
        "Patience",
        "Vide",
    ]

    by_norm = {e["terme_fr_norm"]: e for e in payload["entrees"]}
    feb = by_norm["fébrilité"]
    assert feb["statut_pairage"] == "PROPOSITION_A5"
    assert feb["antonyme_propose_fr"] == "relâchement"
    assert feb["niveau_source"] == "NIVEAU_2_CORPUS_2141"
    assert feb["mode_miroir"] == "CONTROLATERAL_PARALLELE_Td"
    assert feb["encadrement_source"] == "entre Crainte et Panique"
    assert feb["encadrement_miroir"] == "entre Ennui et Soulagement"

    n1_pairs: dict[str, str] = {}
    for entry in payload["entrees"]:
        if entry["statut_pairage"] == "PROPOSITION_A5":
            assert " " not in entry["antonyme_propose_fr"], entry["antonyme_propose_fr"]
            if entry["niveau_source"] == "NIVEAU_1_INTERNE_582":
                n1_pairs[entry["terme_fr_norm"]] = entry["antonyme_propose_norm"]
    assert len(n1_pairs) % 2 == 0 and len(n1_pairs) > 0
    for src_t, dst_t in n1_pairs.items():
        assert n1_pairs.get(dst_t) == src_t

    assert build_antonym_catalog_a5(
        bassins_json=tmp_path / "absent.json",
        json_out=tmp_path / "skip.json",
        csv_out=tmp_path / "skip.csv",
        md_out=tmp_path / "skip.md",
        require_inputs=False,
    ) is None
