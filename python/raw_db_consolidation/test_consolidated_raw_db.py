#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Suite de tests bloquante pour la consolidation française des bases brutes CARTOGRAFFECT."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import sqlite3
import sys

import openpyxl
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.raw_db_consolidation.build_consolidated_raw_db import (  # noqa: E402
    RAW_FILENAMES,
    run_consolidation,
)
from python.raw_db_consolidation.classification_rules import (  # noqa: E402
    ENSEMBLE_1_MOTEUR,
    ENSEMBLE_2_NEUTRALITE,
    ENSEMBLE_3_ESH,
    ENSEMBLE_4_RESTANT,
    PREDICTIVE_ENGINE_POLES,
    VALID_ENSEMBLES,
    VALID_ESH_SUBCATEGORIES,
)
from python.raw_db_consolidation.french_noun_filter import FR_HYPHENATED_COMMON_NOUNS  # noqa: E402

RAW_DIR = REPO_ROOT / "data" / "raw"
SQLITE_PATH = RAW_DIR / "cartograffect_raw_consolidee.sqlite"
XLSX_PATH = RAW_DIR / "cartograffect_base_consolidee.xlsx"
CSV_MASTER = RAW_DIR / "cartograffect_consolidee_master.csv"
CSV_FR_UNIFIED = RAW_DIR / "cartograffect_consolidee_fr_unifiee.csv"
CSV_FILES = {
    ENSEMBLE_1_MOTEUR: RAW_DIR / "1_affects_moteur_predictif.csv",
    ENSEMBLE_2_NEUTRALITE: RAW_DIR / "2_neutralite_tout_Z.csv",
    ENSEMBLE_3_ESH: RAW_DIR / "3_emotions_sentiments_humeurs.csv",
    ENSEMBLE_4_RESTANT: RAW_DIR / "4_restant_non_classe.csv",
}


def _has_raw_files() -> bool:
    return all((RAW_DIR / f).is_file() for f in RAW_FILENAMES)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_skip_when_raw_missing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Comportement [SKIP] propre (code 0) si les fichiers raw sont absents."""
    empty_raw = tmp_path / "empty_raw"
    empty_raw.mkdir()
    rc = run_consolidation(raw_dir=empty_raw, output_dir=tmp_path / "out", require_raw=False)
    captured = capsys.readouterr()
    assert rc == 0
    assert "[SKIP]" in captured.out
    assert "DATA_PROVENANCE.md" in captured.out

    rc_req = run_consolidation(raw_dir=empty_raw, output_dir=tmp_path / "out", require_raw=True)
    assert rc_req == 1


@pytest.mark.skipif(not _has_raw_files(), reason="Fichiers sources raw absents localement (FAIR4RS)")
def test_exclusivity_exhaustivity_uniqueness_and_zero_loss() -> None:
    """Vérifie la partition en 4 ensembles, l'unicité FR et l'absence de perte."""
    assert SQLITE_PATH.is_file()
    conn = sqlite3.connect(str(SQLITE_PATH))
    try:
        cur = conn.cursor()
        assert cur.execute("SELECT COUNT(*) FROM source_dima_normalise").fetchone()[0] == 3342
        assert cur.execute("SELECT COUNT(*) FROM source_fancat_normalise").fetchone()[0] == 1031
        assert cur.execute("SELECT COUNT(*) FROM source_nrc_vad").fetchone()[0] == 54801

        # Table bilingue brute sans perte
        bil_total = cur.execute("SELECT COUNT(*) FROM termes_bilingues_detailles").fetchone()[0]
        bil_fr = cur.execute("SELECT COUNT(*) FROM termes_bilingues_detailles WHERE langue='fr'").fetchone()[0]
        bil_en = cur.execute("SELECT COUNT(*) FROM termes_bilingues_detailles WHERE langue='en'").fetchone()[0]
        assert bil_fr == 3974
        assert bil_en == 54801
        assert bil_total == 58775

        # Table maître dédupliquée
        total = cur.execute("SELECT COUNT(*) FROM termes_consolides").fetchone()[0]
        fr_unique = cur.execute("SELECT COUNT(*) FROM v_lexique_100pct_francais").fetchone()[0]
        distinct_fr = cur.execute(
            "SELECT COUNT(DISTINCT terme_fr_norm) FROM termes_consolides WHERE terme_fr_norm != ''"
        ).fetchone()[0]
        assert distinct_fr == fr_unique

        # Zéro perte des 54 801 termes EN entre noms conservés et non-noms archivés
        sum_en_kept = cur.execute(
            "SELECT COALESCE(SUM(nb_termes_en_fusionnes), 0) FROM termes_consolides"
        ).fetchone()[0]
        sum_en_excl = cur.execute(
            "SELECT COALESCE(SUM(nb_termes_en_fusionnes), 0) FROM termes_exclus_non_noms"
        ).fetchone()[0]
        assert sum_en_kept + sum_en_excl == 54801
        assert cur.execute("SELECT COUNT(*) FROM termes_exclus_non_noms").fetchone()[0] > 0
        assert cur.execute("SELECT COUNT(*) FROM v_exclus_non_noms_fr").fetchone()[0] > 0

        # Aucun terme non traduit dans Ensembles 1, 2, 3 ni dans 4a audité
        untranslated_required = cur.execute(
            "SELECT COUNT(*) FROM termes_consolides "
            "WHERE (ensemble_principal != ? OR sous_categorie != 'nrc_lexique_general_non_affectif') "
            "AND (terme_fr_norm = '' OR terme_fr = '' OR terme_fr = '-' OR statut_traduction = 'en_non_traduit_lexique_general')",
            (ENSEMBLE_4_RESTANT,),
        ).fetchone()[0]
        assert untranslated_required == 0

        bad_ensembles = cur.execute(
            "SELECT COUNT(*) FROM termes_consolides WHERE ensemble_principal NOT IN (?, ?, ?, ?)",
            VALID_ENSEMBLES,
        ).fetchone()[0]
        assert bad_ensembles == 0

        sum_views = (
            cur.execute("SELECT COUNT(*) FROM v_1_affects_moteur_predictif").fetchone()[0]
            + cur.execute("SELECT COUNT(*) FROM v_2_neutralite").fetchone()[0]
            + cur.execute("SELECT COUNT(*) FROM v_3_emotions_sentiments_humeurs").fetchone()[0]
            + cur.execute("SELECT COUNT(*) FROM v_4_restant_non_classe").fetchone()[0]
        )
        assert sum_views == total

        sum_esh = (
            cur.execute("SELECT COUNT(*) FROM v_3a_emotions").fetchone()[0]
            + cur.execute("SELECT COUNT(*) FROM v_3b_sentiments").fetchone()[0]
            + cur.execute("SELECT COUNT(*) FROM v_3c_humeurs").fetchone()[0]
        )
        assert sum_esh == cur.execute("SELECT COUNT(*) FROM v_3_emotions_sentiments_humeurs").fetchone()[0]

        overlap_fr = cur.execute(
            "SELECT COUNT(*) FROM termes_consolides WHERE sources LIKE '%DIMA%FANCat%'"
        ).fetchone()[0]
        assert overlap_fr >= 40
    finally:
        conn.close()


@pytest.mark.skipif(not _has_raw_files(), reason="Fichiers sources raw absents localement (FAIR4RS)")
def test_strict_common_noun_purity() -> None:
    """Vérifie que seules des entrées de catégorie NOM commun sont conservées."""
    conn = sqlite3.connect(str(SQLITE_PATH))
    try:
        cur = conn.cursor()

        assert cur.execute(
            "SELECT COUNT(*) FROM termes_consolides WHERE categorie_grammaticale != 'NOM'"
        ).fetchone()[0] == 0

        # 0 espace et 0 apostrophe dans termes_consolides (FR comme EN général)
        bad_fr_tokens = cur.execute(
            "SELECT COUNT(*) FROM termes_consolides "
            "WHERE terme_fr_norm != '' AND (terme_fr_norm LIKE '% %' OR terme_fr_norm LIKE '%''%' OR terme_fr_norm LIKE '%’%')"
        ).fetchone()[0]
        assert bad_fr_tokens == 0

        bad_en_tokens = cur.execute(
            "SELECT COUNT(*) FROM termes_consolides "
            "WHERE statut_traduction = 'en_non_traduit_lexique_general' "
            "AND (termes_en_sources LIKE '% %' OR termes_en_sources LIKE '%''%' OR termes_en_sources LIKE '%’%')"
        ).fetchone()[0]
        assert bad_en_tokens == 0

        hyphen_fr = {
            r[0]
            for r in cur.execute(
                "SELECT terme_fr_norm FROM termes_consolides WHERE terme_fr_norm LIKE '%-%'"
            ).fetchall()
        }
        assert hyphen_fr <= FR_HYPHENATED_COMMON_NOUNS

        # Présence obligatoire des noms communs attendus par ensemble
        expected_present = {
            "agitation": ENSEMBLE_3_ESH,
            "calme": ENSEMBLE_1_MOTEUR,
            "colère": ENSEMBLE_1_MOTEUR,
            "courage": ENSEMBLE_1_MOTEUR,
            "dégoût": ENSEMBLE_1_MOTEUR,
            "désir": ENSEMBLE_1_MOTEUR,
            "joie": ENSEMBLE_1_MOTEUR,
            "peur": ENSEMBLE_1_MOTEUR,
            "tristesse": ENSEMBLE_1_MOTEUR,
            "apaisement": ENSEMBLE_1_MOTEUR,
            "bravoure": ENSEMBLE_1_MOTEUR,
            "intrépidité": ENSEMBLE_1_MOTEUR,
            "crève-cœur": ENSEMBLE_1_MOTEUR,
            "haut-le-cœur": ENSEMBLE_1_MOTEUR,
            "homéostasie": ENSEMBLE_4_RESTANT,
            "émotion": ENSEMBLE_4_RESTANT,
            "aplomb": ENSEMBLE_3_ESH,
            "détachement": ENSEMBLE_3_ESH,
            "veille": ENSEMBLE_2_NEUTRALITE,
            "surprise": ENSEMBLE_2_NEUTRALITE,
            "anticipation": ENSEMBLE_2_NEUTRALITE,
            "attente": ENSEMBLE_2_NEUTRALITE,
            "émoi": ENSEMBLE_2_NEUTRALITE,
            "réserve": ENSEMBLE_2_NEUTRALITE,
            "retenue": ENSEMBLE_2_NEUTRALITE,
            "sang-froid": ENSEMBLE_2_NEUTRALITE,
            "objectivité": ENSEMBLE_2_NEUTRALITE,
            "saisissement": ENSEMBLE_2_NEUTRALITE,
            "suspension": ENSEMBLE_2_NEUTRALITE,
            "neutralité": ENSEMBLE_2_NEUTRALITE,
            "indifférence": ENSEMBLE_2_NEUTRALITE,
            "impassibilité": ENSEMBLE_2_NEUTRALITE,
            "équanimité": ENSEMBLE_2_NEUTRALITE,
            "flegme": ENSEMBLE_2_NEUTRALITE,
            "ataraxie": ENSEMBLE_2_NEUTRALITE,
            "apathie": ENSEMBLE_3_ESH,
            "mélancolie": ENSEMBLE_3_ESH,
            "cafard": ENSEMBLE_3_ESH,
            "spleen": ENSEMBLE_3_ESH,
            "chagrin": ENSEMBLE_3_ESH,
            "exaspération": ENSEMBLE_3_ESH,
            "panique": ENSEMBLE_3_ESH,
            "agacement": ENSEMBLE_3_ESH,
            "amour": ENSEMBLE_3_ESH,
            "haine": ENSEMBLE_3_ESH,
            "admiration": ENSEMBLE_3_ESH,
            "affection": ENSEMBLE_3_ESH,
            "gratitude": ENSEMBLE_3_ESH,
            "nostalgie": ENSEMBLE_3_ESH,
            "remords": ENSEMBLE_3_ESH,
            "abeille": ENSEMBLE_4_RESTANT,
            "abricot": ENSEMBLE_4_RESTANT,
            "bocal": ENSEMBLE_4_RESTANT,
            "poteau": ENSEMBLE_4_RESTANT,
            "tabouret": ENSEMBLE_4_RESTANT,
            "zoo": ENSEMBLE_4_RESTANT,
            "admirateur": ENSEMBLE_4_RESTANT,
            "amant": ENSEMBLE_4_RESTANT,
        }
        for term, exp_ens in expected_present.items():
            row = cur.execute(
                "SELECT ensemble_principal FROM termes_consolides WHERE terme_fr_norm = ?",
                (term,),
            ).fetchone()
            assert row is not None, f"Nom commun attendu absent de termes_consolides : {term!r}"
            assert row[0] == exp_ens, f"Ensemble inattendu pour {term!r} : {row[0]} != {exp_ens}"

        # Absence obligatoire des expressions, verbes, adjectifs/participes et adverbes
        expected_excluded = (
            "agité", "calmer", "apaiser", "tranquilliser", "se détendre",
            "s'affliger", "s'aimer", "avec colère", "bon moral", "mauvais moral",
            "prendre du recul", "en suspens", "rêve américain", "triste", "joyeux",
            "peureux", "anxieux", "amoureux", "jaloux", "dépressif", "surpris",
            "étonné", "réservé", "détaché", "impassible", "indifférent", "neutre",
            "tiède", "zen", "calmement", "tristement", "beurk", "malgré",
            "abhorrer", "gueuler", "écœurant", "déconcerté", "stoïque",
        )
        for term in expected_excluded:
            assert cur.execute(
                "SELECT COUNT(*) FROM termes_consolides WHERE terme_fr_norm = ?",
                (term,),
            ).fetchone()[0] == 0, f"Non-nom présent dans termes_consolides : {term!r}"
            assert cur.execute(
                "SELECT COUNT(*) FROM termes_exclus_non_noms WHERE terme_fr_norm = ?",
                (term,),
            ).fetchone()[0] >= 1, f"Non-nom absent de l'archive termes_exclus_non_noms : {term!r}"

        assert cur.execute(
            "SELECT COUNT(*) FROM termes_consolides WHERE terme_fr_norm = 'récœurant'"
        ).fetchone()[0] == 0
    finally:
        conn.close()


@pytest.mark.skipif(not _has_raw_files(), reason="Fichiers sources raw absents localement (FAIR4RS)")
def test_cartograffect_v3_french_invariants_and_merges() -> None:
    """Vérifie les invariants CARTOGRAFFECT v3.0.0 et les fusions FR+EN (noms communs)."""
    conn = sqlite3.connect(str(SQLITE_PATH))
    try:
        cur = conn.cursor()

        def lookup_fr(term_fr: str) -> tuple[str, str, str, str, int]:
            rows = cur.execute(
                "SELECT ensemble_principal, sous_categorie, pole_moteur_ou_centre, "
                "termes_en_sources, nb_termes_en_fusionnes "
                "FROM termes_consolides WHERE terme_fr_norm=?",
                (term_fr,),
            ).fetchall()
            assert len(rows) == 1, f"Attendu 1 entrée unique pour {term_fr!r}, trouvé {len(rows)}"
            return rows[0]

        # 1. Les 8 pôles moteur Z=2 tous peuplés d'au moins 3 noms communs FR
        for pole in PREDICTIVE_ENGINE_POLES:
            c_fr = cur.execute(
                "SELECT COUNT(*) FROM v_1_affects_moteur_predictif WHERE sous_categorie=?",
                (pole,),
            ).fetchone()[0]
            assert c_fr >= 3, f"Pôle FR sous-peuplé : {pole} ({c_fr})"

        ens_ca, sub_ca, _, _, _ = lookup_fr("calme")
        assert (ens_ca, sub_ca) == (ENSEMBLE_1_MOTEUR, "Calme")

        ens_c, sub_c, _, en_c, n_c = lookup_fr("colère")
        assert (ens_c, sub_c) == (ENSEMBLE_1_MOTEUR, "Colère")
        assert "anger" in en_c and n_c >= 2

        ens_j, sub_j, _, en_j, n_j = lookup_fr("joie")
        assert (ens_j, sub_j) == (ENSEMBLE_1_MOTEUR, "Joie")
        assert "joy" in en_j and n_j >= 2

        # 2. Neutralité (couches Z0..Z7 + neutralité pure, sans homéostasie/émotion/CONTROLATERAL_INVERSE_Ti)
        for t in (
            "veille", "surprise", "anticipation", "émoi",
            "réserve", "saisissement", "suspension", "neutralité",
            "indifférence", "impassibilité", "équanimité",
        ):
            ens, _, _, _, _ = lookup_fr(t)
            assert ens == ENSEMBLE_2_NEUTRALITE, f"Attendu Neutralité pour {t!r}, obtenu {ens}"

        assert cur.execute(
            "SELECT COUNT(*) FROM v_2_neutralite WHERE type_antagonisme = 'CONTROLATERAL_INVERSE_Ti'"
        ).fetchone()[0] == 0

        # 3. Émotions / Sentiments / Humeurs (inclut aplomb et détachement)
        bad_esh = cur.execute(
            "SELECT COUNT(*) FROM v_3_emotions_sentiments_humeurs WHERE sous_categorie NOT IN (?, ?, ?)",
            VALID_ESH_SUBCATEGORIES,
        ).fetchone()[0]
        assert bad_esh == 0

        for t in ("apathie", "détachement", "mélancolie", "cafard", "spleen"):
            ens, sub, _, _, _ = lookup_fr(t)
            assert (ens, sub) == (ENSEMBLE_3_ESH, "HUMEUR")

        for t in ("agitation", "aplomb", "chagrin", "exaspération", "panique", "agacement"):
            ens, sub, _, _, _ = lookup_fr(t)
            assert (ens, sub) == (ENSEMBLE_3_ESH, "EMOTION")

        for t in ("amour", "haine", "admiration", "affection", "gratitude", "nostalgie", "remord", "remords"):
            ens, sub, _, _, _ = lookup_fr(t)
            assert (ens, sub) == (ENSEMBLE_3_ESH, "SENTIMENT")

        # 4. Restant non classé (noms concrets, classifieurs, rôles humains, physiologiques)
        for t in (
            "abeille", "abricot", "bocal", "début", "poteau", "tabouret", "zoo",
            "admirateur", "amant", "caractère", "comportement", "affect", "sentiment",
            "émotion", "homéostasie",
        ):
            ens, _, _, _, _ = lookup_fr(t)
            assert ens == ENSEMBLE_4_RESTANT, f"Attendu Restant pour {t!r}, obtenu {ens}"
    finally:
        conn.close()


@pytest.mark.skipif(not _has_raw_files(), reason="Fichiers sources raw absents localement (FAIR4RS)")
def test_csv_excel_parity_and_sha256_idempotence(tmp_path: Path) -> None:
    """Vérifie la parité CSV/SQLite/Excel, 0 terme non traduit et l'idempotence SHA-256."""
    conn = sqlite3.connect(str(SQLITE_PATH))
    try:
        cur = conn.cursor()
        sql_counts = dict(
            cur.execute("SELECT ensemble_principal, COUNT(*) FROM termes_consolides GROUP BY 1").fetchall()
        )
        fr_unique_total = cur.execute("SELECT COUNT(*) FROM v_lexique_100pct_francais").fetchone()[0]
        restant_fr_count = cur.execute("SELECT COUNT(*) FROM v_4a_restant_fr_et_audite").fetchone()[0]
    finally:
        conn.close()

    with CSV_MASTER.open("r", encoding="utf-8-sig") as fh:
        master_rows = list(csv.DictReader(fh, delimiter=";"))
    assert len(master_rows) == sum(sql_counts.values())

    with CSV_FR_UNIFIED.open("r", encoding="utf-8-sig") as fh:
        fr_rows = list(csv.DictReader(fh, delimiter=";"))
    assert len(fr_rows) == fr_unique_total
    assert all(r["terme_fr_norm"] and r["statut_traduction"] != "en_non_traduit_lexique_general" for r in fr_rows)

    for ens, csv_path in CSV_FILES.items():
        with csv_path.open("r", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh, delimiter=";"))
        assert len(rows) == sql_counts[ens]
        assert all(r["ensemble_principal"] == ens for r in rows)
        if ens != ENSEMBLE_4_RESTANT:
            assert all(r["terme_fr_norm"] and r["statut_traduction"] != "en_non_traduit_lexique_general" for r in rows)

    wb = openpyxl.load_workbook(XLSX_PATH, read_only=True, data_only=True)
    assert set(wb.sheetnames) == {
        "0_Synthese",
        "1_Affects_Moteur_Predictif",
        "2_Neutralite_Tout_Z",
        "3a_Emotions",
        "3b_Sentiments",
        "3c_Humeurs",
        "4_Restant_FR_et_Traduits",
    }
    assert sum(1 for _ in wb["1_Affects_Moteur_Predictif"].iter_rows(values_only=True)) - 1 == sql_counts[ENSEMBLE_1_MOTEUR]
    assert sum(1 for _ in wb["2_Neutralite_Tout_Z"].iter_rows(values_only=True)) - 1 == sql_counts[ENSEMBLE_2_NEUTRALITE]
    esh_excel = (
        (sum(1 for _ in wb["3a_Emotions"].iter_rows(values_only=True)) - 1)
        + (sum(1 for _ in wb["3b_Sentiments"].iter_rows(values_only=True)) - 1)
        + (sum(1 for _ in wb["3c_Humeurs"].iter_rows(values_only=True)) - 1)
    )
    assert esh_excel == sql_counts[ENSEMBLE_3_ESH]
    # 1 ligne note + 1 ligne en-tête -> -2
    assert sum(1 for _ in wb["4_Restant_FR_et_Traduits"].iter_rows(values_only=True)) - 2 == restant_fr_count
    wb.close()

    # Idempotence SHA-256 des 6 CSV sur une exécution dédiée
    out2 = tmp_path / "idempotent_out"
    rc = run_consolidation(raw_dir=RAW_DIR, output_dir=out2, require_raw=True)
    assert rc == 0
    for path in [CSV_MASTER, CSV_FR_UNIFIED, *CSV_FILES.values()]:
        assert _sha256(path) == _sha256(out2 / path.name), f"Non-idempotence sur {path.name}"
