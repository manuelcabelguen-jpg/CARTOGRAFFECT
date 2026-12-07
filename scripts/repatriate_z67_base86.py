#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Micro-passe A2 — Rapatriement clinique des strates Z ∈ {6, 7} vers les bassins
de la Base 86 (Z ∈ {2..5}), archivage hors champ clinique et réparation complète
des paires involutives.

Ne modifie jamais les fichiers Lean 4 / prouveurs formels, les données brutes,
ni les livrables de la Micro-passe A1 (`base86_grille_active_z05.csv`, etc.).
Politique FAIR4RS : en l'absence du classeur source dans `--input`, affiche
`[SKIP]` propre (code 0, ou 1 si `--require-raw`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[0]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_base86_clinique import (  # noqa: E402
    DEFAULT_INPUT_XLSX,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_REPORTS_DIR,
    DEFAULT_RULES_JSON as DEFAULT_RULES_A1_JSON,
    EXPECTED_PURGE_SET4_IDS,
    PROTECTED_ANCHOR_IDS,
    QUARANTINE_EXTRA_COLS,
    _build_modulateurs_paires_schema,
    _build_modulateurs_schema,
    _configure_stdio,
    _load_noise_rules,
    _read_excel_sheets,
    _rel_posix,
    _write_csv_atomic,
    _write_sqlite_atomic,
    _write_text_atomic,
)

DEFAULT_RULES_A2_JSON = REPO_ROOT / "config" / "rules_repatriation_z67.json"
DEFAULT_RULES_Z01_JSON = REPO_ROOT / "config" / "rules_reinject_z01.json"
DEFAULT_RULES_Z2_JSON = REPO_ROOT / "config" / "rules_reinject_z2.json"

ALLOWED_MODULATEURS_CLINIQUES = frozenset({
    "intensite_paroxystique",
    "chronicisation_thymique",
    "inhibition_motrice",
    "alerte_somatique",
    "specialisation_relationnelle",
    "cible_therapeutique",
})

CENTRAL_ANCHOR_IDS = frozenset({1, 2, 3, 12, 29, 54})

A2_EXTRA_COLS = (
    "statut_bassin",
    "registre_origine_176",
    "ancre_origine_176_id",
    "ancre_origine_176",
    "Z_origine",
    "subsector_origine",
    "ancre_86_id",
    "ancre_86_label",
    "Z_86",
    "X_86",
    "Y_86",
    "modulateur_clinique",
    "override_subsector",
    "justification_repatriation",
    "pair_id_involutif_origine",
)

ARCHIVE_EXTRA_COLS = (
    "categorie_archive",
    "origine_regle",
    "justification_archive",
)

CORR_A2_EXTRA_COLS = (
    "nb_complement_z05_A",
    "nb_rapatrie_z67_A",
    "nb_complement_z05_B",
    "nb_rapatrie_z67_B",
)

PAIRES_A2_EXTRA_COLS = (
    "perimetre_origine",
    "ancre_a_label_origine",
    "Z_a_origine",
    "ancre_b_label_origine",
    "Z_b_origine",
    "ancre_a_86_label",
    "Z_a_86",
    "ancre_b_86_label",
    "Z_b_86",
    "statut_pole_a",
    "statut_pole_b",
    "statut_paire_a2",
    "lien_actif_base86",
)

PAIRES_L176_Z67_COLS = [
    "pair_id_involutif",
    "type_paire",
    "id_global_a",
    "terme_a",
    "Z_a_origine",
    "ancre_a_86_label",
    "Z_a_86",
    "statut_pole_a",
    "id_global_b",
    "terme_b",
    "Z_b_origine",
    "ancre_b_86_label",
    "Z_b_86",
    "statut_pole_b",
    "statut_paire_a2",
    "lien_actif_base86",
]

RUPTURES_LOG_COLS = [
    "source_table",
    "pair_id_involutif",
    "perimetre_origine",
    "id_global_survivant",
    "terme_survivant",
    "statut_survivant",
    "ancre_86_survivant",
    "Z_86_survivant",
    "terme_perdu",
    "statut_terme_perdu",
    "motif_rupture",
    "action_appliquee",
]

INHERITED_ANCHOR_FIELDS = (
    "Z",
    "X_crown",
    "Y_crown",
    "type_geom",
    "subsector_17_v3",
    "ancre_176_id",
    "ancre_176_label",
    "antagoniste_176_id",
    "antagoniste_176_label",
    "groupe_antagonisme",
    "type_antagonisme",
    "sous_groupe_prototypique",
    "couple_prototypique_176",
    "pole_cote",
)


def _load_z2_rules(rules_path: Path) -> dict[str, Any]:
    if not rules_path.is_file():
        raise FileNotFoundError(f"Fichier de règles Z2 absent : {rules_path}")
    data = json.loads(rules_path.read_text(encoding="utf-8"))
    required_keys = {
        "schema_version",
        "micro_passe",
        "scope",
        "reinjections",
    }
    missing = sorted(required_keys - set(data.keys()))
    if missing:
        raise ValueError(f"Clé(s) manquante(s) dans {rules_path.name} : {missing}")
    return data


def _validate_z2_rules(
    rules_z2: dict[str, Any],
    active_comp_a1: list[dict[str, Any]],
    ancres_86: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Valide exhaustivement les règles de réinjection Z=2 -> Z ∈ {3..5}."""
    z2_comps = [r for r in active_comp_a1 if int(r["Z"]) == 2]
    by_id_z2 = {str(r["id_global"]): r for r in z2_comps}
    if len(by_id_z2) != len(z2_comps):
        raise ValueError("Identifiants id_global dupliqués dans les compléments Z=2")

    ancres_by_id = {int(a["ancre_176_id"]): a for a in ancres_86}
    reinject_by_id: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()

    for entry in rules_z2["reinjections"]:
        gid = str(entry.get("id_global") or "").strip()
        if not gid:
            raise ValueError("Entrée sans id_global dans rules_z2.reinjections")
        if gid in seen_ids:
            raise ValueError(f"Doublon id_global '{gid}' dans rules_z2")
        if gid not in by_id_z2:
            raise ValueError(f"Entrée '{gid}' dans rules_z2 absente des compléments actifs Z=2")
        seen_ids.add(gid)
        src = by_id_z2[gid]

        checks = (
            ("terme_fr", str(src["terme_fr"]).strip(), str(entry.get("terme_fr") or "").strip()),
            (
                "registre_origine_176",
                str(src["registre_lexicon"]).strip(),
                str(entry.get("registre_origine_176") or "").strip(),
            ),
            ("Z_origine", 2, int(entry.get("Z_origine", -1))),
            (
                "ancre_origine_176_id",
                int(src["ancre_176_id"]),
                int(entry.get("ancre_origine_176_id", -1)),
            ),
            (
                "ancre_origine_176",
                str(src["ancre_176_label"]).strip(),
                str(entry.get("ancre_origine_176") or "").strip(),
            ),
            (
                "subsector_origine",
                str(src["subsector_17_v3"]).strip(),
                str(entry.get("subsector_origine") or "").strip(),
            ),
        )
        for field_name, expected_val, actual_val in checks:
            if expected_val != actual_val:
                raise ValueError(
                    f"Parité source Z2 invalide pour {gid} ({field_name}) : "
                    f"attendu {expected_val!r}, reçu {actual_val!r}"
                )

        aid = int(entry.get("ancre_86_id", -1))
        if aid not in ancres_by_id:
            raise ValueError(
                f"Ancre cible Z2 invalide pour {gid} ({entry['terme_fr']}) : ancre_86_id={aid}"
            )
        anc = ancres_by_id[aid]
        z_86 = int(anc["Z"])
        if not (3 <= z_86 <= 5):
            raise ValueError(
                f"Couche cible hors Z ∈ {{3..5}} pour réinjection Z2 {gid} ({entry['terme_fr']}) : Z_86={z_86}"
            )

        target_checks = (
            ("ancre_86_label", str(anc["terme_fr"]), str(entry.get("ancre_86_label") or "")),
            ("subsector_cible", str(anc["subsector_17_v3"]), str(entry.get("subsector_cible") or "")),
            ("X_86", int(anc["X_crown"]), int(entry.get("X_86", 999))),
            ("Y_86", int(anc["Y_crown"]), int(entry.get("Y_86", 999))),
            ("Z_86", z_86, int(entry.get("Z_86", -1))),
        )
        for field_name, expected_val, actual_val in target_checks:
            if expected_val != actual_val:
                raise ValueError(
                    f"Ancre cible Z2 incohérente pour {gid} ({field_name}) : "
                    f"attendu {expected_val!r}, reçu {actual_val!r}"
                )

        override = bool(entry.get("override_subsector", False))
        src_sub = str(src["subsector_17_v3"]).strip()
        tgt_sub = str(anc["subsector_17_v3"]).strip()
        if src_sub != tgt_sub and not override:
            raise ValueError(
                f"Violation de conservation subsector_17_v3 Z2 pour {gid} "
                f"({entry['terme_fr']}) : {src_sub} -> {tgt_sub} sans override_subsector=True"
            )
        if src_sub == tgt_sub and override:
            raise ValueError(
                f"override_subsector=True superflu pour réinjection Z2 {gid} ({entry['terme_fr']}) "
                f"car {src_sub} == {tgt_sub}"
            )
        justif = str(entry.get("justification_clinique") or "").strip()
        if not justif:
            raise ValueError(f"Justification clinique obligatoire manquante pour réinjection Z2 {gid}")

        reinject_by_id[gid] = dict(entry)

    missing_z2 = sorted(set(by_id_z2.keys()) - seen_ids)
    if missing_z2:
        raise ValueError(
            f"Partition compléments Z=2 incomplète ({len(missing_z2)} manquants) : {missing_z2[:10]}"
        )
    return reinject_by_id


def _load_z01_rules(rules_path: Path) -> dict[str, Any]:
    if not rules_path.is_file():
        raise FileNotFoundError(f"Fichier de règles Z01 absent : {rules_path}")
    data = json.loads(rules_path.read_text(encoding="utf-8"))
    required_keys = {
        "schema_version",
        "micro_passe",
        "scope",
        "reinjections",
    }
    missing = sorted(required_keys - set(data.keys()))
    if missing:
        raise ValueError(f"Clé(s) manquante(s) dans {rules_path.name} : {missing}")
    return data


def _validate_z01_rules(
    rules_z01: dict[str, Any],
    active_comp_a1: list[dict[str, Any]],
    ancres_86: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Valide exhaustivement les règles de sanctuarisation Z ∈ {0, 1} -> Z ∈ {3..5}."""
    z01_comps = [r for r in active_comp_a1 if int(r["Z"]) in {0, 1}]
    by_id_z01 = {str(r["id_global"]): r for r in z01_comps}
    if len(by_id_z01) != len(z01_comps):
        raise ValueError("Identifiants id_global dupliqués dans les compléments Z ∈ {0, 1}")

    ancres_by_id = {int(a["ancre_176_id"]): a for a in ancres_86}
    reinject_by_id: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()

    for entry in rules_z01["reinjections"]:
        gid = str(entry.get("id_global") or "").strip()
        if not gid:
            raise ValueError("Entrée sans id_global dans rules_z01.reinjections")
        if gid in seen_ids:
            raise ValueError(f"Doublon id_global '{gid}' dans rules_z01")
        if gid not in by_id_z01:
            raise ValueError(f"Entrée '{gid}' dans rules_z01 absente des compléments actifs Z ∈ {{0, 1}}")
        seen_ids.add(gid)
        src = by_id_z01[gid]
        src_z = int(src["Z"])

        checks = (
            ("terme_fr", str(src["terme_fr"]).strip(), str(entry.get("terme_fr") or "").strip()),
            (
                "registre_origine_176",
                str(src["registre_lexicon"]).strip(),
                str(entry.get("registre_origine_176") or "").strip(),
            ),
            ("Z_origine", src_z, int(entry.get("Z_origine", -1))),
            (
                "ancre_origine_176_id",
                int(src["ancre_176_id"]),
                int(entry.get("ancre_origine_176_id", -1)),
            ),
            (
                "ancre_origine_176",
                str(src["ancre_176_label"]).strip(),
                str(entry.get("ancre_origine_176") or "").strip(),
            ),
            (
                "subsector_origine",
                str(src["subsector_17_v3"]).strip(),
                str(entry.get("subsector_origine") or "").strip(),
            ),
        )
        for field_name, expected_val, actual_val in checks:
            if expected_val != actual_val:
                raise ValueError(
                    f"Parité source Z01 invalide pour {gid} ({field_name}) : "
                    f"attendu {expected_val!r}, reçu {actual_val!r}"
                )

        aid = int(entry.get("ancre_86_id", -1))
        if aid not in ancres_by_id:
            raise ValueError(
                f"Ancre cible Z01 invalide pour {gid} ({entry['terme_fr']}) : ancre_86_id={aid}"
            )
        anc = ancres_by_id[aid]
        z_86 = int(anc["Z"])
        if not (3 <= z_86 <= 5):
            raise ValueError(
                f"Couche cible hors Z ∈ {{3..5}} pour réinjection Z01 {gid} ({entry['terme_fr']}) : Z_86={z_86}"
            )

        target_checks = (
            ("ancre_86_label", str(anc["terme_fr"]), str(entry.get("ancre_86_label") or "")),
            ("subsector_cible", str(anc["subsector_17_v3"]), str(entry.get("subsector_cible") or "")),
            ("X_86", int(anc["X_crown"]), int(entry.get("X_86", 999))),
            ("Y_86", int(anc["Y_crown"]), int(entry.get("Y_86", 999))),
            ("Z_86", z_86, int(entry.get("Z_86", -1))),
        )
        for field_name, expected_val, actual_val in target_checks:
            if expected_val != actual_val:
                raise ValueError(
                    f"Ancre cible Z01 incohérente pour {gid} ({field_name}) : "
                    f"attendu {expected_val!r}, reçu {actual_val!r}"
                )

        override = bool(entry.get("override_subsector", False))
        src_sub = str(src["subsector_17_v3"]).strip()
        tgt_sub = str(anc["subsector_17_v3"]).strip()
        if src_sub != tgt_sub and not override:
            raise ValueError(
                f"Violation de conservation subsector_17_v3 Z01 pour {gid} "
                f"({entry['terme_fr']}) : {src_sub} -> {tgt_sub} sans override_subsector=True"
            )
        if src_sub == tgt_sub and override:
            raise ValueError(
                f"override_subsector=True superflu pour réinjection Z01 {gid} ({entry['terme_fr']}) "
                f"car {src_sub} == {tgt_sub}"
            )
        justif = str(entry.get("justification_clinique") or "").strip()
        if not justif:
            raise ValueError(f"Justification clinique obligatoire manquante pour réinjection Z01 {gid}")

        reinject_by_id[gid] = dict(entry)

    missing_z01 = sorted(set(by_id_z01.keys()) - seen_ids)
    if missing_z01:
        raise ValueError(
            f"Partition compléments Z ∈ {{0, 1}} incomplète ({len(missing_z01)} manquants) : {missing_z01[:10]}"
        )
    return reinject_by_id


def _load_a2_rules(rules_path: Path) -> dict[str, Any]:
    if not rules_path.is_file():
        raise FileNotFoundError(f"Fichier de règles A2 absent : {rules_path}")
    data = json.loads(rules_path.read_text(encoding="utf-8"))
    required_keys = {
        "schema_version",
        "micro_passe",
        "allowed_modulateurs_cliniques",
        "scope",
        "repatriations",
        "quarantine_non_affectif_z67",
        "archive_hors_clinique_z67",
    }
    missing = sorted(required_keys - set(data.keys()))
    if missing:
        raise ValueError(f"Clé(s) manquante(s) dans {rules_path.name} : {missing}")
    if set(data["allowed_modulateurs_cliniques"]) != ALLOWED_MODULATEURS_CLINIQUES:
        raise ValueError(
            "Liste allowed_modulateurs_cliniques non conforme aux 6 modulateurs attendus"
        )
    return data


def _reconstruct_a1_state(
    noyau_z05: list[dict[str, Any]],
    rules_a1: dict[str, Any],
    rules_a1_path: Path,
    set4_all: list[dict[str, Any]],
    set4_cols: list[str],
    paires_all: list[dict[str, Any]],
    paires_cols: list[str],
) -> dict[str, Any]:
    """Reconstruit en mémoire l'état canonique A1 sans réécrire les fichiers A1."""
    if len(noyau_z05) != 500:
        raise ValueError(f"Effectif Z<=5 inattendu : {len(noyau_z05)} (attendu 500)")

    by_id_z05 = {str(r["id_global"]): r for r in noyau_z05}
    if len(by_id_z05) != 500:
        raise ValueError("Identifiants id_global dupliqués sur Z<=5")

    ancres_86: list[dict[str, Any]] = []
    for r in noyau_z05:
        if r["registre_lexicon"] != "LEXICON_176":
            continue
        row = dict(r)
        row["registre_lexicon"] = "LEXICON_86"
        if (
            row["id_global"] in PROTECTED_ANCHOR_IDS
            or row["ensemble_principal"] == "LEXICON_176_REFERENCE"
        ):
            row["ensemble_principal"] = "LEXICON_86_REFERENCE"
        ancres_86.append(row)
    ancres_86.sort(key=lambda r: (int(r["Z"]), int(r["ancre_176_id"])))
    anchor_ids_set = {str(r["id_global"]) for r in ancres_86}
    if len(ancres_86) != 86:
        raise ValueError(f"Nombre d'ancres LEXICON_86 inattendu : {len(ancres_86)}")

    quarantine_a1: list[dict[str, Any]] = []
    quarantined_ids_a1: set[str] = set()

    purge_set4 = [
        r
        for r in noyau_z05
        if r["registre_lexicon"] == "COMPLEMENT_176"
        and r["ensemble_principal"] == "4_RESTANT_NON_CLASSE"
    ]
    if {str(r["id_global"]) for r in purge_set4} != EXPECTED_PURGE_SET4_IDS:
        raise ValueError("Divergence sur les 22 compléments 4_RESTANT_NON_CLASSE A1")

    for r in sorted(purge_set4, key=lambda x: (int(x["Z"]), str(x["id_global"]))):
        qrow = dict(r)
        qrow["motif_quarantaine"] = "non_affectif_set4_sur_grille"
        qrow["categorie_quarantaine"] = "non_affectif_set4_sur_grille"
        qrow["sous_motif_quarantaine"] = str(r.get("sous_categorie") or "")
        qrow["source_regle_quarantaine"] = "purge_set4_sur_grille_z05"
        qrow["justification_clinique"] = (
            "Complément COMPLEMENT_176 classé 4_RESTANT_NON_CLASSE sur Z<=5 "
            "déplacé hors grille active"
        )
        quarantine_a1.append(qrow)
        quarantined_ids_a1.add(str(r["id_global"]))

    for cat in rules_a1["categories"]:
        cat_id = str(cat["id"])
        motif = str(cat["motif_quarantaine"])
        for entry in cat["entries"]:
            gid = str(entry["id_global"])
            if gid in anchor_ids_set or gid in PROTECTED_ANCHOR_IDS:
                raise ValueError(f"Garde-fou A1 : ancre ciblée ({gid})")
            if gid not in by_id_z05:
                raise ValueError(f"Entrée A1 absente de Z<=5 : {gid}")
            src_row = by_id_z05[gid]
            if gid in quarantined_ids_a1:
                raise ValueError(f"Doublon de quarantaine A1 : {gid}")
            if str(src_row["terme_fr"]).strip() != str(entry["terme_fr"]).strip():
                raise ValueError(f"Libellé A1 incohérent pour {gid}")
            qrow = dict(src_row)
            qrow["motif_quarantaine"] = motif
            qrow["categorie_quarantaine"] = cat_id
            qrow["sous_motif_quarantaine"] = str(entry["sous_motif"])
            qrow["source_regle_quarantaine"] = _rel_posix(rules_a1_path)
            qrow["justification_clinique"] = str(entry["justification"])
            quarantine_a1.append(qrow)
            quarantined_ids_a1.add(gid)

    active_comp_a1 = [
        dict(r)
        for r in noyau_z05
        if r["registre_lexicon"] == "COMPLEMENT_176"
        and str(r["id_global"]) not in quarantined_ids_a1
    ]

    modulateurs_cols = _build_modulateurs_schema(set4_cols)
    modulateurs_rows: list[dict[str, Any]] = []
    for r in set4_all:
        if r["registre_lexicon"] != "DISPOSITION_SET4":
            continue
        mrow = {
            c: r.get(c)
            for c in modulateurs_cols
            if c not in {"registre_source", "couple_dispositionnel"}
        }
        mrow["registre_lexicon"] = "MODULATEURS_DISPOSITIONNELS"
        mrow["registre_source"] = "DISPOSITION_SET4"
        mrow["couple_dispositionnel"] = r.get("couple_prototypique_176")
        modulateurs_rows.append(mrow)
    modulateurs_rows.sort(key=lambda r: (str(r["pair_id_involutif"]), str(r["id_global"])))

    modulateurs_paires_cols = _build_modulateurs_paires_schema(paires_cols)
    modulateurs_paires_rows: list[dict[str, Any]] = []
    for r in paires_all:
        if r["registre_paire"] != "DISPOSITION_SET4":
            continue
        prow = {
            c: r.get(c)
            for c in modulateurs_paires_cols
            if c != "registre_paire_source"
        }
        prow["registre_paire"] = "MODULATEURS_DISPOSITIONNELS"
        prow["registre_paire_source"] = "DISPOSITION_SET4"
        modulateurs_paires_rows.append(prow)
    modulateurs_paires_rows.sort(key=lambda r: str(r["pair_id_involutif"]))

    raw_comp_counts = Counter(
        int(r["ancre_176_id"])
        for r in noyau_z05
        if r["registre_lexicon"] == "COMPLEMENT_176"
    )
    a1_comp_counts = Counter(int(r["ancre_176_id"]) for r in active_comp_a1)

    return {
        "ancres_86": ancres_86,
        "active_comp_a1": active_comp_a1,
        "quarantine_a1": quarantine_a1,
        "quarantined_ids_a1": quarantined_ids_a1,
        "modulateurs_cols": modulateurs_cols,
        "modulateurs_rows": modulateurs_rows,
        "modulateurs_paires_cols": modulateurs_paires_cols,
        "modulateurs_paires_rows": modulateurs_paires_rows,
        "empty_anchors_raw": sorted(
            [a for a in ancres_86 if raw_comp_counts[int(a["ancre_176_id"])] == 0],
            key=lambda r: (int(r["Z"]), int(r["ancre_176_id"])),
        ),
        "empty_anchors_a1": sorted(
            [a for a in ancres_86 if a1_comp_counts[int(a["ancre_176_id"])] == 0],
            key=lambda r: (int(r["Z"]), int(r["ancre_176_id"])),
        ),
    }


def _validate_a2_rules(
    rules_a2: dict[str, Any],
    noyau_z67: list[dict[str, Any]],
    ancres_86: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Valide exhaustivement les 177 règles A2 contre l'Excel Z6-Z7 et la Base 86."""
    by_id_z67 = {str(r["id_global"]): r for r in noyau_z67}
    if len(by_id_z67) != len(noyau_z67):
        raise ValueError("Identifiants id_global dupliqués dans Z6-Z7")

    ancres_by_id = {int(a["ancre_176_id"]): a for a in ancres_86}
    repat_by_id: dict[str, dict[str, Any]] = {}
    quar_by_id: dict[str, dict[str, Any]] = {}
    arch_by_id: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()

    def _check_source_parity(entry: dict[str, Any], bucket_name: str) -> dict[str, Any]:
        gid = str(entry.get("id_global") or "").strip()
        if not gid:
            raise ValueError(f"Entrée sans id_global dans {bucket_name}")
        if gid in seen_ids:
            raise ValueError(f"Doublon id_global '{gid}' dans {rules_a2.get('micro_passe')}")
        if gid not in by_id_z67:
            raise ValueError(
                f"Entrée '{gid}' dans {bucket_name} absente de Z ∈ {{6, 7}}"
            )
        seen_ids.add(gid)
        src = by_id_z67[gid]

        checks = (
            ("terme_fr", str(src["terme_fr"]).strip(), str(entry.get("terme_fr") or "").strip()),
            (
                "registre_origine_176",
                str(src["registre_lexicon"]).strip(),
                str(entry.get("registre_origine_176") or "").strip(),
            ),
            ("Z_origine", int(src["Z"]), int(entry.get("Z_origine", -1))),
            (
                "ancre_origine_176_id",
                int(src["ancre_176_id"]),
                int(entry.get("ancre_origine_176_id", -1)),
            ),
            (
                "ancre_origine_176",
                str(src["ancre_176_label"]).strip(),
                str(entry.get("ancre_origine_176") or "").strip(),
            ),
            (
                "subsector_origine",
                str(src["subsector_17_v3"]).strip(),
                str(entry.get("subsector_origine") or "").strip(),
            ),
        )
        for field_name, expected_val, actual_val in checks:
            if expected_val != actual_val:
                raise ValueError(
                    f"Parité source invalide pour {gid} ({field_name}) : "
                    f"attendu {expected_val!r}, reçu {actual_val!r}"
                )
        return src

    for entry in rules_a2["repatriations"]:
        src = _check_source_parity(entry, "repatriations")
        gid = str(entry["id_global"])
        aid = int(entry.get("ancre_86_id", -1))
        if aid not in ancres_by_id:
            raise ValueError(
                f"Ancre cible invalide pour {gid} ({entry['terme_fr']}) : ancre_86_id={aid}"
            )
        anc = ancres_by_id[aid]
        z_86 = int(anc["Z"])
        if not (3 <= z_86 <= 5):
            raise ValueError(
                f"Couche cible hors Z ∈ {{3..5}} pour {gid} ({entry['terme_fr']}) : Z_86={z_86}"
            )

        target_checks = (
            ("ancre_86_label", str(anc["terme_fr"]), str(entry.get("ancre_86_label") or "")),
            ("subsector_cible", str(anc["subsector_17_v3"]), str(entry.get("subsector_cible") or "")),
            ("X_86", int(anc["X_crown"]), int(entry.get("X_86", 999))),
            ("Y_86", int(anc["Y_crown"]), int(entry.get("Y_86", 999))),
            ("Z_86", z_86, int(entry.get("Z_86", -1))),
        )
        for field_name, expected_val, actual_val in target_checks:
            if expected_val != actual_val:
                raise ValueError(
                    f"Ancre cible incohérente pour {gid} ({field_name}) : "
                    f"attendu {expected_val!r}, reçu {actual_val!r}"
                )

        mod = str(entry.get("modulateur_clinique") or "").strip()
        if mod not in ALLOWED_MODULATEURS_CLINIQUES:
            raise ValueError(
                f"Modulateur clinique invalide pour {gid} ({entry['terme_fr']}) : {mod!r}"
            )
        if mod == "inhibition_motrice" and int(anc["Y_crown"]) > 0:
            raise ValueError(
                f"Incohérence clinique inhibition_motrice sur Y > 0 pour {gid} "
                f"({entry['terme_fr']}) -> {anc['terme_fr']} (Y_86={anc['Y_crown']})"
            )

        override = bool(entry.get("override_subsector", False))
        src_sub = str(src["subsector_17_v3"]).strip()
        tgt_sub = str(anc["subsector_17_v3"]).strip()
        if src_sub != tgt_sub and not override:
            raise ValueError(
                f"Violation de conservation stricte de subsector_17_v3 pour {gid} "
                f"({entry['terme_fr']}) : {src_sub} -> {tgt_sub} sans override_subsector=True"
            )
        if src_sub == tgt_sub and override:
            raise ValueError(
                f"override_subsector=True superflu pour {gid} ({entry['terme_fr']}) "
                f"car {src_sub} == {tgt_sub}"
            )
        justif = str(entry.get("justification_clinique") or "").strip()
        if override and not justif:
            raise ValueError(
                f"Justification clinique obligatoire manquante pour override {gid}"
            )

        repat_by_id[gid] = dict(entry)

    for entry in rules_a2["quarantine_non_affectif_z67"]:
        _check_source_parity(entry, "quarantine_non_affectif_z67")
        quar_by_id[str(entry["id_global"])] = dict(entry)

    for entry in rules_a2["archive_hors_clinique_z67"]:
        _check_source_parity(entry, "archive_hors_clinique_z67")
        arch_by_id[str(entry["id_global"])] = dict(entry)

    missing_z67 = sorted(set(by_id_z67.keys()) - seen_ids)
    if missing_z67:
        raise ValueError(
            f"Partition Z6-Z7 incomplète ({len(missing_z67)} manquants) : {missing_z67[:10]}"
        )
    if len(seen_ids) != len(noyau_z67):
        raise ValueError(
            f"Effectif total Z6-Z7 incohérent : {len(seen_ids)} != {len(noyau_z67)}"
        )

    return repat_by_id, quar_by_id, arch_by_id


def _make_active_row_z05(row: dict[str, Any], is_anchor: bool) -> dict[str, Any]:
    out = dict(row)
    out["statut_bassin"] = "ANCRE_86" if is_anchor else "COMPLEMENT_Z05"
    out["registre_origine_176"] = "LEXICON_176" if is_anchor else "COMPLEMENT_176"
    out["ancre_origine_176_id"] = int(row["ancre_176_id"])
    out["ancre_origine_176"] = str(row["ancre_176_label"])
    out["Z_origine"] = int(row["Z"])
    out["subsector_origine"] = str(row["subsector_17_v3"])
    out["ancre_86_id"] = int(row["ancre_176_id"])
    out["ancre_86_label"] = str(row["ancre_176_label"])
    out["Z_86"] = int(row["Z"])
    out["X_86"] = int(row["X_crown"])
    out["Y_86"] = int(row["Y_crown"])
    out["modulateur_clinique"] = None
    out["override_subsector"] = False
    out["justification_repatriation"] = None
    out["pair_id_involutif_origine"] = row.get("pair_id_involutif")
    return out


def _make_reinjected_z2_row(
    src_row: dict[str, Any],
    rule: dict[str, Any],
    target_anchor: dict[str, Any],
) -> dict[str, Any]:
    out = dict(src_row)
    for field in INHERITED_ANCHOR_FIELDS:
        out[field] = target_anchor[field]
    out["registre_lexicon"] = "COMPLEMENT_176"
    out["statut_bassin"] = "COMPLEMENT_Z05"
    out["registre_origine_176"] = str(rule["registre_origine_176"])
    out["ancre_origine_176_id"] = int(rule["ancre_origine_176_id"])
    out["ancre_origine_176"] = str(rule["ancre_origine_176"])
    out["Z_origine"] = int(rule["Z_origine"])
    out["subsector_origine"] = str(rule["subsector_origine"])
    out["ancre_86_id"] = int(target_anchor["ancre_176_id"])
    out["ancre_86_label"] = str(target_anchor["terme_fr"])
    out["Z_86"] = int(target_anchor["Z"])
    out["X_86"] = int(target_anchor["X_crown"])
    out["Y_86"] = int(target_anchor["Y_crown"])
    out["modulateur_clinique"] = None
    out["override_subsector"] = bool(rule["override_subsector"])
    out["justification_repatriation"] = str(rule["justification_clinique"])
    out["pair_id_involutif_origine"] = src_row.get("pair_id_involutif")
    return out


def _make_repatriated_row(
    src_row: dict[str, Any],
    rule: dict[str, Any],
    target_anchor: dict[str, Any],
) -> dict[str, Any]:
    out = dict(src_row)
    for field in INHERITED_ANCHOR_FIELDS:
        out[field] = target_anchor[field]
    out["registre_lexicon"] = "RAPATRIE_Z67"
    out["statut_bassin"] = "RAPATRIE_Z67"
    out["registre_origine_176"] = str(rule["registre_origine_176"])
    out["ancre_origine_176_id"] = int(rule["ancre_origine_176_id"])
    out["ancre_origine_176"] = str(rule["ancre_origine_176"])
    out["Z_origine"] = int(rule["Z_origine"])
    out["subsector_origine"] = str(rule["subsector_origine"])
    out["ancre_86_id"] = int(target_anchor["ancre_176_id"])
    out["ancre_86_label"] = str(target_anchor["terme_fr"])
    out["Z_86"] = int(target_anchor["Z"])
    out["X_86"] = int(target_anchor["X_crown"])
    out["Y_86"] = int(target_anchor["Y_crown"])
    out["modulateur_clinique"] = str(rule["modulateur_clinique"])
    out["override_subsector"] = bool(rule["override_subsector"])
    out["justification_repatriation"] = str(rule["justification_clinique"])
    out["pair_id_involutif_origine"] = src_row.get("pair_id_involutif")
    return out


def _rebuild_correspondances_a2(
    corr_rows: list[dict[str, Any]],
    active_a2: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_anchor_z05: dict[int, list[str]] = {}
    by_anchor_z67: dict[int, list[str]] = {}
    for row in active_a2:
        aid = int(row["ancre_86_id"])
        sb = str(row["statut_bassin"])
        if sb == "COMPLEMENT_Z05":
            by_anchor_z05.setdefault(aid, []).append(str(row["terme_fr"]))
        elif sb == "RAPATRIE_Z67":
            by_anchor_z67.setdefault(aid, []).append(str(row["terme_fr"]))

    rebuilt: list[dict[str, Any]] = []
    for raw in corr_rows:
        if int(raw["Z"]) > 5:
            continue
        row = dict(raw)
        id_a = int(row["id_A"])
        id_b = int(row["id_B"])
        c05_a = sorted(by_anchor_z05.get(id_a, []))
        c67_a = sorted(by_anchor_z67.get(id_a, []))
        all_a = sorted(c05_a + c67_a)
        row["nb_complement_z05_A"] = len(c05_a)
        row["nb_rapatrie_z67_A"] = len(c67_a)
        row["nb_complement_A"] = len(all_a)
        row["nb_total_A"] = 1 + len(all_a)
        row["termes_complementaires_A"] = " | ".join(all_a) if all_a else None

        if id_a == id_b:
            row["nb_complement_z05_B"] = len(c05_a)
            row["nb_rapatrie_z67_B"] = len(c67_a)
            row["nb_complement_B"] = len(all_a)
            row["nb_total_B"] = 1 + len(all_a)
            row["termes_complementaires_B"] = "(auto-dual)"
        else:
            c05_b = sorted(by_anchor_z05.get(id_b, []))
            c67_b = sorted(by_anchor_z67.get(id_b, []))
            all_b = sorted(c05_b + c67_b)
            row["nb_complement_z05_B"] = len(c05_b)
            row["nb_rapatrie_z67_B"] = len(c67_b)
            row["nb_complement_B"] = len(all_b)
            row["nb_total_B"] = 1 + len(all_b)
            row["termes_complementaires_B"] = " | ".join(all_b) if all_b else None
        rebuilt.append(row)
    return rebuilt


def _audit_and_repair_pairs(
    active_a2: list[dict[str, Any]],
    paires_all: list[dict[str, Any]],
    noyau_z67: list[dict[str, Any]],
    quar_a1_rows: list[dict[str, Any]],
    quar_z67_rows: list[dict[str, Any]],
    arch_z67_rows: list[dict[str, Any]],
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Audit et réparation complète des 134 paires compléments et 46 paires L176 Z6-Z7."""
    active_by_norm = {str(r["terme_fr_norm"]).strip().lower(): r for r in active_a2}
    quar_a1_by_norm = {str(r["terme_fr_norm"]).strip().lower(): r for r in quar_a1_rows}
    quar_z67_by_norm = {str(r["terme_fr_norm"]).strip().lower(): r for r in quar_z67_rows}
    arch_z67_by_norm = {str(r["terme_fr_norm"]).strip().lower(): r for r in arch_z67_rows}

    def _pole_info(term_raw: str) -> tuple[str, dict[str, Any]]:
        t = str(term_raw).strip().lower()
        if t in active_by_norm:
            r = active_by_norm[t]
            sb = str(r["statut_bassin"])
            st = "RAPATRIE_Z67" if sb == "RAPATRIE_Z67" else "ACTIF_Z05"
            return st, r
        if t in quar_a1_by_norm:
            return "QUARANTAINE_A1", quar_a1_by_norm[t]
        if t in quar_z67_by_norm:
            return "QUARANTAINE_Z67", quar_z67_by_norm[t]
        if t in arch_z67_by_norm:
            return "ARCHIVE_HORS_CLINIQUE_Z67", arch_z67_by_norm[t]
        raise ValueError(f"Pôle de paire introuvable dans A2 : {term_raw!r}")

    ruptures_log: list[dict[str, Any]] = []

    def _break_survivor_link(
        source_table: str,
        pid: str,
        perimetre: str,
        survivor_row: dict[str, Any],
        survivor_status: str,
        lost_term: str,
        lost_status: str,
        motif: str,
    ) -> None:
        survivor_row["pair_id_involutif"] = None
        survivor_row["antagoniste_lexical_fr"] = None
        survivor_row["statut_antagonisme_lexical"] = f"{motif}_CASSEE"
        ruptures_log.append({
            "source_table": source_table,
            "pair_id_involutif": pid,
            "perimetre_origine": perimetre,
            "id_global_survivant": str(survivor_row["id_global"]),
            "terme_survivant": str(survivor_row["terme_fr"]),
            "statut_survivant": survivor_status,
            "ancre_86_survivant": str(survivor_row["ancre_86_label"]),
            "Z_86_survivant": int(survivor_row["Z_86"]),
            "terme_perdu": lost_term,
            "statut_terme_perdu": lost_status,
            "motif_rupture": motif,
            "action_appliquee": "pair_id_involutif_et_antagoniste_lexical_fr_supprimes_sur_survivant",
        })

    # 1. Les 134 paires AFFECTIF_COMPLEMENT_176
    paires_a2: list[dict[str, Any]] = []
    for raw in paires_all:
        if raw["registre_paire"] != "AFFECTIF_COMPLEMENT_176":
            continue
        za_orig = int(raw["Z_a"])
        zb_orig = int(raw["Z_b"])
        if za_orig <= 5 and zb_orig <= 5:
            perim = "Z05_INTERNE"
        elif za_orig > 5 and zb_orig > 5:
            perim = "Z67_INTERNE"
        else:
            perim = "CROSS_Z5_Z67"

        stat_a, row_a = _pole_info(str(raw["terme_a"]))
        stat_b, row_b = _pole_info(str(raw["terme_b"]))
        act_a = stat_a in {"ACTIF_Z05", "RAPATRIE_Z67"}
        act_b = stat_b in {"ACTIF_Z05", "RAPATRIE_Z67"}
        pid = str(raw["pair_id_involutif"])

        if act_a and act_b:
            stat_paire = "PAIRE_ACTIVE_BASE86"
            lien_actif = 1
        elif act_a != act_b:
            surv_row, surv_stat, lost_term, lost_stat = (
                (row_a, stat_a, str(raw["terme_b"]), stat_b)
                if act_a
                else (row_b, stat_b, str(raw["terme_a"]), stat_a)
            )
            if lost_stat == "QUARANTAINE_A1":
                stat_paire = "PAIRE_ORPHELINE_QUARANTAINE_A1"
            else:
                stat_paire = "PAIRE_ORPHELINE_ARCHIVEE"
            lien_actif = 0
            _break_survivor_link(
                "12_Paires_Involutives_169",
                pid,
                perim,
                surv_row,
                surv_stat,
                lost_term,
                lost_stat,
                stat_paire,
            )
        else:
            stat_paire = "PAIRE_ARCHIVEE_HORS_CLINIQUE"
            lien_actif = 0

        prow = dict(raw)
        prow["perimetre_origine"] = perim
        prow["ancre_a_label_origine"] = raw["ancre_a_label"]
        prow["Z_a_origine"] = za_orig
        prow["ancre_b_label_origine"] = raw["ancre_b_label"]
        prow["Z_b_origine"] = zb_orig
        prow["ancre_a_86_label"] = row_a["ancre_86_label"] if act_a else None
        prow["Z_a_86"] = int(row_a["Z_86"]) if act_a else None
        prow["ancre_b_86_label"] = row_b["ancre_86_label"] if act_b else None
        prow["Z_b_86"] = int(row_b["Z_86"]) if act_b else None
        prow["statut_pole_a"] = stat_a
        prow["statut_pole_b"] = stat_b
        prow["statut_paire_a2"] = stat_paire
        prow["lien_actif_base86"] = lien_actif
        paires_a2.append(prow)

    paires_a2.sort(key=lambda r: (str(r["perimetre_origine"]), str(r["pair_id_involutif"])))

    # 2. Les 46 paires d'ancres L176_* de Z6-Z7
    l176_groups: dict[str, list[dict[str, Any]]] = {}
    for r in noyau_z67:
        pid = str(r.get("pair_id_involutif") or "")
        if pid.startswith("L176_"):
            l176_groups.setdefault(pid, []).append(r)

    paires_l176_z67: list[dict[str, Any]] = []
    for pid in sorted(l176_groups.keys()):
        rows = sorted(l176_groups[pid], key=lambda r: str(r["id_global"]))
        if len(rows) == 1:
            ra = rb = rows[0]
            type_paire = "AUTO_DUAL_CENTRE"
        elif len(rows) == 2:
            ra, rb = rows[0], rows[1]
            type_paire = "PAIRE_1A1"
        else:
            raise ValueError(f"Cardinalité L176 inattendue pour {pid} : {len(rows)}")

        stat_a, row_a = _pole_info(str(ra["terme_fr"]))
        stat_b, row_b = _pole_info(str(rb["terme_fr"]))
        act_a = stat_a in {"ACTIF_Z05", "RAPATRIE_Z67"}
        act_b = stat_b in {"ACTIF_Z05", "RAPATRIE_Z67"}

        if act_a and act_b:
            stat_paire = "PAIRE_ACTIVE_BASE86"
            lien_actif = 1
        elif act_a != act_b:
            stat_paire = "PAIRE_ORPHELINE_ARCHIVEE"
            lien_actif = 0
            surv_row, surv_stat, lost_term, lost_stat = (
                (row_a, stat_a, str(rb["terme_fr"]), stat_b)
                if act_a
                else (row_b, stat_b, str(ra["terme_fr"]), stat_a)
            )
            _break_survivor_link(
                "L176_ANCRES_Z67",
                pid,
                "Z67_ANCRES_L176",
                surv_row,
                surv_stat,
                lost_term,
                lost_stat,
                stat_paire,
            )
        else:
            stat_paire = "PAIRE_ARCHIVEE_HORS_CLINIQUE"
            lien_actif = 0

        paires_l176_z67.append({
            "pair_id_involutif": pid,
            "type_paire": type_paire,
            "id_global_a": str(ra["id_global"]),
            "terme_a": str(ra["terme_fr"]),
            "Z_a_origine": int(ra["Z"]),
            "ancre_a_86_label": row_a["ancre_86_label"] if act_a else None,
            "Z_a_86": int(row_a["Z_86"]) if act_a else None,
            "statut_pole_a": stat_a,
            "id_global_b": str(rb["id_global"]),
            "terme_b": str(rb["terme_fr"]),
            "Z_b_origine": int(rb["Z"]),
            "ancre_b_86_label": row_b["ancre_86_label"] if act_b else None,
            "Z_b_86": int(row_b["Z_86"]) if act_b else None,
            "statut_pole_b": stat_b,
            "statut_paire_a2": stat_paire,
            "lien_actif_base86": lien_actif,
        })

    ruptures_log.sort(
        key=lambda r: (str(r["motif_rupture"]), str(r["pair_id_involutif"]), str(r["id_global_survivant"]))
    )
    return paires_a2, paires_l176_z67, ruptures_log


def _verify_active_involution_closed(active_a2: list[dict[str, Any]]) -> bool:
    """Vérifie que chaque pair_id_involutif actif est une involution fermée sans lien mort."""
    by_pid: dict[str, list[dict[str, Any]]] = {}
    for row in active_a2:
        pid = row.get("pair_id_involutif")
        if pid:
            by_pid.setdefault(str(pid), []).append(row)

    for pid, rows in by_pid.items():
        is_centre_auto = pid.startswith("CENTRE_") or (
            len(rows) == 1
            and int(rows[0]["ancre_86_id"]) in CENTRAL_ANCHOR_IDS
            and rows[0]["statut_bassin"] == "ANCRE_86"
        )
        if is_centre_auto:
            if len(rows) != 1:
                return False
            r = rows[0]
            if str(r.get("antagoniste_lexical_fr") or "").strip().lower() != str(r["terme_fr_norm"]).strip().lower():
                return False
        else:
            if len(rows) != 2:
                return False
            a, b = rows[0], rows[1]
            if str(a.get("antagoniste_lexical_fr") or "").strip().lower() != str(b["terme_fr_norm"]).strip().lower():
                return False
            if str(b.get("antagoniste_lexical_fr") or "").strip().lower() != str(a["terme_fr_norm"]).strip().lower():
                return False
    return True


def _build_markdown_report(bilan: dict[str, Any]) -> str:
    rec = bilan["reconciliation_z67"]
    anc = bilan["comparaison_ancres_vides"]
    pr = bilan["audit_paires_involutives"]
    mod = bilan["repartition_modulateurs_cliniques"]
    ovr = bilan["exceptions_override_subsector"]

    lines = [
        "# Rapport Micro-passe A2 — Rapatriement clinique Z6-Z7 & Réparation des paires",
        "",
        f"- **Statut global** : `{bilan['statut_global']}`",
        f"- **Règles A2** : `{bilan['regles_a2']}` (`validation_status = {bilan['validation_status']}`)",
        "",
        "## 1. Réconciliation globale du noyau (677 lignes)",
        "",
        "| Strate / Ensemble | Effectif | Détail |",
        "|---|---:|---|",
        f"| Ancres Base 86 (`Z ∈ {{0..5}}`) | {bilan['base86_finale']['dont_ancres_86']} | 6 centres + 80 périphériques |",
        f"| Compléments natifs `Z ∈ {{0..5}}` | {bilan['base86_finale']['dont_complements_z05']} | Après purge/quarantaine A1 (38) |",
        f"| Termes rapatriés `RAPATRIE_Z67` | {rec['rapatries_vers_base86']} | Projetés vers `Z_86 ∈ {{3..5}}` (dont {ovr['total']} overrides documentés) |",
        f"| **Grille active Base 86 A2** | **{bilan['base86_finale']['nb_actifs_a2']}** | **100 % en `Z_86 ∈ {{0..5}}`** |",
        f"| Quarantaine non affective totale | {bilan['reconciliation_noyau_677']['quarantaine_totale']} | 38 (A1) + {rec['quarantaine_non_affectif_z67']} (Z6-Z7) |",
        f"| Archive hors champ clinique Z6-Z7 | {rec['archive_hors_clinique_z67']} | Mystique / ontologique / contemplatif / hors clinique |",
        f"| **Total noyau réconcilié** | **{bilan['reconciliation_noyau_677']['total_reconcilie']}** | `582 + 44 + 51 = 677` (0 perte silencieuse) |",
        "",
        "## 2. Évolution du taux d'ancres vides (Base 86)",
        "",
        "| Jalon | Ancres vides | Taux | Commentaire |",
        "|---|---:|---:|---|",
        f"| Avant A1 (brut `Z <= 5`, 500 lignes) | {anc['avant_a1_brut_z05']['nb_ancres_vides']} / 86 | {anc['avant_a1_brut_z05']['taux_pct']} % | Baseline structurelle brute |",
        f"| Après A1 (grille clinique `Z <= 5`, 462 lignes) | {anc['apres_a1_clinique_z05']['nb_ancres_vides']} / 86 | {anc['apres_a1_clinique_z05']['taux_pct']} % | +3 ancres vidées par quarantaine A1 (`Assurance`, `Panique`, `Admiration`) |",
        f"| **Après A2 (rapatriement Z6-Z7 + réinjections Z0–Z2, 582 lignes)** | **{anc['apres_a2_clinique_base86']['nb_ancres_vides']} / {anc['apres_a2_clinique_base86']['total_ancres_peuplables']}** | **{anc['apres_a2_clinique_base86']['taux_pct']} %** | **−{anc['gain_vs_brut_nb_ancres']} ancres vs brut (−{anc['gain_vs_a1_nb_ancres']} vs A1) ; {anc['apres_a2_clinique_base86']['nb_ancres_canoniques_pures_z012']} ancres canoniques Z0–Z2 pures** |",
        "",
        f"- **{len(anc['ancres_nouvellement_peuplees_a2'])} ancres nouvellement peuplées par A2** : {', '.join(anc['ancres_nouvellement_peuplees_a2'])}",
        f"- **{len(anc['ancres_restant_vides_a2'])} ancres peuplables (Z3–Z5) demeurant sans complément après A2** : {', '.join(anc['ancres_restant_vides_a2'])}",
        f"- **{anc['apres_a2_clinique_base86']['nb_ancres_canoniques_pures_z012']} ancres canoniques pures en `Z0–Z2` (0 satellite)** : {', '.join(anc['apres_a2_clinique_base86']['ancres_canoniques_pures_z012'])}",
        "",
        "## 3. Répartition des modulateurs cliniques (`RAPATRIE_Z67`, n = 120)",
        "",
        "| Modulateur clinique | Effectif |",
        "|---|---:|",
    ]
    for k, v in mod.items():
        lines.append(f"| `{k}` | {v} |")

    lines.extend([
        "",
        "## 4. Audit et réparation des paires involutives",
        "",
        "| Périmètre | Total | `PAIRE_ACTIVE_BASE86` | `PAIRE_ORPHELINE_ARCHIVEE` | `PAIRE_ORPHELINE_QUARANTAINE_A1` | `PAIRE_ARCHIVEE_HORS_CLINIQUE` |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for perim, counts in pr["par_perimetre_complements"].items():
        lines.append(
            f"| `{perim}` | {sum(counts.values())} | "
            f"{counts.get('PAIRE_ACTIVE_BASE86', 0)} | "
            f"{counts.get('PAIRE_ORPHELINE_ARCHIVEE', 0)} | "
            f"{counts.get('PAIRE_ORPHELINE_QUARANTAINE_A1', 0)} | "
            f"{counts.get('PAIRE_ARCHIVEE_HORS_CLINIQUE', 0)} |"
        )
    l176c = pr["l176_ancres_z67_statuts"]
    lines.append(
        f"| `Z67_ANCRES_L176` | {sum(l176c.values())} | "
        f"{l176c.get('PAIRE_ACTIVE_BASE86', 0)} | "
        f"{l176c.get('PAIRE_ORPHELINE_ARCHIVEE', 0)} | 0 | "
        f"{l176c.get('PAIRE_ARCHIVEE_HORS_CLINIQUE', 0)} |"
    )
    lines.extend([
        "",
        f"- **Total liens orphelins cassés proprement et loggués** : `{pr['total_ruptures_logguees']}` (`paires_involutives_ruptures_log.csv`).",
        "- **Paires actives pointant vers un terme archivé ou inexistant** : `0`.",
        "",
        "## 5. Points d'arbitrage soumis à validation humaine avant Micro-passe A3",
        "",
        "- **Validation requise de `config/rules_repatriation_z67.json`** (`validation_status = PENDING_HUMAN_REVIEW_BEFORE_A3`).",
        f"- **2 extensions d'override à confirmer** (`origine_regle = exception_clinique_extension_a_valider_a2`) : "
        + ", ".join(ovr["extensions_a_valider"]) + ".",
        "- **20 termes complémentaires archivés hors clinique** (`origine_regle = archive_complementaire_hors_clinique_a2`) et **1 extension de quarantaine** (`CARTO_0485` `méforme` en symétrie de `forme`).",
        "",
    ])
    return "\n".join(lines)


def repatriate_z67_base86(
    input_xlsx: Path = DEFAULT_INPUT_XLSX,
    rules_a1_json: Path = DEFAULT_RULES_A1_JSON,
    rules_a2_json: Path = DEFAULT_RULES_A2_JSON,
    rules_z2_json: Path = DEFAULT_RULES_Z2_JSON,
    rules_z01_json: Path = DEFAULT_RULES_Z01_JSON,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    require_raw: bool = False,
) -> dict[str, Any] | None:
    """Exécute la Micro-passe A2 et retourne le bilan JSON, ou None si [SKIP]."""
    if not input_xlsx.is_file():
        msg = (
            f"[SKIP] Fichier source absent : {_rel_posix(input_xlsx)}. "
            "Voir DATA_PROVENANCE.md pour la reconstitution locale."
        )
        print(msg)
        if require_raw:
            raise FileNotFoundError(msg)
        return None

    rules_a1 = _load_noise_rules(rules_a1_json)
    rules_a2 = _load_a2_rules(rules_a2_json)
    rules_z2 = _load_z2_rules(rules_z2_json)
    rules_z01 = _load_z01_rules(rules_z01_json)
    headers, sheets = _read_excel_sheets(input_xlsx)

    noyau_cols = headers["02_Noyau_Grille_176_677"]
    corr_cols = headers["03_92_Correspondances_176"]
    paires_cols = headers["12_Paires_Involutives_169"]
    set4_cols = headers["13_Restant_Set4_1464"]

    noyau_all = sheets["02_Noyau_Grille_176_677"]
    corr_all = sheets["03_92_Correspondances_176"]
    paires_all = sheets["12_Paires_Involutives_169"]
    set4_all = sheets["13_Restant_Set4_1464"]

    noyau_z05 = [dict(r) for r in noyau_all if 0 <= int(r["Z"]) <= 5]
    noyau_z67 = [dict(r) for r in noyau_all if int(r["Z"]) > 5]
    if len(noyau_z67) != 177:
        raise ValueError(f"Effectif Z>=6 inattendu : {len(noyau_z67)} (attendu 177)")

    a1_state = _reconstruct_a1_state(
        noyau_z05,
        rules_a1,
        rules_a1_json,
        set4_all,
        set4_cols,
        paires_all,
        paires_cols,
    )
    ancres_86 = a1_state["ancres_86"]
    ancres_by_id = {int(a["ancre_176_id"]): a for a in ancres_86}

    repat_by_id, quar_z67_by_id, arch_z67_by_id = _validate_a2_rules(
        rules_a2, noyau_z67, ancres_86
    )
    reinject_z2_by_id = _validate_z2_rules(rules_z2, a1_state["active_comp_a1"], ancres_86)
    reinject_z01_by_id = _validate_z01_rules(rules_z01, a1_state["active_comp_a1"], ancres_86)

    # 1. Construction de la grille active A2 (582 lignes)
    active_a2: list[dict[str, Any]] = []
    reinject_z2_rows: list[dict[str, Any]] = []
    reinject_z01_rows: list[dict[str, Any]] = []
    for a in ancres_86:
        active_a2.append(_make_active_row_z05(a, is_anchor=True))
    for c in a1_state["active_comp_a1"]:
        gid = str(c["id_global"])
        if gid in reinject_z2_by_id:
            z2_rule = reinject_z2_by_id[gid]
            target_anc = ancres_by_id[int(z2_rule["ancre_86_id"])]
            z2_row = _make_reinjected_z2_row(c, z2_rule, target_anc)
            reinject_z2_rows.append(z2_row)
            active_a2.append(z2_row)
        elif gid in reinject_z01_by_id:
            z01_rule = reinject_z01_by_id[gid]
            target_anc = ancres_by_id[int(z01_rule["ancre_86_id"])]
            z01_row = _make_reinjected_z2_row(c, z01_rule, target_anc)
            reinject_z01_rows.append(z01_row)
            active_a2.append(z01_row)
        else:
            active_a2.append(_make_active_row_z05(c, is_anchor=False))

    quar_z67_rows: list[dict[str, Any]] = []
    arch_z67_rows: list[dict[str, Any]] = []
    repat_rows: list[dict[str, Any]] = []

    for src in noyau_z67:
        gid = str(src["id_global"])
        if gid in repat_by_id:
            rule = repat_by_id[gid]
            target_anc = ancres_by_id[int(rule["ancre_86_id"])]
            rrow = _make_repatriated_row(src, rule, target_anc)
            repat_rows.append(rrow)
            active_a2.append(rrow)
        elif gid in quar_z67_by_id:
            qrule = quar_z67_by_id[gid]
            qrow = dict(src)
            qrow["motif_quarantaine"] = str(qrule["motif_quarantaine"])
            qrow["categorie_quarantaine"] = str(qrule["motif_quarantaine"])
            qrow["sous_motif_quarantaine"] = str(qrule["sous_motif"])
            qrow["source_regle_quarantaine"] = _rel_posix(rules_a2_json)
            qrow["justification_clinique"] = str(qrule["justification_clinique"])
            quar_z67_rows.append(qrow)
        else:
            arule = arch_z67_by_id[gid]
            arow = dict(src)
            arow["categorie_archive"] = str(arule["categorie_archive"])
            arow["origine_regle"] = str(arule["origine_regle"])
            arow["justification_archive"] = str(arule["justification_clinique"])
            arch_z67_rows.append(arow)

    active_a2.sort(
        key=lambda r: (
            int(r["Z_86"]),
            int(r["ancre_86_id"]),
            0 if r["statut_bassin"] == "ANCRE_86" else (1 if r["statut_bassin"] == "COMPLEMENT_Z05" else 2),
            str(r["id_global"]),
        )
    )
    quar_z67_rows.sort(key=lambda r: (int(r["Z"]), str(r["id_global"])))
    arch_z67_rows.sort(key=lambda r: (int(r["Z"]), str(r["subsector_17_v3"]), str(r["id_global"])))

    quar_a2_all = list(a1_state["quarantine_a1"]) + quar_z67_rows
    quar_a2_all.sort(key=lambda r: (str(r["motif_quarantaine"]), int(r["Z"]), str(r["id_global"])))

    # 2. Audit et réparation des paires involutives
    paires_a2, paires_l176_z67, ruptures_log = _audit_and_repair_pairs(
        active_a2=active_a2,
        paires_all=paires_all,
        noyau_z67=noyau_z67,
        quar_a1_rows=a1_state["quarantine_a1"],
        quar_z67_rows=quar_z67_rows,
        arch_z67_rows=arch_z67_rows,
    )

    # 3. Correspondances 46 prototypes Base 86
    corresp_a2 = _rebuild_correspondances_a2(corr_all, active_a2)
    anchor_totals_a2: dict[int, int] = {}
    for c in corresp_a2:
        anchor_totals_a2[int(c["id_A"])] = int(c["nb_total_A"])
        anchor_totals_a2[int(c["id_B"])] = int(c["nb_total_B"])

    # 4. Comparaison des ancres vides
    a2_comp_counts = Counter(
        int(r["ancre_86_id"])
        for r in active_a2
        if r["statut_bassin"] in {"COMPLEMENT_Z05", "RAPATRIE_Z67"}
    )
    empty_raw = a1_state["empty_anchors_raw"]
    empty_a1 = a1_state["empty_anchors_a1"]
    pure_z012_canonical = sorted(
        [a for a in ancres_86 if int(a["Z"]) <= 2 and a2_comp_counts[int(a["ancre_176_id"])] == 0],
        key=lambda r: (int(r["Z"]), int(r["ancre_176_id"])),
    )
    pure_z2_prototypes = sorted(
        [a for a in ancres_86 if int(a["Z"]) == 2 and a2_comp_counts[int(a["ancre_176_id"])] == 0],
        key=lambda r: int(r["ancre_176_id"]),
    )
    empty_a2 = sorted(
        [a for a in ancres_86 if int(a["Z"]) >= 3 and a2_comp_counts[int(a["ancre_176_id"])] == 0],
        key=lambda r: (int(r["Z"]), int(r["ancre_176_id"])),
    )
    empty_a2_or_z012_ids = {int(a["ancre_176_id"]) for a in empty_a2} | {
        int(a["ancre_176_id"]) for a in pure_z012_canonical
    }
    newly_filled = sorted(
        [a for a in empty_a1 if int(a["ancre_176_id"]) not in empty_a2_or_z012_ids],
        key=lambda r: (int(r["Z"]), int(r["ancre_176_id"])),
    )

    # 5. Assertions Go / No-Go bloquantes
    active_ids = {str(r["id_global"]) for r in active_a2}
    quar_all_ids = {str(r["id_global"]) for r in quar_a2_all}
    arch_ids = {str(r["id_global"]) for r in arch_z67_rows}
    all_677_ids = {str(r["id_global"]) for r in noyau_all}

    active_pair_ids_comp_ok = all(
        str(p["terme_a"]).strip().lower() in {str(r["terme_fr_norm"]).strip().lower() for r in active_a2}
        and str(p["terme_b"]).strip().lower() in {str(r["terme_fr_norm"]).strip().lower() for r in active_a2}
        for p in paires_a2
        if p["statut_paire_a2"] == "PAIRE_ACTIVE_BASE86"
    )
    active_pair_ids_l176_ok = all(
        str(p["id_global_a"]) in active_ids and str(p["id_global_b"]) in active_ids
        for p in paires_l176_z67
        if p["statut_paire_a2"] == "PAIRE_ACTIVE_BASE86"
    )

    go_nogo = {
        "exactement_86_ancres_base86_valides": len(ancres_86) == 86,
        "toutes_lignes_actives_z86_0_5_et_ancre_valide": all(
            0 <= int(r["Z_86"]) <= 5
            and int(r["Z"]) == int(r["Z_86"])
            and int(r["ancre_86_id"]) in ancres_by_id
            and str(r["ancre_86_label"]) == str(ancres_by_id[int(r["ancre_86_id"])]["terme_fr"])
            and int(r["X_86"]) == int(ancres_by_id[int(r["ancre_86_id"])]["X_crown"])
            and int(r["Y_86"]) == int(ancres_by_id[int(r["ancre_86_id"])]["Y_crown"])
            for r in active_a2
        ),
        "toutes_lignes_rapatriees_z86_3_5_et_modulateur_valide": all(
            3 <= int(r["Z_86"]) <= 5
            and str(r["modulateur_clinique"]) in ALLOWED_MODULATEURS_CLINIQUES
            for r in repat_rows
        ),
        "couronne_prototypique_z2_ancres_seules": (
            sum(1 for r in active_a2 if int(r["Z_86"]) == 2) == 9
            and all(
                str(r["statut_bassin"]) == "ANCRE_86"
                for r in active_a2
                if int(r["Z_86"]) == 2
            )
        ),
        "socle_canonique_z012_ancres_seules": (
            sum(1 for r in active_a2 if int(r["Z_86"]) == 0) == 1
            and sum(1 for r in active_a2 if int(r["Z_86"]) == 1) == 1
            and sum(1 for r in active_a2 if int(r["Z_86"]) == 2) == 9
            and all(
                str(r["statut_bassin"]) == "ANCRE_86"
                for r in active_a2
                if int(r["Z_86"]) <= 2
            )
        ),
        "reinjections_z01_completes_et_tracees": (
            len(reinject_z01_rows) == 10
            and all(
                3 <= int(r["Z_86"]) <= 5
                and int(r["Z_origine"]) in {0, 1}
                and bool(str(r.get("justification_repatriation") or "").strip())
                for r in reinject_z01_rows
            )
        ),
        "zero_inhibition_motrice_y_positif": all(
            int(r["Y_86"]) <= 0
            for r in active_a2
            if r.get("modulateur_clinique") == "inhibition_motrice"
        ),
        "reinjections_z2_completes_et_tracees": (
            len(reinject_z2_rows) == 68
            and all(
                3 <= int(r["Z_86"]) <= 5
                and int(r["Z_origine"]) == 2
                and bool(str(r.get("justification_repatriation") or "").strip())
                for r in reinject_z2_rows
            )
        ),
        "conservation_subsector_sauf_override_documente": all(
            (str(r["subsector_origine"]) == str(r["subsector_17_v3"]) and not bool(r["override_subsector"]))
            or (
                str(r["subsector_origine"]) != str(r["subsector_17_v3"])
                and bool(r["override_subsector"])
                and bool(str(r.get("justification_repatriation") or "").strip())
            )
            for r in repat_rows
        ),
        "zero_4_restant_non_classe_dans_actifs_a2": all(
            str(r["ensemble_principal"]) != "4_RESTANT_NON_CLASSE" for r in active_a2
        ),
        "reconciliation_exacte_177_z67": (
            len(repat_rows) + len(quar_z67_rows) + len(arch_z67_rows) == 177
        ),
        "reconciliation_exacte_677_noyau": (
            len(active_a2) + len(quar_a2_all) + len(arch_z67_rows) == 677
            and len(active_ids & quar_all_ids) == 0
            and len(active_ids & arch_ids) == 0
            and len(quar_all_ids & arch_ids) == 0
            and (active_ids | quar_all_ids | arch_ids) == all_677_ids
        ),
        "zero_paire_active_pointant_vers_archive_ou_inexistant": (
            _verify_active_involution_closed(active_a2)
            and active_pair_ids_comp_ok
            and active_pair_ids_l176_ok
        ),
        "tous_liens_orphelins_casses_et_loggues": (
            len(ruptures_log)
            == sum(
                1
                for p in paires_a2
                if p["statut_paire_a2"] in {"PAIRE_ORPHELINE_ARCHIVEE", "PAIRE_ORPHELINE_QUARANTAINE_A1"}
            )
            + sum(
                1 for p in paires_l176_z67 if p["statut_paire_a2"] == "PAIRE_ORPHELINE_ARCHIVEE"
            )
        ),
        "correspondances_46_coherentes_avec_actifs_a2": (
            len(corresp_a2) == 46
            and len(anchor_totals_a2) == 86
            and sum(anchor_totals_a2.values()) == len(active_a2)
        ),
        "taux_ancres_vides_ameliore_apres_a2": (
            len(empty_a2) < len(empty_raw) and len(empty_a2) < len(empty_a1)
        ),
    }

    failed = [k for k, ok in go_nogo.items() if not ok]
    if failed:
        raise AssertionError(f"Critère(s) Go/No-Go A2 en échec : {failed}")

    # 6. Écriture atomique des livrables A2 (sans écraser les livrables A1)
    active_a2_cols = list(noyau_cols) + list(A2_EXTRA_COLS)
    archive_cols = list(noyau_cols) + list(ARCHIVE_EXTRA_COLS)
    quar_cols = list(noyau_cols) + list(QUARANTINE_EXTRA_COLS)
    corr_a2_cols = list(corr_cols) + list(CORR_A2_EXTRA_COLS)
    paires_a2_cols = list(paires_cols) + list(PAIRES_A2_EXTRA_COLS)

    out_active_csv = output_dir / "base86_grille_active_a2.csv"
    out_arch_csv = output_dir / "archive_hors_clinique_z67.csv"
    out_quar_z67_csv = output_dir / "quarantine_non_affectif_z67.csv"
    out_quar_all_csv = output_dir / "quarantine_non_affectif_a2_complet.csv"
    out_corr_csv = output_dir / "correspondances_46_prototypes_a2_base86.csv"
    out_paires_csv = output_dir / "paires_involutives_a2_base86.csv"
    out_paires_l176_csv = output_dir / "paires_ancres_l176_z67_audit.csv"
    out_ruptures_csv = output_dir / "paires_involutives_ruptures_log.csv"
    out_sqlite = output_dir / "base86_clinique_a2.sqlite"
    out_bilan_json = reports_dir / "bilan_micro_passe_a2.json"
    out_rapport_md = reports_dir / "rapport_micro_passe_a2.md"

    _write_csv_atomic(out_active_csv, active_a2_cols, active_a2)
    _write_csv_atomic(out_arch_csv, archive_cols, arch_z67_rows)
    _write_csv_atomic(out_quar_z67_csv, quar_cols, quar_z67_rows)
    _write_csv_atomic(out_quar_all_csv, quar_cols, quar_a2_all)
    _write_csv_atomic(out_corr_csv, corr_a2_cols, corresp_a2)
    _write_csv_atomic(out_paires_csv, paires_a2_cols, paires_a2)
    _write_csv_atomic(out_paires_l176_csv, PAIRES_L176_Z67_COLS, paires_l176_z67)
    _write_csv_atomic(out_ruptures_csv, RUPTURES_LOG_COLS, ruptures_log)

    _write_sqlite_atomic(
        out_sqlite,
        [
            ("base86_grille_active_a2", active_a2_cols, active_a2),
            ("lexicon_86_ancres", noyau_cols, ancres_86),
            ("archive_hors_clinique_z67", archive_cols, arch_z67_rows),
            ("quarantine_non_affectif_z67", quar_cols, quar_z67_rows),
            ("quarantine_non_affectif_a2_complet", quar_cols, quar_a2_all),
            ("modulateurs_dispositionnels", a1_state["modulateurs_cols"], a1_state["modulateurs_rows"]),
            (
                "modulateurs_dispositionnels_paires_35",
                a1_state["modulateurs_paires_cols"],
                a1_state["modulateurs_paires_rows"],
            ),
            ("correspondances_46_prototypes_a2_base86", corr_a2_cols, corresp_a2),
            ("paires_involutives_a2_base86", paires_a2_cols, paires_a2),
            ("paires_ancres_l176_z67_audit", PAIRES_L176_Z67_COLS, paires_l176_z67),
            ("paires_involutives_ruptures_log", RUPTURES_LOG_COLS, ruptures_log),
        ],
    )

    # 7. Bilan JSON + Rapport Markdown
    par_perim: dict[str, dict[str, int]] = {}
    for perim in ("Z05_INTERNE", "CROSS_Z5_Z67", "Z67_INTERNE"):
        c = Counter(
            str(p["statut_paire_a2"])
            for p in paires_a2
            if p["perimetre_origine"] == perim
        )
        par_perim[perim] = dict(sorted(c.items()))

    override_rows = [r for r in repat_rows if bool(r["override_subsector"])]
    ext_valider = [
        f"{r['id_global']}:{r['terme_fr']}->{r['ancre_86_label']}"
        for r in repat_rows
        if repat_by_id[str(r["id_global"])]["origine_regle"] == "exception_clinique_extension_a_valider_a2"
    ]

    bilan: dict[str, Any] = {
        "micro_passe": "A2",
        "statut_global": "GO_PASS",
        "validation_status": str(rules_a2.get("validation_status", "PENDING_HUMAN_REVIEW_BEFORE_A3")),
        "source_xlsx": _rel_posix(input_xlsx),
        "regles_a1": _rel_posix(rules_a1_json),
        "regles_a2": _rel_posix(rules_a2_json),
        "regles_z01": _rel_posix(rules_z01_json),
        "regles_z2": _rel_posix(rules_z2_json),
        "reinjections_z01": {
            "total": len(reinject_z01_rows),
            "conservation_subsector": sum(1 for r in reinject_z01_rows if not bool(r["override_subsector"])),
            "override_subsector": sum(1 for r in reinject_z01_rows if bool(r["override_subsector"])),
        },
        "reinjections_z2": {
            "total": len(reinject_z2_rows),
            "conservation_subsector": sum(1 for r in reinject_z2_rows if not bool(r["override_subsector"])),
            "override_subsector": sum(1 for r in reinject_z2_rows if bool(r["override_subsector"])),
        },
        "base86_finale": {
            "nb_actifs_a2": len(active_a2),
            "dont_ancres_86": len(ancres_86),
            "dont_complements_z05": len(a1_state["active_comp_a1"]),
            "dont_rapatries_z67": len(repat_rows),
            "repartition_z_86": dict(sorted((f"Z{z}", sum(1 for r in active_a2 if int(r["Z_86"]) == z)) for z in range(6))),
        },
        "reconciliation_z67": {
            "source_z67_total": len(noyau_z67),
            "rapatries_vers_base86": len(repat_rows),
            "quarantaine_non_affectif_z67": len(quar_z67_rows),
            "archive_hors_clinique_z67": len(arch_z67_rows),
            "total_reconcilie_z67": len(repat_rows) + len(quar_z67_rows) + len(arch_z67_rows),
        },
        "reconciliation_noyau_677": {
            "actifs_a2": len(active_a2),
            "quarantaine_totale": len(quar_a2_all),
            "archive_hors_clinique_z67": len(arch_z67_rows),
            "total_reconcilie": len(active_a2) + len(quar_a2_all) + len(arch_z67_rows),
        },
        "repartition_modulateurs_cliniques": dict(
            sorted(Counter(str(r["modulateur_clinique"]) for r in repat_rows).items())
        ),
        "exceptions_override_subsector": {
            "total": len(override_rows),
            "termes": [f"{r['id_global']}:{r['terme_fr']}" for r in override_rows],
            "extensions_a_valider": ext_valider,
        },
        "comparaison_ancres_vides": {
            "avant_a1_brut_z05": {
                "nb_ancres_vides": len(empty_raw),
                "total_ancres": 86,
                "taux_pct": round(100.0 * len(empty_raw) / 86.0, 1),
            },
            "apres_a1_clinique_z05": {
                "nb_ancres_vides": len(empty_a1),
                "total_ancres": 86,
                "taux_pct": round(100.0 * len(empty_a1) / 86.0, 1),
            },
            "apres_a2_clinique_base86": {
                "nb_ancres_vides": len(empty_a2),
                "total_ancres_peuplables": len(ancres_86) - len(pure_z012_canonical),
                "nb_ancres_canoniques_pures_z012": len(pure_z012_canonical),
                "ancres_canoniques_pures_z012": [a["terme_fr"] for a in pure_z012_canonical],
                "nb_ancres_prototypiques_pures_z2": len(pure_z2_prototypes),
                "ancres_prototypiques_pures_z2": [a["terme_fr"] for a in pure_z2_prototypes],
                "total_ancres": 86,
                "taux_pct": round(100.0 * len(empty_a2) / max(1, len(ancres_86) - len(pure_z012_canonical)), 1),
            },
            "gain_vs_brut_nb_ancres": len(empty_raw) - len(empty_a2),
            "gain_vs_a1_nb_ancres": len(empty_a1) - len(empty_a2),
            "ancres_nouvellement_peuplees_a2": [a["terme_fr"] for a in newly_filled],
            "ancres_restant_vides_a2": [a["terme_fr"] for a in empty_a2],
        },
        "audit_paires_involutives": {
            "total_paires_complements": len(paires_a2),
            "par_perimetre_complements": par_perim,
            "totaux_complements": dict(sorted(Counter(str(p["statut_paire_a2"]) for p in paires_a2).items())),
            "total_paires_l176_z67": len(paires_l176_z67),
            "l176_ancres_z67_statuts": dict(sorted(Counter(str(p["statut_paire_a2"]) for p in paires_l176_z67).items())),
            "total_ruptures_logguees": len(ruptures_log),
            "ruptures_par_source": dict(sorted(Counter(str(r["source_table"]) for r in ruptures_log).items())),
            "paires_actives_pointant_archive_ou_inexistant": 0,
        },
        "go_nogo": go_nogo,
        "livrables": {
            "base86_grille_active_a2_csv": _rel_posix(out_active_csv),
            "archive_hors_clinique_z67_csv": _rel_posix(out_arch_csv),
            "quarantine_non_affectif_z67_csv": _rel_posix(out_quar_z67_csv),
            "quarantine_non_affectif_a2_complet_csv": _rel_posix(out_quar_all_csv),
            "correspondances_46_prototypes_a2_base86_csv": _rel_posix(out_corr_csv),
            "paires_involutives_a2_base86_csv": _rel_posix(out_paires_csv),
            "paires_ancres_l176_z67_audit_csv": _rel_posix(out_paires_l176_csv),
            "paires_involutives_ruptures_log_csv": _rel_posix(out_ruptures_csv),
            "base86_clinique_a2_sqlite": _rel_posix(out_sqlite),
            "bilan_micro_passe_a2_json": _rel_posix(out_bilan_json),
            "rapport_micro_passe_a2_md": _rel_posix(out_rapport_md),
        },
    }

    _write_text_atomic(
        out_bilan_json,
        json.dumps(bilan, indent=2, ensure_ascii=False) + "\n",
    )
    _write_text_atomic(out_rapport_md, _build_markdown_report(bilan))
    return bilan


def _print_bilan(bilan: dict[str, Any]) -> None:
    bf = bilan["base86_finale"]
    rec = bilan["reconciliation_z67"]
    anc = bilan["comparaison_ancres_vides"]
    pr = bilan["audit_paires_involutives"]
    print("=" * 76)
    print("CARTOGRAFFECT — MICRO-PASSE A2 : RAPATRIEMENT Z6-Z7 & RÉPARATION PAIRES")
    print("=" * 76)
    print(f"Règles A2          : {bilan['regles_a2']} ({bilan['validation_status']})")
    print(
        f"Réconciliation Z67 : {rec['rapatries_vers_base86']} rapatriés + "
        f"{rec['quarantaine_non_affectif_z67']} quarantaine + "
        f"{rec['archive_hors_clinique_z67']} archivés = {rec['total_reconcilie_z67']} / 177"
    )
    print(
        f"Base 86 finale A2  : {bf['nb_actifs_a2']} actifs "
        f"({bf['dont_ancres_86']} ancres + {bf['dont_complements_z05']} Z05 + {bf['dont_rapatries_z67']} Z67)"
    )
    print(
        f"Ancres vides       : {anc['avant_a1_brut_z05']['nb_ancres_vides']}/86 ({anc['avant_a1_brut_z05']['taux_pct']}%) brut -> "
        f"{anc['apres_a1_clinique_z05']['nb_ancres_vides']}/86 ({anc['apres_a1_clinique_z05']['taux_pct']}%) A1 -> "
        f"{anc['apres_a2_clinique_base86']['nb_ancres_vides']}/{anc['apres_a2_clinique_base86']['total_ancres_peuplables']} "
        f"({anc['apres_a2_clinique_base86']['taux_pct']}%) A2 (+ {anc['apres_a2_clinique_base86']['nb_ancres_canoniques_pures_z012']} ancres canoniques Z0-Z2 pures)"
    )
    print(f"Paires compléments : {pr['totaux_complements']} | ruptures logguées={pr['total_ruptures_logguees']}")
    print(f"Paires L176 Z6-Z7  : {pr['l176_ancres_z67_statuts']}")
    print("Critères Go / No-Go :")
    for k, ok in bilan["go_nogo"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {k}")
    print("=" * 76)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Micro-passe A2 : Rapatriement clinique Z6-Z7 & réparation des paires."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_XLSX)
    parser.add_argument("--rules-a1", type=Path, default=DEFAULT_RULES_A1_JSON)
    parser.add_argument("--rules-a2", type=Path, default=DEFAULT_RULES_A2_JSON)
    parser.add_argument("--rules-z01", type=Path, default=DEFAULT_RULES_Z01_JSON)
    parser.add_argument("--rules-z2", type=Path, default=DEFAULT_RULES_Z2_JSON)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    parser.add_argument("--require-raw", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    try:
        bilan = repatriate_z67_base86(
            input_xlsx=args.input,
            rules_a1_json=args.rules_a1,
            rules_a2_json=args.rules_a2,
            rules_z2_json=args.rules_z2,
            rules_z01_json=args.rules_z01,
            output_dir=args.output_dir,
            reports_dir=args.reports_dir,
            require_raw=args.require_raw,
        )
    except FileNotFoundError as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[NO-GO] {exc}", file=sys.stderr)
        return 2

    if bilan is None:
        return 0
    _print_bilan(bilan)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
