#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Construit la surface radiale symétrique à 5 anneaux E/I de Lexicon176 et exporte
`data/processed/lexicon176_radial_web.json` (CC-BY-4.0, 100 % Lexicon176 original).

Pipeline déterministe (idempotence cryptographique SHA-256 garantie : aucun horodatage
ni chemin absolu local dans le JSON produit) :
  1. Vérifie l'intégrité du CSV via `01_extract_lexicon176_table.verify_csv` et la parité
     verbatim avec `Cartograffect/Lexicon176.lean`.
  2. Calcule pour les 176 entrées :
     - `(x, y) = (A_ring * X_crown, A_ring * Y_crown)`
     - `r_l1 = |x| + |y|`, `r_l2 = hypot(x, y)`
     - le miroir théorique iso-A `A(P1)` : `(A_ring_1 * X_antag, A_ring_1 * Y_antag)`
     - l'écart radial `delta_beta_EI = beta_2 - beta_1` et `delta_A_ring = A_2 - A_1`
     - `dist_to_origin` (distance euclidienne minimale de (0,0) au segment [P1, P2])
     - `abs_det = |x1 * y2 - y1 * x2|`
     - le marqueur `legacy_v1_Y_coupling` (booléen + `option1a_note`)
  3. Sépare explicitement les portées `Z0_Z5` (86 entrées) et `Z6_Z7` (90 entrées) et
     fournit la légende complète du gradient Inhibiteur (trophotrope) -> Équilibre E/I
     -> Excitateur (ergotrope).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_01_PATH = Path(__file__).resolve().with_name("01_extract_lexicon176_table.py")
LEXICON_LEAN_PATH = REPO_ROOT / "Cartograffect" / "Lexicon176.lean"
INPUT_CSV_PATH = REPO_ROOT / "data" / "config" / "lexicon176_radial_A.csv"
OUTPUT_JSON_PATH = REPO_ROOT / "data" / "processed" / "lexicon176_radial_web.json"


def _load_step1_module() -> Any:
    spec = importlib.util.spec_from_file_location("lexicon176_step1", SCRIPT_01_PATH)
    assert spec is not None and spec.loader is not None, f"Impossible de charger {SCRIPT_01_PATH}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


STEP1 = _load_step1_module()

RING_SPECS: tuple[dict[str, Any], ...] = (
    {
        "ei_regime": "centre_suspension",
        "A_ring": 0.0,
        "beta_EI": 0.0,
        "label_fr": "Suspension centrale (0,0,Z)",
        "short_fr": "Centre",
        "pole": "centre",
        "color_hex": "#94a3b8",
        "description_fr": "Opérateur central (0,0,Z) : point fixe de l'antagonisme hors couronnes périphériques.",
    },
    {
        "ei_regime": "inhibition_profonde",
        "A_ring": 0.2,
        "beta_EI": -1.0,
        "label_fr": "Inhibition profonde (trophotrope maximal)",
        "short_fr": "Inhib. profonde",
        "pole": "inhibiteur",
        "color_hex": "#2563eb",
        "description_fr": "Anneau 0.20 (β_E/I = -1.0) : hypo-activation trophotrope profonde, retrait parasympathique ou relâchement maximal.",
    },
    {
        "ei_regime": "inhibition_moderee",
        "A_ring": 0.4,
        "beta_EI": -0.5,
        "label_fr": "Inhibition modérée",
        "short_fr": "Inhib. modérée",
        "pole": "inhibiteur",
        "color_hex": "#38bdf8",
        "description_fr": "Anneau 0.40 (β_E/I = -0.5) : freinage autonome modéré, apaisement posé ou décélération tonique.",
    },
    {
        "ei_regime": "equilibre_EI",
        "A_ring": 0.6,
        "beta_EI": 0.0,
        "label_fr": "Équilibre E/I (anneau neutre)",
        "short_fr": "Équilibre E/I",
        "pole": "equilibre",
        "color_hex": "#e2e8f0",
        "description_fr": "Anneau 0.60 (β_E/I = 0.0) : équilibre sympatho-vagal de référence et modulation tonique stable.",
    },
    {
        "ei_regime": "excitation_soutenue",
        "A_ring": 0.8,
        "beta_EI": 0.5,
        "label_fr": "Excitation soutenue",
        "short_fr": "Excit. soutenue",
        "pole": "excitateur",
        "color_hex": "#f59e0b",
        "description_fr": "Anneau 0.80 (β_E/I = +0.5) : mobilisation ergotrope soutenue, tension orientée ou élan engagé.",
    },
    {
        "ei_regime": "excitation_maximale",
        "A_ring": 1.0,
        "beta_EI": 1.0,
        "label_fr": "Excitation maximale (ergotrope aigu)",
        "short_fr": "Excit. maximale",
        "pole": "excitateur",
        "color_hex": "#ef4444",
        "description_fr": "Anneau 1.00 (β_E/I = +1.0) : pic ergotrope, alarme aiguë, paroxysme moteur ou exultation.",
    },
    {
        "ei_regime": "prototype_z2",
        "A_ring": 1.0,
        "beta_EI": 1.0,
        "label_fr": "Prototype canonique Z = 2 (verrouillé 1.00)",
        "short_fr": "Prototype Z=2",
        "pole": "prototype",
        "color_hex": "#f97316",
        "description_fr": "Anneau 1.00 verrouillé sur les 8 prototypes canoniques Z = 2 (Joie, Tristesse, Peur, Courage, Colère, Calme, Désir, Dégoût).",
    },
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def norm_zero(value: float, decimals: int = 6) -> float:
    """Arrondit de manière déterministe et élimine `-0.0`."""
    rounded = round(float(value), decimals)
    if abs(rounded) < 10 ** (-decimals):
        return 0.0
    return rounded


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_csv_records(csv_path: Path) -> list[dict[str, Any]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=STEP1.CSV_DELIMITER)
        assert reader.fieldnames == STEP1.CSV_FIELDNAMES, (
            f"En-tête CSV inattendu : {reader.fieldnames!r}"
        )
        rows = list(reader)
    assert len(rows) == 176, f"Attendu 176 lignes CSV, trouvé {len(rows)}."
    return rows


def verify_lean_csv_parity(lean_path: Path, csv_rows: list[dict[str, Any]]) -> None:
    """Garantit que les 176 (label_fr, X, Y, Z) du CSV correspondent verbatim à Lexicon176.lean."""
    lean_entries = STEP1.extract_all176_from_lean(lean_path)
    assert len(lean_entries) == len(csv_rows) == 176
    for idx, ((l_label, lx, ly, lz), row) in enumerate(zip(lean_entries, csv_rows), start=1):
        assert int(row["id"]) == idx, f"id CSV != {idx}"
        assert row["label_fr"] == l_label, f"label_fr CSV != Lean à id={idx}: {row['label_fr']} != {l_label}"
        assert int(row["X_crown"]) == lx, f"X_crown CSV != Lean à id={idx}"
        assert int(row["Y_crown"]) == ly, f"Y_crown CSV != Lean à id={idx}"
        assert int(row["Z"]) == lz, f"Z CSV != Lean à id={idx}"


def build_payload(
    lean_path: Path = LEXICON_LEAN_PATH,
    csv_path: Path = INPUT_CSV_PATH,
) -> dict[str, Any]:
    """Construit l'objet JSON canonique complet pour la visualisation web 2D/3D."""
    summary = STEP1.verify_csv(csv_path)
    csv_rows = load_csv_records(csv_path)
    verify_lean_csv_parity(lean_path, csv_rows)

    raw_by_id: dict[int, dict[str, Any]] = {}
    for row in csv_rows:
        eid = int(row["id"])
        raw_by_id[eid] = {
            "id": eid,
            "Z": int(row["Z"]),
            "layer_scope": row["layer_scope"],
            "label_fr": row["label_fr"],
            "type_geom": row["type_geom"],
            "X_crown": int(row["X_crown"]),
            "Y_crown": int(row["Y_crown"]),
            "antagonist_id": int(row["antagonist_id"]),
            "antagonist_label": row["antagonist_label"],
            "A_ring": norm_zero(float(row["A_ring"]), 2),
            "beta_EI": norm_zero(float(row["beta_EI"]), 2),
            "ei_regime": row["ei_regime"],
            "option1a_note": row["option1a_note"],
        }

    entries_out: list[dict[str, Any]] = []
    pairs_map: dict[tuple[int, int], dict[str, Any]] = {}
    by_z_counts: dict[str, int] = {str(z): 0 for z in range(8)}
    by_regime_counts: dict[str, int] = {spec["ei_regime"]: 0 for spec in RING_SPECS}
    z0_z5_ids: list[int] = []
    z6_z7_ids: list[int] = []

    for eid in sorted(raw_by_id.keys()):
        p1 = raw_by_id[eid]
        aid = p1["antagonist_id"]
        p2 = raw_by_id[aid]

        a1 = p1["A_ring"]
        a2 = p2["A_ring"]
        b1 = p1["beta_EI"]
        b2 = p2["beta_EI"]

        x1 = norm_zero(a1 * p1["X_crown"])
        y1 = norm_zero(a1 * p1["Y_crown"])
        x2 = norm_zero(a2 * p2["X_crown"])
        y2 = norm_zero(a2 * p2["Y_crown"])

        r_l1 = norm_zero(abs(x1) + abs(y1))
        r_l2 = norm_zero(math.hypot(x1, y1))

        mirror_x = norm_zero(a1 * p2["X_crown"])
        mirror_y = norm_zero(a1 * p2["Y_crown"])

        delta_beta_ei = norm_zero(b2 - b1, 2)
        delta_a_ring = norm_zero(a2 - a1, 2)
        dist_to_origin = norm_zero(STEP1.dist_origin_to_segment((x1, y1), (x2, y2)))
        abs_det = norm_zero(abs(x1 * y2 - y1 * x2))

        if p1["type_geom"] == "Laterale":
            assert dist_to_origin > 0.0, f"Corde latérale passant par (0,0) pour id={eid}"
            assert abs_det > 0.0, f"abs_det nul sur latérale pour id={eid}"
        else:
            assert dist_to_origin == 0.0, f"Centre/Axiale/Diagonale ne passe pas par (0,0) pour id={eid}"
            assert abs_det == 0.0, f"abs_det non nul sur Centre/Axiale/Diagonale pour id={eid}"

        is_legacy = p1["option1a_note"] == "legacy_v1_Y_coupling"
        entry_obj = {
            "id": eid,
            "Z": p1["Z"],
            "layer_scope": p1["layer_scope"],
            "label_fr": p1["label_fr"],
            "type_geom": p1["type_geom"],
            "X_crown": p1["X_crown"],
            "Y_crown": p1["Y_crown"],
            "antagonist_id": aid,
            "antagonist_label": p1["antagonist_label"],
            "A_ring": a1,
            "beta_EI": b1,
            "ei_regime": p1["ei_regime"],
            "x": x1,
            "y": y1,
            "r_l1": r_l1,
            "r_l2": r_l2,
            "iso_A_mirror": {
                "x": mirror_x,
                "y": mirror_y,
            },
            "delta_beta_EI": delta_beta_ei,
            "delta_A_ring": delta_a_ring,
            "dist_to_origin": dist_to_origin,
            "abs_det": abs_det,
            "option1a_note": p1["option1a_note"],
            "legacy_v1_Y_coupling": is_legacy,
        }
        entries_out.append(entry_obj)

        by_z_counts[str(p1["Z"])] += 1
        by_regime_counts[p1["ei_regime"]] += 1
        if p1["layer_scope"] == "Z0_Z5":
            z0_z5_ids.append(eid)
        else:
            z6_z7_ids.append(eid)

        if p1["type_geom"] != "Centre":
            pair_key = (min(eid, aid), max(eid, aid))
            if pair_key not in pairs_map:
                e1, e2 = (p1, p2) if eid < aid else (p2, p1)
                ex1, ey1 = (x1, y1) if eid < aid else (x2, y2)
                ex2, ey2 = (x2, y2) if eid < aid else (x1, y1)
                pairs_map[pair_key] = {
                    "pair_id": f"P{pair_key[0]:03d}_{pair_key[1]:03d}",
                    "Z": e1["Z"],
                    "layer_scope": e1["layer_scope"],
                    "type_geom": e1["type_geom"],
                    "id_1": e1["id"],
                    "label_1": e1["label_fr"],
                    "A_ring_1": e1["A_ring"],
                    "beta_EI_1": e1["beta_EI"],
                    "ei_regime_1": e1["ei_regime"],
                    "x_1": ex1,
                    "y_1": ey1,
                    "id_2": e2["id"],
                    "label_2": e2["label_fr"],
                    "A_ring_2": e2["A_ring"],
                    "beta_EI_2": e2["beta_EI"],
                    "ei_regime_2": e2["ei_regime"],
                    "x_2": ex2,
                    "y_2": ey2,
                    "delta_beta_EI_1_to_2": norm_zero(e2["beta_EI"] - e1["beta_EI"], 2),
                    "dist_to_origin": dist_to_origin,
                    "abs_det": abs_det,
                    "legacy_v1_Y_coupling": is_legacy,
                }

    pairs_out = sorted(pairs_map.values(), key=lambda p: (p["Z"], p["id_1"]))
    assert len(entries_out) == 176
    assert len(pairs_out) == 84
    assert len(z0_z5_ids) == 86
    assert len(z6_z7_ids) == 90

    return {
        "schema_version": "1.0.0",
        "dataset": "CARTOGRAFFECT Lexicon176 Radial Surface (5-Ring Symmetric E/I)",
        "license": "CC-BY-4.0",
        "corpus_origin": "100% Lexicon176 original (Cartograffect/Lexicon176.lean) — zéro corpus tiers",
        "meta": {
            "source_lean_path": lean_path.relative_to(REPO_ROOT).as_posix(),
            "source_lean_sha256": sha256_file(lean_path),
            "source_csv_path": csv_path.relative_to(REPO_ROOT).as_posix(),
            "source_csv_sha256": sha256_file(csv_path),
            "counts": {
                "total": 176,
                "Z0_Z5": len(z0_z5_ids),
                "Z6_Z7": len(z6_z7_ids),
                "centres": summary["geom_counts"]["Centre"],
                "pairs_total": len(pairs_out),
                "pairs_by_type": summary["pair_counts_by_type"],
                "geom_counts": summary["geom_counts"],
                "by_Z": by_z_counts,
                "by_ei_regime": by_regime_counts,
                "legacy_v1_Y_coupling_entries": summary["legacy_marked_rows"],
                "legacy_v1_Y_coupling_pairs": summary["legacy_marked_rows"] // 2,
            },
            "geometry_invariants": {
                "radial_formula": "(x, y) = (A_ring * X_crown, A_ring * Y_crown)",
                "beta_EI_formula": "beta_EI = (A_ring - 0.60) / 0.40",
                "iso_A_mirror_formula": "A(P1)_isoA = (A_ring_1 * X_antag, A_ring_1 * Y_antag)",
                "lateral_chords_verified": 60,
                "lateral_min_dist_to_origin": norm_zero(float(summary["min_lat_dist"])),
                "lateral_min_abs_det": norm_zero(float(summary["min_lat_det"])),
            },
        },
        "radial_gradient_legend": {
            "title_fr": "Système inhibiteur (trophotrope) ⟶ Équilibre E/I ⟶ Système excitateur (ergotrope)",
            "formula": "beta_EI = (A_ring - 0.60) / 0.40",
            "allowed_A_rings_Z3_Z7": [0.2, 0.4, 0.6, 0.8, 1.0],
            "equilibrium_ring": 0.6,
            "centre_ring": 0.0,
            "z2_locked_ring": 1.0,
            "rings": list(RING_SPECS),
            "legacy_v1_Y_coupling_note_fr": (
                "Marqueur legacy_v1_Y_coupling : signale les 23 paires Q2 <-> Q4 (46 entrées) "
                "où Lexicon176 v1.0.1 place un état aversif faible-contrôle en Y > 0 ou un état "
                "apaisé en Y < 0, conservées verbatim sans modification des coordonnées Lean."
            ),
        },
        "scopes": {
            "Z0_Z5": {
                "label_fr": "Cœur & Couronnes primaires (Z = 0..5)",
                "z_min": 0,
                "z_max": 5,
                "count": len(z0_z5_ids),
                "entry_ids": z0_z5_ids,
            },
            "Z6_Z7": {
                "label_fr": "Extension différentielle haute (Z = 6..7)",
                "z_min": 6,
                "z_max": 7,
                "count": len(z6_z7_ids),
                "entry_ids": z6_z7_ids,
            },
        },
        "entries": entries_out,
        "pairs": pairs_out,
    }


def serialize_payload(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Construit data/processed/lexicon176_radial_web.json à partir de Lexicon176."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Vérifie sans réécrire que le JSON sur disque correspond exactement à la sortie déterministe.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_JSON_PATH,
        help="Chemin de sortie JSON (par défaut : data/processed/lexicon176_radial_web.json).",
    )
    args = parser.parse_args(argv)

    payload = build_payload()
    serialized = serialize_payload(payload)
    out_path = args.output.resolve()

    if args.check:
        if not out_path.is_file():
            print(f"[FAIL] Fichier manquant : {out_path}", file=sys.stderr)
            return 1
        existing = out_path.read_text(encoding="utf-8")
        if existing != serialized:
            print(f"[FAIL] Divergence détectée par rapport à {out_path}", file=sys.stderr)
            return 1
        digest = sha256_file(out_path)
        print(f"[PASS] JSON conforme et déterministe (SHA-256={digest}).")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(serialized, encoding="utf-8", newline="\n")
    digest = sha256_file(out_path)
    try:
        rel_out = out_path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        rel_out = out_path.name
    print(
        f"[OK] Export JSON écrit dans {rel_out} "
        f"(176 entrées : Z0_Z5={payload['meta']['counts']['Z0_Z5']}, "
        f"Z6_Z7={payload['meta']['counts']['Z6_Z7']}, "
        f"84 paires, SHA-256={digest})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
