#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Suite de tests adversariaux pour `scripts/check_consistency.py`,
`scripts/sync_metadata.py`, `scripts/export_site_payload.py` et le comportement
de repli (`[SKIP]`) en l'absence des jeux de données tiers non redistribuables
(bibliothèque standard Python 3.10+ uniquement).
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent
CHECK_SCRIPT = REPO_ROOT / "scripts" / "check_consistency.py"
SYNC_SCRIPT = REPO_ROOT / "scripts" / "sync_metadata.py"
EXPORT_SCRIPT = REPO_ROOT / "scripts" / "export_site_payload.py"

REQUIRED_COPY_PATHS = (
    "VERSION",
    "README.md",
    "VALIDATION.md",
    "CITATION.cff",
    ".zenodo.json",
    "manifest.json",
    "NOTICE",
    "LICENSE",
    "LICENSE-CC-BY-4.0.md",
    "CHANGELOG.md",
    "DECISIONS_V3.md",
    "FORMAL_AUDIT_PACK.md",
    "DATA_PROVENANCE.md",
    ".gitattributes",
    "Cartograffect.lean",
    "docs/01-Article_Cartograffect.md",
    "docs/02-Inventaire_176.md",
    "docs/CONVERGENCE_MATRIX.md",
    "extensions/predictive_engine/EPISTEMIC_STATUS.md",
    "extensions/predictive_engine/PredictiveEngineCanonical.lean",
    "extensions/tableau1b/tableau1b_data.js",
    "extensions/in_silico/EPISTEMIC_STATUS.md",
    "extensions/in_silico/pyproject.toml",
    "extensions/in_silico/uv.lock",
    "extensions/in_silico/data/lexicon_176.json",
    "exports/tableau1b_v3.json",
    "exports/cartograffect_tableau1b_2d3d.html",
    "python/cartograffect_predictive_engine.py",
    "python/test_predictive_engine.py",
    "python/test_allostatic_kinetics.py",
    "scripts/build_tableau1b_viewer.py",
    "scripts/export_taxonomy_voie_b_246.js",
    "tests/test_taxonomy_voie_b_246.py",
    "scripts/check_consistency.py",
    "scripts/export_site_payload.py",
    "scripts/sync_metadata.py",
)

REQUIRED_COPY_DIRS = (
    "Cartograffect",
    "rocq/theories",
    "agda/src",
    "dafny/src",
    "smt/theories",
    "tla/specs",
)

FORMAL_SOURCE_SUFFIXES = frozenset({".lean", ".v", ".agda", ".dfy", ".smt2", ".tla", ".cfg"})


def _run_script(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _copy_if_file(src_root: Path, dst_root: Path, rel: str) -> None:
    src = src_root / rel
    if not src.is_file():
        return
    dst = dst_root / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _make_temp_repo(tmpdir: Path) -> Path:
    for rel in REQUIRED_COPY_PATHS:
        _copy_if_file(REPO_ROOT, tmpdir, rel)

    for rel_dir in REQUIRED_COPY_DIRS:
        src_dir = REPO_ROOT / rel_dir
        if src_dir.is_dir():
            for path in src_dir.rglob("*"):
                if path.is_file() and path.suffix in FORMAL_SOURCE_SUFFIXES:
                    _copy_if_file(REPO_ROOT, tmpdir, path.relative_to(REPO_ROOT).as_posix())

    results_dir = REPO_ROOT / "extensions/in_silico/results"
    if results_dir.is_dir():
        for path in results_dir.rglob("*.json"):
            _copy_if_file(REPO_ROOT, tmpdir, path.relative_to(REPO_ROOT).as_posix())

    subprocess.run(["git", "init", "-q", str(tmpdir)], check=True)
    subprocess.run(
        ["git", "-C", str(tmpdir), "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "add", "-A"],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return tmpdir


class TestCheckConsistencyGuardrails(unittest.TestCase):
    def _assert_check_fails_on_category(self, repo: Path, expected_category: str) -> None:
        proc = _run_script(CHECK_SCRIPT, "--strict", "--json", "--root", str(repo))
        self.assertEqual(
            proc.returncode,
            1,
            f"Échec attendu (code 1) mais code={proc.returncode}.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )
        report = json.loads(proc.stdout)
        self.assertEqual(report["status"], "FAIL")
        by_key = {cat["key"]: cat for cat in report["categories"]}
        self.assertIn(expected_category, by_key)
        self.assertFalse(
            by_key[expected_category]["passed"],
            f"La catégorie '{expected_category}' aurait dû échouer : {by_key[expected_category]}",
        )

    def test_real_repository_passes_strict(self) -> None:
        proc = _run_script(CHECK_SCRIPT, "--strict", "--json", "--root", str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
        report = json.loads(proc.stdout)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["summary"]["categories_passed"], 7)
        self.assertEqual(report["summary"]["total_errors"], 0)

    def test_isolated_baseline_copy_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            proc = _run_script(CHECK_SCRIPT, "--strict", "--json", "--root", str(repo))
            self.assertEqual(proc.returncode, 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
            report = json.loads(proc.stdout)
            self.assertEqual(report["status"], "PASS")

    def test_fault_version_desync_zenodo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            zpath = repo / ".zenodo.json"
            data = json.loads(zpath.read_text(encoding="utf-8"))
            maj, mino, pat = (repo / "VERSION").read_text(encoding="utf-8").strip().split(".")
            data["version"] = f"{maj}.{mino}.{int(pat) + 1}"
            zpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self._assert_check_fails_on_category(repo, "version_parity")

    def test_fault_zenodo_composite_license_and(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            zpath = repo / ".zenodo.json"
            data = json.loads(zpath.read_text(encoding="utf-8"))
            data["license"] = "AGPL-3.0-or-later AND CC-BY-4.0"
            zpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self._assert_check_fails_on_category(repo, "zenodo_cff_spdx")

    def test_fault_nc_clause_injected_in_source_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            core_path = repo / "Cartograffect/CoreAffect.lean"
            text = core_path.read_text(encoding="utf-8")
            injected_nc = "AGPL-3.0-or-later AND CC-BY-" + "NC-SA-4.0"
            core_path.write_text(
                text.replace("AGPL-3.0-or-later", injected_nc, 1),
                encoding="utf-8",
            )
            self._assert_check_fails_on_category(repo, "zenodo_cff_spdx")

    def test_fault_lexicon176_sha256_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            lex_path = repo / "Cartograffect/Lexicon176.lean"
            raw = lex_path.read_bytes()
            lex_path.write_bytes(raw + b"\n")
            self._assert_check_fails_on_category(repo, "strate0_integrity")

    def test_fault_uncommented_sorry_and_native_decide_in_lean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            core_path = repo / "Cartograffect/CoreAffect.lean"
            text = core_path.read_text(encoding="utf-8")
            core_path.write_text(
                text + "\ntheorem injected_gap : True := by native_decide\n",
                encoding="utf-8",
            )
            self._assert_check_fails_on_category(repo, "strate0_integrity")

    def test_commented_sorry_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            core_path = repo / "Cartograffect/CoreAffect.lean"
            text = core_path.read_text(encoding="utf-8")
            core_path.write_text(
                text
                + "\n-- sorry admit native_decide axiom\n"
                + "/- outer /- nested sorry admit -/ outer -/\n",
                encoding="utf-8",
            )
            proc = _run_script(CHECK_SCRIPT, "--strict", "--json", "--root", str(repo))
            self.assertEqual(proc.returncode, 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")

    def test_fault_user_path_leak_in_tracked_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            leak_file = repo / "docs/LEAK_TEST.md"
            leak_value = "C:\\" + "Users\\" + ("dr" + "cab") + "\\Desktop\\secret.txt\n"
            leak_file.write_text(leak_value, encoding="utf-8")
            subprocess.run(
                ["git", "-C", str(repo), "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "add", "docs/LEAK_TEST.md"],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._assert_check_fails_on_category(repo, "zero_leak_zenodo_hygiene")

    def test_fault_a4_sanctuaire_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            art_path = repo / "docs/01-Article_Cartograffect.md"
            text = art_path.read_text(encoding="utf-8")
            marker = "## Disponibilité des données"
            injected = text.replace(marker, f"Valeur interdite PXP_BIC = 1.0000.\n\n{marker}", 1)
            art_path.write_text(injected, encoding="utf-8")
            self._assert_check_fails_on_category(repo, "epistemic_compartmentalization")

    def test_fault_results_json_windows_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            res_path = repo / "extensions/in_silico/results/exp01_statistics.json"
            data = json.loads(res_path.read_text(encoding="utf-8"))
            data["figure_path"] = "D:\\Artifacts\\fig1.png"
            res_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self._assert_check_fails_on_category(repo, "tracked_results_json")

    def test_sync_metadata_check_and_apply_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            maj, mino, pat = (repo / "VERSION").read_text(encoding="utf-8").strip().split(".")
            (repo / "VERSION").write_text(f"{maj}.{mino}.{int(pat) + 1}\n", encoding="utf-8")

            check_before = _run_script(SYNC_SCRIPT, "--check", "--root", str(repo))
            self.assertEqual(check_before.returncode, 1)
            self.assertIn("DESYNC DETECTED", check_before.stdout)
            self.assertIn("--- a/.zenodo.json", check_before.stdout)

            apply_proc = _run_script(SYNC_SCRIPT, "--apply", "--root", str(repo))
            self.assertEqual(apply_proc.returncode, 0, apply_proc.stdout + apply_proc.stderr)

            check_after = _run_script(SYNC_SCRIPT, "--check", "--root", str(repo))
            self.assertEqual(check_after.returncode, 0, check_after.stdout + check_after.stderr)
            self.assertIn("SYNC OK", check_after.stdout)

    def test_export_site_payload_determinism_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "a.json"
            out_b = Path(tmp) / "b.json"

            p1 = _run_script(EXPORT_SCRIPT, "--root", str(REPO_ROOT), "--output", str(out_a))
            self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)
            p2 = _run_script(EXPORT_SCRIPT, "--root", str(REPO_ROOT), "--output", str(out_b))
            self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)

            bytes_a = out_a.read_bytes()
            bytes_b = out_b.read_bytes()
            self.assertEqual(bytes_a, bytes_b)

            chk = _run_script(EXPORT_SCRIPT, "--check", "--root", str(REPO_ROOT), "--output", str(out_a))
            self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
            self.assertIn("PAYLOAD CHECK OK", chk.stdout)

            expected_version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
            manifest_data = json.loads((REPO_ROOT / "manifest.json").read_text(encoding="utf-8"))
            expected_date = manifest_data["release_date"]
            expected_ms_ver = manifest_data["strate_0_core"]["manuscript"]["version"]

            payload = json.loads(bytes_a.decode("utf-8"))
            self.assertEqual(payload["schema_version"], "2.0")
            self.assertEqual(payload["release"]["version"], expected_version)
            self.assertEqual(payload["release"]["tag"], f"v{expected_version}")
            self.assertEqual(payload["release"]["date"], expected_date)
            self.assertEqual(payload["strate_0_core"]["manuscript_version"], expected_ms_ver)
            self.assertIn("non mathématicien formel", payload["ai_disclosure"]["verification_and_audit_status"])
            self.assertIn("ligne par ligne", payload["ai_disclosure"]["verification_and_audit_status"])
            self.assertEqual(payload["identifiers"]["cipo_registration"], "1233199")
            self.assertEqual(payload["identifiers"]["zenodo_article_doi"], "10.5281/zenodo.24022794")
            self.assertEqual(payload["identifiers"]["zenodo_article_v3_doi"], "10.5281/zenodo.25551357")
            self.assertEqual(payload["strate_0_core"]["normative_modules_count"], 8)
            self.assertEqual(payload["strate_0_core"]["theorems_substantial"], 162)
            self.assertEqual(payload["strate_0_core"]["exported_declarations"], 183)
            self.assertEqual(payload["strate_0_core"]["auxiliary_lemmas"], 21)
            self.assertEqual(payload["strate_0_core"]["pillar_theorems_count"], 8)
            self.assertEqual(payload["strate_0_core"]["sorry_count"], 0)
            self.assertEqual(payload["strate_0_core"]["native_decide_count"], 0)
            self.assertEqual(payload["strate_0_core"]["canonical_extension"]["theorems_own"], 16)
            self.assertEqual(payload["strate_0_core"]["canonical_extension"]["exported_declarations"], 21)
            self.assertEqual(payload["strate_0_core"]["allostatic_kinetics_extension"]["exported_declarations"], 15)
            self.assertEqual(payload["strate_0_core"]["allostatic_kinetics_extension"]["python_unit_tests_count"], 7)
            self.assertEqual(payload["strate_0_core"]["taxonomy_voie_b_246_extension"]["states_count"], 246)
            self.assertEqual(payload["strate_0_core"]["taxonomy_voie_b_246_extension"]["exported_declarations"], 26)
            self.assertEqual(payload["strate_0_core"]["taxonomy_voie_b_246_extension"]["third_party_corpora"], [])
            self.assertEqual(payload["strate_0_core"]["python_unit_tests_count"], 14)
            self.assertEqual(payload["strate_0_core"]["predictions_count"], 5)
            self.assertEqual(payload["exploratory_annexes"]["lexicon_176"]["states_count"], 176)
            self.assertEqual(payload["tableau_1b_explorer"]["states_count"], 110)
            self.assertEqual(payload["tableau_1b_explorer"]["subsectors_count"], 17)
            self.assertEqual(payload["tableau_1b_explorer"]["third_party_corpora"], [])
            arb = payload["v3_locked_arbitrations"]
            self.assertEqual(arb["s4_b2_taxonomy_counts"]["active_web_voie_b_states"], 246)
            self.assertEqual(arb["s4_b2_taxonomy_counts"]["canonical_integer_taxonomy_states"], 86)
            self.assertEqual(arb["s6_allostatic_mobilization"]["python_field"], "mobilisation_allostatique")
            self.assertTrue(arb["s6_allostatic_mobilization"]["decoupled_from_xyz"])
            self.assertIn("Rolls, 2014, 2025", arb["s7_rolls_and_editorial"]["rolls_citation"])
            self.assertEqual(arb["s7_rolls_and_editorial"]["editorial_workflow"], "Workflow C (bi-registre)")
            self.assertEqual(payload["licenses"]["code_spdx"], "AGPL-3.0-or-later")
            self.assertEqual(payload["licenses"]["docs_and_data_spdx"], "CC-BY-4.0")
            self.assertFalse(payload["licenses"]["non_commercial_clauses_in_code"])
            payload_no_chg = json.loads(bytes_a.decode("utf-8"))
            payload_no_chg["release"]["changelog_highlights"] = []
            serialized_no_chg = json.dumps(payload_no_chg, ensure_ascii=False).lower()
            self.assertNotIn(("cc" + " by-" + "nc-sa"), serialized_no_chg)
            self.assertNotIn(("cc-" + "by-" + "nc-sa"), serialized_no_chg)

    def test_fault_preferred_citation_version_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            cpath = repo / "CITATION.cff"
            text = cpath.read_text(encoding="utf-8")
            updated = text.replace('  version: "3.0.0"', '  version: "3.0.9"', 1)
            self.assertNotEqual(text, updated)
            cpath.write_text(updated, encoding="utf-8")
            self._assert_check_fails_on_category(repo, "version_parity")

    def test_fault_manuscript_major_version_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            mpath = repo / "manifest.json"
            data = json.loads(mpath.read_text(encoding="utf-8"))
            data["strate_0_core"]["manuscript"]["version"] = "2.0.0"
            mpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self._assert_check_fails_on_category(repo, "version_parity")

    def test_fault_site_payload_manifest_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            mpath = repo / "manifest.json"
            data = json.loads(mpath.read_text(encoding="utf-8"))
            data["strate_0_core"]["theorems_substantial"] = 130
            mpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

            exp_fail = _run_script(EXPORT_SCRIPT, "--check", "--root", str(repo))
            self.assertEqual(exp_fail.returncode, 1)
            self._assert_check_fails_on_category(repo, "site_payload_contract")

    def test_fault_removed_institutional_mention_in_tracked_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            chg_path = repo / "CHANGELOG.md"
            text = chg_path.read_text(encoding="utf-8")
            injected = "Ordre des psycho" + "logues du Québec (" + "OP" + "Q)\n"
            chg_path.write_text(text + injected, encoding="utf-8")
            self._assert_check_fails_on_category(repo, "zero_leak_zenodo_hygiene")

    def test_fault_missing_cipo_registration_in_zenodo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            zpath = repo / ".zenodo.json"
            data = json.loads(zpath.read_text(encoding="utf-8"))
            data["description"] = str(data["description"]).replace("1233199", "0000000")
            zpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self._assert_check_fails_on_category(repo, "zenodo_cff_spdx")

    def test_purged_third_party_pipelines_absent_and_blocked(self) -> None:
        """Vérifie l'absence des anciens dossiers DIMA/NRC/FAN et le blocage d'un brut tiers injecté."""
        for retired in ("extensions/lexicon", "archive/deprecated_synthetic_v2", "python/raw_db_consolidation"):
            self.assertFalse((REPO_ROOT / retired).exists(), f"Dossier purgé encore présent : {retired}")

        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_temp_repo(Path(tmp))
            raw_file = repo / "NRC-VAD-Lexicon-v2.1.txt"
            raw_file.write_text("joy\t0.9\t0.7\t0.8\n", encoding="utf-8")
            subprocess.run(
                ["git", "-C", str(repo), "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "add", "NRC-VAD-Lexicon-v2.1.txt"],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._assert_check_fails_on_category(repo, "zero_leak_zenodo_hygiene")


if __name__ == "__main__":
    unittest.main()
