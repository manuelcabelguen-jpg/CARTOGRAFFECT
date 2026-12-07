# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Table curée de traductions EN -> FR et désambiguïsation des ponts multilingues
pour obtenir une couverture française à 100 % sur les Ensembles 1, 2, 3 et 4b
audité de CARTOGRAFFECT.
"""

from __future__ import annotations

import re

# Traductions cliniques et lexicales curées (Ensembles 1, 2, 3, 4b + désambiguïsation des ponts '|')
EN_TO_FR_CURATED: dict[str, str] = {
    # --- Ensemble 1 : Moteur prédictif (Z = 2) ---
    # Calme
    "appeasement": "apaisement",
    "assuage": "apaiser",
    "calmly": "calmement",
    "pacify": "pacifier",
    "peacefully": "paisiblement",
    "quiet": "tranquille",
    "relax": "se détendre",
    "relieve": "soulager",
    "tranquilize": "tranquilliser",
    "tranquillize": "tranquilliser",
    "tranquilly": "tranquillement",
    # Colère
    "angrily": "avec colère",
    "enrage": "rendre furieux",
    "furiously": "furieusement",
    "madly": "follement",
    "outrageous": "outrageant",
    "wrathfully": "avec courroux",
    # Courage
    "boldly": "hardiment",
    "bravely": "bravement",
    "bravery": "bravoure",
    "courageously": "courageusement",
    "dauntlessly": "sans crainte",
    "fearlessly": "sans peur",
    "valiantly": "vaillamment",
    # Dégoût
    "abhorrent": "odieux",
    "disgusting": "dégoûtant",
    "distasteful": "répugnant",
    "revolting": "écœurant",
    "yuck": "beurk",
    # Désir
    "crave": "désirer ardemment",
    "desirable": "désirable",
    "eagerly": "ardemment",
    "pine": "languir",
    # Joie
    "cheerfully": "gaiement",
    "delightful": "délicieux",
    "delightfully": "délicieusement",
    "glad": "content",
    "gladly": "volontiers",
    "happily": "heureusement",
    "joyfully": "joyeusement",
    "joyously": "joyeusement",
    # Peur
    "fear": "peur",
    "fearfully": "craintivement",
    "scary": "effrayant",
    # Tristesse
    "grievous": "douloureux",
    "mournfully": "lugubrement",
    "sadly": "tristement",
    "sorrowfully": "avec chagrin",
    "unhappily": "malheureusement",
    # --- Ensemble 2 : Neutralité (tout niveau Z) ---
    "homeostasis": "homéostasie",
    "homeostatic": "homéostatique",
    "astonish": "étonner",
    "astound": "stupéfier",
    "surprisingly": "étonnamment",
    "taken aback": "pris de court",
    "poise": "aplomb",
    "dispassionately": "sans passion",
    "objective": "objectif",
    "objectivity": "objectivité",
    "separated": "détaché",
    "step back": "prendre du recul",
    "riveted": "cloué sur place",
    "abeyance": "en suspens",
    "suspension": "suspension",
    "neutrally": "de façon neutre",
    "unemotionally": "sans émotion",
    "impassively": "impassiblement",
    "unbothered": "imperturbable",
    "unfazed": "impassible",
    "indifferently": "indifféremment",
    "lukewarm": "tiède",
    "nonchalantly": "nonchalamment",
    "phlegm": "flegme",
    # --- Ensemble 3 : Émotions / Sentiments / Humeurs ---
    "abase": "rabaisser",
    "abash": "confondre",
    "acquired taste": "goût acquis",
    "afflict": "affliger",
    "antagonize": "braquer",
    "arouse": "éveiller",
    "beatify": "béatifier",
    "braced": "raidi",
    "caprice": "caprice",
    "captivate": "captiver",
    "captivating": "captivant",
    "carnality": "sensualité",
    "chafing": "irritation",
    "comfort": "réconfort",
    "conciliate": "concilier",
    "cool it": "se calmer",
    "cool off": "se rafraîchir les idées",
    "cozy up": "se blottir",
    "crack up": "craquer",
    "crush": "béguin",
    "dehumanize": "déshumaniser",
    "deject": "abattre",
    "demean": "avilir",
    "demeaning": "avilissant",
    "depress": "déprimer",
    "depressing": "déprimant",
    "depressive": "dépressif",
    "derange": "déranger",
    "deranged": "dérangé",
    "disconcerting": "déconcertant",
    "disheartening": "décourageant",
    "disordered": "troublé",
    "dispirit": "décourager",
    "displease": "déplaire",
    "dissatisfy": "mécontenter",
    "distress": "détresse",
    "distract": "distraire",
    "distracted": "distrait",
    "disturb": "perturber",
    "disturbing": "perturbant",
    "ease": "aisance",
    "enliven": "animer",
    "enrapture": "ravir",
    "enthrall": "fasciner",
    "hate": "haine",
    "hope": "espoir",
    "hype up": "surexciter",
    "interesting": "intéressant",
    "intimidate": "intimider",
    "intimidating": "intimidant",
    "intoxicating": "enivrant",
    "kindness": "gentillesse",
    "lighten": "alléger",
    "lightness": "légèreté",
    "mercy": "miséricorde",
    "offend": "offenser",
    "oppressiveness": "caractère oppressant",
    "overwhelming": "accablant",
    "pester": "harceler",
    "quietness": "quiétude",
    "ravishment": "ravissement",
    "remorse": "remords",
    "resigned": "résigné",
    "sour": "aigri",
    # Normalisation de pluriels EN -> lemmes singuliers FR canoniques
    "affections": "affection",
    "desires": "désir",
    "fears": "peur",
    "hopes": "espoir",
    "joys": "joie",
    "moods": "humeur",
    "scares": "frayeur",
    "surprises": "surprise",
    "suspicions": "soupçon",
    "troubles": "souci",
    "worries": "souci",
    # --- Ensemble 4b : Termes audités / faux positifs WordNet reclassés ---
    "american dream": "rêve américain",
    "ask for": "demander",
    "beginning": "début",
    "care": "soin",
    "compatibility": "compatibilité",
    "despite": "malgré",
    "dream": "rêve",
    "drive": "entrain",
    "eat on": "manger sur",
    "elicit": "susciter",
    "evoke": "évoquer",
    "fawn": "faon",
    "flexibility": "souplesse",
    "grizzled": "grisonnant",
    "hit home": "frapper juste",
    "hold over": "prolonger",
    "humanize": "humaniser",
    "jar": "bocal",
    "lazy": "paresseux",
    "leaning": "penchant",
    "long": "long",
    "mischief": "malice",
    "play": "jeu",
    "preferred": "préféré",
    "propensity": "propension",
    "ragged": "déguenillé",
    "rest": "repos",
    "row": "querelle",
    "sadomasochism": "sadomasochisme",
    "smooth": "lisse",
    "sound": "son",
    "spirit": "esprit",
    "stab": "poignarder",
    "stability": "stabilité",
    "start": "début",
    "sure": "sûr",
    "sweet tooth": "bec sucré",
    "true": "vrai",
    "undertow": "courant de fond",
    "unmanned": "sans équipage",
    "warm": "chaud",
    "warpath": "sentier de la guerre",
}


def _clean_translation(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if cleaned in {"", "-", "—"}:
        return ""
    # Si jamais un champ contient '|', on ne garde que le premier terme canonique
    if "|" in cleaned:
        cleaned = cleaned.split("|", 1)[0].strip()
    return cleaned.lower()


def resolve_en_to_fr(
    term_norm: str,
    audit_trad_fr: str = "",
    fancat_fr_list: list[str] | None = None,
) -> tuple[str, str]:
    """
    Résout de manière déterministe la traduction française canonique d'un terme anglais.
    Priorité :
      1. Table curée (`EN_TO_FR_CURATED`)
      2. Audit local (`nrc_affect_audit.tsv`)
      3. Pont FANCat (`FANCatdatabaseRevisee.xlsx`)
    Retourne `(terme_fr, source_traduction)`.
    """
    if term_norm in EN_TO_FR_CURATED:
        return EN_TO_FR_CURATED[term_norm], "curated_en_fr"

    aud_clean = _clean_translation(audit_trad_fr)
    if aud_clean:
        return aud_clean, "nrc_affect_audit"

    if fancat_fr_list:
        for cand in fancat_fr_list:
            fc_clean = _clean_translation(cand)
            if fc_clean:
                return fc_clean, "fancat_bridge"

    return "", ""
