#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Constructeur CLI FAIR4RS de la couche unifiée d'ancres intermédiaires Z3–Z5
(CARTOGRAFFECT Base 86 · topologie L1 + gradients X/Y + audit lexical).

Exemples d'utilisation :
  # 1. Construction par défaut (1 164 satellites Z3–Z5 enrichis + audit lexical)
  python scripts/build_dyadic_sub_anchors.py

  # 2. Réimport d'un JSON calibré exporté depuis le visualiseur HTML
  python scripts/build_dyadic_sub_anchors.py --calibration-overrides cartograffect_intermediate_anchors_z35_calibrated.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.dyadic_sub_anchors import (  # noqa: E402
    DEFAULT_BASSINS_JSON,
    DEFAULT_D4_ATLAS_JSON,
    DEFAULT_INTERMEDIATE_OUT_JSON,
    DEFAULT_LEXICAL_AUDIT_OUT_JSON,
    audit_corpus_lexicon,
    build_unified_intermediate_anchors_dataset,
    normalize_lexical_term,
)
from scripts.build_base86_clinique import (  # noqa: E402
    _configure_stdio,
    _rel_posix,
    _write_csv_atomic,
    _write_text_atomic,
)

DEFAULT_CSV_OUT = (
    REPO_ROOT
    / "data"
    / "processed"
    / "intermediate_anchors"
    / "cartograffect_intermediate_anchors_z35.csv"
)

CSV_FIELDNAMES: list[str] = [
    "id",
    "terme_fr",
    "terme_fr_norm",
    "ancre_86_id",
    "ancre_label_fr",
    "strata_z",
    "edge",
    "role",
    "lexical_audit_flag",
    "edge_anchor_a_id",
    "edge_anchor_b_id",
    "edge_anchor_a_label",
    "edge_anchor_b_label",
    "edge_t",
    "x_topo",
    "y_topo",
    "z_topo",
    "x_calib",
    "y_calib",
    "z_calib",
    "dx",
    "dy",
    "l1_shift",
    "epistemic_regime",
    "kinetic_regime",
    "structural_axis",
    "involutive_operator",
    "involutive_partner_fr",
    "d4_orbit_id",
    "d4_multiplet_id",
]


def _load_calibration_overrides(path: Path | None) -> dict[str, dict[str, Any]] | None:
    if path is None:
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    overrides: dict[str, dict[str, Any]] = {}
    items = (
        raw.get("satellites")
        or raw.get("intermediate_anchors")
        or raw.get("sub_anchors")
        or raw
    ) if isinstance(raw, dict) else raw
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            key_raw = item.get("terme_fr_norm") or item.get("terme_fr") or item.get("id")
            if not key_raw:
                continue
            key = (
                normalize_lexical_term(str(key_raw))
                if (item.get("terme_fr_norm") or item.get("terme_fr"))
                else str(key_raw)
            )
            overrides[key] = item
    elif isinstance(items, dict):
        for sid, val in items.items():
            if isinstance(val, dict):
                overrides[normalize_lexical_term(str(sid)) if not str(sid).startswith(("CARTO_", "D4")) else str(sid)] = val
    return overrides


def _to_csv_rows(satellites: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for sat in satellites:
        ea = sat.get("edge_anchors") or ["", ""]
        eal = sat.get("edge_anchor_labels") or ["", ""]
        ct = sat["coords_topo"]
        cc = sat["coords_calib"]
        cd = sat["calibration_delta"]
        gp = sat["gradient_profile"]
        rows.append({
            "id": sat["id"],
            "terme_fr": sat["terme_fr"],
            "terme_fr_norm": sat["terme_fr_norm"],
            "ancre_86_id": sat["ancre_86_id"],
            "ancre_label_fr": sat["ancre_label_fr"],
            "strata_z": sat["strata_z"],
            "edge": sat["edge"],
            "role": sat["role"],
            "lexical_audit_flag": sat["lexical_audit_flag"],
            "edge_anchor_a_id": ea[0],
            "edge_anchor_b_id": ea[1],
            "edge_anchor_a_label": eal[0],
            "edge_anchor_b_label": eal[1],
            "edge_t": sat["edge_t"] if sat.get("edge_t") is not None else "",
            "x_topo": ct["x"],
            "y_topo": ct["y"],
            "z_topo": ct["z"],
            "x_calib": cc["x"],
            "y_calib": cc["y"],
            "z_calib": cc["z"],
            "dx": cd["dx"],
            "dy": cd["dy"],
            "l1_shift": cd["l1_shift"],
            "epistemic_regime": gp["epistemic_regime"],
            "kinetic_regime": gp["kinetic_regime"],
            "structural_axis": gp["structural_axis"],
            "involutive_operator": sat["involutive_operator"],
            "involutive_partner_fr": sat["involutive_partner_fr"],
            "d4_orbit_id": sat["d4_orbit_id"],
            "d4_multiplet_id": sat["d4_multiplet_id"],
        })
    return rows


def build_and_export_intermediate_anchors(
    *,
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    d4_atlas_json: Path = DEFAULT_D4_ATLAS_JSON,
    json_output: Path = DEFAULT_INTERMEDIATE_OUT_JSON,
    csv_output: Path | None = DEFAULT_CSV_OUT,
    audit_output: Path | None = DEFAULT_LEXICAL_AUDIT_OUT_JSON,
    calibration_overrides_json: Path | None = None,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    missing = [_rel_posix(p) for p in (bassins_json, d4_atlas_json) if not p.is_file()]
    if missing:
        msg = f"[SKIP] Fichier(s) requis absent(s) : {missing}"
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    overrides = _load_calibration_overrides(calibration_overrides_json)
    dataset = build_unified_intermediate_anchors_dataset(
        bassins_json=bassins_json,
        d4_atlas_json=d4_atlas_json,
        calibration_overrides=overrides,
    )

    payload_text = json.dumps(dataset, ensure_ascii=False, indent=2) + "\n"
    _write_text_atomic(json_output, payload_text)
    sha_json = hashlib.sha256(json_output.read_bytes()).hexdigest()

    csv_written = None
    if csv_output is not None:
        _write_csv_atomic(csv_output, CSV_FIELDNAMES, _to_csv_rows(dataset["satellites"]))
        csv_written = _rel_posix(csv_output)

    audit_written = None
    audit_summary = None
    if audit_output is not None:
        audit_report = audit_corpus_lexicon(
            bassins_json=bassins_json,
            d4_atlas_json=d4_atlas_json,
            enriched_satellites=dataset["satellites"],
        )
        audit_text = json.dumps(audit_report, ensure_ascii=False, indent=2) + "\n"
        _write_text_atomic(audit_output, audit_text)
        audit_written = _rel_posix(audit_output)
        audit_summary = audit_report["summary"]

    inv = dataset["invariants"]
    return {
        "json_output": _rel_posix(json_output),
        "csv_output": csv_written,
        "audit_output": audit_written,
        "audit_summary": audit_summary,
        "sha256": sha_json,
        "total_satellites_z35": inv["total_satellites_z35"],
        "counts_by_z": inv["counts_by_z"],
        "counts_by_role": inv["counts_by_role"],
        "counts_by_lexical_flag": inv["counts_by_lexical_flag"],
        "n_recalibrated": inv["n_recalibrated"],
        "max_topo_l1_err": inv["max_topo_l1_err"],
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Génère la couche unifiée Z3–Z5 d'ancres intermédiaires recalibrables "
            "à partir des satellites existants, évalue les profils X/Y et audite le lexique."
        )
    )
    parser.add_argument("--bassins-json", type=Path, default=DEFAULT_BASSINS_JSON)
    parser.add_argument("--d4-atlas-json", type=Path, default=DEFAULT_D4_ATLAS_JSON)
    parser.add_argument(
        "--calibration-overrides",
        type=Path,
        default=None,
        help="Chemin vers un JSON calibré exporté depuis le visualiseur pour réappliquer promotions et deltas",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_INTERMEDIATE_OUT_JSON)
    parser.add_argument("--csv-output", type=Path, default=DEFAULT_CSV_OUT)
    parser.add_argument("--no-csv", action="store_true", help="Ne pas générer le miroir CSV")
    parser.add_argument(
        "--audit-report",
        type=Path,
        default=DEFAULT_LEXICAL_AUDIT_OUT_JSON,
        help="Chemin du rapport JSON d'audit lexical (noms communs simples non combinés)",
    )
    parser.add_argument("--no-audit-report", action="store_true", help="Ne pas écrire le rapport JSON d'audit lexical")
    parser.add_argument("--require-inputs", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        res = build_and_export_intermediate_anchors(
            bassins_json=args.bassins_json,
            d4_atlas_json=args.d4_atlas_json,
            json_output=args.output,
            csv_output=None if args.no_csv else args.csv_output,
            audit_output=None if args.no_audit_report else args.audit_report,
            calibration_overrides_json=args.calibration_overrides,
            require_inputs=args.require_inputs,
        )
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 1

    if res is None:
        return 0
    cz = res["counts_by_z"]
    cr = res["counts_by_role"]
    cf = res["counts_by_lexical_flag"]
    print(
        f"WROTE {res['json_output']} (sha256={res['sha256'][:16]}...) "
        f"[{res['total_satellites_z35']} satellites Z3–Z5 (Z3={cz['Z3']}, Z4={cz['Z4']}, Z5={cz['Z5']}), "
        f"promus={cr['intermediate_anchor']}, recalibres={res['n_recalibrated']}, "
        f"noms_simples={cf['valid_affective_noun']}, composes={cf['compound_term']}, "
        f"non_affectifs={cf['non_affective_candidate']}, max_l1_err={res['max_topo_l1_err']}]"
    )
    if res["audit_summary"] is not None:
        s = res["audit_summary"]
        print(
            f"AUDIT LEXICAL ({res['audit_output']}) [non bloquant sur le corpus existant] : "
            f"satellites={s['satellites_z35_audited']} "
            f"(noms_simples={s['satellites_valid_affective_noun']}, "
            f"composes={s['satellites_compound_term']}, "
            f"non_affectifs={s['satellites_non_affective_candidate']}, "
            f"promus={s['intermediate_anchors_promoted']}) | "
            f"doublons_globaux={s['global_duplicate_count']} | "
            f"entrées multi-mots={s['multiword_entries_total']} "
            f"({s['multiword_anchors_count']} ancre, {s['multiword_satellites_count']} satellites) | "
            f"adjectifs/participes suspects={s['non_noun_suspects_count']} | "
            f"substantifs non affectifs suspects={s.get('non_affective_suspects_count', 0)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
