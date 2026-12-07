# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Règles d'établissement des antagonismes (modèle géométrique Lexicon 176
certifié Lean 4 / Option 1A + involutivité lexicale 1-à-1) et d'ancrage des
termes complémentaires absents de `Cartograffect/Lexicon176.lean`.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from python.raw_db_consolidation.classification_rules import (
    ENSEMBLE_1_MOTEUR,
    ENSEMBLE_2_NEUTRALITE,
    ENSEMBLE_4_RESTANT,
    normalize_dima_class,
    normalize_text,
)

# =============================================================================
# 1. MOTEUR GÉOMÉTRIQUE EXACT DU LEXICON 176 (LEAN 4 / OPTION 1A)
# =============================================================================


def compute_lexicon176_antagonist_point(
    x: int,
    y: int,
    z: int,
) -> tuple[tuple[int, int, int], str]:
    """
    Opérateur d'antagonisme exact de `Cartograffect/AffectiveMatrix.lean` :
      - `(0, 0, Z)` -> `(0, 0, Z)` (`AUTO_DUAL_CENTRE`)
      - Axes `X = 0` ou `Y = 0` -> `(-X, -Y, Z)` (`AXIAL_INVERSION_CENTRALE`)
      - Diagonales `|X| = |Y| > 0` -> `(-X, -Y, Z)` (`DIAGONAL_INVERSION_CENTRALE`)
      - Latérales `X * Y < 0` -> `(Y, X, Z)` (`CONTROLATERAL_DIRECT_Td`)
      - Latérales `X * Y > 0` -> `(-Y, -X, Z)` (`CONTROLATERAL_INVERSE_Ti`)
    """
    if x == 0 and y == 0:
        return (0, 0, z), "AUTO_DUAL_CENTRE"
    if x == 0 or y == 0:
        return (-x, -y, z), "AXIAL_INVERSION_CENTRALE"
    if abs(x) == abs(y):
        return (-x, -y, z), "DIAGONAL_INVERSION_CENTRALE"
    if x * y < 0:
        return (y, x, z), "CONTROLATERAL_DIRECT_Td"
    return (-y, -x, z), "CONTROLATERAL_INVERSE_Ti"


def classify_subsector_v3(x: int, y: int) -> str:
    """
    Classification fonctionnelle Option 1A exacte selon
    `Cartograffect/AffectiveTaxonomy.lean` (17 sous-secteurs).
    """
    if x == 0 and y == 0:
        return "centralOperator"
    if x == 0 and y > 0:
        return "axialControlPos"
    if x == 0 and y < 0:
        return "axialControlNeg"
    if x > 0 and y == 0:
        return "axialExpectationPos"
    if x < 0 and y == 0:
        return "axialExpectationNeg"
    if x == y and x > 0:
        return "diagonalSynergyPos"
    if x == y and x < 0:
        return "diagonalSynergyNeg"
    if x == -y and x < 0:
        return "diagonalAgenticConfront"
    if x == -y and x > 0:
        return "diagonalAccommodation"
    if y > abs(x) and x > 0:
        return "lateralApproachSynergy"
    if y > abs(x) and x < 0:
        return "lateralAgenticConfront"
    if -y > abs(x) and x > 0:
        return "lateralSecondaryAccomm"
    if -y > abs(x) and x < 0:
        return "lateralAversiveDistress"
    if x > abs(y) and y > 0:
        return "lateralEpistemicMastery"
    if x > abs(y) and y < 0:
        return "lateralReceptiveAccomm"
    if -x > abs(y) and y > 0:
        return "lateralActiveContest"
    return "lateralEpistemicClosure"


LEXICON_ENTRY_RE = re.compile(r'⟨"([^"]+)",\s*⟨(-?\d+),\s*(-?\d+),\s*(\d+)⟩⟩')


def classify_geometry(x: int, y: int) -> str:
    """Classifie géométriquement un point selon `CoreAffectPoint.classifyGeometry`."""
    if x == 0 and y == 0:
        return "Centre"
    if x == 0 or y == 0:
        return "Axiale"
    if abs(x) == abs(y):
        return "Diagonale"
    return "Laterale"


def load_lexicon176(
    repo_root: Path,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[int, dict[str, Any]]]:
    """
    Extrait verbatim les 176 entrées de `Cartograffect/Lexicon176.lean` et vérifie
    l'exactitude 176/176 de l'opérateur géométrique d'antagonisme Lean 4.
    """
    lean_path = repo_root / "Cartograffect" / "Lexicon176.lean"
    lines = lean_path.read_text(encoding="utf-8").splitlines()

    start_idx: int | None = None
    end_idx: int | None = None
    for idx, line in enumerate(lines):
        if start_idx is None:
            if line.startswith("def all176Entries : List LexiconEntry := ["):
                start_idx = idx
        elif line.strip() == "]":
            end_idx = idx
            break

    if start_idx is None or end_idx is None:
        raise ValueError(
            f"Bloc `def all176Entries : List LexiconEntry := [ ... ]` introuvable dans {lean_path}"
        )

    block = "\n".join(lines[start_idx : end_idx + 1])
    entries: list[tuple[str, int, int, int]] = [
        (label, int(x_s), int(y_s), int(z_s))
        for label, x_s, y_s, z_s in LEXICON_ENTRY_RE.findall(block)
    ]
    if len(entries) != 176:
        raise ValueError(f"Attendu 176 entrées dans {lean_path}, trouvé {len(entries)}")

    coords = [(x, y, z) for _, x, y, z in entries]
    labels = [label for label, _, _, _ in entries]
    if len(set(coords)) != 176:
        raise ValueError("Collision de coordonnées dans all176Entries")
    if len(set(labels)) != 176:
        raise ValueError("Doublon de label_fr dans all176Entries")

    by_coord: dict[tuple[int, int, int], dict[str, Any]] = {}
    enriched: list[dict[str, Any]] = []
    for idx, (label, x, y, z) in enumerate(entries, start=1):
        is_valid = (0 <= z <= 7) and (
            (x == 0 and y == 0) or (z >= 2 and abs(x) + abs(y) == 2 * z - 2)
        )
        if not is_valid:
            raise AssertionError(f"Point géométriquement invalide : {label!r} ({x}, {y}, {z})")

        item: dict[str, Any] = {
            "id": str(idx),
            "id_int": idx,
            "Z": str(z),
            "Z_int": z,
            "layer_scope": "Z0_Z5" if z <= 5 else "Z6_Z7",
            "label_fr": label,
            "label_norm": normalize_text(label),
            "type_geom": classify_geometry(x, y),
            "X_crown": str(x),
            "X_int": x,
            "Y_crown": str(y),
            "Y_int": y,
            "subsector_17_v3": classify_subsector_v3(x, y),
        }
        by_coord[(x, y, z)] = item
        enriched.append(item)

    for item in enriched:
        x, y, z = item["X_int"], item["Y_int"], item["Z_int"]
        ant_coord, t_ant = compute_lexicon176_antagonist_point(x, y, z)
        expected_ant = by_coord[ant_coord]
        back_coord, _ = compute_lexicon176_antagonist_point(*ant_coord)
        if back_coord != (x, y, z):
            raise AssertionError(
                f"Rupture d'involutivité sur {item['label_fr']!r} ({x}, {y}, {z})"
            )
        item["antagonist_id"] = str(expected_ant["id_int"])
        item["antagonist_id_int"] = expected_ant["id_int"]
        item["antagonist_label"] = expected_ant["label_fr"]
        item["type_antagonisme"] = t_ant

    by_norm = {item["label_norm"]: item for item in enriched}
    by_id = {item["id_int"]: item for item in enriched}
    return enriched, by_norm, by_id


# =============================================================================
# 2. ANCRAGE GÉOMÉTRIQUE v3.0.0 SUR LE LEXICON 176
# =============================================================================

CENTRE_TO_LEX176_LABEL: dict[str, str] = {
    "centre_Z0_veille": "Point de Veille",
    "centre_Z1_surprise": "Surprise",
    "centre_Z2_anticipation": "Anticipation",
    "centre_Z3_emoi": "Émoi",
    "centre_Z4_reserve": "Réserve",
    "centre_Z5_recul": "Recul",
    "centre_Z6_saisissement": "Saisissement",
    "centre_Z7_suspension": "Suspension",
    "neutralite_affective_pure": "Point de Veille",
    "neutralite_indifference": "Recul",
    "neutralite_equanimite_impassibilite": "Recul",
}

DIMA_CLASS_TO_LEX176_ANCHOR: dict[tuple[str, str], str] = {
    # Catégorie I
    ("I", "Amuser"): "Entrain",
    ("I", "Apaiser"): "Apaisement",
    ("I", "Apathie"): "Inertie",
    ("I", "Attrister"): "Chagrin",
    ("I", "Blesser"): "Honte",
    ("I", "Bon moral"): "Euphorie",
    ("I", "Bon moral Revigorer"): "Élan",
    ("I", "Combler Bonheur"): "Félicité",
    ("I", "Combler un désir"): "Satisfaction",
    ("I", "Décevoir"): "Insatisfaction",
    ("I", "Décevoir Malheur"): "Affliction",
    ("I", "Désinhiber"): "Ouverture",
    ("I", "Détendre"): "Détente",
    ("I", "Embarrasser"): "Honte",
    ("I", "Energie"): "Élan",
    ("I", "Ennuyer"): "Ennui",
    ("I", "Flatter"): "Fierté",
    ("I", "Humeur bonne"): "Entrain",
    ("I", "Humeur mauvaise"): "Morosité",
    ("I", "Humeur songeuse"): "Mélancolie",
    ("I", "Importuner"): "Exaspération",
    ("I", "Inhiber"): "Réserve",
    ("I", "Inquiéter"): "Inquiétude",
    ("I", "Inquiéter Effrayer"): "Effroi",
    ("I", "Jouissance"): "Ravissement",
    ("I", "Mauvais moral"): "Abattement",
    ("I", "Rassurer"): "Quiétude",
    ("I", "Réjouir"): "Joie",
    ("I", "Sans surprise"): "Anticipation",
    ("I", "Souffrance"): "Tourment",
    ("I", "Surprendre"): "Surprise",
    ("I", "Surprendre Bonne surprise"): "Émerveillement",
    ("I", "Surprendre Mauvaise surprise"): "Consternation",
    ("I", "Troubler"): "Émoi",
    ("I", "Z Classifieurs"): "Émoi",
    # Catégorie II
    ("II", "Absence de désir"): "Détachement",
    ("II", "Admiration"): "Admiration",
    ("II", "Affection"): "Affection",
    ("II", "Amitié"): "Affection",
    ("II", "Amitié préférence"): "Attachement",
    ("II", "Amour"): "Amour",
    ("II", "Amour désamour"): "Désengagement",
    ("II", "Apprécier"): "Estime",
    ("II", "Aversion"): "Rejet",
    ("II", "Bonne conscience"): "Sérénité",
    ("II", "Colère"): "Colère",
    ("II", "Compassion"): "Affection",
    ("II", "Confiance"): "Confiance",
    ("II", "Confiance en soi"): "Assurance",
    ("II", "Confiance_Crédit"): "Confiance",
    ("II", "Confiance_Fiabilité"): "Confiance",
    ("II", "Confiance_Sentiment de sécurité"): "Sécurité",
    ("II", "Crainte"): "Crainte",
    ("II", "Croyance"): "Confiance",
    ("II", "Croyance relig"): "Ferveur",
    ("II", "Curiosité"): "Curiosité",
    ("II", "Doute"): "Doute",
    ("II", "Doute de soi"): "Insécurité",
    ("II", "Défiance"): "Défiance",
    ("II", "Défiance_Discrédit"): "Méfiance",
    ("II", "Défiance_Non fiabilité"): "Méfiance",
    ("II", "Défiance_Sentiment d'insécurité"): "Insécurité",
    ("II", "Déplaire_A"): "Dégoût",
    ("II", "Déplaire_B"): "Rejet",
    ("II", "Déplorer"): "Chagrin",
    ("II", "Désespérer de"): "Désespoir",
    ("II", "Désintérêt"): "Désintérêt",
    ("II", "Désir"): "Désir",
    ("II", "Désir impatience"): "Impatience",
    ("II", "Espoir"): "Espoir",
    ("II", "Estime"): "Estime",
    ("II", "Estime respect"): "Estime",
    ("II", "Goût"): "Attrait",
    ("II", "Gratitude"): "Affection",
    ("II", "Haine de qq"): "Haine",
    ("II", "Honte"): "Honte",
    ("II", "Honte de soi"): "Honte",
    ("II", "Incrédulité"): "Doute",
    ("II", "Incrédulité relig"): "Doute",
    ("II", "Inimitié"): "Haine",
    ("II", "Intéresser_A"): "Intérêt",
    ("II", "Intéresser_B"): "Curiosité",
    ("II", "Jalousie envie"): "Envie",
    ("II", "Jalousie sexuelle"): "Envie",
    ("II", "Laisser indifférent_A"): "Désintérêt",
    ("II", "Laisser indifférent_B"): "Détachement",
    ("II", "Manque de confiance en soi"): "Insécurité",
    ("II", "Mauvaise conscience"): "Honte",
    ("II", "Mauvaise conscience scrupule"): "Réserve",
    ("II", "Mépris"): "Mépris",
    ("II", "Mésestime"): "Mépris",
    ("II", "Nostalgie"): "Mélancolie",
    ("II", "Orgueil"): "Fierté",
    ("II", "Orgueil impudence"): "Fierté",
    ("II", "Orgueil surestimation de soi"): "Fierté",
    ("II", "Peur"): "Peur",
    ("II", "Peur panique"): "Panique",
    ("II", "Peur phobie"): "Angoisse",
    ("II", "Plaire_A"): "Enchantement",
    ("II", "Plaire_B"): "Attrait",
    ("II", "Pudeur"): "Réserve",
    ("II", "Regretter qq"): "Chagrin",
    ("II", "Regretter qqc ou qq"): "Chagrin",
    ("II", "Ressentiment"): "Rancœur",
    ("II", "Résignation"): "Résignation",
    ("II", "Sentiment"): "Émoi",
    ("II", "Sentiment classifieur"): "Émoi",
}

# Ancres cliniques exactes pour les termes non-DIMA des Ensembles 1-3 + affinages clés DIMA
FR_TERM_TO_LEX176_ANCHOR: dict[str, str] = {
    # Affinages DIMA notables
    "agitation": "Fébrilité",
    "apathie": "Inertie",
    "bien-être": "Plénitude",
    "mal-être": "Manque",
    "bonheur": "Félicité",
    "malheur": "Affliction",
    "cafard": "Morosité",
    "dépression": "Prostration",
    "déprime": "Abattement",
    "déplaisir": "Insatisfaction",
    "faim": "Désir",
    "jalousie": "Envie",
    "nostalgie": "Mélancolie",
    "orgueil": "Fierté",
    "plaisir": "Satisfaction",
    "remords": "Honte",
    "satiété": "Plénitude",
    "spleen": "Mélancolie",
    "énergie": "Élan",
    # Non-DIMA Ensemble 3
    "abjection": "Dégoût",
    "acrophobie": "Angoisse",
    "affabilité": "Affection",
    "agressivité": "Haine",
    "aisance": "Détente",
    "aliénation": "Isolement",
    "allégeance": "Attachement",
    "ambivalence": "Doute",
    "aménité": "Affection",
    "antagonisme": "Haine",
    "arachnophobie": "Angoisse",
    "arrogance": "Fierté",
    "bouderie": "Morosité",
    "caprice": "Désir",
    "clémence": "Acceptation",
    "concupiscence": "Désir",
    "condescendance": "Mépris",
    "confort": "Soulagement",
    "culpabilité": "Honte",
    "cupidité": "Envie",
    "cynisme": "Mépris",
    "dilemme": "Doute",
    "douceur": "Affection",
    "dysphorie": "Tourment",
    "déconcertement": "Consternation",
    "défaitisme": "Pessimisme",
    "démesure": "Exaltation",
    "désinvolture": "Recul",
    "dévotion": "Ferveur",
    "empressement": "Enthousiasme",
    "excitabilité": "Fébrilité",
    "expansivité": "Exubérance",
    "frisson": "Émoi",
    "gentillesse": "Affection",
    "gratification": "Satisfaction",
    "générosité": "Affection",
    "hauteur": "Mépris",
    "hilarité": "Liesse",
    "humour": "Entrain",
    "hydrophobie": "Angoisse",
    "hypersensibilité": "Vulnérabilité",
    "hypocondrie": "Anxiété",
    "hystérie": "Affolement",
    "hésitation": "Doute",
    "ignominie": "Honte",
    "imperturbabilité": "Sérénité",
    "indulgence": "Tolérance",
    "irascibilité": "Exaspération",
    "irritabilité": "Exaspération",
    "irrésolution": "Doute",
    "lamentation": "Chagrin",
    "larmoiement": "Chagrin",
    "lasciveté": "Désir",
    "loyauté": "Attachement",
    "lubricité": "Désir",
    "léthargie": "Inertie",
    "malignité": "Haine",
    "masochisme": "Tourment",
    "maussaderie": "Morosité",
    "menace": "Crainte",
    "mièvrerie": "Langueur",
    "moral": "Optimisme",
    "névrosisme": "Anxiété",
    "obsession": "Hantise",
    "ombrage": "Rancœur",
    "paranoïa": "Méfiance",
    "pardon": "Acceptation",
    "pathos": "Émoi",
    "patriotisme": "Attachement",
    "perspicacité": "Lucidité",
    "pincement": "Chagrin",
    "pondération": "Sérénité",
    "positivité": "Optimisme",
    "possessivité": "Attachement",
    "pressentiment": "Anticipation",
    "prémonition": "Anticipation",
    "prévenance": "Affection",
    "pugnacité": "Courage",
    "pusillanimité": "Peur",
    "pénibilité": "Tourment",
    "remord": "Honte",
    "reproche": "Frustration",
    "romance": "Amour",
    "réprobation": "Rejet",
    "rêverie": "Contemplation",
    "sadisme": "Haine",
    "sanglot": "Chagrin",
    "sensualité": "Désir",
    "sex-appeal": "Attrait",
    "snobisme": "Mépris",
    "solidarité": "Communion",
    "solitude": "Isolement",
    "sollicitude": "Affection",
    "stupeur": "Sidération",
    "sublimité": "Transcendance",
    "suffisance": "Fierté",
    "sursaut": "Surprise",
    "susceptibilité": "Vulnérabilité",
    "tatillonnerie": "Exaspération",
    "tourmente": "Tourment",
    "témérité": "Courage",
    "verve": "Élan",
    "virulence": "Rage",
    "vitalité": "Élan",
    "vivacité": "Entrain",
    "véhémence": "Fureur",
    "érotisme": "Désir",
}

# =============================================================================
# 3. REGISTRES STRICTEMENT INVOLUTIFS D'ANTAGONISMES LEXICAUX (1-À-1)
# =============================================================================

# Paires involutives 1-à-1 au sein du lexique complémentaire (0 terme du Lexicon 176)
COMPLEMENTARY_AFFECTIVE_PAIRS: tuple[tuple[str, str, str], ...] = (
    # --- DIMA directs & morphologie exacte (Sets 1-3 <-> Sets 1-3) ---
    ("plaisir", "déplaisir", "dima_antonyme_direct"),
    ("amitié", "inimitié", "dima_antonyme_direct"),
    ("sympathie", "antipathie", "dima_antonyme_direct"),
    ("bienveillance", "malveillance", "dima_antonyme_direct"),
    ("concorde", "discorde", "dima_antonyme_direct"),
    ("entente", "mésentente", "dima_antonyme_direct"),
    ("croyance", "incroyance", "dima_antonyme_direct"),
    ("crédit", "discrédit", "dima_antonyme_direct"),
    ("sensibilité", "insensibilité", "dima_antonyme_direct"),
    ("souci", "insouciance", "dima_antonyme_direct"),
    ("popularité", "impopularité", "dima_antonyme_direct"),
    ("ami", "ennemi", "dima_antonyme_direct"),
    ("bien-être", "mal-être", "morpho_prefixe_fr"),
    ("bonheur", "malheur", "morpho_prefixe_fr"),
    ("espérance", "désespérance", "morpho_prefixe_fr"),
    ("mobilisation", "démobilisation", "morpho_prefixe_fr"),
    ("motivation", "démotivation", "morpho_prefixe_fr"),
    ("culpabilisation", "déculpabilisation", "morpho_prefixe_fr"),
    ("américanophilie", "américanophobie", "morpho_prefixe_fr"),
    ("anglophilie", "anglophobie", "morpho_prefixe_fr"),
    ("francophilie", "francophobie", "morpho_prefixe_fr"),
    ("germanophilie", "germanophobie", "morpho_prefixe_fr"),
    ("encouragement", "découragement", "morpho_prefixe_fr"),
    # --- Paires DIMA classes antonymes / WordNet / Cliniques (Sets 1-3 <-> Sets 1-3) ---
    ("attirance", "répulsion", "wordnet_antonyme_direct"),
    ("goût", "aversion", "dima_classe_antonyme"),
    ("jouissance", "souffrance", "dima_classe_antonyme"),
    ("énergie", "apathie", "dima_classe_antonyme"),
    ("reconnaissance", "ressentiment", "dima_classe_antonyme"),
    ("assouvissement", "déception", "dima_classe_antonyme"),
    ("faim", "satiété", "paire_clinique_lexicale"),
    ("bravoure", "couardise", "paire_clinique_lexicale"),
    ("courroux", "tranquillité", "paire_clinique_lexicale"),
    ("gaieté", "maussaderie", "paire_clinique_lexicale"),
    ("réjouissance", "deuil", "paire_clinique_lexicale"),
    ("agitation", "décontraction", "paire_clinique_lexicale"),
    ("tension", "relaxation", "paire_clinique_lexicale"),
    ("crispation", "délassement", "paire_clinique_lexicale"),
    ("nervosité", "repos", "paire_clinique_lexicale"),
    ("dynamisme", "léthargie", "paire_clinique_lexicale"),
    ("vitalité", "fatigue", "paire_clinique_lexicale"),
    ("tonus", "épuisement", "paire_clinique_lexicale"),
    ("allant", "avachissement", "paire_clinique_lexicale"),
    ("effervescence", "blasement", "paire_clinique_lexicale"),
    ("enjouement", "cafard", "paire_clinique_lexicale"),
    ("jovialité", "bouderie", "paire_clinique_lexicale"),
    ("amusement", "embêtement", "paire_clinique_lexicale"),
    ("divertissement", "tracas", "paire_clinique_lexicale"),
    ("délice", "douleur", "paire_clinique_lexicale"),
    ("volupté", "supplice", "paire_clinique_lexicale"),
    ("adoration", "exécration", "paire_clinique_lexicale"),
    ("vénération", "détestation", "paire_clinique_lexicale"),
    ("philanthropie", "misanthropie", "paire_clinique_lexicale"),
    ("clémence", "cruauté", "wordnet_antonyme_direct"),
    ("douceur", "agressivité", "paire_clinique_lexicale"),
    ("gentillesse", "malignité", "paire_clinique_lexicale"),
    ("pardon", "rancune", "paire_clinique_lexicale"),
    ("réconciliation", "brouille", "paire_clinique_lexicale"),
    ("fraternité", "hostilité", "paire_clinique_lexicale"),
    ("camaraderie", "animosité", "paire_clinique_lexicale"),
    ("solidarité", "solitude", "paire_clinique_lexicale"),
    ("empathie", "antagonisme", "paire_clinique_lexicale"),
    ("témérité", "pusillanimité", "paire_clinique_lexicale"),
    ("sadisme", "masochisme", "paire_clinique_lexicale"),
    ("charme", "répugnance", "paire_clinique_lexicale"),
    ("amour-propre", "humiliation", "paire_clinique_lexicale"),
    ("autosatisfaction", "contrition", "paire_clinique_lexicale"),
    ("gratification", "vexation", "paire_clinique_lexicale"),
    ("prévenance", "dédain", "paire_clinique_lexicale"),
    ("complaisance", "acrimonie", "paire_clinique_lexicale"),
    ("agrément", "contrariété", "paire_clinique_lexicale"),
    ("hilarité", "lamentation", "paire_clinique_lexicale"),
    ("dévotion", "cynisme", "paire_clinique_lexicale"),
    ("allégeance", "réprobation", "paire_clinique_lexicale"),
    ("tendresse", "hargne", "paire_clinique_lexicale"),
    ("indulgence", "virulence", "paire_clinique_lexicale"),
    ("pondération", "emportement", "paire_clinique_lexicale"),
    ("imperturbabilité", "hystérie", "paire_clinique_lexicale"),
    ("perspicacité", "confusion", "paire_clinique_lexicale"),
    ("consolation", "peine", "paire_clinique_lexicale"),
    ("réconfort", "blessure", "paire_clinique_lexicale"),
    ("sublimité", "abjection", "paire_clinique_lexicale"),
    ("séduction", "horripilation", "paire_clinique_lexicale"),
    ("fascination", "écœurement", "paire_clinique_lexicale"),
    ("appétence", "abomination", "paire_clinique_lexicale"),
    ("emballement", "désabusement", "paire_clinique_lexicale"),
    ("verve", "hébétude", "paire_clinique_lexicale"),
    ("vivacité", "stupeur", "paire_clinique_lexicale"),
    ("crédibilité", "suspicion", "paire_clinique_lexicale"),
    ("fiabilité", "scepticisme", "paire_clinique_lexicale"),
    # --- Fermeture trans-frontière exacte (Sets 1-3 <-> partenaire exact issu de Set 4) ---
    ("gratitude", "ingratitude", "morpho_prefixe_fr"),
    ("respect", "irrespect", "dima_antonyme_direct"),
    ("révérence", "irrévérence", "dima_antonyme_direct"),
    ("loyauté", "déloyauté", "morpho_prefixe_fr"),
    ("honneur", "déshonneur", "wordnet_antonyme_direct"),
    ("confort", "inconfort", "wordnet_antonyme_direct"),
    ("malaise", "aise", "dima_antonyme_direct"),
    ("incertitude", "certitude", "morpho_prefixe_fr"),
    ("incrédulité", "crédulité", "dima_antonyme_direct"),
    ("désillusion", "illusion", "morpho_prefixe_fr"),
    ("inhibition", "désinhibition", "morpho_prefixe_fr"),
    ("pudeur", "impudence", "dima_antonyme_direct"),
    ("irrésolution", "résolution", "wordnet_antonyme_direct"),
    ("orgueil", "humilité", "paire_clinique_lexicale"),
    ("générosité", "avarice", "paire_clinique_lexicale"),
    ("audace", "timidité", "wordnet_antonyme_direct"),
    ("intrépidité", "lâcheté", "wordnet_antonyme_direct"),
    ("considération", "inconsidération", "morpho_prefixe_fr"),
    ("culpabilité", "inculpabilité", "morpho_prefixe_fr"),
    ("méforme", "forme", "morpho_prefixe_fr"),
    ("démesure", "modération", "paire_clinique_lexicale"),
    ("positivité", "négativité", "morpho_prefixe_fr"),
    ("légèreté", "lourdeur", "wordnet_antonyme_direct"),
    ("aisance", "difficulté", "wordnet_antonyme_direct"),
)

# Paires directes dont l'antonyme lexical exact est DÉJÀ présent dans Lexicon 176
DIRECT_ANTAGONIST_IN_LEX176: dict[str, str] = {
    "désamour": "Amour",
    "désaffection": "Affection",
    "dysphorie": "Euphorie",
    "mécontentement": "Contentement",
    "mésestime": "Estime",
    "sous-estimation": "Estime",
    "dépression": "Exaltation",
    "déprime": "Entrain",
    "spleen": "Allégresse",
    "furie": "Placidité",
    "agacement": "Détente",
    "irritation": "Apaisement",
    "énervement": "Calme",
    "frayeur": "Courage",
    "épouvante": "Euphorie",
    "jalousie": "Admiration",
    "remords": "Sérénité",
    "remord": "Sérénité",
    "regret": "Sérénité",
    "fâcherie": "Calme",
    "crève-cœur": "Joie",
    "apeurement": "Courage",
    "nausée": "Désir",
    "révulsion": "Désir",
    "haut-le-cœur": "Désir",
    "appétit": "Dégoût",
    "souhait": "Dégoût",
    "dépit": "Satisfaction",
    "désappointement": "Satisfaction",
    "paranoïa": "Confiance",
    "soupçon": "Confiance",
    "hésitation": "Assurance",
    "perplexité": "Lucidité",
    "effondrement": "Triomphe",
    "démoralisation": "Optimisme",
    "défaitisme": "Optimisme",
    "fatalisme": "Espoir",
    "sinistrose": "Optimisme",
    "stress": "Quiétude",
    "alarme": "Sérénité",
    "appréhension": "Assurance",
    "frousse": "Courage",
    "pétoche": "Courage",
    "trouille": "Courage",
    "venette": "Courage",
    "phobie": "Courage",
    "racisme": "Tolérance",
    "xénophobie": "Tolérance",
    "homophobie": "Tolérance",
    "islamophobie": "Tolérance",
    "antisémitisme": "Tolérance",
    "dépréciation": "Estime",
    "dévalorisation": "Estime",
    "faiblesse": "Puissance",
    "aliénation": "Communion",
    "passion": "Détachement",
    "amour-passion": "Détachement",
    "embarras": "Aplomb",
    "gêne": "Aplomb",
    "trac": "Aplomb",
    "hypersensibilité": "Impassibilité",
    "susceptibilité": "Impassibilité",
    "névrosisme": "Sérénité",
    "irascibilité": "Placidité",
    "irritabilité": "Placidité",
    "véhémence": "Placidité",
    "excitation": "Calme",
    "surexcitation": "Calme",
    "aigreur": "Allégresse",
    "rogne": "Détente",
    "rêverie": "Anxiété",
    "calvaire": "Béatitude",
    "torture": "Béatitude",
    "martyre": "Félicité",
    "pénibilité": "Plénitude",
    "tourmente": "Ataraxie",
    "affres": "Quiétude",
    "trouble": "Sérénité",
    "bouleversement": "Sérénité",
    "chamboulement": "Sérénité",
    "perturbation": "Quiétude",
    "menace": "Sécurité",
}

# Paires 1-à-1 involutives authentiques au sein de l'Ensemble 4 (dispositions/qualités)
SET4_DISPOSITION_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("altruisme", "égoïsme", "paire_clinique_lexicale"),
    ("amabilité", "froideur", "dima_peripherique_oppose"),
    ("accord", "désaccord", "morpho_prefixe_fr"),
    ("approbation", "désapprobation", "morpho_prefixe_fr"),
    ("attention", "inattention", "morpho_prefixe_fr"),
    ("conscience", "inconscience", "morpho_prefixe_fr"),
    ("constance", "inconstance", "morpho_prefixe_fr"),
    ("décence", "indécence", "morpho_prefixe_fr"),
    ("dignité", "indignité", "morpho_prefixe_fr"),
    ("discrétion", "indiscrétion", "morpho_prefixe_fr"),
    ("docilité", "indocilité", "morpho_prefixe_fr"),
    ("fidélité", "infidélité", "morpho_prefixe_fr"),
    ("flexibilité", "inflexibilité", "morpho_prefixe_fr"),
    ("humanité", "inhumanité", "morpho_prefixe_fr"),
    ("maturité", "immaturité", "morpho_prefixe_fr"),
    ("modestie", "immodestie", "morpho_prefixe_fr"),
    ("impartialité", "partialité", "morpho_prefixe_fr"),
    ("politesse", "impolitesse", "morpho_prefixe_fr"),
    ("prudence", "imprudence", "morpho_prefixe_fr"),
    ("prévoyance", "imprévoyance", "morpho_prefixe_fr"),
    ("sincérité", "insincérité", "morpho_prefixe_fr"),
    ("sociabilité", "insociabilité", "morpho_prefixe_fr"),
    ("stabilité", "instabilité", "morpho_prefixe_fr"),
    ("subordination", "insubordination", "morpho_prefixe_fr"),
    ("tempérance", "intempérance", "morpho_prefixe_fr"),
    ("responsabilité", "irresponsabilité", "morpho_prefixe_fr"),
    ("ordre", "désordre", "morpho_prefixe_fr"),
    ("conformisme", "non-conformisme", "morpho_prefixe_fr"),
    ("faveur", "défaveur", "morpho_prefixe_fr"),
    ("succès", "échec", "wordnet_antonyme_direct"),
    ("curabilité", "incurabilité", "morpho_prefixe_fr"),
    ("disposition", "indisposition", "morpho_prefixe_fr"),
    ("délicatesse", "indélicatesse", "morpho_prefixe_fr"),
    ("détermination", "indétermination", "morpho_prefixe_fr"),
    ("bonté", "méchanceté", "wordnet_antonyme_direct"),
)


def build_pair_lookup(
    pairs: tuple[tuple[str, str, str], ...],
    prefix: str,
) -> dict[str, tuple[str, str, str]]:
    """
    Construit un dictionnaire involutif `terme -> (antagoniste, source, pair_id)`
    en vérifiant l'absence totale de collision ou d'auto-boucle.
    """
    lookup: dict[str, tuple[str, str, str]] = {}
    for idx, (a, b, src) in enumerate(pairs, start=1):
        if a == b:
            raise AssertionError(f"Auto-paire invalide : {a!r}")
        pair_id = f"{prefix}_{idx:03d}"
        if a in lookup:
            raise AssertionError(f"Doublon de terme dans {prefix}: {a!r}")
        if b in lookup:
            raise AssertionError(f"Doublon de terme dans {prefix}: {b!r}")
        lookup[a] = (b, src, pair_id)
        lookup[b] = (a, src, pair_id)
    return lookup


COMPLEMENTARY_PAIR_MAP = build_pair_lookup(COMPLEMENTARY_AFFECTIVE_PAIRS, "PAIR_COMP")
SET4_PAIR_MAP = build_pair_lookup(SET4_DISPOSITION_PAIRS, "PAIR_SET4")

# Vérification statique de disjonction entre COMPLEMENTARY_PAIR_MAP, SET4_PAIR_MAP et DIRECT_ANTAGONIST_IN_LEX176
_overlap_c_s4 = set(COMPLEMENTARY_PAIR_MAP) & set(SET4_PAIR_MAP)
if _overlap_c_s4:
    raise AssertionError(f"Chevauchement COMPLEMENTARY vs SET4 : {sorted(_overlap_c_s4)}")
_overlap_c_176 = set(COMPLEMENTARY_PAIR_MAP) & set(DIRECT_ANTAGONIST_IN_LEX176)
if _overlap_c_176:
    raise AssertionError(f"Chevauchement COMPLEMENTARY vs DIRECT_176 : {sorted(_overlap_c_176)}")


def resolve_lexicon176_anchor(
    row: dict[str, Any],
    lex176_by_norm: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """
    Résout l'ancre Lexicon 176 exacte (v3.0.0) d'un nom commun consolidé.
    Retourne l'entrée du Lexicon 176 ou `None` pour les concrets/généraux de Set 4.
    """
    term = row["terme_fr_norm"]
    if not term:
        return None
    if term in lex176_by_norm:
        return lex176_by_norm[term]

    ens = row["ensemble_principal"]
    sub = row["sous_categorie"]

    if ens == ENSEMBLE_1_MOTEUR:
        anchor_key = normalize_text(sub)
        return lex176_by_norm[anchor_key]

    if ens == ENSEMBLE_2_NEUTRALITE:
        anchor_label = CENTRE_TO_LEX176_LABEL.get(sub, "Point de Veille")
        return lex176_by_norm[normalize_text(anchor_label)]

    if term in FR_TERM_TO_LEX176_ANCHOR:
        anchor_label = FR_TERM_TO_LEX176_ANCHOR[term]
        key = normalize_text(anchor_label)
        if key not in lex176_by_norm:
            raise AssertionError(f"Ancre 176 inconnue pour {term!r}: {anchor_label!r}")
        return lex176_by_norm[key]

    categ = (row.get("dima_categ_principal") or "").strip()
    classe = normalize_dima_class(row.get("dima_classe_principale") or "")
    if (categ, classe) in DIMA_CLASS_TO_LEX176_ANCHOR:
        anchor_label = DIMA_CLASS_TO_LEX176_ANCHOR[(categ, classe)]
        key = normalize_text(anchor_label)
        if key not in lex176_by_norm:
            raise AssertionError(f"Ancre DIMA 176 inconnue : {anchor_label!r}")
        return lex176_by_norm[key]

    if ens != ENSEMBLE_4_RESTANT:
        raise AssertionError(f"Aucun ancrage Lexicon 176 trouvé pour {term!r} ({ens}/{sub})")

    return None


def compute_term_antagonism_fields(
    row: dict[str, Any],
    lex176_by_norm: dict[str, dict[str, Any]],
    anchor_override_by_term: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Calcule les champs complets d'ancrage Lexicon 176 et d'antagonisme pour une
    ligne de `termes_consolides` (avant ou après filtrage complémentaire).
    """
    term = row["terme_fr_norm"]
    ens = row["ensemble_principal"]
    if not term:
        return {
            "est_dans_lexicon_176": 0,
            "ancre_176_id": "",
            "ancre_176_label": "",
            "Z_ancre": "",
            "type_geom_ancre": "",
            "X_crown": "",
            "Y_crown": "",
            "type_antagonisme": "",
            "antagoniste_176_id": "",
            "antagoniste_176_label": "",
            "statut_antagonisme_lexical": "NON_APPLICABLE_EN_GENERAL",
            "antagoniste_lexical_fr": "",
            "source_antagonisme_lexical": "",
            "pair_id_involutif": "",
        }

    anchor = None
    if anchor_override_by_term and term in anchor_override_by_term:
        anchor = anchor_override_by_term[term]
    else:
        anchor = resolve_lexicon176_anchor(row, lex176_by_norm)

    in_176 = 1 if term in lex176_by_norm else 0

    if anchor is not None:
        anchor_fields = {
            "est_dans_lexicon_176": in_176,
            "ancre_176_id": anchor["id_int"],
            "ancre_176_label": anchor["label_fr"],
            "Z_ancre": anchor["Z_int"],
            "type_geom_ancre": anchor["type_geom"],
            "X_crown": anchor["X_int"],
            "Y_crown": anchor["Y_int"],
            "type_antagonisme": anchor["type_antagonisme"],
            "antagoniste_176_id": anchor["antagonist_id_int"],
            "antagoniste_176_label": anchor["antagonist_label"],
        }
    else:
        anchor_fields = {
            "est_dans_lexicon_176": 0,
            "ancre_176_id": "",
            "ancre_176_label": "",
            "Z_ancre": "",
            "type_geom_ancre": "",
            "X_crown": "",
            "Y_crown": "",
            "type_antagonisme": "",
            "antagoniste_176_id": "",
            "antagoniste_176_label": "",
        }

    # Statut lexical et antagoniste involutif
    if in_176:
        item176 = lex176_by_norm[term]
        statut = "AUTO_DUAL_CENTRE" if item176["type_geom"] == "Centre" else "LEXICON_176_EXACT"
        return {
            **anchor_fields,
            "statut_antagonisme_lexical": statut,
            "antagoniste_lexical_fr": normalize_text(item176["antagonist_label"]),
            "source_antagonisme_lexical": "lexicon176_lean4_exact",
            "pair_id_involutif": f"L176_{min(item176['id_int'], item176['antagonist_id_int']):03d}",
        }

    if term in COMPLEMENTARY_PAIR_MAP:
        ant, src, pid = COMPLEMENTARY_PAIR_MAP[term]
        return {
            **anchor_fields,
            "statut_antagonisme_lexical": "PAIRE_INVOLUTIVE_EXACTE",
            "antagoniste_lexical_fr": ant,
            "source_antagonisme_lexical": src,
            "pair_id_involutif": pid,
        }

    if ens == ENSEMBLE_2_NEUTRALITE:
        return {
            **anchor_fields,
            "statut_antagonisme_lexical": "AUTO_DUAL_CENTRE",
            "antagoniste_lexical_fr": term,
            "source_antagonisme_lexical": "operateur_central_neutralite",
            "pair_id_involutif": f"CENTRE_{term}",
        }

    if term in DIRECT_ANTAGONIST_IN_LEX176:
        ant_176 = DIRECT_ANTAGONIST_IN_LEX176[term]
        if normalize_text(ant_176) not in lex176_by_norm:
            raise AssertionError(f"Cible Lexicon 176 inconnue : {ant_176!r}")
        return {
            **anchor_fields,
            "statut_antagonisme_lexical": "ANTAGONISTE_DANS_LEXICON_176",
            "antagoniste_lexical_fr": normalize_text(ant_176),
            "source_antagonisme_lexical": "antonyme_direct_lexicon176",
            "pair_id_involutif": "",
        }

    if ens != ENSEMBLE_4_RESTANT:
        return {
            **anchor_fields,
            "statut_antagonisme_lexical": "ANCRE_GEOMETRIQUE_176_UNIQUEMENT",
            "antagoniste_lexical_fr": "",
            "source_antagonisme_lexical": "",
            "pair_id_involutif": "",
        }

    if term in SET4_PAIR_MAP:
        ant, src, pid = SET4_PAIR_MAP[term]
        return {
            **anchor_fields,
            "statut_antagonisme_lexical": "PAIRE_INVOLUTIVE_SET4_DISPOSITION",
            "antagoniste_lexical_fr": ant,
            "source_antagonisme_lexical": src,
            "pair_id_involutif": pid,
        }

    return {
        **anchor_fields,
        "statut_antagonisme_lexical": "NON_APPLICABLE_CONCRET",
        "antagoniste_lexical_fr": "",
        "source_antagonisme_lexical": "",
        "pair_id_involutif": "",
    }
