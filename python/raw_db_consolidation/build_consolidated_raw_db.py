#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Pipeline déterministe de nettoyage, traduction française, fusion dédupliquée
et consolidation des bases brutes (DIMA 1 & 2, FANCat, NRC-VAD v2.1) dans
`data/raw/`.

Produit dans `--output-dir` (par défaut `data/raw/`) :
  1. `cartograffect_raw_consolidee.sqlite` (tables sources normalisées,
     `termes_bilingues_detailles` [58 775 lignes FR+EN], `termes_consolides`
     [dédupliqué en français par `terme_fr_norm` + restant général EN],
     `audit_metadata` et 9 vues SQL)
  2. 6 exports CSV UTF-8 BOM (`;`, LF, déterministes) :
     - `1_affects_moteur_predictif.csv` (100 % français, 0 doublon)
     - `2_neutralite_tout_Z.csv` (100 % français, 0 doublon)
     - `3_emotions_sentiments_humeurs.csv` (100 % français, 0 doublon)
     - `4_restant_non_classe.csv` (FR + EN traduits + lexique général EN)
     - `cartograffect_consolidee_fr_unifiee.csv` (100 % français uniquement)
     - `cartograffect_consolidee_master.csv` (table maître complète)
  3. `cartograffect_base_consolidee.xlsx` (7 onglets 100 % français)
  4. `RAPPORT_CONSOLIDATION.md`

Politique FAIR4RS : en l'absence des fichiers tiers bruts dans `--raw-dir`,
affiche `[SKIP]` vers `DATA_PROVENANCE.md` et quitte proprement (code 0, ou 1
si `--require-raw` est activé).
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any

import openpyxl
from openpyxl.styles import Font, PatternFill

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.raw_db_consolidation.antagonism_rules import (  # noqa: E402
    compute_term_antagonism_fields,
    load_lexicon176,
)
from python.raw_db_consolidation.build_complementary_lexicon176 import (  # noqa: E402
    build_complementary_lexicon176,
    compute_partner_anchor_overrides,
)
from python.raw_db_consolidation.classification_rules import (  # noqa: E402
    EN_FALSE_FRIEND_EXCLUSIONS,
    ENSEMBLE_1_MOTEUR,
    ENSEMBLE_2_NEUTRALITE,
    ENSEMBLE_3_ESH,
    ENSEMBLE_4_RESTANT,
    FR_EXACT_NEUTRALITE_OVERRIDES,
    FR_EXACT_POLE_OVERRIDES,
    VALID_ENSEMBLES,
    classify_english_term,
    classify_french_term,
    dima_pos_rank,
    dima_type_rank,
    normalize_dima_class,
    normalize_text,
)
from python.raw_db_consolidation.en_fr_translations import resolve_en_to_fr  # noqa: E402
from python.raw_db_consolidation.french_noun_filter import (  # noqa: E402
    classify_english_general_common_noun,
    classify_french_common_noun,
)

RAW_FILENAMES = (
    "DIMA_GROUPE_1_v35-new.xlsx",
    "DIMA_GROUPE_2_v35-new.xlsx",
    "FANCatdatabaseRevisee.xlsx",
    "NRC-VAD-Lexicon-v2.1.txt",
)

FALSE_FRIEND_BRIDGE_TERMS = set(EN_FALSE_FRIEND_EXCLUSIONS) | {
    "circumspect",
    "circumspection",
}

ENSEMBLE_PRIORITY_RANK: dict[str, int] = {
    ENSEMBLE_1_MOTEUR: 0,
    ENSEMBLE_2_NEUTRALITE: 1,
    ENSEMBLE_3_ESH: 2,
    ENSEMBLE_4_RESTANT: 3,
}

BILINGUAL_FIELDNAMES = [
    "id_bilingue",
    "terme",
    "terme_norm",
    "langue",
    "terme_fr",
    "terme_fr_norm",
    "source_traduction",
    "sources",
    "ensemble_principal",
    "sous_categorie",
    "pole_moteur_ou_centre",
    "couche_z_indicative",
    "regle_appliquee",
    "is_unigram",
    "terme_bridge_autre_langue",
    "dima_categ_principal",
    "dima_classe_principale",
    "dima_sous_classe_principale",
    "dima_type_principal",
    "dima_part_disc_principale",
    "dima_est_locution",
    "dima_nb_emplois",
    "dima_toutes_classes",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "fancat_top_emotion",
    "fancat_top_emotion_score",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "nrc_l1_vad",
    "nrc_vad_provenance",
    "est_dans_lexicon_176",
    "ancre_176_id",
    "ancre_176_label",
    "Z_ancre",
    "type_geom_ancre",
    "X_crown",
    "Y_crown",
    "type_antagonisme",
    "antagoniste_176_id",
    "antagoniste_176_label",
    "statut_antagonisme_lexical",
    "antagoniste_lexical_fr",
    "source_antagonisme_lexical",
    "pair_id_involutif",
]

MASTER_FIELDNAMES = [
    "id_terme",
    "terme_fr",
    "terme_fr_norm",
    "statut_traduction",
    "sources",
    "ensemble_principal",
    "sous_categorie",
    "pole_moteur_ou_centre",
    "couche_z_indicative",
    "regle_appliquee",
    "categorie_grammaticale",
    "regle_nom_commun",
    "is_unigram",
    "termes_en_sources",
    "nb_termes_en_fusionnes",
    "source_traduction",
    "conflit_ensemble_en",
    "dima_categ_principal",
    "dima_classe_principale",
    "dima_sous_classe_principale",
    "dima_type_principal",
    "dima_part_disc_principale",
    "dima_est_locution",
    "dima_nb_emplois",
    "dima_toutes_classes",
    "fancat_valence_mean",
    "fancat_arousal_mean",
    "fancat_top_emotion",
    "fancat_top_emotion_score",
    "nrc_valence",
    "nrc_arousal",
    "nrc_dominance",
    "nrc_l1_vad",
    "nrc_vad_provenance",
    "est_dans_lexicon_176",
    "ancre_176_id",
    "ancre_176_label",
    "Z_ancre",
    "type_geom_ancre",
    "X_crown",
    "Y_crown",
    "type_antagonisme",
    "antagoniste_176_id",
    "antagoniste_176_label",
    "statut_antagonisme_lexical",
    "antagoniste_lexical_fr",
    "source_antagonisme_lexical",
    "pair_id_involutif",
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean_cell(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def _load_dima_sources(raw_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Charge, nettoie et fusionne DIMA Groupe 1 et Groupe 2."""
    raw_records: list[dict[str, Any]] = []
    stray_cells: list[dict[str, Any]] = []

    configs = [
        ("DIMA_GROUPE_1_v35-new.xlsx", "Émotions", "I"),
        ("DIMA_GROUPE_2_v35-new.xlsx", "Sentiments", "II"),
    ]
    for fname, sheet_name, expected_categ in configs:
        wb = openpyxl.load_workbook(raw_dir / fname, read_only=True, data_only=True)
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
        for excel_row_idx, row in enumerate(rows[1:], start=2):
            if not row or row[0] is None or str(row[0]).strip() == "":
                continue
            if len(row) > 24:
                for col_idx in range(24, len(row)):
                    if row[col_idx] is not None and str(row[col_idx]).strip() != "":
                        stray_cells.append(
                            {
                                "fichier": fname,
                                "ligne_excel": excel_row_idx,
                                "col_index": col_idx,
                                "lemme": _clean_cell(row[0]),
                                "valeur": _clean_cell(row[col_idx]),
                            }
                        )
            lemme_raw = _clean_cell(row[0])
            lemme_norm = normalize_text(lemme_raw)
            part_disc = _clean_cell(row[1])
            dima_type = _clean_cell(row[2])
            classe_norm = normalize_dima_class(row[18] if len(row) > 18 else "")
            sous_classe = normalize_text(row[19] if len(row) > 19 else "")
            categ = _clean_cell(row[22] if len(row) > 22 else expected_categ) or expected_categ
            loc_flag_raw = normalize_text(row[23] if len(row) > 23 else "")
            est_locution = 1 if (" " in lemme_norm or loc_flag_raw == "locution") else 0

            raw_records.append(
                {
                    "fichier_source": fname,
                    "ligne_excel": excel_row_idx,
                    "lemme_raw": lemme_raw,
                    "lemme_norm": lemme_norm,
                    "part_disc": part_disc,
                    "dima_type": dima_type,
                    "emploi": _clean_cell(row[3] if len(row) > 3 else ""),
                    "syntaxe": _clean_cell(row[4] if len(row) > 4 else ""),
                    "diatheses": _clean_cell(row[5] if len(row) > 5 else "").replace("\n", " | "),
                    "registre": _clean_cell(row[16] if len(row) > 16 else ""),
                    "sem": _clean_cell(row[17] if len(row) > 17 else ""),
                    "classe_norm": classe_norm,
                    "sous_classe": sous_classe,
                    "entrees_antonymes": _clean_cell(row[20] if len(row) > 20 else "").replace("\n", " | "),
                    "antonymie": _clean_cell(row[21] if len(row) > 21 else "").replace("\n", " | "),
                    "categ": categ,
                    "locution_flag_brut": loc_flag_raw,
                    "est_locution": est_locution,
                }
            )

    grouped: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for rec in raw_records:
        key = (rec["lemme_norm"], rec["part_disc"], rec["classe_norm"], rec["categ"])
        grouped[key].append(rec)

    dedup_records: list[dict[str, Any]] = []
    for key in sorted(grouped):
        candidates = sorted(
            grouped[key],
            key=lambda r: (
                dima_type_rank(r["dima_type"]),
                r["sous_classe"],
                r["fichier_source"],
                r["ligne_excel"],
            ),
        )
        chosen = dict(candidates[0])
        chosen["nb_lignes_fusionnees"] = len(candidates)
        dedup_records.append(chosen)

    audit = {
        "dima_lignes_brutes": len(raw_records),
        "dima_lignes_dedupliquees": len(dedup_records),
        "dima_clones_fusionnes": len(raw_records) - len(dedup_records),
        "dima_stray_cells": stray_cells,
    }
    return dedup_records, audit


def _load_fancat_source(raw_dir: Path) -> list[dict[str, Any]]:
    """Charge et aplatit FANCat All, Males et Females en 1 031 entrées alignées."""
    wb = openpyxl.load_workbook(raw_dir / "FANCatdatabaseRevisee.xlsx", read_only=True, data_only=True)
    all_rows = list(wb["FANCat All"].iter_rows(values_only=True))[2:]
    male_rows = list(wb["FANCat Males"].iter_rows(values_only=True))[2:]
    female_rows = list(wb["FANCat Females"].iter_rows(values_only=True))[2:]
    wb.close()

    emotions = [
        "Awe", "Contentment", "Amusement", "Serenity", "Excitement",
        "Fear", "Anger", "Disgust", "Sadness", "Anxiety",
    ]
    males_by_fr = {normalize_text(r[0]): r for r in male_rows if r and r[0]}
    females_by_fr = {normalize_text(r[0]): r for r in female_rows if r and r[0]}

    records: list[dict[str, Any]] = []
    for r in all_rows:
        if not r or r[0] is None:
            continue
        fr_raw = _clean_cell(r[0])
        fr_norm = normalize_text(fr_raw)
        en_raw = _clean_cell(r[1])
        en_norm = normalize_text(en_raw)

        emo_means = {emo: float(r[7 + 2 * i]) for i, emo in enumerate(emotions)}
        emo_sds = {emo: float(r[8 + 2 * i]) for i, emo in enumerate(emotions)}
        top_emo = max(emotions, key=lambda e: emo_means[e])
        top_score = emo_means[top_emo]

        mr = males_by_fr.get(fr_norm)
        fr_f = females_by_fr.get(fr_norm)
        if mr is None or fr_f is None:
            raise ValueError(f"Alignement FANCat rompu pour le mot {fr_norm!r}")

        rec: dict[str, Any] = {
            "french_word": fr_raw,
            "french_norm": fr_norm,
            "english_translation": en_raw,
            "english_norm": en_norm,
            "valence_mean": round(float(r[2]), 4),
            "valence_sd": round(float(r[3]), 4),
            "arousal_mean": round(float(r[4]), 4),
            "arousal_sd": round(float(r[5]), 4),
            "n_ratings": int(r[6]),
            "top_emotion": top_emo,
            "top_emotion_score": round(top_score, 4),
        }
        for emo in emotions:
            rec[f"{emo.lower()}_mean"] = round(emo_means[emo], 4)
            rec[f"{emo.lower()}_sd"] = round(emo_sds[emo], 4)
        for i, emo in enumerate(emotions):
            rec[f"males_{emo.lower()}_mean"] = round(float(mr[6 + 2 * i]), 4)
            rec[f"females_{emo.lower()}_mean"] = round(float(fr_f[6 + 2 * i]), 4)
        records.append(rec)

    records.sort(key=lambda x: x["french_norm"])
    return records


def _load_nrc_vad_source(raw_dir: Path) -> list[dict[str, Any]]:
    """Charge NRC-VAD v2.1 (54 801 entrées uniques)."""
    records: list[dict[str, Any]] = []
    with (raw_dir / "NRC-VAD-Lexicon-v2.1.txt").open("r", encoding="utf-8") as fh:
        header = fh.readline().rstrip("\r\n").split("\t")
        if header[:4] != ["term", "valence", "arousal", "dominance"]:
            raise ValueError(f"En-tête NRC-VAD inattendu : {header}")
        for line in fh:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 4:
                continue
            term_raw = parts[0].strip()
            term_norm = normalize_text(term_raw)
            v = round(float(parts[1]), 4)
            a = round(float(parts[2]), 4)
            d = round(float(parts[3]), 4)
            l1 = round(abs(v) + abs(a) + abs(d), 4)
            records.append(
                {
                    "term_raw": term_raw,
                    "term_norm": term_norm,
                    "valence": v,
                    "arousal": a,
                    "dominance": d,
                    "l1_vad": l1,
                    "is_unigram": 0 if " " in term_norm else 1,
                }
            )
    records.sort(key=lambda x: x["term_norm"])
    return records


def _load_optional_local_nrc_audit(repo_root: Path) -> dict[str, dict[str, str]]:
    """Charge les fichiers locaux d'audit NRC s'ils existent dans extensions/lexicon/."""
    lex_dir = repo_root / "extensions" / "lexicon"
    cand_path = lex_dir / "nrc_candidates_filtered.tsv"
    audit_path = lex_dir / "nrc_affect_audit.tsv"
    llm_path = lex_dir / "nrc_llm_classified.tsv"
    if not (cand_path.is_file() and audit_path.is_file()):
        return {}

    id2term: dict[str, str] = {}
    with cand_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            id2term[row["nrc_id"]] = normalize_text(row["term"])

    llm_map: dict[str, dict[str, str]] = {}
    if llm_path.is_file():
        with llm_path.open("r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                llm_map[row["nrc_id"]] = row

    audit_by_term: dict[str, dict[str, str]] = {}
    with audit_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            tid = row["nrc_id"]
            term = id2term.get(tid)
            if not term:
                continue
            llm_row = llm_map.get(tid, {})
            trad_raw = row.get("traduction_fr", "").strip()
            if trad_raw in {"", "-"}:
                trad_raw = llm_row.get("traduction_fr", "").strip()
            audit_by_term[term] = {
                "affectif": row.get("affectif", "0").strip(),
                "categorie": row.get("categorie", "").strip(),
                "traduction_fr": normalize_text(trad_raw),
                "z_cible": llm_row.get("Z_cible", "").strip(),
            }
    return audit_by_term


def _build_bilingual_rows(
    dima_rows: list[dict[str, Any]],
    fancat_rows: list[dict[str, Any]],
    nrc_rows: list[dict[str, Any]],
    audit_by_term: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    """Étape A : construit la table bilingue complète (58 775 lignes) avec traduction FR."""
    dima_by_lemma: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in dima_rows:
        dima_by_lemma[r["lemme_norm"]].append(r)

    fancat_by_fr = {r["french_norm"]: r for r in fancat_rows}
    nrc_by_en = {r["term_norm"]: r for r in nrc_rows}

    # Pont EN -> FR uniquement depuis FANCat pour resolve_en_to_fr
    en_to_fancat_fr: dict[str, list[str]] = defaultdict(list)
    for fr_norm, fr_rec in sorted(fancat_by_fr.items()):
        en_norm = fr_rec["english_norm"]
        if en_norm and fr_norm not in en_to_fancat_fr[en_norm]:
            en_to_fancat_fr[en_norm].append(fr_norm)

    bilingual: list[dict[str, Any]] = []

    # 1. Termes français natifs (union DIMA ∪ FANCat = 3 974)
    for fr_norm in sorted(set(dima_by_lemma.keys()) | set(fancat_by_fr.keys())):
        d_entries = dima_by_lemma.get(fr_norm)
        f_rec = fancat_by_fr.get(fr_norm)

        dima_info: dict[str, Any] | None = None
        if d_entries:
            d_sorted = sorted(
                d_entries,
                key=lambda x: (
                    dima_type_rank(x["dima_type"]),
                    dima_pos_rank(x["part_disc"]),
                    x["categ"],
                    x["classe_norm"],
                    x["sous_classe"],
                ),
            )
            primary = d_sorted[0]
            all_classes = sorted({f"{e['categ']}:{e['classe_norm']}" for e in d_sorted})
            dima_info = {
                "terme_raw": primary["lemme_raw"],
                "dima_categ_principal": primary["categ"],
                "dima_classe_principale": primary["classe_norm"],
                "dima_sous_classe_principale": primary["sous_classe"],
                "dima_type_principal": primary["dima_type"],
                "dima_part_disc_principale": primary["part_disc"],
                "dima_est_locution": 1 if all(e["est_locution"] == 1 for e in d_sorted) else 0,
                "dima_nb_emplois": len(d_sorted),
                "dima_toutes_classes": " | ".join(all_classes),
            }

        res = classify_french_term(fr_norm, dima_info, f_rec)
        if res.ensemble_principal not in VALID_ENSEMBLES:
            raise AssertionError(f"Ensemble invalide pour {fr_norm!r}: {res.ensemble_principal}")

        sources_list = []
        if dima_info is not None:
            sources_list.append("DIMA")
        if f_rec is not None:
            sources_list.append("FANCat")

        bridge_en = f_rec["english_norm"] if f_rec is not None else ""
        nrc_bridge_rec = None
        nrc_prov = ""
        if bridge_en and bridge_en in nrc_by_en:
            if bridge_en not in FALSE_FRIEND_BRIDGE_TERMS:
                nrc_bridge_rec = nrc_by_en[bridge_en]
                nrc_prov = "pont_fancat_en"
                sources_list.append("NRC")
            else:
                nrc_prov = "pont_fancat_exclu_faux_ami"

        terme_display = dima_info["terme_raw"] if dima_info else f_rec["french_word"]
        bilingual.append(
            {
                "terme": terme_display,
                "terme_norm": fr_norm,
                "langue": "fr",
                "terme_fr": terme_display,
                "terme_fr_norm": fr_norm,
                "source_traduction": "fr_natif",
                "sources": "+".join(sources_list),
                "ensemble_principal": res.ensemble_principal,
                "sous_categorie": res.sous_categorie,
                "pole_moteur_ou_centre": res.pole_moteur_ou_centre,
                "couche_z_indicative": res.couche_z_indicative,
                "regle_appliquee": res.regle_appliquee,
                "is_unigram": 0 if " " in fr_norm else 1,
                "terme_bridge_autre_langue": bridge_en,
                "dima_categ_principal": dima_info["dima_categ_principal"] if dima_info else "",
                "dima_classe_principale": dima_info["dima_classe_principale"] if dima_info else "",
                "dima_sous_classe_principale": dima_info["dima_sous_classe_principale"] if dima_info else "",
                "dima_type_principal": dima_info["dima_type_principal"] if dima_info else "",
                "dima_part_disc_principale": dima_info["dima_part_disc_principale"] if dima_info else "",
                "dima_est_locution": dima_info["dima_est_locution"] if dima_info else "",
                "dima_nb_emplois": dima_info["dima_nb_emplois"] if dima_info else 0,
                "dima_toutes_classes": dima_info["dima_toutes_classes"] if dima_info else "",
                "fancat_valence_mean": f_rec["valence_mean"] if f_rec else "",
                "fancat_arousal_mean": f_rec["arousal_mean"] if f_rec else "",
                "fancat_top_emotion": f_rec["top_emotion"] if f_rec else "",
                "fancat_top_emotion_score": f_rec["top_emotion_score"] if f_rec else "",
                "nrc_valence": nrc_bridge_rec["valence"] if nrc_bridge_rec else "",
                "nrc_arousal": nrc_bridge_rec["arousal"] if nrc_bridge_rec else "",
                "nrc_dominance": nrc_bridge_rec["dominance"] if nrc_bridge_rec else "",
                "nrc_l1_vad": nrc_bridge_rec["l1_vad"] if nrc_bridge_rec else "",
                "nrc_vad_provenance": nrc_prov,
            }
        )

    # 2. Termes anglais NRC-VAD (54 801) avec résolution traduction FR
    missing_required_translations: list[tuple[str, str, str]] = []
    for n_rec in nrc_rows:
        en_norm = n_rec["term_norm"]
        aud = audit_by_term.get(en_norm)
        res = classify_english_term(en_norm, aud)
        if res.ensemble_principal not in VALID_ENSEMBLES:
            raise AssertionError(f"Ensemble invalide pour {en_norm!r}: {res.ensemble_principal}")

        audit_trad = aud.get("traduction_fr", "") if aud else ""
        terme_fr, src_trad = resolve_en_to_fr(
            en_norm,
            audit_trad_fr=audit_trad,
            fancat_fr_list=en_to_fancat_fr.get(en_norm),
        )
        terme_fr_norm = normalize_text(terme_fr)

        # Assertion de complétude sur Ensembles 1, 2, 3 et 4b audité
        is_required = (
            res.ensemble_principal != ENSEMBLE_4_RESTANT
            or res.sous_categorie != "nrc_lexique_general_non_affectif"
        )
        if is_required and (not terme_fr_norm or terme_fr_norm in {"-", "—"}):
            missing_required_translations.append((en_norm, res.ensemble_principal, res.sous_categorie))

        sources_list = ["NRC"]
        if en_norm in en_to_fancat_fr:
            sources_list.append("FANCat_bridge")

        bilingual.append(
            {
                "terme": n_rec["term_raw"],
                "terme_norm": en_norm,
                "langue": "en",
                "terme_fr": terme_fr_norm,
                "terme_fr_norm": terme_fr_norm,
                "source_traduction": src_trad,
                "sources": "+".join(sources_list),
                "ensemble_principal": res.ensemble_principal,
                "sous_categorie": res.sous_categorie,
                "pole_moteur_ou_centre": res.pole_moteur_ou_centre,
                "couche_z_indicative": res.couche_z_indicative,
                "regle_appliquee": res.regle_appliquee,
                "is_unigram": n_rec["is_unigram"],
                "terme_bridge_autre_langue": terme_fr_norm,
                "dima_categ_principal": "",
                "dima_classe_principale": "",
                "dima_sous_classe_principale": "",
                "dima_type_principal": "",
                "dima_part_disc_principale": "",
                "dima_est_locution": "",
                "dima_nb_emplois": 0,
                "dima_toutes_classes": "",
                "fancat_valence_mean": "",
                "fancat_arousal_mean": "",
                "fancat_top_emotion": "",
                "fancat_top_emotion_score": "",
                "nrc_valence": n_rec["valence"],
                "nrc_arousal": n_rec["arousal"],
                "nrc_dominance": n_rec["dominance"],
                "nrc_l1_vad": n_rec["l1_vad"],
                "nrc_vad_provenance": "nrc_direct",
            }
        )

    if missing_required_translations:
        sample = missing_required_translations[:20]
        raise AssertionError(
            f"{len(missing_required_translations)} termes EN requis sans traduction FR : {sample}"
        )

    bilingual.sort(
        key=lambda r: (
            r["ensemble_principal"],
            r["sous_categorie"],
            r["langue"],
            r["terme_norm"],
        )
    )
    for idx, row in enumerate(bilingual, start=1):
        row["id_bilingue"] = f"BIL_{idx:05d}"

    return bilingual


def _avg_nrc_vad(en_contributors: list[dict[str, Any]]) -> tuple[Any, Any, Any, Any, str]:
    if not en_contributors:
        return "", "", "", "", ""
    n = len(en_contributors)
    v = round(sum(float(r["nrc_valence"]) for r in en_contributors) / n, 4)
    a = round(sum(float(r["nrc_arousal"]) for r in en_contributors) / n, 4)
    d = round(sum(float(r["nrc_dominance"]) for r in en_contributors) / n, 4)
    l1 = round(sum(float(r["nrc_l1_vad"]) for r in en_contributors) / n, 4)
    prov = "nrc_fusion_directe" if n == 1 else "nrc_moyenne_fusion"
    return v, a, d, l1, prov


def _merge_french_consolidated(bilingual_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Étape B : fusionne et déduplique par `terme_fr_norm` unique."""
    by_fr: dict[str, list[dict[str, Any]]] = defaultdict(list)
    untranslated_general: list[dict[str, Any]] = []

    for row in bilingual_rows:
        fr_key = row["terme_fr_norm"]
        if fr_key:
            by_fr[fr_key].append(row)
        else:
            if not (
                row["ensemble_principal"] == ENSEMBLE_4_RESTANT
                and row["sous_categorie"] == "nrc_lexique_general_non_affectif"
            ):
                raise AssertionError(f"Terme non général sans traduction FR : {row['terme_norm']!r}")
            untranslated_general.append(row)

    consolidated: list[dict[str, Any]] = []

    for fr_key in sorted(by_fr):
        group = by_fr[fr_key]
        fr_natives = [r for r in group if r["langue"] == "fr"]
        en_rows = [r for r in group if r["langue"] == "en"]
        en_terms_sorted = sorted({r["terme_norm"] for r in en_rows})

        if fr_natives:
            assert len(fr_natives) == 1, f"Doublon FR natif inattendu pour {fr_key!r}"
            fr = fr_natives[0]
            final_ens = fr["ensemble_principal"]
            final_sub = fr["sous_categorie"]
            final_pole = fr["pole_moteur_ou_centre"]
            final_z = fr["couche_z_indicative"]
            final_regle = fr["regle_appliquee"]

            # Agrégation des sources
            src_tokens = set(fr["sources"].split("+"))
            if en_rows:
                src_tokens.add("NRC")
            ordered_sources = "+".join(s for s in ("DIMA", "FANCat", "NRC") if s in src_tokens)

            # Conflits préliminaires d'ensemble des contributeurs EN
            conflicts = sorted(
                {
                    f"EN({r['terme_norm']}):{r['ensemble_principal']}"
                    for r in en_rows
                    if r["ensemble_principal"] != final_ens
                }
            )

            # Moyenne NRC-VAD anti-contamination (exclure faux-amis, préférer affectifs)
            clean_en = [r for r in en_rows if r["terme_norm"] not in EN_FALSE_FRIEND_EXCLUSIONS]
            affect_en = [r for r in clean_en if r["ensemble_principal"] != ENSEMBLE_4_RESTANT]
            vad_pool = affect_en if affect_en else clean_en

            if vad_pool:
                v, a, d, l1, prov = _avg_nrc_vad(vad_pool)
            else:
                v = fr["nrc_valence"]
                a = fr["nrc_arousal"]
                d = fr["nrc_dominance"]
                l1 = fr["nrc_l1_vad"]
                prov = fr["nrc_vad_provenance"]

            if en_rows:
                statut_trad = "fr_fusionne_en"
                en_srcs_str = " | ".join(en_terms_sorted)
                src_trad = "fr_natif+" + "+".join(sorted({r["source_traduction"] for r in en_rows if r["source_traduction"]}))
            else:
                statut_trad = "fr_natif"
                en_srcs_str = fr["terme_bridge_autre_langue"]
                src_trad = "fr_natif"

            consolidated.append(
                {
                    "terme_fr": fr["terme_fr"],
                    "terme_fr_norm": fr_key,
                    "statut_traduction": statut_trad,
                    "sources": ordered_sources,
                    "ensemble_principal": final_ens,
                    "sous_categorie": final_sub,
                    "pole_moteur_ou_centre": final_pole,
                    "couche_z_indicative": final_z,
                    "regle_appliquee": final_regle,
                    "is_unigram": fr["is_unigram"],
                    "termes_en_sources": en_srcs_str,
                    "nb_termes_en_fusionnes": len(en_rows),
                    "source_traduction": src_trad,
                    "conflit_ensemble_en": " | ".join(conflicts),
                    "dima_categ_principal": fr["dima_categ_principal"],
                    "dima_classe_principale": fr["dima_classe_principale"],
                    "dima_sous_classe_principale": fr["dima_sous_classe_principale"],
                    "dima_type_principal": fr["dima_type_principal"],
                    "dima_part_disc_principale": fr["dima_part_disc_principale"],
                    "dima_est_locution": fr["dima_est_locution"],
                    "dima_nb_emplois": fr["dima_nb_emplois"],
                    "dima_toutes_classes": fr["dima_toutes_classes"],
                    "fancat_valence_mean": fr["fancat_valence_mean"],
                    "fancat_arousal_mean": fr["fancat_arousal_mean"],
                    "fancat_top_emotion": fr["fancat_top_emotion"],
                    "fancat_top_emotion_score": fr["fancat_top_emotion_score"],
                    "nrc_valence": v,
                    "nrc_arousal": a,
                    "nrc_dominance": d,
                    "nrc_l1_vad": l1,
                    "nrc_vad_provenance": prov,
                }
            )
        else:
            # Entrées EN uniquement traduites en français
            winning_ens = min(
                (r["ensemble_principal"] for r in en_rows),
                key=lambda e: ENSEMBLE_PRIORITY_RANK[e],
            )
            ens_candidates = [r for r in en_rows if r["ensemble_principal"] == winning_ens]
            sub_counts = Counter(r["sous_categorie"] for r in ens_candidates)
            winning_sub = sorted(sub_counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            rep = sorted(
                [r for r in ens_candidates if r["sous_categorie"] == winning_sub],
                key=lambda r: r["terme_norm"],
            )[0]
            final_ens = winning_ens
            final_sub = winning_sub
            final_pole = rep["pole_moteur_ou_centre"]
            final_z = rep["couche_z_indicative"]
            final_regle = rep["regle_appliquee"]

            # Vérification de cohérence 100 % française si un nouveau terme traduit correspond
            # exactement à un opérateur central de neutralité ou à un pôle moteur FR
            if fr_key in FR_EXACT_NEUTRALITE_OVERRIDES:
                sub_o, z_o = FR_EXACT_NEUTRALITE_OVERRIDES[fr_key]
                centre_o = ""
                if sub_o == "centre_Z0_veille":
                    centre_o = "Point de Veille"
                elif sub_o == "centre_Z1_surprise":
                    centre_o = "Surprise"
                elif sub_o == "centre_Z2_anticipation":
                    centre_o = "Anticipation"
                elif sub_o == "centre_Z3_emoi":
                    centre_o = "Émoi"
                elif sub_o == "centre_Z4_reserve":
                    centre_o = "Réserve"
                elif sub_o == "centre_Z5_recul":
                    centre_o = "Recul"
                elif sub_o == "centre_Z6_saisissement":
                    centre_o = "Saisissement"
                elif sub_o == "centre_Z7_suspension":
                    centre_o = "Suspension"
                final_ens, final_sub, final_pole, final_z, final_regle = (
                    ENSEMBLE_2_NEUTRALITE,
                    sub_o,
                    centre_o,
                    z_o,
                    "fr_exact_neutralite_fusion",
                )
            elif fr_key in FR_EXACT_POLE_OVERRIDES and final_ens != ENSEMBLE_4_RESTANT:
                pole_o = FR_EXACT_POLE_OVERRIDES[fr_key]
                final_ens, final_sub, final_pole, final_z, final_regle = (
                    ENSEMBLE_1_MOTEUR,
                    pole_o,
                    pole_o,
                    "Z2",
                    "fr_exact_pole_moteur_fusion",
                )

            conflicts = sorted(
                {
                    f"EN({r['terme_norm']}):{r['ensemble_principal']}"
                    for r in en_rows
                    if r["ensemble_principal"] != final_ens
                }
            )

            same_ens_clean = [
                r for r in en_rows
                if r["ensemble_principal"] == final_ens and r["terme_norm"] not in EN_FALSE_FRIEND_EXCLUSIONS
            ]
            all_clean = [r for r in en_rows if r["terme_norm"] not in EN_FALSE_FRIEND_EXCLUSIONS]
            vad_pool = same_ens_clean or all_clean or en_rows
            v, a, d, l1, prov = _avg_nrc_vad(vad_pool)

            src_tokens = set()
            for r in en_rows:
                src_tokens.update(r["sources"].split("+"))
            ordered_sources = "+".join(s for s in ("FANCat_bridge", "NRC") if s in src_tokens)

            consolidated.append(
                {
                    "terme_fr": fr_key,
                    "terme_fr_norm": fr_key,
                    "statut_traduction": "en_traduit_fr",
                    "sources": ordered_sources,
                    "ensemble_principal": final_ens,
                    "sous_categorie": final_sub,
                    "pole_moteur_ou_centre": final_pole,
                    "couche_z_indicative": final_z,
                    "regle_appliquee": final_regle,
                    "is_unigram": 0 if " " in fr_key else 1,
                    "termes_en_sources": " | ".join(en_terms_sorted),
                    "nb_termes_en_fusionnes": len(en_rows),
                    "source_traduction": "+".join(sorted({r["source_traduction"] for r in en_rows if r["source_traduction"]})),
                    "conflit_ensemble_en": " | ".join(conflicts),
                    "dima_categ_principal": "",
                    "dima_classe_principale": "",
                    "dima_sous_classe_principale": "",
                    "dima_type_principal": "",
                    "dima_part_disc_principale": "",
                    "dima_est_locution": "",
                    "dima_nb_emplois": 0,
                    "dima_toutes_classes": "",
                    "fancat_valence_mean": "",
                    "fancat_arousal_mean": "",
                    "fancat_top_emotion": "",
                    "fancat_top_emotion_score": "",
                    "nrc_valence": v,
                    "nrc_arousal": a,
                    "nrc_dominance": d,
                    "nrc_l1_vad": l1,
                    "nrc_vad_provenance": prov,
                }
            )

    # Entrées EN non traduites du lexique général
    for row in untranslated_general:
        consolidated.append(
            {
                "terme_fr": "",
                "terme_fr_norm": "",
                "statut_traduction": "en_non_traduit_lexique_general",
                "sources": row["sources"],
                "ensemble_principal": row["ensemble_principal"],
                "sous_categorie": row["sous_categorie"],
                "pole_moteur_ou_centre": "",
                "couche_z_indicative": "",
                "regle_appliquee": row["regle_appliquee"],
                "is_unigram": row["is_unigram"],
                "termes_en_sources": row["terme_norm"],
                "nb_termes_en_fusionnes": 1,
                "source_traduction": "",
                "conflit_ensemble_en": "",
                "dima_categ_principal": "",
                "dima_classe_principale": "",
                "dima_sous_classe_principale": "",
                "dima_type_principal": "",
                "dima_part_disc_principale": "",
                "dima_est_locution": "",
                "dima_nb_emplois": 0,
                "dima_toutes_classes": "",
                "fancat_valence_mean": "",
                "fancat_arousal_mean": "",
                "fancat_top_emotion": "",
                "fancat_top_emotion_score": "",
                "nrc_valence": row["nrc_valence"],
                "nrc_arousal": row["nrc_arousal"],
                "nrc_dominance": row["nrc_dominance"],
                "nrc_l1_vad": row["nrc_l1_vad"],
                "nrc_vad_provenance": "nrc_direct",
            }
        )

    # Tri 100 % déterministe et attribution d'identifiants
    consolidated.sort(
        key=lambda r: (
            r["ensemble_principal"],
            r["sous_categorie"],
            r["statut_traduction"],
            r["terme_fr_norm"],
            r["termes_en_sources"],
        )
    )
    fr_idx = 0
    en_gen_idx = 0
    for row in consolidated:
        if row["terme_fr_norm"]:
            fr_idx += 1
            row["id_terme"] = f"FR_{fr_idx:05d}"
        else:
            en_gen_idx += 1
            row["id_terme"] = f"EN_GEN_{en_gen_idx:05d}"

    return consolidated


def _filter_common_nouns(
    consolidated_rows: list[dict[str, Any]],
    dima_pos_by_lem: dict[str, set[str]],
    dima_nom_types_by_lem: dict[str, set[str]],
    fancat_en_by_fr: dict[str, str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Filtre `consolidated_rows` pour ne conserver que les noms communs.
    Archive les expressions, verbes, adjectifs, participes et adverbes dans
    `excluded_non_nouns` et ré-indexe proprement `kept_nouns`.
    """
    kept_nouns: list[dict[str, Any]] = []
    excluded_non_nouns: list[dict[str, Any]] = []

    for row in consolidated_rows:
        fr_norm = row["terme_fr_norm"]
        if fr_norm:
            en_list = [
                p.strip()
                for p in (row.get("termes_en_sources") or "").split("|")
                if p.strip()
            ]
            fancat_en = fancat_en_by_fr.get(fr_norm, "")
            has_fancat = fr_norm in fancat_en_by_fr
            is_noun, reason = classify_french_common_noun(
                terme_fr_norm=fr_norm,
                dima_pos_set=dima_pos_by_lem.get(fr_norm, set()),
                dima_nom_types=dima_nom_types_by_lem.get(fr_norm, set()),
                has_fancat=has_fancat,
                fancat_en_norm=fancat_en,
                en_sources=en_list,
            )
        else:
            is_noun, reason = classify_english_general_common_noun(row["termes_en_sources"])

        if is_noun:
            kept = dict(row)
            kept["categorie_grammaticale"] = "NOM"
            kept["regle_nom_commun"] = reason
            kept_nouns.append(kept)
        else:
            excluded_non_nouns.append(
                {
                    "terme_fr": row["terme_fr"],
                    "terme_fr_norm": fr_norm,
                    "statut_traduction": row["statut_traduction"],
                    "sources": row["sources"],
                    "ensemble_principal": row["ensemble_principal"],
                    "sous_categorie": row["sous_categorie"],
                    "termes_en_sources": row["termes_en_sources"],
                    "nb_termes_en_fusionnes": row["nb_termes_en_fusionnes"],
                    "dima_part_disc_principale": row["dima_part_disc_principale"],
                    "motif_exclusion": reason,
                }
            )

    fr_idx = 0
    en_gen_idx = 0
    for row in kept_nouns:
        if row["terme_fr_norm"]:
            fr_idx += 1
            row["id_terme"] = f"FR_{fr_idx:05d}"
        else:
            en_gen_idx += 1
            row["id_terme"] = f"EN_GEN_{en_gen_idx:05d}"

    for idx, row in enumerate(excluded_non_nouns, start=1):
        row["id_exclu"] = f"EXCL_{idx:05d}"

    return kept_nouns, excluded_non_nouns


def _write_csv_deterministic(
    path: Path,
    rows: list[dict[str, Any]],
    fieldnames: list[str] = MASTER_FIELDNAMES,
) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=fieldnames,
            delimiter=";",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def _write_sqlite_db(
    db_path: Path,
    dima_rows: list[dict[str, Any]],
    fancat_rows: list[dict[str, Any]],
    nrc_rows: list[dict[str, Any]],
    bilingual_rows: list[dict[str, Any]],
    consolidated_rows: list[dict[str, Any]],
    excluded_non_nouns: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> None:
    tmp_path = db_path.with_suffix(".sqlite.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    conn = sqlite3.connect(str(tmp_path))
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            PRAGMA journal_mode=OFF;
            PRAGMA synchronous=OFF;

            CREATE TABLE source_dima_normalise (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fichier_source TEXT NOT NULL,
                ligne_excel INTEGER NOT NULL,
                lemme_raw TEXT NOT NULL,
                lemme_norm TEXT NOT NULL,
                part_disc TEXT NOT NULL,
                dima_type TEXT NOT NULL,
                emploi TEXT,
                syntaxe TEXT,
                diatheses TEXT,
                registre TEXT,
                sem TEXT,
                classe_norm TEXT NOT NULL,
                sous_classe TEXT,
                entrees_antonymes TEXT,
                antonymie TEXT,
                categ TEXT NOT NULL,
                locution_flag_brut TEXT,
                est_locution INTEGER NOT NULL,
                nb_lignes_fusionnees INTEGER NOT NULL
            );

            CREATE TABLE source_fancat_normalise (
                french_norm TEXT PRIMARY KEY,
                french_word TEXT NOT NULL,
                english_translation TEXT NOT NULL,
                english_norm TEXT NOT NULL,
                valence_mean REAL NOT NULL,
                valence_sd REAL NOT NULL,
                arousal_mean REAL NOT NULL,
                arousal_sd REAL NOT NULL,
                n_ratings INTEGER NOT NULL,
                top_emotion TEXT NOT NULL,
                top_emotion_score REAL NOT NULL,
                awe_mean REAL NOT NULL,
                contentment_mean REAL NOT NULL,
                amusement_mean REAL NOT NULL,
                serenity_mean REAL NOT NULL,
                excitement_mean REAL NOT NULL,
                fear_mean REAL NOT NULL,
                anger_mean REAL NOT NULL,
                disgust_mean REAL NOT NULL,
                sadness_mean REAL NOT NULL,
                anxiety_mean REAL NOT NULL,
                males_awe_mean REAL NOT NULL,
                females_awe_mean REAL NOT NULL,
                males_fear_mean REAL NOT NULL,
                females_fear_mean REAL NOT NULL,
                males_anger_mean REAL NOT NULL,
                females_anger_mean REAL NOT NULL,
                males_sadness_mean REAL NOT NULL,
                females_sadness_mean REAL NOT NULL
            );

            CREATE TABLE source_nrc_vad (
                term_norm TEXT PRIMARY KEY,
                term_raw TEXT NOT NULL,
                valence REAL NOT NULL,
                arousal REAL NOT NULL,
                dominance REAL NOT NULL,
                l1_vad REAL NOT NULL,
                is_unigram INTEGER NOT NULL
            );

            CREATE TABLE termes_bilingues_detailles (
                id_bilingue TEXT PRIMARY KEY,
                terme TEXT NOT NULL,
                terme_norm TEXT NOT NULL,
                langue TEXT NOT NULL,
                terme_fr TEXT,
                terme_fr_norm TEXT,
                source_traduction TEXT,
                sources TEXT NOT NULL,
                ensemble_principal TEXT NOT NULL,
                sous_categorie TEXT NOT NULL,
                pole_moteur_ou_centre TEXT,
                couche_z_indicative TEXT,
                regle_appliquee TEXT NOT NULL,
                is_unigram INTEGER NOT NULL,
                terme_bridge_autre_langue TEXT,
                dima_categ_principal TEXT,
                dima_classe_principale TEXT,
                dima_sous_classe_principale TEXT,
                dima_type_principal TEXT,
                dima_part_disc_principale TEXT,
                dima_est_locution INTEGER,
                dima_nb_emplois INTEGER NOT NULL,
                dima_toutes_classes TEXT,
                fancat_valence_mean REAL,
                fancat_arousal_mean REAL,
                fancat_top_emotion TEXT,
                fancat_top_emotion_score REAL,
                nrc_valence REAL,
                nrc_arousal REAL,
                nrc_dominance REAL,
                nrc_l1_vad REAL,
                nrc_vad_provenance TEXT,
                UNIQUE(langue, terme_norm)
            );

            CREATE TABLE termes_consolides (
                id_terme TEXT PRIMARY KEY,
                terme_fr TEXT NOT NULL,
                terme_fr_norm TEXT NOT NULL,
                statut_traduction TEXT NOT NULL,
                sources TEXT NOT NULL,
                ensemble_principal TEXT NOT NULL,
                sous_categorie TEXT NOT NULL,
                pole_moteur_ou_centre TEXT,
                couche_z_indicative TEXT,
                regle_appliquee TEXT NOT NULL,
                categorie_grammaticale TEXT NOT NULL,
                regle_nom_commun TEXT NOT NULL,
                is_unigram INTEGER NOT NULL,
                termes_en_sources TEXT,
                nb_termes_en_fusionnes INTEGER NOT NULL,
                source_traduction TEXT,
                conflit_ensemble_en TEXT,
                dima_categ_principal TEXT,
                dima_classe_principale TEXT,
                dima_sous_classe_principale TEXT,
                dima_type_principal TEXT,
                dima_part_disc_principale TEXT,
                dima_est_locution INTEGER,
                dima_nb_emplois INTEGER NOT NULL,
                dima_toutes_classes TEXT,
                fancat_valence_mean REAL,
                fancat_arousal_mean REAL,
                fancat_top_emotion TEXT,
                fancat_top_emotion_score REAL,
                nrc_valence REAL,
                nrc_arousal REAL,
                nrc_dominance REAL,
                nrc_l1_vad REAL,
                nrc_vad_provenance TEXT,
                est_dans_lexicon_176 INTEGER NOT NULL,
                ancre_176_id INTEGER,
                ancre_176_label TEXT,
                Z_ancre INTEGER,
                type_geom_ancre TEXT,
                X_crown INTEGER,
                Y_crown INTEGER,
                type_antagonisme TEXT,
                antagoniste_176_id INTEGER,
                antagoniste_176_label TEXT,
                statut_antagonisme_lexical TEXT NOT NULL,
                antagoniste_lexical_fr TEXT,
                source_antagonisme_lexical TEXT,
                pair_id_involutif TEXT
            );

            CREATE TABLE termes_exclus_non_noms (
                id_exclu TEXT PRIMARY KEY,
                terme_fr TEXT NOT NULL,
                terme_fr_norm TEXT NOT NULL,
                statut_traduction TEXT NOT NULL,
                sources TEXT NOT NULL,
                ensemble_principal TEXT NOT NULL,
                sous_categorie TEXT NOT NULL,
                termes_en_sources TEXT,
                nb_termes_en_fusionnes INTEGER NOT NULL,
                dima_part_disc_principale TEXT,
                motif_exclusion TEXT NOT NULL
            );

            CREATE TABLE audit_metadata (
                cle TEXT PRIMARY KEY,
                valeur TEXT NOT NULL
            );
            """
        )

        cur.executemany(
            """
            INSERT INTO source_dima_normalise (
                fichier_source, ligne_excel, lemme_raw, lemme_norm, part_disc,
                dima_type, emploi, syntaxe, diatheses, registre, sem,
                classe_norm, sous_classe, entrees_antonymes, antonymie, categ,
                locution_flag_brut, est_locution, nb_lignes_fusionnees
            ) VALUES (
                :fichier_source, :ligne_excel, :lemme_raw, :lemme_norm, :part_disc,
                :dima_type, :emploi, :syntaxe, :diatheses, :registre, :sem,
                :classe_norm, :sous_classe, :entrees_antonymes, :antonymie, :categ,
                :locution_flag_brut, :est_locution, :nb_lignes_fusionnees
            )
            """,
            dima_rows,
        )

        cur.executemany(
            """
            INSERT INTO source_fancat_normalise (
                french_norm, french_word, english_translation, english_norm,
                valence_mean, valence_sd, arousal_mean, arousal_sd, n_ratings,
                top_emotion, top_emotion_score,
                awe_mean, contentment_mean, amusement_mean, serenity_mean, excitement_mean,
                fear_mean, anger_mean, disgust_mean, sadness_mean, anxiety_mean,
                males_awe_mean, females_awe_mean, males_fear_mean, females_fear_mean,
                males_anger_mean, females_anger_mean, males_sadness_mean, females_sadness_mean
            ) VALUES (
                :french_norm, :french_word, :english_translation, :english_norm,
                :valence_mean, :valence_sd, :arousal_mean, :arousal_sd, :n_ratings,
                :top_emotion, :top_emotion_score,
                :awe_mean, :contentment_mean, :amusement_mean, :serenity_mean, :excitement_mean,
                :fear_mean, :anger_mean, :disgust_mean, :sadness_mean, :anxiety_mean,
                :males_awe_mean, :females_awe_mean, :males_fear_mean, :females_fear_mean,
                :males_anger_mean, :females_anger_mean, :males_sadness_mean, :females_sadness_mean
            )
            """,
            fancat_rows,
        )

        cur.executemany(
            """
            INSERT INTO source_nrc_vad (
                term_norm, term_raw, valence, arousal, dominance, l1_vad, is_unigram
            ) VALUES (
                :term_norm, :term_raw, :valence, :arousal, :dominance, :l1_vad, :is_unigram
            )
            """,
            nrc_rows,
        )

        def _sql_row(r: dict[str, Any]) -> dict[str, Any]:
            out = dict(r)
            for k in (
                "dima_est_locution",
                "fancat_valence_mean",
                "fancat_arousal_mean",
                "fancat_top_emotion_score",
                "nrc_valence",
                "nrc_arousal",
                "nrc_dominance",
                "nrc_l1_vad",
                "ancre_176_id",
                "Z_ancre",
                "X_crown",
                "Y_crown",
                "antagoniste_176_id",
            ):
                if out.get(k) == "":
                    out[k] = None
            return out

        cur.executemany(
            """
            INSERT INTO termes_bilingues_detailles (
                id_bilingue, terme, terme_norm, langue, terme_fr, terme_fr_norm,
                source_traduction, sources, ensemble_principal, sous_categorie,
                pole_moteur_ou_centre, couche_z_indicative, regle_appliquee,
                is_unigram, terme_bridge_autre_langue, dima_categ_principal,
                dima_classe_principale, dima_sous_classe_principale,
                dima_type_principal, dima_part_disc_principale,
                dima_est_locution, dima_nb_emplois, dima_toutes_classes,
                fancat_valence_mean, fancat_arousal_mean, fancat_top_emotion,
                fancat_top_emotion_score, nrc_valence, nrc_arousal,
                nrc_dominance, nrc_l1_vad, nrc_vad_provenance
            ) VALUES (
                :id_bilingue, :terme, :terme_norm, :langue, :terme_fr, :terme_fr_norm,
                :source_traduction, :sources, :ensemble_principal, :sous_categorie,
                :pole_moteur_ou_centre, :couche_z_indicative, :regle_appliquee,
                :is_unigram, :terme_bridge_autre_langue, :dima_categ_principal,
                :dima_classe_principale, :dima_sous_classe_principale,
                :dima_type_principal, :dima_part_disc_principale,
                :dima_est_locution, :dima_nb_emplois, :dima_toutes_classes,
                :fancat_valence_mean, :fancat_arousal_mean, :fancat_top_emotion,
                :fancat_top_emotion_score, :nrc_valence, :nrc_arousal,
                :nrc_dominance, :nrc_l1_vad, :nrc_vad_provenance
            )
            """,
            [_sql_row(r) for r in bilingual_rows],
        )

        cur.executemany(
            """
            INSERT INTO termes_consolides (
                id_terme, terme_fr, terme_fr_norm, statut_traduction, sources,
                ensemble_principal, sous_categorie, pole_moteur_ou_centre,
                couche_z_indicative, regle_appliquee, categorie_grammaticale,
                regle_nom_commun, is_unigram,
                termes_en_sources, nb_termes_en_fusionnes, source_traduction,
                conflit_ensemble_en, dima_categ_principal,
                dima_classe_principale, dima_sous_classe_principale,
                dima_type_principal, dima_part_disc_principale,
                dima_est_locution, dima_nb_emplois, dima_toutes_classes,
                fancat_valence_mean, fancat_arousal_mean, fancat_top_emotion,
                fancat_top_emotion_score, nrc_valence, nrc_arousal,
                nrc_dominance, nrc_l1_vad, nrc_vad_provenance,
                est_dans_lexicon_176, ancre_176_id, ancre_176_label, Z_ancre,
                type_geom_ancre, X_crown, Y_crown, type_antagonisme,
                antagoniste_176_id, antagoniste_176_label,
                statut_antagonisme_lexical, antagoniste_lexical_fr,
                source_antagonisme_lexical, pair_id_involutif
            ) VALUES (
                :id_terme, :terme_fr, :terme_fr_norm, :statut_traduction, :sources,
                :ensemble_principal, :sous_categorie, :pole_moteur_ou_centre,
                :couche_z_indicative, :regle_appliquee, :categorie_grammaticale,
                :regle_nom_commun, :is_unigram,
                :termes_en_sources, :nb_termes_en_fusionnes, :source_traduction,
                :conflit_ensemble_en, :dima_categ_principal,
                :dima_classe_principale, :dima_sous_classe_principale,
                :dima_type_principal, :dima_part_disc_principale,
                :dima_est_locution, :dima_nb_emplois, :dima_toutes_classes,
                :fancat_valence_mean, :fancat_arousal_mean, :fancat_top_emotion,
                :fancat_top_emotion_score, :nrc_valence, :nrc_arousal,
                :nrc_dominance, :nrc_l1_vad, :nrc_vad_provenance,
                :est_dans_lexicon_176, :ancre_176_id, :ancre_176_label, :Z_ancre,
                :type_geom_ancre, :X_crown, :Y_crown, :type_antagonisme,
                :antagoniste_176_id, :antagoniste_176_label,
                :statut_antagonisme_lexical, :antagoniste_lexical_fr,
                :source_antagonisme_lexical, :pair_id_involutif
            )
            """,
            [_sql_row(r) for r in consolidated_rows],
        )

        cur.executemany(
            """
            INSERT INTO termes_exclus_non_noms (
                id_exclu, terme_fr, terme_fr_norm, statut_traduction, sources,
                ensemble_principal, sous_categorie, termes_en_sources,
                nb_termes_en_fusionnes, dima_part_disc_principale, motif_exclusion
            ) VALUES (
                :id_exclu, :terme_fr, :terme_fr_norm, :statut_traduction, :sources,
                :ensemble_principal, :sous_categorie, :termes_en_sources,
                :nb_termes_en_fusionnes, :dima_part_disc_principale, :motif_exclusion
            )
            """,
            excluded_non_nouns,
        )

        cur.executemany(
            "INSERT INTO audit_metadata (cle, valeur) VALUES (?, ?)",
            [(k, json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v) for k, v in metadata.items()],
        )

        cur.executescript(
            f"""
            CREATE UNIQUE INDEX idx_tc_unique_fr ON termes_consolides(terme_fr_norm) WHERE terme_fr_norm != '';
            CREATE INDEX idx_tc_ensemble ON termes_consolides(ensemble_principal);
            CREATE INDEX idx_tc_sous_cat ON termes_consolides(sous_categorie);
            CREATE INDEX idx_tc_statut_trad ON termes_consolides(statut_traduction);
            CREATE INDEX idx_tc_sources ON termes_consolides(sources);

            CREATE VIEW v_1_affects_moteur_predictif AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_1_MOTEUR}';

            CREATE VIEW v_2_neutralite AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_2_NEUTRALITE}';

            CREATE VIEW v_3_emotions_sentiments_humeurs AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_3_ESH}';

            CREATE VIEW v_3a_emotions AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_3_ESH}' AND sous_categorie = 'EMOTION';

            CREATE VIEW v_3b_sentiments AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_3_ESH}' AND sous_categorie = 'SENTIMENT';

            CREATE VIEW v_3c_humeurs AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_3_ESH}' AND sous_categorie = 'HUMEUR';

            CREATE VIEW v_4_restant_non_classe AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_4_RESTANT}';

            CREATE VIEW v_4a_restant_fr_et_audite AS
                SELECT * FROM termes_consolides
                WHERE ensemble_principal = '{ENSEMBLE_4_RESTANT}' AND terme_fr_norm != '';

            CREATE VIEW v_lexique_100pct_francais AS
                SELECT * FROM termes_consolides
                WHERE terme_fr_norm != '';

            CREATE VIEW v_exclus_non_noms_fr AS
                SELECT * FROM termes_exclus_non_noms
                WHERE terme_fr_norm != '';
            """
        )
        conn.commit()
    finally:
        conn.close()

    if db_path.exists():
        db_path.unlink()
    tmp_path.replace(db_path)


def _write_excel_workbook(
    xlsx_path: Path,
    bilingual_rows: list[dict[str, Any]],
    consolidated_rows: list[dict[str, Any]],
    excluded_non_nouns: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> None:
    """Génère le classeur Excel consolidé multi-onglets 100 % en français (noms communs uniquement)."""
    wb = openpyxl.Workbook(write_only=True)
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws_syn = wb.create_sheet("0_Synthese")

    def _make_styled_row(values: list[Any], is_header: bool = False):
        if not is_header:
            return values
        from openpyxl.cell import WriteOnlyCell
        cells = []
        for v in values:
            cell = WriteOnlyCell(ws_syn, value=v)
            cell.fill = header_fill
            cell.font = header_font
            cells.append(cell)
        return cells

    ws_syn.append(_make_styled_row(["Section", "Indicateur", "Valeur", "Commentaire"], is_header=True))

    fr_only = [r for r in consolidated_rows if r["terme_fr_norm"]]
    by_ens = Counter(r["ensemble_principal"] for r in consolidated_rows)
    by_ens_fr = Counter(r["ensemble_principal"] for r in fr_only)
    by_statut = Counter(r["statut_traduction"] for r in consolidated_rows)
    by_sub = Counter((r["ensemble_principal"], r["sous_categorie"]) for r in fr_only)

    ws_syn.append(["Volume bilingue brut", "Entrées bilingues avant fusion (table SQLite)", len(bilingual_rows), "3 974 FR natives + 54 801 EN NRC-VAD"])
    ws_syn.append(["Volume avant filtrage POS", "Entrées fusionnées avant filtrage noms communs", metadata["raw_consolidated_total"], f"Dont {metadata['raw_consolidated_fr_total']} entrées FR uniques"])
    ws_syn.append(["Volume consolidé (noms communs)", "Total lignes table maître (NOM uniquement)", len(consolidated_rows), "Noms communs français uniques + noms communs EN généraux"])
    ws_syn.append(["Volume français unique (NOM)", "Noms communs français uniques (0 doublon)", len(fr_only), "Expressions, verbes, adjectifs/participes et adverbes exclus"])
    ws_syn.append(["Exclusions non-noms (SQLite)", "Entrées exclues archivées (termes_exclus_non_noms)", len(excluded_non_nouns), f"Dont {metadata['excluded_non_nouns_fr_total']} entrées FR"])
    for st, cnt in sorted(by_statut.items()):
        ws_syn.append(["Statut traduction (NOM)", st, cnt, ""])

    for ens in VALID_ENSEMBLES:
        ws_syn.append([
            "Ensemble",
            ens,
            by_ens[ens],
            f"Termes français uniques={by_ens_fr[ens]}",
        ])

    for (ens, sub), cnt in sorted(by_sub.items()):
        ws_syn.append(["Sous-catégorie FR", f"{ens} :: {sub}", cnt, ""])

    for motif, cnt in sorted(metadata["exclusion_breakdown_fr"].items(), key=lambda kv: (-kv[1], kv[0])):
        ws_syn.append(["Motif exclusion FR", motif, cnt, "Archivé dans termes_exclus_non_noms"])

    for fname, digest in sorted(metadata["raw_sha256"].items()):
        ws_syn.append(["SHA-256 brut", fname, digest, "Vérifié en lecture seule"])

    for cell_note in metadata["dima_audit"]["dima_stray_cells"]:
        ws_syn.append([
            "Anomalie nettoyée",
            f"{cell_note['fichier']} L{cell_note['ligne_excel']} col {cell_note['col_index']}",
            f"{cell_note['lemme']} -> {cell_note['valeur']}",
            "Colonne excédentaire hors schéma DIMA 24 cols",
        ])

    def _add_data_sheet(title: str, rows: list[dict[str, Any]], note: str | None = None) -> None:
        ws = wb.create_sheet(title)
        if note:
            ws.append([note])
        ws.append(_make_styled_row(MASTER_FIELDNAMES, is_header=True))
        for r in rows:
            ws.append([r[k] for k in MASTER_FIELDNAMES])

    _add_data_sheet(
        "1_Affects_Moteur_Predictif",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_1_MOTEUR],
    )
    _add_data_sheet(
        "2_Neutralite_Tout_Z",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_2_NEUTRALITE],
    )
    _add_data_sheet(
        "3a_Emotions",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_3_ESH and r["sous_categorie"] == "EMOTION"],
    )
    _add_data_sheet(
        "3b_Sentiments",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_3_ESH and r["sous_categorie"] == "SENTIMENT"],
    )
    _add_data_sheet(
        "3c_Humeurs",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_3_ESH and r["sous_categorie"] == "HUMEUR"],
    )
    _add_data_sheet(
        "4_Restant_FR_et_Traduits",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_4_RESTANT and r["terme_fr_norm"]],
        note="Note : cet onglet regroupe 100 % des entrées françaises et traduites du Restant (DIMA périphériques, FANCat concrets, termes EN audités). Le lexique général anglais non affectif est dans 4_restant_non_classe.csv et cartograffect_raw_consolidee.sqlite.",
    )

    tmp_xlsx = xlsx_path.with_suffix(".xlsx.tmp")
    wb.save(tmp_xlsx)
    if xlsx_path.exists():
        xlsx_path.unlink()
    tmp_xlsx.replace(xlsx_path)


def _write_markdown_report(
    report_path: Path,
    bilingual_rows: list[dict[str, Any]],
    consolidated_rows: list[dict[str, Any]],
    excluded_non_nouns: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> None:
    fr_only = [r for r in consolidated_rows if r["terme_fr_norm"]]
    by_ens_bil = Counter((r["ensemble_principal"], r["langue"]) for r in bilingual_rows)
    by_ens_con = Counter(r["ensemble_principal"] for r in consolidated_rows)
    by_ens_fr = Counter(r["ensemble_principal"] for r in fr_only)
    by_statut = Counter(r["statut_traduction"] for r in consolidated_rows)
    by_sub_fr = Counter((r["ensemble_principal"], r["sous_categorie"]) for r in fr_only)
    excl_fr_count = metadata["excluded_non_nouns_fr_total"]

    lines = [
        "# Rapport de Consolidation Française des Bases Brutes CARTOGRAFFECT (Noms Communs)",
        "",
        "Réorganisation déterministe, traduction française intégrale, fusion dédupliquée par `terme_fr_norm` unique et **filtrage grammatical strict aux noms communs uniquement** (suppression des expressions multi-mots, verbes, adjectifs, participes et adverbes) à partir de **DIMA 1 & 2**, **FANCat** et **NRC-VAD v2.1**.",
        "",
        "## 1. Sources brutes vérifiées (SHA-256)",
        "",
        "| Fichier source | SHA-256 |",
        "| :--- | :--- |",
    ]
    for fname, digest in sorted(metadata["raw_sha256"].items()):
        lines.append(f"| `{fname}` | `{digest}` |")

    lines.extend(
        [
            "",
            "## 2. Synthèse quantitative avant et après filtrage noms communs",
            "",
            f"- **Table bilingue détaillée (SQLite `termes_bilingues_detailles`) :** `{len(bilingual_rows)}` entrées (`3974` FR + `54801` EN)",
            f"- **Volume fusionné avant filtrage grammatical :** `{metadata['raw_consolidated_total']}` lignes (dont `{metadata['raw_consolidated_fr_total']}` termes FR uniques)",
            f"- **Noms communs français uniques conservés (`terme_fr_norm != ''`) :** `{len(fr_only)}` noms communs (0 doublon)",
            f"  - `fr_natif` : `{by_statut['fr_natif']}`",
            f"  - `fr_fusionne_en` : `{by_statut['fr_fusionne_en']}`",
            f"  - `en_traduit_fr` : `{by_statut['en_traduit_fr']}`",
            f"- **Noms communs anglais généraux conservés en archive (`en_non_traduit_lexique_general`) :** `{by_statut['en_non_traduit_lexique_general']}`",
            f"- **Total table maître consolidée (`termes_consolides`, 100 % NOM) :** `{len(consolidated_rows)}` lignes",
            f"- **Exclusions non-noms archivées dans `termes_exclus_non_noms` (SQLite) :** `{len(excluded_non_nouns)}` entrées au total (dont `{excl_fr_count}` entrées FR : expressions, verbes, adjectifs/participes, adverbes)",
            "",
            "| Ensemble principal | Avant fusion (FR + EN) | Noms communs FR uniques | Noms communs EN archivés |",
            "| :--- | ---: | ---: | ---: |",
        ]
    )
    for ens in VALID_ENSEMBLES:
        bil_str = f"{by_ens_bil[(ens, 'fr')] + by_ens_bil[(ens, 'en')]} ({by_ens_bil[(ens, 'fr')]} FR + {by_ens_bil[(ens, 'en')]} EN)"
        gen_en = by_ens_con[ens] - by_ens_fr[ens]
        lines.append(f"| `{ens}` | {bil_str} | **{by_ens_fr[ens]}** | {gen_en} |")

    lines.extend(
        [
            "",
            "## 3. Détail par sous-catégorie (noms communs français uniques)",
            "",
            "| Ensemble | Sous-catégorie | Noms communs FR | Exemples français consolidés |",
            "| :--- | :--- | ---: | :--- |",
        ]
    )
    for (ens, sub), cnt in sorted(by_sub_fr.items()):
        ex_fr = [r["terme_fr"] for r in fr_only if r["ensemble_principal"] == ens and r["sous_categorie"] == sub][:6]
        lines.append(f"| `{ens}` | `{sub}` | {cnt} | {', '.join(ex_fr) or '—'} |")

    lines.extend(
        [
            "",
            "## 4. Ventilation des exclusions non-noms communs (FR, archivées dans `termes_exclus_non_noms`)",
            "",
            "| Motif d'exclusion | Effectif FR exclu | Exemples |",
            "| :--- | ---: | :--- |",
        ]
    )
    excl_fr_rows = [r for r in excluded_non_nouns if r["terme_fr_norm"]]
    for motif, cnt in sorted(metadata["exclusion_breakdown_fr"].items(), key=lambda kv: (-kv[1], kv[0])):
        ex_list = [r["terme_fr"] for r in excl_fr_rows if r["motif_exclusion"] == motif][:5]
        lines.append(f"| `{motif}` | {cnt} | {', '.join(ex_list) or '—'} |")

    lines.extend(
        [
            "",
            "## 5. Anomalies sources journalisées et nettoyées",
            "",
        ]
    )
    for item in metadata["dima_audit"]["dima_stray_cells"]:
        lines.append(
            f"- `{item['fichier']}` ligne Excel `{item['ligne_excel']}` col `{item['col_index']}` (`{item['lemme']}`): valeur hors schéma `{item['valeur']}` journalisée puis écartée."
        )

    lines.extend(
        [
            "",
            "## 6. Fichiers générés dans ce dossier",
            "",
            "- `cartograffect_raw_consolidee.sqlite` (sources normalisées + `termes_bilingues_detailles` + `termes_consolides` [NOM uniquement] + `termes_exclus_non_noms` + vues SQL)",
            "- `1_affects_moteur_predictif.csv` (100 % français, noms communs uniquement, 0 doublon)",
            "- `2_neutralite_tout_Z.csv` (100 % français, noms communs uniquement, 0 doublon)",
            "- `3_emotions_sentiments_humeurs.csv` (100 % français, noms communs uniquement, 0 doublon)",
            "- `4_restant_non_classe.csv` (noms communs FR + EN traduits + noms communs EN généraux)",
            "- `cartograffect_consolidee_fr_unifiee.csv` (100 % français, noms communs uniquement)",
            "- `cartograffect_consolidee_master.csv` (table maître noms communs)",
            "- `cartograffect_base_consolidee.xlsx` (7 onglets 100 % français, noms communs uniquement)",
            "- `RAPPORT_CONSOLIDATION.md`",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_consolidation(
    raw_dir: Path,
    output_dir: Path | None = None,
    require_raw: bool = False,
    repo_root: Path = REPO_ROOT,
) -> int:
    """Exécute la consolidation complète ou effectue un [SKIP] propre si raw absent."""
    out_dir = output_dir or raw_dir
    missing = [fname for fname in RAW_FILENAMES if not (raw_dir / fname).is_file()]
    if missing:
        print(
            "[SKIP] Fichiers sources bruts absents dans le dossier raw : "
            f"{', '.join(missing)}. Consulter DATA_PROVENANCE.md pour l'obtention locale."
        )
        return 1 if require_raw else 0

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_sha256 = {fname: _sha256_file(raw_dir / fname) for fname in RAW_FILENAMES}

    dima_rows, dima_audit = _load_dima_sources(raw_dir)
    fancat_rows = _load_fancat_source(raw_dir)
    nrc_rows = _load_nrc_vad_source(raw_dir)
    audit_by_term = _load_optional_local_nrc_audit(repo_root)

    bilingual_rows = _build_bilingual_rows(
        dima_rows=dima_rows,
        fancat_rows=fancat_rows,
        nrc_rows=nrc_rows,
        audit_by_term=audit_by_term,
    )
    raw_consolidated_rows = _merge_french_consolidated(bilingual_rows)

    dima_pos_by_lem: dict[str, set[str]] = defaultdict(set)
    dima_nom_types_by_lem: dict[str, set[str]] = defaultdict(set)
    for d_rec in dima_rows:
        lem = d_rec["lemme_norm"]
        pos = (d_rec["part_disc"] or "").strip().upper()
        if pos:
            dima_pos_by_lem[lem].add(pos)
            if pos == "NOM" and d_rec["dima_type"]:
                dima_nom_types_by_lem[lem].add(d_rec["dima_type"].strip())

    fancat_en_by_fr = {f_rec["french_norm"]: f_rec["english_norm"] for f_rec in fancat_rows}

    consolidated_rows, excluded_non_nouns = _filter_common_nouns(
        consolidated_rows=raw_consolidated_rows,
        dima_pos_by_lem=dima_pos_by_lem,
        dima_nom_types_by_lem=dima_nom_types_by_lem,
        fancat_en_by_fr=fancat_en_by_fr,
    )

    _, lex176_by_norm, lex176_by_id = load_lexicon176(repo_root)
    fr_by_norm_all = {
        r["terme_fr_norm"]: r for r in consolidated_rows if r["terme_fr_norm"]
    }
    anchor_overrides = compute_partner_anchor_overrides(
        fr_by_norm=fr_by_norm_all,
        lex176_by_norm=lex176_by_norm,
        lex176_by_id=lex176_by_id,
    )
    for row in consolidated_rows:
        row.update(
            compute_term_antagonism_fields(
                row=row,
                lex176_by_norm=lex176_by_norm,
                anchor_override_by_term=anchor_overrides,
            )
        )

    fr_only_rows = [r for r in consolidated_rows if r["terme_fr_norm"]]
    excl_fr_rows = [r for r in excluded_non_nouns if r["terme_fr_norm"]]
    excl_breakdown_fr = dict(sorted(Counter(r["motif_exclusion"] for r in excl_fr_rows).items()))

    metadata: dict[str, Any] = {
        "raw_sha256": raw_sha256,
        "dima_audit": dima_audit,
        "fancat_rows": len(fancat_rows),
        "nrc_rows": len(nrc_rows),
        "bilingual_total": len(bilingual_rows),
        "raw_consolidated_total": len(raw_consolidated_rows),
        "raw_consolidated_fr_total": sum(1 for r in raw_consolidated_rows if r["terme_fr_norm"]),
        "consolidated_total": len(consolidated_rows),
        "french_unique_total": len(fr_only_rows),
        "common_nouns_fr_total": len(fr_only_rows),
        "common_nouns_total": len(consolidated_rows),
        "excluded_non_nouns_fr_total": len(excl_fr_rows),
        "excluded_non_nouns_total": len(excluded_non_nouns),
        "exclusion_breakdown_fr": excl_breakdown_fr,
        "audit_local_loaded": len(audit_by_term) > 0,
    }

    _write_sqlite_db(
        out_dir / "cartograffect_raw_consolidee.sqlite",
        dima_rows=dima_rows,
        fancat_rows=fancat_rows,
        nrc_rows=nrc_rows,
        bilingual_rows=bilingual_rows,
        consolidated_rows=consolidated_rows,
        excluded_non_nouns=excluded_non_nouns,
        metadata=metadata,
    )

    _write_csv_deterministic(out_dir / "cartograffect_consolidee_master.csv", consolidated_rows)
    _write_csv_deterministic(out_dir / "cartograffect_consolidee_fr_unifiee.csv", fr_only_rows)
    _write_csv_deterministic(
        out_dir / "1_affects_moteur_predictif.csv",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_1_MOTEUR],
    )
    _write_csv_deterministic(
        out_dir / "2_neutralite_tout_Z.csv",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_2_NEUTRALITE],
    )
    _write_csv_deterministic(
        out_dir / "3_emotions_sentiments_humeurs.csv",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_3_ESH],
    )
    _write_csv_deterministic(
        out_dir / "4_restant_non_classe.csv",
        [r for r in consolidated_rows if r["ensemble_principal"] == ENSEMBLE_4_RESTANT],
    )

    _write_excel_workbook(
        out_dir / "cartograffect_base_consolidee.xlsx",
        bilingual_rows=bilingual_rows,
        consolidated_rows=consolidated_rows,
        excluded_non_nouns=excluded_non_nouns,
        metadata=metadata,
    )
    _write_markdown_report(
        out_dir / "RAPPORT_CONSOLIDATION.md",
        bilingual_rows=bilingual_rows,
        consolidated_rows=consolidated_rows,
        excluded_non_nouns=excluded_non_nouns,
        metadata=metadata,
    )

    counts_fr = Counter(r["ensemble_principal"] for r in fr_only_rows)
    print(
        f"[OK] Consolidation noms communs terminée : {len(fr_only_rows)} noms communs FR uniques "
        f"(exclus FR : {len(excl_fr_rows)} ; total maître NOM : {len(consolidated_rows)})."
    )
    for ens in VALID_ENSEMBLES:
        print(f"  - {ens}: {counts_fr[ens]} FR uniques")

    dima_ant_map: dict[str, set[str]] = defaultdict(set)
    for d_rec in dima_rows:
        if (d_rec["part_disc"] or "").strip().upper() == "NOM" and d_rec["antonymie"]:
            dima_ant_map[d_rec["lemme_norm"]].add(d_rec["antonymie"].strip())
    dima_ant_by_lem = {k: " | ".join(sorted(v)) for k, v in dima_ant_map.items()}

    rc_comp = build_complementary_lexicon176(
        raw_dir=raw_dir,
        output_dir=out_dir,
        require_raw=require_raw,
        repo_root=repo_root,
        consolidated_rows=consolidated_rows,
        dima_ant_by_lem=dima_ant_by_lem,
    )
    return rc_comp


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Consolide et traduit en français les bases brutes CARTOGRAFFECT dans data/raw/.")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=REPO_ROOT / "data" / "raw",
        help="Dossier contenant les 4 fichiers sources bruts.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Dossier de sortie (par défaut identique à --raw-dir).",
    )
    parser.add_argument(
        "--require-raw",
        action="store_true",
        help="Échoue (code 1) au lieu de [SKIP] si un fichier brut est absent.",
    )
    args = parser.parse_args(argv)
    return run_consolidation(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
        require_raw=args.require_raw,
    )


if __name__ == "__main__":
    raise SystemExit(main())
