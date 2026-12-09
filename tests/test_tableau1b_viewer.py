#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests unitaires normatifs du visualiseur CARTOGRAFFECT — Tableau 1b 2D/3D (v3.0.0).
Vérifie :
  1. La parité 110/110 avec Tableau 1a & Tableau 1b de `docs/01-Article_Cartograffect.md`.
  2. Les 17 sous-secteurs Lean 4 et les 8 paires antagonistes conjuguées (A1..L4).
  3. L'involutivité stricte de l'antagonisme et l'échange exact |u_X| ↔ |u_Y| sur L1–L4.
  4. La bijection 2×2 de Rolls (Rew+, Rew−, Pun+, Pun−) bornée à Z = 2 et l'instabilité P2 (Peur/Tristesse).
  5. Le déterminisme de `build_tableau1b_viewer.py --check`, zéro corpus tiers (DIMA/NRC/FAN) et zéro fuite locale.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_tableau1b_viewer import (  # noqa: E402
    DEFAULT_ARTICLE_MD,
    DEFAULT_HTML_OUT,
    DEFAULT_JSON_OUT,
    _compute_antagonist_unit,
    build_tableau1b_dataset,
)


class TestTableau1bViewer(unittest.TestCase):
    def test_dataset_counts_and_uniqueness(self) -> None:
        ds = build_tableau1b_dataset(DEFAULT_ARTICLE_MD)
        self.assertEqual(ds["schema_version"], "3.0.0-tableau1b")
        self.assertEqual(ds["version"], "3.0.0")
        self.assertEqual(ds["third_party_corpora"], [])
        self.assertEqual(ds["strata_range"], [0, 5])
        self.assertEqual(ds["total_landmarks"], 110)
        self.assertEqual(ds["subsectors_count"], 17)
        self.assertEqual(ds["conjugate_pairs_count"], 8)
        self.assertEqual(len(ds["entries"]), 110)

        labels_fr = [e["label_fr"] for e in ds["entries"]]
        ids = [e["id"] for e in ds["entries"]]
        self.assertEqual(len(set(labels_fr)), 110)
        self.assertEqual(len(set(ids)), 110)

        by_z = {z: sum(1 for e in ds["entries"] if e["z"] == z) for z in range(6)}
        self.assertEqual(by_z, {0: 1, 1: 1, 2: 9, 3: 33, 4: 33, 5: 33})

    def test_l1_geometry_and_involutive_antagonism(self) -> None:
        ds = build_tableau1b_dataset(DEFAULT_ARTICLE_MD)
        by_id = {e["id"]: e for e in ds["entries"]}

        for e in ds["entries"]:
            if e["pole_side"] == "center":
                self.assertEqual(e["x"], 0.0)
                self.assertEqual(e["y"], 0.0)
                self.assertEqual(e["antagonist_ids"], [e["id"]])
                continue

            l1_unit = abs(e["ux"]) + abs(e["uy"])
            self.assertAlmostEqual(l1_unit, 1.0, places=5)
            l1_frontier = abs(e["x_frontier"]) + abs(e["y_frontier"])
            self.assertAlmostEqual(l1_frontier, float(2 * e["z"] - 2), places=3)
            l1_surface = abs(e["x"]) + abs(e["y"])
            self.assertLessEqual(l1_surface, float(2 * e["z"] - 2) + 1e-4)

            ant = by_id[e["primary_antagonist_id"]]
            self.assertEqual(ant["z"], e["z"])
            exp_ux, exp_uy = _compute_antagonist_unit(e["ux"], e["uy"])
            self.assertAlmostEqual(ant["ux"], exp_ux, places=5)
            self.assertAlmostEqual(ant["uy"], exp_uy, places=5)
            self.assertEqual(ant["primary_antagonist_id"], e["id"])

            if e["pair_code"].startswith("L"):
                self.assertAlmostEqual(abs(ant["ux"]), abs(e["uy"]), places=5)
                self.assertAlmostEqual(abs(ant["uy"]), abs(e["ux"]), places=5)

    def test_rolls_z2_bijection_and_p2_option3b(self) -> None:
        ds = build_tableau1b_dataset(DEFAULT_ARTICLE_MD)
        rolls = {
            e["rolls_contingency"]: e["label_fr"]
            for e in ds["entries"]
            if e["rolls_contingency"] is not None
        }
        self.assertEqual(
            rolls,
            {"Rew+": "Désir", "Rew−": "Colère", "Pun+": "Dégoût", "Pun−": "Calme"},
        )
        for e in ds["entries"]:
            if e["rolls_contingency"] is not None:
                self.assertEqual(e["z"], 2)

        p2_labels = sorted(e["label_fr"] for e in ds["entries"] if e["p2_unstable"])
        self.assertEqual(p2_labels, ["Peur", "Tristesse"])

    def test_exports_exist_deterministic_and_clean(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "build_tableau1b_viewer.py"), "--check"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(DEFAULT_JSON_OUT.is_file())
        self.assertTrue(DEFAULT_HTML_OUT.is_file())

        json_text = DEFAULT_JSON_OUT.read_text(encoding="utf-8")
        html_text = DEFAULT_HTML_OUT.read_text(encoding="utf-8")
        parsed = json.loads(json_text)
        self.assertEqual(parsed["total_landmarks"], 110)

        for corpus_re in (r"\bDIMA\b", r"\bNRC-VAD\b", r"\bFANCat\b", r"https?://cdn\.", r"<script[^>]+src="):
            self.assertIsNone(re.search(corpus_re, html_text, re.IGNORECASE), f"Pattern interdit trouvé : {corpus_re}")
            self.assertIsNone(re.search(corpus_re, json_text, re.IGNORECASE), f"Pattern interdit trouvé dans JSON : {corpus_re}")


if __name__ == "__main__":
    unittest.main()
