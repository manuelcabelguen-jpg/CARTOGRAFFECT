#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Audit comparatif déterministe : correspondance controlatérale parallèle
(`Td`, `Ti`, `Par_X`) vs controlatéral central `(-x, -y)` sur la Base 86
Clinique (`Z ∈ {0..5}`, 582 termes).

N'altère aucune donnée source, preuve Lean 4 ou affectation Base 86.
Politique FAIR4RS : en l'absence de `exports/cartograffect_bassins_86.json`,
affiche `[SKIP]` propre (code 0, ou 1 si `--require-inputs`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[0]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_base86_clinique import (  # noqa: E402
    _configure_stdio,
    _rel_posix,
    _write_text_atomic,
)

DEFAULT_BASSINS_JSON = REPO_ROOT / "exports" / "cartograffect_bassins_86.json"
DEFAULT_REPORTS_DIR = REPO_ROOT / "reports"

AXIAL_PAR_X_TERMS = frozenset({"discrédit", "crédit"})


def _edge_of(x: int, y: int) -> str:
    if x == 0 and y == 0:
        return "CENTRE"
    if x == 0:
        return "Y+" if y > 0 else "Y-"
    if y == 0:
        return "X+" if x > 0 else "X-"
    if x < 0 and y > 0:
        return "NW"
    if x > 0 and y < 0:
        return "SE"
    if x > 0 and y > 0:
        return "NE"
    return "SW"


def classify_isomorphic_sat_mode(
    x_a: int,
    y_a: int,
    term_a_norm: str,
    term_b_norm: str,
) -> tuple[str, str]:
    """Retourne `(mode, justification)` pour une paire satellite isomorphe de même Z."""
    if x_a * y_a < 0:
        return (
            "CONTROLATERAL_PARALLELE_Td",
            "Bord NW <-> SE : réflexion controlatérale (y, x) parallèle à Émerveillement <-> Consternation et Détente <-> Exaspération.",
        )
    if x_a * y_a > 0:
        return (
            "CONTROLATERAL_PARALLELE_Ti",
            "Bord NE <-> SW : réflexion controlatérale (-y, -x) parallèle à Attrait <-> Retrait et Euphorie <-> Effroi.",
        )
    if y_a == 0 and (term_a_norm in AXIAL_PAR_X_TERMS or term_b_norm in AXIAL_PAR_X_TERMS):
        return (
            "PARALLELE_AXIAL_X",
            "Sommet axial X- <-> X+ avec maintien du contrôle pragmatique élevé (Y > 0) : corde horizontale (-x, +y).",
        )
    if y_a == 0:
        return (
            "CONTROLATERAL_CENTRAL",
            "Sommet axial X- <-> X+ avec inversion de dominance NRC-VAD (D négative en SW vs positive en NE) : (-x, -y).",
        )
    return (
        "CONTROLATERAL_CENTRAL",
        "Sommet axial Y+ <-> Y- : une réflexion horizontale (x, -y) violerait la valence NRC négative sur Impuissance (X > 0) ; inversion (-x, -y).",
    )


def _eval_lateral_transforms(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_coord = {(int(n["coord"]["x"]), int(n["coord"]["y"]), int(n["coord"]["z"])): n for n in nodes}
    lateral_nodes = [n for n in nodes if n["type_geom"] == "Laterale"]

    rules = (
        (
            "CONTROLATERAL_PARALLELE_Td_Ti",
            "Règle Lean 4 actuelle : Td (y, x) sur NW<->SE et Ti (-y, -x) sur NE<->SW",
            lambda x, y: (y, x) if x * y < 0 else (-y, -x),
        ),
        (
            "CONTROLATERAL_CENTRAL",
            "Inversion centrale (-x, -y)",
            lambda x, y: (-x, -y),
        ),
        (
            "PARALLELE_AXIAL_X",
            "Symétrie parallèle axe X (-x, +y)",
            lambda x, y: (-x, y),
        ),
        (
            "PARALLELE_AXIAL_Y",
            "Symétrie parallèle axe Y (+x, -y)",
            lambda x, y: (x, -y),
        ),
    )

    summary: list[dict[str, Any]] = []
    for code, label, fn in rules:
        seen: set[int] = set()
        lex_hits = 0
        v_eval = 0
        v_opp = 0
        dv_sum = 0.0
        sv_sum = 0.0
        for na in lateral_nodes:
            aid = int(na["ancre_86_id"])
            if aid in seen:
                continue
            xa, ya, z = int(na["coord"]["x"]), int(na["coord"]["y"]), int(na["coord"]["z"])
            xb, yb = fn(xa, ya)
            nb = by_coord[(xb, yb, z)]
            bid = int(nb["ancre_86_id"])
            seen.add(aid)
            seen.add(bid)

            ma = na["bassin_clinique"][0]
            mb = nb["bassin_clinique"][0]
            if ma.get("antonyme_lexical_fr") == mb["terme_fr_norm"]:
                lex_hits += 1
            va = ma["nrc_vad"].get("v")
            vb = mb["nrc_vad"].get("v")
            if va is not None and vb is not None:
                v_eval += 1
                if float(va) * float(vb) < 0:
                    v_opp += 1
                dv_sum += abs(float(va) - float(vb))
                sv_sum += abs(float(va) + float(vb))
        summary.append({
            "operateur": code,
            "description": label,
            "paires_laterales": 24,
            "correspondances_lexicales_exactes": lex_hits,
            "valences_nrc_evaluables": v_eval,
            "valences_nrc_opposees": v_opp,
            "mean_abs_va_minus_vb": round(dv_sum / v_eval, 4) if v_eval else None,
            "mean_abs_va_plus_vb": round(sv_sum / v_eval, 4) if v_eval else None,
        })
    return summary


def _audit_isomorphic_satellites(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {int(n["ancre_86_id"]): n for n in nodes}
    term_to_anchor: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for n in nodes:
        for m in n["bassin_clinique"]:
            term_to_anchor[str(m["terme_fr_norm"])] = (n, m)

    seen: set[tuple[str, str]] = set()
    rows: list[dict[str, Any]] = []
    for n in nodes:
        if n["type_geom"] == "Centre":
            continue
        aid = int(n["ancre_86_id"])
        bid = int(n["antagoniste_regulateur"]["id"])
        nb = by_id[bid]
        for m in n["bassin_clinique"]:
            if m["statut_bassin"] == "ANCRE_86":
                continue
            lex = m.get("antonyme_lexical_fr")
            if not lex or str(lex) not in term_to_anchor:
                continue
            tgt_n, tgt_m = term_to_anchor[str(lex)]
            if (
                int(tgt_n["ancre_86_id"]) == bid
                and tgt_m["statut_bassin"] != "ANCRE_86"
                and tgt_m.get("antonyme_lexical_fr") == m["terme_fr_norm"]
            ):
                key = tuple(sorted((str(m["terme_fr_norm"]), str(lex))))
                if key in seen:
                    continue
                seen.add(key)
                xa, ya, z = int(n["coord"]["x"]), int(n["coord"]["y"]), int(n["coord"]["z"])
                xb, yb = int(nb["coord"]["x"]), int(nb["coord"]["y"])
                mode, justif = classify_isomorphic_sat_mode(
                    xa, ya, str(m["terme_fr_norm"]), str(tgt_m["terme_fr_norm"])
                )
                rows.append({
                    "z": z,
                    "terme_a": str(m["terme_fr"]),
                    "terme_a_norm": str(m["terme_fr_norm"]),
                    "ancre_a": f"#{aid} {n['label_fr']}",
                    "coord_a": [xa, ya, z],
                    "bord_a": _edge_of(xa, ya),
                    "vad_a": m["nrc_vad"],
                    "terme_b": str(tgt_m["terme_fr"]),
                    "terme_b_norm": str(tgt_m["terme_fr_norm"]),
                    "ancre_b": f"#{bid} {nb['label_fr']}",
                    "coord_b": [xb, yb, z],
                    "bord_b": _edge_of(xb, yb),
                    "vad_b": tgt_m["nrc_vad"],
                    "type_symetrie_base86": str(n["antagoniste_regulateur"]["type_symetrie"]),
                    "mode_geometrique_viewer": mode,
                    "justification": justif,
                })
    rows.sort(key=lambda r: (r["z"], r["mode_geometrique_viewer"], r["terme_a_norm"]))
    return rows


def _audit_same_z_divergent(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_coord = {(int(n["coord"]["x"]), int(n["coord"]["y"]), int(n["coord"]["z"])): n for n in nodes}
    term_to_anchor: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for n in nodes:
        for m in n["bassin_clinique"]:
            term_to_anchor[str(m["terme_fr_norm"])] = (n, m)

    seen: set[tuple[str, str]] = set()
    rows: list[dict[str, Any]] = []
    for n in nodes:
        for m in n["bassin_clinique"]:
            if m["statut_bassin"] == "ANCRE_86":
                continue
            lex = m.get("antonyme_lexical_fr")
            if not lex or str(lex) not in term_to_anchor:
                continue
            nb, mb = term_to_anchor[str(lex)]
            if mb.get("antonyme_lexical_fr") != m["terme_fr_norm"]:
                continue
            if m["alignement_geo_lexical"] != "DIVERGENCE_SEMANTIQUE_DOCUMENTEE":
                continue
            za = int(n["coord"]["z"])
            zb = int(nb["coord"]["z"])
            if za != zb:
                continue
            key = tuple(sorted((str(m["terme_fr_norm"]), str(lex))))
            if key in seen:
                continue
            seen.add(key)

            xa, ya = int(n["coord"]["x"]), int(n["coord"]["y"])
            xb, yb = int(nb["coord"]["x"]), int(nb["coord"]["y"])
            candidates = {
                "Td (y,x)": (ya, xa),
                "Ti (-y,-x)": (-ya, -xa),
                "Central (-x,-y)": (-xa, -ya),
                "Par_X (-x,y)": (-xa, ya),
                "Par_Y (x,-y)": (xa, -ya),
            }
            dists: dict[str, dict[str, Any]] = {}
            for op_name, (tx, ty) in candidates.items():
                d_l1 = abs(tx - xb) + abs(ty - yb)
                tgt = by_coord.get((tx, ty, za))
                dists[op_name] = {
                    "distance_l1": d_l1,
                    "ancre_cible_op": str(tgt["label_fr"]) if tgt else None,
                    "coord_cible_op": [tx, ty, za],
                }
            best_d = min(v["distance_l1"] for v in dists.values())
            best_ops = [k for k, v in dists.items() if v["distance_l1"] == best_d]

            if best_d == 0 and "Par_X (-x,y)" in best_ops:
                arbitrage = "EXACT_PAR_X_REFLEXION_HORIZONTALE"
            elif best_d == 2 and any(op in best_ops for op in ("Td (y,x)", "Ti (-y,-x)")):
                arbitrage = "CANDIDAT_PROCHE_Td_Ti_PARALLELE (dL1=2)"
            elif best_d == 2 and "Central (-x,-y)" in best_ops:
                arbitrage = "CANDIDAT_PROCHE_CONTROLATERAL_CENTRAL (dL1=2)"
            else:
                arbitrage = "DIVERGENCE_SEMANTIQUE_A_CONSERVER"

            rows.append({
                "z": za,
                "terme_a": str(m["terme_fr"]),
                "ancre_a": f"#{n['ancre_86_id']} {n['label_fr']}",
                "coord_a": [xa, ya, za],
                "bord_a": _edge_of(xa, ya),
                "vad_a": m["nrc_vad"],
                "terme_b": str(mb["terme_fr"]),
                "ancre_b": f"#{nb['ancre_86_id']} {nb['label_fr']}",
                "coord_b": [xb, yb, zb],
                "bord_b": _edge_of(xb, yb),
                "vad_b": mb["nrc_vad"],
                "distance_l1_min": best_d,
                "meilleurs_operateurs": best_ops,
                "details_operateurs": dists,
                "proposition_arbitrage": arbitrage,
            })
    rows.sort(key=lambda r: (r["distance_l1_min"], r["z"], r["terme_a"].lower()))
    return rows


def _edge_density_metrics(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    filters = (
        ("NW", lambda x, y: x < 0 and y > 0),
        ("SE", lambda x, y: x > 0 and y < 0),
        ("NE", lambda x, y: x > 0 and y > 0),
        ("SW", lambda x, y: x < 0 and y < 0),
    )
    out: list[dict[str, Any]] = []
    for z in (3, 4, 5):
        R = 2 * z - 2
        edge_len_l2 = round(R * math.sqrt(2.0), 4)
        for edge_name, pred in filters:
            ancs = [
                n for n in nodes
                if int(n["coord"]["z"]) == z and pred(int(n["coord"]["x"]), int(n["coord"]["y"]))
            ]
            tot_pts = sum(len(n["bassin_clinique"]) for n in ancs)
            sats = tot_pts - len(ancs)
            out.append({
                "z": z,
                "rayon_l1": R,
                "bord": edge_name,
                "nb_ancres_bord": len(ancs),
                "nb_satellites_bord": sats,
                "total_points_bord": tot_pts,
                "longueur_euclidienne": edge_len_l2,
            })
    return out


def _build_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Audit comparatif — Correspondance controlatérale parallèle vs controlatéral central",
        "",
        "Document généré de façon déterministe à partir de `exports/cartograffect_bassins_86.json` "
        "(aucune donnée Base 86 modifiée).",
        "",
        "## 1. Benchmark des 24 paires d'ancres latérales (48 ancres)",
        "",
        "| Opérateur | Paires | Corresp. lexicales exactes | Valences NRC opposées | |V_A − V_B| moy | |V_A + V_B| moy |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in report["ancres_laterales_benchmark"]:
        lines.append(
            f"| `{row['operateur']}` | {row['paires_laterales']} | "
            f"**{row['correspondances_lexicales_exactes']} / 24** | "
            f"{row['valences_nrc_opposees']} / {row['valences_nrc_evaluables']} | "
            f"{row['mean_abs_va_minus_vb']:.3f} | {row['mean_abs_va_plus_vb']:.3f} |"
        )

    iso_sum = report["paires_satellites_isomorphes_resume"]
    lines.extend([
        "",
        "## 2. Arbitrage des 42 paires satellites isomorphes (placement continu sur |X| + |Y| = 2Z − 2)",
        "",
        f"- **Total paires satellites isomorphes** : **{iso_sum['total']}** "
        f"({iso_sum['total_paralleles']} parallèles + {iso_sum['par_mode'].get('CONTROLATERAL_CENTRAL', 0)} controlatéral central)",
        "",
        "| Mode géométrique | Effectif | Règle géométrique exacte |",
        "|---|---:|---|",
        f"| `CONTROLATERAL_PARALLELE_Td` | {iso_sum['par_mode'].get('CONTROLATERAL_PARALLELE_Td', 0)} | `(py, px, pz)` sur NW <-> SE (parallèle à Émerveillement <-> Consternation et Détente <-> Exaspération) |",
        f"| `CONTROLATERAL_PARALLELE_Ti` | {iso_sum['par_mode'].get('CONTROLATERAL_PARALLELE_Ti', 0)} | `(-py, -px, pz)` sur NE <-> SW (parallèle à Attrait <-> Retrait et Euphorie <-> Effroi) |",
        f"| `PARALLELE_AXIAL_X` | {iso_sum['par_mode'].get('PARALLELE_AXIAL_X', 0)} | `(-px, +py, pz)` horizontal (`discrédit <-> crédit`) |",
        f"| `CONTROLATERAL_CENTRAL` | {iso_sum['par_mode'].get('CONTROLATERAL_CENTRAL', 0)} | `(-px, -py, pz)` sur axes X/Y (justifié par inversion V/D NRC-VAD) |",
        "",
        "### Détail des 7 paires axiales (1 parallèle axe X vs 6 controlatéral central)",
        "",
        "| Z | Paire | Bassins | NRC-VAD A (V, D) | NRC-VAD B (V, D) | Mode retenu | Justification |",
        "|---:|---|---|---|---|---|---|",
    ])
    for item in report["paires_satellites_isomorphes"]:
        if item["mode_geometrique_viewer"] in {"PARALLELE_AXIAL_X", "CONTROLATERAL_CENTRAL"}:
            va = item["vad_a"]
            vb = item["vad_b"]
            lines.append(
                f"| Z{item['z']} | {item['terme_a']} <-> {item['terme_b']} | {item['ancre_a']} / {item['ancre_b']} | "
                f"V={va['v']}, D={va['d']} | V={vb['v']}, D={vb['d']} | `{item['mode_geometrique_viewer']}` | {item['justification']} |"
            )

    div_sum = report["paires_divergentes_meme_z_resume"]
    lines.extend([
        "",
        "## 3. Audit des 23 paires lexicales divergentes de même strate Z",
        "",
        f"Répartition des propositions d'arbitrage : `{div_sum['par_arbitrage']}`.",
        "",
        "| Z | dL1 min | Terme A | Terme B | Meilleur(s) opérateur(s) | Proposition |",
        "|---:|---:|---|---|---|---|",
    ])
    for r in report["paires_divergentes_meme_z"]:
        lines.append(
            f"| Z{r['z']} | {r['distance_l1_min']} | {r['terme_a']} ({r['ancre_a']}, {r['bord_a']}) | "
            f"{r['terme_b']} ({r['ancre_b']}, {r['bord_b']}) | {', '.join(r['meilleurs_operateurs'])} | `{r['proposition_arbitrage']}` |"
        )

    lines.extend([
        "",
        "## 4. Densité continue par bord sur |X| + |Y| = 2Z − 2 (Z3..Z5)",
        "",
        "| Strate | Bord | Ancres bord | Satellites bord | Total points bord | Longueur euclidienne bord |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for d in report["densite_bords"]:
        lines.append(
            f"| Z{d['z']} (R={d['rayon_l1']}) | {d['bord']} | {d['nb_ancres_bord']} | "
            f"{d['nb_satellites_bord']} | {d['total_points_bord']} | {d['longueur_euclidienne']:.2f} |"
        )
    lines.append("")
    return "\n".join(lines)


def build_parallel_vs_central_audit(
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    if not bassins_json.is_file():
        msg = f"[SKIP] Fichier requis absent : {_rel_posix(bassins_json)}"
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    bassins = json.loads(bassins_json.read_text(encoding="utf-8"))
    nodes = [bassins[str(i)] for i in range(1, 87)]

    lat_bench = _eval_lateral_transforms(nodes)
    iso_sats = _audit_isomorphic_satellites(nodes)
    div_same_z = _audit_same_z_divergent(nodes)
    edge_density = _edge_density_metrics(nodes)

    mode_counts = dict(sorted(Counter(r["mode_geometrique_viewer"] for r in iso_sats).items()))
    arb_counts = dict(sorted(Counter(r["proposition_arbitrage"] for r in div_same_z).items()))

    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "source_bassins_json": _rel_posix(bassins_json),
        "ancres_laterales_benchmark": lat_bench,
        "paires_satellites_isomorphes_resume": {
            "total": len(iso_sats),
            "total_paralleles": sum(
                v for k, v in mode_counts.items() if k != "CONTROLATERAL_CENTRAL"
            ),
            "par_mode": mode_counts,
        },
        "paires_satellites_isomorphes": iso_sats,
        "paires_divergentes_meme_z_resume": {
            "total": len(div_same_z),
            "par_arbitrage": arb_counts,
        },
        "paires_divergentes_meme_z": div_same_z,
        "densite_bords": edge_density,
    }

    out_json = reports_dir / "audit_symetrie_parallele_vs_central.json"
    out_md = reports_dir / "audit_symetrie_parallele_vs_central.md"
    json_txt = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    md_txt = _build_markdown(report) + "\n"
    _write_text_atomic(out_json, json_txt)
    _write_text_atomic(out_md, md_txt)
    return {
        "json_path": _rel_posix(out_json),
        "json_sha256": hashlib.sha256(out_json.read_bytes()).hexdigest(),
        "md_path": _rel_posix(out_md),
        "md_sha256": hashlib.sha256(out_md.read_bytes()).hexdigest(),
        "report": report,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit comparatif : correspondance controlatérale parallèle vs controlatéral central."
    )
    parser.add_argument("--bassins-json", type=Path, default=DEFAULT_BASSINS_JSON)
    parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    parser.add_argument("--require-inputs", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        res = build_parallel_vs_central_audit(
            bassins_json=args.bassins_json,
            reports_dir=args.reports_dir,
            require_inputs=args.require_inputs,
        )
    except FileNotFoundError as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 1
    if res is None:
        return 0
    rep = res["report"]
    print(
        f"WROTE {res['json_path']} & {res['md_path']} "
        f"[iso_sat={rep['paires_satellites_isomorphes_resume']['par_mode']}, "
        f"div_same_z={rep['paires_divergentes_meme_z_resume']['total']}]"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
