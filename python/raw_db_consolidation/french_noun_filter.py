# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Filtrage grammatical déterministe pour ne conserver que les noms communs
(simples et noms composés lexicaux à trait d'union) dans les sorties
consolidées de CARTOGRAFFECT.
"""

from __future__ import annotations

from functools import lru_cache
from nltk.corpus import wordnet as wn

# 20 noms communs composés lexicaux à trait d'union autorisés
FR_HYPHENATED_COMMON_NOUNS: frozenset[str] = frozenset(
    {
        "amour-passion",
        "amour-propre",
        "bien-être",
        "cerf-volant",
        "crève-cœur",
        "grille-pain",
        "haut-le-cœur",
        "mal-être",
        "non-conformisme",
        "non-sens",
        "non-être",
        "pull-over",
        "ras-le-bol",
        "sang-froid",
        "sans-gêne",
        "sex-appeal",
        "souffre-douleur",
        "sous-estimation",
        "toute-puissance",
        "yo-yo",
    }
)

# Noms communs avérés dont les signaux WordNet EN ou DIMA multi-POS sont ambigus
FR_TRUE_NOUN_ALLOWLIST: frozenset[str] = frozenset(
    {
        # Affectifs multi-POS DIMA (non-HumAffect)
        "calme",
        "chagrin",
        "repentir",
        # Noms de personnes authentiques DIMA (HumAffect dans Ensemble 4)
        "admirateur",
        "adorateur",
        "amant",
        "amateur",
        "ami",
        "camarade",
        "chieur",
        "contempteur",
        "copain",
        "emmerdeur",
        "empoisonneur",
        "ennemi",
        "enquiquineur",
        "ensorceleur",
        "envoûteur",
        "fan",
        "favori",
        "gêneur",
        "idole",
        "jouisseur",
        "maîtresse",
        "pote",
        "raciste",
        # Noms traduits FR dont la source EN WordNet n'a pas 'n' en synset primaire
        "apogée",
        "attente",
        "bravoure",
        "confort",
        "corvée",
        "couronnement",
        "délire",
        "désintéressement",
        "flegme",
        "homéostasie",
        "initiative",
        "intrépidité",
        "lamentation",
        "montée",
        "neutralité",
        "percée",
        "perspective",
        "pénibilité",
        "remord",
        "retenue",
        "rupture",
        "équanimité",
        # Noms concrets FANCat dont la glose EN comporte une coquille ou plusieurs mots
        "abonné",
        "biberon",
        "cahier",
        "cake",
        "cintre",
        "classeur",
        "crèche",
        "estimation",
        "frite",
        "fève",
        "meuble",
        "pelle",
        "pelote",
        "puzzle",
        "saucisson",
        "stop",
        "tartine",
        "tendance",
        "tirelire",
        "tondeuse",
        "torchon",
        "éclair",
    }
)

# Exclusions explicites d'adjectifs, participes, verbes, adverbes, numéraux, etc.
FR_NON_NOUN_EXCLUSIONS: frozenset[str] = frozenset(
    {
        # Adjectifs multi-POS DIMA non-HumAffect
        "croyant",
        "impudent",
        # Participes/adjectifs substantivés DIMA (HumAffect uniquement)
        "affligé",
        "angoissé",
        "chéri",
        "complexé",
        "déprimé",
        "déçu",
        "frustré",
        "indigné",
        "nerveux",
        "paniquard",
        "repenti",
        "révolté",
        "tourmenté",
        # Non-noms FANCat audités
        "absent",
        "abstrait",
        "acide",
        "agréable",
        "amer",
        "ancien",
        "ardu",
        "autre",
        "beau",
        "bien",
        "certain",
        "chaud",
        "clair",
        "classique",
        "catholique",
        "court",
        "creux",
        "doux",
        "douze",
        "dur",
        "délicat",
        "désagréable",
        "fainéant",
        "fort",
        "français",
        "féminine",
        "féroce",
        "gauche",
        "grand",
        "hier",
        "indien",
        "jaune",
        "joli",
        "laid",
        "large",
        "lent",
        "lisse",
        "long",
        "longue",
        "lourd",
        "léger",
        "mal",
        "moelleux",
        "moyen",
        "neutre",
        "noir",
        "obscur",
        "onze",
        "paresseux",
        "petit",
        "profond",
        "propre",
        "présent",
        "pur",
        "quatre",
        "quinze",
        "rapide",
        "riche",
        "rien",
        "ronde",
        "rouge",
        "rugueux",
        "sale",
        "seize",
        "seul",
        "sombre",
        "sûre",
        "tranquille",
        "trente",
        "uni",
        "vaste",
        "vert",
        "vieux",
        "vingt",
        "vrai",
        "vénéneux",
        "économique",
        "étroit",
        # Non-noms traduits EN -> FR avec synset 'n' secondaire dans WordNet
        "abattu",
        "abstinent",
        "alerte",
        "anticonformiste",
        "anticipatoire",
        "apparenté",
        "approbateur",
        "assuré",
        "belligérant",
        "beurk",
        "bienvenu",
        "blessé",
        "bouder",
        "brûlant",
        "calculateur",
        "chatouiller",
        "chicanier",
        "compréhensif",
        "conformiste",
        "conservateur",
        "constant",
        "contemplatif",
        "cool",
        "coopératif",
        "couver",
        "critiqueur",
        "damné",
        "digne",
        "disposé",
        "dominant",
        "drôle",
        "débauché",
        "déconcerté",
        "défaillant",
        "défensif",
        "démonstratif",
        "désemparé",
        "désespéré",
        "désinvolte",
        "dévotionnel",
        "empester",
        "enlacer",
        "entraver",
        "extraverti",
        "extrémiste",
        "faiblissant",
        "familier",
        "ferme",
        "fidèle",
        "flétrir",
        "formel",
        "franc",
        "frissonnant",
        "frissonner",
        "froid",
        "frémissant",
        "généreux",
        "guindé",
        "hardi",
        "harmonique",
        "humanitaire",
        "hypocondriaque",
        "hystérique",
        "hâve",
        "héroïque",
        "hésitant",
        "ignoble",
        "impartial",
        "impitoyable",
        "impressionner",
        "inaccessible",
        "incurable",
        "indiscret",
        "individualiste",
        "indépendant",
        "innocent",
        "insignifiant",
        "insurgé",
        "intelligent",
        "intensif",
        "interrogateur",
        "intransigeant",
        "intrépide",
        "invalide",
        "invariable",
        "juste",
        "loyal",
        "malade",
        "malchanceux",
        "malfaisant",
        "malgré",
        "martial",
        "maudire",
        "mesquin",
        "militant",
        "modéré",
        "monotone",
        "méchant",
        "méditer",
        "naturel",
        "noble",
        "normal",
        "notable",
        "négatif",
        "névrosé",
        "objectif",
        "obsessif",
        "oisif",
        "paranoïaque",
        "partial",
        "passif",
        "patient",
        "positif",
        "possessif",
        "prodigue",
        "prompt",
        "pétillant",
        "radieux",
        "railleur",
        "reclus",
        "robuste",
        "romantique",
        "ruminer",
        "réciproque",
        "révolutionnaire",
        "sauvage",
        "sectaire",
        "sexiste",
        "solitaire",
        "sot",
        "souffrant",
        "sournois",
        "souverain",
        "spectaculaire",
        "stoïque",
        "stupide",
        "superbe",
        "supérieur",
        "surpris",
        "taquin",
        "tendu",
        "terne",
        "tiède",
        "traditionaliste",
        "téméraire",
        "vaincu",
        "zen",
        "zut",
        "étouffant",
    }
)

_STRONG_FR_NOUN_SUFFIXES: tuple[str, ...] = (
    "tion",
    "sion",
    "ité",
    "té",
    "isme",
    "ance",
    "ence",
    "esse",
    "itude",
    "rie",
    "phobie",
    "manie",
    "logie",
    "ment",
)

_NOMINAL_ENDINGS_OVER_VERB_SUFFIX: tuple[str, ...] = (
    "ier",
    "ère",
    "aire",
    "oire",
    "ure",
    "tre",
    "bre",
    "dre",
    "fre",
    "gre",
    "pre",
    "vre",
    "eur",
)

_VERB_INF_SUFFIXES: tuple[str, ...] = ("er", "ir", "oir", "re")

_ADJ_PARTICIPLE_SUFFIXES: tuple[str, ...] = (
    "é",
    "ée",
    "ant",
    "ent",
    "eux",
    "euse",
    "if",
    "ive",
    "ique",
    "able",
    "ible",
    "al",
    "el",
)


@lru_cache(maxsize=65536)
def _wn_pos_profile(en_term: str) -> tuple[str, tuple[str, ...]]:
    """Retourne `(primary_pos, all_sorted_pos)` dans WordNet pour un terme EN."""
    cleaned = (en_term or "").strip().lower().replace(" ", "_")
    if not cleaned:
        return "", ()
    syns = wn.synsets(cleaned)
    if not syns:
        return "", ()
    return syns[0].pos(), tuple(sorted({s.pos() for s in syns}))


def _has_strong_noun_suffix(term: str, has_adv_source: bool) -> bool:
    if not term.endswith(_STRONG_FR_NOUN_SUFFIXES):
        return False
    if term.endswith("ment") and has_adv_source:
        return False
    return True


def _looks_like_french_verb_infinitive(term: str) -> bool:
    if not term.endswith(_VERB_INF_SUFFIXES):
        return False
    if term.endswith(_NOMINAL_ENDINGS_OVER_VERB_SUFFIX):
        return False
    return True


def _looks_like_french_adj_or_participle(term: str, has_adv_source: bool) -> bool:
    if _has_strong_noun_suffix(term, has_adv_source):
        return False
    if term.endswith("cent"):
        return False
    return term.endswith(_ADJ_PARTICIPLE_SUFFIXES)


def classify_french_common_noun(
    terme_fr_norm: str,
    dima_pos_set: set[str],
    dima_nom_types: set[str],
    has_fancat: bool,
    fancat_en_norm: str,
    en_sources: list[str],
) -> tuple[bool, str]:
    """
    Détermine de manière déterministe si `terme_fr_norm` est un nom commun français.
    Retourne `(est_nom_commun, regle_ou_motif_exclusion)`.
    """
    term = (terme_fr_norm or "").strip().lower()
    if not term:
        return False, "terme_vide"
    if " " in term:
        return False, "expression_multi_mots"
    if "'" in term or "\u2019" in term:
        return False, "expression_apostrophe_ou_verbe_pronominal"
    if "-" in term:
        if term in FR_HYPHENATED_COMMON_NOUNS:
            return True, "nom_compose_trait_union"
        return False, "compose_non_nom_commun"

    if term in FR_NON_NOUN_EXCLUSIONS:
        return False, "exclusion_non_nom_curee"
    if term in FR_TRUE_NOUN_ALLOWLIST:
        return True, "nom_commun_cure"

    if dima_pos_set:
        if "NOM" not in dima_pos_set:
            return False, f"dima_non_nom_{'_'.join(sorted(dima_pos_set)).lower()}"
        if dima_nom_types == {"HumAffect"}:
            return False, "dima_humaffect_adjectif_substantive"
        if len(dima_pos_set) == 1:
            return True, "dima_nom_strict"
        return False, "dima_multi_pos_non_nom"

    if has_fancat:
        prim, _ = _wn_pos_profile(fancat_en_norm)
        if prim == "n":
            return True, "fancat_nom_commun"
        return False, "fancat_non_nom"

    primary_pos_set: set[str] = set()
    all_pos_set: set[str] = set()
    for src in en_sources:
        prim, all_pos = _wn_pos_profile(src)
        if prim:
            primary_pos_set.add(prim)
            all_pos_set.update(all_pos)

    has_adv = "r" in all_pos_set
    if term.endswith("ment") and has_adv:
        return False, "adverbe_fr_ment"

    exclusively_noun_en = bool(all_pos_set) and all_pos_set == {"n"}

    if _looks_like_french_verb_infinitive(term) and ("v" in all_pos_set or not exclusively_noun_en):
        return False, "en_traduit_verbe_infinitif"

    if _looks_like_french_adj_or_participle(term, has_adv) and not exclusively_noun_en:
        return False, "en_traduit_adjectif_ou_participe"

    if "n" in primary_pos_set:
        return True, "en_traduit_nom_commun"

    if _has_strong_noun_suffix(term, has_adv) and "n" in all_pos_set:
        return True, "en_traduit_suffixe_nominal_fr"

    return False, "en_traduit_non_nom"


def classify_english_general_common_noun(en_term_norm: str) -> tuple[bool, str]:
    """
    Filtre le lexique général anglais non traduit (`en_non_traduit_lexique_general`)
    pour ne conserver que les noms communs unigrammes WordNet.
    """
    term = (en_term_norm or "").strip().lower()
    if not term:
        return False, "en_vide"
    if " " in term:
        return False, "en_expression_multi_mots"
    if "'" in term or "\u2019" in term:
        return False, "en_apostrophe"
    if not term.replace("-", "").isalpha():
        return False, "en_non_alphabetique"

    prim, all_pos = _wn_pos_profile(term)
    if not prim:
        return False, "en_hors_wordnet"
    if prim != "n":
        return False, f"en_non_nom_{prim}"
    if term.endswith(("ed", "ing")) and "v" in all_pos and all_pos != ("n",):
        return False, "en_participe_verbal"
    return True, "en_wordnet_nom_commun"
