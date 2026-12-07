#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests complets du système unifié d'ancres intermédiaires Z3–Z5 (Base 86 CARTOGRAFFECT) :
  - suppression définitive de la couche expérimentale autonome `Sous-ancres dyadiques`,
  - topologie circulaire exacte des arêtes L1 sur Z ∈ {3, 4, 5},
  - enrichissement complet des 1 164 satellites Z3–Z5 (0 doublon, 86 ancres intactes),
  - sémantique stricte des gradients X / Y (régime épistémique × régime cinétique,
    et jamais valence hédonique : ex. Haine/Consternation en C+, Sérénité/Soulagement en C-),
  - audit lexical strict des noms communs simples et journalisation homologues Ti / D4,
  - propagation involutive exacte (Ti / Td / r2) et orbite D4 complète + changement d'arête,
  - persistance déterministe SHA-256 & roundtrip `--calibration-overrides`,
  - sonde Node.js complète du visualiseur HTML en 2D & 3D sur Z3, Z4 et Z5.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "python") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "python"))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from dyadic_sub_anchors import (  # noqa: E402
    DEFAULT_BASSINS_JSON,
    DEFAULT_D4_ATLAS_JSON,
    DEFAULT_INTERMEDIATE_OUT_JSON,
    DEFAULT_LEXICAL_AUDIT_OUT_JSON,
    LEXICAL_AUDIT_FLAGS,
    SCHEMA_VERSION,
    VALID_ROLES,
    apply_satellite_calibration_overrides,
    audit_corpus_lexicon,
    build_perimeter_topology,
    build_unified_intermediate_anchors_dataset,
    classify_lexical_audit_flag,
    compute_gradient_profile,
    load_anchors_from_bassins,
    normalize_lexical_term,
    propagate_satellite_update,
    recalibrate_satellite,
)
from build_dyadic_sub_anchors import (  # noqa: E402
    DEFAULT_CSV_OUT,
    build_and_export_intermediate_anchors,
)
from build_base86_viewer_html import (  # noqa: E402
    DEFAULT_HTML_OUT,
    build_base86_viewer_html,
)


def test_legacy_dyadic_layer_removed_and_unified_artifacts_present() -> None:
    assert not (REPO_ROOT / "config" / "dyadic_sub_anchors.json").exists()
    assert not (REPO_ROOT / "data" / "processed" / "dyadic_sub_anchors").exists()
    assert DEFAULT_INTERMEDIATE_OUT_JSON.is_file()
    assert DEFAULT_CSV_OUT.is_file()
    assert DEFAULT_LEXICAL_AUDIT_OUT_JSON.is_file()


def test_perimeter_topology_z35_exact_adjacent_l1_cycles() -> None:
    anchors_by_id = load_anchors_from_bassins(DEFAULT_BASSINS_JSON)
    assert len(anchors_by_id) == 86
    topo = build_perimeter_topology(anchors_by_id, strata=(3, 4, 5))
    assert topo["strata"] == [3, 4, 5]

    expected_counts = {"Z3": 16, "Z4": 24, "Z5": 32}
    for z in (3, 4, 5):
        zk = f"Z{z}"
        cycle = topo["by_z"][zk]
        assert len(cycle) == expected_counts[zk]
        radius = 2 * z - 2
        for idx, aid in enumerate(cycle):
            next_aid = cycle[(idx + 1) % len(cycle)]
            c1 = anchors_by_id[aid]["coord"]
            c2 = anchors_by_id[next_aid]["coord"]
            x1, y1 = c1["x"], c1["y"]
            x2, y2 = c2["x"], c2["y"]
            assert abs(x1) + abs(y1) == radius
            assert abs(x1 - x2) == 1 and abs(y1 - y2) == 1
            nb = topo["neighbors_by_anchor"][str(aid)]
            assert nb["next_id"] == next_aid
            assert nb["coord"]["z"] == z
            assert len(nb["incident_edges"]) == 2


def test_unified_dataset_invariants_and_zero_duplicates() -> None:
    payload = json.loads(DEFAULT_INTERMEDIATE_OUT_JSON.read_text(encoding="utf-8"))
    assert payload["schema_version"] == SCHEMA_VERSION
    assert payload["dataset_type"] == "intermediate_anchors_z35"
    inv = payload["invariants"]
    assert inv["canonical_anchors_intact"] == 86
    assert inv["total_satellites_z35"] == 1164
    assert inv["peripheral_satellites"] == 1116
    assert inv["central_satellites"] == 48
    assert inv["counts_by_z"] == {"Z3": 263, "Z4": 612, "Z5": 289}
    assert inv["counts_by_role"] == {"satellite": 1164, "intermediate_anchor": 0}
    assert inv["global_duplicates"] == 0
    assert inv["max_topo_l1_err"] <= 1e-6

    anchors_by_id = load_anchors_from_bassins(DEFAULT_BASSINS_JSON)
    canonical_norms = {normalize_lexical_term(n["label_fr"]) for n in anchors_by_id.values()}
    seen_norms: set[str] = set()
    for sat in payload["satellites"]:
        assert sat["role"] == "satellite"
        assert sat["role"] in VALID_ROLES
        assert sat["strata_z"] in (3, 4, 5)
        assert sat["lexical_audit_flag"] in LEXICAL_AUDIT_FLAGS
        assert sat["terme_fr_norm"] not in canonical_norms
        assert sat["terme_fr_norm"] not in seen_norms
        seen_norms.add(sat["terme_fr_norm"])

        if sat["is_central"]:
            assert sat["edge_anchors"] is None
            assert sat["edge_t"] is None
            assert sat["gradient_profile"]["epistemic_code"] == "A0"
            assert sat["gradient_profile"]["kinetic_code"] == "C0"
            assert sat["gradient_profile"]["structural_axis"] == "Axe central (A0C0)"
        else:
            ea = sat["edge_anchors"]
            assert isinstance(ea, list) and len(ea) == 2
            assert 0.0 < float(sat["edge_t"]) < 1.0
            a1 = anchors_by_id[ea[0]]["coord"]
            a2 = anchors_by_id[ea[1]]["coord"]
            assert abs(a1["x"] - a2["x"]) == 1 and abs(a1["y"] - a2["y"]) == 1
            gp = sat["gradient_profile"]
            assert gp["epistemic_code"] in ("A-", "A0", "A+")
            assert gp["kinetic_code"] in ("C+", "C0", "C-")

    assert len(seen_norms) == 1164
    serialized = json.dumps(payload, ensure_ascii=False)
    assert "Accommodation" not in serialized


def test_strict_predictive_kinetic_gradient_profile_semantics() -> None:
    # 1. Mobilisation aversive (Colère / Haine / Consternation) : X < 0, Y > 0 -> A- C+
    haine_gp = compute_gradient_profile(-3.0, 5.0)
    assert haine_gp["epistemic_code"] == "A-"
    assert haine_gp["kinetic_code"] == "C+"
    assert "Mobilisation" in haine_gp["kinetic_regime"]
    assert haine_gp["structural_axis"] == "Compensation primaire (A-C+)"

    # 2. Suspension agréable (Calme / Sérénité / Soulagement) : X > 0, Y < 0 -> A+ C-
    serenite_gp = compute_gradient_profile(3.0, -5.0)
    assert serenite_gp["epistemic_code"] == "A+"
    assert serenite_gp["kinetic_code"] == "C-"
    assert "Suspension" in serenite_gp["kinetic_regime"]
    assert serenite_gp["structural_axis"] == "Compensation secondaire (A+C-)"
    assert "Accommodation" not in serenite_gp["structural_axis"]

    # 3. Axes purs : Peur (X < 0, Y = 0) et Courage (X > 0, Y = 0)
    peur_gp = compute_gradient_profile(-2.0, 0.0)
    assert (peur_gp["epistemic_code"], peur_gp["kinetic_code"]) == ("A-", "C0")
    assert peur_gp["structural_axis"] == "Axe X (Épistémique)"

    courage_gp = compute_gradient_profile(2.0, 0.0)
    assert (courage_gp["epistemic_code"], courage_gp["kinetic_code"]) == ("A+", "C0")
    assert courage_gp["structural_axis"] == "Axe X (Épistémique)"

    # 4. Diagonale de congruence : Désir (X+Y+) et Dégoût (X-Y-)
    desir_gp = compute_gradient_profile(1.0, 1.0)
    assert desir_gp["structural_axis"] == "Congruence (A+C+ / A-C-)"
    assert "Double décharge" in desir_gp["regime_detail"]

    degout_gp = compute_gradient_profile(-1.0, -1.0)
    assert degout_gp["structural_axis"] == "Congruence (A+C+ / A-C-)"
    assert "Double charge" in degout_gp["regime_detail"]

    # 5. Vérifier sur les satellites réels d'ancres Haine, Consternation, Sérénité, Soulagement
    payload = json.loads(DEFAULT_INTERMEDIATE_OUT_JSON.read_text(encoding="utf-8"))
    by_norm = {s["terme_fr_norm"]: s for s in payload["satellites"]}
    assert by_norm["agressivité"]["gradient_profile"]["kinetic_code"] == "C+"
    assert by_norm["accablement vif"]["gradient_profile"]["kinetic_code"] == "C+"
    assert by_norm["apaisement"]["gradient_profile"]["kinetic_code"] == "C-"
    assert by_norm["accalmie"]["gradient_profile"]["kinetic_code"] == "C-"


def test_lexical_audit_flags_and_homologue_logging() -> None:
    assert classify_lexical_audit_flag("alacrité") == "valid_affective_noun"
    assert classify_lexical_audit_flag("sang-froid") == "compound_term"
    assert classify_lexical_audit_flag("lâcher prise") == "compound_term"
    assert classify_lexical_audit_flag("attention") == "non_affective_candidate"
    assert classify_lexical_audit_flag("arbitraire") == "non_affective_candidate"

    audit = json.loads(DEFAULT_LEXICAL_AUDIT_OUT_JSON.read_text(encoding="utf-8"))
    assert audit["schema_version"] == SCHEMA_VERSION
    assert audit["bijection_check"]["bijection_ok"] is True
    assert audit["bijection_check"]["canonical_anchors_count"] == 86
    assert audit["bijection_check"]["satellites_z35_count"] == 1164
    assert audit["bijection_check"]["duplicates_found"] == []

    summary = audit["summary"]
    assert summary["satellites_z35_audited"] == 1164
    assert summary["satellites_valid_affective_noun"] == 744
    assert summary["satellites_compound_term"] == 412
    assert summary["satellites_non_affective_candidate"] == 8
    assert summary["global_duplicate_count"] == 0

    audit_entries = {e["terme_fr_norm"]: e for e in audit["satellites_z35_audit"]}
    assert len(audit_entries) == 1164
    alac = audit_entries["alacrité"]
    assert alac["lexical_audit_flag"] == "valid_affective_noun"
    assert alac["involutive_homologue"] is not None
    assert len(alac["d4_homologues"]) >= 3


def test_symmetric_ti_td_r2_and_d4_orbit_propagation_and_overrides_roundtrip() -> None:
    anchors_by_id = load_anchors_from_bassins(DEFAULT_BASSINS_JSON)
    base_data = build_unified_intermediate_anchors_dataset(
        bassins_json=DEFAULT_BASSINS_JSON,
        d4_atlas_json=DEFAULT_D4_ATLAS_JSON,
    )
    by_norm = {s["terme_fr_norm"]: s for s in base_data["satellites"]}

    # 1. Propagation involutive exacte Ti : (-y, -x) sur NE/SW
    ti_sat = next(s for s in base_data["satellites"] if s["involutive_operator"] == "Ti")
    updated_ti = propagate_satellite_update(
        by_norm,
        ti_sat["terme_fr_norm"],
        anchors_by_id,
        role="intermediate_anchor",
        x_calib=round(float(ti_sat["coords_topo"]["x"]) + 0.15, 4),
        y_calib=round(float(ti_sat["coords_topo"]["y"]) - 0.15, 4),
        propagate_involutive=True,
        propagate_d4=False,
    )
    inv_norm = ti_sat["involutive_partner_norm"]
    assert set(updated_ti) == {ti_sat["terme_fr_norm"], inv_norm}
    assert by_norm[ti_sat["terme_fr_norm"]]["role"] == "intermediate_anchor"
    assert by_norm[inv_norm]["role"] == "intermediate_anchor"
    assert by_norm[inv_norm]["coords_calib"]["x"] == pytest.approx(-by_norm[ti_sat["terme_fr_norm"]]["coords_calib"]["y"], abs=1e-4)
    assert by_norm[inv_norm]["coords_calib"]["y"] == pytest.approx(-by_norm[ti_sat["terme_fr_norm"]]["coords_calib"]["x"], abs=1e-4)

    # 2. Propagation involutive exacte Td : (y, x) sur NW/SE
    td_sat = next(s for s in base_data["satellites"] if s["involutive_operator"] == "Td")
    updated_td = propagate_satellite_update(
        by_norm,
        td_sat["terme_fr_norm"],
        anchors_by_id,
        role="intermediate_anchor",
        x_calib=round(float(td_sat["coords_topo"]["x"]) - 0.10, 4),
        y_calib=round(float(td_sat["coords_topo"]["y"]) + 0.10, 4),
        propagate_involutive=True,
        propagate_d4=False,
    )
    td_inv = td_sat["involutive_partner_norm"]
    assert set(updated_td) == {td_sat["terme_fr_norm"], td_inv}
    assert by_norm[td_inv]["coords_calib"]["x"] == pytest.approx(by_norm[td_sat["terme_fr_norm"]]["coords_calib"]["y"], abs=1e-4)
    assert by_norm[td_inv]["coords_calib"]["y"] == pytest.approx(by_norm[td_sat["terme_fr_norm"]]["coords_calib"]["x"], abs=1e-4)

    # 2bis. Propagation involutive exacte r2 : (-x, -y) sur axes
    r2_sat = next(s for s in base_data["satellites"] if s["involutive_operator"] == "r2")
    updated_r2 = propagate_satellite_update(
        by_norm,
        r2_sat["terme_fr_norm"],
        anchors_by_id,
        role="intermediate_anchor",
        x_calib=round(float(r2_sat["coords_topo"]["x"]) + 0.20, 4),
        y_calib=round(float(r2_sat["coords_topo"]["y"]) + 0.05, 4),
        propagate_involutive=True,
        propagate_d4=False,
    )
    r2_inv = r2_sat["involutive_partner_norm"]
    assert set(updated_r2) == {r2_sat["terme_fr_norm"], r2_inv}
    assert by_norm[r2_inv]["coords_calib"]["x"] == pytest.approx(-by_norm[r2_sat["terme_fr_norm"]]["coords_calib"]["x"], abs=1e-4)
    assert by_norm[r2_inv]["coords_calib"]["y"] == pytest.approx(-by_norm[r2_sat["terme_fr_norm"]]["coords_calib"]["y"], abs=1e-4)

    # 3. Propagation complète orbite D4 + changement d'arête (A <-> A_prev / A_next)
    nw_sat = next(s for s in base_data["satellites"] if s["edge"] == "NW" and not s["is_central"])
    topo = build_perimeter_topology(anchors_by_id, strata=(3, 4, 5))
    nb = topo["neighbors_by_anchor"][str(nw_sat["ancre_86_id"])]
    other_nb = nb["prev_id"] if nb["prev_id"] not in nw_sat["edge_anchors"] else nb["next_id"]
    updated_d4 = propagate_satellite_update(
        by_norm,
        nw_sat["terme_fr_norm"],
        anchors_by_id,
        role="intermediate_anchor",
        edge_anchors=[nw_sat["ancre_86_id"], other_nb],
        edge_t=0.35,
        propagate_involutive=True,
        propagate_d4=True,
    )
    assert len(updated_d4) in (4, 8)
    for tn in updated_d4:
        assert by_norm[tn]["role"] == "intermediate_anchor"
        assert by_norm[tn]["edge_t"] == pytest.approx(0.35, abs=1e-2)

    # 4. Recalibration unitaire & interdiction de modifier une ancre canonique
    rec_one = recalibrate_satellite(nw_sat, -1.5, 2.5, anchors_by_id=anchors_by_id, role="intermediate_anchor")
    assert rec_one["role"] == "intermediate_anchor"
    assert rec_one["gradient_profile"]["epistemic_code"] == "A-"
    assert rec_one["gradient_profile"]["kinetic_code"] == "C+"

    with pytest.raises(ValueError, match="Altération interdite"):
        apply_satellite_calibration_overrides(
            base_data["satellites"],
            {"joie": {"role": "intermediate_anchor"}},
            anchors_by_id,
            canonical_anchors={normalize_lexical_term(n["label_fr"]) for n in anchors_by_id.values()},
        )


def test_cli_build_determinism_and_calibration_overrides_roundtrip(tmp_path: Path) -> None:
    out_j1 = tmp_path / "interm_1.json"
    out_j2 = tmp_path / "interm_2.json"
    out_c1 = tmp_path / "interm_1.csv"
    out_c2 = tmp_path / "interm_2.csv"
    out_a1 = tmp_path / "audit_1.json"
    out_a2 = tmp_path / "audit_2.json"

    r1 = build_and_export_intermediate_anchors(
        json_output=out_j1, csv_output=out_c1, audit_output=out_a1, require_inputs=True
    )
    r2 = build_and_export_intermediate_anchors(
        json_output=out_j2, csv_output=out_c2, audit_output=out_a2, require_inputs=True
    )
    assert r1 is not None and r2 is not None
    assert hashlib.sha256(out_j1.read_bytes()).hexdigest() == hashlib.sha256(out_j2.read_bytes()).hexdigest()
    assert hashlib.sha256(out_c1.read_bytes()).hexdigest() == hashlib.sha256(out_c2.read_bytes()).hexdigest()
    assert hashlib.sha256(out_a1.read_bytes()).hexdigest() == hashlib.sha256(out_a2.read_bytes()).hexdigest()

    # Roundtrip avec overrides exportés
    ov_file = tmp_path / "calibrated_overrides.json"
    ov_file.write_text(
        json.dumps(
            {
                "satellites": [
                    {
                        "terme_fr_norm": "alacrité",
                        "role": "intermediate_anchor",
                        "coords_calib": {"x": 1.35, "y": 2.65, "z": 3},
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    out_ov = tmp_path / "interm_ov.json"
    out_ov_csv = tmp_path / "interm_ov.csv"
    out_ov_aud = tmp_path / "audit_ov.json"
    res_ov = build_and_export_intermediate_anchors(
        json_output=out_ov,
        csv_output=out_ov_csv,
        audit_output=out_ov_aud,
        calibration_overrides_json=ov_file,
        require_inputs=True,
    )
    assert res_ov is not None
    ov_data = json.loads(out_ov.read_text(encoding="utf-8"))
    assert ov_data["invariants"]["counts_by_role"]["intermediate_anchor"] == 1
    assert ov_data["invariants"]["n_recalibrated"] == 1
    alac = next(s for s in ov_data["satellites"] if s["terme_fr_norm"] == "alacrité")
    assert alac["role"] == "intermediate_anchor"
    assert alac["coords_calib"] == {"x": 1.35, "y": 2.65, "z": 3}

    with DEFAULT_CSV_OUT.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    assert len(rows) == 1164
    assert all(r["role"] == "satellite" for r in rows)


NODE_PROBE_UNIFIED = r"""
import fs from "node:fs";
import vm from "node:vm";

const html = fs.readFileSync(process.argv[2], "utf8");
const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)];
const src = scripts[scripts.length - 1][1];

const cl = () => ({ add(){}, remove(){}, toggle(){}, contains(){ return false; } });
const mk = (id) => ({
  id, value: id === "z-spacing-slider" ? "1.7" : "ALL", checked: false, disabled: false,
  innerHTML: "", textContent: "", style: {}, dataset: {}, classList: cl(),
  setAttribute(){}, addEventListener(){}, setPointerCapture(){}, scrollIntoView(){},
  setSelectionRange(){}, focus(){}, closest(){ return null; },
  getBoundingClientRect(){ return { left: 0, top: 0, width: 900, height: 700 }; },
  querySelectorAll(){ return []; }, querySelector(){ return null; }
});
const els = {};
const doc = {
  body: { classList: cl() },
  getElementById: (id) => (els[id] ||= mk(id)),
  querySelectorAll: () => [],
  querySelector: () => null,
  addEventListener() {}
};

const ctx = vm.createContext({
  document: doc,
  CSS: { escape: (s) => String(s) },
  requestAnimationFrame: (f) => f(),
  console, Math, Number, String, Array, Object, Set, Map, Boolean, JSON
});

vm.runInContext(
  src + "\n;globalThis.__U__ = { state, SAT_CALIB_BY_NORM, SAT_CALIB_LIST, PERIMETER_TOPOLOGY, computeGradientProfileJs, getVisibleTerms, selectTerm, togglePromoteSatellite, assignSatelliteEdge, setSatelliteCalibration, resetSatelliteCalibration, resetAllSatelliteCalibrations, buildCalibratedSatellitesPayload, buildCalibratedSatellitesCsv, renderAll, renderDrawer };",
  ctx
);

const api = ctx.__U__;
const res = {};

// 1. Vérifier chargement unifié (1164 satellites, 0 sous-ancres dyadiques)
res.satCount = api.SAT_CALIB_LIST.length;
res.simpleCount = api.SAT_CALIB_LIST.filter((s) => s.lexical_audit_flag === "valid_affective_noun").length;
res.hasLegacyUiText = html.includes("Sous-ancres dyadiques") || /data-view=|>Sous-ancres/.test(html);
res.hasUnifiedLayerBtn = html.includes('data-stmap="INTERMEDIATE_ANCHOR"');

// 2. Filtre rapide "Noms communs simples uniquement"
api.state.viewMode = "d4_balanced";
api.state.zFilter = "4";
api.state.simpleNounsOnly = true;
const visZ4Simple = api.getVisibleTerms();
res.z4SimpleOnlyNonAnchorsValid = visZ4Simple
  .filter((t) => !t.isAnchor)
  .every((t) => api.SAT_CALIB_BY_NORM[t.terme_fr_norm]?.lexical_audit_flag === "valid_affective_noun");
api.state.simpleNounsOnly = false;

// 3. Test sémantique stricte Agressivité / Haine (C+) & Apaisement / Sérénité (C-)
res.haineKinetic = api.SAT_CALIB_BY_NORM["agressivité"]?.gradient_profile?.kinetic_code || null;
res.sereniteKinetic = api.SAT_CALIB_BY_NORM["apaisement"]?.gradient_profile?.kinetic_code || null;

// 4. Promotion avec propagation Ti puis orbite D4 sur Z3, Z4, Z5 (2D & 3D)
const z3Sat = api.SAT_CALIB_BY_NORM["alacrité"];
const z4Sat = api.SAT_CALIB_LIST.find((s) => s.strata_z === 4 && !s.is_central && Object.keys(s.d4_homologue_ops || {}).length >= 4);
const z5Sat = api.SAT_CALIB_LIST.find((s) => s.strata_z === 5 && !s.is_central && s.involutive_partner_norm);

const promotedTi = api.togglePromoteSatellite(z3Sat.terme_fr_norm, { propagateTi: true, propagateD4: false });
res.z3PromotedTiCount = promotedTi.length;
res.z3PartnerPromoted = api.SAT_CALIB_BY_NORM[z3Sat.involutive_partner_norm]?.role === "intermediate_anchor";

const promotedD4 = api.togglePromoteSatellite(z4Sat.terme_fr_norm, { propagateTi: true, propagateD4: true });
res.z4PromotedD4Count = promotedD4.length;

// 5. Changement d'arête et recalibration pas 0.05 + vecteur + projection Ti dynamique
const z5Nb = api.PERIMETER_TOPOLOGY.neighbors_by_anchor[String(z5Sat.ancre_86_id)];
const otherNb = z5Nb.prev_id === z5Sat.edge_anchors[1] ? z5Nb.next_id : z5Nb.prev_id;
api.assignSatelliteEdge(z5Sat.terme_fr_norm, otherNb, { propagateTi: true, propagateD4: false });
res.z5EdgeChanged = z5Sat.edge_anchors.includes(otherNb);

api.setSatelliteCalibration(z3Sat.terme_fr_norm, z3Sat.coords_topo.x + 0.25, z3Sat.coords_topo.y - 0.15, {
  propagateTi: true, propagateD4: false, autoSwitchMode: true
});
res.z3MovedDx = z3Sat.calibration_delta.dx;
res.z3MovedDy = z3Sat.calibration_delta.dy;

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
function countCollisions(ls) {
  let n = 0;
  for (let i = 0; i < ls.length; i++) {
    for (let j = i + 1; j < ls.length; j++) {
      const a = ls[i].box, b = ls[j].box;
      if (!(a.x2 <= b.x1 + 2 || a.x1 >= b.x2 - 2 || a.y2 <= b.y1 + 2 || a.y1 >= b.y2 - 2)) n++;
    }
  }
  return n;
}

api.selectTerm(z3Sat.terme_fr_norm, z3Sat.ancre_86_id);
api.state.showDynamicTiProjection = true;
api.state.showRecalibVectors = true;
api.state.zFilter = "3";
api.state.projection = "crown2d";
api.renderAll();
res.z3DrawerHtml = els["drawer-body"].innerHTML;
res.z3Svg2d = els["grid-svg"].innerHTML;
res.z3Collisions2d = countCollisions(labels(res.z3Svg2d));

api.state.zFilter = "4";
api.state.projection = "crown2d";
api.renderAll();
res.z4Collisions2d = countCollisions(labels(els["grid-svg"].innerHTML));

api.state.zFilter = "5";
api.state.projection = "crown2d";
api.renderAll();
res.z5Collisions2d = countCollisions(labels(els["grid-svg"].innerHTML));

api.state.projection = "crown3d";
api.state.zFilter = "all";
api.renderAll();
res.allSvg3d = els["grid-svg"].innerHTML;
res.allCollisions3d = countCollisions(labels(res.allSvg3d));

// Export JSON + CSV calibrés
const exportedPayload = api.buildCalibratedSatellitesPayload();
res.exportedJson = exportedPayload;
res.exportedCsv = api.buildCalibratedSatellitesCsv();

// 5bis. Libellés des satellites sur les arêtes (anti-collision, zoom & noms communs simples)
res.defaultEdgeSatCount = (res.z3Svg2d.match(/class="edge-sat-label"/g) || []).length;
api.state.showEdgeSatLabels = true;
api.state.highlightedTermNorm = null;

api.state.projection = "crown2d";
api.state.zFilter = "3";
api.state.cam.zoom = 1.0;
api.renderAll();
const edgeZ3Svg = els["grid-svg"].innerHTML;
res.edgeZ3Count = (edgeZ3Svg.match(/class="edge-sat-label"/g) || []).length;
res.edgeZ3Collisions = countCollisions(labels(edgeZ3Svg));

api.state.zFilter = "4";
api.state.cam.zoom = 1.0;
api.renderAll();
const edgeZ4Zoom1Svg = els["grid-svg"].innerHTML;
res.edgeZ4Zoom1Count = (edgeZ4Zoom1Svg.match(/class="edge-sat-label"/g) || []).length;
res.edgeZ4Zoom1Edges = [...new Set([...edgeZ4Zoom1Svg.matchAll(/class="edge-sat-label"[^>]*data-edge="([^"]+)"/g)].map((m) => m[1]))].sort();
res.edgeZ4Zoom1Collisions = countCollisions(labels(edgeZ4Zoom1Svg));

api.state.cam.zoom = 2.4;
api.renderAll();
const edgeZ4Zoom24Svg = els["grid-svg"].innerHTML;
res.edgeZ4Zoom24Count = (edgeZ4Zoom24Svg.match(/class="edge-sat-label"/g) || []).length;
res.edgeZ4Zoom24Collisions = countCollisions(labels(edgeZ4Zoom24Svg));

api.state.simpleNounsOnly = true;
api.renderAll();
const edgeZ4SimpleSvg = els["grid-svg"].innerHTML;
const edgeZ4SimpleNorms = [...edgeZ4SimpleSvg.matchAll(/class="edge-sat-label"\s+data-term-norm="([^"]+)"/g)].map((m) => m[1]);
res.edgeZ4SimpleCount = edgeZ4SimpleNorms.length;
res.edgeZ4SimpleAllValid = edgeZ4SimpleNorms.every((tn) => api.SAT_CALIB_BY_NORM[tn]?.lexical_audit_flag === "valid_affective_noun");
res.edgeZ4SimpleCollisions = countCollisions(labels(edgeZ4SimpleSvg));
api.state.simpleNounsOnly = false;

api.state.zFilter = "5";
api.state.cam.zoom = 1.5;
api.renderAll();
const edgeZ5Svg = els["grid-svg"].innerHTML;
res.edgeZ5Count = (edgeZ5Svg.match(/class="edge-sat-label"/g) || []).length;
res.edgeZ5Collisions = countCollisions(labels(edgeZ5Svg));

api.state.projection = "crown3d";
api.state.zFilter = "all";
api.state.cam.zoom = 1.0;
api.renderAll();
const edge3dSvg = els["grid-svg"].innerHTML;
res.edge3dCount = (edge3dSvg.match(/class="edge-sat-label"/g) || []).length;
res.edge3dCollisions = countCollisions(labels(edge3dSvg));

api.state.showEdgeSatLabels = false;
api.state.cam.zoom = 1.0;

// 6. Toggle Topologique vs Calibré et réinitialisation
api.state.calibPosMode = "topological";
api.renderAll();
res.topoSvg3d = els["grid-svg"].innerHTML;

api.resetAllSatelliteCalibrations();
res.afterResetShift = api.SAT_CALIB_BY_NORM[z3Sat.terme_fr_norm].calibration_delta.l1_shift;

console.log(JSON.stringify(res));
"""


def test_viewer_unified_intermediate_anchors_2d_3d_z35_node_probe(tmp_path: Path) -> None:
    viewer_out = tmp_path / "viewer_unified.html"
    assert build_base86_viewer_html(html_output=viewer_out, require_inputs=True) is not None
    probe = tmp_path / "probe_unified.mjs"
    probe.write_text(NODE_PROBE_UNIFIED, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(probe), str(viewer_out)],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert proc.returncode == 0, proc.stderr
    res = json.loads(proc.stdout)

    assert res["satCount"] == 1164
    assert res["simpleCount"] == 744
    assert res["hasUnifiedLayerBtn"] is True
    assert res["z4SimpleOnlyNonAnchorsValid"] is True
    assert res["haineKinetic"] == "C+"
    assert res["sereniteKinetic"] == "C-"

    assert res["z3PromotedTiCount"] == 2
    assert res["z3PartnerPromoted"] is True
    assert res["z4PromotedD4Count"] in (4, 8)
    assert res["z5EdgeChanged"] is True
    assert res["z3MovedDx"] == pytest.approx(0.25, abs=1e-4)
    assert res["z3MovedDy"] == pytest.approx(-0.15, abs=1e-4)
    assert res["afterResetShift"] == 0.0

    assert res["z3Collisions2d"] == 0
    assert res["z4Collisions2d"] == 0
    assert res["z5Collisions2d"] == 0
    assert res["allCollisions3d"] == 0

    # Rendu 2D Z3 & 3D global : marqueurs promus, vecteurs de recalibration et cible Ti dynamique
    assert 'data-role="intermediate_anchor"' in res["z3Svg2d"]
    assert 'class="recalib-vector"' in res["z3Svg2d"]
    assert 'class="ti-ghost-marker"' in res["z3Svg2d"]
    assert 'data-role="intermediate_anchor"' in res["allSvg3d"]
    assert 'class="recalib-vector"' in res["allSvg3d"]

    # Panneau latéral de promotion et calibration
    drawer = res["z3DrawerHtml"]
    assert 'id="sat-calibration-panel"' in drawer
    assert 'id="sat-gradient-profile-box"' in drawer
    assert 'id="sat-toggle-promote-btn"' in drawer
    assert 'id="sat-chk-propagate-ti"' in drawer
    assert 'id="sat-chk-propagate-d4"' in drawer
    assert 'id="sat-edge-selector"' in drawer
    assert 'id="sat-slider-x"' in drawer and 'id="sat-slider-y"' in drawer
    assert 'id="sat-export-json-btn"' in drawer
    assert "Accommodation" not in drawer

    # Export JSON & CSV réimportables par Python
    exp = res["exportedJson"]
    assert exp["dataset_type"] == "intermediate_anchors_z35_calibrated"
    assert exp["invariants"]["n_promoted"] >= 4
    assert exp["invariants"]["n_recalibrated"] >= 2
    assert "terme_fr_norm" in res["exportedCsv"]
    assert "alacrité" in res["exportedCsv"]

    anchors_by_id = load_anchors_from_bassins(DEFAULT_BASSINS_JSON)
    base_data = build_unified_intermediate_anchors_dataset(
        bassins_json=DEFAULT_BASSINS_JSON,
        d4_atlas_json=DEFAULT_D4_ATLAS_JSON,
    )
    overrides = {s["terme_fr_norm"]: s for s in exp["satellites"]}
    reimported = apply_satellite_calibration_overrides(
        base_data["satellites"],
        overrides,
        anchors_by_id,
    )
    re_alac = next(s for s in reimported if s["terme_fr_norm"] == "alacrité")
    assert re_alac["role"] == "intermediate_anchor"
    assert re_alac["calibration_delta"]["dx"] == pytest.approx(0.25, abs=1e-4)
    assert re_alac["calibration_delta"]["dy"] == pytest.approx(-0.15, abs=1e-4)

    # Contrôle sans erreur des titres/visibilité + option Libellés des satellites sur les arêtes
    html_text = viewer_out.read_text(encoding="utf-8")
    assert "Ancres intermédiaires (Z3–Z5)" in html_text
    assert "Sous-ancres dyadiques" not in html_text
    assert 'id="chk-edge-sat-labels"' in html_text
    assert "Libellés des satellites sur les arêtes (anti-collision)" in html_text
    assert re.search(r"<title>[^<]+</title>", html_text)

    assert res["defaultEdgeSatCount"] == 0
    assert res["edgeZ3Count"] > 0 and res["edgeZ3Collisions"] == 0
    assert res["edgeZ4Zoom1Count"] > 0 and res["edgeZ4Zoom1Collisions"] == 0
    assert res["edgeZ4Zoom1Edges"] == ["NE", "NW", "SE", "SW"]
    assert res["edgeZ4Zoom24Count"] > res["edgeZ4Zoom1Count"]
    assert res["edgeZ4Zoom24Collisions"] == 0
    assert res["edgeZ4SimpleCount"] > 0
    assert res["edgeZ4SimpleAllValid"] is True
    assert res["edgeZ4SimpleCollisions"] == 0
    assert res["edgeZ5Count"] > 0 and res["edgeZ5Collisions"] == 0
    assert res["edge3dCount"] > 0 and res["edge3dCollisions"] == 0
