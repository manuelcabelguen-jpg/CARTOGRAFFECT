#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe P1 — Modèle probabiliste bayésien hybride (LLM + NRC-VAD + FANCat + DIMA)
sur la géométrie pure L1 (X, Y, Z) de la Base 86 (Z ∈ {0..5}).

Combine de façon non circulaire et reproductible :
  1. Les normes empiriques du dépôt (NRC-VAD v2.1, FANCat, DIMA) calibrées en
     leave-one-out sur la Base 86 (sans fuite de l'item évalué).
  2. Les connaissances sémantiques/cliniques structurées issues de
     `config/llm_probabilistic_enrichment.json` (ajouts Set 4 / LLM + annotations
     indépendantes sur les termes discordants/ambigus).

Produit pour chaque terme :
  - la distribution probabiliste normalisée `P(bassin | terme)` sur les 75 bassins Z=3..5,
  - l'entropie normalisée d'incertitude `H_norm ∈ [0, 1]`,
  - le Top-3 des bassins concurrents et le ratio bayésien de reclassement,
  - les coordonnées L1 exactes `(px, py, pz)` pour le visualiseur HTML.

Gouvernance :
  - Sanctuarisation stricte `Z <= 2` (`0` satellite sur `#1..#11`).
  - Ne modifie jamais les fichiers formels ni `data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`.
  - Support heuristique de recherche : ne constitue pas un instrument diagnostique.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np
import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

DEFAULT_BASE86_XLSX = REPO_ROOT / "data" / "CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx"
DEFAULT_CORPUS_2141_CSV = (
    REPO_ROOT
    / "data"
    / "raw"
    / "CARTOGRAFFECT_BASE_REDUITE_CATEGORIELLE"
    / "CARTOGRAFFECT_BASE_REDUITE_COMPLETE_2141.csv"
)
DEFAULT_NRC_VAD_TXT = REPO_ROOT / "data" / "raw" / "NRC-VAD-Lexicon-v2.1.txt"
DEFAULT_ENRICHMENT_JSON = REPO_ROOT / "config" / "llm_probabilistic_enrichment.json"

HEURISTIC_DISCLAIMER = (
    "Avertissement heuristique : cet atlas probabiliste hybride (LLM + NRC-VAD + "
    "FANCat + DIMA) est un support descriptif et exploratoire pré-validation "
    "humaine ; il ne constitue pas un instrument diagnostique ni une étiquette "
    "nosographique clinique."
)


def _clean_zero(val: float) -> float:
    return 0.0 if abs(val) < 1e-12 else float(val)


def _float_or_none(val: Any) -> float | None:
    if val is None or val == "":
        return None
    f = float(val)
    return f if math.isfinite(f) else None


def _norm_text(text: Any) -> str:
    return str(text or "").strip().lower()


def _logsumexp(arr: np.ndarray) -> float:
    m = float(np.max(arr))
    return m + math.log(float(np.sum(np.exp(arr - m))))


def _edge_of_point(px: float, py: float) -> str:
    if abs(px) <= 1e-12 and abs(py) <= 1e-12:
        return "CENTRE"
    if px <= 0 and py >= 0:
        return "NW"
    if px >= 0 and py <= 0:
        return "SE"
    if px >= 0 and py >= 0:
        return "NE"
    return "SW"


def load_base86_dataset(
    xlsx_path: Path = DEFAULT_BASE86_XLSX,
) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]], set[str]]:
    """Charge en lecture seule les 582 entrées actives, les 86 ancres et les 70 modulateurs."""
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"Classeur Base 86 introuvable : {xlsx_path}")

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        ws = wb["01_Bassins_Cliniques_Actifs"]
        it = ws.iter_rows(values_only=True)
        hdr = [str(c) for c in next(it)]
        active_rows: list[dict[str, Any]] = []
        anchors_by_id: dict[int, dict[str, Any]] = {}
        for raw in it:
            if all(v is None for v in raw):
                continue
            row = dict(zip(hdr, raw))
            active_rows.append(row)
            if row.get("statut_bassin") == "ANCRE_86":
                aid = int(row["ancre_86_id"])
                x = int(row["X_86"])
                y = int(row["Y_86"])
                z = int(row["Z_86"])
                r_l1 = abs(x) + abs(y)
                anchors_by_id[aid] = {
                    "id": aid,
                    "terme_fr": str(row["terme_fr"]).strip(),
                    "terme_fr_norm": _norm_text(row.get("terme_fr_norm") or row["terme_fr"]),
                    "X": x,
                    "Y": y,
                    "Z": z,
                    "R": r_l1,
                    "X_norm": (x / r_l1) if r_l1 > 0 else 0.0,
                    "Y_norm": (y / r_l1) if r_l1 > 0 else 0.0,
                    "type_geom": str(row["type_geom"]),
                    "subsector": str(row.get("subsector_17_v3") or ""),
                    "polarite": str(row.get("polarite_hedonique_ancre") or ""),
                    "type_symetrie": str(row.get("type_symetrie_base86") or ""),
                    "antagoniste_id": int(row["antagoniste_regulateur_86_id"]),
                }

        modulators: set[str] = set()
        if "04_Modulateurs_Set4_70" in wb.sheetnames:
            ws_mod = wb["04_Modulateurs_Set4_70"]
            it_mod = ws_mod.iter_rows(values_only=True)
            hdr_mod = [str(c) for c in next(it_mod)]
            for raw in it_mod:
                if all(v is None for v in raw):
                    continue
                rm = dict(zip(hdr_mod, raw))
                modulators.add(_norm_text(rm.get("terme_fr_norm") or rm.get("terme_fr")))
    finally:
        wb.close()

    if len(anchors_by_id) != 86:
        raise ValueError(f"Attendu 86 ancres Base 86, obtenu {len(anchors_by_id)}")
    return active_rows, anchors_by_id, modulators


def load_set4_lookup(csv_path: Path = DEFAULT_CORPUS_2141_CSV) -> dict[str, dict[str, Any]]:
    """Charge l'index des 1 394 termes `RESTANT_SET4_HORS_GRILLE` du corpus 2 141."""
    if not csv_path.is_file():
        return {}
    out: dict[str, dict[str, Any]] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=";")
        for r in reader:
            if r.get("registre_lexicon") != "RESTANT_SET4_HORS_GRILLE":
                continue
            tn = _norm_text(r.get("terme_fr_norm") or r.get("terme_fr"))
            if not tn:
                continue
            out[tn] = {
                "id_global": str(r.get("id_global") or ""),
                "terme_fr": str(r.get("terme_fr") or "").strip(),
                "nrc_valence": _float_or_none(r.get("nrc_valence")),
                "nrc_arousal": _float_or_none(r.get("nrc_arousal")),
                "nrc_dominance": _float_or_none(r.get("nrc_dominance")),
                "fancat_valence_mean": _float_or_none(r.get("fancat_valence_mean")),
                "fancat_arousal_mean": _float_or_none(r.get("fancat_arousal_mean")),
                "dima_classe_principale": (str(r.get("dima_classe_principale") or "").strip() or None),
                "sources": str(r.get("sources") or ""),
                "termes_en_sources": str(r.get("termes_en_sources") or ""),
            }
    return out


def load_nrc_vad_lexicon(nrc_path: Path = DEFAULT_NRC_VAD_TXT) -> dict[str, tuple[float, float, float]]:
    """Charge `NRC-VAD-Lexicon-v2.1.txt` pour ancrage empirique des termes enrichis."""
    if not nrc_path.is_file():
        return {}
    out: dict[str, tuple[float, float, float]] = {}
    with nrc_path.open("r", encoding="utf-8") as fh:
        next(fh, None)
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 4:
                out[parts[0].strip().lower()] = (
                    float(parts[1]),
                    float(parts[2]),
                    float(parts[3]),
                )
    return out


@dataclass(frozen=True)
class LinearRidgeCalibrator:
    weights: np.ndarray  # [intercept, beta_X, beta_Y]
    sigma: float
    r2: float
    n_obs: int

    def predict(self, x_norm: float, y_norm: float) -> float:
        return float(self.weights[0] + self.weights[1] * x_norm + self.weights[2] * y_norm)


def _fit_ridge_xy(
    xs: list[float], ys: list[float], targets: list[float], ridge_alpha: float = 1e-3
) -> LinearRidgeCalibrator:
    x_arr = np.column_stack([np.ones(len(xs)), np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)])
    y_arr = np.asarray(targets, dtype=float)
    xtx = x_arr.T @ x_arr + ridge_alpha * np.diag([0.0, 1.0, 1.0])
    w = np.linalg.solve(xtx, x_arr.T @ y_arr)
    preds = x_arr @ w
    resid = y_arr - preds
    ss_res = float(np.sum(resid * resid))
    ss_tot = float(np.sum((y_arr - float(np.mean(y_arr))) ** 2))
    r2 = (1.0 - ss_res / ss_tot) if ss_tot > 1e-12 else 0.0
    sigma = max(0.18, math.sqrt(ss_res / max(len(y_arr) - 3, 1)))
    return LinearRidgeCalibrator(weights=w, sigma=sigma, r2=r2, n_obs=len(y_arr))


class HybridBayesianAffectModel:
    """
    Modèle bayésien hybride calibré en leave-one-out sur la Base 86 (Z=3..5).

    Combine :
      - la régression empirique NRC-VAD / FANCat sur `(X_norm, Y_norm)` + priors
        Empirical Bayes par bassin (avec exclusion leave-one-out de l'item),
      - les probabilités catégorielles DIMA lissées (Dirichlet-Multinomiale),
      - les coordonnées sémantiques LLM / structurelles `(x_llm, y_llm, z_llm)`.
    """

    def __init__(
        self,
        active_rows: list[dict[str, Any]],
        anchors_by_id: dict[int, dict[str, Any]],
    ) -> None:
        self.active_rows = active_rows
        self.anchors_by_id = anchors_by_id
        self.basin_ids_z35: list[int] = sorted(
            aid for aid, a in anchors_by_id.items() if a["Z"] in (3, 4, 5)
        )
        self.basin_idx_map: dict[int, int] = {aid: i for i, aid in enumerate(self.basin_ids_z35)}

        # Calibration linéaire sur périphérie active (Z in {2..5}, R > 0)
        xs_v, ys_v, v_vals, a_vals, d_vals = [], [], [], [], []
        xs_fc, ys_fc, fc_v_vals, fc_a_vals = [], [], [], []

        self._basin_vad_sums: dict[int, list[float]] = {aid: [0.0, 0.0, 0.0, 0.0] for aid in self.basin_ids_z35}
        self._basin_fc_sums: dict[int, list[float]] = {aid: [0.0, 0.0, 0.0] for aid in self.basin_ids_z35}
        self._dima_by_basin: dict[int, dict[str, int]] = {aid: {} for aid in self.basin_ids_z35}
        self._dima_basin_totals: dict[int, int] = {aid: 0 for aid in self.basin_ids_z35}
        self._dima_by_subsector: dict[str, dict[str, int]] = {}
        self._dima_subsector_totals: dict[str, int] = {}
        self._dima_vocab: set[str] = set()

        for row in active_rows:
            aid = int(row["ancre_86_id"])
            anc = anchors_by_id[aid]
            z = anc["Z"]
            v = _float_or_none(row.get("nrc_valence"))
            ar = _float_or_none(row.get("nrc_arousal"))
            dom = _float_or_none(row.get("nrc_dominance"))
            fcv = _float_or_none(row.get("fancat_valence_mean"))
            fca = _float_or_none(row.get("fancat_arousal_mean"))
            dima = str(row.get("dima_classe_principale") or "").strip() or None

            if z >= 2 and anc["R"] > 0:
                if v is not None and ar is not None and dom is not None:
                    xs_v.append(anc["X_norm"])
                    ys_v.append(anc["Y_norm"])
                    v_vals.append(v)
                    a_vals.append(ar)
                    d_vals.append(dom)
                if fcv is not None and fca is not None:
                    xs_fc.append(anc["X_norm"])
                    ys_fc.append(anc["Y_norm"])
                    fc_v_vals.append((fcv - 5.0) / 4.0)
                    fc_a_vals.append((fca - 5.0) / 4.0)

            if aid in self.basin_idx_map:
                if v is not None and ar is not None and dom is not None:
                    s = self._basin_vad_sums[aid]
                    s[0] += v
                    s[1] += ar
                    s[2] += dom
                    s[3] += 1.0
                if fcv is not None and fca is not None:
                    sf = self._basin_fc_sums[aid]
                    sf[0] += (fcv - 5.0) / 4.0
                    sf[1] += (fca - 5.0) / 4.0
                    sf[2] += 1.0
                if dima is not None:
                    self._dima_vocab.add(dima)
                    self._dima_by_basin[aid][dima] = self._dima_by_basin[aid].get(dima, 0) + 1
                    self._dima_basin_totals[aid] += 1
                    sub = anc["subsector"]
                    self._dima_by_subsector.setdefault(sub, {})
                    self._dima_by_subsector[sub][dima] = self._dima_by_subsector[sub].get(dima, 0) + 1
                    self._dima_subsector_totals[sub] = self._dima_subsector_totals.get(sub, 0) + 1

        self.cal_v = _fit_ridge_xy(xs_v, ys_v, v_vals)
        self.cal_a = _fit_ridge_xy(xs_v, ys_v, a_vals)
        self.cal_d = _fit_ridge_xy(xs_v, ys_v, d_vals)
        self.cal_fc_v = _fit_ridge_xy(xs_fc, ys_fc, fc_v_vals)
        self.cal_fc_a = _fit_ridge_xy(xs_fc, ys_fc, fc_a_vals)

        # Moyennes globales centrales (Z in {3,4,5}, R == 0) comme fallback
        self.centre_vad_prior = (
            float(np.mean(v_vals)) if v_vals else 0.0,
            float(np.mean(a_vals)) if a_vals else 0.0,
            float(np.mean(d_vals)) if d_vals else 0.0,
        )

    def calibration_summary(self) -> dict[str, Any]:
        return {
            "n_bassins_cibles_z35": len(self.basin_ids_z35),
            "nrc_vad": {
                "n_obs_peripherie": self.cal_v.n_obs,
                "r2_valence": round(self.cal_v.r2, 4),
                "r2_arousal": round(self.cal_a.r2, 4),
                "r2_dominance": round(self.cal_d.r2, 4),
                "sigma_v": round(self.cal_v.sigma, 4),
                "sigma_a": round(self.cal_a.sigma, 4),
                "sigma_d": round(self.cal_d.sigma, 4),
            },
            "fancat": {
                "n_obs_peripherie": self.cal_fc_v.n_obs,
                "r2_valence": round(self.cal_fc_v.r2, 4),
                "r2_arousal": round(self.cal_fc_a.r2, 4),
                "sigma_v_norm": round(self.cal_fc_v.sigma, 4),
                "sigma_a_norm": round(self.cal_fc_a.sigma, 4),
            },
            "dima": {
                "n_classes_distinctes": len(self._dima_vocab),
            },
        }

    def _basin_expected_vad_loo(
        self,
        aid: int,
        exclude_aid: int | None,
        v_obs: float | None,
        a_obs: float | None,
        d_obs: float | None,
    ) -> tuple[float, float, float]:
        anc = self.anchors_by_id[aid]
        if anc["R"] > 0:
            v_reg = self.cal_v.predict(anc["X_norm"], anc["Y_norm"])
            a_reg = self.cal_a.predict(anc["X_norm"], anc["Y_norm"])
            d_reg = self.cal_d.predict(anc["X_norm"], anc["Y_norm"])
        else:
            v_reg, a_reg, d_reg = self.centre_vad_prior

        sv, sa, sd, cnt = self._basin_vad_sums[aid]
        if exclude_aid == aid and v_obs is not None and a_obs is not None and d_obs is not None:
            sv -= v_obs
            sa -= a_obs
            sd -= d_obs
            cnt -= 1.0

        if cnt <= 0.0:
            return v_reg, a_reg, d_reg
        # Empirical Bayes shrinkage: plus fort pour les centres (R=0) que pour la périphérie
        k_prior = 2.0 if anc["R"] == 0 else 8.0
        w_emp = cnt / (cnt + k_prior)
        return (
            w_emp * (sv / cnt) + (1.0 - w_emp) * v_reg,
            w_emp * (sa / cnt) + (1.0 - w_emp) * a_reg,
            w_emp * (sd / cnt) + (1.0 - w_emp) * d_reg,
        )

    def _basin_expected_fc_loo(
        self,
        aid: int,
        exclude_aid: int | None,
        fcv_norm_obs: float | None,
        fca_norm_obs: float | None,
    ) -> tuple[float, float]:
        anc = self.anchors_by_id[aid]
        v_reg = self.cal_fc_v.predict(anc["X_norm"], anc["Y_norm"]) if anc["R"] > 0 else 0.0
        a_reg = self.cal_fc_a.predict(anc["X_norm"], anc["Y_norm"]) if anc["R"] > 0 else 0.0
        sv, sa, cnt = self._basin_fc_sums[aid]
        if exclude_aid == aid and fcv_norm_obs is not None and fca_norm_obs is not None:
            sv -= fcv_norm_obs
            sa -= fca_norm_obs
            cnt -= 1.0
        if cnt <= 0.0:
            return v_reg, a_reg
        w_emp = cnt / (cnt + 6.0)
        return (
            w_emp * (sv / cnt) + (1.0 - w_emp) * v_reg,
            w_emp * (sa / cnt) + (1.0 - w_emp) * a_reg,
        )

    def _dima_log_prob_loo(
        self,
        aid: int,
        dima_cls: str | None,
        exclude_aid: int | None,
    ) -> float:
        if dima_cls is None:
            return 0.0
        k = max(len(self._dima_vocab) + 1, 2)
        alpha = 0.25
        anc = self.anchors_by_id[aid]
        sub = anc["subsector"]

        c_b = self._dima_by_basin[aid].get(dima_cls, 0)
        n_b = self._dima_basin_totals[aid]
        c_s = self._dima_by_subsector.get(sub, {}).get(dima_cls, 0)
        n_s = self._dima_subsector_totals.get(sub, 0)

        if exclude_aid == aid:
            c_b = max(0, c_b - 1)
            n_b = max(0, n_b - 1)
            c_s = max(0, c_s - 1)
            n_s = max(0, n_s - 1)

        p_basin = (c_b + alpha) / (n_b + alpha * k)
        p_sub = (c_s + alpha) / (n_s + alpha * k)
        return math.log(0.60 * p_basin + 0.40 * p_sub)

    def score_item(
        self,
        *,
        x_llm: float,
        y_llm: float,
        z_llm: int,
        is_explicit_llm: bool,
        v_obs: float | None,
        a_obs: float | None,
        d_obs: float | None,
        fc_v_obs: float | None,
        fc_a_obs: float | None,
        dima_cls: str | None,
        exclude_aid: int | None = None,
    ) -> dict[str, Any]:
        """
        Calcule `P(bassin | terme)` sur les 75 bassins `Z ∈ {3, 4, 5}` par fusion
        bayésienne de la vraisemblance sémantique LLM et des vraisemblances empiriques.
        """
        n_basins = len(self.basin_ids_z35)
        log_post = np.zeros(n_basins, dtype=float)
        ll_llm_vec = np.zeros(n_basins, dtype=float)
        ll_vad_vec = np.zeros(n_basins, dtype=float)
        ll_fc_vec = np.zeros(n_basins, dtype=float)
        ll_dima_vec = np.zeros(n_basins, dtype=float)

        fcv_norm = ((fc_v_obs - 5.0) / 4.0) if fc_v_obs is not None else None
        fca_norm = ((fc_a_obs - 5.0) / 4.0) if fc_a_obs is not None else None

        # Températures calibrées selon le statut d'annotation LLM explicite vs prior structurel
        tau_xy = 0.25 if is_explicit_llm else 0.42
        sigma_z = 0.65 if is_explicit_llm else 0.85
        llm_is_centre = (abs(x_llm) <= 1e-9 and abs(y_llm) <= 1e-9)

        for i, aid in enumerate(self.basin_ids_z35):
            anc = self.anchors_by_id[aid]
            bx, by, bz = anc["X_norm"], anc["Y_norm"], anc["Z"]
            b_is_centre = (anc["R"] == 0)

            # 1) Vraisemblance sémantique (X, Y, Z)
            if llm_is_centre != b_is_centre:
                ll_geom = -3.8
            else:
                d_l1 = abs(x_llm - bx) + abs(y_llm - by)
                ll_geom = -(d_l1 / tau_xy) - 0.5 * (((z_llm - bz) / sigma_z) ** 2)
                if not llm_is_centre and x_llm * bx < -1e-6:
                    ll_geom -= 1.8

            # 2) Vraisemblance NRC-VAD (leave-one-out)
            ll_vad = 0.0
            if v_obs is not None and a_obs is not None and d_obs is not None:
                ev, ea, ed = self._basin_expected_vad_loo(aid, exclude_aid, v_obs, a_obs, d_obs)
                ll_v = -0.5 * (((v_obs - ev) / self.cal_v.sigma) ** 2)
                ll_a = -0.5 * (((a_obs - ea) / self.cal_a.sigma) ** 2)
                ll_d = -0.5 * (((d_obs - ed) / self.cal_d.sigma) ** 2)
                ll_vad = 1.15 * ll_v + 0.65 * ll_d + 0.35 * ll_a

            # 3) Vraisemblance FANCat (leave-one-out)
            ll_fc = 0.0
            if fcv_norm is not None and fca_norm is not None:
                efv, efa = self._basin_expected_fc_loo(aid, exclude_aid, fcv_norm, fca_norm)
                ll_fv = -0.5 * (((fcv_norm - efv) / self.cal_fc_v.sigma) ** 2)
                ll_fa = -0.5 * (((fca_norm - efa) / self.cal_fc_a.sigma) ** 2)
                ll_fc = 0.75 * ll_fv + 0.25 * ll_fa

            # 4) Vraisemblance catégorielle DIMA (leave-one-out)
            ll_dima = 0.55 * self._dima_log_prob_loo(aid, dima_cls, exclude_aid)

            ll_llm_vec[i] = ll_geom
            ll_vad_vec[i] = ll_vad
            ll_fc_vec[i] = ll_fc
            ll_dima_vec[i] = ll_dima
            log_post[i] = ll_geom + ll_vad + ll_fc + ll_dima

        lse = _logsumexp(log_post)
        probs = np.exp(log_post - lse)
        probs = probs / float(np.sum(probs))

        # Entropie de Shannon normalisée sur 75 bassins
        nz = probs > 1e-15
        h_raw = -float(np.sum(probs[nz] * np.log2(probs[nz])))
        h_norm = max(0.0, min(1.0, h_raw / math.log2(n_basins)))

        order = np.argsort(-probs, kind="mergesort")
        top_idx = int(order[0])
        top_aid = self.basin_ids_z35[top_idx]
        p_top1 = float(probs[top_idx])

        top3 = []
        for idx in order[:3]:
            b_aid = self.basin_ids_z35[int(idx)]
            b_anc = self.anchors_by_id[b_aid]
            top3.append({
                "ancre_86_id": b_aid,
                "label_fr": b_anc["terme_fr"],
                "coord": [b_anc["X"], b_anc["Y"], b_anc["Z"]],
                "prob": round(float(probs[int(idx)]), 6),
            })

        return {
            "probs": probs,
            "bassin_top1_id": top_aid,
            "p_top1": p_top1,
            "entropie_H_norm": h_norm,
            "top3": top3,
            "ll_top1": {
                "llm": round(float(ll_llm_vec[top_idx]), 4),
                "vad": round(float(ll_vad_vec[top_idx]), 4),
                "fancat": round(float(ll_fc_vec[top_idx]), 4),
                "dima": round(float(ll_dima_vec[top_idx]), 4),
            },
        }


def _perimeter_neighbors_l1(x: int, y: int, z: int) -> list[tuple[int, int]]:
    """Retourne les 2 voisins élémentaires sur le losange |X|+|Y|=2Z-2 (distance L1=2)."""
    r = 2 * z - 2
    if x == 0 and y == r:
        return [(-1, r - 1), (1, r - 1)]
    if x == 0 and y == -r:
        return [(-1, -r + 1), (1, -r + 1)]
    if x == r and y == 0:
        return [(r - 1, 1), (r - 1, -1)]
    if x == -r and y == 0:
        return [(-r + 1, 1), (-r + 1, -1)]
    if x < 0 and y > 0:
        return [(x + 1, y + 1), (x - 1, y - 1)]
    if x > 0 and y > 0:
        return [(x - 1, y + 1), (x + 1, y - 1)]
    if x > 0 and y < 0:
        return [(x - 1, y - 1), (x + 1, y + 1)]
    return [(x + 1, y - 1), (x - 1, y + 1)]


def compute_atlas_l1_positions(
    entries: list[dict[str, Any]],
    anchors_by_id: dict[int, dict[str, Any]],
) -> float:
    """
    Calcule les coordonnées continues exactes `(px, py, pz)` sur l'arête L1
    `|px| + |py| = 2Z - 2` pour toutes les entrées de l'atlas probabiliste.
    Retourne l'erreur maximale L1 observée.
    """
    by_anchor: dict[int, list[dict[str, Any]]] = {aid: [] for aid in anchors_by_id}
    for e in entries:
        aid = int(e["ancre_86_id"])
        e["pz"] = anchors_by_id[aid]["Z"]
        if e["is_anchor"]:
            anc = anchors_by_id[aid]
            e["px"] = float(anc["X"])
            e["py"] = float(anc["Y"])
            e["edge"] = _edge_of_point(e["px"], e["py"])
        else:
            by_anchor[aid].append(e)

    max_l1_err = 0.0
    for aid, sats in by_anchor.items():
        anc = anchors_by_id[aid]
        ax, ay, z = anc["X"], anc["Y"], anc["Z"]
        if not sats:
            continue
        if z <= 2:
            raise ValueError(f"Violation sanctuaire Z<=2 sur ancre #{aid} ({len(sats)} satellites).")

        sats_sorted = sorted(
            sats,
            key=lambda s: (
                0 if s["statut_atlas"] in ("COMPLEMENT_Z05", "RAPATRIE_Z67") else 1,
                -float(s["p_top1"]),
                s["terme_fr_norm"],
            ),
        )

        if anc["R"] == 0:
            # Bassin central : anneau autour de (0, 0, Z)
            n_sat = len(sats_sorted)
            for idx, s in enumerate(sats_sorted):
                ring = idx // 14
                pos_in_ring = idx % 14
                count_in_ring = min(14, n_sat - ring * 14)
                angle = (2.0 * math.pi * pos_in_ring) / max(count_in_ring, 1) + ring * 0.23
                rad = 0.34 + 0.14 * ring
                s["px"] = round(_clean_zero(rad * math.cos(angle)), 6)
                s["py"] = round(_clean_zero(rad * math.sin(angle)), 6)
                s["edge"] = "CENTRE"
            continue

        nbrs = _perimeter_neighbors_l1(ax, ay, z)
        r_target = 2 * z - 2
        n_sat = len(sats_sorted)
        # Primauté hédonique de l'Axe X (AffectiveMatrix.lean) :
        # sur l'axe Y (X = 0), conserver la polarité hédonique exacte de l'ancre
        # (Y+ -> demi-bord NE X > 0 ; Y- -> demi-bord SW X < 0), à distance t <= 0.44 < 0.50 (Voronoï strict).
        if ax == 0 and ay != 0:
            vx, vy = (1, r_target - 1) if ay > 0 else (-1, -r_target + 1)
            for idx, s in enumerate(sats_sorted):
                t = 0.24 if n_sat == 1 else (0.06 + (0.38 * idx) / max(n_sat - 1, 1))
                px = _clean_zero((1.0 - t) * ax + t * vx)
                py = _clean_zero((1.0 - t) * ay + t * vy)
                err = abs((abs(px) + abs(py)) - r_target)
                max_l1_err = max(max_l1_err, err)
                s["px"] = round(px, 6)
                s["py"] = round(py, 6)
                s["edge"] = _edge_of_point(px, py)
            continue

        per_side = max(1, math.ceil(n_sat / 2))
        for idx, s in enumerate(sats_sorted):
            side = idx % 2
            slot = idx // 2
            # Décalage fractionnaire t ∈ [0.08, 0.44] < 0.50 le long du segment vers nbrs[side]
            if per_side == 1:
                t = 0.24
            else:
                t = 0.08 + (0.36 * slot) / max(per_side - 1, 1)
            vx, vy = nbrs[side]
            px = _clean_zero((1.0 - t) * ax + t * vx)
            py = _clean_zero((1.0 - t) * ay + t * vy)
            err = abs((abs(px) + abs(py)) - r_target)
            max_l1_err = max(max_l1_err, err)
            s["px"] = round(px, 6)
            s["py"] = round(py, 6)
            s["edge"] = _edge_of_point(px, py)

    return max_l1_err


def build_probabilistic_atlas_data(
    *,
    base86_xlsx: Path = DEFAULT_BASE86_XLSX,
    corpus_2141_csv: Path = DEFAULT_CORPUS_2141_CSV,
    nrc_vad_txt: Path = DEFAULT_NRC_VAD_TXT,
    enrichment_json: Path = DEFAULT_ENRICHMENT_JSON,
) -> dict[str, Any]:
    """Construit l'atlas probabiliste hybride complet en combinant Base 86, Set 4, NRC-VAD et LLM."""
    active_rows, anchors_by_id, modulators = load_base86_dataset(base86_xlsx)
    set4_lookup = load_set4_lookup(corpus_2141_csv)
    nrc_lexicon = load_nrc_vad_lexicon(nrc_vad_txt)
    enrich_cfg = json.loads(Path(enrichment_json).read_text(encoding="utf-8"))

    model = HybridBayesianAffectModel(active_rows, anchors_by_id)
    llm_reclass_by_norm: dict[str, dict[str, Any]] = {
        _norm_text(r["terme_fr_norm"]): r
        for r in enrich_cfg.get("annotations_llm_reclassement_582", [])
    }

    entries: list[dict[str, Any]] = []
    seen_norms: set[str] = set()
    n_reclass_proposed = 0
    n_conserve_nuance = 0
    n_conserve_confirme = 0
    n_sat_582 = 0
    n_top1_match_582 = 0
    n_top3_match_582 = 0
    reclassifications: list[dict[str, Any]] = []

    # 1. Traitement des 582 entrées existantes
    for row in active_rows:
        aid_cur = int(row["ancre_86_id"])
        anc_cur = anchors_by_id[aid_cur]
        tn = _norm_text(row.get("terme_fr_norm") or row["terme_fr"])
        seen_norms.add(tn)
        statut_src = str(row["statut_bassin"])
        is_anchor = statut_src == "ANCRE_86"
        v = _float_or_none(row.get("nrc_valence"))
        ar = _float_or_none(row.get("nrc_arousal"))
        dom = _float_or_none(row.get("nrc_dominance"))
        fcv = _float_or_none(row.get("fancat_valence_mean"))
        fca = _float_or_none(row.get("fancat_arousal_mean"))
        dima = str(row.get("dima_classe_principale") or "").strip() or None

        if anc_cur["Z"] <= 2:
            # Socle canonique Z0..Z2 strictement sanctuarisé
            entries.append({
                "id": str(row.get("id_global") or f"ANC_{aid_cur}"),
                "terme_fr": str(row["terme_fr"]).strip(),
                "terme_fr_norm": tn,
                "is_anchor": True,
                "statut_atlas": "ANCRE_86",
                "statut_source_base86": statut_src,
                "origine": "BASE_86_CANONIQUE",
                "ancre_86_id": aid_cur,
                "ancre_label_fr": anc_cur["terme_fr"],
                "ancre_actuelle_id": aid_cur,
                "ancre_actuelle_label_fr": anc_cur["terme_fr"],
                "z": anc_cur["Z"],
                "decision_reorganisation": "ANCRE_CANONIQUE_FIXE",
                "p_top1": 1.0,
                "p_bassin_actuel": 1.0,
                "ratio_bayes": 1.0,
                "entropie_H_norm": 0.0,
                "top3": [{
                    "ancre_86_id": aid_cur,
                    "label_fr": anc_cur["terme_fr"],
                    "coord": [anc_cur["X"], anc_cur["Y"], anc_cur["Z"]],
                    "prob": 1.0,
                }],
                "nrc_vad": {"v": v, "a": ar, "d": dom},
                "fancat": {"v": fcv, "a": fca},
                "dima_classe": dima,
                "modulateur_clinique": row.get("modulateur_clinique"),
                "justification_llm": "Socle canonique formel Z<=2 sanctuarisé (aucune réassignation ni satellite).",
                "composantes_ll": {"llm": 0.0, "vad": 0.0, "fancat": 0.0, "dima": 0.0},
            })
            continue

        llm_ann = llm_reclass_by_norm.get(tn)
        if llm_ann is not None:
            xl, yl, zl = float(llm_ann["x_llm"]), float(llm_ann["y_llm"]), int(llm_ann["z_llm"])
            justif = str(llm_ann["justification_llm"])
            is_exp = True
        else:
            xl, yl, zl = anc_cur["X_norm"], anc_cur["Y_norm"], anc_cur["Z"]
            justif = f"Position structurelle actuelle cohérente avec le bassin #{aid_cur} ({anc_cur['terme_fr']})."
            is_exp = False

        scored = model.score_item(
            x_llm=xl,
            y_llm=yl,
            z_llm=zl,
            is_explicit_llm=is_exp,
            v_obs=v,
            a_obs=ar,
            d_obs=dom,
            fc_v_obs=fcv,
            fc_a_obs=fca,
            dima_cls=dima,
            exclude_aid=aid_cur,
        )
        probs = scored["probs"]
        p_cur = float(probs[model.basin_idx_map[aid_cur]])
        top1_aid = int(scored["bassin_top1_id"])
        p_top1 = float(scored["p_top1"])
        ratio_bayes = p_top1 / max(p_cur, 1e-9)

        if is_anchor:
            assigned_aid = aid_cur
            decision = "ANCRE_CANONIQUE_FIXE"
        else:
            n_sat_582 += 1
            if top1_aid == aid_cur:
                n_top1_match_582 += 1
            if any(t["ancre_86_id"] == aid_cur for t in scored["top3"]):
                n_top3_match_582 += 1

            # Critère bayésien hybride de proposition de reclassement
            if top1_aid != aid_cur and (
                (p_top1 >= 0.25 and ratio_bayes >= 2.0)
                or (is_exp and (xl * anc_cur["X_norm"] < -1e-6) and p_top1 > p_cur * 1.4)
            ):
                assigned_aid = top1_aid
                decision = "RECLASSEMENT_PROPOSE"
                n_reclass_proposed += 1
                if not is_exp:
                    justif = (
                        f"Réorientation empirique bayésienne (NRC-VAD / FANCat / DIMA) depuis "
                        f"#{aid_cur} ({anc_cur['terme_fr']}) vers #{top1_aid} ({anchors_by_id[top1_aid]['terme_fr']})."
                    )
                reclassifications.append({
                    "id_global": str(row.get("id_global") or ""),
                    "terme_fr": str(row["terme_fr"]).strip(),
                    "ancre_actuelle_id": aid_cur,
                    "ancre_actuelle_label": anc_cur["terme_fr"],
                    "ancre_proposee_id": top1_aid,
                    "ancre_proposee_label": anchors_by_id[top1_aid]["terme_fr"],
                    "p_bassin_actuel": round(p_cur, 4),
                    "p_bassin_propose": round(p_top1, 4),
                    "ratio_bayes": round(ratio_bayes, 2),
                    "entropie_H_norm": round(float(scored["entropie_H_norm"]), 4),
                    "nrc_vad": [v, ar, dom],
                    "dima_classe": dima,
                    "justification_llm": justif,
                })
            elif top1_aid != aid_cur:
                assigned_aid = aid_cur
                decision = "CONSERVE_AVEC_NUANCE"
                n_conserve_nuance += 1
            else:
                assigned_aid = aid_cur
                decision = "CONSERVE_CONFIRME"
                n_conserve_confirme += 1

        anc_ass = anchors_by_id[assigned_aid]
        entries.append({
            "id": str(row.get("id_global") or f"B86_{tn}"),
            "terme_fr": str(row["terme_fr"]).strip(),
            "terme_fr_norm": tn,
            "is_anchor": is_anchor,
            "statut_atlas": statut_src,
            "statut_source_base86": statut_src,
            "origine": "BASE_86_EXISTANT",
            "ancre_86_id": assigned_aid,
            "ancre_label_fr": anc_ass["terme_fr"],
            "ancre_actuelle_id": aid_cur,
            "ancre_actuelle_label_fr": anc_cur["terme_fr"],
            "z": anc_ass["Z"],
            "decision_reorganisation": decision,
            "p_top1": round(p_top1, 6),
            "p_bassin_actuel": round(p_cur, 6),
            "ratio_bayes": round(ratio_bayes, 4),
            "entropie_H_norm": round(float(scored["entropie_H_norm"]), 6),
            "top3": scored["top3"],
            "nrc_vad": {"v": v, "a": ar, "d": dom},
            "fancat": {"v": fcv, "a": fca},
            "dima_classe": dima,
            "modulateur_clinique": row.get("modulateur_clinique"),
            "justification_llm": justif,
            "composantes_ll": scored["ll_top1"],
        })

    # 2. Traitement des nouveaux affects (Set 4 + Lexique clinique LLM)
    additions_report: list[dict[str, Any]] = []
    n_add_set4 = 0
    n_add_llm = 0
    n_add_nrc = 0
    n_add_cible_top1_exact = 0
    n_add_cible_top3 = 0

    for idx_add, item in enumerate(enrich_cfg.get("nouveaux_affects", []), start=1):
        tn = _norm_text(item["terme_fr_norm"])
        if tn in seen_norms or tn in modulators:
            raise ValueError(f"Collision lexicale détectée pour l'ajout : {item['terme_fr']!r}")
        seen_norms.add(tn)

        target_aid = int(item["ancre_cible_id"])
        if anchors_by_id[target_aid]["Z"] <= 2:
            raise ValueError(f"Sanctuaire Z<=2 violé sur ajout {item['terme_fr']!r} -> #{target_aid}")

        s4_meta = set4_lookup.get(tn)
        origine = "CORPUS_2141_SET4" if s4_meta is not None else "LEXIQUE_CLINIQUE_LLM"
        statut_atlas = (
            "PROPOSITION_SET4_A_VALIDER"
            if origine == "CORPUS_2141_SET4"
            else "PROPOSITION_LLM_A_VALIDER"
        )

        # Normes empiriques réelles : Set 4 prioritaire, sinon lookup NRC-VAD via terme_en_ref
        v_obs = s4_meta["nrc_valence"] if s4_meta else None
        a_obs = s4_meta["nrc_arousal"] if s4_meta else None
        d_obs = s4_meta["nrc_dominance"] if s4_meta else None
        en_ref = str(item.get("terme_en_ref") or "").strip().lower()
        vad_source = "Set4" if (v_obs is not None) else ""
        if (v_obs is None or a_obs is None or d_obs is None) and en_ref in nrc_lexicon:
            v_obs, a_obs, d_obs = nrc_lexicon[en_ref]
            vad_source = f"NRC-VADv2.1({en_ref})"
        if v_obs is not None:
            n_add_nrc += 1

        fcv_obs = s4_meta["fancat_valence_mean"] if s4_meta else None
        fca_obs = s4_meta["fancat_arousal_mean"] if s4_meta else None
        dima_cls = s4_meta["dima_classe_principale"] if s4_meta else None

        scored = model.score_item(
            x_llm=float(item["x_llm"]),
            y_llm=float(item["y_llm"]),
            z_llm=int(item["z_llm"]),
            is_explicit_llm=True,
            v_obs=v_obs,
            a_obs=a_obs,
            d_obs=d_obs,
            fc_v_obs=fcv_obs,
            fc_a_obs=fca_obs,
            dima_cls=dima_cls,
            exclude_aid=None,
        )
        top1_aid = int(scored["bassin_top1_id"])
        if top1_aid == target_aid:
            n_add_cible_top1_exact += 1
        if any(t["ancre_86_id"] == target_aid for t in scored["top3"]):
            n_add_cible_top3 += 1

        # On assigne au top-1 bayésien hybride si disponible, et on trace la cible LLM initiale
        assigned_aid = top1_aid
        anc_ass = anchors_by_id[assigned_aid]
        if anc_ass["Z"] <= 2:
            assigned_aid = target_aid
            anc_ass = anchors_by_id[assigned_aid]

        if origine == "CORPUS_2141_SET4":
            n_add_set4 += 1
        else:
            n_add_llm += 1

        id_str = s4_meta["id_global"] if (s4_meta and s4_meta["id_global"]) else f"LLM_{idx_add:03d}"
        entry = {
            "id": id_str,
            "terme_fr": str(item["terme_fr"]).strip(),
            "terme_fr_norm": tn,
            "is_anchor": False,
            "statut_atlas": statut_atlas,
            "statut_source_base86": None,
            "origine": origine,
            "ancre_86_id": assigned_aid,
            "ancre_label_fr": anc_ass["terme_fr"],
            "ancre_actuelle_id": target_aid,
            "ancre_actuelle_label_fr": anchors_by_id[target_aid]["terme_fr"],
            "z": anc_ass["Z"],
            "decision_reorganisation": (
                "AJOUT_SET4_COHERENT" if origine == "CORPUS_2141_SET4" else "AJOUT_LLM_COHERENT"
            ),
            "p_top1": round(float(scored["p_top1"]), 6),
            "p_bassin_actuel": round(float(scored["probs"][model.basin_idx_map[target_aid]]), 6),
            "ratio_bayes": round(
                float(scored["p_top1"]) / max(float(scored["probs"][model.basin_idx_map[target_aid]]), 1e-9),
                4,
            ),
            "entropie_H_norm": round(float(scored["entropie_H_norm"]), 6),
            "top3": scored["top3"],
            "nrc_vad": {"v": v_obs, "a": a_obs, "d": d_obs},
            "vad_source": vad_source,
            "terme_en_ref": en_ref,
            "fancat": {"v": fcv_obs, "a": fca_obs},
            "dima_classe": dima_cls,
            "modulateur_clinique": None,
            "justification_llm": str(item["justification_llm"]),
            "composantes_ll": scored["ll_top1"],
        }
        entries.append(entry)
        additions_report.append(entry)

    # 3. Placement L1 continu exact
    max_l1_err = compute_atlas_l1_positions(entries, anchors_by_id)
    if max_l1_err >= 1e-9:
        raise ValueError(f"Erreur L1 trop élevée lors du placement atlas : {max_l1_err}")

    # 4. Bilan de couverture sur les 86 ancres (dont les 75 bassins Z=3..5)
    by_anchor_before: dict[int, int] = {aid: 0 for aid in anchors_by_id}
    for row in active_rows:
        if row.get("statut_bassin") != "ANCRE_86":
            by_anchor_before[int(row["ancre_86_id"])] += 1

    by_anchor_after: dict[int, list[dict[str, Any]]] = {aid: [] for aid in anchors_by_id}
    for e in entries:
        if not e["is_anchor"]:
            by_anchor_after[int(e["ancre_86_id"])].append(e)

    couverture_75: list[dict[str, Any]] = []
    empty_after: list[int] = []
    under4_after: list[tuple[int, int]] = []
    for aid in sorted(anchors_by_id):
        anc = anchors_by_id[aid]
        sats_a = by_anchor_after[aid]
        if anc["Z"] <= 2:
            if sats_a:
                raise AssertionError(f"Violation sanctuaire Z<=2 sur #{aid}: {len(sats_a)} satellites.")
            continue
        n_bef = by_anchor_before[aid]
        n_aft = len(sats_a)
        if n_aft == 0:
            empty_after.append(aid)
        if n_aft < 4:
            under4_after.append((aid, n_aft))
        couverture_75.append({
            "ancre_86_id": aid,
            "terme_fr": anc["terme_fr"],
            "Z": anc["Z"],
            "coord": [anc["X"], anc["Y"], anc["Z"]],
            "subsector": anc["subsector"],
            "satellites_avant_582": n_bef,
            "satellites_apres_atlas": n_aft,
            "delta_satellites": n_aft - n_bef,
            "nb_ajouts_set4": sum(1 for s in sats_a if s["statut_atlas"] == "PROPOSITION_SET4_A_VALIDER"),
            "nb_ajouts_llm": sum(1 for s in sats_a if s["statut_atlas"] == "PROPOSITION_LLM_A_VALIDER"),
            "nb_reclasses_entrants": sum(1 for s in sats_a if s["decision_reorganisation"] == "RECLASSEMENT_PROPOSE"),
            "p_top1_moyen": round(float(np.mean([s["p_top1"] for s in sats_a])), 4) if sats_a else None,
            "entropie_moyenne": round(float(np.mean([s["entropie_H_norm"] for s in sats_a])), 4) if sats_a else None,
        })

    z35_entries = [e for e in entries if not e["is_anchor"]]
    sat_z02 = sum(1 for e in entries if (not e["is_anchor"]) and e["z"] <= 2)

    return {
        "schema_version": "1.0.0",
        "mode": "ATLAS_PROBABILISTE_HYBRIDE_LLM",
        "statut_validation": "PRE_VALIDATION_HUMAINE",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        "calibration_empirique": model.calibration_summary(),
        "invariants": {
            "total_entrees": len(entries),
            "ancres": 86,
            "ancres_sanctuarisees_z012": 11,
            "satellites_z012": sat_z02,
            "satellites_582_existants": n_sat_582,
            "nouveaux_affects_total": n_add_set4 + n_add_llm,
            "nouveaux_affects_set4": n_add_set4,
            "nouveaux_affects_llm": n_add_llm,
            "nouveaux_avec_nrc_vad": n_add_nrc,
            "accord_cible_llm_top1_pct": round(100.0 * n_add_cible_top1_exact / max(n_add_set4 + n_add_llm, 1), 2),
            "accord_cible_llm_top3_pct": round(100.0 * n_add_cible_top3 / max(n_add_set4 + n_add_llm, 1), 2),
            "reclassements_proposes": n_reclass_proposed,
            "conserves_avec_nuance": n_conserve_nuance,
            "conserves_confirmes": n_conserve_confirme,
            "concordance_582_top1_pct": round(100.0 * n_top1_match_582 / max(n_sat_582, 1), 2),
            "concordance_582_top3_pct": round(100.0 * n_top3_match_582 / max(n_sat_582, 1), 2),
            "bassins_z35_total": len(couverture_75),
            "ancres_vides_avant": sum(1 for c in couverture_75 if c["satellites_avant_582"] == 0),
            "ancres_vides_apres": len(empty_after),
            "ancres_sous_4_satellites_apres": len(under4_after),
            "sous_4_detail": under4_after,
            "min_satellites_z35_apres": min(c["satellites_apres_atlas"] for c in couverture_75),
            "median_satellites_z35_apres": float(np.median([c["satellites_apres_atlas"] for c in couverture_75])),
            "max_satellites_z35_apres": max(c["satellites_apres_atlas"] for c in couverture_75),
            "entropie_moyenne_satellites": round(float(np.mean([e["entropie_H_norm"] for e in z35_entries])), 4),
            "p_top1_moyenne_satellites": round(float(np.mean([e["p_top1"] for e in z35_entries])), 4),
            "max_l1_err": round(max_l1_err, 12),
            "collisions_lexicales": 0,
        },
        "couverture_75_bassins": couverture_75,
        "reclassements_proposes": sorted(reclassifications, key=lambda r: (-r["ratio_bayes"], r["terme_fr"])),
        "nouveaux_affects": additions_report,
        "entrees": entries,
    }
