#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Test léger de parité directe entre `extensions/tableau1b/tableau1b_data.js`
(resynchronisé depuis `01_SITE_WEB/js/tableau1b_data.js`) et
`Cartograffect/TaxonomyVoieB246.lean` (arbitrage S4-b2 : 11 ⊂ 86 ⊂ 246).

Vérifie sans créer de JSON dupliqué dans `exports/` :
  - absence de `exports/tableau1b_v3_198_246.json` ;
  - SHA-256 source concordant et génération déterministe `--check` ;
  - parité exacte des 6 centres et 120 paires (Audace en Z=3 (2,0), 0 Excitation) ;
  - chaîne d'inclusion 11 ⊂ 86 ⊂ 246, unicité insensible à la casse des 246 libellés ;
  - involution exacte Fraction, borne L1 ≤ 2Z - 2, barycentre nul, clôture D4 ;
  - zéro corpus tiers (DIMA/NRC-VAD/FANCat) et zéro clause NC.
"""

from __future__ import annotations

from fractions import Fraction
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
JS_SRC = REPO_ROOT / "extensions" / "tableau1b" / "tableau1b_data.js"
GEN_JS = REPO_ROOT / "scripts" / "export_taxonomy_voie_b_246.js"
LEAN_OUT = REPO_ROOT / "Cartograffect" / "TaxonomyVoieB246.lean"
FORBIDDEN_DUP_JSON = REPO_ROOT / "exports" / "tableau1b_v3_198_246.json"

JS_PAIR_RE = re.compile(
    r"\[\s*(\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*,\s*'([^']+)'\s*,\s*'([^']+)'\s*,\s*'([^']+)'\s*,\s*'([^']+)'\s*,\s*'([^']+)'\s*\]"
)
LEAN_PAIR_RE = re.compile(
    r'⟨(\d+),\s*⟨\(?(-?\d+)\)?,\s*(\d+)⟩,\s*⟨\(?(-?\d+)\)?,\s*(\d+)⟩,\s*"([^"]+)",\s*"([^"]+)",\s*\.(canon86|dyadR|dyadT),\s*"([^"]+)",\s*"([^"]+)"⟩'
)


def _antagonist(x: Fraction, y: Fraction) -> tuple[Fraction, Fraction]:
    if x == 0 or y == 0 or abs(x) == abs(y):
        return -x, -y
    sx = 1 if x > 0 else -1
    sy = 1 if y > 0 else -1
    return -sx * abs(y), -sy * abs(x)


def _parse_lean_section(text: str, def_name: str) -> list[tuple]:
    m = re.search(rf"def\s+{re.escape(def_name)}\s*:\s*List\s+Pair\s*:=\s*\[(.*?)\n\]", text, re.S)
    assert m, f"Section {def_name} introuvable dans {LEAN_OUT}"
    kind_map = {"canon86": "CANON86", "dyadR": "DYAD_R", "dyadT": "DYAD_T"}
    return [
        (int(z), int(xn), int(xd), int(yn), int(yd), left, right, kind_map[k], fam, frac)
        for z, xn, xd, yn, yd, left, right, k, fam, frac in LEAN_PAIR_RE.findall(m.group(1))
    ]


def test_no_duplicated_json_export() -> None:
    assert not FORBIDDEN_DUP_JSON.exists(), (
        f"Export dupliqué interdit présent : {FORBIDDEN_DUP_JSON}"
    )


def test_source_hash_and_generator_check() -> None:
    lean_text = LEAN_OUT.read_text(encoding="utf-8")
    actual_sha = hashlib.sha256(JS_SRC.read_bytes()).hexdigest()
    assert f"sha256 {actual_sha}" in lean_text

    if shutil.which("node") is not None:
        proc = subprocess.run(
            ["node", str(GEN_JS), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr


def test_js_lean_parity_chain_and_audace() -> None:
    js_text = JS_SRC.read_text(encoding="utf-8")
    lean_text = LEAN_OUT.read_text(encoding="utf-8")

    js_pairs = [
        (int(z), int(xn), int(xd), int(yn), int(yd), left, right, kind, fam, frac)
        for z, xn, xd, yn, yd, left, right, kind, fam, frac in JS_PAIR_RE.findall(js_text)
    ]
    lean_z2 = _parse_lean_section(lean_text, "pairsZ2")
    lean_86 = _parse_lean_section(lean_text, "pairsCanon86")
    lean_246 = _parse_lean_section(lean_text, "pairsVoieB")

    assert len(js_pairs) == 120
    assert len(lean_z2) == 4
    assert len(lean_86) == 40
    assert len(lean_246) == 120
    assert js_pairs == lean_246
    assert set(lean_z2) < set(lean_86) < set(lean_246)

    # Resynchronisation site web (post-fed74cb) : Audace en Z=3 (2,0), zéro Excitation, zéro iso-A
    z3_a1_half = [p for p in lean_246 if p[0] == 3 and p[1] == 2 and p[2] == 1 and p[3] == 0]
    assert len(z3_a1_half) == 1 and z3_a1_half[0][5] == "Audace"
    assert "Excitation" not in js_text and "Excitation" not in lean_text
    assert "iso-A" not in js_text


def test_invariants_uniqueness_involution_l1_barycentre_d4() -> None:
    lean_text = LEAN_OUT.read_text(encoding="utf-8")
    centres = re.findall(r'\((\d+),\s*"([^"]+)"\)', lean_text.split("def centresZ012")[0])
    assert len(centres) == 6
    pairs = _parse_lean_section(lean_text, "pairsVoieB")

    labels = [lab.lower() for _, lab in centres]
    pts = []
    for z, xn, xd, yn, yd, left, right, _, _, _ in pairs:
        lx, ly = Fraction(xn, xd), Fraction(yn, yd)
        rx, ry = _antagonist(lx, ly)
        assert _antagonist(rx, ry) == (lx, ly), left
        assert abs(lx) + abs(ly) <= 2 * z - 2, left
        labels.extend([left.lower(), right.lower()])
        pts.extend([(z, lx, ly), (z, rx, ry)])

    assert len(labels) == 246
    assert len(set(labels)) == 246

    for z in (2, 3, 4, 5):
        layer = {(x, y) for zz, x, y in pts if zz == z}
        assert sum(x for x, _ in layer) == 0
        assert sum(y for _, y in layer) == 0
        for x, y in layer:
            for sym in ((-x, y), (x, -y), (-x, -y), (y, x), (-y, -x), (-y, x), (y, -x)):
                assert sym in layer, (z, x, y, sym)


def test_hygiene_zero_third_party_zero_nc() -> None:
    for path in (JS_SRC, GEN_JS, LEAN_OUT):
        txt = path.read_text(encoding="utf-8")
        assert not re.search(r"CC[- ]?BY[- ]?NC[- ]?SA", txt, re.I), path
        assert not re.search(r"\b(NRC-VAD|FANCat|DIMA)\b", txt, re.I) or "0 DIMA" in txt, path


def test_v31_nodup_bridge_d4_and_crispation() -> None:
    js_text = JS_SRC.read_text(encoding="utf-8")
    lean_text = LEAN_OUT.read_text(encoding="utf-8")

    # Resynchronisation Lot 1 S1 (2A) : Crispation remplace Rage en Z=3 DYAD_R 1/2
    assert "'Crispation'" in js_text
    assert '"Crispation"' in lean_text
    assert "'Rage'" not in js_text
    assert '"Rage"' not in lean_text

    # Nouveaux théorèmes certifiés Lean 4 (0 sorry, 0 native_decide)
    for thm in (
        "coords8_nodup_z2",
        "coords8_nodup_z3",
        "coords8_nodup_z4",
        "coords8_nodup_z5",
        "coords8_nodup_voieB",
        "centresZ012_bridge_core",
        "pairsZ2_bridge_prototypes",
        "pairsCanon86_bridge_core_affect",
        "pairsVoieB_scale8_valid_filled",
        "antagonist_equivariant_reflX",
        "antagonist_equivariant_swap",
        "d4_equivariance_antagonist",
    ):
        assert f"theorem {thm}" in lean_text, f"Théorème manquant : {thm}"
    body = lean_text.split("namespace Cartograffect.TaxonomyVoieB246", 1)[1]
    body_no_comments = re.sub(r"/-.*?-/", "", body, flags=re.S)
    body_no_comments = re.sub(r"--[^\n]*", "", body_no_comments)
    assert not re.search(r"\b(?:sorry|native_decide)\b", body_no_comments)
