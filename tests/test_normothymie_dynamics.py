#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests bloquants — Micro-passe N2 : Module dynamique de normothymie,
simulateur génératif 4 profils et gabarit ESM.

Exécution stricte attendue :
  python -m pytest tests/test_normothymie_dynamics.py -v -W error
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.normothymie_metrics import (  # noqa: E402
    BASE86_VALID_COORDS,
    DEFAULT_BASE86_XLSX,
    NormothymieMetrics,
    compute_allostatic_dissipation,
    compute_axial_instability,
    compute_dynamic_barycenter,
    compute_hierarchical_inertia,
    compute_normothymie_indicators,
    compute_quadrant_flexibility,
    load_base86_anchors,
    map_esm_to_base86,
    normothymic_profile_summary,
    project_continuous_to_base86,
    validate_base86_point,
    validate_trajectory,
)
from scripts.simulate_normothymie_profiles import (  # noqa: E402
    DEFAULT_OUT_FIG,
    DEFAULT_OUT_JSON,
    DEFAULT_OUT_MD,
    PROFILES,
    main as sim_main,
    run_simulation,
    sanitize_for_json,
)

WIN_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[/\\]")
USER_LEAK_TOKEN = "dr" + "cab"
RADIAL_TOKENS = ("A_ring", "beta_EI", "ei_regime")
ESM_TEMPLATE_PATH = REPO_ROOT / "data" / "templates" / "esm_normothymie_template.csv"
ESM_PROTOCOL_PATH = REPO_ROOT / "docs" / "protocole_esm_base86.md"
MESH_K1_JSON = REPO_ROOT / "config" / "normothymic_mesh_k1.json"


def _read_png_dpi(png_path: Path) -> tuple[float, float] | None:
    raw = png_path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    while pos < len(raw):
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        data = raw[pos + 8 : pos + 8 + length]
        if ctype == b"pHYs":
            ppux, ppuy, unit = struct.unpack(">IIB", data)
            if unit == 1:
                return ppux * 0.0254, ppuy * 0.0254
        pos += 12 + length
    return None


@pytest.fixture(scope="module")
def sim_outputs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    out_dir = tmp_path_factory.mktemp("normothymie_sim")
    out_json = out_dir / "simulation_normothymie_4profils.json"
    out_md = out_dir / "simulation_normothymie_4profils.md"
    out_fig = out_dir / "simulation_normothymie_4profils.png"
    payload = run_simulation(
        out_json=out_json,
        out_md=out_md,
        out_fig=out_fig,
        write_outputs=True,
    )
    assert payload is not None
    return {
        "payload": json.loads(out_json.read_text(encoding="utf-8")),
        "out_json": out_json,
        "out_md": out_md,
        "out_fig": out_fig,
    }


@pytest.fixture(scope="module")
def sim_payload(sim_outputs: dict[str, Any]) -> dict[str, Any]:
    return sim_outputs["payload"]


def test_base86_geometry_validation_and_k1_compatibility() -> None:
    anchors = load_base86_anchors(DEFAULT_BASE86_XLSX)
    assert len(anchors["by_coord"]) == 86
    assert set(anchors["by_coord"].keys()) == BASE86_VALID_COORDS

    for x, y, z in BASE86_VALID_COORDS:
        assert validate_base86_point(x, y, z) == (x, y, z)
        assert project_continuous_to_base86(float(x), float(y), z) == (x, y, z)

    for bad in ((1, 0, 0), (1, 0, 1), (1, 0, 2), (2, 1, 2), (0, 0, 6), (0, 0, -1), (True, 0, 0)):
        with pytest.raises(ValueError):
            validate_base86_point(*bad)

    with pytest.raises(ValueError):
        validate_trajectory([])
    with pytest.raises(ValueError):
        validate_trajectory([(2, 0, 0, 0), (1, 0, 0, 1)])

    if MESH_K1_JSON.is_file():
        mesh = json.loads(MESH_K1_JSON.read_text(encoding="utf-8"))
        for pair in mesh["paires_satellites"]:
            for key in ("satellite_a", "satellite_b"):
                s = pair[key]
                validate_base86_point(s["px"], s["py"], s["pz"], allow_k1_mesh=True)


def test_five_indicators_analytical_and_bootstrap() -> None:
    # 1. Trajectoire parfaitement symétrique sur les 4 quadrants de Z=2
    traj_balanced = [
        (0, 0, 0, 0),
        (1, 0, 0, 1),
        (2, 0, 0, 2),
        (3, 1, 1, 2),    # Q1
        (4, -1, 1, 2),   # Q2
        (5, -1, -1, 2),  # Q3
        (6, 1, -1, 2),   # Q4
        (7, 1, 1, 2),    # Q1
        (8, -1, 1, 2),   # Q2
        (9, 1, -1, 2),   # Q4 (Q2 -> Q4)
        (10, 0, 0, 2),
        (11, 0, 0, 0),
    ]
    b1 = compute_dynamic_barycenter(traj_balanced)
    assert abs(b1["mean_X_norm"] - 1.0 / 24.0) < 1e-12  # 1/2 extra Q1 vs balanced? let's check exact sum
    # Check exact barycenter on strict 4-point cycle
    cycle_4 = [(0, 1, 1, 2), (1, -1, 1, 2), (2, -1, -1, 2), (3, 1, -1, 2)]
    b1_c = compute_dynamic_barycenter(cycle_4)
    assert b1_c["mean_X"] == 0.0 and b1_c["mean_Y"] == 0.0 and b1_c["d_origin"] == 0.0

    b2 = compute_quadrant_flexibility(cycle_4)
    assert abs(b2["H_quad"] - 1.0) < 1e-12

    b2_switch = compute_quadrant_flexibility(traj_balanced)
    assert b2_switch["taux_transitions_Q2_Q4"] > 0.0

    # 2. Excursion allostatique canonique Z >= 3 -> (0,0,Z) -> (0,0,2) -> (0,0,0)
    traj_exc = [
        (0, 0, 0, 0),
        (1, 0, 0, 1),
        (2, 0, 0, 2),
        (3, 0, 0, 3),
        (4, -2, 2, 3),
        (5, 0, 0, 3),
        (6, 0, 0, 2),
        (7, 0, 0, 0),
    ]
    b3 = compute_allostatic_dissipation(traj_exc)
    assert b3["n_excursions"] == 1
    assert b3["n_resolved"] == 1
    assert b3["tau_dissipation"] == 4.0
    assert b3["taux_resorption_complete"] == 1.0
    assert b3["taux_dissipation_graduelle_canonique"] == 1.0

    # 3. Inertie hiérarchique Z3 < Z4 < Z5 sans verrouillage
    traj_hier = (
        [(0, 0, 0, 0), (1, 0, 0, 2)]
        + [(t, 2, 2, 3) for t in range(2, 4)]     # 2 pas Z3
        + [(t, 3, 3, 4) for t in range(4, 7)]     # 3 pas Z4
        + [(t, 4, 4, 5) for t in range(7, 11)]    # 4 pas Z5
        + [(t, 0, 0, 2) for t in range(11, 20)]   # pad pour taux_verrouillage < 0.25
    )
    b4 = compute_hierarchical_inertia(traj_hier)
    assert b4["sejour_par_Z"][3] == 2.0
    assert b4["sejour_par_Z"][4] == 3.0
    assert b4["sejour_par_Z"][5] == 4.0
    assert b4["gradient_hierarchique_strict"] is True
    assert b4["gradient_hierarchique_valide"] is True

    # 4. Dynamique axiale -> diagonale
    traj_ax_instab = [
        (0, -2, 0, 2), (1, -1, 1, 2),
        (2, 0, -2, 2), (3, -1, -1, 2),
        (4, -2, 0, 2), (5, -1, -1, 2),
    ]
    b5 = compute_axial_instability(traj_ax_instab)
    assert b5["median_residence_axial"] == 1.0
    assert b5["axial_instability_index"] > 1.0

    # 5. Trajectoire dégénérée constante (zéro warning)
    const_traj = [(t, 0, 0, 0) for t in range(12)]
    summary_const = normothymic_profile_summary(const_traj, n_bootstrap=40, seed=42)
    assert summary_const["vecteur_5_indicateurs"]["1_barycentre_derive"]["d_origin"] == 0.0
    assert summary_const["vecteur_5_indicateurs"]["2_flexibilite_quadrantale"]["H_quad"] == 0.0
    assert summary_const["vecteur_5_indicateurs"]["4_inertie_hierarchique"]["r1_Z"] is None

    # 6. Façade NormothymieMetrics + déterminisme bootstrap + absence de score diagnostique
    metrics = NormothymieMetrics(n_bootstrap=60, seed=42)
    s1 = metrics.summary(traj_balanced)
    s2 = metrics.summary(traj_balanced)
    assert s1 == s2
    assert "ne constituent pas un instrument diagnostique" in s1["avertissement_heuristique"]
    dumped = json.dumps(s1, ensure_ascii=False).lower()
    assert "score_diagnostique" not in dumped
    assert "diagnostic_label" not in dumped


def test_simulation_100pct_l1_validity_and_target_basins(sim_payload: dict[str, Any]) -> None:
    assert sim_payload["meta"]["l1_valid_pct"] == 100.0
    assert sim_payload["meta"]["total_steps_simulated"] == 80000
    assert sim_payload["meta"]["seed"] == 42

    profs = sim_payload["profiles"]
    assert set(profs.keys()) == {p.code for p in PROFILES}

    top_b = {a["terme_fr"] for a in profs["B_depressif_simule"]["top_ancres_visitees"]}
    assert {"Désintérêt", "Fermeture", "Pessimisme", "Désespoir"}.issubset(top_b)

    top_c = {a["terme_fr"] for a in profs["C_anxieux_effraction"]["top_ancres_visitees"]}
    assert any(t in top_c for t in ("Vulnérabilité", "Insécurité", "Méfiance", "Impuissance"))


def test_simulation_statistical_separation_and_hierarchy(sim_payload: dict[str, Any]) -> None:
    profs = sim_payload["profiles"]
    tests = sim_payload["statistical_tests"]

    # Omnibus Kruskal-Wallis p < 0.001 sur les indicateurs clés
    for mk in (
        "d_origin",
        "H_quad",
        "tau_dissipation",
        "inertia_Z5",
        "axial_instability_index",
        "median_residence_axial",
        "freq_Q2",
        "freq_Q3",
    ):
        assert tests[mk]["kruskal_wallis"]["p"] < 0.001, f"KW non significatif sur {mk}"

    def med(pcode: str, metric: str) -> float:
        return float(profs[pcode]["metrics"][metric]["median"])

    # Séparations directionnelles p < 0.001 vs Profil A (Normothymie)
    # H_quad: A > B, C, D
    for other, cmp_key in (
        ("B_depressif_simule", "B_vs_A"),
        ("C_anxieux_effraction", "C_vs_A"),
        ("D_verrouillage_gradient", "D_vs_A"),
    ):
        assert med("A_normothymie", "H_quad") > med(other, "H_quad")
        assert tests["H_quad"]["pairwise_mann_whitney"][cmp_key]["p"] < 0.001

        assert med("A_normothymie", "d_origin") < med(other, "d_origin")
        assert tests["d_origin"]["pairwise_mann_whitney"][cmp_key]["p"] < 0.001

        assert med("A_normothymie", "tau_dissipation") < med(other, "tau_dissipation")
        assert tests["tau_dissipation"]["pairwise_mann_whitney"][cmp_key]["p"] < 0.001

    # inertia_Z5: A < C < B
    assert med("A_normothymie", "inertia_Z5") < med("C_anxieux_effraction", "inertia_Z5")
    assert med("C_anxieux_effraction", "inertia_Z5") < med("B_depressif_simule", "inertia_Z5")
    assert tests["inertia_Z5"]["pairwise_mann_whitney"]["B_vs_A"]["p"] < 0.001
    assert tests["inertia_Z5"]["pairwise_mann_whitney"]["C_vs_A"]["p"] < 0.001
    assert tests["inertia_Z5"]["pairwise_mann_whitney"]["B_vs_C"]["p"] < 0.001

    # Profil D verrouillage axial: axial_instability_index(A) > D et residence_axiale(D) > A
    assert med("A_normothymie", "axial_instability_index") > med("D_verrouillage_gradient", "axial_instability_index")
    assert tests["axial_instability_index"]["pairwise_mann_whitney"]["D_vs_A"]["p"] < 0.001
    assert med("D_verrouillage_gradient", "median_residence_axial") > med("A_normothymie", "median_residence_axial")
    assert tests["median_residence_axial"]["pairwise_mann_whitney"]["D_vs_A"]["p"] < 0.001

    # Spécificité des bassins: Q3 dominant en B, Q2 élevé en C
    assert med("B_depressif_simule", "freq_Q3") > med("A_normothymie", "freq_Q3")
    assert tests["freq_Q3"]["pairwise_mann_whitney"]["B_vs_A"]["p"] < 0.001
    assert med("C_anxieux_effraction", "freq_Q2") > med("A_normothymie", "freq_Q2")
    assert tests["freq_Q2"]["pairwise_mann_whitney"]["C_vs_A"]["p"] < 0.001

    # Progression hiérarchique attendue en Profil A sans verrouillage permanent
    assert med("A_normothymie", "sejour_Z3") < med("A_normothymie", "sejour_Z4") < med("A_normothymie", "sejour_Z5")
    assert med("A_normothymie", "taux_verrouillage_Z5") < 0.25


def test_simulation_strict_reproducibility_seed42() -> None:
    r1 = sanitize_for_json(run_simulation(n_trajectories=30, n_steps=50, seed=42, write_outputs=False))
    r2 = sanitize_for_json(run_simulation(n_trajectories=30, n_steps=50, seed=42, write_outputs=False))
    h1 = hashlib.sha256(json.dumps(r1, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    h2 = hashlib.sha256(json.dumps(r2, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    assert h1 == h2


def test_esm_template_and_pipeline_end_to_end() -> None:
    assert ESM_TEMPLATE_PATH.is_file()
    anchors = load_base86_anchors(DEFAULT_BASE86_XLSX)

    with ESM_TEMPLATE_PATH.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 35
    for r in rows:
        assert r["terme_choisi_base86"].strip().lower() in anchors["by_term_norm"]

    trajs, meta = map_esm_to_base86(ESM_TEMPLATE_PATH, return_metadata=True)
    assert "PART_EXEMPLE_01" in trajs
    traj = trajs["PART_EXEMPLE_01"]
    assert len(traj) == 35
    validate_trajectory(traj, allow_k1_mesh=False)

    pmeta = meta["participants"]["PART_EXEMPLE_01"]
    assert pmeta["n_non_saillant_X"] >= 1
    assert pmeta["n_non_saillant_Y"] >= 1
    assert pmeta["concordance_projection_terme"] == 1.0

    summary = normothymic_profile_summary(traj, n_bootstrap=100, seed=42)
    assert summary["n_steps"] == 35
    assert summary["vecteur_5_indicateurs"]["2_flexibilite_quadrantale"]["H_quad"] > 0.7

    # Contrôle signaux manqués (horizon_objet_Z = NA) et rejet hors plage
    with_missed = list(rows[:3]) + [{**rows[3], "horizon_objet_Z": "NA"}]
    traj_m, meta_m = map_esm_to_base86(with_missed, group_by_participant=False, return_metadata=True)
    assert len(traj_m) == 3
    assert meta_m["n_missed_signals"] == 1

    bad_rows = [{**rows[0], "controllabilite_Y_cont": "4.5"}]
    with pytest.raises(ValueError):
        map_esm_to_base86(bad_rows)


def test_deliverables_hygiene_and_non_diagnostic_governance(
    sim_outputs: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_json: Path = sim_outputs["out_json"]
    out_md: Path = sim_outputs["out_md"]
    out_fig: Path = sim_outputs["out_fig"]
    assert out_md.is_file()
    assert out_fig.is_file()
    assert ESM_PROTOCOL_PATH.is_file()

    dpi = _read_png_dpi(out_fig)
    assert dpi is not None
    assert abs(dpi[0] - 300.0) < 1.0 and abs(dpi[1] - 300.0) < 1.0

    for p in (out_md, out_json, ESM_TEMPLATE_PATH, ESM_PROTOCOL_PATH):
        txt = p.read_text(encoding="utf-8")
        assert not WIN_PATH_RE.search(txt), f"Chemin Windows détecté dans {p}"
        assert USER_LEAK_TOKEN not in txt.lower(), f"Identifiant utilisateur détecté dans {p}"
        for tok in RADIAL_TOKENS:
            assert tok not in txt, f"Jeton radial obsolète {tok} dans {p}"

    md_txt = out_md.read_text(encoding="utf-8")
    assert "ne constituent pas un instrument diagnostique" in md_txt
    proto_txt = ESM_PROTOCOL_PATH.read_text(encoding="utf-8")
    assert "ne constituent pas un instrument diagnostique" in proto_txt

    # Politique FAIR4RS [SKIP] si source absente
    absent = tmp_path / "absent.lean"
    rc0 = sim_main(["--canon86-source", str(absent)])
    assert rc0 == 0
    assert "[SKIP]" in capsys.readouterr().out
    rc1 = sim_main(["--canon86-source", str(absent), "--require-inputs"])
    assert rc1 == 1
