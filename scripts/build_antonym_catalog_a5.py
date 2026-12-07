#!/usr/bin/env python3
"""Constructeur FAIR4RS du catalogue A5 des antonymes manquants et projections miroirs (Base 86)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_symetrie_parallele_vs_central import classify_isomorphic_sat_mode
from build_base86_clinique import (
    _configure_stdio,
    _rel_posix,
    _write_csv_atomic,
    _write_text_atomic,
)

DEFAULT_BASSINS_JSON = REPO_ROOT / "exports" / "cartograffect_bassins_86.json"
DEFAULT_PROPOSITIONS_JSON = REPO_ROOT / "config" / "catalogue_antonymes_a5_propositions.json"
DEFAULT_JSON_OUT = REPO_ROOT / "reports" / "catalogue_antonymes_a5_a_valider.json"
DEFAULT_CSV_OUT = REPO_ROOT / "reports" / "catalogue_antonymes_a5_a_valider.csv"
DEFAULT_MD_OUT = REPO_ROOT / "reports" / "catalogue_antonymes_a5_a_valider.md"

AXIAL_PAR_X_TERMS = {"discrédit", "crédit"}
BASE_SCALE_ALL = min(760 - 140, 630 - 110) / (2.0 * 9.1)

CSV_FIELDS = [
    "id_global",
    "terme_fr",
    "terme_fr_norm",
    "z",
    "ancre_86_id",
    "ancre_86_label",
    "antagoniste_86_id",
    "antagoniste_86_label",
    "statut_pairage",
    "statut_source_a5",
    "niveau_source",
    "antonyme_existant_582",
    "antonyme_perdu_rupture",
    "antonyme_propose_fr",
    "antonyme_propose_norm",
    "source_id_2141",
    "source_registre_2141",
    "mode_miroir",
    "px",
    "py",
    "u_param",
    "edge_source",
    "encadrement_source",
    "mx",
    "my",
    "edge_miroir",
    "encadrement_miroir",
    "justification_clinique",
]


def _clean_zero(v: float) -> float:
    return 0.0 if abs(v) < 1e-12 else float(v)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _anchor_rad_all(node: dict[str, Any]) -> float:
    return 4.4 + math.sqrt(len(node["bassin_clinique"])) * 0.50


def _pava_nonuniform(
    targets: list[float], gaps: list[float], lo: float, hi: float
) -> list[float]:
    n = len(targets)
    if n == 0:
        return []
    off = [0.0] * n
    for i in range(1, n):
        off[i] = off[i - 1] + gaps[i - 1]
    max_lo = max(lo, hi - off[n - 1])
    blocks: list[list[float]] = []
    for i in range(n):
        blocks.append([targets[i] - off[i], 1.0])
        while len(blocks) >= 2:
            b1 = blocks[-2]
            b2 = blocks[-1]
            if b1[0] / b1[1] <= b2[0] / b2[1]:
                break
            blocks.pop()
            b1[0] += b2[0]
            b1[1] += b2[1]
    out: list[float] = []
    idx = 0
    for blk in blocks:
        val = _clamp(blk[0] / blk[1], lo, max_lo)
        cnt = int(blk[1])
        for _ in range(cnt):
            out.append(val + off[idx])
            idx += 1
    return out


def _build_usable_intervals(
    R: int,
    anchor_us: list[float],
    corner_lo: float,
    corner_hi: float,
    anc_excls: list[float],
) -> tuple[list[dict[str, float]], float, list[float]]:
    intervals: list[tuple[float, float]] = []
    cur = -R + corner_lo
    for i, u in enumerate(anchor_us):
        right = u - anc_excls[i]
        if right > cur:
            intervals.append((cur, right))
        cur = u + anc_excls[i]
    end_u = R - corner_hi
    if end_u > cur:
        intervals.append((cur, end_u))
    cum = 0.0
    segs: list[dict[str, float]] = []
    for a, b in intervals:
        segs.append({"w0": cum, "w1": cum + (b - a), "a": a, "b": b})
        cum += b - a
    anchor_ws: list[float] = []
    for u in anchor_us:
        w = 0.0
        for s in segs:
            if s["b"] <= u:
                w = s["w1"]
        anchor_ws.append(w)
    return segs, cum, anchor_ws


def _w_to_u(segs: list[dict[str, float]], w: float) -> float:
    for s in segs:
        if w <= s["w1"] + 1e-12:
            return s["a"] + _clamp(w - s["w0"], 0.0, s["b"] - s["a"])
    return segs[-1]["b"] if segs else 0.0


def _edge_point_nwse(edge_name: str, R: int, u: float) -> tuple[float, float]:
    if edge_name == "NW":
        return _clean_zero((u - R) / 2.0), _clean_zero((u + R) / 2.0)
    return _clean_zero((u + R) / 2.0), _clean_zero((u - R) / 2.0)


def _edge_point_nesw(edge_name: str, R: int, u: float) -> tuple[float, float]:
    if edge_name == "NE":
        return _clean_zero((R - u) / 2.0), _clean_zero((R + u) / 2.0)
    return _clean_zero((-R - u) / 2.0), _clean_zero((-R + u) / 2.0)


def apply_antagonist_continuous(
    px: float, py: float, pz: int, mode: str
) -> tuple[float, float, int]:
    if mode in ("CONTROLATERAL_PARALLELE_Td", "CONTROLATERAL_DIRECT_Td"):
        return _clean_zero(py), _clean_zero(px), pz
    if mode in ("CONTROLATERAL_PARALLELE_Ti", "CONTROLATERAL_INVERSE_Ti"):
        return _clean_zero(-py), _clean_zero(-px), pz
    if mode == "PARALLELE_AXIAL_X":
        return _clean_zero(-px), _clean_zero(py), pz
    if mode == "PARALLELE_AXIAL_Y":
        return _clean_zero(px), _clean_zero(-py), pz
    return _clean_zero(-px), _clean_zero(-py), pz


def _sat_sort_key(item: tuple[dict[str, Any], int]) -> tuple[int, int]:
    m, idx_in_basin = item
    if m.get("alignement_geo_lexical") == "ALIGNEMENT_ISOMORPHE":
        prio = 0
    elif m.get("statut_bassin") == "COMPLEMENT_Z05":
        prio = 1
    else:
        prio = 2
    return (prio, idx_in_basin)


def _opposite_edge(edge: str, mode: str) -> str:
    if mode == "PARALLELE_AXIAL_X":
        return {"NW": "NE", "NE": "NW", "SW": "SE", "SE": "SW"}.get(edge, edge)
    if mode == "CONTROLATERAL_PARALLELE_Td":
        return {"NW": "SE", "SE": "NW"}.get(edge, edge)
    if mode == "CONTROLATERAL_PARALLELE_Ti":
        return {"NE": "SW", "SW": "NE"}.get(edge, edge)
    return {"NW": "SE", "SE": "NW", "NE": "SW", "SW": "NE"}.get(edge, edge)


def infer_mirror_mode(
    x_anc: int, y_anc: int, term_norm: str, opp_norm: str | None = None
) -> str:
    mode, _ = classify_isomorphic_sat_mode(x_anc, y_anc, term_norm, opp_norm or "")
    if mode == "CONTROLATERAL_DIRECT_Td":
        return "CONTROLATERAL_PARALLELE_Td"
    if mode == "CONTROLATERAL_INVERSE_Ti":
        return "CONTROLATERAL_PARALLELE_Ti"
    return mode


def framing_anchors_on_edge(
    layer_nodes: list[dict[str, Any]], edge: str, px: float, py: float
) -> str:
    if edge in ("NW", "SE"):
        if edge == "NW":
            cands = [n for n in layer_nodes if n["coord"]["x"] <= 0 and n["coord"]["y"] >= 0]
        else:
            cands = [n for n in layer_nodes if n["coord"]["x"] >= 0 and n["coord"]["y"] <= 0]
        param = lambda a: a["coord"]["x"] + a["coord"]["y"]
        u = px + py
    elif edge in ("NE", "SW"):
        if edge == "NE":
            cands = [n for n in layer_nodes if n["coord"]["x"] >= 0 and n["coord"]["y"] >= 0]
        else:
            cands = [n for n in layer_nodes if n["coord"]["x"] <= 0 and n["coord"]["y"] <= 0]
        param = lambda a: a["coord"]["y"] - a["coord"]["x"]
        u = py - px
    else:
        return "centre"

    ordered = sorted(cands, key=param)
    if len(ordered) < 2:
        return ordered[0]["label_fr"] if ordered else edge
    for i in range(len(ordered) - 1):
        u0 = param(ordered[i])
        u1 = param(ordered[i + 1])
        if u <= u1 + 1e-12 or i == len(ordered) - 2:
            if abs(u - u0) < 1e-9:
                return ordered[i]["label_fr"]
            if abs(u - u1) < 1e-9:
                return ordered[i + 1]["label_fr"]
            return f"entre {ordered[i]['label_fr']} et {ordered[i + 1]['label_fr']}"
    return f"entre {ordered[-2]['label_fr']} et {ordered[-1]['label_fr']}"


def build_continuous_edge_layout(
    bassins: dict[str, dict[str, Any]]
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    anchor_list = list(bassins.values())
    pos_by_key: dict[str, dict[str, Any]] = {}
    iso_partner_by_key: dict[str, str] = {}

    for z in (3, 4, 5):
        R = 2 * z - 2
        layer_nodes = [
            n
            for n in anchor_list
            if n["coord"]["z"] == z and n.get("type_geom") != "Centre"
        ]
        by_coord = {(n["coord"]["x"], n["coord"]["y"]): n for n in layer_nodes}

        def half_edge_excl(node: dict[str, Any]) -> float:
            return math.sqrt(2.0) * (_anchor_rad_all(node) + 2.4) / BASE_SCALE_ALL

        h_ax = 0.155
        half_cursor = {
            "NW.lo": 0,
            "NW.hi": 0,
            "SE.lo": 0,
            "SE.hi": 0,
            "NE.lo": 0,
            "NE.hi": 0,
            "SW.lo": 0,
            "SW.hi": 0,
        }
        half_excl = {
            "NW.lo": half_edge_excl(by_coord[(-R, 0)]),
            "NW.hi": half_edge_excl(by_coord[(0, R)]),
            "SE.lo": half_edge_excl(by_coord[(0, -R)]),
            "SE.hi": half_edge_excl(by_coord[(R, 0)]),
            "NE.lo": half_edge_excl(by_coord[(R, 0)]),
            "NE.hi": half_edge_excl(by_coord[(0, R)]),
            "SW.lo": half_edge_excl(by_coord[(0, -R)]),
            "SW.hi": half_edge_excl(by_coord[(-R, 0)]),
        }
        corner_max_u = {
            "NW": {"lo": half_excl["NW.lo"], "hi": half_excl["NW.hi"]},
            "SE": {"lo": half_excl["SE.lo"], "hi": half_excl["SE.hi"]},
            "NE": {"lo": half_excl["NE.lo"], "hi": half_excl["NE.hi"]},
            "SW": {"lo": half_excl["SW.lo"], "hi": half_excl["SW.hi"]},
        }

        def half_edge_point(half_key: str, slot_idx: int) -> tuple[float, float, str, float]:
            u_off = half_excl[half_key] + slot_idx * h_ax
            t = u_off / 2.0
            edge_name, end_name = half_key.split(".")
            if half_key == "NW.lo":
                px, py, u_param = -R + t, t, -R + u_off
            elif half_key == "NW.hi":
                px, py, u_param = -t, R - t, R - u_off
            elif half_key == "SE.lo":
                px, py, u_param = t, -R + t, -R + u_off
            elif half_key == "SE.hi":
                px, py, u_param = R - t, -t, R - u_off
            elif half_key == "NE.lo":
                px, py, u_param = R - t, t, -R + u_off
            elif half_key == "NE.hi":
                px, py, u_param = t, R - t, R - u_off
            elif half_key == "SW.lo":
                px, py, u_param = -t, -R + t, -R + u_off
            else:  # SW.hi
                px, py, u_param = -R + t, -t, R - u_off
            corner_max_u[edge_name][end_name] = max(
                corner_max_u[edge_name][end_name], u_off + 0.16
            )
            return _clean_zero(px), _clean_zero(py), edge_name, u_param

        def assign_axial_pair(
            node_a: dict[str, Any],
            node_b: dict[str, Any],
            halves_a: list[str],
            halves_b: list[str],
            is_x_axis: bool,
        ) -> None:
            aid = node_a["ancre_86_id"]
            bid = node_b["ancre_86_id"]
            sats_a = [(m, i + 1) for i, m in enumerate(node_a["bassin_clinique"][1:])]
            sats_b = [(m, i + 1) for i, m in enumerate(node_b["bassin_clinique"][1:])]
            sats_b_by_norm = {m["terme_fr_norm"]: (m, idx) for m, idx in sats_b}
            paired_a: set[str] = set()
            paired_b: set[str] = set()
            pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
            for m_a, _ in sats_a:
                lex = m_a.get("antonyme_lexical_fr")
                if (
                    lex
                    and lex in sats_b_by_norm
                    and sats_b_by_norm[lex][0].get("antonyme_lexical_fr") == m_a["terme_fr_norm"]
                ):
                    m_b = sats_b_by_norm[lex][0]
                    pairs.append((m_a, m_b))
                    paired_a.add(m_a["terme_fr_norm"])
                    paired_b.add(lex)

            for m_a, m_b in pairs:
                is_par_x = is_x_axis and (
                    m_a["terme_fr_norm"] in AXIAL_PAR_X_TERMS
                    or m_b["terme_fr_norm"] in AXIAL_PAR_X_TERMS
                )
                mode = "PARALLELE_AXIAL_X" if is_par_x else "CONTROLATERAL_CENTRAL"
                if is_x_axis:
                    h_a, h_b = ("NW.lo", "NE.lo") if is_par_x else ("SW.hi", "NE.lo")
                else:
                    h_a, h_b = ("NE.hi", "SW.lo")
                slot_idx = max(half_cursor[h_a], half_cursor[h_b])
                half_cursor[h_a] = slot_idx + 1
                half_cursor[h_b] = slot_idx + 1
                pa_x, pa_y, pa_edge, pa_u = half_edge_point(h_a, slot_idx)
                pb_x, pb_y, _ = apply_antagonist_continuous(pa_x, pa_y, z, mode)
                half_edge_point(h_b, slot_idx)
                key_a = f"{aid}::{m_a['terme_fr_norm']}"
                key_b = f"{bid}::{m_b['terme_fr_norm']}"
                u_param_b = (
                    pb_x + pb_y
                    if h_b.startswith("NW") or h_b.startswith("SE")
                    else pb_y - pb_x
                )
                pos_by_key[key_a] = {
                    "px": pa_x,
                    "py": pa_y,
                    "pz": z,
                    "edge": pa_edge,
                    "u_param": pa_u,
                    "mirror_mode": mode,
                }
                pos_by_key[key_b] = {
                    "px": pb_x,
                    "py": pb_y,
                    "pz": z,
                    "edge": h_b.split(".")[0],
                    "u_param": u_param_b,
                    "mirror_mode": mode,
                }
                iso_partner_by_key[key_a] = key_b
                iso_partner_by_key[key_b] = key_a

            def place_unpaired_axial(
                cur_aid: int,
                sats_list: list[tuple[dict[str, Any], int]],
                paired_set: set[str],
                halves: list[str],
            ) -> None:
                rem = sorted(
                    (it for it in sats_list if it[0]["terme_fr_norm"] not in paired_set),
                    key=_sat_sort_key,
                )
                for m, _ in rem:
                    h_key = halves[0] if half_cursor[halves[0]] <= half_cursor[halves[1]] else halves[1]
                    idx = half_cursor[h_key]
                    half_cursor[h_key] += 1
                    px, py, edge_n, u_p = half_edge_point(h_key, idx)
                    pos_by_key[f"{cur_aid}::{m['terme_fr_norm']}"] = {
                        "px": px,
                        "py": py,
                        "pz": z,
                        "edge": edge_n,
                        "u_param": u_p,
                        "mirror_mode": None,
                    }

            place_unpaired_axial(aid, sats_a, paired_a, halves_a)
            place_unpaired_axial(bid, sats_b, paired_b, halves_b)

        assign_axial_pair(by_coord[(-R, 0)], by_coord[(R, 0)], ["NW.lo", "SW.hi"], ["NE.lo", "SE.hi"], True)
        assign_axial_pair(by_coord[(0, R)], by_coord[(0, -R)], ["NW.hi", "NE.hi"], ["SW.lo", "SE.lo"], False)

        def layout_opposite_edges(
            edge_a: str,
            edge_b: str,
            ancs_a: list[dict[str, Any]],
            ancs_b: list[dict[str, Any]],
            param_fn: Any,
            point_fn: Any,
            mode: str,
        ) -> None:
            u_vals = [float(param_fn(a)) for a in ancs_a]
            m_cnt = len(ancs_a)
            anc_excls = [
                math.sqrt(2.0) * (max(_anchor_rad_all(a), _anchor_rad_all(ancs_b[k])) + 2.3) / BASE_SCALE_ALL
                for k, a in enumerate(ancs_a)
            ]
            c_lo = max(corner_max_u[edge_a]["lo"], corner_max_u[edge_b]["lo"])
            c_hi = max(corner_max_u[edge_a]["hi"], corner_max_u[edge_b]["hi"])
            segs, l_tot, anchor_ws = _build_usable_intervals(R, u_vals, c_lo, c_hi, anc_excls)

            items_a: list[dict[str, Any]] = []
            items_b: list[dict[str, Any]] = []
            pair_links: list[dict[str, Any]] = []

            for k in range(m_cnt):
                a = ancs_a[k]
                b = ancs_b[k]
                wk = anchor_ws[k]
                s_a = [(it, i + 1) for i, it in enumerate(a["bassin_clinique"][1:])]
                s_b = [(it, i + 1) for i, it in enumerate(b["bassin_clinique"][1:])]
                s_b_by_norm = {it["terme_fr_norm"]: (it, idx) for it, idx in s_b}

                paired_a: set[str] = set()
                paired_b: set[str] = set()
                pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
                for it_a, _ in s_a:
                    lex = it_a.get("antonyme_lexical_fr")
                    if (
                        lex
                        and lex in s_b_by_norm
                        and s_b_by_norm[lex][0].get("antonyme_lexical_fr") == it_a["terme_fr_norm"]
                    ):
                        m_b = s_b_by_norm[lex][0]
                        pairs.append((it_a, m_b))
                        paired_a.add(it_a["terme_fr_norm"])
                        paired_b.add(lex)

                rem_a = sorted((it for it in s_a if it[0]["terme_fr_norm"] not in paired_a), key=_sat_sort_key)
                rem_b = sorted((it for it in s_b if it[0]["terme_fr_norm"] not in paired_b), key=_sat_sort_key)

                def split_frac(rem_len: int) -> int:
                    if k == m_cnt - 1:
                        return math.ceil(rem_len * 0.78)
                    if k == 0:
                        return math.floor(rem_len * 0.22)
                    return math.floor(rem_len / 2)

                sp_a = split_frac(len(rem_a))
                sp_b = split_frac(len(rem_b))

                for it_m, _ in rem_a[:sp_a]:
                    items_a.append({"wk": wk, "term": it_m, "anc_id": a["ancre_86_id"], "mirror_mode": None})
                for it_m, _ in rem_b[:sp_b]:
                    items_b.append({"wk": wk, "term": it_m, "anc_id": b["ancre_86_id"], "mirror_mode": None})

                for m_a, m_b in pairs:
                    ia = len(items_a)
                    ib = len(items_b)
                    pair_links.append({"ia": ia, "ib": ib, "wk": wk, "anc_a": a, "anc_b": b, "m_a": m_a, "m_b": m_b})
                    items_a.append({"wk": wk, "term": m_a, "anc_id": a["ancre_86_id"], "mirror_mode": mode})
                    items_b.append({"wk": wk, "term": m_b, "anc_id": b["ancre_86_id"], "mirror_mode": mode})

                for it_m, _ in rem_a[sp_a:]:
                    items_a.append({"wk": wk, "term": it_m, "anc_id": a["ancre_86_id"], "mirror_mode": None})
                for it_m, _ in rem_b[sp_b:]:
                    items_b.append({"wk": wk, "term": it_m, "anc_id": b["ancre_86_id"], "mirror_mode": None})

            n_a = len(items_a)
            n_b = len(items_b)
            p_cnt = len(pair_links)

            if p_cnt == 0:
                h_a = min(0.28, (l_tot * 0.999) / (n_a - 1)) if n_a > 1 else 0.28
                h_b = min(0.28, (l_tot * 0.999) / (n_b - 1)) if n_b > 1 else 0.28
                w_a = _pava_nonuniform([it["wk"] for it in items_a], [h_a] * max(0, n_a - 1), 0.0, l_tot)
                w_b = _pava_nonuniform([it["wk"] for it in items_b], [h_b] * max(0, n_b - 1), 0.0, l_tot)
            else:
                lead = max(pair_links[0]["ia"], pair_links[0]["ib"])
                mid_gaps = [
                    max(pair_links[p + 1]["ia"] - pair_links[p]["ia"], pair_links[p + 1]["ib"] - pair_links[p]["ib"])
                    for p in range(p_cnt - 1)
                ]
                tail = max(n_a - 1 - pair_links[-1]["ia"], n_b - 1 - pair_links[-1]["ib"])
                g_tot = lead + sum(mid_gaps) + tail
                h = min(0.28, (l_tot * 0.999) / max(1, g_tot))
                w_p = _pava_nonuniform(
                    [pl["wk"] for pl in pair_links],
                    [g * h for g in mid_gaps],
                    lead * h,
                    l_tot - tail * h,
                )

                def fill_side(items: list[dict[str, Any]], p_indices: list[int]) -> list[float]:
                    w = [0.0] * len(items)
                    for p, pidx in enumerate(p_indices):
                        w[pidx] = w_p[p]
                    first = p_indices[0]
                    if first > 0:
                        sub = _pava_nonuniform([it["wk"] for it in items[:first]], [h] * (first - 1), 0.0, w_p[0] - h)
                        for i, val in enumerate(sub):
                            w[i] = val
                    for p in range(len(p_indices) - 1):
                        lo_i = p_indices[p] + 1
                        hi_i = p_indices[p + 1]
                        cnt = hi_i - lo_i
                        if cnt > 0:
                            sub = _pava_nonuniform(
                                [it["wk"] for it in items[lo_i:hi_i]],
                                [h] * (cnt - 1),
                                w_p[p] + h,
                                w_p[p + 1] - h,
                            )
                            for i, val in enumerate(sub):
                                w[lo_i + i] = val
                    last = p_indices[-1] + 1
                    rem_cnt = len(items) - last
                    if rem_cnt > 0:
                        sub = _pava_nonuniform(
                            [it["wk"] for it in items[last:]],
                            [h] * (rem_cnt - 1),
                            w_p[-1] + h,
                            l_tot,
                        )
                        for i, val in enumerate(sub):
                            w[last + i] = val
                    return w

                w_a = fill_side(items_a, [pl["ia"] for pl in pair_links])
                w_b = fill_side(items_b, [pl["ib"] for pl in pair_links])

            for i, it in enumerate(items_a):
                u = _w_to_u(segs, w_a[i])
                px, py = point_fn(edge_a, R, u)
                pos_by_key[f"{it['anc_id']}::{it['term']['terme_fr_norm']}"] = {
                    "px": px,
                    "py": py,
                    "pz": z,
                    "edge": edge_a,
                    "u_param": u,
                    "mirror_mode": it["mirror_mode"],
                }
            for i, it in enumerate(items_b):
                u = _w_to_u(segs, w_b[i])
                ref_x, ref_y = point_fn(edge_a, R, u)
                pb_x, pb_y, _ = apply_antagonist_continuous(ref_x, ref_y, z, mode)
                pos_by_key[f"{it['anc_id']}::{it['term']['terme_fr_norm']}"] = {
                    "px": pb_x,
                    "py": pb_y,
                    "pz": z,
                    "edge": edge_b,
                    "u_param": u,
                    "mirror_mode": it["mirror_mode"],
                }
            for pl in pair_links:
                key_a = f"{pl['anc_a']['ancre_86_id']}::{pl['m_a']['terme_fr_norm']}"
                key_b = f"{pl['anc_b']['ancre_86_id']}::{pl['m_b']['terme_fr_norm']}"
                iso_partner_by_key[key_a] = key_b
                iso_partner_by_key[key_b] = key_a

        nw_ancs = sorted(
            (n for n in layer_nodes if n["coord"]["x"] < 0 and n["coord"]["y"] > 0),
            key=lambda n: n["coord"]["x"] + n["coord"]["y"],
        )
        se_ancs = sorted(
            (n for n in layer_nodes if n["coord"]["x"] > 0 and n["coord"]["y"] < 0),
            key=lambda n: n["coord"]["x"] + n["coord"]["y"],
        )
        layout_opposite_edges(
            "NW", "SE", nw_ancs, se_ancs, lambda n: n["coord"]["x"] + n["coord"]["y"], _edge_point_nwse, "CONTROLATERAL_PARALLELE_Td"
        )

        ne_ancs = sorted(
            (n for n in layer_nodes if n["coord"]["x"] > 0 and n["coord"]["y"] > 0),
            key=lambda n: n["coord"]["y"] - n["coord"]["x"],
        )
        sw_ancs = sorted(
            (n for n in layer_nodes if n["coord"]["x"] < 0 and n["coord"]["y"] < 0),
            key=lambda n: n["coord"]["y"] - n["coord"]["x"],
        )
        layout_opposite_edges(
            "NE", "SW", ne_ancs, sw_ancs, lambda n: n["coord"]["y"] - n["coord"]["x"], _edge_point_nesw, "CONTROLATERAL_PARALLELE_Ti"
        )

    return pos_by_key, iso_partner_by_key


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_antonym_catalog_a5(
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    propositions_json: Path = DEFAULT_PROPOSITIONS_JSON,
    json_out: Path = DEFAULT_JSON_OUT,
    csv_out: Path = DEFAULT_CSV_OUT,
    md_out: Path = DEFAULT_MD_OUT,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    missing = [p for p in (bassins_json, propositions_json) if not p.exists()]
    if missing:
        if require_inputs:
            raise FileNotFoundError(f"Entrees manquantes: {[_rel_posix(m) for m in missing]}")
        print(f"[SKIP] Entrees absentes pour build_antonym_catalog_a5: {[_rel_posix(m) for m in missing]}")
        return None

    bassins = json.loads(bassins_json.read_text(encoding="utf-8"))
    prop_payload = json.loads(propositions_json.read_text(encoding="utf-8"))
    propositions: dict[str, dict[str, Any]] = prop_payload["propositions"]

    pos_by_key, iso_partner_by_key = build_continuous_edge_layout(bassins)
    layer_nodes_by_z: dict[int, list[dict[str, Any]]] = {
        z: [n for n in bassins.values() if n["coord"]["z"] == z and n.get("type_geom") != "Centre"]
        for z in (3, 4, 5)
    }
    term_by_key = {
        f"{n['ancre_86_id']}::{m['terme_fr_norm']}": (n, m)
        for n in bassins.values()
        for m in n["bassin_clinique"]
    }

    entries: list[dict[str, Any]] = []
    max_l1_err = 0.0
    max_mirror_err = 0.0
    statut_pairage_counts: Counter[str] = Counter()
    niveau_counts: Counter[str] = Counter()
    statut_source_counts: Counter[str] = Counter()
    mode_counts: Counter[str] = Counter()
    empty_anchor_projections: dict[str, list[dict[str, Any]]] = {}

    for node in sorted(bassins.values(), key=lambda x: (x["coord"]["z"], x["ancre_86_id"])):
        c = node["coord"]
        z, x_anc, y_anc = c["z"], c["x"], c["y"]
        if z not in (3, 4, 5) or (x_anc == 0 and y_anc == 0):
            continue
        opp = node.get("antagoniste_regulateur") or {}
        opp_id = opp.get("id")
        opp_lbl = opp.get("label_fr", "")
        opp_node = bassins[str(opp_id)]
        if len(opp_node["bassin_clinique"]) == 1:
            empty_anchor_projections.setdefault(opp_lbl, [])

        for m in node["bassin_clinique"][1:]:
            tn = m["terme_fr_norm"]
            key = f"{node['ancre_86_id']}::{tn}"
            pos = pos_by_key[key]
            px, py, edge_src = pos["px"], pos["py"], pos["edge"]
            l1_err = abs(abs(px) + abs(py) - (2 * z - 2))
            max_l1_err = max(max_l1_err, l1_err)

            partner_key = iso_partner_by_key.get(key)
            if partner_key:
                statut_pairage = "ISOMORPHE_RECIPROQUE"
                p_node, p_m = term_by_key[partner_key]
                prop = None
                cand_fr = p_m["terme_fr"]
                cand_norm = p_m["terme_fr_norm"]
                statut_src = "EXISTANT_ISOMORPHE_582"
                niveau = "NIVEAU_0_EXISTANT_582"
                ant_existant = p_m["terme_fr"]
                ant_perdu = None
                src_2141_id = None
                src_2141_reg = None
                justif = f"Paire isomorphe réciproque active dans Base 86 ({m['terme_fr']} ↔ {p_m['terme_fr']})."
                id_global = ""
            else:
                statut_pairage = "PROPOSITION_A5"
                if tn not in propositions:
                    raise KeyError(f"Satellite non apparie absent du catalogue A5: {tn}")
                prop = propositions[tn]
                cand_fr = prop["antonyme_propose_fr"]
                cand_norm = prop["antonyme_propose_norm"]
                statut_src = prop["statut_source_a5"]
                niveau = prop["niveau_source"]
                ant_existant = prop.get("antonyme_existant_582")
                ant_perdu = prop.get("antonyme_perdu_rupture")
                src_2141_id = prop.get("source_id_2141")
                src_2141_reg = prop.get("source_registre_2141")
                justif = prop["justification_clinique"]
                id_global = prop.get("id_global", "")

            mode = pos["mirror_mode"] or infer_mirror_mode(x_anc, y_anc, tn, cand_norm)
            mx, my, _ = apply_antagonist_continuous(px, py, z, mode)
            edge_mir = _opposite_edge(edge_src, mode)
            m_err = abs(abs(mx) + abs(my) - (2 * z - 2))
            max_mirror_err = max(max_mirror_err, m_err)

            enc_src = framing_anchors_on_edge(layer_nodes_by_z[z], edge_src, px, py)
            enc_mir = framing_anchors_on_edge(layer_nodes_by_z[z], edge_mir, mx, my)

            statut_pairage_counts[statut_pairage] += 1
            niveau_counts[niveau] += 1
            statut_source_counts[statut_src] += 1
            mode_counts[mode] += 1

            entry = {
                "id_global": id_global,
                "terme_fr": m["terme_fr"],
                "terme_fr_norm": tn,
                "z": z,
                "ancre_86_id": node["ancre_86_id"],
                "ancre_86_label": node["label_fr"],
                "antagoniste_86_id": opp_id,
                "antagoniste_86_label": opp_lbl,
                "statut_pairage": statut_pairage,
                "statut_source_a5": statut_src,
                "niveau_source": niveau,
                "antonyme_existant_582": ant_existant,
                "antonyme_perdu_rupture": ant_perdu,
                "antonyme_propose_fr": cand_fr,
                "antonyme_propose_norm": cand_norm,
                "source_id_2141": src_2141_id,
                "source_registre_2141": src_2141_reg,
                "mode_miroir": mode,
                "px": round(px, 6),
                "py": round(py, 6),
                "u_param": round(float(pos["u_param"]), 6),
                "edge_source": edge_src,
                "encadrement_source": enc_src,
                "mx": round(mx, 6),
                "my": round(my, 6),
                "edge_miroir": edge_mir,
                "encadrement_miroir": enc_mir,
                "justification_clinique": justif,
            }
            entries.append(entry)
            if len(opp_node["bassin_clinique"]) == 1:
                empty_anchor_projections[opp_lbl].append(entry)

    assert len(entries) == 448, f"Attendu 448 satellites peripheriques, obtenu {len(entries)}"
    assert max_l1_err < 1e-9, f"Erreur L1 non nulle: {max_l1_err}"
    assert max_mirror_err < 1e-9, f"Erreur L1 miroir non nulle: {max_mirror_err}"
    assert len(empty_anchor_projections) == 8, f"Attendu 8 ancres vides couvertes, obtenu {len(empty_anchor_projections)}"

    iso_norms = {k.split("::", 1)[1] for k in iso_partner_by_key}
    anchor_norms = {n["bassin_clinique"][0]["terme_fr_norm"] for n in bassins.values() if n["bassin_clinique"]}
    n1_links: dict[str, str] = {}
    for entry in entries:
        if entry["statut_pairage"] != "PROPOSITION_A5":
            continue
        assert " " not in entry["antonyme_propose_fr"], (
            f"Proposition multi-mots interdite: {entry['terme_fr']} -> {entry['antonyme_propose_fr']}"
        )
        if entry["niveau_source"] == "NIVEAU_1_INTERNE_582":
            cand = entry["antonyme_propose_norm"]
            assert cand not in iso_norms, f"Collision N1 avec iso_84: {entry['terme_fr']} -> {cand}"
            assert cand not in anchor_norms, f"Collision N1 avec ANCRE_86: {entry['terme_fr']} -> {cand}"
            n1_links[entry["terme_fr_norm"]] = cand
    for src_t, dst_t in n1_links.items():
        assert n1_links.get(dst_t) == src_t, f"Paire N1 non reciproque: {src_t} -> {dst_t}"

    summary = {
        "total_satellites_peripheriques": len(entries),
        "isomorphes_reciproques": statut_pairage_counts["ISOMORPHE_RECIPROQUE"],
        "propositions_a5": statut_pairage_counts["PROPOSITION_A5"],
        "repartition_niveaux": dict(sorted(niveau_counts.items())),
        "repartition_statuts_source": dict(sorted(statut_source_counts.items())),
        "repartition_modes_miroir": dict(sorted(mode_counts.items())),
        "ancres_vides_couvertes": sorted(empty_anchor_projections.keys()),
        "max_l1_err": round(max_l1_err, 12),
        "max_mirror_l1_err": round(max_mirror_err, 12),
    }

    report_payload = {
        "metadata": {
            "version": "A5_v1",
            "sources": {
                "bassins_json": _rel_posix(bassins_json),
                "propositions_json": _rel_posix(propositions_json),
            },
            "statut_validation": "A_VALIDER_HUMAIN",
        },
        "resume": summary,
        "entrees": entries,
    }

    _write_text_atomic(json_out, json.dumps(report_payload, ensure_ascii=False, indent=2) + "\n")

    csv_rows = [
        {k: ("" if entry[k] is None else entry[k]) for k in CSV_FIELDS}
        for entry in entries
    ]
    _write_csv_atomic(csv_out, CSV_FIELDS, csv_rows)

    md_lines = [
        "# Catalogue A5 des antonymes cliniques et projections miroirs (Base 86)",
        "",
        "> **Statut** : en attente de validation humaine (aucune extension automatique de `CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx` n'est effectuée à ce stade).",
        "",
        "## Synthèse quantitative",
        f"- **Satellites périphériques audités (Z3–Z5)** : `{summary['total_satellites_peripheriques']}`",
        f"- **Paires isomorphes réciproques actives** : `{summary['isomorphes_reciproques']}` (`42` paires)",
        f"- **Propositions A5 à valider** : `{summary['propositions_a5']}`",
        f"- **Erreur L1 max (source & miroir)** : `{summary['max_l1_err']}` / `{summary['max_mirror_l1_err']}`",
        "",
        "### Répartition par niveau de source (364 propositions + 84 existants)",
    ]
    for k, v in summary["repartition_niveaux"].items():
        md_lines.append(f"- `{k}` : **{v}**")
    md_lines.append("")
    md_lines.append("### Répartition par opérateur de symétrie miroir")
    for k, v in summary["repartition_modes_miroir"].items():
        md_lines.append(f"- `{k}` : **{v}**")
    md_lines.extend(["", "## Projection sur les 8 ancres vides actuelles (A5)", ""])
    for anc_lbl in summary["ancres_vides_couvertes"]:
        items = empty_anchor_projections[anc_lbl]
        md_lines.append(f"### Ancre `{anc_lbl}` ({len(items)} projections entrantes)")
        for it in items:
            md_lines.append(
                f"- `{it['terme_fr']}` (`{it['ancre_86_label']}`, {it['encadrement_source']}) "
                f"──[{it['mode_miroir']}]──▶ **{it['antonyme_propose_fr']}** "
                f"(`{it['encadrement_miroir']}`, `{it['niveau_source']}`)"
            )
        md_lines.append("")

    md_lines.extend([
        "## Extrait détaillé des 364 propositions A5 (tri par couche Z puis ancre)",
        "",
        "| Z | Terme source | Ancre & encadrement | Mode | Antonymie existante / rupture | Antonymie proposée (A5) | Encadrement miroir | Niveau |",
        "|---:|---|---|---|---|---|---|---|",
    ])
    for it in entries:
        if it["statut_pairage"] != "PROPOSITION_A5":
            continue
        ex = it["antonyme_perdu_rupture"] or it["antonyme_existant_582"] or "—"
        md_lines.append(
            f"| Z{it['z']} | **{it['terme_fr']}** | {it['ancre_86_label']} ({it['encadrement_source']}) | `{it['mode_miroir']}` | {ex} | **{it['antonyme_propose_fr']}** | {it['encadrement_miroir']} | `{it['niveau_source']}` |"
        )
    _write_text_atomic(md_out, "\n".join(md_lines) + "\n")

    hashes = {
        "json_sha256": _sha256_file(json_out),
        "csv_sha256": _sha256_file(csv_out),
        "md_sha256": _sha256_file(md_out),
    }
    print(
        f"[OK] A5 catalog: {len(entries)} entries ({statut_pairage_counts['PROPOSITION_A5']} propositions), "
        f"sha256(json)={hashes['json_sha256'][:12]}"
    )
    return {
        "summary": summary,
        "hashes": hashes,
        "outputs": {
            "json": _rel_posix(json_out),
            "csv": _rel_posix(csv_out),
            "md": _rel_posix(md_out),
        },
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Construit le catalogue A5 des antonymes cliniques et projections miroirs.")
    parser.add_argument("--bassins-json", type=Path, default=DEFAULT_BASSINS_JSON)
    parser.add_argument("--propositions-json", type=Path, default=DEFAULT_PROPOSITIONS_JSON)
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--csv-out", type=Path, default=DEFAULT_CSV_OUT)
    parser.add_argument("--md-out", type=Path, default=DEFAULT_MD_OUT)
    parser.add_argument("--require-inputs", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    build_antonym_catalog_a5(
        bassins_json=args.bassins_json,
        propositions_json=args.propositions_json,
        json_out=args.json_out,
        csv_out=args.csv_out,
        md_out=args.md_out,
        require_inputs=args.require_inputs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
