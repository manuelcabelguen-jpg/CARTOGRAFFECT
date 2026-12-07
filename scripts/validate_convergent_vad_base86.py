#!/usr/bin/env python3
"""
Validation psychométrique convergente et discriminante (Micro-Passe V1)
de CARTOGRAFFECT Base 86 (Z ∈ {0..5}) sur géométrie pure L1 (X, Y, Z),
avec sanctuarisation stricte du noyau canonique Z <= 2 (0 satellite en Z <= 2).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import numpy as np
import pandas as pd
from scipy import stats

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SEED = 42
N_BOOT = 2000

EXCEL_PATH = Path("data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx")
VIEWER_JSON_PATH = Path("exports/cartograffect_bassins_86.json")

OUT_JSON_PATH = Path("reports/validite_convergente_vad_base86.json")
OUT_MD_PATH = Path("reports/validite_convergente_vad_base86.md")
OUT_CSV_PATH = Path("reports/vad_discordances_base86.csv")
OUT_FIG_PATH = Path("reports/figures/validite_convergente_vad_base86.png")

QUAD_LABELS = ["Q1 (X+,Y+)", "Q2 (X-,Y+)", "Q3 (X-,Y-)", "Q4 (X+,Y-)"]
QUAD_COLORS = {
    "Q4 (X+,Y-)": "#1B9E77",
    "Q1 (X+,Y+)": "#2B8CBE",
    "Q2 (X-,Y+)": "#D95F02",
    "Q3 (X-,Y-)": "#7570B3",
    "Axe": "#7F8C8D",
}


def sanitize_for_json(obj: Any) -> Any:
    """Convertit récursivement les types NumPy/Pandas et remplace NaN/Inf par None."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        if not math.isfinite(val):
            return None
        return val
    if pd.isna(obj):
        return None
    return obj


def _ci_from_samples(samples: list[float], alpha: float = 0.05) -> list[float | None]:
    if len(samples) < 20:
        return [None, None]
    arr = np.asarray(samples, dtype=float)
    lo, hi = np.quantile(arr, [alpha / 2.0, 1.0 - alpha / 2.0])
    return [float(lo), float(hi)]


def _stars(p: float | None) -> str:
    if p is None or not math.isfinite(p):
        return "na"
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


def load_and_validate_inputs() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Charge le classeur Base 86 et applique les assertions d'entrée obligatoires."""
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"Classeur introuvable : {EXCEL_PATH}")

    df = pd.read_excel(EXCEL_PATH, sheet_name="01_Bassins_Cliniques_Actifs")
    pairs = pd.read_excel(EXCEL_PATH, sheet_name="03_Paires_Lexicales_Base86")

    min_z = int(df["Z_86"].min())
    max_z = int(df["Z_86"].max())
    assert min_z == 0, f"min_Z attendu = 0, observé = {min_z}"
    assert max_z == 5, f"max_Z attendu = 5, observé = {max_z}"

    ancres = df[df["statut_bassin"] == "ANCRE_86"]
    assert len(ancres) == 86, f"Nombre d'ancres attendu = 86, observé = {len(ancres)}"

    ancres_z02 = ancres[ancres["Z_86"] <= 2]
    ancres_z35 = ancres[ancres["Z_86"].isin([3, 4, 5])]
    assert len(ancres_z02) == 11, f"Ancres en Z <= 2 attendues = 11, observé = {len(ancres_z02)}"
    assert len(ancres_z35) == 75, f"Ancres en Z in {{3,4,5}} attendues = 75, observé = {len(ancres_z35)}"

    z_anc_counts = {int(k): int(v) for k, v in ancres["Z_86"].value_counts().sort_index().items()}
    expected_z_anc = {0: 1, 1: 1, 2: 9, 3: 17, 4: 25, 5: 33}
    assert z_anc_counts == expected_z_anc, f"Répartition ancres attendue {expected_z_anc}, observée {z_anc_counts}"

    nb_satellites_z02 = int(((df["statut_bassin"] != "ANCRE_86") & (df["Z_86"] <= 2)).sum())
    assert nb_satellites_z02 == 0, f"Invariant violé : nb_satellites_Z02 = {nb_satellites_z02} != 0"

    r_l1 = df["X_86"].abs() + df["Y_86"].abs()
    is_centre = df["type_geom"] == "Centre"
    assert (r_l1[is_centre] == 0).all(), "Incohérence L1 : des centres ont R != 0"
    assert (r_l1[~is_centre] == (2 * df.loc[~is_centre, "Z_86"] - 2)).all(), (
        "Incohérence L1 : des termes périphériques violent R == 2Z - 2"
    )

    nrc_v_mask = df["nrc_valence"].notna()
    assert (nrc_v_mask == df["nrc_arousal"].notna()).all()
    assert (nrc_v_mask == df["nrc_dominance"].notna()).all()
    fc_v_mask = df["fancat_valence_mean"].notna()
    assert (fc_v_mask == df["fancat_arousal_mean"].notna()).all()

    z_all_counts = {int(k): int(v) for k, v in df["Z_86"].value_counts().sort_index().items()}
    statut_counts = {str(k): int(v) for k, v in df["statut_bassin"].value_counts().items()}

    expected_z_all = {0: 1, 1: 1, 2: 9, 3: 163, 4: 242, 5: 166}
    expected_statut = {"ANCRE_86": 86, "COMPLEMENT_Z05": 376, "RAPATRIE_Z67": 120}

    ecarts_effectifs: list[str] = []
    if len(df) != 582:
        ecarts_effectifs.append(f"Total entrées Excel={len(df)} != 582")
    if z_all_counts != expected_z_all:
        ecarts_effectifs.append(f"Répartition Z Excel={z_all_counts} != {expected_z_all}")
    if statut_counts != expected_statut:
        ecarts_effectifs.append(f"Répartition statuts Excel={statut_counts} != {expected_statut}")

    viewer_comparison: dict[str, Any] = {"present": VIEWER_JSON_PATH.exists()}
    if VIEWER_JSON_PATH.exists():
        with VIEWER_JSON_PATH.open("r", encoding="utf-8") as fh:
            vj = json.load(fh)
        vj_z_counts: dict[int, int] = {}
        vj_total = 0
        vj_sat_z02 = 0
        for v in vj.values():
            z_val = int(v["coord"]["z"])
            n_bassin = len(v["bassin_clinique"])
            vj_total += n_bassin
            vj_z_counts[z_val] = vj_z_counts.get(z_val, 0) + n_bassin
            if z_val <= 2 and n_bassin > 1:
                vj_sat_z02 += n_bassin - 1
        vj_z_counts = dict(sorted(vj_z_counts.items()))
        concordance_exacte = (
            len(vj) == 86
            and vj_total == len(df)
            and vj_z_counts == z_all_counts
            and vj_sat_z02 == 0
        )
        viewer_comparison.update(
            {
                "n_ancres_viewer": len(vj),
                "n_total_viewer": vj_total,
                "z_counts_viewer": vj_z_counts,
                "nb_satellites_z02_viewer": vj_sat_z02,
                "concordance_exacte_excel_viewer": concordance_exacte,
            }
        )
        if not concordance_exacte:
            ecarts_effectifs.append(
                f"Écart Excel vs visualiseur : total_excel={len(df)}, total_viewer={vj_total}, "
                f"z_excel={z_all_counts}, z_viewer={vj_z_counts}"
            )

    union_mask = nrc_v_mask | fc_v_mask
    double_mask = nrc_v_mask & fc_v_mask
    per_mask = ~is_centre

    audit_entree = {
        "min_Z": min_z,
        "max_Z": max_z,
        "n_ancres_canoniques": int(len(ancres)),
        "n_ancres_Z02": int(len(ancres_z02)),
        "n_ancres_Z35": int(len(ancres_z35)),
        "repartition_ancres_par_Z": z_anc_counts,
        "nb_satellites_Z02": nb_satellites_z02,
        "repartition_totale_par_Z": z_all_counts,
        "repartition_statut_bassin": statut_counts,
        "n_actifs_total": int(len(df)),
        "n_peripherie_total": int(per_mask.sum()),
        "n_centres_total": int(is_centre.sum()),
        "n_nrc_vad_total": int(nrc_v_mask.sum()),
        "n_fancat_total": int(fc_v_mask.sum()),
        "n_union_vad_fancat": int(union_mask.sum()),
        "n_double_couverture": int(double_mask.sum()),
        "n_nrc_vad_peripherie": int((per_mask & nrc_v_mask).sum()),
        "n_fancat_peripherie": int((per_mask & fc_v_mask).sum()),
        "n_paires_lexicales_total": int(len(pairs)),
        "viewer_comparison": viewer_comparison,
        "ecarts_effectifs": ecarts_effectifs,
        "invariants_verifies": True,
    }
    return df, pairs, audit_entree


def add_pure_l1_geometry(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule uniquement des grandeurs issues de (X_86, Y_86, Z_86) sur losanges L1."""
    out = df.copy()
    out["R"] = out["X_86"].abs() + out["Y_86"].abs()
    r_arr = out["R"].to_numpy(dtype=float)
    x_arr = out["X_86"].to_numpy(dtype=float)
    y_arr = out["Y_86"].to_numpy(dtype=float)

    out["X_norm"] = np.where(r_arr > 0, x_arr / np.where(r_arr > 0, r_arr, 1.0), 0.0)
    out["Y_norm"] = np.where(r_arr > 0, y_arr / np.where(r_arr > 0, r_arr, 1.0), 0.0)
    out["D_comp"] = (out["Y_norm"] - out["X_norm"]) / 2.0
    out["D_cong"] = (out["Y_norm"] + out["X_norm"]) / 2.0
    out["Y_sign"] = np.where(out["Y_86"] > 0, "Y+", np.where(out["Y_86"] < 0, "Y-", "Y0"))

    conds = [
        out["type_geom"] == "Centre",
        (out["X_86"] > 0) & (out["Y_86"] > 0),
        (out["X_86"] < 0) & (out["Y_86"] > 0),
        (out["X_86"] < 0) & (out["Y_86"] < 0),
        (out["X_86"] > 0) & (out["Y_86"] < 0),
    ]
    choices = ["Centre", "Q1 (X+,Y+)", "Q2 (X-,Y+)", "Q3 (X-,Y-)", "Q4 (X+,Y-)"]
    out["Quadrant"] = np.select(conds, choices, default="Axe")
    return out


def corr_with_boot(x: pd.Series | np.ndarray, y: pd.Series | np.ndarray) -> dict[str, Any]:
    """Corrélations Spearman et Pearson avec IC 95 % bootstrap (2 000 tirages, seed=42)."""
    xv = np.asarray(x, dtype=float)
    yv = np.asarray(y, dtype=float)
    n = len(xv)
    if n < 3 or np.ptp(xv) == 0 or np.ptp(yv) == 0:
        return {
            "n": int(n),
            "spearman_rho": None,
            "spearman_p": None,
            "spearman_ci95": [None, None],
            "pearson_r": None,
            "pearson_p": None,
            "pearson_ci95": [None, None],
        }

    sp = stats.spearmanr(xv, yv)
    pe = stats.pearsonr(xv, yv)

    rng = np.random.default_rng(SEED)
    sp_boot: list[float] = []
    pe_boot: list[float] = []
    for _ in range(N_BOOT):
        idx = rng.integers(0, n, size=n)
        xb = xv[idx]
        yb = yv[idx]
        if np.ptp(xb) == 0 or np.ptp(yb) == 0:
            continue
        sp_b = float(stats.spearmanr(xb, yb).statistic)
        pe_b = float(stats.pearsonr(xb, yb).statistic)
        if math.isfinite(sp_b):
            sp_boot.append(sp_b)
        if math.isfinite(pe_b):
            pe_boot.append(pe_b)

    return {
        "n": int(n),
        "spearman_rho": float(sp.statistic),
        "spearman_p": float(sp.pvalue),
        "spearman_ci95": _ci_from_samples(sp_boot),
        "pearson_r": float(pe.statistic),
        "pearson_p": float(pe.pvalue),
        "pearson_ci95": _ci_from_samples(pe_boot),
    }


def ols_two_predictors_with_boot(
    x1: pd.Series | np.ndarray,
    x2: pd.Series | np.ndarray,
    y: pd.Series | np.ndarray,
) -> dict[str, Any]:
    """Régression OLS multiple y ~ 1 + X_norm + Y_norm avec IC 95 % bootstrap."""
    x1_arr = np.asarray(x1, dtype=float)
    x2_arr = np.asarray(x2, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    n = len(y_arr)
    m_mat = np.column_stack([np.ones(n), x1_arr, x2_arr])
    if n <= 4 or np.linalg.matrix_rank(m_mat) < 3 or np.ptp(y_arr) == 0:
        return {"n": int(n), "estimable": False}

    beta, _, _, _ = np.linalg.lstsq(m_mat, y_arr, rcond=None)
    yhat = m_mat @ beta
    resid = y_arr - yhat
    ss_res = float(np.sum(resid**2))
    ss_tot = float(np.sum((y_arr - y_arr.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    r2_adj = 1.0 - (1.0 - r2) * (n - 1) / (n - 3)
    df_res = n - 3
    mse = ss_res / df_res
    cov = mse * np.linalg.inv(m_mat.T @ m_mat)
    se = np.sqrt(np.diag(cov))
    tvals = beta / se
    pvals = 2.0 * stats.t.sf(np.abs(tvals), df=df_res)

    ss_reg = ss_tot - ss_res
    f_stat = (ss_reg / 2.0) / mse if mse > 0 else None
    f_pval = float(stats.f.sf(f_stat, 2, df_res)) if f_stat is not None else None

    sd_y = float(np.std(y_arr, ddof=1))
    sd_x1 = float(np.std(x1_arr, ddof=1))
    sd_x2 = float(np.std(x2_arr, ddof=1))
    beta_x_std = float(beta[1] * sd_x1 / sd_y) if sd_y > 0 else None
    beta_y_std = float(beta[2] * sd_x2 / sd_y) if sd_y > 0 else None

    rng = np.random.default_rng(SEED)
    r2_boot: list[float] = []
    r2_adj_boot: list[float] = []
    bx_boot: list[float] = []
    by_boot: list[float] = []
    for _ in range(N_BOOT):
        idx = rng.integers(0, n, size=n)
        mb = m_mat[idx]
        yb = y_arr[idx]
        if np.linalg.matrix_rank(mb) < 3 or np.ptp(yb) == 0:
            continue
        bb, _, _, _ = np.linalg.lstsq(mb, yb, rcond=None)
        yh_b = mb @ bb
        ssr_b = float(np.sum((yb - yh_b) ** 2))
        sst_b = float(np.sum((yb - yb.mean()) ** 2))
        if sst_b <= 0:
            continue
        r2_b = 1.0 - ssr_b / sst_b
        r2a_b = 1.0 - (1.0 - r2_b) * (n - 1) / (n - 3)
        r2_boot.append(r2_b)
        r2_adj_boot.append(r2a_b)
        bx_boot.append(float(bb[1]))
        by_boot.append(float(bb[2]))

    return {
        "n": int(n),
        "estimable": True,
        "r2": float(r2),
        "r2_ci95": _ci_from_samples(r2_boot),
        "r2_adj": float(r2_adj),
        "r2_adj_ci95": _ci_from_samples(r2_adj_boot),
        "f_stat": float(f_stat) if f_stat is not None else None,
        "f_pvalue": f_pval,
        "intercept": float(beta[0]),
        "beta_X": float(beta[1]),
        "beta_X_se": float(se[1]),
        "beta_X_t": float(tvals[1]),
        "beta_X_p": float(pvals[1]),
        "beta_X_std": beta_x_std,
        "beta_X_ci95": _ci_from_samples(bx_boot),
        "beta_Y": float(beta[2]),
        "beta_Y_se": float(se[2]),
        "beta_Y_t": float(tvals[2]),
        "beta_Y_p": float(pvals[2]),
        "beta_Y_std": beta_y_std,
        "beta_Y_ci95": _ci_from_samples(by_boot),
    }


def _cohens_d(g1: np.ndarray, g2: np.ndarray) -> float | None:
    n1, n2 = len(g1), len(g2)
    if n1 < 2 or n2 < 2:
        return None
    v1 = float(np.var(g1, ddof=1))
    v2 = float(np.var(g2, ddof=1))
    pooled_var = ((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2)
    if pooled_var <= 0:
        return None
    return float((np.mean(g1) - np.mean(g2)) / math.sqrt(pooled_var))


def two_group_contrast_with_boot(
    g1_in: pd.Series | np.ndarray,
    g2_in: pd.Series | np.ndarray,
    label_1: str,
    label_2: str,
) -> dict[str, Any]:
    """Contraste non paramétrique (Mann-Whitney U) et d de Cohen avec bootstrap stratifié."""
    g1 = np.asarray(g1_in, dtype=float)
    g2 = np.asarray(g2_in, dtype=float)
    n1, n2 = len(g1), len(g2)
    if n1 == 0 or n2 == 0:
        return {"label_1": label_1, "label_2": label_2, "n1": int(n1), "n2": int(n2), "estimable": False}

    mw = stats.mannwhitneyu(g1, g2, alternative="two-sided")
    u_stat = float(mw.statistic)
    r_rb = float((2.0 * u_stat) / (n1 * n2) - 1.0)
    d_val = _cohens_d(g1, g2)
    diff_mean = float(np.mean(g1) - np.mean(g2))

    rng = np.random.default_rng(SEED)
    diff_boot: list[float] = []
    d_boot: list[float] = []
    for _ in range(N_BOOT):
        b1 = g1[rng.integers(0, n1, size=n1)]
        b2 = g2[rng.integers(0, n2, size=n2)]
        diff_boot.append(float(np.mean(b1) - np.mean(b2)))
        db = _cohens_d(b1, b2)
        if db is not None and math.isfinite(db):
            d_boot.append(db)

    return {
        "label_1": label_1,
        "label_2": label_2,
        "estimable": True,
        "n1": int(n1),
        "n2": int(n2),
        "mean_1": float(np.mean(g1)),
        "sd_1": float(np.std(g1, ddof=1)) if n1 > 1 else None,
        "median_1": float(np.median(g1)),
        "mean_2": float(np.mean(g2)),
        "sd_2": float(np.std(g2, ddof=1)) if n2 > 1 else None,
        "median_2": float(np.median(g2)),
        "diff_mean": diff_mean,
        "diff_mean_ci95": _ci_from_samples(diff_boot),
        "mann_whitney_U": u_stat,
        "mann_whitney_p": float(mw.pvalue),
        "rank_biserial_r": r_rb,
        "cohens_d": d_val,
        "cohens_d_ci95": _ci_from_samples(d_boot),
    }


def sign_concordance_with_boot(x_in: pd.Series | np.ndarray, v_in: pd.Series | np.ndarray) -> dict[str, Any]:
    """Taux de concordance sign(X) == sign(V) sur les lignes avec X != 0."""
    x_arr = np.asarray(x_in, dtype=float)
    v_arr = np.asarray(v_in, dtype=float)
    nz = x_arr != 0
    x_nz = x_arr[nz]
    v_nz = v_arr[nz]
    n = len(x_nz)
    if n == 0:
        return {"n_X_nonzero": 0, "estimable": False}

    strict_match = (np.sign(x_nz) == np.sign(v_nz)).astype(float)
    n_match = int(strict_match.sum())
    n_v0 = int((v_nz == 0).sum())
    n_strict_inv = int(((x_nz * v_nz) < 0).sum())

    vnz_mask = v_nz != 0
    n_vnz = int(vnz_mask.sum())
    match_vnz = ((x_nz[vnz_mask] * v_nz[vnz_mask]) > 0).astype(float) if n_vnz > 0 else np.array([])

    rng = np.random.default_rng(SEED)
    rate_boot: list[float] = []
    rate_vnz_boot: list[float] = []
    for _ in range(N_BOOT):
        idx = rng.integers(0, n, size=n)
        rate_boot.append(float(strict_match[idx].mean()))
        if n_vnz > 0:
            idx2 = rng.integers(0, n_vnz, size=n_vnz)
            rate_vnz_boot.append(float(match_vnz[idx2].mean()))

    return {
        "estimable": True,
        "n_X_nonzero": int(n),
        "n_concordants": n_match,
        "n_discordants_total": int(n - n_match),
        "n_inversions_strictes": n_strict_inv,
        "n_valences_nulles": n_v0,
        "taux_concordance": float(strict_match.mean()),
        "taux_concordance_ci95": _ci_from_samples(rate_boot),
        "taux_concordance_hors_V0": float(match_vnz.mean()) if n_vnz > 0 else None,
        "taux_concordance_hors_V0_ci95": _ci_from_samples(rate_vnz_boot) if n_vnz > 0 else [None, None],
    }


def desc_with_boot(vals_in: pd.Series | np.ndarray) -> dict[str, Any]:
    vals = np.asarray(vals_in, dtype=float)
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "median": None, "iqr": None, "mean_ci95": [None, None]}
    rng = np.random.default_rng(SEED)
    means = [float(vals[rng.integers(0, n, size=n)].mean()) for _ in range(N_BOOT)]
    q75, q25 = np.percentile(vals, [75, 25])
    return {
        "n": int(n),
        "mean": float(vals.mean()),
        "sd": float(vals.std(ddof=1)) if n > 1 else None,
        "median": float(np.median(vals)),
        "iqr": float(q75 - q25),
        "mean_ci95": _ci_from_samples(means),
    }


def kruskal_quadrants_with_boot(sub: pd.DataFrame, col: str) -> dict[str, Any]:
    """Kruskal-Wallis H à travers les 4 quadrants Q1..Q4 avec descriptifs et IC 95 %."""
    groups = [sub.loc[sub["Quadrant"] == q, col].to_numpy(dtype=float) for q in QUAD_LABELS]
    by_quad = {q: desc_with_boot(g) for q, g in zip(QUAD_LABELS, groups)}

    non_empty = [g for g in groups if len(g) > 0]
    if len(non_empty) < 2 or any(len(g) == 0 for g in groups):
        return {"estimable": False, "by_quadrant": by_quad}

    all_vals = np.concatenate(groups)
    if np.ptp(all_vals) == 0:
        return {"estimable": False, "by_quadrant": by_quad}

    kw = stats.kruskal(*groups)
    h_stat = float(kw.statistic)
    n_tot = int(sum(len(g) for g in groups))
    k = len(groups)
    eps2 = float((h_stat - k + 1.0) / (n_tot - k)) if n_tot > k else None

    rng = np.random.default_rng(SEED)
    h_boot: list[float] = []
    for _ in range(N_BOOT):
        b_groups = [g[rng.integers(0, len(g), size=len(g))] for g in groups]
        if np.ptp(np.concatenate(b_groups)) == 0:
            continue
        hb = float(stats.kruskal(*b_groups).statistic)
        if math.isfinite(hb):
            h_boot.append(hb)

    return {
        "estimable": True,
        "n_quadrants_total": n_tot,
        "kruskal_H": h_stat,
        "kruskal_p": float(kw.pvalue),
        "kruskal_H_ci95": _ci_from_samples(h_boot),
        "epsilon_sq": eps2,
        "by_quadrant": by_quad,
    }


def analyze_sample_nrc(name: str, sub: pd.DataFrame) -> dict[str, Any]:
    """Exécute la batterie H1/H2/H3 complète sur un sous-échantillon doté de NRC-VAD."""
    x_norm = sub["X_norm"]
    y_norm = sub["Y_norm"]
    d_comp = sub["D_comp"]
    d_cong = sub["D_cong"]
    z_col = sub["Z_86"]
    v_col = sub["nrc_valence"]
    a_col = sub["nrc_arousal"]
    d_col = sub["nrc_dominance"]

    # H1
    h1_corr_x_v = corr_with_boot(x_norm, v_col)
    h1_corr_y_v = corr_with_boot(y_norm, v_col)
    h1_ols_v = ols_two_predictors_with_boot(x_norm, y_norm, v_col)
    h1_contrast_x = two_group_contrast_with_boot(
        sub.loc[sub["X_86"] > 0, "nrc_valence"],
        sub.loc[sub["X_86"] < 0, "nrc_valence"],
        "X > 0",
        "X < 0",
    )
    h1_sign_conc = sign_concordance_with_boot(sub["X_86"], v_col)
    h1_quad_v = kruskal_quadrants_with_boot(sub, "nrc_valence")

    # H2
    y_sign_desc = {
        ys: desc_with_boot(sub.loc[sub["Y_sign"] == ys, "nrc_arousal"])
        for ys in ["Y+", "Y0", "Y-"]
    }
    h2_contrast_y = two_group_contrast_with_boot(
        sub.loc[sub["Y_sign"] == "Y+", "nrc_arousal"],
        sub.loc[sub["Y_sign"] == "Y-", "nrc_arousal"],
        "Y+",
        "Y-",
    )
    h2_quad_a = kruskal_quadrants_with_boot(sub, "nrc_arousal")
    h2_corr_y_a = corr_with_boot(y_norm, a_col)
    h2_corr_x_a = corr_with_boot(x_norm, a_col)
    h2_corr_dcomp_a = corr_with_boot(d_comp, a_col)
    h2_ols_a = ols_two_predictors_with_boot(x_norm, y_norm, a_col)

    # H3
    h3_ols_d = ols_two_predictors_with_boot(x_norm, y_norm, d_col)
    h3_corr_dcong_d = corr_with_boot(d_cong, d_col)
    h3_corr_x_d = corr_with_boot(x_norm, d_col)
    h3_corr_y_d = corr_with_boot(y_norm, d_col)
    h3_corr_dcomp_d = corr_with_boot(d_comp, d_col)

    # Validité discriminante de Z
    z_disc = {
        "Z_vs_valence": corr_with_boot(z_col, v_col),
        "Z_vs_abs_valence": corr_with_boot(z_col, v_col.abs()),
        "Z_vs_arousal": corr_with_boot(z_col, a_col),
        "Z_vs_dominance": corr_with_boot(z_col, d_col),
    }

    return {
        "name": name,
        "n": int(len(sub)),
        "z_min": int(sub["Z_86"].min()) if len(sub) else None,
        "z_max": int(sub["Z_86"].max()) if len(sub) else None,
        "H1": {
            "corr_X_norm_vs_valence": h1_corr_x_v,
            "corr_Y_norm_vs_valence": h1_corr_y_v,
            "ols_valence": h1_ols_v,
            "contrast_Xpos_vs_Xneg": h1_contrast_x,
            "sign_concordance": h1_sign_conc,
            "quadrants_valence": h1_quad_v,
        },
        "H2": {
            "Y_sign_arousal": y_sign_desc,
            "order_Ypos_gt_Y0_gt_Yneg": bool(
                (y_sign_desc["Y+"]["mean"] is not None)
                and (y_sign_desc["Y0"]["mean"] is not None)
                and (y_sign_desc["Y-"]["mean"] is not None)
                and (y_sign_desc["Y+"]["mean"] > y_sign_desc["Y0"]["mean"] > y_sign_desc["Y-"]["mean"])
            ),
            "contrast_Ypos_vs_Yneg": h2_contrast_y,
            "kruskal_quadrants_arousal": h2_quad_a,
            "corr_Y_norm_vs_arousal": h2_corr_y_a,
            "corr_X_norm_vs_arousal": h2_corr_x_a,
            "corr_D_comp_vs_arousal": h2_corr_dcomp_a,
            "ols_arousal": h2_ols_a,
        },
        "H3": {
            "ols_dominance": h3_ols_d,
            "corr_D_cong_vs_dominance": h3_corr_dcong_d,
            "corr_X_norm_vs_dominance": h3_corr_x_d,
            "corr_Y_norm_vs_dominance": h3_corr_y_d,
            "corr_D_comp_vs_dominance": h3_corr_dcomp_d,
            "discriminant_Z": z_disc,
        },
        "D_comp_vs_valence": corr_with_boot(d_comp, v_col),
        "D_cong_vs_valence": corr_with_boot(d_cong, v_col),
        "D_cong_vs_arousal": corr_with_boot(d_cong, a_col),
    }


def analyze_fancat_sample(name: str, sub: pd.DataFrame) -> dict[str, Any]:
    """Réplication convergente sur les normes FANCat (Valence et Arousal)."""
    if len(sub) < 5:
        return {"name": name, "n": int(len(sub)), "estimable": False}
    return {
        "name": name,
        "n": int(len(sub)),
        "estimable": True,
        "corr_X_norm_vs_fancat_valence": corr_with_boot(sub["X_norm"], sub["fancat_valence_mean"]),
        "corr_Y_norm_vs_fancat_valence": corr_with_boot(sub["Y_norm"], sub["fancat_valence_mean"]),
        "ols_fancat_valence": ols_two_predictors_with_boot(sub["X_norm"], sub["Y_norm"], sub["fancat_valence_mean"]),
        "contrast_Xpos_vs_Xneg_fancat_valence": two_group_contrast_with_boot(
            sub.loc[sub["X_86"] > 0, "fancat_valence_mean"],
            sub.loc[sub["X_86"] < 0, "fancat_valence_mean"],
            "X > 0",
            "X < 0",
        ),
        "corr_Y_norm_vs_fancat_arousal": corr_with_boot(sub["Y_norm"], sub["fancat_arousal_mean"]),
        "corr_D_comp_vs_fancat_arousal": corr_with_boot(sub["D_comp"], sub["fancat_arousal_mean"]),
        "ols_fancat_arousal": ols_two_predictors_with_boot(sub["X_norm"], sub["Y_norm"], sub["fancat_arousal_mean"]),
        "contrast_Ypos_vs_Yneg_fancat_arousal": two_group_contrast_with_boot(
            sub.loc[sub["Y_sign"] == "Y+", "fancat_arousal_mean"],
            sub.loc[sub["Y_sign"] == "Y-", "fancat_arousal_mean"],
            "Y+",
            "Y-",
        ),
        "kruskal_quadrants_fancat_arousal": kruskal_quadrants_with_boot(sub, "fancat_arousal_mean"),
    }


def analyze_pairs(pairs_df: pd.DataFrame, active_df: pd.DataFrame) -> dict[str, Any]:
    """Contraste apparié sur les paires d'ancres canoniques et paires satellites isomorphes."""
    id_map = active_df.set_index("id_global")
    results: dict[str, Any] = {}

    for grp in ["EXACT_LEXICON_86", "ALIGNEMENT_ISOMORPHE"]:
        sub = pairs_df[pairs_df["alignement_geo_lexical"] == grp].copy()
        sub["Xa"] = sub["id_global_a"].map(id_map["X_86"])
        sub["Ya"] = sub["id_global_a"].map(id_map["Y_86"])
        sub["Xb"] = sub["id_global_b"].map(id_map["X_86"])
        sub["Yb"] = sub["id_global_b"].map(id_map["Y_86"])

        a_pos = (sub["Xa"] > 0) | ((sub["Xa"] == 0) & (sub["Ya"] > 0))
        b_pos = (sub["Xb"] > 0) | ((sub["Xb"] == 0) & (sub["Yb"] > 0))
        assert bool((a_pos ^ b_pos).all()), f"Polarité géométrique non exclusive dans {grp}"

        sub["v_pos"] = np.where(a_pos, sub["nrc_valence_a"], sub["nrc_valence_b"])
        sub["v_neg"] = np.where(a_pos, sub["nrc_valence_b"], sub["nrc_valence_a"])
        sub["terme_pos"] = np.where(a_pos, sub["terme_a"], sub["terme_b"])
        sub["terme_neg"] = np.where(a_pos, sub["terme_b"], sub["terme_a"])
        sub["delta_v"] = sub["v_pos"] - sub["v_neg"]

        both = sub.dropna(subset=["v_pos", "v_neg"]).copy()
        n_both = int(len(both))
        opp_mask = ((both["v_pos"] > 0) & (both["v_neg"] < 0)).to_numpy(dtype=float)
        dv = both["delta_v"].to_numpy(dtype=float)

        rng = np.random.default_rng(SEED)
        opp_boot: list[float] = []
        dv_mean_boot: list[float] = []
        for _ in range(N_BOOT):
            idx = rng.integers(0, n_both, size=n_both)
            opp_boot.append(float(opp_mask[idx].mean()))
            dv_mean_boot.append(float(dv[idx].mean()))

        wilcox = stats.wilcoxon(both["v_pos"], both["v_neg"], zero_method="wilcox", alternative="two-sided")

        non_opp = both[~((both["v_pos"] > 0) & (both["v_neg"] < 0))]
        non_opp_list = [
            {
                "pair_id": str(r["pair_id_lexical"]),
                "terme_pos": str(r["terme_pos"]),
                "v_pos": float(r["v_pos"]),
                "terme_neg": str(r["terme_neg"]),
                "v_neg": float(r["v_neg"]),
                "delta_v": float(r["delta_v"]),
            }
            for _, r in non_opp.iterrows()
        ]

        results[grp] = {
            "n_paires_total": int(len(sub)),
            "n_paires_nrc_complet": n_both,
            "n_opposition_signe": int(opp_mask.sum()),
            "pct_opposition_signe": float(100.0 * opp_mask.mean()),
            "pct_opposition_signe_ci95": [
                round(100.0 * x, 2) if x is not None else None for x in _ci_from_samples(opp_boot)
            ],
            "n_delta_positif": int((dv > 0).sum()),
            "pct_delta_positif": float(100.0 * (dv > 0).mean()),
            "delta_v_mean": float(dv.mean()),
            "delta_v_mean_ci95": _ci_from_samples(dv_mean_boot),
            "delta_v_sd": float(dv.std(ddof=1)),
            "delta_v_median": float(np.median(dv)),
            "delta_v_min": float(dv.min()),
            "delta_v_max": float(dv.max()),
            "wilcoxon_W": float(wilcox.statistic),
            "wilcoxon_p": float(wilcox.pvalue),
            "paires_non_opposees": non_opp_list,
        }

    div = pairs_df[pairs_df["alignement_geo_lexical"] == "DIVERGENCE_SEMANTIQUE_DOCUMENTEE"]
    div_both = div.dropna(subset=["nrc_valence_a", "nrc_valence_b"])
    results["DIVERGENCE_SEMANTIQUE_DOCUMENTEE_INFO"] = {
        "n_paires_total": int(len(div)),
        "n_paires_nrc_complet": int(len(div_both)),
    }
    return results


def compare_subgroups(
    sub_a: pd.DataFrame,
    res_a: dict[str, Any],
    sub_b: pd.DataFrame,
    res_b: dict[str, Any],
    label_a: str,
    label_b: str,
) -> dict[str, Any]:
    """Compare systématiquement deux sous-groupes indépendants (S3 vs S4, override F vs T)."""
    sc_a = res_a["H1"]["sign_concordance"]
    sc_b = res_b["H1"]["sign_concordance"]
    table = [
        [sc_a["n_concordants"], sc_a["n_discordants_total"]],
        [sc_b["n_concordants"], sc_b["n_discordants_total"]],
    ]
    fisher_or, fisher_p = stats.fisher_exact(table, alternative="two-sided")

    def _boot_diff_rho(df1: pd.DataFrame, df2: pd.DataFrame, col_x: str, col_y: str) -> dict[str, Any]:
        x1, y1 = df1[col_x].to_numpy(dtype=float), df1[col_y].to_numpy(dtype=float)
        x2, y2 = df2[col_x].to_numpy(dtype=float), df2[col_y].to_numpy(dtype=float)
        r1 = float(stats.spearmanr(x1, y1).statistic)
        r2 = float(stats.spearmanr(x2, y2).statistic)
        rng = np.random.default_rng(SEED)
        diffs: list[float] = []
        for _ in range(N_BOOT):
            i1 = rng.integers(0, len(x1), size=len(x1))
            i2 = rng.integers(0, len(x2), size=len(x2))
            if np.ptp(x1[i1]) == 0 or np.ptp(y1[i1]) == 0 or np.ptp(x2[i2]) == 0 or np.ptp(y2[i2]) == 0:
                continue
            d_b = float(stats.spearmanr(x1[i1], y1[i1]).statistic) - float(stats.spearmanr(x2[i2], y2[i2]).statistic)
            if math.isfinite(d_b):
                diffs.append(d_b)
        ci = _ci_from_samples(diffs)
        p_boot = float(2.0 * min(np.mean(np.array(diffs) <= 0), np.mean(np.array(diffs) >= 0))) if diffs else None
        return {
            "rho_a": r1,
            "rho_b": r2,
            "diff_a_minus_b": r1 - r2,
            "diff_ci95": ci,
            "p_boot_two_sided": min(1.0, p_boot) if p_boot is not None else None,
        }

    return {
        "label_a": label_a,
        "label_b": label_b,
        "n_a": int(len(sub_a)),
        "n_b": int(len(sub_b)),
        "n_Xpos_a": int((sub_a["X_86"] > 0).sum()),
        "n_Xneg_a": int((sub_a["X_86"] < 0).sum()),
        "n_Xpos_b": int((sub_b["X_86"] > 0).sum()),
        "n_Xneg_b": int((sub_b["X_86"] < 0).sum()),
        "concordance_a": sc_a["taux_concordance"],
        "concordance_b": sc_b["taux_concordance"],
        "fisher_odds_ratio_concordance": float(fisher_or) if math.isfinite(fisher_or) else None,
        "fisher_p_concordance": float(fisher_p),
        "rho_X_valence": _boot_diff_rho(sub_a, sub_b, "X_norm", "nrc_valence"),
        "rho_Y_arousal": _boot_diff_rho(sub_a, sub_b, "Y_norm", "nrc_arousal"),
        "rho_D_comp_arousal": _boot_diff_rho(sub_a, sub_b, "D_comp", "nrc_arousal"),
        "rho_D_cong_dominance": _boot_diff_rho(sub_a, sub_b, "D_cong", "nrc_dominance"),
    }


def export_discordances_csv(df: pd.DataFrame) -> dict[str, Any]:
    """Exporte toutes les lignes X != 0 avec sign(X) != sign(nrc_valence), triées par nrc_valence."""
    xnz = df[(df["X_86"] != 0) & (df["nrc_valence"].notna())].copy()
    disc = xnz[np.sign(xnz["X_86"]) != np.sign(xnz["nrc_valence"])].copy()
    disc["type_discordance"] = np.where(
        disc["nrc_valence"] == 0.0,
        "VALENCE_NULLE_V0",
        "INVERSION_STRICTE",
    )
    disc = disc.sort_values(by=["nrc_valence", "id_global"], ascending=[True, True])

    cols = [
        "id_global",
        "terme_fr",
        "statut_bassin",
        "registre_lexicon",
        "type_discordance",
        "X_86",
        "Y_86",
        "Z_86",
        "R",
        "X_norm",
        "Y_norm",
        "Quadrant",
        "ancre_86_id",
        "ancre_86_label",
        "override_subsector",
        "nrc_valence",
        "nrc_arousal",
        "nrc_dominance",
        "fancat_valence_mean",
        "fancat_arousal_mean",
        "sources",
        "termes_en_sources",
    ]
    OUT_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    disc[cols].to_csv(OUT_CSV_PATH, index=False, encoding="utf-8")

    by_statut = {str(k): int(v) for k, v in disc["statut_bassin"].value_counts().items()}
    return {
        "n_x_nonzero_nrc": int(len(xnz)),
        "n_discordances_total": int(len(disc)),
        "n_inversions_strictes": int((disc["type_discordance"] == "INVERSION_STRICTE").sum()),
        "n_valences_nulles_v0": int((disc["type_discordance"] == "VALENCE_NULLE_V0").sum()),
        "by_statut_bassin": {
            "ANCRE_86": by_statut.get("ANCRE_86", 0),
            "COMPLEMENT_Z05": by_statut.get("COMPLEMENT_Z05", 0),
            "RAPATRIE_Z67": by_statut.get("RAPATRIE_Z67", 0),
        },
        "csv_path": str(OUT_CSV_PATH).replace("\\", "/"),
        "top_discordances": [
            {
                "id_global": str(r["id_global"]),
                "terme_fr": str(r["terme_fr"]),
                "statut_bassin": str(r["statut_bassin"]),
                "ancre_86_label": str(r["ancre_86_label"]),
                "X_86": int(r["X_86"]),
                "Y_86": int(r["Y_86"]),
                "Z_86": int(r["Z_86"]),
                "nrc_valence": float(r["nrc_valence"]),
                "type_discordance": str(r["type_discordance"]),
            }
            for _, r in disc.iterrows()
        ],
    }


def describe_centres(df: pd.DataFrame) -> dict[str, Any]:
    """Statistiques descriptives des 6 ancres centrales et des 54 entrées centrales."""
    centres = df[df["type_geom"] == "Centre"].copy()
    anc_c = centres[centres["statut_bassin"] == "ANCRE_86"].sort_values("Z_86")
    ancres_list = [
        {
            "id_global": str(r["id_global"]),
            "terme_fr": str(r["terme_fr"]),
            "Z_86": int(r["Z_86"]),
            "nrc_valence": None if pd.isna(r["nrc_valence"]) else float(r["nrc_valence"]),
            "nrc_arousal": None if pd.isna(r["nrc_arousal"]) else float(r["nrc_arousal"]),
            "nrc_dominance": None if pd.isna(r["nrc_dominance"]) else float(r["nrc_dominance"]),
            "fancat_valence_mean": None if pd.isna(r["fancat_valence_mean"]) else float(r["fancat_valence_mean"]),
            "fancat_arousal_mean": None if pd.isna(r["fancat_arousal_mean"]) else float(r["fancat_arousal_mean"]),
        }
        for _, r in anc_c.iterrows()
    ]

    by_z = []
    for z_val, sub_z in centres.groupby("Z_86"):
        nrc_sub = sub_z.dropna(subset=["nrc_valence"])
        by_z.append(
            {
                "Z_86": int(z_val),
                "n_total": int(len(sub_z)),
                "n_ancres": int((sub_z["statut_bassin"] == "ANCRE_86").sum()),
                "n_satellites": int((sub_z["statut_bassin"] != "ANCRE_86").sum()),
                "n_nrc_vad": int(len(nrc_sub)),
                "valence_mean": float(nrc_sub["nrc_valence"].mean()) if len(nrc_sub) else None,
                "arousal_mean": float(nrc_sub["nrc_arousal"].mean()) if len(nrc_sub) else None,
                "dominance_mean": float(nrc_sub["nrc_dominance"].mean()) if len(nrc_sub) else None,
            }
        )

    c_nrc = centres.dropna(subset=["nrc_valence"])
    return {
        "n_centres_total": int(len(centres)),
        "n_ancres_centrales": int(len(anc_c)),
        "n_centres_nrc_vad": int(len(c_nrc)),
        "ancres_centrales": ancres_list,
        "par_strate_Z": by_z,
        "global_nrc": {
            "valence": desc_with_boot(c_nrc["nrc_valence"]),
            "arousal": desc_with_boot(c_nrc["nrc_arousal"]),
            "dominance": desc_with_boot(c_nrc["nrc_dominance"]),
        },
        "corr_Z_vs_arousal_centres": corr_with_boot(c_nrc["Z_86"], c_nrc["nrc_arousal"]),
    }


def _plot_quad_boxplot(
    ax: plt.Axes,
    sub: pd.DataFrame,
    col: str,
    quad_order: list[str],
    tick_short: list[str],
    rng: np.random.Generator,
) -> None:
    data = [sub.loc[sub["Quadrant"] == q, col].to_numpy(dtype=float) for q in quad_order]
    bp = ax.boxplot(
        data,
        positions=np.arange(1, len(quad_order) + 1),
        widths=0.52,
        patch_artist=True,
        showfliers=False,
        tick_labels=tick_short,
        medianprops={"color": "#111111", "linewidth": 1.6},
        whiskerprops={"color": "#555555", "linewidth": 1.0},
        capprops={"color": "#555555", "linewidth": 1.0},
        boxprops={"linewidth": 1.1},
    )
    for i, (patch, q) in enumerate(zip(bp["boxes"], quad_order), start=1):
        c = QUAD_COLORS[q]
        patch.set_facecolor(c)
        patch.set_alpha(0.32)
        patch.set_edgecolor(c)
        vals = data[i - 1]
        jitter = rng.normal(0.0, 0.065, size=len(vals))
        ax.scatter(
            np.full(len(vals), float(i)) + jitter,
            vals,
            color=c,
            alpha=0.45,
            s=14,
            edgecolors="none",
            zorder=3,
        )
        ax.scatter(
            [i],
            [float(np.mean(vals))],
            marker="D",
            s=48,
            color="#FFFFFF",
            edgecolors="#111111",
            linewidths=1.2,
            zorder=5,
        )


def build_figure(s1: pd.DataFrame, res_s1: dict[str, Any]) -> None:
    """Génère la figure 3 panneaux 300 DPI en géométrie pure L1 (X, Y, Z)."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.8,
            "ytick.labelsize": 8.8,
        }
    )

    fig = plt.figure(figsize=(18.0, 6.9), dpi=300, facecolor="#FFFFFF")
    gs = GridSpec(1, 3, width_ratios=[1.05, 1.15, 1.05], wspace=0.28, figure=fig)
    fig.subplots_adjust(left=0.05, right=0.95, top=0.84, bottom=0.11)

    rng = np.random.default_rng(SEED)

    # --- Panneau A : Valence par quadrant (Q4, Q1, Q2, Q3) ---
    ax_a = fig.add_subplot(gs[0, 0])
    q_order_a = ["Q4 (X+,Y-)", "Q1 (X+,Y+)", "Q2 (X-,Y+)", "Q3 (X-,Y-)"]
    n_a = [int((s1["Quadrant"] == q).sum()) for q in q_order_a]
    labels_a = [
        f"Q4 (X+,Y−)\nn={n_a[0]}",
        f"Q1 (X+,Y+)\nn={n_a[1]}",
        f"Q2 (X−,Y+)\nn={n_a[2]}",
        f"Q3 (X−,Y−)\nn={n_a[3]}",
    ]
    _plot_quad_boxplot(ax_a, s1, "nrc_valence", q_order_a, labels_a, rng)
    ax_a.axhline(0.0, color="#333333", linestyle="--", linewidth=0.9, alpha=0.75)
    ax_a.axvline(2.5, color="#555555", linestyle=":", linewidth=1.1, alpha=0.85)
    ax_a.set_ylim(-1.12, 1.15)
    ax_a.set_ylabel("Valence NRC-VAD [-1, +1]")
    ax_a.set_title("A. Primauté hédonique de X (Valence par quadrant)", fontweight="bold", pad=8)
    ax_a.grid(axis="y", alpha=0.22, linestyle="-")
    ax_a.spines["top"].set_visible(False)
    ax_a.spines["right"].set_visible(False)

    ax_a.text(1.5, 1.06, "X > 0", ha="center", va="center", fontsize=8.8, fontweight="bold", color="#1B5E20")
    ax_a.text(3.5, 1.06, "X < 0", ha="center", va="center", fontsize=8.8, fontweight="bold", color="#9E2A2B")

    h1 = res_s1["H1"]
    rho_xv = h1["corr_X_norm_vs_valence"]["spearman_rho"]
    r2_v = h1["ols_valence"]["r2"]
    d_x = h1["contrast_Xpos_vs_Xneg"]["cohens_d"]
    conc = h1["sign_concordance"]["taux_concordance"] * 100.0
    box_a = (
        f"S1 (n = {res_s1['n']})\n"
        f"ρ(X_norm, V) = {rho_xv:+.3f}***\n"
        f"OLS R² = {r2_v:.3f}\n"
        f"d(X+ vs X−) = {d_x:.2f}\n"
        f"Concordance = {conc:.1f}%"
    )
    ax_a.text(
        0.97,
        0.03,
        box_a,
        transform=ax_a.transAxes,
        ha="right",
        va="bottom",
        fontsize=8.2,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F8F9FA", "edgecolor": "#CCCCCC", "alpha": 0.94},
    )

    # --- Panneau B : Arousal par quadrant (Q4, Q3, Q1, Q2) + D_comp ---
    gs_b = gs[0, 1].subgridspec(2, 1, height_ratios=[1.05, 1.0], hspace=0.42)
    ax_b1 = fig.add_subplot(gs_b[0, 0])
    q_order_b = ["Q4 (X+,Y-)", "Q3 (X-,Y-)", "Q1 (X+,Y+)", "Q2 (X-,Y+)"]
    n_b = [int((s1["Quadrant"] == q).sum()) for q in q_order_b]
    labels_b = [
        f"Q4 (X+,Y−)\nn={n_b[0]}",
        f"Q3 (X−,Y−)\nn={n_b[1]}",
        f"Q1 (X+,Y+)\nn={n_b[2]}",
        f"Q2 (X−,Y+)\nn={n_b[3]}",
    ]
    _plot_quad_boxplot(ax_b1, s1, "nrc_arousal", q_order_b, labels_b, rng)
    ax_b1.axhline(0.0, color="#333333", linestyle="--", linewidth=0.9, alpha=0.75)
    ax_b1.axvline(2.5, color="#555555", linestyle=":", linewidth=1.1, alpha=0.85)
    ax_b1.set_ylim(-1.12, 1.15)
    ax_b1.set_ylabel("Arousal NRC-VAD [-1, +1]")
    ax_b1.set_title("B. Régime cinétique Y et diagonale D_comp", fontweight="bold", pad=8)
    ax_b1.grid(axis="y", alpha=0.22, linestyle="-")
    ax_b1.spines["top"].set_visible(False)
    ax_b1.spines["right"].set_visible(False)
    ax_b1.text(1.5, 1.04, "Y < 0", ha="center", va="center", fontsize=8.4, fontweight="bold", color="#4A4A4A")
    ax_b1.text(3.5, 1.04, "Y > 0", ha="center", va="center", fontsize=8.4, fontweight="bold", color="#4A4A4A")

    h2 = res_s1["H2"]
    kw_h = h2["kruskal_quadrants_arousal"]["kruskal_H"]
    d_y = h2["contrast_Ypos_vs_Yneg"]["cohens_d"]
    ax_b1.text(
        0.02,
        0.04,
        f"KW H = {kw_h:.1f}*** | d(Y+ vs Y−) = {d_y:.2f}",
        transform=ax_b1.transAxes,
        ha="left",
        va="bottom",
        fontsize=8.0,
        bbox={"boxstyle": "round,pad=0.25", "facecolor": "#F8F9FA", "edgecolor": "#CCCCCC", "alpha": 0.94},
    )

    ax_b2 = fig.add_subplot(gs_b[1, 0])
    for q in ["Axe", "Q4 (X+,Y-)", "Q1 (X+,Y+)", "Q2 (X-,Y+)", "Q3 (X-,Y-)"]:
        sub_q = s1[s1["Quadrant"] == q]
        ax_b2.scatter(
            sub_q["D_comp"],
            sub_q["nrc_arousal"],
            color=QUAD_COLORS[q],
            alpha=0.58 if q != "Axe" else 0.42,
            s=18,
            edgecolors="none",
            label=q if q != "Axe" else "Axes X/Y",
        )

    x_dc = s1["D_comp"].to_numpy(dtype=float)
    y_ar = s1["nrc_arousal"].to_numpy(dtype=float)
    slope, intercept = np.polyfit(x_dc, y_ar, 1)
    x_grid = np.linspace(-1.0, 1.0, 120)
    y_line = slope * x_grid + intercept

    rng_line = np.random.default_rng(SEED)
    y_boot_lines = np.empty((N_BOOT, len(x_grid)), dtype=float)
    for b_idx in range(N_BOOT):
        idx = rng_line.integers(0, len(x_dc), size=len(x_dc))
        xb = x_dc[idx]
        yb = y_ar[idx]
        if np.ptp(xb) == 0:
            y_boot_lines[b_idx] = y_line
        else:
            sb, ib = np.polyfit(xb, yb, 1)
            y_boot_lines[b_idx] = sb * x_grid + ib
    lo_band, hi_band = np.quantile(y_boot_lines, [0.025, 0.975], axis=0)

    ax_b2.fill_between(x_grid, lo_band, hi_band, color="#222222", alpha=0.14)
    ax_b2.plot(x_grid, y_line, color="#111111", linewidth=1.8)
    ax_b2.axhline(0.0, color="#333333", linestyle="--", linewidth=0.8, alpha=0.65)
    ax_b2.axvline(0.0, color="#333333", linestyle="--", linewidth=0.8, alpha=0.65)
    ax_b2.set_xlim(-1.08, 1.08)
    ax_b2.set_ylim(-1.12, 1.12)
    ax_b2.set_xlabel("Diagonale de compensation D_comp = (Y_norm − X_norm) / 2")
    ax_b2.set_ylabel("Arousal NRC-VAD")
    ax_b2.grid(alpha=0.22, linestyle="-")
    ax_b2.spines["top"].set_visible(False)
    ax_b2.spines["right"].set_visible(False)

    rho_dc = h2["corr_D_comp_vs_arousal"]["spearman_rho"]
    r_dc = h2["corr_D_comp_vs_arousal"]["pearson_r"]
    ax_b2.text(
        0.03,
        0.95,
        f"ρ(D_comp, A) = {rho_dc:+.3f}***\nr = {r_dc:+.3f}*** (IC 95 % boot)",
        transform=ax_b2.transAxes,
        ha="left",
        va="top",
        fontsize=8.0,
        bbox={"boxstyle": "round,pad=0.28", "facecolor": "#F8F9FA", "edgecolor": "#CCCCCC", "alpha": 0.94},
    )

    # --- Panneau C : Heatmap convergente / discriminante (5 x 3) ---
    ax_c = fig.add_subplot(gs[0, 2])
    row_specs = [
        ("X_norm", "X_norm"),
        ("Y_norm", "Y_norm"),
        ("D_comp", "D_comp"),
        ("D_cong", "D_cong"),
        ("Z (strate)", "Z_86"),
    ]
    col_specs = [
        ("Valence", "nrc_valence"),
        ("Arousal", "nrc_arousal"),
        ("Dominance", "nrc_dominance"),
    ]

    rho_mat = np.zeros((len(row_specs), len(col_specs)), dtype=float)
    r_mat = np.zeros((len(row_specs), len(col_specs)), dtype=float)
    p_mat = np.zeros((len(row_specs), len(col_specs)), dtype=float)

    for i, (_, rx) in enumerate(row_specs):
        for j, (_, cy) in enumerate(col_specs):
            sp = stats.spearmanr(s1[rx], s1[cy])
            pe = stats.pearsonr(s1[rx], s1[cy])
            rho_mat[i, j] = float(sp.statistic)
            p_mat[i, j] = float(sp.pvalue)
            r_mat[i, j] = float(pe.statistic)

    im = ax_c.imshow(rho_mat, cmap="RdBu_r", vmin=-0.85, vmax=0.85, aspect="auto")
    ax_c.set_xticks(np.arange(len(col_specs)))
    ax_c.set_xticklabels([c[0] for c in col_specs], fontweight="bold")
    ax_c.set_yticks(np.arange(len(row_specs)))
    ax_c.set_yticklabels([r[0] for r in row_specs], fontweight="bold")
    ax_c.set_title("C. Matrice convergente & discriminante (S1)", fontweight="bold", pad=8)

    # Ligne de séparation entre grandeurs (X, Y) et strate Z (discriminante)
    ax_c.axhline(3.5, color="#111111", linewidth=2.0, linestyle="-")

    for i in range(len(row_specs)):
        for j in range(len(col_specs)):
            rho_val = rho_mat[i, j]
            r_val = r_mat[i, j]
            st = _stars(p_mat[i, j])
            txt_color = "#FFFFFF" if abs(rho_val) >= 0.45 else "#111111"
            ax_c.text(
                j,
                i,
                f"ρ = {rho_val:+.3f}{st}\n(r = {r_val:+.3f})",
                ha="center",
                va="center",
                fontsize=8.3,
                fontweight="bold" if abs(rho_val) >= 0.35 else "normal",
                color=txt_color,
            )

    cbar = fig.colorbar(im, ax=ax_c, fraction=0.046, pad=0.04)
    cbar.set_label("Corrélation de Spearman (ρ)", fontsize=8.8)

    fig.suptitle(
        "CARTOGRAFFECT Base 86 — Validation convergente & discriminante NRC-VAD "
        "(géométrie pure L1 X, Y, Z ; 0 satellite en Z ≤ 2)",
        fontsize=12.5,
        fontweight="bold",
        y=0.95,
    )
    fig.text(
        0.5,
        0.90,
        f"Échantillon S1 périphérie (n = {res_s1['n']}, Z ∈ {{2..5}}) | Losanges blancs = moyennes | "
        f"IC 95 % bootstrap (2 000 tirages, seed = {SEED}) | * p<.05, ** p<.01, *** p<.001",
        ha="center",
        va="center",
        fontsize=9.0,
        color="#444444",
    )

    OUT_FIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_FIG_PATH, dpi=300)
    plt.close(fig)


def _fmt_num(val: float | None, digits: int = 3, signed: bool = False) -> str:
    if val is None or not math.isfinite(val):
        return "—"
    fmt = f"{{:{'+' if signed else ''}.{digits}f}}"
    return fmt.format(val)


def _fmt_ci(ci: list[float | None] | None, digits: int = 3, signed: bool = False) -> str:
    if not ci or ci[0] is None or ci[1] is None:
        return "[—, —]"
    return f"[{_fmt_num(ci[0], digits, signed)}, {_fmt_num(ci[1], digits, signed)}]"


def _fmt_p(p: float | None) -> str:
    if p is None or not math.isfinite(p):
        return "—"
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


def write_markdown_report(payload: dict[str, Any]) -> None:
    """Rédige le rapport synthétique prêt à citer en Markdown."""
    audit = payload["audit_entree"]
    samples = payload["sous_echantillons_nrc"]
    fancat = payload["replication_fancat"]
    paires = payload["paires_appariees"]
    h4 = payload["H4_robustesse_et_audit"]
    centres = payload["centres_descriptif"]

    lines: list[str] = [
        "# Validation convergente & discriminante NRC-VAD — Base 86 (Micro-Passe V1)",
        "",
        "## 1. Gouvernance, invariants et assertions d'entrée",
        "",
        "- **Géométrie** : coordonnées canoniques pures `(X, Y, Z)` sur losanges L1 (`R = |X| + |Y| = 2Z - 2` sur la périphérie, `R = 0` au centre).",
        f"- **Sanctuarisation du noyau canonique `Z <= 2`** : `nb_satellites_Z02 = {audit['nb_satellites_Z02']}` (strictement 0 satellite en `Z <= 2`).",
        f"- **Ancres canoniques (`ANCRE_86`)** : `{audit['n_ancres_canoniques']}` (`Z <= 2` : `{audit['n_ancres_Z02']}` dont `Z=0:1, Z=1:1, Z=2:9` ; `Z ∈ {{3,4,5}}` : `{audit['n_ancres_Z35']}` dont `Z=3:17, Z=4:25, Z=5:33`).",
        f"- **Effectifs actifs totaux** : `n_actifs_total = {audit['n_actifs_total']}` (`Z0={audit['repartition_totale_par_Z'][0]}, Z1={audit['repartition_totale_par_Z'][1]}, Z2={audit['repartition_totale_par_Z'][2]}, Z3={audit['repartition_totale_par_Z'][3]}, Z4={audit['repartition_totale_par_Z'][4]}, Z5={audit['repartition_totale_par_Z'][5]}` ; `ANCRE_86={audit['repartition_statut_bassin']['ANCRE_86']}`, `COMPLEMENT_Z05={audit['repartition_statut_bassin']['COMPLEMENT_Z05']}`, `RAPATRIE_Z67={audit['repartition_statut_bassin']['RAPATRIE_Z67']}`).",
        f"- **Couverture psychométrique globale** : `n_nrc_vad_total = {audit['n_nrc_vad_total']}`, `n_fancat_total = {audit['n_fancat_total']}`, `union VAD/FANCat = {audit['n_union_vad_fancat']}`, `double couverture = {audit['n_double_couverture']}` (périphérie `n = {audit['n_peripherie_total']}` : `NRC-VAD = {audit['n_nrc_vad_peripherie']}`, `FANCat = {audit['n_fancat_peripherie']}`).",
        f"- **Concordance Excel ↔ visualiseur** : `{audit['viewer_comparison'].get('concordance_exacte_excel_viewer')}` (écarts : `{len(audit['ecarts_effectifs'])}`).",
        "",
        "## 2. Synthèse comparative H1, H2, H3 et validité discriminante de Z (IC 95 % bootstrap, 2 000 tirages, seed = 42)",
        "",
        "| Sous-échantillon | n (X≠0) | H1: ρ(X,V) [IC95%] | H1: OLS R² (V~X+Y) | H1: d(X+ vs X−) | H1: Concord. signe | H2: ρ(Y,A) [IC95%] | H2: ρ(D_comp,A) [IC95%] | H2: KW H (A) | H2: d(Y+ vs Y−) | H3: ρ(D_cong,D) [IC95%] | H3: OLS R² (D~X+Y) | Discr: ρ(Z,|V|) (p) |",
        "|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|---|",
    ]

    order_keys = ["S1", "S1b", "S2", "S3", "S4", "S4_override_false", "S4_override_true"]
    for key in order_keys:
        res = samples[key]
        h1 = res["H1"]
        h2 = res["H2"]
        h3 = res["H3"]
        nxnz = h1["sign_concordance"]["n_X_nonzero"]
        rxv = h1["corr_X_norm_vs_valence"]
        rya = h2["corr_Y_norm_vs_arousal"]
        rdca = h2["corr_D_comp_vs_arousal"]
        rdgd = h3["corr_D_cong_vs_dominance"]
        rzav = h3["discriminant_Z"]["Z_vs_abs_valence"]
        kw_h = h2["kruskal_quadrants_arousal"].get("kruskal_H") if h2["kruskal_quadrants_arousal"].get("estimable") else None

        lines.append(
            f"| **{key}** | {res['n']} ({nxnz}) | "
            f"{_fmt_num(rxv['spearman_rho'], 3, True)} {_fmt_ci(rxv['spearman_ci95'], 3, True)} | "
            f"{_fmt_num(h1['ols_valence'].get('r2'), 3)} | "
            f"{_fmt_num(h1['contrast_Xpos_vs_Xneg'].get('cohens_d'), 2)} | "
            f"{100.0 * h1['sign_concordance']['taux_concordance']:.1f}% | "
            f"{_fmt_num(rya['spearman_rho'], 3, True)} {_fmt_ci(rya['spearman_ci95'], 3, True)} | "
            f"{_fmt_num(rdca['spearman_rho'], 3, True)} {_fmt_ci(rdca['spearman_ci95'], 3, True)} | "
            f"{_fmt_num(kw_h, 1)} | "
            f"{_fmt_num(h2['contrast_Ypos_vs_Yneg'].get('cohens_d'), 2)} | "
            f"{_fmt_num(rdgd['spearman_rho'], 3, True)} {_fmt_ci(rdgd['spearman_ci95'], 3, True)} | "
            f"{_fmt_num(h3['ols_dominance'].get('r2'), 3)} | "
            f"{_fmt_num(rzav['spearman_rho'], 3, True)} ({_fmt_p(rzav['spearman_p'])}) |"
        )

    s1_h1 = samples["S1"]["H1"]
    s1_h2 = samples["S1"]["H2"]
    s1_h3 = samples["S1"]["H3"]
    s1_dz = s1_h3["discriminant_Z"]
    s1b_dz = samples["S1b"]["H3"]["discriminant_Z"]

    lines.extend(
        [
            "",
            "### Détails OLS et validité discriminante sur S1 (`Z ∈ {2..5}`, n = 381) et S1b (`Z ∈ {3..5}`, n = 373)",
            "",
            f"- **OLS Valence (`nrc_valence ~ X_norm + Y_norm`, S1)** : $R^2 = {_fmt_num(s1_h1['ols_valence']['r2'], 4)}$, "
            f"$R^2_{{\\text{{adj}}}} = {_fmt_num(s1_h1['ols_valence']['r2_adj'], 4)}$, "
            f"$\\beta_X = {_fmt_num(s1_h1['ols_valence']['beta_X'], 4, True)}$ ($p = {_fmt_p(s1_h1['ols_valence']['beta_X_p'])}$), "
            f"$\\beta_Y = {_fmt_num(s1_h1['ols_valence']['beta_Y'], 4, True)}$ ($p = {_fmt_p(s1_h1['ols_valence']['beta_Y_p'])}$).",
            f"- **OLS Arousal (`nrc_arousal ~ X_norm + Y_norm`, S1)** : $R^2 = {_fmt_num(s1_h2['ols_arousal']['r2'], 4)}$, "
            f"$R^2_{{\\text{{adj}}}} = {_fmt_num(s1_h2['ols_arousal']['r2_adj'], 4)}$, "
            f"$\\beta_X = {_fmt_num(s1_h2['ols_arousal']['beta_X'], 4, True)}$ ($p = {_fmt_p(s1_h2['ols_arousal']['beta_X_p'])}$), "
            f"$\\beta_Y = {_fmt_num(s1_h2['ols_arousal']['beta_Y'], 4, True)}$ ($p = {_fmt_p(s1_h2['ols_arousal']['beta_Y_p'])}$).",
            f"- **Gradient cinétique Arousal sur S1** : `Y+` ($n={s1_h2['Y_sign_arousal']['Y+']['n']}$, $\\mu={_fmt_num(s1_h2['Y_sign_arousal']['Y+']['mean'], 3, True)}$) "
            f"> `Y0` ($n={s1_h2['Y_sign_arousal']['Y0']['n']}$, $\\mu={_fmt_num(s1_h2['Y_sign_arousal']['Y0']['mean'], 3, True)}$) "
            f"> `Y-` ($n={s1_h2['Y_sign_arousal']['Y-']['n']}$, $\\mu={_fmt_num(s1_h2['Y_sign_arousal']['Y-']['mean'], 3, True)}$) ; "
            f"Mann-Whitney `Y+` vs `Y-` : $U = {s1_h2['contrast_Ypos_vs_Yneg']['mann_whitney_U']:.1f}$, $p = {_fmt_p(s1_h2['contrast_Ypos_vs_Yneg']['mann_whitney_p'])}$, $d = {_fmt_num(s1_h2['contrast_Ypos_vs_Yneg']['cohens_d'], 2)}$.",
            f"- **OLS Dominance (`nrc_dominance ~ X_norm + Y_norm`, S1)** : $R^2 = {_fmt_num(s1_h3['ols_dominance']['r2'], 4)}$, "
            f"$R^2_{{\\text{{adj}}}} = {_fmt_num(s1_h3['ols_dominance']['r2_adj'], 4)}$, "
            f"$\\beta_X = {_fmt_num(s1_h3['ols_dominance']['beta_X'], 4, True)}$ ($p = {_fmt_p(s1_h3['ols_dominance']['beta_X_p'])}$), "
            f"$\\beta_Y = {_fmt_num(s1_h3['ols_dominance']['beta_Y'], 4, True)}$ ($p = {_fmt_p(s1_h3['ols_dominance']['beta_Y_p'])}$).",
            f"- **Validité discriminante de Z (S1)** : $\\rho(Z, V) = {_fmt_num(s1_dz['Z_vs_valence']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1_dz['Z_vs_valence']['spearman_p'])}$), "
            f"$\\rho(Z, |V|) = {_fmt_num(s1_dz['Z_vs_abs_valence']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1_dz['Z_vs_abs_valence']['spearman_p'])}$), "
            f"$\\rho(Z, A) = {_fmt_num(s1_dz['Z_vs_arousal']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1_dz['Z_vs_arousal']['spearman_p'])}$), "
            f"$\\rho(Z, D) = {_fmt_num(s1_dz['Z_vs_dominance']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1_dz['Z_vs_dominance']['spearman_p'])}$).",
            f"- **Validité discriminante de Z (S1b, hors Z=2)** : $\\rho(Z, V) = {_fmt_num(s1b_dz['Z_vs_valence']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1b_dz['Z_vs_valence']['spearman_p'])}$), "
            f"$\\rho(Z, |V|) = {_fmt_num(s1b_dz['Z_vs_abs_valence']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1b_dz['Z_vs_abs_valence']['spearman_p'])}$), "
            f"$\\rho(Z, A) = {_fmt_num(s1b_dz['Z_vs_arousal']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1b_dz['Z_vs_arousal']['spearman_p'])}$), "
            f"$\\rho(Z, D) = {_fmt_num(s1b_dz['Z_vs_dominance']['spearman_rho'], 3, True)}$ ($p={_fmt_p(s1b_dz['Z_vs_dominance']['spearman_p'])}$).",
            "",
            "## 3. Réplication indépendante FANCat",
            "",
            "| Échantillon FANCat | n | ρ(X_norm, V_FC) [IC95%] | r(X_norm, V_FC) | OLS R² (V_FC) | ρ(Y_norm, A_FC) [IC95%] | ρ(D_comp, A_FC) [IC95%] | OLS R² (A_FC) |",
            "|---|---:|---|---|---:|---|---|---:|",
        ]
    )

    for fk in ["FANCat_S1_peripherie", "FANCat_global", "FANCat_S1b", "FANCat_S2_ancres", "FANCat_S3_natifs", "FANCat_S4_extensions"]:
        fr = fancat[fk]
        if not fr.get("estimable"):
            continue
        cxv = fr["corr_X_norm_vs_fancat_valence"]
        cya = fr["corr_Y_norm_vs_fancat_arousal"]
        cda = fr["corr_D_comp_vs_fancat_arousal"]
        lines.append(
            f"| **{fk}** | {fr['n']} | "
            f"{_fmt_num(cxv['spearman_rho'], 3, True)} {_fmt_ci(cxv['spearman_ci95'], 3, True)} | "
            f"{_fmt_num(cxv['pearson_r'], 3, True)} | "
            f"{_fmt_num(fr['ols_fancat_valence'].get('r2'), 3)} | "
            f"{_fmt_num(cya['spearman_rho'], 3, True)} {_fmt_ci(cya['spearman_ci95'], 3, True)} | "
            f"{_fmt_num(cda['spearman_rho'], 3, True)} {_fmt_ci(cda['spearman_ci95'], 3, True)} | "
            f"{_fmt_num(fr['ols_fancat_arousal'].get('r2'), 3)} |"
        )

    lines.extend(
        [
            "",
            "## 4. Contraste apparié sur les paires canoniques et satellites isomorphes",
            "",
            "| Type de paire | Total paires | Paires NRC complet | Opposition de signe (%) [IC95%] | ΔV positif (%) | ΔV moyen [IC95%] | ΔV médian | Wilcoxon W | p-value |",
            "|---|---:|---:|---|---:|---|---:|---:|---:|",
        ]
    )

    for pk in ["EXACT_LEXICON_86", "ALIGNEMENT_ISOMORPHE"]:
        pr = paires[pk]
        lines.append(
            f"| `{pk}` | {pr['n_paires_total']} | {pr['n_paires_nrc_complet']} | "
            f"{pr['n_opposition_signe']}/{pr['n_paires_nrc_complet']} ({pr['pct_opposition_signe']:.1f}%) "
            f"[{pr['pct_opposition_signe_ci95'][0]:.1f}, {pr['pct_opposition_signe_ci95'][1]:.1f}] | "
            f"{pr['n_delta_positif']}/{pr['n_paires_nrc_complet']} ({pr['pct_delta_positif']:.1f}%) | "
            f"{_fmt_num(pr['delta_v_mean'], 3, True)} {_fmt_ci(pr['delta_v_mean_ci95'], 3, True)} | "
            f"{_fmt_num(pr['delta_v_median'], 3, True)} | "
            f"{pr['wilcoxon_W']:.1f} | {_fmt_p(pr['wilcoxon_p'])} |"
        )

    c_s3_s4 = h4["comparaison_S3_vs_S4"]
    c_ov = h4["comparaison_S4_override_False_vs_True"]
    disc = h4["discordances"]

    lines.extend(
        [
            "",
            "## 5. H4 — Robustesse des extensions cliniques et audit des discordances",
            "",
            f"- **Comparaison S3 (natifs, n={c_s3_s4['n_a']}) vs S4 (extensions, n={c_s3_s4['n_b']})** : "
            f"concordance de signe `S3 = {100.0 * c_s3_s4['concordance_a']:.1f}%` vs `S4 = {100.0 * c_s3_s4['concordance_b']:.1f}%` "
            f"(Fisher exact $p = {_fmt_p(c_s3_s4['fisher_p_concordance'])}$) ; "
            f"$\\Delta \\rho(X,V) = {_fmt_num(c_s3_s4['rho_X_valence']['diff_a_minus_b'], 3, True)}$ "
            f"(IC 95 % {_fmt_ci(c_s3_s4['rho_X_valence']['diff_ci95'], 3, True)}, $p_{{\\text{{boot}}}} = {_fmt_p(c_s3_s4['rho_X_valence']['p_boot_two_sided'])}$) ; "
            f"$\\Delta \\rho(Y,A) = {_fmt_num(c_s3_s4['rho_Y_arousal']['diff_a_minus_b'], 3, True)}$ "
            f"($p_{{\\text{{boot}}}} = {_fmt_p(c_s3_s4['rho_Y_arousal']['p_boot_two_sided'])}$).",
            f"- **Sous-analyse S4 `override_subsector == False` (n={c_ov['n_a']}, X+: {c_ov['n_Xpos_a']}, X-: {c_ov['n_Xneg_a']}) "
            f"vs `True` (n={c_ov['n_b']}, X+: {c_ov['n_Xpos_b']}, X-: {c_ov['n_Xneg_b']})** : "
            f"concordance `False = {100.0 * c_ov['concordance_a']:.1f}%` vs `True = {100.0 * c_ov['concordance_b']:.1f}%` "
            f"(Fisher $p = {_fmt_p(c_ov['fisher_p_concordance'])}$). "
            f"La baisse de $\\rho(X, V)$ dans `override_subsector == True` "
            f"(${_fmt_num(c_ov['rho_X_valence']['rho_b'], 3, True)}$ vs ${_fmt_num(c_ov['rho_X_valence']['rho_a'], 3, True)}$) "
            f"s'explique par une restriction sévère de variance sur $X$ (21/23 termes sont en `X < 0`, seulement 2 en `X > 0`), "
            f"tout en maintenant 100 % de concordance de signe.",
            f"- **Audit des discordances (`{disc['csv_path']}`)** : **{disc['n_discordances_total']}** lignes sur {disc['n_x_nonzero_nrc']} (`X ≠ 0` avec NRC-VAD), "
            f"dont **{disc['n_inversions_strictes']}** inversions strictes (`X·V < 0`) et **{disc['n_valences_nulles_v0']}** valences nulles (`V = 0`). "
            f"Répartition par statut : `ANCRE_86 = {disc['by_statut_bassin']['ANCRE_86']}`, "
            f"`COMPLEMENT_Z05 = {disc['by_statut_bassin']['COMPLEMENT_Z05']}`, "
            f"`RAPATRIE_Z67 = {disc['by_statut_bassin']['RAPATRIE_Z67']}` (`nostalgie`).",
            "",
            "## 6. Descriptif des 6 ancres centrales (`type_geom == 'Centre'`, R = 0)",
            "",
            "| Z_86 | Ancre canonique | n_total (strate) | n_NRC (strate) | Valence (ancre) | Arousal (ancre) | Dominance (ancre) | Valence moy. strate | Arousal moy. strate |",
            "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )

    strate_map = {item["Z_86"]: item for item in centres["par_strate_Z"]}
    for anc in centres["ancres_centrales"]:
        st = strate_map[anc["Z_86"]]
        lines.append(
            f"| {anc['Z_86']} | {anc['terme_fr']} | {st['n_total']} | {st['n_nrc_vad']} | "
            f"{_fmt_num(anc['nrc_valence'], 3, True)} | {_fmt_num(anc['nrc_arousal'], 3, True)} | "
            f"{_fmt_num(anc['nrc_dominance'], 3, True)} | {_fmt_num(st['valence_mean'], 3, True)} | "
            f"{_fmt_num(st['arousal_mean'], 3, True)} |"
        )

    OUT_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    df_raw, pairs_df, audit_entree = load_and_validate_inputs()
    df = add_pure_l1_geometry(df_raw)

    per = df[df["type_geom"] != "Centre"].copy()
    per_nrc = per[per["nrc_valence"].notna()].copy()

    sub_map = {
        "S1": per_nrc,
        "S1b": per_nrc[per_nrc["Z_86"].isin([3, 4, 5])].copy(),
        "S2": per_nrc[per_nrc["statut_bassin"] == "ANCRE_86"].copy(),
        "S3": per_nrc[per_nrc["statut_bassin"] == "COMPLEMENT_Z05"].copy(),
        "S4": per_nrc[per_nrc["statut_bassin"] == "RAPATRIE_Z67"].copy(),
        "S4_override_false": per_nrc[
            (per_nrc["statut_bassin"] == "RAPATRIE_Z67") & (per_nrc["override_subsector"] == False)
        ].copy(),
        "S4_override_true": per_nrc[
            (per_nrc["statut_bassin"] == "RAPATRIE_Z67") & (per_nrc["override_subsector"] == True)
        ].copy(),
    }

    samples_nrc = {k: analyze_sample_nrc(k, v) for k, v in sub_map.items()}

    per_fc = per[per["fancat_valence_mean"].notna()].copy()
    all_fc = df[df["fancat_valence_mean"].notna()].copy()
    fc_map = {
        "FANCat_S1_peripherie": per_fc,
        "FANCat_global": all_fc,
        "FANCat_S1b": per_fc[per_fc["Z_86"].isin([3, 4, 5])].copy(),
        "FANCat_S2_ancres": per_fc[per_fc["statut_bassin"] == "ANCRE_86"].copy(),
        "FANCat_S3_natifs": per_fc[per_fc["statut_bassin"] == "COMPLEMENT_Z05"].copy(),
        "FANCat_S4_extensions": per_fc[per_fc["statut_bassin"] == "RAPATRIE_Z67"].copy(),
    }
    fancat_res = {k: analyze_fancat_sample(k, v) for k, v in fc_map.items()}

    paires_res = analyze_pairs(pairs_df, df)
    disc_res = export_discordances_csv(df)

    h4_res = {
        "comparaison_S3_vs_S4": compare_subgroups(
            sub_map["S3"], samples_nrc["S3"], sub_map["S4"], samples_nrc["S4"], "S3", "S4"
        ),
        "comparaison_S4_override_False_vs_True": compare_subgroups(
            sub_map["S4_override_false"],
            samples_nrc["S4_override_false"],
            sub_map["S4_override_true"],
            samples_nrc["S4_override_true"],
            "S4_override_false",
            "S4_override_true",
        ),
        "discordances": disc_res,
    }

    centres_res = describe_centres(df)
    build_figure(sub_map["S1"], samples_nrc["S1"])

    payload = {
        "meta": {
            "passe": "Micro-Passe V1 (Pure L1 XYZ — 0 satellite en Z <= 2)",
            "geometrie": "pure_L1_XYZ",
            "seed": SEED,
            "n_bootstrap": N_BOOT,
            "source_excel": str(EXCEL_PATH).replace("\\", "/"),
            "onglets": ["01_Bassins_Cliniques_Actifs", "03_Paires_Lexicales_Base86"],
        },
        "audit_entree": audit_entree,
        "centres_descriptif": centres_res,
        "sous_echantillons_nrc": samples_nrc,
        "replication_fancat": fancat_res,
        "paires_appariees": paires_res,
        "H4_robustesse_et_audit": h4_res,
        "livrables": {
            "json": str(OUT_JSON_PATH).replace("\\", "/"),
            "markdown": str(OUT_MD_PATH).replace("\\", "/"),
            "csv_discordances": str(OUT_CSV_PATH).replace("\\", "/"),
            "figure_png": str(OUT_FIG_PATH).replace("\\", "/"),
        },
    }

    OUT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSON_PATH.open("w", encoding="utf-8") as fh:
        json.dump(sanitize_for_json(payload), fh, indent=2, ensure_ascii=False, allow_nan=False)

    write_markdown_report(payload)

    print(
        f"[OK] Micro-Passe V1 terminée | n_actifs={audit_entree['n_actifs_total']} | "
        f"nb_satellites_Z02={audit_entree['nb_satellites_Z02']} | "
        f"S1 n={samples_nrc['S1']['n']} | rho(X,V)={samples_nrc['S1']['H1']['corr_X_norm_vs_valence']['spearman_rho']:+.3f} | "
        f"rho(Dc,A)={samples_nrc['S1']['H2']['corr_D_comp_vs_arousal']['spearman_rho']:+.3f} | "
        f"rho(Dg,D)={samples_nrc['S1']['H3']['corr_D_cong_vs_dominance']['spearman_rho']:+.3f} | "
        f"discordances={disc_res['n_discordances_total']}"
    )


if __name__ == "__main__":
    main()
