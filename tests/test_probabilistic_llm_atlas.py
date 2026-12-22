#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests bloquants — Atlas Probabiliste Hybride (LLM + NRC-VAD + FANCat + DIMA).

Vérifie :
  1. Sanctuarisation stricte Z <= 2 (0 satellite sur les 11 ancres canoniques #1..#11).
  2. Couverture complète des 75 bassins Z=3..5 (0 ancre vide, min >= 4 satellites/bassin,
     comblement des 8 anciennes ancres vides et des 20 ancres faibles).
  3. Unicité lexicale à 100 % (0 doublon interne, 0 collision avec les 70 modulateurs Set 4).
  4. Invariants probabilistes exacts (sum(P)==1, 0<=H_norm<=1, p_top1>=p_top2>=p_top3,
     aucun NaN/Inf) + concordance Top-3 >= 80 % sur la Base 582 + reclassements attendus.
  5. Géométrie pure L1 exacte (max_l1_err < 1e-9).
  6. Déterminisme SHA-256, mode [SKIP] FAIR4RS, hygiène des livrables et 5 onglets XLSX.
  7. Sonde Node.js du visualiseur HTML en mode `probabilistic_llm` (714 points, 0 collision,
     tiroir sur #49 Admiration et #34 Envie, zéro code technique brut visible).
"""

from __future__ import annotations

from collections import Counter
import csv
import hashlib
import json
import math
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

from python.probabilistic_affect_model import (  # noqa: E402
    DEFAULT_BASE86_XLSX,
    DEFAULT_ENRICHMENT_JSON,
    HybridBayesianAffectModel,
    load_base86_dataset,
)
from scripts.build_base86_viewer_html import (  # noqa: E402
    DEFAULT_HTML_OUT,
    build_base86_viewer_html,
)
from scripts.build_probabilistic_llm_atlas import (  # noqa: E402
    DEFAULT_ATLAS_JSON,
    DEFAULT_OUT_CSV,
    DEFAULT_OUT_XLSX,
    DEFAULT_REPORT_JSON,
    DEFAULT_REPORT_MD,
    build_and_export_atlas,
    main as atlas_main,
)

WIN_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[/\\]")
USER_LEAK_TOKEN = "dr" + "cab"
RADIAL_TOKENS = ("A_ring", "beta_EI", "ei_regime")


@pytest.fixture(scope="module")
def atlas() -> dict[str, Any]:
    assert DEFAULT_ATLAS_JSON.is_file(), f"Atlas JSON manquant : {DEFAULT_ATLAS_JSON}"
    return json.loads(DEFAULT_ATLAS_JSON.read_text(encoding="utf-8"))


def test_sanctuary_z02_and_full_75_basin_coverage(atlas: dict[str, Any]) -> None:
    inv = atlas["invariants"]
    assert inv["ancres"] == 86
    assert inv["ancres_sanctuarisees_z012"] == 11
    assert inv["satellites_z012"] == 0
    assert inv["bassins_z35_total"] == 75
    assert inv["ancres_vides_avant"] == 8
    assert inv["ancres_vides_apres"] == 0
    assert inv["ancres_sous_4_satellites_apres"] == 0
    assert inv["min_satellites_z35_apres"] >= 4
    assert inv["nouveaux_affects_total"] == inv["nouveaux_affects_set4"] + inv["nouveaux_affects_llm"]
    assert inv["nouveaux_avec_nrc_vad"] == inv["nouveaux_affects_total"]

    for entry in atlas["entrees"]:
        if entry["z"] <= 2:
            assert entry["is_anchor"] is True
            assert entry["decision_reorganisation"] == "ANCRE_CANONIQUE_FIXE"

    # Les 8 anciennes ancres vides ont toutes >= 4 satellites désormais
    cov_by_id = {c["ancre_86_id"]: c for c in atlas["couverture_75_bassins"]}
    for empty_id in (14, 41, 49, 59, 62, 63, 67, 82):
        assert cov_by_id[empty_id]["satellites_avant_582"] == 0
        assert cov_by_id[empty_id]["satellites_apres_atlas"] >= 4


def test_lexical_uniqueness_and_no_modulator_collision(atlas: dict[str, Any]) -> None:
    _, _, modulators = load_base86_dataset(DEFAULT_BASE86_XLSX)
    norms = [e["terme_fr_norm"] for e in atlas["entrees"]]
    assert len(norms) == atlas["invariants"]["total_entrees"]
    assert len(set(norms)) == len(norms), "Doublons lexicaux détectés dans l'atlas"

    new_norms = {
        e["terme_fr_norm"]
        for e in atlas["entrees"]
        if e["statut_atlas"] in ("PROPOSITION_SET4_A_VALIDER", "PROPOSITION_LLM_A_VALIDER")
    }
    assert not (new_norms & modulators), f"Collision avec modulateurs Set 4 : {new_norms & modulators}"


def test_probabilistic_invariants_l1_and_reclassifications(atlas: dict[str, Any]) -> None:
    inv = atlas["invariants"]
    assert inv["max_l1_err"] < 1e-9
    assert inv["concordance_582_top3_pct"] >= 80.0
    assert inv["accord_cible_llm_top3_pct"] >= 85.0

    for e in atlas["entrees"]:
        p1 = float(e["p_top1"])
        h = float(e["entropie_H_norm"])
        assert math.isfinite(p1) and 0.0 < p1 <= 1.0
        assert math.isfinite(h) and 0.0 <= h <= 1.0
        top3 = e["top3"]
        assert len(top3) >= 1
        probs_t3 = [float(t["prob"]) for t in top3]
        assert probs_t3 == sorted(probs_t3, reverse=True)
        if not e["is_anchor"]:
            assert top3[0]["ancre_86_id"] == e["ancre_86_id"] or e["decision_reorganisation"] in (
                "CONSERVE_CONFIRME",
                "CONSERVE_AVEC_NUANCE",
            )
            r = 2 * e["z"] - 2
            if e["edge"] != "CENTRE":
                assert abs((abs(e["px"]) + abs(e["py"])) - r) < 1e-5
                # Préservation de la polarité hédonique lexicographique (AffectiveMatrix.lean)
                anc_ent = next(x for x in atlas["entrees"] if x["is_anchor"] and x["ancre_86_id"] == e["ancre_86_id"])
                ax, ay = anc_ent["px"], anc_ent["py"]
                anc_pol = "POSITIVE" if (ax > 0 or (ax == 0 and ay > 0)) else "NEGATIVE"
                sat_pol = "POSITIVE" if (e["px"] > 0 or (e["px"] == 0 and e["py"] > 0)) else "NEGATIVE"
                assert sat_pol == anc_pol, f"Inversion polarité sur {e['terme_fr']} (#{e['ancre_86_id']})"

    # Vérification directe sum(P) == 1.0 sur le modèle bayésien
    active_rows, anchors_by_id, _ = load_base86_dataset(DEFAULT_BASE86_XLSX)
    model = HybridBayesianAffectModel(active_rows, anchors_by_id)
    scored = model.score_item(
        x_llm=-0.82, y_llm=-0.18, z_llm=5, is_explicit_llm=True,
        v_obs=-0.70, a_obs=-0.58, d_obs=-0.81, fc_v_obs=None, fc_a_obs=None, dima_cls=None,
    )
    assert abs(float(scored["probs"].sum()) - 1.0) < 1e-12

    # Reclassements cliniques majeurs attendus
    recl_by_term = {r["terme_fr"].lower(): r for r in atlas["reclassements_proposes"]}
    for expected_term in ("pitié", "faiblesse", "arrogance", "suffisance", "convoitise", "avidité", "possessivité"):
        assert expected_term in recl_by_term, f"Reclassement attendu absent : {expected_term}"


def test_determinism_xlsx_hygiene_and_fair4rs_skip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Déterminisme SHA-256
    r1 = build_and_export_atlas(
        out_atlas_json=tmp_path / "a1.json",
        out_csv=tmp_path / "a1.csv",
        out_xlsx=tmp_path / "a1.xlsx",
        out_report_json=tmp_path / "r1.json",
        out_report_md=tmp_path / "r1.md",
        require_inputs=True,
    )
    r2 = build_and_export_atlas(
        out_atlas_json=tmp_path / "a1.json",
        out_csv=tmp_path / "a1.csv",
        out_xlsx=tmp_path / "a1.xlsx",
        out_report_json=tmp_path / "r1.json",
        out_report_md=tmp_path / "r1.md",
        require_inputs=True,
    )
    assert r1 is not None and r2 is not None
    assert r1["atlas_json_sha256"] == r2["atlas_json_sha256"] == hashlib.sha256(DEFAULT_ATLAS_JSON.read_bytes()).hexdigest()
    assert r1["report_json_sha256"] == r2["report_json_sha256"]
    rep1 = json.loads((tmp_path / "r1.json").read_text(encoding="utf-8"))
    rep_def = json.loads(DEFAULT_REPORT_JSON.read_text(encoding="utf-8"))
    rep1.pop("livrables", None)
    rep_def.pop("livrables", None)
    assert rep1 == rep_def

    # Vérification CSV et XLSX (5 onglets)
    assert DEFAULT_OUT_CSV.is_file()
    with DEFAULT_OUT_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        csv_rows = list(csv.DictReader(fh, delimiter=";"))
    assert len(csv_rows) == 714

    assert DEFAULT_OUT_XLSX.is_file()
    wb = openpyxl.load_workbook(DEFAULT_OUT_XLSX, read_only=True, data_only=True)
    try:
        assert wb.sheetnames == [
            "00_Synthese_Atlas_LLM",
            "01_Atlas_Probabiliste_Complet",
            "02_Nouveaux_Affects_Combles",
            "03_Reclassements_Proposes",
            "04_Couverture_75_Bassins_Z35",
        ]
    finally:
        wb.close()

    # Hygiène des livrables
    for p in (DEFAULT_ATLAS_JSON, DEFAULT_REPORT_JSON, DEFAULT_REPORT_MD, DEFAULT_OUT_CSV, DEFAULT_ENRICHMENT_JSON):
        txt = p.read_text(encoding="utf-8")
        assert not WIN_PATH_RE.search(txt), f"Chemin Windows détecté dans {p}"
        assert USER_LEAK_TOKEN not in txt.lower(), f"Identifiant utilisateur détecté dans {p}"
        for tok in RADIAL_TOKENS:
            assert tok not in txt, f"Jeton radial obsolète {tok} dans {p}"

    assert "ne constitue pas un instrument diagnostique" in DEFAULT_REPORT_MD.read_text(encoding="utf-8")

    # Mode [SKIP] FAIR4RS
    absent = tmp_path / "absent.xlsx"
    rc0 = atlas_main(["--base86-xlsx", str(absent)])
    assert rc0 == 0
    assert "[SKIP]" in capsys.readouterr().out
    rc1 = atlas_main(["--base86-xlsx", str(absent), "--require-inputs"])
    assert rc1 == 1


NODE_PROBE_PROB = r"""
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
for (const [name, view, z, aid, proj] of [
  ["prob_all_2d", "probabilistic_llm", "all", 49, "crown2d"],
  ["prob_z5_2d", "probabilistic_llm", "5", 67, "crown2d"],
  ["prob_z3_2d", "probabilistic_llm", "3", 14, "crown2d"],
  ["prob_all_3d", "probabilistic_llm", "all", 34, "crown3d"],
]) {
  Object.assign(api.state, { viewMode: view, zFilter: z, selectedAnchorId: aid, projection: proj,
    showA5Mirrors: false, highlightedTermNorm: null, mapStatutFilter: "ALL", mapModFilter: "ALL" });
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
for (const aid of [49, 34, 67]) {
  api.state.viewMode = "probabilistic_llm"; api.state.drawerTab = "bassin"; api.state.selectedAnchorId = aid;
  api.renderDrawer();
  drawers.push(els["drawer-body"].innerHTML);
}
res.drawerHtml = drawers.join("\n");
console.log(JSON.stringify(res));
"""


def test_viewer_probabilistic_llm_layer(tmp_path: Path) -> None:
    assert build_base86_viewer_html(html_output=DEFAULT_HTML_OUT, require_inputs=True) is not None
    html = DEFAULT_HTML_OUT.read_text(encoding="utf-8")
    assert 'data-view="probabilistic_llm">Atlas probabiliste LLM (714)</button>' in html

    probe = tmp_path / "probe_prob.mjs"
    probe.write_text(NODE_PROBE_PROB, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(probe), str(DEFAULT_HTML_OUT)],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    res = json.loads(proc.stdout)
    sc = {s["name"]: s for s in res["scenarios"]}

    assert sc["prob_all_2d"]["points"] == 714
    assert sc["prob_all_2d"]["a5Disabled"] is True
    assert "714 / 714" in sc["prob_all_2d"]["notice"]
    assert "75/75 bassins Z3–Z5 couverts (0 ancre vide" in sc["prob_all_2d"]["notice"]
    for s in res["scenarios"]:
        assert s["collisions"] == 0, f"Collision dans {s['name']}"

    drawer = res["drawerHtml"]
    visible = re.sub(r'title="[^"]*"', "", drawer)
    visible = re.sub(r"<[^>]+>", " ", visible)
    for code in ("PROPOSITION_SET4_A_VALIDER", "PROPOSITION_LLM_A_VALIDER", "RECLASSEMENT_PROPOSE", "AJOUT_SET4_COHERENT"):
        assert code not in visible, f"Code technique brut visible dans tiroir : {code}"
    assert "Atlas probabiliste hybride (LLM + empirique)" in visible
    assert "Top-3 probabiliste" in visible
    assert "déférence" in visible
    assert "convoitise" in visible
