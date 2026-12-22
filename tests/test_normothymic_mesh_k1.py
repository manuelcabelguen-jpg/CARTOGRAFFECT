#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests bloquants — Micro-passe N1 : maillage normothymique équilibré (k = 1, 158 entrées).

Vérifie :
  - 158 entrées (86 ancres + 72 satellites = 36 paires Z3..Z5, 0 satellite en Z <= 2)
  - quotas AXIAL=6, DIAGONAL=6, Td=12, Ti=12 (ratio Td/Ti = 1.0)
  - barycentre exact (|mean_X|, |mean_Y| < 1e-12), conservation L1 exacte, involutivité stricte
  - déterminisme SHA-256 (audit CSV, config JSON, visualiseur HTML) et mode [SKIP] FAIR4RS
  - calque visualiseur « Maillage normothymique (158) » + 3 micro-finitions
"""

from __future__ import annotations

from collections import Counter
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

from scripts.audit_normothymic_mesh_k1 import (  # noqa: E402
    DEFAULT_A5_CATALOG_JSON,
    DEFAULT_AUDIT_CSV,
    DEFAULT_BASE86_XLSX,
    DEFAULT_CONFIG_JSON,
    apply_k1_involution,
    build_normothymic_mesh_k1,
    main as audit_main,
)
from scripts.build_base86_viewer_html import (  # noqa: E402
    DEFAULT_HTML_OUT,
    build_base86_viewer_html,
)
from scripts.decouple_antagonism_base86 import antagonist_point  # noqa: E402

WIN_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[/\\]")
USER_LEAK_TOKEN = "dr" + "cab"
RADIAL_TOKENS = ("A_ring", "beta_EI", "ei_regime")


@pytest.fixture(scope="module")
def mesh() -> dict[str, Any]:
    assert DEFAULT_CONFIG_JSON.is_file(), f"Config manquante : {DEFAULT_CONFIG_JSON}"
    return json.loads(DEFAULT_CONFIG_JSON.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def anchors() -> dict[int, tuple[int, int, int, str]]:
    wb = openpyxl.load_workbook(DEFAULT_BASE86_XLSX, read_only=True, data_only=True)
    try:
        ws = wb["01_Bassins_Cliniques_Actifs"]
        it = ws.iter_rows(values_only=True)
        hdr = [str(c) for c in next(it)]
        out: dict[int, tuple[int, int, int, str]] = {}
        for raw in it:
            if all(v is None for v in raw):
                continue
            r = dict(zip(hdr, raw))
            if r["statut_bassin"] == "ANCRE_86":
                out[int(r["ancre_86_id"])] = (
                    int(r["X_86"]), int(r["Y_86"]), int(r["Z_86"]), str(r["terme_fr_norm"]).strip().lower()
                )
    finally:
        wb.close()
    assert len(out) == 86
    return out


def test_audit_csv_completeness_and_quotas() -> None:
    assert DEFAULT_AUDIT_CSV.is_file()
    txt = DEFAULT_AUDIT_CSV.read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(txt.splitlines(), delimiter=";"))
    assert len(rows) == 36
    for col in (
        "pair_canon_id", "Z", "type_symetrie", "ancre_A", "ancre_B",
        "nb_paires_isomorphes_existantes", "meilleure_paire_existante", "statut_quota_k1", "origine",
    ):
        assert col in rows[0]
    assert sum(int(r["nb_paires_isomorphes_existantes"]) for r in rows) == 42
    statuts = Counter(r["statut_quota_k1"] for r in rows)
    assert statuts == {"COUVERT_EXACT": 13, "A_COMPLETER_CANDIDAT": 23}
    for r in rows:
        if r["statut_quota_k1"] == "COUVERT_EXACT":
            assert r["origine"] == "ISOMORPHE_582_EXACT"
            assert r["meilleure_paire_existante"]
        else:
            assert r["origine"] in {
                "PAIRE_INTERNE_582_A5_N1", "PAIRE_INTERNE_582_MIROIR", "PROPOSITION_CLINIQUE_A_VALIDER",
            }
            assert r["terme_A_k1"] and r["terme_B_k1"]
    assert not WIN_PATH_RE.search(txt)
    assert USER_LEAK_TOKEN not in txt.lower()
    for tok in RADIAL_TOKENS:
        assert tok not in txt


def test_normothymic_mesh_k1_exact_158_quotas_and_sanctuary(
    mesh: dict[str, Any], anchors: dict[int, tuple[int, int, int, str]]
) -> None:
    pairs = mesh["paires_satellites"]
    assert len(pairs) == 36
    assert mesh["statut_validation"] == "A_VALIDER_HUMAIN"

    sat_norms = [p[s]["terme_fr_norm"] for p in pairs for s in ("satellite_a", "satellite_b")]
    all_norms = [a[3] for a in anchors.values()] + sat_norms
    assert len(sat_norms) == 72
    assert len(all_norms) == 158 and len(set(all_norms)) == 158

    assert all(p["z"] in (3, 4, 5) for p in pairs)
    for z, exp_total in ((0, 1), (1, 1), (2, 9), (3, 33), (4, 49), (5, 65)):
        n_anc = sum(1 for a in anchors.values() if a[2] == z)
        n_sat = 2 * sum(1 for p in pairs if p["z"] == z)
        assert n_anc + n_sat == exp_total
        if z <= 2:
            assert n_sat == 0

    q = Counter(p["type_symetrie"] for p in pairs)
    assert q == {"AXIAL": 6, "DIAGONAL": 6, "Td": 12, "Ti": 12}
    assert q["Td"] / q["Ti"] == 1.0
    for z, exp in (
        (3, {"AXIAL": 2, "DIAGONAL": 2, "Td": 2, "Ti": 2}),
        (4, {"AXIAL": 2, "DIAGONAL": 2, "Td": 4, "Ti": 4}),
        (5, {"AXIAL": 2, "DIAGONAL": 2, "Td": 6, "Ti": 6}),
    ):
        assert Counter(p["type_symetrie"] for p in pairs if p["z"] == z) == exp


def test_normothymic_mesh_k1_barycenter_l1_and_involution(
    mesh: dict[str, Any], anchors: dict[int, tuple[int, int, int, str]]
) -> None:
    pts: list[tuple[float, float, int]] = [(float(x), float(y), z) for x, y, z, _ in anchors.values()]
    max_l1_err = 0.0
    for p in mesh["paires_satellites"]:
        z = p["z"]
        sym = p["type_symetrie"]
        sa, sb = p["satellite_a"], p["satellite_b"]
        pa = (sa["px"], sa["py"], z)
        pb = (sb["px"], sb["py"], z)
        assert sa["pz"] == sb["pz"] == z
        assert apply_k1_involution(*pa, sym) == pb
        assert apply_k1_involution(*pb, sym) == pa
        assert apply_k1_involution(*apply_k1_involution(*pa, sym), sym) == pa
        R = 2 * z - 2
        for q in (pa, pb):
            max_l1_err = max(max_l1_err, abs(abs(q[0]) + abs(q[1]) - R))
        # chaque satellite reste sur l'arête de sa propre ancre (1 créneau symétrique)
        ax, ay, _, _ = anchors[sa["ancre_86_id"]]
        bx, by, _, _ = anchors[sb["ancre_86_id"]]
        da = abs(pa[0] - ax) + abs(pa[1] - ay)
        db = abs(pb[0] - bx) + abs(pb[1] - by)
        assert abs(da - db) < 1e-12 and da > 0
        pts.append((pa[0], pa[1], z))
        pts.append((pb[0], pb[1], z))
    assert len(pts) == 158
    assert max_l1_err < 1e-12

    mean_x = sum(p[0] for p in pts) / len(pts)
    mean_y = sum(p[1] for p in pts) / len(pts)
    assert abs(mean_x) < 1e-12 and abs(mean_y) < 1e-12
    for z in range(6):
        zp = [p for p in pts if p[2] == z]
        assert abs(sum(p[0] for p in zp)) < 1e-12
        assert abs(sum(p[1] for p in zp)) < 1e-12

    # 40 paires d'ancres périphériques : involution exacte et conservation L1
    seen: set[tuple[int, int]] = set()
    by_coord = {(x, y, z): aid for aid, (x, y, z, _) in anchors.items()}
    for aid, (x, y, z, _) in anchors.items():
        if (x, y) == (0, 0):
            continue
        q = antagonist_point(x, y, z)
        assert antagonist_point(*q) == (x, y, z)
        assert abs(q[0]) + abs(q[1]) == abs(x) + abs(y)
        bid = by_coord[q]
        seen.add((min(aid, bid), max(aid, bid)))
    assert len(seen) == 40


def test_normothymic_mesh_k1_determinism_and_fair4rs_skip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    hashes = []
    for tag in ("r1", "r2"):
        res = build_normothymic_mesh_k1(
            base86_xlsx=DEFAULT_BASE86_XLSX,
            a5_catalog_json=DEFAULT_A5_CATALOG_JSON,
            audit_csv_out=tmp_path / tag / "audit.csv",
            config_json_out=tmp_path / tag / "mesh.json",
            require_inputs=True,
        )
        assert res is not None
        hashes.append((res["audit_csv_sha256"], res["config_json_sha256"]))
    assert hashes[0] == hashes[1]
    assert hashlib.sha256(DEFAULT_AUDIT_CSV.read_bytes()).hexdigest() == hashes[0][0]
    assert hashlib.sha256(DEFAULT_CONFIG_JSON.read_bytes()).hexdigest() == hashes[0][1]

    html_hashes = []
    for tag in ("v1", "v2"):
        out = tmp_path / f"{tag}.html"
        assert build_base86_viewer_html(html_output=out, require_inputs=True) is not None
        html_hashes.append(hashlib.sha256(out.read_bytes()).hexdigest())
    assert html_hashes[0] == html_hashes[1] == hashlib.sha256(DEFAULT_HTML_OUT.read_bytes()).hexdigest()

    absent = tmp_path / "absent.xlsx"
    assert build_normothymic_mesh_k1(base86_xlsx=absent, require_inputs=False) is None
    rc0 = audit_main(["--base86-xlsx", str(absent), "--audit-csv", str(tmp_path / "s.csv"),
                      "--config-json", str(tmp_path / "s.json")])
    assert rc0 == 0
    assert "[SKIP]" in capsys.readouterr().out
    rc1 = audit_main(["--base86-xlsx", str(absent), "--audit-csv", str(tmp_path / "s.csv"),
                      "--config-json", str(tmp_path / "s.json"), "--require-inputs"])
    assert rc1 == 1


NODE_PROBE = r"""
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
for (const [name, view, z, aid, proj, mirrors] of [
  ["k1_all_2d", "normothymic_k1", "all", 55, "crown2d", true],
  ["k1_z5_2d", "normothymic_k1", "5", 62, "crown2d", true],
  ["k1_z3_2d", "normothymic_k1", "3", 25, "crown2d", false],
  ["k1_all_3d", "normothymic_k1", "all", 8, "crown3d", false],
  ["std_all_2d", "standard", "all", 8, "crown2d", false],
]) {
  Object.assign(api.state, { viewMode: view, zFilter: z, selectedAnchorId: aid, projection: proj,
    showA5Mirrors: mirrors, highlightedTermNorm: null, mapStatutFilter: "ALL", mapModFilter: "ALL" });
  api.state.cam.zoom = 1.0; api.state.cam.panX = 0; api.state.cam.panY = 0;
  api.renderAll();
  const svg = els["grid-svg"].innerHTML;
  const ls = labels(svg);
  res.scenarios.push({
    name,
    points: (svg.match(/class="map-point"/g) || []).length,
    mirrorCircles: (svg.match(/rgba\(34,211,238,0\.1[46]\)/g) || []).length,
    crowns: ls.map((l) => l.text).filter((t) => /^Z[0-5]$/.test(t)),
    collisions: collisions(ls),
    notice: els["placement-notice"].innerHTML.replace(/<[^>]+>/g, " ").replace(/\s+/g, " "),
    a5Disabled: els["chk-a5-mirrors"].disabled
  });
}
const drawers = [];
for (const aid of [50, 25, 35, 62, 1]) {
  api.state.viewMode = "normothymic_k1"; api.state.drawerTab = "bassin"; api.state.selectedAnchorId = aid;
  api.state.compareAntagonist = true; api.renderDrawer();
  drawers.push(els["drawer-body"].innerHTML);
}
res.drawerHtml = drawers.join("\n");
console.log(JSON.stringify(res));
"""


def test_viewer_normothymic_k1_layer_and_micro_finishes(tmp_path: Path) -> None:
    html = DEFAULT_HTML_OUT.read_text(encoding="utf-8")
    assert 'data-view="normothymic_k1">Maillage normothymique (158)</button>' in html
    assert "instrument diagnostique ." not in html
    assert "<strong>ne constitue pas un instrument diagnostique.</strong>" in html
    ph = re.search(r'id="search-input"[\s\S]*?placeholder="([^"]+)"', html)
    assert ph and len(ph.group(1)) <= 64

    probe = tmp_path / "probe.mjs"
    probe.write_text(NODE_PROBE, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(probe), str(DEFAULT_HTML_OUT)],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    res = json.loads(proc.stdout)
    sc = {s["name"]: s for s in res["scenarios"]}

    k1 = sc["k1_all_2d"]
    assert k1["points"] == 158
    assert k1["mirrorCircles"] == 0
    assert k1["a5Disabled"] is True
    assert "158 / 158 · (ΣX, ΣY)=(0, 0) · Barycentre=(0.00, 0.00) · Ratio Td/Ti = 1.00 (12 / 12)" in k1["notice"]
    assert sc["k1_z5_2d"]["points"] == 65 and sc["k1_z5_2d"]["mirrorCircles"] == 0
    assert "Ratio Td/Ti = 1.00 (6 / 6)" in sc["k1_z5_2d"]["notice"]
    assert sc["k1_z3_2d"]["points"] == 33
    assert sc["std_all_2d"]["points"] == 582

    for s in res["scenarios"]:
        assert s["collisions"] == 0, f"Collision / débordement dans {s['name']}"
    for name in ("k1_all_2d", "std_all_2d"):
        assert {"Z2", "Z3", "Z4", "Z5"}.issubset(set(sc[name]["crowns"])), sc[name]["crowns"]

    drawer = res["drawerHtml"]
    visible = re.sub(r'title="[^"]*"', "", drawer)
    visible = re.sub(r"<[^>]+>", " ", visible)
    for code in (
        "diagonalAgenticConfront", "DIAGONAL_INVERSION_CENTRALE", "CONTROLATERAL_DIRECT_Td",
        "lateralAgenticConfront", "AUTO_DUAL_CENTRE", "centralOperator",
    ):
        assert code not in visible, f"Code technique brut visible : {code}"
    assert 'title="Code technique : diagonalAgenticConfront"' in drawer
    assert 'title="Code technique : DIAGONAL_INVERSION_CENTRALE"' in drawer
    assert "Maillage normothymique (k = 1)" in visible
    for forbidden in ("(A5)", "Accommodation", "RAPATRIE_Z67"):
        assert forbidden not in visible
