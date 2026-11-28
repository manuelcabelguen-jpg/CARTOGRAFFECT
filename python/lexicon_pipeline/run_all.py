# SPDX-License-Identifier: AGPL-3.0-or-later
"""
run_all.py — Micro-Passe 6 : Orchestrateur reproductible bout-en-bout du pipeline
CARTOGRAFFECT v3.0.0 (MP1 -> MP6).

Exécute séquentiellement en sous-processus contrôlés (arrêt immédiat au premier
code retour non nul et journalisation horodatée) :
  1. python/lexicon_pipeline/01_ingest_normalize.py
  2. python/lexicon_pipeline/02_bridge_psychometrics.py
  3. python/lexicon_pipeline/03a_build_class_anchors_draft.py
  4. python/lexicon_pipeline/03_project_surface_v3.py
  5. python/lexicon_pipeline/04_compute_antagonism.py
  6. python/lexicon_pipeline/05_export_web_payload.py
  7. python -m pytest -v python/
  8. python scripts/check_consistency.py --strict
  9. (optionnel --with-lean) lake build

Garanties :
- N'écrase jamais les fichiers de configuration édités manuellement sous data/config/
  sauf si --overwrite-config est explicitement passé.
- Vérifie avant de terminer que data/config/dima_class_to_subsector_109.yaml
  conserve clinical_review_status == "APPROVED".
- Ne modifie jamais Cartograffect/ (noyau Lean 4 strictement en lecture seule).
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PIPELINE_DIR = REPO_ROOT / "python" / "lexicon_pipeline"
YAML_ANCHORS_PATH = REPO_ROOT / "data" / "config" / "dima_class_to_subsector_109.yaml"
PUBLIC_WEB_JSON = REPO_ROOT / "data" / "processed" / "cartograffect_lexicon_v3_web_public.json"
LOCAL_FULL_WEB_JSON = REPO_ROOT / "data" / "processed" / "cartograffect_lexicon_v3_web_local_full.json"

MANUAL_CONFIG_FILES: tuple[Path, ...] = (
    REPO_ROOT / "data" / "config" / "z_plus_metaphor_exclusions.csv",
    REPO_ROOT / "data" / "config" / "fr_en_bridge_overrides.csv",
    REPO_ROOT / "data" / "config" / "canonical_z0_z2_anchors.json",
    YAML_ANCHORS_PATH,
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_yaml_parser() -> Any:
    mp4_path = PIPELINE_DIR / "03_project_surface_v3.py"
    spec = importlib.util.spec_from_file_location("mp4_yaml_loader", str(mp4_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger le parseur YAML depuis {mp4_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.parse_anchors_yaml


def _run_step(index: int, total: int, label: str, cmd: list[str], env: dict[str, str]) -> int:
    print(f"[{_now_ts()}] [{index}/{total}] START {label}", flush=True)
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, check=False)
    elapsed = time.perf_counter() - t0
    if proc.returncode != 0:
        print(
            f"[{_now_ts()}] [{index}/{total}] FAIL  {label} (rc={proc.returncode}, {elapsed:.2f}s)",
            file=sys.stderr,
            flush=True,
        )
        return int(proc.returncode)
    print(f"[{_now_ts()}] [{index}/{total}] DONE  {label} (rc=0, {elapsed:.2f}s)", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Orchestrateur reproductible du pipeline CARTOGRAFFECT v3.0.0 (MP1 -> MP6)."
    )
    parser.add_argument(
        "--with-lean",
        action="store_true",
        help="Exécute également `lake build` pour vérifier la compilation complète du noyau Lean 4.",
    )
    parser.add_argument(
        "--overwrite-config",
        action="store_true",
        help=(
            "Autorise l'écrasement des fichiers de configuration sous data/config/ "
            "(désactivé par défaut pour préserver toute édition manuelle)."
        ),
    )
    args = parser.parse_args(argv)

    # Mémoriser les empreintes des fichiers de config manuels avant exécution
    pre_config_hashes: dict[Path, str] = {}
    if not args.overwrite_config:
        for cfg_path in MANUAL_CONFIG_FILES:
            if cfg_path.is_file():
                pre_config_hashes[cfg_path] = _sha256_file(cfg_path)

    py_exe = sys.executable
    ovr_flag = ["--overwrite-config"] if args.overwrite_config else []

    steps: list[tuple[str, list[str]]] = [
        ("01_ingest_normalize.py", [py_exe, str(PIPELINE_DIR / "01_ingest_normalize.py"), *ovr_flag]),
        ("02_bridge_psychometrics.py", [py_exe, str(PIPELINE_DIR / "02_bridge_psychometrics.py"), *ovr_flag]),
        ("03a_build_class_anchors_draft.py", [py_exe, str(PIPELINE_DIR / "03a_build_class_anchors_draft.py"), *ovr_flag]),
        ("03_project_surface_v3.py", [py_exe, str(PIPELINE_DIR / "03_project_surface_v3.py")]),
        ("04_compute_antagonism.py", [py_exe, str(PIPELINE_DIR / "04_compute_antagonism.py")]),
        ("05_export_web_payload.py", [py_exe, str(PIPELINE_DIR / "05_export_web_payload.py")]),
        ("pytest -v python/", [py_exe, "-m", "pytest", "-v", "python/"]),
        ("scripts/check_consistency.py --strict", [py_exe, str(REPO_ROOT / "scripts" / "check_consistency.py"), "--strict"]),
    ]
    if args.with_lean:
        steps.append(("lake build", ["lake", "build"]))

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    print(
        f"[{_now_ts()}] Pipeline CARTOGRAFFECT v3.0.0 — {len(steps)} étapes "
        f"(with_lean={args.with_lean}, overwrite_config={args.overwrite_config})",
        flush=True,
    )

    t_all = time.perf_counter()
    total = len(steps)
    for idx, (label, cmd) in enumerate(steps, 1):
        rc = _run_step(idx, total, label, cmd, env=env)
        if rc != 0:
            return rc

    # Vérification finale 1 : aucun fichier de configuration manuel écrasé sans --overwrite-config
    if not args.overwrite_config:
        for cfg_path, before_sha in pre_config_hashes.items():
            if not cfg_path.is_file():
                print(
                    f"[{_now_ts()}] ERROR: Fichier de config disparu : {cfg_path.relative_to(REPO_ROOT).as_posix()}",
                    file=sys.stderr,
                )
                return 1
            after_sha = _sha256_file(cfg_path)
            if after_sha != before_sha:
                print(
                    f"[{_now_ts()}] ERROR: Fichier de config modifié sans --overwrite-config : "
                    f"{cfg_path.relative_to(REPO_ROOT).as_posix()} ({before_sha[:12]} -> {after_sha[:12]})",
                    file=sys.stderr,
                )
                return 1

    # Vérification finale 2 : clinical_review_status == "APPROVED" dans dima_class_to_subsector_109.yaml
    if not YAML_ANCHORS_PATH.is_file():
        print(f"[{_now_ts()}] ERROR: {YAML_ANCHORS_PATH.relative_to(REPO_ROOT).as_posix()} introuvable.", file=sys.stderr)
        return 1
    parse_anchors_yaml = _load_yaml_parser()
    yaml_data = parse_anchors_yaml(YAML_ANCHORS_PATH.read_text(encoding="utf-8"))
    review_status = yaml_data.get("clinical_review_status")
    if review_status != "APPROVED":
        print(
            f"[{_now_ts()}] ERROR: dima_class_to_subsector_109.yaml clinical_review_status={review_status!r} != 'APPROVED'",
            file=sys.stderr,
        )
        return 1

    pub_sha = _sha256_file(PUBLIC_WEB_JSON)
    loc_sha = _sha256_file(LOCAL_FULL_WEB_JSON)
    total_elapsed = time.perf_counter() - t_all
    print(f"[{_now_ts()}] [VERIFY] clinical_review_status == 'APPROVED' (PASS) | config protection (PASS)", flush=True)
    print(f"[{_now_ts()}] [SHA-256] {PUBLIC_WEB_JSON.relative_to(REPO_ROOT).as_posix()} = {pub_sha}", flush=True)
    print(f"[{_now_ts()}] [SHA-256] {LOCAL_FULL_WEB_JSON.relative_to(REPO_ROOT).as_posix()} = {loc_sha}", flush=True)
    print(f"[{_now_ts()}] ALL {total}/{total} STEPS PASSED in {total_elapsed:.2f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
