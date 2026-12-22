#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests bloquants — Fermeture intégrale des antonymes lexicaux et des antagonismes
régulateurs géométriques (Atlas Involutif Clos, 880 entrées).

Vérifie :
  1. Clôture involutive 100 % & géométrie pure L1 (`max_l1_err < 1e-12`,
     `max_mirror_err < 1e-12`, `f(f(p)) == p`, 0 orphelin, `n(A) == n(B)` sur les
     36 couples périphériques Z3..Z5, unicité des coordonnées périphériques,
     barycentre normalisé et somme centrale = `(0.0, 0.0)`, sanctuaire `Z <= 2`).
  2. Complétude lexicale, zéro collision interne ni avec les 70 modulateurs Set 4,
     166/166 miroirs dotés de normes NRC-VAD, 53/53 termes centraux couverts,
     57 divergences tracées en double lien.
  3. Audit psychométrique NRC-VAD : concordance >= 85 % globale (>= 90 % sur
     les 166 nouveaux miroirs) et test de Wilcoxon p < 1e-10.
  4. Déterminisme SHA-256, 6 onglets XLSX, hygiène des livrables et `[SKIP]` FAIR4RS.
  5. Sonde Node.js du visualiseur HTML en mode `involutive_closure`.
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
    DEFAULT_CURATION_JSON,
    DEFAULT_PROB_ATLAS_JSON,
    apply_involutive_operator,
)
from python.probabilistic_affect_model import load_base86_dataset  # noqa: E402
from scripts.build_antonyms_antagonisms_closure import (  # noqa: E402
    DEFAULT_ATLAS_CSV,
    DEFAULT_CLOSURE_JSON,
    DEFAULT_OUT_XLSX,
    DEFAULT_PAIRES_CSV,
    DEFAULT_REPORT_JSON,
    DEFAULT_REPORT_MD,
    build_and_export_closure,
    main as closure_main,
)
from scripts.build_base86_viewer_html import (  # noqa: E402
    DEFAULT_HTML_OUT,
    build_base86_viewer_html,
)

WIN_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[/\\]")
USER_LEAK_TOKEN = "dr" + "cab"
RADIAL_TOKENS = ("A_ring", "beta_EI", "ei_regime")


@pytest.fixture(scope="module")
def closure() -> dict[str, Any]:
    assert DEFAULT_CLOSURE_JSON.is_file(), f"Atlas clos manquant : {DEFAULT_CLOSURE_JSON}"
    return json.loads(DEFAULT_CLOSURE_JSON.read_text(encoding="utf-8"))


def test_involutive_closure_geometry_and_sanctuary(closure: dict[str, Any]) -> None:
    inv = closure["invariants"]
    assert inv["total_entrees"] == 880
    assert inv["ancres"] == 86
    assert inv["ancres_sanctuarisees_z012"] == 11
    assert inv["satellites_z012"] == 0
    assert inv["satellites_centraux_z35"] == 48
    assert inv["satellites_peripheriques_z35"] == 746
    assert inv["paires_satellites_peripheriques"] == 373
    assert inv["desequilibre_total_apres_clos"] == 0
    assert inv["orphelins_peripheriques_apres"] == 0
    assert inv["max_l1_err"] < 1e-12
    assert inv["max_mirror_err"] < 1e-12

    bx, by = inv["barycentre_normalise_global"]
    assert abs(bx) < 1e-12 and abs(by) < 1e-12
    for z_key, (zx, zy) in inv["barycentre_normalise_par_z"].items():
        assert abs(zx) < 1e-12 and abs(zy) < 1e-12, f"Barycentre {z_key} non nul : {(zx, zy)}"
    csx, csy = inv["somme_centrale_xy"]
    assert abs(csx) < 1e-12 and abs(csy) < 1e-12

    entries = closure["entrees"]
    by_norm = {e["terme_fr_norm"]: e for e in entries}
    assert len(entries) == len(by_norm) == 880

    # Sanctuaire strict Z <= 2, Voronoï strict, polarité hédonique exacte,
    # et bijection involutive périphérique 100 % conforme à AffectiveMatrix.lean
    anc_by_id = {e["ancre_86_id"]: e for e in entries if e["is_anchor"]}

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
            assert e["is_anchor"] is True
        if e["edge"] != "CENTRE":
            r = 2 * z - 2
            assert abs((abs(e["px"]) + abs(e["py"])) - r) < 1e-12
            pt_key = (round(e["px"], 5), round(e["py"], 5), z)
            assert pt_key not in periph_coords, f"Superposition en {pt_key} : {periph_coords[pt_key]} vs {e['terme_fr']}"
            periph_coords[pt_key] = e["terme_fr"]

            if not e["is_anchor"]:
                own = anc_by_id[e["ancre_86_id"]]
                d_own = abs(e["px"] - own["px"]) + abs(e["py"] - own["py"])
                for oid, oanc in anc_by_id.items():
                    if oid != e["ancre_86_id"] and oanc["z"] == z and oanc["edge"] != "CENTRE":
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
            # Hors axes (Td, Ti, et diagonales), vérifier l'accord exact avec antagonistPoint_off_axis
            if sym != "AXIAL_INVERSION_CENTRALE":
                if (e["px"] > 0 and e["py"] < 0) or (e["px"] < 0 and e["py"] > 0):
                    lx, ly = e["py"], e["px"]
                else:
                    lx, ly = -e["py"], -e["px"]
                assert abs(lx - ant["px"]) < 1e-12 and abs(ly - ant["py"]) < 1e-12
            rx, ry, rz = apply_involutive_operator(mx, my, mz, sym)
            assert abs(rx - e["px"]) < 1e-12 and abs(ry - e["py"]) < 1e-12 and rz == e["pz"]

    # Équilibre strict n(A) == n(B) sur les 36 couples Z3..Z5
    for c in closure["couverture_36_paires"]:
        assert c["sat_a_apres_clos"] == c["sat_b_apres_clos"]
        assert c["desequilibre_apres_clos"] == 0


def test_lexical_completeness_divergences_and_zero_collisions(closure: dict[str, Any]) -> None:
    _, _, modulators = load_base86_dataset(DEFAULT_BASE86_XLSX)
    entries = closure["entrees"]
    norms = {e["terme_fr_norm"] for e in entries}
    assert len(norms) == 880
    assert not (norms & modulators), f"Collision avec modulateurs Set 4 : {norms & modulators}"

    inv = closure["invariants"]
    assert inv["miroirs_peripheriques_ajoutes"] == 166
    assert inv["miroirs_avec_nrc_vad"] == 166
    for m in closure["miroirs_ajoutes"]:
        assert m["nrc_vad"]["v"] is not None

    # 53 termes centraux (5 ancres Z1..Z5 + 48 satellites) tous dotés d'un antonyme lexical
    assert inv["antonymes_centraux_couverts"] == 53
    central_entries = [
        e for e in entries
        if (e["ancre_86_id"] in (12, 29, 54)) or (e["is_anchor"] and e["ancre_86_id"] in (2, 3))
    ]
    assert len(central_entries) == 53
    for ce in central_entries:
        assert ce.get("antonyme_lexical_fr"), f"Antonyme central manquant pour {ce['terme_fr']}"

    # Préservation des 2 paires centrales historiques Base 582
    by_norm = {e["terme_fr_norm"]: e for e in entries}
    assert by_norm["hébétude"]["antonyme_lexical_norm"] == "verve"
    assert by_norm["insensibilité"]["antonyme_lexical_norm"] == "sensibilité"

    # 55 divergences Base 582 + 2 reclassements tracés en double lien
    assert inv["divergences_tracees_double_lien"] == 57
    assert len(closure["divergences_double_lien"]) == 57


def test_nrc_vad_valence_opposition_statistics(closure: dict[str, Any]) -> None:
    vad = closure["audit_vad"]
    assert vad["global_peripherie"]["taux_concordance_pct"] >= 85.0
    assert vad["global_peripherie"]["wilcoxon_p"] < 1e-10
    assert vad["miroirs_ajoutes_166"]["taux_concordance_pct"] >= 90.0
    assert vad["miroirs_ajoutes_166"]["wilcoxon_p"] < 1e-10
    assert vad["ancres_40"]["wilcoxon_p"] < 1e-8


def test_determinism_xlsx_hygiene_and_fair4rs_skip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    r1 = build_and_export_closure(
        out_closure_json=tmp_path / "r1" / "clos.json",
        out_atlas_csv=tmp_path / "r1" / "atlas.csv",
        out_paires_csv=tmp_path / "r1" / "paires.csv",
        out_xlsx=tmp_path / "r1" / "clos.xlsx",
        out_report_json=tmp_path / "r1" / "rep.json",
        out_report_md=tmp_path / "r1" / "rep.md",
        require_inputs=True,
    )
    r2 = build_and_export_closure(
        out_closure_json=tmp_path / "r2" / "clos.json",
        out_atlas_csv=tmp_path / "r2" / "atlas.csv",
        out_paires_csv=tmp_path / "r2" / "paires.csv",
        out_xlsx=tmp_path / "r2" / "clos.xlsx",
        out_report_json=tmp_path / "r2" / "rep.json",
        out_report_md=tmp_path / "r2" / "rep.md",
        require_inputs=True,
    )
    assert r1 is not None and r2 is not None
    assert r1["closure_json_sha256"] == r2["closure_json_sha256"] == hashlib.sha256(DEFAULT_CLOSURE_JSON.read_bytes()).hexdigest()
    assert r1["atlas_csv_sha256"] == r2["atlas_csv_sha256"] == hashlib.sha256(DEFAULT_ATLAS_CSV.read_bytes()).hexdigest()
    assert r1["paires_csv_sha256"] == r2["paires_csv_sha256"] == hashlib.sha256(DEFAULT_PAIRES_CSV.read_bytes()).hexdigest()
    assert r1["report_md_sha256"] == r2["report_md_sha256"] == hashlib.sha256(DEFAULT_REPORT_MD.read_bytes()).hexdigest()

    rep1 = json.loads((tmp_path / "r1" / "rep.json").read_text(encoding="utf-8"))
    rep_def = json.loads(DEFAULT_REPORT_JSON.read_text(encoding="utf-8"))
    rep1.pop("livrables", None)
    rep_def.pop("livrables", None)
    assert rep1 == rep_def

    assert DEFAULT_ATLAS_CSV.is_file() and DEFAULT_PAIRES_CSV.is_file() and DEFAULT_OUT_XLSX.is_file()
    with DEFAULT_ATLAS_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        assert len(list(csv.DictReader(fh, delimiter=";"))) == 880
    with DEFAULT_PAIRES_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        assert len(list(csv.DictReader(fh, delimiter=";"))) == 413  # 40 ancres + 373 satellites

    wb = openpyxl.load_workbook(DEFAULT_OUT_XLSX, read_only=True, data_only=True)
    try:
        assert wb.sheetnames == [
            "00_Synthese_Cloture_Involutive",
            "01_Atlas_Involutif_Complet",
            "02_Paires_Involutives_Periph",
            "03_Miroirs_Ajoutes_A_Valider",
            "04_Antonymes_Centraux_48_Plus",
            "05_Divergences_Double_Lien",
        ]
    finally:
        wb.close()

    for p in (
        DEFAULT_CURATION_JSON,
        DEFAULT_CLOSURE_JSON,
        DEFAULT_ATLAS_CSV,
        DEFAULT_PAIRES_CSV,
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
    rc0 = closure_main(["--base86-xlsx", str(absent)])
    assert rc0 == 0
    assert "[SKIP]" in capsys.readouterr().out
    rc1 = closure_main(["--base86-xlsx", str(absent), "--require-inputs"])
    assert rc1 == 1


NODE_PROBE_CLOSURE = r"""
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
const res = { scenarios: [] };
for (const [name, view, z, aid, proj, hi] of [
  ["clo_all_2d", "involutive_closure", "all", 40, "crown2d", "blessure"],
  ["clo_z3_2d", "involutive_closure", "3", 12, "crown2d", "hébétude"],
  ["clo_z4_2d", "involutive_closure", "4", 46, "crown2d", "prestige"],
  ["clo_z5_2d", "involutive_closure", "5", 75, "crown2d", null],
  ["clo_all_3d", "involutive_closure", "all", 35, "crown3d", null],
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
    notice: els["placement-notice"].innerHTML.replace(/<[^>]+>/g, " ").replace(/\s+/g, " "),
    a5Disabled: els["chk-a5-mirrors"].disabled
  });
}
const drawers = [];
for (const aid of [40, 46, 35, 12, 1]) {
  api.state.viewMode = "involutive_closure"; api.state.drawerTab = "bassin"; api.state.selectedAnchorId = aid;
  api.state.highlightedTermNorm = aid === 40 ? "blessure" : (aid === 12 ? "hébétude" : null);
  api.renderDrawer();
  drawers.push(els["drawer-body"].innerHTML);
}
res.drawerHtml = drawers.join("\n");
console.log(JSON.stringify(res));
"""


def test_viewer_involutive_closure_node_probe(tmp_path: Path) -> None:
    assert build_base86_viewer_html(html_output=DEFAULT_HTML_OUT, require_inputs=True) is not None
    html = DEFAULT_HTML_OUT.read_text(encoding="utf-8")
    assert 'data-view="involutive_closure">Atlas involutif clos (880)</button>' in html

    probe = tmp_path / "probe_closure.mjs"
    probe.write_text(NODE_PROBE_CLOSURE, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(probe), str(DEFAULT_HTML_OUT)],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    res = json.loads(proc.stdout)
    sc = {s["name"]: s for s in res["scenarios"]}

    assert sc["clo_all_2d"]["points"] == 880
    assert sc["clo_all_2d"]["a5Disabled"] is True
    assert "880 / 880" in sc["clo_all_2d"]["notice"]
    assert "373 paires · 0 orphelin" in sc["clo_all_2d"]["notice"]
    assert "err L1=0.00 · err miroir=0.00" in sc["clo_all_2d"]["notice"]

    for s in res["scenarios"]:
        assert s["collisions"] == 0, f"Collision dans {s['name']}"

    drawer = res["drawerHtml"]
    visible = re.sub(r'title="[^"]*"', "", drawer)
    visible = re.sub(r"<[^>]+>", " ", visible)
    for code in (
        "BASE86_ISOMORPHE_EXACT",
        "PAIRAGE_INTERNE_ATLAS714",
        "MIROIR_2141_SET4",
        "MIROIR_A5_DEDUPLIQUE",
        "MIROIR_LEXIQUE_CLINIQUE_LLM",
        "CONTROLATERAL_INVERSE_Ti",
        "CONTROLATERAL_DIRECT_Td",
        "AUTO_DUAL_CENTRE",
    ):
        assert code not in visible, f"Code technique brut visible dans tiroir : {code}"

    assert "Atlas involutif clos (100 % pairé)" in visible
    assert "prestige" in visible
    assert "Antagoniste involutif :" in visible
    assert "Antonyme lexical (centre auto-dual) :" in visible
    assert "ne constitue pas un instrument diagnostique" in visible
