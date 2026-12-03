#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Suite de tests bloquante pour la surface radiale symétrique 5 anneaux Lexicon176."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
STEP1_PATH = REPO_ROOT / "python" / "lexicon176_radial" / "01_extract_lexicon176_table.py"
STEP2_PATH = REPO_ROOT / "python" / "lexicon176_radial" / "02_build_radial_surface.py"
CSV_PATH = REPO_ROOT / "data" / "config" / "lexicon176_radial_A.csv"
LEAN_PATH = REPO_ROOT / "Cartograffect" / "Lexicon176.lean"
JSON_PATH = REPO_ROOT / "data" / "processed" / "lexicon176_radial_web.json"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


STEP1 = _load_module("test_step1", STEP1_PATH)
STEP2 = _load_module("test_step2", STEP2_PATH)


def test_step1_csv_verification_and_lean_parity() -> None:
    summary = STEP1.verify_csv(CSV_PATH)
    assert summary["total_rows"] == 176
    assert summary["scope_counts"] == {"Z0_Z5": 86, "Z6_Z7": 90}
    assert summary["geom_counts"] == {"Centre": 8, "Axiale": 24, "Diagonale": 24, "Laterale": 120}
    assert summary["pairs_total"] == 84
    assert summary["pair_counts_by_type"] == {"Axiale": 12, "Diagonale": 12, "Laterale": 60}
    assert summary["min_lat_dist"] > 0.0
    assert summary["min_lat_det"] > 0.0
    assert summary["legacy_marked_rows"] == 46

    csv_rows = STEP2.load_csv_records(CSV_PATH)
    STEP2.verify_lean_csv_parity(LEAN_PATH, csv_rows)


def test_five_ring_grid_and_clinical_arbitrages() -> None:
    rows = STEP2.load_csv_records(CSV_PATH)
    by_id = {int(r["id"]): r for r in rows}
    by_label = {r["label_fr"]: r for r in rows}

    # Arbitrages cliniques explicites
    assert by_id[84]["label_fr"] == "Satisfaction"
    assert float(by_id[84]["A_ring"]) == 0.60
    assert float(by_id[84]["beta_EI"]) == 0.00
    assert by_id[84]["ei_regime"] == "equilibre_EI"

    assert by_id[81]["label_fr"] == "Tolérance"
    assert float(by_id[81]["A_ring"]) == 0.40
    assert float(by_id[81]["beta_EI"]) == -0.50
    assert by_id[81]["ei_regime"] == "inhibition_moderee"

    assert by_id[28]["label_fr"] == "Retrait"
    assert float(by_id[28]["A_ring"]) == 0.40
    assert float(by_id[28]["beta_EI"]) == -0.50
    assert by_id[28]["ei_regime"] == "inhibition_moderee"

    assert by_id[17]["label_fr"] == "Consternation"
    assert float(by_id[17]["A_ring"]) == 0.60
    assert float(by_id[17]["beta_EI"]) == 0.00
    assert by_id[17]["ei_regime"] == "equilibre_EI"

    assert by_id[70]["label_fr"] == "Désespoir"
    assert float(by_id[70]["A_ring"]) == 0.20
    assert float(by_id[70]["beta_EI"]) == -1.00
    assert by_id[70]["ei_regime"] == "inhibition_profonde"

    # Répartition explicite de l'ancien anneau 0.25 sur Z=3..5
    expected_020_z3_z5 = {
        "Ennui",
        "Langueur",
        "Vide",
        "Impuissance",
        "Sérénité",
        "Plénitude",
        "Soulagement",
        "Détachement",
        "Désengagement",
        "Désintérêt",
    }
    expected_040_z3_z5 = {
        "Détente",
        "Acceptation",
        "Patience",
        "Quiétude",
        "Sécurité",
        "Pessimisme",
        "Désenchantement",
    }
    for label in expected_020_z3_z5:
        assert float(by_label[label]["A_ring"]) == 0.20
        assert by_label[label]["ei_regime"] == "inhibition_profonde"
    for label in expected_040_z3_z5:
        assert float(by_label[label]["A_ring"]) == 0.40
        assert by_label[label]["ei_regime"] == "inhibition_moderee"

    # Relation linéaire globale et verrouillages Centre / Z=2
    for row in rows:
        z = int(row["Z"])
        tgeom = row["type_geom"]
        a_ring = float(row["A_ring"])
        beta_ei = float(row["beta_EI"])
        if tgeom == "Centre":
            assert a_ring == 0.00
            assert beta_ei == 0.00
            assert row["ei_regime"] == "centre_suspension"
        elif z == 2:
            assert a_ring == 1.00
            assert beta_ei == 1.00
            assert row["ei_regime"] == "prototype_z2"
        else:
            assert a_ring in {0.20, 0.40, 0.60, 0.80, 1.00}
            assert beta_ei == pytest.approx((a_ring - 0.60) / 0.40, abs=1e-9)


def test_json_schema_geometry_and_zero_third_party() -> None:
    assert JSON_PATH.is_file(), f"JSON absent : {JSON_PATH}"
    raw_text = JSON_PATH.read_text(encoding="utf-8")
    data = json.loads(raw_text)

    assert data["license"] == "CC-BY-4.0"
    assert "Lexicon176 original" in data["corpus_origin"]

    # Zéro corpus tiers, zéro clause NC, zéro chemin absolu Windows
    forbidden_tokens = ("NRC-VAD", "DIMA_GROUPE", "FANCat", "Scherer", "CC-BY-NC")
    for token in forbidden_tokens:
        assert token.lower() not in raw_text.lower(), f"Marqueur interdit détecté : {token}"
    assert not re.search(r"[A-Za-z]:[/\\]", raw_text), "Chemin absolu Windows détecté dans le JSON."

    # Séparation claire Z0_Z5 (86) vs Z6_Z7 (90)
    assert data["scopes"]["Z0_Z5"]["count"] == 86
    assert data["scopes"]["Z6_Z7"]["count"] == 90
    assert len(data["scopes"]["Z0_Z5"]["entry_ids"]) == 86
    assert len(data["scopes"]["Z6_Z7"]["entry_ids"]) == 90
    assert set(data["scopes"]["Z0_Z5"]["entry_ids"]).isdisjoint(
        set(data["scopes"]["Z6_Z7"]["entry_ids"])
    )

    # Légende complète
    legend = data["radial_gradient_legend"]
    assert legend["equilibrium_ring"] == 0.6
    assert legend["allowed_A_rings_Z3_Z7"] == [0.2, 0.4, 0.6, 0.8, 1.0]
    assert len(legend["rings"]) == 7

    entries = data["entries"]
    pairs = data["pairs"]
    assert len(entries) == 176
    assert len(pairs) == 84

    by_id = {e["id"]: e for e in entries}
    for e in entries:
        antag = by_id[e["antagonist_id"]]
        assert antag["antagonist_id"] == e["id"]

        expected_x = round(e["A_ring"] * e["X_crown"], 6)
        expected_y = round(e["A_ring"] * e["Y_crown"], 6)
        assert e["x"] == pytest.approx(expected_x, abs=1e-6)
        assert e["y"] == pytest.approx(expected_y, abs=1e-6)

        expected_mx = round(e["A_ring"] * antag["X_crown"], 6)
        expected_my = round(e["A_ring"] * antag["Y_crown"], 6)
        assert e["iso_A_mirror"]["x"] == pytest.approx(expected_mx, abs=1e-6)
        assert e["iso_A_mirror"]["y"] == pytest.approx(expected_my, abs=1e-6)

        # Le miroir iso-A doit être colinéaire radialement avec P2
        if e["type_geom"] != "Centre":
            cross = e["iso_A_mirror"]["x"] * antag["y"] - e["iso_A_mirror"]["y"] * antag["x"]
            assert abs(cross) < 1e-6

        expected_delta_beta = round(antag["beta_EI"] - e["beta_EI"], 2)
        assert e["delta_beta_EI"] == pytest.approx(expected_delta_beta, abs=1e-6)

        if e["type_geom"] == "Laterale":
            assert e["dist_to_origin"] > 0.0
            assert e["abs_det"] > 0.0
            expected_det = abs(e["x"] * antag["y"] - e["y"] * antag["x"])
            assert e["abs_det"] == pytest.approx(expected_det, abs=1e-5)
        else:
            assert e["dist_to_origin"] == 0.0
            assert e["abs_det"] == 0.0

    # Vérification globale des 60 cordes latérales dans pairs
    lat_pairs = [p for p in pairs if p["type_geom"] == "Laterale"]
    assert len(lat_pairs) == 60
    assert all(p["dist_to_origin"] > 0.0 and p["abs_det"] > 0.0 for p in lat_pairs)
    assert math.isfinite(data["meta"]["geometry_invariants"]["lateral_min_dist_to_origin"])


def test_sha256_idempotence_two_runs(tmp_path: Path) -> None:
    out1 = tmp_path / "run1.json"
    out2 = tmp_path / "run2.json"

    assert STEP2.main(["--output", str(out1)]) == 0
    assert STEP2.main(["--output", str(out2)]) == 0

    sha1 = hashlib.sha256(out1.read_bytes()).hexdigest()
    sha2 = hashlib.sha256(out2.read_bytes()).hexdigest()
    sha_disk = hashlib.sha256(JSON_PATH.read_bytes()).hexdigest()

    assert sha1 == sha2 == sha_disk


def test_cli_verify_and_check_modes() -> None:
    assert STEP1.main(["--verify-only"]) == 0
    assert STEP2.main(["--check"]) == 0
