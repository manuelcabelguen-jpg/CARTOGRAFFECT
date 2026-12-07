# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Règles déclaratives et déterministes de partitionnement des bases brutes
(DIMA 1+2, FANCat, NRC-VAD v2.1) en 4 ensembles strictement disjoints et
exhaustifs conformes à CARTOGRAFFECT v3.0.0 :

1. ``1_AFFECT_MOTEUR_PREDICTIF`` : affects proches des 8 prototypes primaires
   du moteur prédictif (Z = 2) : Joie, Tristesse, Peur, Courage, Colère,
   Calme, Désir, Dégoût.
2. ``2_NEUTRALITE`` : neutralité uniquement, quel que soit le niveau Z
   (opérateurs centraux (0,0,Z) pour Z=0..7 et neutralité affective pure).
3. ``3_EMOTION_SENTIMENT_HUMEUR`` : chaque terme représentant une Émotion
   (EMOTION), un Sentiment (SENTIMENT) ou une Humeur (HUMEUR).
4. ``4_RESTANT_NON_CLASSE`` : tout terme restant sans place précise (stimuli
   évocateurs/concrets, lexique général, périphériques comportement/caractère/
   parole, rôles humains, classifieurs métalexicaux, non-affectifs).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import re
from typing import Any

# =============================================================================
# 1. CONSTANTES CANONIQUES DES 4 ENSEMBLES ET DU MOTEUR PRÉDICTIF
# =============================================================================

ENSEMBLE_1_MOTEUR = "1_AFFECT_MOTEUR_PREDICTIF"
ENSEMBLE_2_NEUTRALITE = "2_NEUTRALITE"
ENSEMBLE_3_ESH = "3_EMOTION_SENTIMENT_HUMEUR"
ENSEMBLE_4_RESTANT = "4_RESTANT_NON_CLASSE"

VALID_ENSEMBLES = (
    ENSEMBLE_1_MOTEUR,
    ENSEMBLE_2_NEUTRALITE,
    ENSEMBLE_3_ESH,
    ENSEMBLE_4_RESTANT,
)

VALID_ESH_SUBCATEGORIES = ("EMOTION", "SENTIMENT", "HUMEUR")

# 8 prototypes primaires du moteur prédictif (Z = 2) alignés sur
# python/cartograffect_predictive_engine.py et Cartograffect/CoreAffect.lean
PREDICTIVE_ENGINE_POLES: dict[str, dict[str, Any]] = {
    "Joie": {
        "a": 0,
        "c": 1,
        "x": 0,
        "y": 2,
        "z": 2,
        "couplage": "[A0/C+]",
        "rolls": None,
        "statut": "Décharge pragmatique pure",
    },
    "Tristesse": {
        "a": 0,
        "c": -1,
        "x": 0,
        "y": -2,
        "z": 2,
        "couplage": "[A0/C-]",
        "rolls": None,
        "statut": "Charge pragmatique pure",
    },
    "Peur": {
        "a": -1,
        "c": 0,
        "x": -2,
        "y": 0,
        "z": 2,
        "couplage": "[A-/C0]",
        "rolls": None,
        "statut": "Charge épistémique pure",
    },
    "Courage": {
        "a": 1,
        "c": 0,
        "x": 2,
        "y": 0,
        "z": 2,
        "couplage": "[A+/C0]",
        "rolls": None,
        "statut": "Décharge épistémique pure",
    },
    "Colère": {
        "a": -1,
        "c": 1,
        "x": -1,
        "y": 1,
        "z": 2,
        "couplage": "[A-/C+]",
        "rolls": "Rew-",
        "statut": "Charge épistémique / Décharge pragmatique",
    },
    "Calme": {
        "a": 1,
        "c": -1,
        "x": 1,
        "y": -1,
        "z": 2,
        "couplage": "[A+/C-]",
        "rolls": "Pun-",
        "statut": "Décharge épistémique / Charge pragmatique",
    },
    "Désir": {
        "a": 1,
        "c": 1,
        "x": 1,
        "y": 1,
        "z": 2,
        "couplage": "[A+/C+]",
        "rolls": "Rew+",
        "statut": "Double Décharge (Maîtrise optimale)",
    },
    "Dégoût": {
        "a": -1,
        "c": -1,
        "x": -1,
        "y": -1,
        "z": 2,
        "couplage": "[A-/C-]",
        "rolls": "Pun+",
        "statut": "Double Charge (Impasse cognitive/motrice)",
    },
}

# Ordre de priorité des TYPE DIMA (Le Pesant, 2023)
DIMA_TYPE_PRIORITY: dict[str, int] = {
    "ExpAffect": 0,
    "CausAffect": 1,
    "ObjAffect": 2,
    "HumAffect": 3,
    "ComportAffect": 4,
    "CaractAffect": 5,
    "ParoleAffect": 6,
}

DIMA_POS_PRIORITY: dict[str, int] = {
    "NOM": 0,
    "ADJ": 1,
    "VERB": 2,
    "ADVERB": 3,
    "ADVPREP": 4,
    "ADVPREPCONJ": 5,
    "PREP": 6,
    "PREPCONJ": 7,
    "ADJRELAT": 8,
}

DIMA_PERIPHERAL_TYPES = {"ComportAffect", "CaractAffect", "ParoleAffect"}


@dataclass(frozen=True)
class ClassificationResult:
    """Résultat déterministe de classification d'un terme consolidé."""

    ensemble_principal: str
    sous_categorie: str
    pole_moteur_ou_centre: str
    couche_z_indicative: str
    regle_appliquee: str


def normalize_text(value: Any) -> str:
    """Normalise les espaces et la casse en minuscules."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip()).lower()


def normalize_dima_class(value: Any) -> str:
    """Normalise une classe DIMA (supprime retours à la ligne et espaces multiples)."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip())


def dima_type_rank(dima_type: str) -> int:
    return DIMA_TYPE_PRIORITY.get(dima_type, 99)


def dima_pos_rank(part_disc: str) -> int:
    return DIMA_POS_PRIORITY.get(part_disc, 99)


# =============================================================================
# 2. RÈGLES FRANÇAISES (DIMA 1+2 & FANCat)
# =============================================================================

# Rôles humains / personnes relationnelles HumAffect -> 4_RESTANT_NON_CLASSE
DIMA_HUMAFFECT_PERSON_ROLES: set[str] = {
    "admirateur",
    "adorateur",
    "amant",
    "amour de la vie",
    "amoureux transi",
    "bien-aimé",
    "bon ami",
    "camarade",
    "chieur",
    "chéri",
    "contempteur",
    "couille molle",
    "emmerdeur",
    "empoisonneur",
    "ennemi intime",
    "ennemi juré",
    "enquiquineur",
    "ensorceleur",
    "envoûteur",
    "favori",
    "femme de la vie",
    "femme des rêves",
    "gêneur",
    "heureux élu",
    "homme de la vie",
    "idole",
    "jouisseur",
    "mal-aimé",
    "maîtresse",
    "paniquard",
    "petit ami",
    "petite amie",
    "raciste",
    "souffre-douleur",
    "écorché vif",
    "élu du coeur",
    "élu du cœur",
}

# Périphériques DIMA malgré un TYPE ComportAffect/CaractAffect/ParoleAffect qui
# appartiennent directement à un pôle moteur ou à une humeur/sentiment attesté
DIMA_PERIPHERAL_OVERRIDE_TO_POLE: dict[str, str] = {
    "colérique": "Colère",
    "coléreux": "Colère",
    "cholérique": "Colère",
}

DIMA_PERIPHERAL_OVERRIDE_TO_ESH: dict[str, tuple[str, str]] = {
    "acrimonie": ("HUMEUR", "Z5"),
    "acrimonieux": ("HUMEUR", "Z5"),
    "aigri": ("HUMEUR", "Z5"),
    "atrabilaire": ("HUMEUR", "Z5"),
    "bourru": ("HUMEUR", "Z5"),
    "couardise": ("SENTIMENT", "Z4"),
    "sentimentalité": ("SENTIMENT", "Z4"),
}

# Surcharges directes par lemme français normalisé pour les 8 pôles moteur Z=2
FR_EXACT_POLE_OVERRIDES: dict[str, str] = {
    # Joie
    "joie": "Joie",
    "joyeux": "Joie",
    "joyeusement": "Joie",
    "joyeuseté": "Joie",
    "réjouir": "Joie",
    "se réjouir": "Joie",
    "réjouissant": "Joie",
    "réjouissance": "Joie",
    "réjoui": "Joie",
    "gai": "Joie",
    "gaieté": "Joie",
    "gaîté": "Joie",
    # Tristesse
    "tristesse": "Tristesse",
    "triste": "Tristesse",
    "tristement": "Tristesse",
    "attrister": "Tristesse",
    "s'attrister": "Tristesse",
    "attristant": "Tristesse",
    "attristé": "Tristesse",
    # Peur
    "peur": "Peur",
    "peureux": "Peur",
    "apeurer": "Peur",
    "apeuré": "Peur",
    "effrayer": "Peur",
    "effrayant": "Peur",
    "effrayé": "Peur",
    "s'effrayer": "Peur",
    "crainte": "Peur",
    # Courage
    "courage": "Courage",
    "bravoure": "Courage",
    "courageux": "Courage",
    "courageusement": "Courage",
    "audace": "Courage",
    "audacieux": "Courage",
    # Colère
    "colère": "Colère",
    "colérique": "Colère",
    "coléreux": "Colère",
    "cholérique": "Colère",
    "en colère": "Colère",
    "avec colère": "Colère",
    "de colère": "Colère",
    "fâcher": "Colère",
    "fâché": "Colère",
    "fâcherie": "Colère",
    "se fâcher": "Colère",
    "courroux": "Colère",
    "courroucé": "Colère",
    "courroucer": "Colère",
    # Calme (Pun-, [+1, -1, 2] — jamais dans Neutralité)
    "calme": "Calme",
    "calmement": "Calme",
    "calmer": "Calme",
    "se calmer": "Calme",
    "calmant": "Calme",
    "apaiser": "Calme",
    "s'apaiser": "Calme",
    "apaisant": "Calme",
    "apaisement": "Calme",
    "apaisé": "Calme",
    "paisible": "Calme",
    "paisiblement": "Calme",
    "tranquille": "Calme",
    "tranquillement": "Calme",
    "tranquillité": "Calme",
    "tranquilliser": "Calme",
    "se tranquilliser": "Calme",
    "tranquillisant": "Calme",
    "radoucir": "Calme",
    "se radoucir": "Calme",
    "accalmie": "Calme",
    # Désir
    "désir": "Désir",
    "désirer": "Désir",
    "désirable": "Désir",
    "désireux": "Désir",
    "avec désir": "Désir",
    "envie": "Désir",
    "envier": "Désir",
    "appétence": "Désir",
    "appétit": "Désir",
    # Dégoût
    "dégoût": "Dégoût",
    "dégoûter": "Dégoût",
    "se dégoûter": "Dégoût",
    "dégoûtant": "Dégoût",
    "dégoûté": "Dégoût",
    "par dégoût": "Dégoût",
    "avec dégoût": "Dégoût",
    "écœurement": "Dégoût",
    "écoeurement": "Dégoût",
    "écœurer": "Dégoût",
    "ecoeurer": "Dégoût",
    "écœurant": "Dégoût",
    "ecoeurant": "Dégoût",
    "écœuré": "Dégoût",
    "répugnance": "Dégoût",
    "répugnant": "Dégoût",
    "répugner": "Dégoût",
    "répulsion": "Dégoût",
    "répulsif": "Dégoût",
    "révulsion": "Dégoût",
    "nausée": "Dégoût",
    "nauséeux": "Dégoût",
}

# Exclusions de FR_EXACT_POLE_OVERRIDES ou sous-classes (ex. locutions contraires)
FR_POLE_NEGATIVE_GUARD: set[str] = {
    "manquer de courage",
    "absence de courage",
    "pas envie",
    "sans envie",
    "sans désir",
    "absence de désir",
    "dégoût de la vie",
}

# Sous-classes DIMA appartenant aux 8 pôles du moteur prédictif
DIMA_SUBCLASS_TO_POLE: dict[tuple[str, str], str] = {
    # Joie
    ("Réjouir", "joie"): "Joie",
    # Tristesse
    ("Attrister", "tristesse"): "Tristesse",
    ("Attrister", "triste à pleurer"): "Tristesse",
    # Peur
    ("Peur", "peur"): "Peur",
    # Colère
    ("Colère", "colère"): "Colère",
    ("Colère", "courroux"): "Colère",
    # Calme
    ("Apaiser", "apaiser"): "Calme",
    ("Apaiser", "calmer"): "Calme",
    ("Apaiser", "radoucir"): "Calme",
    ("Rassurer", "tranquilliser"): "Calme",
    # Désir
    ("Désir", "désir"): "Désir",
    ("Désir", "désirer"): "Désir",
    ("Désir", "envie"): "Désir",
    ("Désir", "appétence"): "Désir",
    ("Désir", "appétit"): "Désir",
    # Dégoût
    ("Absence de désir", "dégoûter qq de"): "Dégoût",
    ("Déplaire_A", "dégoût"): "Dégoût",
    ("Déplaire_A", "nausée"): "Dégoût",
    ("Déplaire_A", "répugnance"): "Dégoût",
    ("Déplaire_A", "répulsion"): "Dégoût",
    ("Déplaire_A", "révulsion"): "Dégoût",
    ("Déplaire_A", "écoeurement"): "Dégoût",
    ("Déplaire_A", "soulever le cœur"): "Dégoût",
    ("Aversion", "répugnance à faire qqc"): "Dégoût",
}

# Surcharges directes FR -> Ensemble 2 (Neutralité tout Z)
# Couvre les 8 opérateurs centraux (0,0,Z) Z=0..7 + la neutralité affective pure
FR_EXACT_NEUTRALITE_OVERRIDES: dict[str, tuple[str, str]] = {
    # Z=0 Veille / homéostasie
    "veille": ("centre_Z0_veille", "Z0"),
    "point de veille": ("centre_Z0_veille", "Z0"),
    "éveil": ("centre_Z0_veille", "Z0"),
    # Z=1 Surprise non polarisée
    "surprise": ("centre_Z1_surprise", "Z1"),
    "surprendre": ("centre_Z1_surprise", "Z1"),
    "surpris": ("centre_Z1_surprise", "Z1"),
    "surprenant": ("centre_Z1_surprise", "Z1"),
    "étonnement": ("centre_Z1_surprise", "Z1"),
    "étonner": ("centre_Z1_surprise", "Z1"),
    "étonné": ("centre_Z1_surprise", "Z1"),
    "étonnant": ("centre_Z1_surprise", "Z1"),
    "sans surprise": ("centre_Z2_anticipation", "Z2"),
    # Z=2 Anticipation
    "anticipation": ("centre_Z2_anticipation", "Z2"),
    "anticiper": ("centre_Z2_anticipation", "Z2"),
    # Z=3 Émoi
    "émoi": ("centre_Z3_emoi", "Z3"),
    "en émoi": ("centre_Z3_emoi", "Z3"),
    "ému": ("centre_Z3_emoi", "Z3"),
    "émouvoir": ("centre_Z3_emoi", "Z3"),
    "s'émouvoir": ("centre_Z3_emoi", "Z3"),
    "émotionnellement neutre": ("neutralite_affective_pure", "Z0_Z7"),
    # Z=4 Réserve
    "réserve": ("centre_Z4_reserve", "Z4"),
    "réservé": ("centre_Z4_reserve", "Z4"),
    "être sur sa réserve": ("centre_Z4_reserve", "Z4"),
    "circonspect": ("centre_Z4_reserve", "Z4"),
    "circonspection": ("centre_Z4_reserve", "Z4"),
    # Z=5 Recul / Détachement neutre
    "recul": ("centre_Z5_recul", "Z5"),
    # Z=6 Saisissement
    "saisissement": ("centre_Z6_saisissement", "Z6"),
    "dans son saisissement": ("centre_Z6_saisissement", "Z6"),
    "saisissant": ("centre_Z6_saisissement", "Z6"),
    # Z=7 Suspension
    "suspension": ("centre_Z7_suspension", "Z7"),
    # Neutralité / indifférence / équanimité / impassibilité
    "neutre": ("neutralite_affective_pure", "Z0_Z7"),
    "neutralité": ("neutralite_affective_pure", "Z0_Z7"),
    "indifférence": ("neutralite_indifference", "Z0_Z7"),
    "indifférent": ("neutralite_indifference", "Z0_Z7"),
    "indifférer": ("neutralite_indifference", "Z0_Z7"),
    "impassibilité": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "impassible": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "impassiblement": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "équanimité": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "ataraxie": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "imperturbable": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "imperturbablement": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "placidité": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "placide": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "placidement": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "inébranlable": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "stoïque": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "stoïcisme": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "insensibilité": ("neutralite_indifference", "Z0_Z7"),
    "insensible": ("neutralite_indifference", "Z0_Z7"),
    "froideur": ("neutralite_indifference", "Z0_Z7"),
    "froid": ("neutralite_indifference", "Z0_Z7"),
    "flegme": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    "flegmatique": ("neutralite_equanimite_impassibilite", "Z0_Z7"),
}

# Sous-classes DIMA routées vers Ensemble 2 (Neutralité)
DIMA_SUBCLASS_TO_NEUTRALITE: dict[tuple[str, str], tuple[str, str]] = {
    ("Apaiser", "ataraxie"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Apaiser", "impassible"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Apaiser", "imperturbable"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Apaiser", "inébranlable"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Apaiser", "placidité"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Apaiser", "ne pas se,démonter"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Apaiser", "zen"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Apaiser", "cool"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Désintérêt", "indifférence"): ("neutralite_indifference", "Z0_Z7"),
    ("Désintérêt", "impassibilité"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Désintérêt", "insensibilité"): ("neutralite_indifference", "Z0_Z7"),
    ("Désintérêt", "froideur"): ("neutralite_indifference", "Z0_Z7"),
    ("Désintérêt", "distance"): ("centre_Z5_recul", "Z5"),
    ("Désintérêt", "ne pas broncher"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Désintérêt", "sans sourciller"): ("neutralite_equanimite_impassibilite", "Z0_Z7"),
    ("Doute", "réserve"): ("centre_Z4_reserve", "Z4"),
    ("Troubler", "émouvoir"): ("centre_Z3_emoi", "Z3"),
    ("Troubler", "saisir"): ("centre_Z6_saisissement", "Z6"),
}

# Sous-classes de Surprendre qui expriment une émotion polarisée plutôt que Z=1 neutre
SURPRENDRE_POLARIZED_SUBCLASSES: set[str] = {
    "choquer",
    "consterner",
    "effarer",
    "scandaliser",
    "traumatiser",
    "terrifier",
}

# Raffinements par sous-classe au sein de l'Ensemble 3 (EMOTION / SENTIMENT / HUMEUR)
DIMA_SUBCLASS_TO_ESH: dict[tuple[str, str], tuple[str, str]] = {
    # Dans Combler Bonheur (G1) : satisfaction/contentement sont plus réactifs/émotionnels
    ("Combler Bonheur", "contentement"): ("EMOTION", "Z3"),
    ("Combler Bonheur", "satisfaction"): ("EMOTION", "Z3"),
    # Dans Inquiéter / Rassurer (G1) : états durables / humeurs du Tableau 1b
    ("Inquiéter", "angoisser"): ("SENTIMENT", "Z4"),
    ("Rassurer", "quiétude"): ("HUMEUR", "Z5"),
    ("Rassurer", "sérénité"): ("HUMEUR", "Z5"),
    ("Rassurer", "sécurité"): ("HUMEUR", "Z5"),
    # Dans Absence de désir (G2) : états thymiques / humeurs
    ("Absence de désir", "blasement"): ("HUMEUR", "Z5"),
    ("Absence de désir", "décourager"): ("HUMEUR", "Z5"),
    ("Absence de désir", "démobiliser"): ("HUMEUR", "Z5"),
    ("Absence de désir", "démotiver"): ("HUMEUR", "Z5"),
    ("Absence de désir", "désabusement"): ("HUMEUR", "Z5"),
    ("Absence de désir", "désenchantement"): ("HUMEUR", "Z5"),
    ("Absence de désir", "détachement"): ("HUMEUR", "Z5"),
    ("Absence de désir", "fatigue"): ("HUMEUR", "Z5"),
    ("Absence de désir", "lassitude"): ("HUMEUR", "Z5"),
    # Dans Confiance / Défiance (G2) : dispositions d'humeur
    ("Confiance_Sentiment de sécurité", "optimisme"): ("HUMEUR", "Z5"),
    ("Confiance_Sentiment de sécurité", "sécurité"): ("HUMEUR", "Z5"),
    ("Défiance_Sentiment d'insécurité", "pessimisme"): ("HUMEUR", "Z5"),
    ("Défiance_Sentiment d'insécurité", "insécurité"): ("HUMEUR", "Z5"),
    # Dans Colère (G2) : sous-classes réactives -> EMOTION (vs relationnelles -> SENTIMENT)
    ("Colère", "agacement"): ("EMOTION", "Z3"),
    ("Colère", "exaspération"): ("EMOTION", "Z3"),
    ("Colère", "emportement"): ("EMOTION", "Z3"),
    ("Colère", "coup de sang"): ("EMOTION", "Z3"),
    ("Colère", "en boule"): ("EMOTION", "Z3"),
    ("Colère", "en pétard"): ("EMOTION", "Z3"),
    ("Colère", "fureur"): ("EMOTION", "Z3"),
    ("Colère", "rage"): ("EMOTION", "Z3"),
    ("Colère", "déchaînement"): ("EMOTION", "Z3"),
    ("Colère", "énervement"): ("EMOTION", "Z3"),
    ("Colère", "irriter"): ("EMOTION", "Z3"),
    ("Colère", "courroux"): ("EMOTION", "Z3"),
    ("Colère", "bouillir"): ("EMOTION", "Z3"),
    ("Colère", "braquer"): ("EMOTION", "Z3"),
    ("Colère", "cabrer"): ("EMOTION", "Z3"),
    ("Colère", "chauffer à blanc"): ("EMOTION", "Z3"),
    ("Colère", "exciter contre"): ("EMOTION", "Z3"),
    ("Colère", "hors de soi"): ("EMOTION", "Z3"),
    ("Colère", "monter sur ses grands chevaux"): ("EMOTION", "Z3"),
    ("Colère", "piquer une crise"): ("EMOTION", "Z3"),
    ("Colère", "rogne"): ("EMOTION", "Z3"),
    ("Colère", "sortir de ses gonds"): ("EMOTION", "Z3"),
    # Dans Déplaire_A / Intéresser_A (G2) : réactions aiguës
    ("Déplaire_A", "horreur"): ("EMOTION", "Z3"),
    ("Déplaire_A", "scandaliser"): ("EMOTION", "Z3"),
    ("Intéresser_A", "emballer"): ("EMOTION", "Z3"),
    ("Intéresser_A", "enthousiasmant"): ("EMOTION", "Z3"),
}

# Table EXHAUSTIVE des 109 couples (categ, classe_norm) du DIMA.
# Format : (categ, classe_norm) -> (ensemble_principal, sous_categorie, pole_ou_centre, Z)
DIMA_CLASS_DEFAULT_ROUTING: dict[tuple[str, str], tuple[str, str, str, str]] = {
    # --- DIMA GROUPE 1 : Catégorie I (35 classes) ---
    ("I", "Amuser"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Apaiser"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Apathie"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Attrister"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Blesser"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Bon moral"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Bon moral Revigorer"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Combler Bonheur"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Combler un désir"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Décevoir"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Décevoir Malheur"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Désinhiber"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Détendre"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Embarrasser"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Energie"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Ennuyer"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Flatter"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Humeur bonne"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Humeur mauvaise"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Humeur songeuse"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Importuner"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Inhiber"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Inquiéter"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Inquiéter Effrayer"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Jouissance"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Mauvais moral"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("I", "Rassurer"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Réjouir"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Sans surprise"): (ENSEMBLE_2_NEUTRALITE, "centre_Z2_anticipation", "Anticipation", "Z2"),
    ("I", "Souffrance"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Surprendre"): (ENSEMBLE_2_NEUTRALITE, "centre_Z1_surprise", "Surprise", "Z1"),
    ("I", "Surprendre Bonne surprise"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Surprendre Mauvaise surprise"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Troubler"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("I", "Z Classifieurs"): (ENSEMBLE_4_RESTANT, "dima_classifieur_metalexical", "", ""),
    # --- DIMA GROUPE 2 : Catégorie II (74 classes) ---
    ("II", "Absence de désir"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Admiration"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Affection"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Amitié"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Amitié préférence"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Amour"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Amour désamour"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Apprécier"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Aversion"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Bonne conscience"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Colère"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Compassion"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Confiance"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Confiance en soi"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Confiance_Crédit"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Confiance_Fiabilité"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Confiance_Sentiment de sécurité"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Crainte"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("II", "Croyance"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Croyance relig"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Curiosité"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("II", "Doute"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Doute de soi"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Défiance"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Défiance_Discrédit"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Défiance_Non fiabilité"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Défiance_Sentiment d'insécurité"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Déplaire_A"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Déplaire_B"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Déplorer"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Désespérer de"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("II", "Désintérêt"): (ENSEMBLE_3_ESH, "HUMEUR", "", "Z5"),
    ("II", "Désir"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Désir impatience"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("II", "Espoir"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Estime"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Estime respect"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Goût"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Gratitude"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Haine de qq"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Honte"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Honte de soi"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Incrédulité"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Incrédulité relig"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Inimitié"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Intéresser_A"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Intéresser_B"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Irrespect"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Jalousie envie"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Jalousie sexuelle"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Laisser indifférent_A"): (ENSEMBLE_2_NEUTRALITE, "neutralite_indifference", "", "Z0_Z7"),
    ("II", "Laisser indifférent_B"): (ENSEMBLE_2_NEUTRALITE, "neutralite_indifference", "", "Z0_Z7"),
    ("II", "Manque de confiance en soi"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Mauvaise conscience"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Mauvaise conscience scrupule"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Mépris"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Mésestime"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Mésestime de soi"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Nostalgie"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Orgueil"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Orgueil impudence"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Orgueil surestimation de soi"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Peur"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("II", "Peur panique"): (ENSEMBLE_3_ESH, "EMOTION", "", "Z3"),
    ("II", "Peur phobie"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Plaire_A"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Plaire_B"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Pudeur"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Regretter qq"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Regretter qqc ou qq"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Ressentiment"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Résignation"): (ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4"),
    ("II", "Sentiment"): (ENSEMBLE_4_RESTANT, "dima_classifieur_metalexical", "", ""),
    ("II", "Sentiment classifieur"): (ENSEMBLE_4_RESTANT, "dima_classifieur_metalexical", "", ""),
}

# Mots FANCat absents de DIMA curés explicitement comme états affectifs
FANCAT_ONLY_CURATED_AFFECTS: dict[str, ClassificationResult] = {
    # Ensemble 1 (Pôles moteur)
    "courage": ClassificationResult(ENSEMBLE_1_MOTEUR, "Courage", "Courage", "Z2", "fancat_pole_courage"),
    "bravoure": ClassificationResult(ENSEMBLE_1_MOTEUR, "Courage", "Courage", "Z2", "fancat_pole_courage"),
    # Ensemble 3 - SENTIMENT
    "remord": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "dévotion": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "clémence": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "gentillesse": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "pardon": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "cupidité": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "manque": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "douceur": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    "témérité": ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fancat_sentiment_cure"),
    # Ensemble 3 - HUMEUR
    "paix": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "sécurité": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "isolement": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "aisance": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "confort": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "humour": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "fermeture": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "puissance": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
    "seul": ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "fancat_humeur_cure"),
}


def classify_french_term(
    terme_norm: str,
    dima_info: dict[str, str] | None,
    fancat_info: dict[str, Any] | None,
) -> ClassificationResult:
    """Classe de façon déterministe un terme français issu de DIMA et/ou FANCat."""
    if dima_info is None:
        # FANCat uniquement (973 termes)
        if terme_norm in FANCAT_ONLY_CURATED_AFFECTS:
            return FANCAT_ONLY_CURATED_AFFECTS[terme_norm]
        if terme_norm in FR_EXACT_NEUTRALITE_OVERRIDES:
            sub, z = FR_EXACT_NEUTRALITE_OVERRIDES[terme_norm]
            return ClassificationResult(ENSEMBLE_2_NEUTRALITE, sub, sub.split("_")[-1] if sub.startswith("centre_") else "", z, "fancat_neutralite_cure")
        return ClassificationResult(
            ENSEMBLE_4_RESTANT,
            "stimulus_evocateur_fancat_non_etat",
            "",
            "",
            "fancat_non_etat_affectif",
        )

    dima_type = dima_info["dima_type_principal"]
    dima_categ = dima_info["dima_categ_principal"]
    dima_classe = dima_info["dima_classe_principale"]
    dima_sous_classe = normalize_text(dima_info.get("dima_sous_classe_principale", ""))

    if (dima_categ, dima_classe) not in DIMA_CLASS_DEFAULT_ROUTING:
        raise ValueError(f"Classe DIMA inconnue hors table des 109 classes : {(dima_categ, dima_classe)!r}")

    # 1. Cas spéciaux de classifieurs métalexicaux (sauf 'passion' -> SENTIMENT)
    if dima_classe in {"Z Classifieurs", "Sentiment", "Sentiment classifieur"} or terme_norm in {"affect", "sentiment", "émotion"}:
        if terme_norm == "passion":
            return ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "dima_classifieur_override_passion")
        return ClassificationResult(
            ENSEMBLE_4_RESTANT,
            "dima_classifieur_metalexical",
            "",
            "",
            "dima_classifieur_metalexical",
        )

    # Surcharges ESH explicites pour des lemmes polysémiques G1∩G2 (ex: 'affection', 'abhorrer')
    if terme_norm == "affection":
        return ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fr_override_affection_sentiment")
    if terme_norm == "abhorrer":
        return ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "fr_override_abhorrer_sentiment")

    # 2. Périphériques DIMA stricts (ComportAffect, CaractAffect, ParoleAffect)
    if dima_type in DIMA_PERIPHERAL_TYPES:
        if terme_norm in DIMA_PERIPHERAL_OVERRIDE_TO_POLE:
            pole = DIMA_PERIPHERAL_OVERRIDE_TO_POLE[terme_norm]
            return ClassificationResult(ENSEMBLE_1_MOTEUR, pole, pole, "Z2", "dima_periph_override_pole")
        if terme_norm in DIMA_PERIPHERAL_OVERRIDE_TO_ESH:
            sub, z = DIMA_PERIPHERAL_OVERRIDE_TO_ESH[terme_norm]
            return ClassificationResult(ENSEMBLE_3_ESH, sub, "", z, "dima_periph_override_esh")
        periph_map = {
            "ComportAffect": "dima_peripherique_comportement",
            "CaractAffect": "dima_peripherique_caractere",
            "ParoleAffect": "dima_peripherique_parole",
        }
        return ClassificationResult(
            ENSEMBLE_4_RESTANT,
            periph_map[dima_type],
            "",
            "",
            f"dima_peripherique_{dima_type}",
        )

    # 3. HumAffect-only désignant une personne/rôle relationnel
    if dima_type == "HumAffect" and terme_norm in DIMA_HUMAFFECT_PERSON_ROLES:
        return ClassificationResult(
            ENSEMBLE_4_RESTANT,
            "dima_role_humain_personne",
            "",
            "",
            "dima_humaffect_personne",
        )

    # 4. Garde négative pour locutions opposées au pôle
    if terme_norm in FR_POLE_NEGATIVE_GUARD:
        default_ens, default_sub, default_pole, default_z = DIMA_CLASS_DEFAULT_ROUTING[(dima_categ, dima_classe)]
        return ClassificationResult(default_ens, default_sub, default_pole, default_z, "dima_negative_guard")

    # 5. Neutralité explicite prioritaire sur opérateurs centraux & indifférence/équanimité
    if terme_norm in FR_EXACT_NEUTRALITE_OVERRIDES:
        sub, z = FR_EXACT_NEUTRALITE_OVERRIDES[terme_norm]
        centre = sub.split("_")[-1].capitalize() if sub.startswith("centre_") else ""
        if sub == "centre_Z0_veille":
            centre = "Point de Veille"
        elif sub == "centre_Z3_emoi":
            centre = "Émoi"
        elif sub == "centre_Z4_reserve":
            centre = "Réserve"
        return ClassificationResult(ENSEMBLE_2_NEUTRALITE, sub, centre, z, "fr_exact_neutralite")

    # 6. Ensemble 1 : Moteur prédictif Z=2 (lemmes exacts ou sous-classe directe)
    if terme_norm in FR_EXACT_POLE_OVERRIDES:
        pole = FR_EXACT_POLE_OVERRIDES[terme_norm]
        return ClassificationResult(ENSEMBLE_1_MOTEUR, pole, pole, "Z2", "fr_exact_pole_moteur")

    if (dima_classe, dima_sous_classe) in DIMA_SUBCLASS_TO_POLE:
        pole = DIMA_SUBCLASS_TO_POLE[(dima_classe, dima_sous_classe)]
        return ClassificationResult(ENSEMBLE_1_MOTEUR, pole, pole, "Z2", "dima_subclass_pole_moteur")

    # 7. Ensemble 2 : Neutralité par sous-classe DIMA
    if (dima_classe, dima_sous_classe) in DIMA_SUBCLASS_TO_NEUTRALITE:
        sub, z = DIMA_SUBCLASS_TO_NEUTRALITE[(dima_classe, dima_sous_classe)]
        centre = ""
        if sub == "centre_Z3_emoi":
            centre = "Émoi"
        elif sub == "centre_Z4_reserve":
            centre = "Réserve"
        elif sub == "centre_Z5_recul":
            centre = "Recul"
        elif sub == "centre_Z6_saisissement":
            centre = "Saisissement"
        return ClassificationResult(ENSEMBLE_2_NEUTRALITE, sub, centre, z, "dima_subclass_neutralite")

    # Surprise polarisée dans Surprendre -> EMOTION au lieu de Z=1 neutre
    if dima_classe == "Surprendre" and dima_sous_classe in SURPRENDRE_POLARIZED_SUBCLASSES:
        return ClassificationResult(ENSEMBLE_3_ESH, "EMOTION", "", "Z3", "dima_surprendre_polarise")

    # 8. Raffinement ESH par sous-classe
    if (dima_classe, dima_sous_classe) in DIMA_SUBCLASS_TO_ESH:
        sub, z = DIMA_SUBCLASS_TO_ESH[(dima_classe, dima_sous_classe)]
        return ClassificationResult(ENSEMBLE_3_ESH, sub, "", z, "dima_subclass_esh")

    # 9. Routage par défaut de la classe DIMA
    ens, sub, pole_or_centre, z = DIMA_CLASS_DEFAULT_ROUTING[(dima_categ, dima_classe)]
    return ClassificationResult(ens, sub, pole_or_centre, z, "dima_class_default")


# =============================================================================
# 3. RÈGLES ANGLAISES (NRC-VAD v2.1)
# =============================================================================

# Familles lexicales anglaises des 8 pôles du moteur prédictif (Z = 2)
EN_POLE_LEXICON: dict[str, set[str]] = {
    "Joie": {
        "joy", "joyful", "joyfully", "joyfulness", "joyous", "joyously", "joyousness",
        "glad", "gladly", "gladness", "happy", "happily", "happiness",
        "delight", "delighted", "delightful", "delightfully",
        "rejoice", "rejoicing", "rejoiced", "pleasure", "pleased", "pleasing",
        "cheer", "cheerful", "cheerfully", "cheerfulness", "mirth", "mirthful",
    },
    "Tristesse": {
        "sad", "sadly", "sadness", "sadden", "saddened", "saddening",
        "sorrow", "sorrowful", "sorrowfully", "sorrowing",
        "unhappy", "unhappily", "unhappiness",
        "grief", "grieve", "grieving", "grieved", "grievous",
        "mourn", "mourning", "mournful", "mournfully",
        "heartbroken", "heartbreak", "heavyhearted", "downhearted", "woe", "woeful",
    },
    "Peur": {
        "fear", "fearful", "fearfully", "fearfulness", "fearing", "feared",
        "afraid", "scared", "scare", "scary", "scaring",
        "fright", "frighten", "frightened", "frightening", "frightful",
        "dread", "dreadful", "dreading", "alarm", "alarmed", "alarming",
        "apprehension", "apprehensive", "trepidation", "timid", "timidity",
    },
    "Courage": {
        "courage", "courageous", "courageously", "courageousness",
        "brave", "bravely", "bravery", "braving",
        "bold", "boldly", "boldness",
        "fearless", "fearlessly", "fearlessness",
        "audacious", "audacity", "valiant", "valiantly", "valor", "valour",
        "intrepid", "intrepidity", "plucky", "pluck", "stouthearted",
        "dauntless", "dauntlessly", "daring", "gallant", "gallantry", "mettle",
    },
    "Colère": {
        "anger", "angry", "angrily", "angered", "angering",
        "mad", "madly", "madden", "maddened", "maddening",
        "irate", "ire", "wrath", "wrathful", "wrathfully",
        "furious", "furiously", "fury", "enrage", "enraged", "enraging",
        "livid", "outrage", "outraged", "outrageous",
        "indignant", "indignation", "incensed", "infuriate", "infuriated", "infuriating",
        "vex", "vexed", "vexation", "cross", "choleric",
    },
    "Calme": {
        "calm", "calmly", "calmness", "calmed", "calming",
        "soothe", "soothed", "soothing", "soothingly",
        "tranquil", "tranquilly", "tranquility", "tranquillity", "tranquilize",
        "peaceful", "peacefully", "peacefulness",
        "relieved", "relief", "relieve",
        "appease", "appeased", "appeasement", "placate", "pacify", "assuage",
        "restful", "relax", "relaxed", "relaxing", "relaxation", "unruffled",
        "tranquillize",
    },
    "Désir": {
        "desire", "desired", "desiring", "desirable", "desirous",
        "crave", "craving", "craved", "yearn", "yearning", "yearned",
        "longing", "urge", "eager", "eagerly", "eagerness",
        "lust", "lustful", "covet", "covetous", "covetousness",
        "want", "wanting", "wish", "wishing", "appetite", "ardent", "ardor", "ardour",
        "pine", "pining", "hanker", "hankering", "thirsting",
    },
    "Dégoût": {
        "disgust", "disgusted", "disgusting", "disgustingly",
        "revulsion", "repulsion", "repulse", "repulsed", "repulsive",
        "repugnance", "repugnant", "nausea", "nauseate", "nauseated", "nauseating", "nauseous",
        "loathe", "loathing", "loathsome", "distaste", "distasteful",
        "squeamish", "queasy", "abhor", "abhorrence", "abhorrent", "abominate", "abomination",
        "sickening", "sicken", "revolting", "revolt", "grossed out", "yuck",
    },
}

# Familles lexicales anglaises de neutralité (tous niveaux Z + neutralité affective)
# Chaque entrée mappe terme -> (sous_categorie, centre_ou_pole, couche_z)
EN_NEUTRALITE_EXACT: dict[str, tuple[str, str, str]] = {
    # Z=0 Veille
    "wakefulness": ("centre_Z0_veille", "Point de Veille", "Z0"),
    "wakeful": ("centre_Z0_veille", "Point de Veille", "Z0"),
    "vigilance": ("centre_Z0_veille", "Point de Veille", "Z0"),
    "vigilant": ("centre_Z0_veille", "Point de Veille", "Z0"),
    "alertness": ("centre_Z0_veille", "Point de Veille", "Z0"),
    # Z=1 Surprise (rupture perceptive avant polarisation X/Y)
    "surprise": ("centre_Z1_surprise", "Surprise", "Z1"),
    "surprised": ("centre_Z1_surprise", "Surprise", "Z1"),
    "surprising": ("centre_Z1_surprise", "Surprise", "Z1"),
    "surprisingly": ("centre_Z1_surprise", "Surprise", "Z1"),
    "astonish": ("centre_Z1_surprise", "Surprise", "Z1"),
    "astonished": ("centre_Z1_surprise", "Surprise", "Z1"),
    "astonishing": ("centre_Z1_surprise", "Surprise", "Z1"),
    "astonishment": ("centre_Z1_surprise", "Surprise", "Z1"),
    "astound": ("centre_Z1_surprise", "Surprise", "Z1"),
    "astounded": ("centre_Z1_surprise", "Surprise", "Z1"),
    "astounding": ("centre_Z1_surprise", "Surprise", "Z1"),
    "startle": ("centre_Z1_surprise", "Surprise", "Z1"),
    "startled": ("centre_Z1_surprise", "Surprise", "Z1"),
    "startling": ("centre_Z1_surprise", "Surprise", "Z1"),
    "stunned": ("centre_Z1_surprise", "Surprise", "Z1"),
    "flabbergasted": ("centre_Z1_surprise", "Surprise", "Z1"),
    "dumbfounded": ("centre_Z1_surprise", "Surprise", "Z1"),
    "nonplussed": ("centre_Z1_surprise", "Surprise", "Z1"),
    "perplexed": ("centre_Z1_surprise", "Surprise", "Z1"),
    "perplexity": ("centre_Z1_surprise", "Surprise", "Z1"),
    "agape": ("centre_Z1_surprise", "Surprise", "Z1"),
    "speechless": ("centre_Z1_surprise", "Surprise", "Z1"),
    "taken aback": ("centre_Z1_surprise", "Surprise", "Z1"),
    # Z=2 Anticipation
    "anticipation": ("centre_Z2_anticipation", "Anticipation", "Z2"),
    "anticipate": ("centre_Z2_anticipation", "Anticipation", "Z2"),
    "anticipating": ("centre_Z2_anticipation", "Anticipation", "Z2"),
    "anticipatory": ("centre_Z2_anticipation", "Anticipation", "Z2"),
    "expectancy": ("centre_Z2_anticipation", "Anticipation", "Z2"),
    "expectant": ("centre_Z2_anticipation", "Anticipation", "Z2"),
    "expectation": ("centre_Z2_anticipation", "Anticipation", "Z2"),
    # Z=3 Émoi (émotion suspendue sans polarisation)
    "stirred": ("centre_Z3_emoi", "Émoi", "Z3"),
    "moved": ("centre_Z3_emoi", "Émoi", "Z3"),
    # Z=4 Réserve
    "reserve": ("centre_Z4_reserve", "Réserve", "Z4"),
    "reserved": ("centre_Z4_reserve", "Réserve", "Z4"),
    "restraint": ("centre_Z4_reserve", "Réserve", "Z4"),
    "reticent": ("centre_Z4_reserve", "Réserve", "Z4"),
    "reticence": ("centre_Z4_reserve", "Réserve", "Z4"),
    "circumspect": ("centre_Z4_reserve", "Réserve", "Z4"),
    "circumspection": ("centre_Z4_reserve", "Réserve", "Z4"),
    "composed": ("centre_Z4_reserve", "Réserve", "Z4"),
    "composure": ("centre_Z4_reserve", "Réserve", "Z4"),
    "guarded": ("centre_Z4_reserve", "Réserve", "Z4"),
    # Z=5 Recul / Détachement neutre
    "aloof": ("centre_Z5_recul", "Recul", "Z5"),
    "aloofness": ("centre_Z5_recul", "Recul", "Z5"),
    "dispassionate": ("centre_Z5_recul", "Recul", "Z5"),
    "dispassionately": ("centre_Z5_recul", "Recul", "Z5"),
    "uninvolved": ("centre_Z5_recul", "Recul", "Z5"),
    "objective": ("centre_Z5_recul", "Recul", "Z5"),
    "objectivity": ("centre_Z5_recul", "Recul", "Z5"),
    "step back": ("centre_Z5_recul", "Recul", "Z5"),
    "standoffish": ("centre_Z5_recul", "Recul", "Z5"),
    # Z=6 Saisissement
    "transfixed": ("centre_Z6_saisissement", "Saisissement", "Z6"),
    "riveted": ("centre_Z6_saisissement", "Saisissement", "Z6"),
    # Z=7 Suspension
    "suspension": ("centre_Z7_suspension", "Suspension", "Z7"),
    "suspense": ("centre_Z7_suspension", "Suspension", "Z7"),
    "abeyance": ("centre_Z7_suspension", "Suspension", "Z7"),
    # Neutralité affective pure / Indifférence / Équanimité / Impassibilité
    "neutral": ("neutralite_affective_pure", "", "Z0_Z7"),
    "neutrality": ("neutralite_affective_pure", "", "Z0_Z7"),
    "neutrally": ("neutralite_affective_pure", "", "Z0_Z7"),
    "indifferent": ("neutralite_indifference", "", "Z0_Z7"),
    "indifferently": ("neutralite_indifference", "", "Z0_Z7"),
    "indifference": ("neutralite_indifference", "", "Z0_Z7"),
    "impassive": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "impassively": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "impassivity": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "equanimity": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "equanimous": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "ataraxia": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "unmoved": ("neutralite_indifference", "", "Z0_Z7"),
    "unconcerned": ("neutralite_indifference", "", "Z0_Z7"),
    "unconcern": ("neutralite_indifference", "", "Z0_Z7"),
    "unperturbed": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "unaffected": ("neutralite_indifference", "", "Z0_Z7"),
    "unemotional": ("neutralite_affective_pure", "", "Z0_Z7"),
    "unemotionally": ("neutralite_affective_pure", "", "Z0_Z7"),
    "emotionless": ("neutralite_affective_pure", "", "Z0_Z7"),
    "passionless": ("neutralite_affective_pure", "", "Z0_Z7"),
    "unfeeling": ("neutralite_indifference", "", "Z0_Z7"),
    "insensible": ("neutralite_indifference", "", "Z0_Z7"),
    "numb": ("neutralite_affective_pure", "", "Z0_Z7"),
    "numbness": ("neutralite_affective_pure", "", "Z0_Z7"),
    "phlegmatic": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "stolid": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "stolidity": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "nonchalant": ("neutralite_indifference", "", "Z0_Z7"),
    "nonchalance": ("neutralite_indifference", "", "Z0_Z7"),
    "nonchalantly": ("neutralite_indifference", "", "Z0_Z7"),
    "blase": ("neutralite_indifference", "", "Z0_Z7"),
    "deadpan": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "poker-faced": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "even-tempered": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "imperturbable": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "unflappable": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "stoic": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "stoical": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "stoicism": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "disinterested": ("neutralite_indifference", "", "Z0_Z7"),
    "disinterestedness": ("neutralite_indifference", "", "Z0_Z7"),
    "uninterested": ("neutralite_indifference", "", "Z0_Z7"),
    "uncaring": ("neutralite_indifference", "", "Z0_Z7"),
    "lukewarm": ("neutralite_indifference", "", "Z0_Z7"),
    "tepid": ("neutralite_indifference", "", "Z0_Z7"),
    "matter-of-fact": ("neutralite_affective_pure", "", "Z0_Z7"),
    "unbothered": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "unfazed": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "unflustered": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "sangfroid": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "coolness": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
    "zen": ("neutralite_equanimite_impassibilite", "", "Z0_Z7"),
}

EN_AUDIT_CONCRETE_BLOCKLIST: set[str] = {
    "affinity", "attraction", "bond", "goodwill", "insurance",
    "patient", "pisser", "radiance", "securer", "spook",
    "strain", "suspect", "sweet", "sweetheart", "treasure",
}

# Faux-amis / mots non-affectifs exclus de l'Ensemble 3 pour NRC-VAD
EN_FALSE_FRIEND_EXCLUSIONS: set[str] = {
    "start", "beginning", "warm", "warmth", "spirit", "sure", "certain",
    "care", "justice", "injustice", "long", "ego", "jar", "boot", "nurse",
    "bear", "screw", "match", "bed", "chill", "crazy", "free", "thirst",
    "drunk", "drunkenness", "intoxicate", "repletion", "hardship", "incredible",
    "subjugation", "faintness", "affect",  # affect = terme méta/classifieur générique
    # Faux positifs WordNet reclassés proprement en 4_RESTANT_NON_CLASSE
    "american dream", "ask for", "compatibility", "despite", "eat on",
    "elicit", "evoke", "grizzled", "hit home", "hold over", "humanize",
    "leaning", "preferred", "propensity", "ragged", "sadomasochism",
    "stab", "sweet tooth", "undertow", "unmanned", "warpath",
}

# Termes anglais explicitement routés vers HUMEUR (apathy, melancholy, etc.)
EN_HUMEUR_SEEDS: set[str] = {
    "mood", "moody", "moodiness", "apathy", "apathetic", "listless", "listlessness",
    "melancholy", "melancholic", "blues", "gloom", "gloomy", "gloominess",
    "morose", "moroseness", "sullen", "sullenness", "glum", "glumness",
    "bleak", "bleakness", "dismal", "dreary", "somber", "sombre",
    "cheerless", "dejected", "dejection", "despondent", "despondency",
    "depressed", "depression", "depressive", "despair", "hopeless", "hopelessness",
    "jovial", "joviality", "buoyant", "buoyancy", "upbeat", "jaunty",
    "euphoria", "euphoric", "elation", "elated", "bliss", "blissful", "serenity", "serene",
    "peace of mind", "contented", "contentment", "jaded", "weariness", "weary",
    "languor", "languid", "lethargy", "lethargic", "ennui", "malaise",
    "grumpy", "grouchy", "cranky", "irritable", "testy", "peevish", "petulant",
    "sour", "bitter", "bitterness", "acrimony", "acrimonious", "cynical", "cynicism",
    "optimism", "optimistic", "pessimism", "pessimistic", "brooding", "pensive",
    "wistful", "wistfulness", "forlorn", "disconsolate", "doldrums",
}

# Termes anglais explicitement routés vers SENTIMENT
EN_SENTIMENT_SEEDS: set[str] = {
    "love", "loving", "adore", "adoration", "affection", "affectionate",
    "fondness", "fond", "tenderness", "tender", "devotion", "devoted",
    "hate", "hatred", "detest", "detestation", "animosity", "hostility", "hostile",
    "enmity", "malice", "malicious", "spite", "spiteful", "rancor", "rancour",
    "resent", "resentment", "resentful", "grudge", "vindictive",
    "admire", "admiration", "admiring", "respect", "esteem", "reverence", "awe",
    "contempt", "contemptuous", "scorn", "scornful", "disdain", "disdainful", "despise",
    "envy", "envious", "jealous", "jealousy", "covet",
    "pride", "proud", "arrogance", "arrogant", "vanity", "hubris",
    "shame", "ashamed", "humiliation", "humiliated", "guilt", "guilty", "remorse", "remorseful",
    "regret", "regretful", "nostalgia", "nostalgic", "homesick", "homesickness",
    "gratitude", "grateful", "thankful", "thankfulness", "appreciation",
    "compassion", "compassionate", "pity", "sympathy", "sympathetic", "empathy", "empathetic",
    "trust", "trusting", "distrust", "mistrust", "suspicion", "suspicious",
    "hope", "hopeful", "faith", "doubt", "doubtful", "skepticism", "scepticism",
    "aversion", "antipathy", "repugnance", "loyalty", "loyal", "betrayal",
    "infatuation", "crush", "passion", "passionate", "compassion", "resignation", "resigned",
}

# Lexnames concrets WordNet servant de barrière anti-objets concrets
CONCRETE_LEXNAMES: set[str] = {
    "noun.artifact",
    "noun.animal",
    "noun.plant",
    "noun.food",
    "noun.body",
    "noun.substance",
    "noun.object",
    "noun.location",
    "noun.person",
    "noun.quantity",
    "noun.time",
    "noun.group",
    "noun.possession",
    "noun.shape",
    "noun.phenomenon",
}

# Audit non-affectif -> sous-catégorie explicite dans 4_RESTANT_NON_CLASSE
AUDIT_NON_AFFECT_SUBCAT: dict[str, str] = {
    "QUALITE_MORALE_SOCIALE": "nrc_qualite_morale_ou_sociale",
    "QUALITE_OBJET_SITUATION": "nrc_qualite_objet_ou_situation",
    "TRAIT_COGNITIF": "nrc_trait_cognitif_non_affectif",
    "ACTION_COMPORTEMENT": "nrc_action_ou_comportement",
    "ETAT_PHYSIOLOGIQUE": "nrc_etat_physiologique",
    "AUTRE": "nrc_autre_audite_non_affectif",
}


@lru_cache(maxsize=1)
def _build_wordnet_neutrality_expansion() -> dict[str, tuple[str, str, str]]:
    """Expansion contrôlée aux synonymes WordNet directs des synsets de neutralité."""
    expanded: dict[str, tuple[str, str, str]] = {}
    try:
        from nltk.corpus import wordnet as wn
    except Exception:
        return expanded

    # Synsets de référence stricts pour la neutralité (pas d'émotion polarisée, pas de 'calm')
    seed_synsets: list[tuple[str, str, str, str]] = [
        ("neutrality.n.01", "neutralite_affective_pure", "", "Z0_Z7"),
        ("indifference.n.01", "neutralite_indifference", "", "Z0_Z7"),
        ("indifference.n.02", "neutralite_indifference", "", "Z0_Z7"),
        ("indifferent.a.01", "neutralite_indifference", "", "Z0_Z7"),
        ("impassivity.n.01", "neutralite_equanimite_impassibilite", "", "Z0_Z7"),
        ("impassive.s.01", "neutralite_equanimite_impassibilite", "", "Z0_Z7"),
        ("equanimity.n.01", "neutralite_equanimite_impassibilite", "", "Z0_Z7"),
        ("unemotional.a.01", "neutralite_affective_pure", "", "Z0_Z7"),
        ("detached.s.03", "centre_Z5_recul", "Recul", "Z5"),
        ("surprise.n.01", "centre_Z1_surprise", "Surprise", "Z1"),
        ("anticipation.n.01", "centre_Z2_anticipation", "Anticipation", "Z2"),
    ]
    blocked = {"apathy", "apathetic", "listless", "calm", "cool", "cold", "dead", "blank", "flat", "dull", "detachment", "detached", "poise", "poised"}
    for syn_name, sub, centre, z in seed_synsets:
        try:
            syn = wn.synset(syn_name)
        except Exception:
            continue
        for lemma in syn.lemmas():
            w = lemma.name().replace("_", " ").lower()
            if w in blocked or w in EN_HUMEUR_SEEDS or w in EN_SENTIMENT_SEEDS:
                continue
            # Vérifie que le mot n'est pas d'abord un objet concret
            syns = wn.synsets(lemma.name())
            if syns and syns[0].lexname() in CONCRETE_LEXNAMES:
                continue
            expanded.setdefault(w, (sub, centre, z))
    return expanded


@lru_cache(maxsize=1)
def _build_en_pole_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for pole, words in EN_POLE_LEXICON.items():
        for w in words:
            lookup[w.lower()] = pole
    return lookup


@lru_cache(maxsize=1)
def _get_all_wn_lemmas() -> set[str]:
    try:
        from nltk.corpus import wordnet as wn
        return set(wn.all_lemma_names())
    except Exception:
        return set()


def _infer_wn_esh_from_synsets(term: str) -> str | None:
    """
    Infère ('EMOTION'|'SENTIMENT'|'HUMEUR') depuis WordNet si et seulement si
    le premier synset est noun.feeling ou verb.emotion sans sens concret dominant.
    """
    wn_key = term.replace(" ", "_")
    all_lemmas = _get_all_wn_lemmas()
    if not all_lemmas or wn_key not in all_lemmas:
        return None
    try:
        from nltk.corpus import wordnet as wn
    except Exception:
        return None

    syns = wn.synsets(wn_key)
    if not syns:
        return None
    if syns[0].lexname() not in ("noun.feeling", "verb.emotion"):
        return None
    # Barrière anti-objets concrets dans les 2 premiers synsets
    for s in syns[:2]:
        if s.lexname() in CONCRETE_LEXNAMES:
            return None

    # Inspection de la chaîne d'hypernymes du premier synset
    humeur_anchors = {"mood.n.01", "depression.n.01", "melancholy.n.01", "apathy.n.01", "euphoria.n.01", "gloom.n.01", "despondency.n.01"}
    sentiment_anchors = {
        "sentiment.n.01", "love.n.01", "hate.n.01", "admiration.n.01", "contempt.n.01",
        "envy.n.01", "jealousy.n.01", "pride.n.01", "shame.n.01", "guilt.n.01",
        "gratitude.n.01", "resentment.n.01", "compassion.n.01", "pity.n.01",
        "trust.n.01", "doubt.n.01", "hope.n.01", "regret.n.01", "nostalgia.n.01",
        "affection.n.01", "hostility.n.01", "aversion.n.01", "remorse.n.01",
    }

    visited = set()
    queue = [syns[0]]
    while queue:
        cur = queue.pop(0)
        if cur.name() in visited:
            continue
        visited.add(cur.name())
        if cur.name() in humeur_anchors:
            return "HUMEUR"
        if cur.name() in sentiment_anchors:
            return "SENTIMENT"
        queue.extend(cur.hypernyms())

    return "EMOTION"


def classify_english_term(
    term_norm: str,
    audit_info: dict[str, str] | None = None,
) -> ClassificationResult:
    """Classe de façon déterministe un terme anglais issu de NRC-VAD v2.1."""
    en_pole_lookup = _build_en_pole_lookup()

    # Priorité 1 : 8 pôles du moteur prédictif (Z = 2)
    if term_norm in en_pole_lookup:
        pole = en_pole_lookup[term_norm]
        return ClassificationResult(ENSEMBLE_1_MOTEUR, pole, pole, "Z2", "en_pole_moteur_lexicon")

    # Retrait explicite de homéostasie de Neutralité -> Restant physiologique
    if term_norm in {"homeostasis", "homeostatic"}:
        return ClassificationResult(
            ENSEMBLE_4_RESTANT,
            "nrc_etat_physiologique",
            "",
            "",
            "en_homeostasis_physiologique",
        )

    # Priorité 2 : Neutralité (tout Z + neutralité affective pure)
    if term_norm in EN_NEUTRALITE_EXACT:
        sub, centre, z = EN_NEUTRALITE_EXACT[term_norm]
        return ClassificationResult(ENSEMBLE_2_NEUTRALITE, sub, centre, z, "en_neutralite_exact")

    wn_neut = _build_wordnet_neutrality_expansion()
    if term_norm in wn_neut and term_norm not in EN_FALSE_FRIEND_EXCLUSIONS:
        sub, centre, z = wn_neut[term_norm]
        return ClassificationResult(ENSEMBLE_2_NEUTRALITE, sub, centre, z, "en_neutralite_wordnet")

    # Exclusions explicites de faux-amis polysémiques avant l'Ensemble 3
    if term_norm in EN_FALSE_FRIEND_EXCLUSIONS:
        return ClassificationResult(
            ENSEMBLE_4_RESTANT,
            "nrc_faux_ami_ou_terme_polysemique_exclu",
            "",
            "",
            "en_false_friend_exclusion",
        )

    # Priorité 3 : Émotion / Sentiment / Humeur
    if term_norm == "poise":
        return ClassificationResult(ENSEMBLE_3_ESH, "EMOTION", "", "Z3", "en_aplomb_controlateral_inverse")
    if term_norm in EN_HUMEUR_SEEDS:
        return ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", "Z5", "en_humeur_seed")
    if term_norm in EN_SENTIMENT_SEEDS:
        return ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", "en_sentiment_seed")

    # 3a. Audit local nrc_affect_audit.tsv si disponible
    if audit_info is not None:
        aff = audit_info.get("affectif", "0")
        cat = audit_info.get("categorie", "")
        z_str = audit_info.get("z_cible", "")
        if aff == "1":
            # Garde-fou anti-noms concrets
            if term_norm in EN_AUDIT_CONCRETE_BLOCKLIST:
                return ClassificationResult(
                    ENSEMBLE_4_RESTANT,
                    "nrc_nom_concret_filtre",
                    "",
                    "",
                    "en_audit_concrete_guard",
                )
            try:
                wn_key = term_norm.replace(" ", "_")
                if wn_key in _get_all_wn_lemmas():
                    from nltk.corpus import wordnet as wn
                    syns = wn.synsets(wn_key)
                    if syns and all(s.pos() == "n" for s in syns) and syns[0].lexname() in CONCRETE_LEXNAMES:
                        return ClassificationResult(
                            ENSEMBLE_4_RESTANT,
                            "nrc_nom_concret_filtre",
                            "",
                            "",
                            "en_audit_concrete_guard",
                        )
            except Exception:
                pass

            if cat in ("EMOTION", "SENTIMENT", "HUMEUR"):
                z_map = {"EMOTION": "Z3", "SENTIMENT": "Z4", "HUMEUR": "Z5"}
                return ClassificationResult(ENSEMBLE_3_ESH, cat, "", z_map[cat], f"en_audit_direct_{cat}")

            # DISPOSITION_AFFECTIVE / ETAT_AFFECTIF / INDUCTION_AFFECTIVE -> départage
            wn_cat = _infer_wn_esh_from_synsets(term_norm)
            if wn_cat is not None:
                z_map = {"EMOTION": "Z3", "SENTIMENT": "Z4", "HUMEUR": "Z5"}
                return ClassificationResult(ENSEMBLE_3_ESH, wn_cat, "", z_map[wn_cat], f"en_audit_plus_wn_{cat}")

            try:
                z_num = int(float(z_str)) if z_str else 3
            except ValueError:
                z_num = 3
            if z_num >= 5:
                return ClassificationResult(ENSEMBLE_3_ESH, "HUMEUR", "", f"Z{min(z_num, 7)}", f"en_audit_z_{cat}")
            if z_num == 4:
                return ClassificationResult(ENSEMBLE_3_ESH, "SENTIMENT", "", "Z4", f"en_audit_z_{cat}")
            return ClassificationResult(ENSEMBLE_3_ESH, "EMOTION", "", f"Z{max(z_num, 2)}", f"en_audit_z_{cat}")

        # Audit explicitement non affectif (affectif == '0')
        wn_fallback = _infer_wn_esh_from_synsets(term_norm)
        if wn_fallback is not None and cat not in ("QUALITE_MORALE_SOCIALE", "ETAT_PHYSIOLOGIQUE", "ACTION_COMPORTEMENT"):
            z_map = {"EMOTION": "Z3", "SENTIMENT": "Z4", "HUMEUR": "Z5"}
            return ClassificationResult(ENSEMBLE_3_ESH, wn_fallback, "", z_map[wn_fallback], "en_wn_primary_recovery")

        sub_rest = AUDIT_NON_AFFECT_SUBCAT.get(cat, "nrc_autre_audite_non_affectif")
        return ClassificationResult(ENSEMBLE_4_RESTANT, sub_rest, "", "", f"en_audit_non_affectif_{cat}")

    # 3b. Repli WordNet pur (si absent de l'audit ou fichier d'audit absent)
    wn_cat = _infer_wn_esh_from_synsets(term_norm)
    if wn_cat is not None:
        z_map = {"EMOTION": "Z3", "SENTIMENT": "Z4", "HUMEUR": "Z5"}
        return ClassificationResult(ENSEMBLE_3_ESH, wn_cat, "", z_map[wn_cat], "en_wn_primary_synset")

    # Priorité 4 : Tout le reste -> 4_RESTANT_NON_CLASSE
    return ClassificationResult(
        ENSEMBLE_4_RESTANT,
        "nrc_lexique_general_non_affectif",
        "",
        "",
        "en_general_non_affectif",
    )
