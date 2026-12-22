#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests bloquants — Atlas Équilibré Diédral D4 (1 250 entrées, Z ∈ {0..5}).

Vérifie :
  1. Équilibre diédral D4 exact sur les 12 orbites Z3–Z5 (193 multiplets),
     barycentre brut non pondéré (ΣX, ΣY) == (0.0, 0.0) global et par strate Z0..Z5,
     parité quadrantale Q1 == Q2 == Q3 == Q4 == 279 (et par Z),
     ratio Td / Ti == 1.000 (400 / 400 et par Z), géométrie pure L1 (`max_l1_err < 1e-12`,
     `max_mirror_err < 1e-12`), Voronoï strict, polarité hédonique exacte,
     accord exact `antagonistPoint_off_axis` (AffectiveMatrix.lean), sanctuaire `Z <= 2`.
  2. Unicité lexicale (1 250 termes distincts), 0 collision avec les 70 modulateurs Set 4,
     370 / 370 ajouts D4 dotés de normes NRC-VAD réelles, 53 / 53 antonymes centraux
     internes à l'atlas 1 250, et lignée verticale Z2 → Z5 complète sur chaque entrée.
  3. Audit psychométrique NRC-VAD : concordance >= 95 % globale (p < 1e-50),
     100.0 % sur les 185 nouvelles paires D4 (p < 1e-25) et 100.0 % sur les 40 ancres.
  4. Déterminisme SHA-256, 6 onglets XLSX, effectifs CSV (1250 / 598 / 193),
     hygiène FAIR4RS (zéro chemin Windows, zéro identifiant, zéro jeton radial obsolète,
     avertissement non diagnostique explicite) et `[SKIP]` FAIR4RS.
  5. Sonde Node.js du visualiseur HTML en mode `d4_balanced` : 0 collision de libellés,
     polygone ambre d'orbite D4, notice équilibrée, tiroirs riches sans aucun code enum brut.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

import openpyxl
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.antonyms_antagonisms_closure import (  # noqa: E402
    DEFAULT_BASE86_XLSX,
    apply_involutive_operator,
)
from python.d4_balanced_atlas import (  # noqa: E402
    DEFAULT_D4_CURATION_JSON,
    classify_taxonomic_group,
)
from python.probabilistic_affect_model import load_base86_dataset  # noqa: E402
from scripts.build_base86_viewer_html import (  # noqa: E402
    DEFAULT_BASSINS_JSON,
    DEFAULT_HTML_OUT,
    build_base86_viewer_html,
)
from scripts.build_d4_balanced_atlas import (  # noqa: E402
    DEFAULT_ATLAS_CSV,
    DEFAULT_D4_ATLAS_JSON,
    DEFAULT_ORBITES_CSV,
    DEFAULT_OUT_XLSX,
    DEFAULT_PAIRES_CSV,
    DEFAULT_REPORT_JSON,
    DEFAULT_REPORT_MD,
    build_and_export_d4_atlas,
    main as d4_main,
)

WIN_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[/\\]")
USER_LEAK_TOKEN = "dr" + "cab"
RADIAL_TOKENS = ("A_ring", "beta_EI", "ei_regime")


@pytest.fixture(scope="module")
def d4_atlas() -> dict[str, Any]:
    assert DEFAULT_D4_ATLAS_JSON.is_file(), f"Atlas D4 manquant : {DEFAULT_D4_ATLAS_JSON}"
    return json.loads(DEFAULT_D4_ATLAS_JSON.read_text(encoding="utf-8"))


def test_d4_exact_equilibrium_raw_barycenter_quadrants_and_lean4_laws(
    d4_atlas: dict[str, Any],
) -> None:
    inv = d4_atlas["invariants"]
    assert inv["total_entrees"] == 1250
    assert inv["entrees_base_880"] == 880
    assert inv["ajouts_complementaires_d4"] == 370
    assert inv["ajouts_d4_2141"] == 65
    assert inv["ajouts_d4_llm"] == 305
    assert inv["ancres"] == 86
    assert inv["satellites_z012"] == 0
    assert inv["satellites_centraux_z35"] == 48
    assert inv["satellites_peripheriques_z35"] == 1116
    assert inv["paires_satellites_peripheriques"] == 558
    assert inv["paires_d4_ajoutees"] == 185
    assert inv["orbites_d4_equilibrees"] == 12
    assert inv["multiplets_d4_totaux"] == 193
    assert inv["orphelins_peripheriques"] == 0
    assert inv["violations_voronoi"] == 0
    assert inv["inversions_polarite_hedonique"] == 0
    assert inv["ecarts_antagonist_off_axis"] == 0
    assert inv["max_l1_err"] < 1e-12
    assert inv["max_mirror_err"] < 1e-12

    entries = d4_atlas["entrees"]
    by_norm = {e["terme_fr_norm"]: e for e in entries}
    assert len(entries) == len(by_norm) == 1250

    # 1. Recalcul indépendant du barycentre brut non pondéré (ΣX, ΣY) global et par strate Z0..Z5
    sum_x_all = sum(float(e["px"]) for e in entries)
    sum_y_all = sum(float(e["py"]) for e in entries)
    assert abs(sum_x_all) < 1e-12 and abs(sum_y_all) < 1e-12
    for z in range(6):
        z_entries = [e for e in entries if int(e["z"]) == z]
        sx = sum(float(e["px"]) for e in z_entries)
        sy = sum(float(e["py"]) for e in z_entries)
        assert abs(sx) < 1e-12 and abs(sy) < 1e-12, f"Barycentre brut Z{z} non nul : {(sx, sy)}"

    # 2. Parité quadrantale stricte Q1 == Q2 == Q3 == Q4 == 279 (et par strate Z3, Z4, Z5)
    quad_all: Counter[str] = Counter()
    quad_by_z: dict[int, Counter[str]] = defaultdict(Counter)
    sym_all: Counter[str] = Counter()
    sym_by_z: dict[int, Counter[str]] = defaultdict(Counter)

    for e in entries:
        if e["is_anchor"] or e["edge"] == "CENTRE":
            continue
        px, py, z = float(e["px"]), float(e["py"]), int(e["z"])
        if px > 0 and py > 0:
            q = "Q1"
        elif px < 0 and py > 0:
            q = "Q2"
        elif px < 0 and py < 0:
            q = "Q3"
        elif px > 0 and py < 0:
            q = "Q4"
        else:
            raise AssertionError(f"Satellite périphérique sur un axe exact : {e['terme_fr']} ({px}, {py})")
        quad_all[q] += 1
        quad_by_z[z][q] += 1
        sym_all[e["type_symetrie_base86"]] += 1
        sym_by_z[z][e["type_symetrie_base86"]] += 1

    assert dict(quad_all) == {"Q1": 279, "Q2": 279, "Q3": 279, "Q4": 279}
    assert dict(quad_by_z[3]) == {"Q1": 59, "Q2": 59, "Q3": 59, "Q4": 59}
    assert dict(quad_by_z[4]) == {"Q1": 150, "Q2": 150, "Q3": 150, "Q4": 150}
    assert dict(quad_by_z[5]) == {"Q1": 70, "Q2": 70, "Q3": 70, "Q4": 70}

    # 3. Parité exacte Td / Ti == 1.000 (globale et par strate)
    assert sym_all["CONTROLATERAL_DIRECT_Td"] == 400
    assert sym_all["CONTROLATERAL_INVERSE_Ti"] == 400
    assert inv["ratio_td_ti_global"] == 1.0
    for z in (3, 4, 5):
        td = sym_by_z[z]["CONTROLATERAL_DIRECT_Td"]
        ti = sym_by_z[z]["CONTROLATERAL_INVERSE_Ti"]
        assert td > 0 and td == ti, f"Ratio Td/Ti déséquilibré en Z{z} : {td}/{ti}"

    # 4. Égalisation stricte des 12 orbites D4 périphériques Z3..Z5
    orbit_basin_sizes: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for e in entries:
        if e["edge"] != "CENTRE" and int(e["z"]) >= 3 and not e["is_anchor"]:
            orbit_basin_sizes[e["d4_orbit_id"]][int(e["ancre_86_id"])] += 1
    assert len(orbit_basin_sizes) == 12
    for orb_id, counts_map in orbit_basin_sizes.items():
        expected_n_anc = 4 if ("AXIAL" in orb_id or "DIAGONAL" in orb_id) else 8
        assert len(counts_map) == expected_n_anc, f"Orbite {orb_id} incomplète : {len(counts_map)} ancres"
        distinct_sizes = set(counts_map.values())
        assert len(distinct_sizes) == 1, f"Orbite {orb_id} déséquilibrée : {dict(counts_map)}"

    # 5. Lois géométriques Lean 4 : sanctuaire Z <= 2, L1, unicité, Voronoï, polarité hédonique,
    #    bijection involutive exacte et accord continu antagonistPoint_off_axis
    anc_by_id = {int(e["ancre_86_id"]): e for e in entries if e["is_anchor"]}

    def _hedonic_pol(x: float, y: float) -> str:
        if abs(x) <= 1e-12 and abs(y) <= 1e-12:
            return "NEUTRE"
        if x > 1e-12:
            return "POSITIVE"
        if x < -1e-12:
            return "NEGATIVE"
        return "POSITIVE" if y > 0 else "NEGATIVE"

    periph_coords: dict[tuple[float, float, int], str] = {}
    for e in entries:
        z = int(e["z"])
        if z <= 2:
            assert e["is_anchor"] is True, f"Violation sanctuaire Z<=2 : {e['terme_fr']}"
        if e["edge"] != "CENTRE":
            r = 2 * z - 2
            assert abs((abs(e["px"]) + abs(e["py"])) - r) < 1e-12
            pt_key = (round(e["px"], 5), round(e["py"], 5), z)
            assert pt_key not in periph_coords, f"Collision en {pt_key} : {periph_coords[pt_key]} vs {e['terme_fr']}"
            periph_coords[pt_key] = e["terme_fr"]

            if not e["is_anchor"]:
                own = anc_by_id[int(e["ancre_86_id"])]
                d_own = abs(e["px"] - own["px"]) + abs(e["py"] - own["py"])
                for oid, oanc in anc_by_id.items():
                    if oid != int(e["ancre_86_id"]) and int(oanc["z"]) == z and oanc["edge"] != "CENTRE":
                        d_other = abs(e["px"] - oanc["px"]) + abs(e["py"] - oanc["py"])
                        assert d_own < d_other - 1e-9, (
                            f"Violation Voronoï : {e['terme_fr']} sur #{own['ancre_86_id']} "
                            f"(d={d_own:.3f}) vs #{oid} (d={d_other:.3f})"
                        )
                assert _hedonic_pol(e["px"], e["py"]) == _hedonic_pol(own["px"], own["py"]), (
                    f"Inversion polarité hédonique sur {e['terme_fr']} (#{own['ancre_86_id']})"
                )

            ant_norm = e["antagoniste_geometrique_norm"]
            assert ant_norm in by_norm
            ant = by_norm[ant_norm]
            assert ant["antagoniste_geometrique_norm"] == e["terme_fr_norm"]
            sym = e["type_symetrie_base86"]
            mx, my, mz = apply_involutive_operator(e["px"], e["py"], e["pz"], sym)
            assert abs(mx - ant["px"]) < 1e-12
            assert abs(my - ant["py"]) < 1e-12
            assert mz == ant["pz"]
            if sym != "AXIAL_INVERSION_CENTRALE":
                if (e["px"] > 0 and e["py"] < 0) or (e["px"] < 0 and e["py"] > 0):
                    lx, ly = e["py"], e["px"]
                else:
                    lx, ly = -e["py"], -e["px"]
                assert abs(lx - ant["px"]) < 1e-12 and abs(ly - ant["py"]) < 1e-12
            rx, ry, rz = apply_involutive_operator(mx, my, mz, sym)
            assert abs(rx - e["px"]) < 1e-12 and abs(ry - e["py"]) < 1e-12 and rz == e["pz"]


def test_d4_lexical_uniqueness_central_internal_and_vertical_lineage(
    d4_atlas: dict[str, Any],
) -> None:
    _, _, modulators = load_base86_dataset(DEFAULT_BASE86_XLSX)
    entries = d4_atlas["entrees"]
    by_norm = {e["terme_fr_norm"]: e for e in entries}
    assert len(by_norm) == 1250
    assert not (set(by_norm) & modulators), f"Collision Set 4 : {set(by_norm) & modulators}"

    inv = d4_atlas["invariants"]
    assert inv["doublons_lexicaux"] == 0
    assert inv["collisions_modulateurs_set4"] == 0
    assert inv["ajouts_d4_avec_nrc_vad"] == 370

    # 370 / 370 ajouts D4 dotés de normes NRC-VAD réelles
    d4_added = [e for e in entries if e["statut_atlas"].startswith("D4_")]
    assert len(d4_added) == 370
    for e in d4_added:
        assert e["nrc_vad"]["v"] is not None, f"NRC-VAD absent sur ajout D4 : {e['terme_fr']}"

    # 53 / 53 antonymes centraux couverts et 100 % internes à l'atlas 1 250
    assert inv["antonymes_centraux_couverts"] == 53
    assert inv["antonymes_centraux_internes_atlas"] == 53
    central_non_z0 = [e for e in entries if e["edge"] == "CENTRE" and int(e["ancre_86_id"]) != 1]
    assert len(central_non_z0) == 53
    for ce in central_non_z0:
        ant_n = ce.get("antonyme_lexical_norm") or ""
        assert ant_n in by_norm, f"Antonyme central externe : {ce['terme_fr']} -> {ant_n}"
        assert ce.get("antonyme_lexical_ancre_id") == int(by_norm[ant_n]["ancre_86_id"])

    # Préservation des 2 paires centrales historiques Base 582
    assert by_norm["hébétude"]["antonyme_lexical_norm"] == "verve"
    assert by_norm["insensibilité"]["antonyme_lexical_norm"] == "sensibilité"

    # Lignée verticale Z2 → Z5 et prototype Z2 renseignés sur 100 % des 1 250 entrées
    for e in entries:
        assert int(e["prototype_z2_id"]) in range(3, 12)
        assert str(e["prototype_z2_label"]).strip()
        chain = e.get("chaine_verticale_z2_z5") or []
        assert len(chain) >= 4, f"Chaîne verticale incomplète sur {e['terme_fr']} : {chain}"


def test_d4_prototype_z2_ids_match_canonical_base86(d4_atlas: dict[str, Any]) -> None:
    bassins = json.loads(DEFAULT_BASSINS_JSON.read_text(encoding="utf-8"))
    z2_by_coord: dict[tuple[int, int], tuple[int, str]] = {}
    for aid_str, node in bassins.items():
        c = node["coord"]
        if int(c["z"]) == 2:
            z2_by_coord[(int(c["x"]), int(c["y"]))] = (int(aid_str), str(node["label_fr"]))

    assert len(z2_by_coord) == 9
    for (zx, zy), (zid, zlbl) in z2_by_coord.items():
        _, pid_default, plbl_default = classify_taxonomic_group(zx, zy)
        _, pid_derived, plbl_derived = classify_taxonomic_group(zx, zy, z2_by_coord=z2_by_coord)
        assert (pid_default, plbl_default) == (zid, zlbl)
        assert (pid_derived, plbl_derived) == (zid, zlbl)

    anc_entries = {int(e["ancre_86_id"]): e for e in d4_atlas["entrees"] if e["is_anchor"]}
    checked_z2_z5 = 0
    for aid_str, node in bassins.items():
        aid = int(aid_str)
        c = node["coord"]
        if int(c["z"]) < 2:
            continue
        checked_z2_z5 += 1
        _, exp_pid, exp_plbl = classify_taxonomic_group(int(c["x"]), int(c["y"]), z2_by_coord=z2_by_coord)
        ae = anc_entries[aid]
        assert int(ae["prototype_z2_id"]) == exp_pid
        assert str(ae["prototype_z2_label"]) == exp_plbl
        if int(c["z"]) == 2:
            assert int(ae["prototype_z2_id"]) == aid
            assert str(ae["prototype_z2_label"]) == str(node["label_fr"])
    assert checked_z2_z5 == 84

    by_id: dict[str, dict[str, Any]] = {}
    z2_rooted_anchors = 0
    for e in d4_atlas["entrees"]:
        by_id[e["id"]] = e
        aid = int(e["ancre_86_id"])
        c = bassins[str(aid)]["coord"]
        _, exp_pid, exp_plbl = classify_taxonomic_group(int(c["x"]), int(c["y"]), z2_by_coord=z2_by_coord)
        assert int(e["prototype_z2_id"]) == exp_pid
        assert str(e["prototype_z2_label"]) == exp_plbl
        z2_chain_entries = [item for item in (e.get("chaine_verticale_z2_z5") or []) if item.startswith("Z2:")]
        if z2_chain_entries:
            assert z2_chain_entries == [f"Z2:#{exp_pid} {exp_plbl}"]
            if e["is_anchor"]:
                z2_rooted_anchors += 1
    assert z2_rooted_anchors == 38

    with DEFAULT_ATLAS_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    assert len(rows) == 1250
    for r in rows:
        ent = by_id[r["id"]]
        assert int(r["prototype_z2_id"]) == int(ent["prototype_z2_id"])
        assert r["prototype_z2_label"] == ent["prototype_z2_label"]


def test_d4_nrc_vad_wilcoxon_opposition(d4_atlas: dict[str, Any]) -> None:
    vad = d4_atlas["audit_vad"]
    assert vad["global_peripherie"]["taux_concordance_pct"] >= 95.0
    assert vad["global_peripherie"]["wilcoxon_p"] < 1e-50
    assert vad["complement_d4_185_paires"]["n_paires_avec_vad"] == 185
    assert vad["complement_d4_185_paires"]["taux_concordance_pct"] == 100.0
    assert vad["complement_d4_185_paires"]["wilcoxon_p"] < 1e-25
    assert vad["ancres_40"]["taux_concordance_pct"] == 100.0
    assert vad["ancres_40"]["wilcoxon_p"] < 1e-8


def test_d4_determinism_xlsx_hygiene_and_fair4rs_skip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    r1 = build_and_export_d4_atlas(
        out_d4_json=tmp_path / "r1" / "d4.json",
        out_atlas_csv=tmp_path / "r1" / "atlas.csv",
        out_paires_csv=tmp_path / "r1" / "paires.csv",
        out_orbites_csv=tmp_path / "r1" / "orbites.csv",
        out_xlsx=tmp_path / "r1" / "d4.xlsx",
        out_report_json=tmp_path / "r1" / "rep.json",
        out_report_md=tmp_path / "r1" / "rep.md",
        require_inputs=True,
    )
    r2 = build_and_export_d4_atlas(
        out_d4_json=tmp_path / "r2" / "d4.json",
        out_atlas_csv=tmp_path / "r2" / "atlas.csv",
        out_paires_csv=tmp_path / "r2" / "paires.csv",
        out_orbites_csv=tmp_path / "r2" / "orbites.csv",
        out_xlsx=tmp_path / "r2" / "d4.xlsx",
        out_report_json=tmp_path / "r2" / "rep.json",
        out_report_md=tmp_path / "r2" / "rep.md",
        require_inputs=True,
    )
    assert r1 is not None and r2 is not None
    assert r1["d4_json_sha256"] == r2["d4_json_sha256"] == hashlib.sha256(DEFAULT_D4_ATLAS_JSON.read_bytes()).hexdigest()
    assert r1["atlas_csv_sha256"] == r2["atlas_csv_sha256"] == hashlib.sha256(DEFAULT_ATLAS_CSV.read_bytes()).hexdigest()
    assert r1["paires_csv_sha256"] == r2["paires_csv_sha256"] == hashlib.sha256(DEFAULT_PAIRES_CSV.read_bytes()).hexdigest()
    assert r1["orbites_csv_sha256"] == r2["orbites_csv_sha256"] == hashlib.sha256(DEFAULT_ORBITES_CSV.read_bytes()).hexdigest()
    assert r1["report_md_sha256"] == r2["report_md_sha256"] == hashlib.sha256(DEFAULT_REPORT_MD.read_bytes()).hexdigest()

    rep1 = json.loads((tmp_path / "r1" / "rep.json").read_text(encoding="utf-8"))
    rep_def = json.loads(DEFAULT_REPORT_JSON.read_text(encoding="utf-8"))
    rep1.pop("livrables", None)
    rep_def.pop("livrables", None)
    assert rep1 == rep_def

    with DEFAULT_ATLAS_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        assert len(list(csv.DictReader(fh, delimiter=";"))) == 1250
    with DEFAULT_PAIRES_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        assert len(list(csv.DictReader(fh, delimiter=";"))) == 598  # 40 ancres + 558 satellites
    with DEFAULT_ORBITES_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        assert len(list(csv.DictReader(fh, delimiter=";"))) == 193

    wb = openpyxl.load_workbook(DEFAULT_OUT_XLSX, read_only=True, data_only=True)
    try:
        assert wb.sheetnames == [
            "00_Synthese_Equilibre_D4",
            "01_Atlas_D4_Complet_1250",
            "02_Paires_Involutives_598",
            "03_Correspondances_Orbites_D4",
            "04_Ajouts_D4_370_A_Valider",
            "05_Chaines_Verticales_Z2_Z5",
        ]
    finally:
        wb.close()

    for p in (
        DEFAULT_D4_CURATION_JSON,
        DEFAULT_D4_ATLAS_JSON,
        DEFAULT_ATLAS_CSV,
        DEFAULT_PAIRES_CSV,
        DEFAULT_ORBITES_CSV,
        DEFAULT_REPORT_JSON,
        DEFAULT_REPORT_MD,
    ):
        txt = p.read_text(encoding="utf-8")
        assert not WIN_PATH_RE.search(txt), f"Chemin Windows détecté dans {p}"
        assert USER_LEAK_TOKEN not in txt.lower(), f"Identifiant utilisateur détecté dans {p}"
        for tok in RADIAL_TOKENS:
            assert tok not in txt, f"Jeton radial obsolète {tok} dans {p}"

    assert "ne constitue pas un instrument diagnostique" in DEFAULT_REPORT_MD.read_text(encoding="utf-8")

    # FAIR4RS [SKIP]
    absent = tmp_path / "absent.xlsx"
    rc0 = d4_main(["--base86-xlsx", str(absent)])
    assert rc0 == 0
    assert "[SKIP]" in capsys.readouterr().out
    rc1 = d4_main(["--base86-xlsx", str(absent), "--require-inputs"])
    assert rc1 == 1


NODE_PROBE_D4 = r"""
import fs from "node:fs";
import vm from "node:vm";
const html = fs.readFileSync(process.argv[2], "utf8");
const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)];
const src = scripts[scripts.length - 1][1];
const cl = () => ({ add(){}, remove(){}, toggle(){}, contains(){ return true; } });
const mk = (id) => ({ id, value: id === "z-spacing-slider" ? "1.7" : "ALL", checked: false, disabled: false,
  innerHTML: "", textContent: "", style: {}, dataset: {}, classList: cl(),
  addEventListener(){}, setPointerCapture(){}, scrollIntoView(){}, setSelectionRange(){}, focus(){},
  closest(){ return null; }, getBoundingClientRect(){ return { left:0, top:0, width:900, height:700 }; },
  querySelectorAll(){ return []; }, querySelector(){ return null; } });
const els = {};
const doc = { body: { classList: cl() }, getElementById: (id) => (els[id] ||= mk(id)),
  querySelectorAll: () => [], querySelector: () => null, addEventListener(){} };
const ctx = vm.createContext({ document: doc, CSS: { escape: (s) => String(s) },
  requestAnimationFrame: (f) => f(), console, Math, Number, String, Array, Object, Set, Map, Boolean, JSON });
vm.runInContext(src + "\n;globalThis.__X__ = { state, renderAll, renderDrawer };", ctx);
const api = ctx.__X__;
function labels(svg) {
  const out = [];
  for (const m of svg.matchAll(/<text\b([^>]*)>([\s\S]*?)<\/text>/g)) {
    const a = m[1];
    const g = (n, d) => { const r = new RegExp(n + '="([^"]+)"').exec(a); return r ? r[1] : d; };
    const x = Number(g("x", "0")), y = Number(g("y", "0")), fs = Number(g("font-size", "10"));
    const anc = g("text-anchor", "start");
    const tspans = [...m[2].matchAll(/<tspan\b([^>]*)>([\s\S]*?)<\/tspan>/g)];
    const lines = tspans.length ? tspans.map((t, i) => [t[2], y + i * 13]) : [[m[2].replace(/<[^>]+>/g, ""), y]];
    let box = null;
    for (const [txt, ly] of lines) {
      const w = txt.length * fs * 0.62 + 8; let x1 = x;
      if (anc === "end") x1 = x - w; else if (anc === "middle") x1 = x - w / 2;
      const y1 = ly - fs * 0.95 - 1.5;
      const b = { x1, y1, x2: x1 + w, y2: y1 + fs * 1.25 + 3 };
      box = box ? { x1: Math.min(box.x1, b.x1), y1: Math.min(box.y1, b.y1), x2: Math.max(box.x2, b.x2), y2: Math.max(box.y2, b.y2) } : b;
    }
    out.push({ text: lines.map((l) => l[0]).join(""), box });
  }
  return out;
}
function collisions(ls) {
  let n = 0;
  for (let i = 0; i < ls.length; i++) {
    const a = ls[i].box;
    if (a.x1 < 5.9 || a.x2 > 894.1 || a.y1 < 5.9 || a.y2 > 694.1) n++;
    for (let j = i + 1; j < ls.length; j++) {
      const b = ls[j].box;
      if (a.x1 < b.x2 && a.x2 > b.x1 && a.y1 < b.y2 && a.y2 > b.y1) n++;
    }
  }
  return n;
}
const res = {
  initialViewMode: api.state.viewMode,
  initialTitle: els["viewer-title"].textContent,
  initialBaryLabel: els["barycenter-label"].textContent,
  scenarios: []
};
for (const [name, view, z, aid, proj, hi] of [
  ["d4_all_2d", "d4_balanced", "all", 13, "crown2d", "alacrité"],
  ["d4_z3_2d", "d4_balanced", "3", 12, "crown2d", "hébétude"],
  ["d4_z4_2d", "d4_balanced", "4", 43, "crown2d", null],
  ["d4_z5_2d", "d4_balanced", "5", 75, "crown2d", null],
  ["d4_all_3d", "d4_balanced", "all", 36, "crown3d", null],
]) {
  Object.assign(api.state, { viewMode: view, zFilter: z, selectedAnchorId: aid, projection: proj,
    showA5Mirrors: false, highlightedTermNorm: hi, mapStatutFilter: "ALL", mapModFilter: "ALL" });
  api.state.cam.zoom = 1.0; api.state.cam.panX = 0; api.state.cam.panY = 0;
  api.renderAll();
  const svg = els["grid-svg"].innerHTML;
  const ls = labels(svg);
  res.scenarios.push({
    name,
    points: (svg.match(/class="map-point"/g) || []).length,
    collisions: collisions(ls),
    hasOrbitPoly: svg.includes('stroke="#f59e0b" stroke-width="1.65"'),
    notice: els["placement-notice"].innerHTML.replace(/<[^>]+>/g, " ").replace(/\s+/g, " "),
    a5Disabled: els["chk-a5-mirrors"].disabled
  });
}
const drawers = [];
for (const aid of [13, 43, 39, 36, 12, 1]) {
  api.state.viewMode = "d4_balanced"; api.state.drawerTab = "bassin"; api.state.selectedAnchorId = aid;
  api.state.highlightedTermNorm = aid === 13 ? "alacrité" : (aid === 12 ? "hébétude" : null);
  api.renderDrawer();
  drawers.push(els["drawer-body"].innerHTML);
}
api.state.viewMode = "d4_balanced"; api.state.drawerTab = "structure"; api.renderDrawer();
res.structureHtml = els["drawer-body"].innerHTML;
res.drawerHtml = drawers.join("\n");
console.log(JSON.stringify(res));
"""


def test_viewer_d4_balanced_node_probe(tmp_path: Path) -> None:
    assert build_base86_viewer_html(html_output=DEFAULT_HTML_OUT, require_inputs=True) is not None
    html = DEFAULT_HTML_OUT.read_text(encoding="utf-8")
    assert 'data-view="d4_balanced">Atlas équilibré D4 (1250)</button>' in html

    probe = tmp_path / "probe_d4.mjs"
    probe.write_text(NODE_PROBE_D4, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(probe), str(DEFAULT_HTML_OUT)],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    res = json.loads(proc.stdout)
    assert res["initialViewMode"] == "d4_balanced"
    assert "1250 termes" in res["initialTitle"]
    assert res["initialBaryLabel"] == "Barycentre lexical (1250)"
    assert "86 ancres · 1250 termes" in res["structureHtml"]
    assert "0 ancre vide en Z3–Z5" in res["structureHtml"]
    sc = {s["name"]: s for s in res["scenarios"]}

    assert sc["d4_all_2d"]["points"] == 1250
    assert sc["d4_z3_2d"]["points"] == 280
    assert sc["d4_z4_2d"]["points"] == 637
    assert sc["d4_z5_2d"]["points"] == 322
    assert sc["d4_all_3d"]["points"] == 1250
    assert sc["d4_all_2d"]["a5Disabled"] is True
    assert sc["d4_all_2d"]["hasOrbitPoly"] is True

    notice = sc["d4_all_2d"]["notice"]
    assert "1250 / 1250" in notice
    assert "(0.00, 0.00)" in notice
    assert "Q1=Q2=Q3=Q4=279" in notice
    assert "Ratio Td/Ti=1.00 (400 / 400)" in notice

    for s in res["scenarios"]:
        assert s["collisions"] == 0, f"Collision de libellés dans {s['name']}"

    drawer = res["drawerHtml"]
    visible = re.sub(r'title="[^"]*"', "", drawer)
    visible = re.sub(r"<[^>]+>", " ", visible)
    for code in (
        "D4_2141_SET4",
        "D4_LEXIQUE_CLINIQUE_LLM",
        "D4_2141_SET4_A_VALIDER",
        "D4_LEXIQUE_CLINIQUE_LLM_A_VALIDER",
        "Z3_AXIAL",
        "Z4_LAT_1_5",
        "Z4_LAT_2_4",
        "Z5_LAT_1_7",
        "BASE86_ISOMORPHE_EXACT",
        "PAIRAGE_INTERNE_ATLAS714",
        "MIROIR_2141_SET4",
        "MIROIR_A5_DEDUPLIQUE",
        "MIROIR_LEXIQUE_CLINIQUE_LLM",
        "CONTROLATERAL_INVERSE_Ti",
        "CONTROLATERAL_DIRECT_Td",
        "AUTO_DUAL_CENTRE",
        "sectorControlPos",
        "diagonalAgenticConfront",
    ):
        assert code not in visible, f"Code technique brut visible dans tiroir D4 : {code}"

    assert "Atlas équilibré D4 (100 % symétrique)" in visible
    assert "Homologues orbite D4 :" in visible
    assert "Prototype Z2 :" in visible
    assert "Lignée verticale :" in visible
    assert "Antagoniste involutif :" in visible
    assert "Antonyme lexical (centre auto-dual) :" in visible
    assert "alacrité" in visible
    assert "ne constitue pas un instrument diagnostique" in visible
