#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests du script d'audit non destructif par antonymie formelle (Z3 prioritaire,
synthèse Z4–Z5 — CARTOGRAFFECT Base 86).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "python") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "python"))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from audit_formal_antonymy_z35 import (  # noqa: E402
    DEFAULT_OUT_JSON,
    DEFAULT_OUT_MD,
    Z3_RELOCATION_DIAGNOSTICS,
    evaluate_lexical_unit_strict,
    run_audit,
)
from dyadic_sub_anchors import (  # noqa: E402
    DEFAULT_D4_ATLAS_JSON,
    DEFAULT_INTERMEDIATE_OUT_JSON,
    classify_lexical_audit_flag,
)

USER_LEAK_TOKEN = "dr" + "cab"
LOCAL_LEAK_RE = re.compile(r"[A-Za-z]:[/\\]|" + USER_LEAK_TOKEN)


def test_audit_reports_exist_and_cover_all_z3_z4_z5_pairs() -> None:
    assert DEFAULT_OUT_MD.is_file()
    assert DEFAULT_OUT_JSON.is_file()

    payload = json.loads(DEFAULT_OUT_JSON.read_text(encoding="utf-8"))
    gs = payload["global_summary"]
    assert gs["total_peripheral_sat_pairs"] == 558
    assert gs["z3_pairs"] == 118
    assert gs["z4_pairs"] == 300
    assert gs["z5_pairs"] == 140
    assert gs["z3_central_sats"] == 27

    z3s = payload["z3_summary"]
    assert set(z3s["by_orbit"].keys()) == {"Z3_AXIAL", "Z3_DIAGONAL", "Z3_LAT_1_3"}
    assert z3s["by_orbit"]["Z3_AXIAL"]["total"] == 20
    assert z3s["by_orbit"]["Z3_DIAGONAL"]["total"] == 50
    assert z3s["by_orbit"]["Z3_LAT_1_3"]["total"] == 48


def test_strict_criteria_and_curated_z3_examples() -> None:
    assert evaluate_lexical_unit_strict("monotonie")["strict_affective_simple"] is False
    assert evaluate_lexical_unit_strict("distraction")["strict_affective_simple"] is False
    assert evaluate_lexical_unit_strict("langueur terne")["strict_affective_simple"] is False
    assert evaluate_lexical_unit_strict("effervescence")["strict_affective_simple"] is True
    assert evaluate_lexical_unit_strict("atonie")["strict_affective_simple"] is True

    payload = json.loads(DEFAULT_OUT_JSON.read_text(encoding="utf-8"))
    by_terms = {
        (r["terme_a_norm"], r["terme_b_norm"]): r
        for r in payload["z3_pairs"]
    }

    # Paires validées explicitement citées
    assert by_terms[("effervescence", "atonie")]["status"] == "VALIDEE"
    assert by_terms[("empressement", "indolence")]["status"] == "VALIDEE"

    # Paires signalées à normaliser / réapparier / relocaliser
    alac = by_terms[("alacrité", "langueur terne")]
    assert alac["status"] == "A_RELOCALISER"
    assert alac["relocation_a"] is not None
    assert "Enthousiasme ↔ #18 Euphorie" in alac["relocation_a"]["recommended_edge"]
    assert classify_lexical_audit_flag(alac["proposed_a"]) == "valid_affective_noun"
    assert classify_lexical_audit_flag(alac["proposed_b"]) == "valid_affective_noun"

    rej = by_terms[("réjouissance", "monotonie")]
    assert rej["status"] == "A_RELOCALISER"
    assert classify_lexical_audit_flag(rej["proposed_a"]) == "valid_affective_noun"
    assert classify_lexical_audit_flag(rej["proposed_b"]) == "valid_affective_noun"

    dist = by_terms[("distraction", "ardeur créative")]
    assert dist["status"] == "A_REAPPARIER"
    assert classify_lexical_audit_flag(dist["proposed_a"]) == "valid_affective_noun"
    assert classify_lexical_audit_flag(dist["proposed_b"]) == "valid_affective_noun"

    assert "alacrité" in Z3_RELOCATION_DIAGNOSTICS


def test_bijection_zero_duplicates_and_strict_non_destructive_determinism(tmp_path: Path) -> None:
    d4_before = hashlib.sha256(DEFAULT_D4_ATLAS_JSON.read_bytes()).hexdigest()
    interm_before = hashlib.sha256(DEFAULT_INTERMEDIATE_OUT_JSON.read_bytes()).hexdigest()

    md1, js1 = tmp_path / "audit1.md", tmp_path / "audit1.json"
    md2, js2 = tmp_path / "audit2.md", tmp_path / "audit2.json"
    r1 = run_audit(out_md=md1, out_json=js1, require_inputs=True)
    r2 = run_audit(out_md=md2, out_json=js2, require_inputs=True)
    assert r1 is not None and r2 is not None

    # Déterminisme SHA-256 strict
    assert r1["sha256_md"] == r2["sha256_md"]
    assert r1["sha256_json"] == r2["sha256_json"]

    # Bijection 1 250 termes, 86 ancres canoniques intactes, 0 doublon
    bij = r1["bijection_verification"]
    assert bij["bijection_ok"] is True
    assert bij["canonical_anchors_intact"] == 86
    assert bij["total_d4_terms_before"] == 1250
    assert bij["total_d4_terms_simulated_after"] == 1250
    assert bij["duplicates_found"] == []

    # Aucune altération des sources
    assert hashlib.sha256(DEFAULT_D4_ATLAS_JSON.read_bytes()).hexdigest() == d4_before
    assert hashlib.sha256(DEFAULT_INTERMEDIATE_OUT_JSON.read_bytes()).hexdigest() == interm_before

    # Structure du rapport Markdown & hygiène FAIR4RS
    md_text = md1.read_text(encoding="utf-8")
    assert "Orbite Z3_AXIAL" in md_text
    assert "Orbite Z3_DIAGONAL" in md_text
    assert "Orbite Z3_LAT_1_3" in md_text
    assert "ne constitue pas un instrument diagnostique" in md_text
    assert "Accommodation" not in md_text
    assert not LOCAL_LEAK_RE.search(md_text)
    assert not LOCAL_LEAK_RE.search(js1.read_text(encoding="utf-8"))
