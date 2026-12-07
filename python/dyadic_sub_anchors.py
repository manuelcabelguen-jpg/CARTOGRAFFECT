#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Système unifié d'ancres intermédiaires recalibrables sur les strates Z3, Z4 et Z5
(géométrie discrète exacte L1 : |X| + |Y| = 2Z - 2, Base 86 CARTOGRAFFECT).

Unifie les 1 164 satellites de l'atlas équilibré D4 (Z ∈ {3, 4, 5}) en matière
première directe d'ancres intermédiaires assignées aux arêtes L1 [A1, A2] entre
ancres canoniques adjacentes, recalibrables sur les gradients :
  - Axe X — Attente (Révisabilité épistémique) :
      X- (Charge / A-) : modèle interne non révisable
      X+ (Décharge / A+) : modèle interne révisable
  - Axe Y — Contrôle (Régime cinétique, NON valence hédonique) :
      Y+ (Mobilisation / C+) : élan moteur d'approche, déploiement de la puissance d'agir
      Y- (Suspension / C-) : repli de la puissance d'agir, suspension de l'effort moteur
  - Diagonale de congruence : X+Y+ (Double décharge) / X-Y- (Double charge)
  - Diagonale de compensation : X-Y+ (Contrôle primaire) / X+Y- (Contrôle secondaire)

Supporte la propagation symétrique involutive exacte (Ti sur NE/SW, Td sur NW/SE,
r2 sur axes) et la propagation sur l'orbite diédrale D4 complète, sans altérer les
86 ancres canoniques ni introduire aucun doublon lexical.

Support heuristique exploratoire : ne constitue pas un instrument diagnostique.
"""

from __future__ import annotations

from collections import Counter
import csv
import json
import math
from pathlib import Path
from typing import Any, Callable
import unicodedata

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASSINS_JSON = REPO_ROOT / "exports" / "cartograffect_bassins_86.json"
DEFAULT_D4_ATLAS_JSON = REPO_ROOT / "config" / "d4_balanced_atlas.json"
DEFAULT_CLOSURE_JSON = REPO_ROOT / "config" / "antonyms_antagonisms_closure.json"
DEFAULT_PROB_ATLAS_JSON = REPO_ROOT / "config" / "probabilistic_llm_atlas.json"
DEFAULT_K1_MESH_JSON = REPO_ROOT / "config" / "normothymic_mesh_k1.json"
DEFAULT_SET4_CSV = (
    REPO_ROOT
    / "data"
    / "processed"
    / "base86_clinique"
    / "modulateurs_dispositionnels_paires_35.csv"
)
DEFAULT_INTERMEDIATE_OUT_JSON = REPO_ROOT / "config" / "intermediate_anchors_z35.json"
DEFAULT_LEXICAL_AUDIT_OUT_JSON = REPO_ROOT / "reports" / "audit_lexical_noms_communs.json"

SCHEMA_VERSION = "3.0.0"

VALID_ROLES: tuple[str, ...] = ("satellite", "intermediate_anchor")
LEXICAL_AUDIT_FLAGS: tuple[str, ...] = (
    "valid_affective_noun",
    "compound_term",
    "non_affective_candidate",
)

HEURISTIC_DISCLAIMER = (
    "Support heuristique exploratoire d'unification des satellites Z3–Z5 en ancres "
    "intermédiaires L1 recalibrables sur les gradients X/Y (Base 86 CARTOGRAFFECT) — "
    "soumis à validation humaine ; ne constitue pas un instrument diagnostique."
)

# 8 éléments du groupe diédral D4 agissant sur le losange L1 |X| + |Y| = 2Z - 2
D4_OPERATORS: dict[str, tuple[str, Callable[[float, float], tuple[float, float]]]] = {
    "e": ("Identité (x, y)", lambda x, y: (x, y)),
    "sigma_y": ("Symétrie axe Y · Charge↔Décharge (−x, y)", lambda x, y: (-x, y)),
    "sigma_x": ("Symétrie axe X · Mobilisation↔Suspension (x, −y)", lambda x, y: (x, -y)),
    "r2": ("Inversion centrale (−x, −y)", lambda x, y: (-x, -y)),
    "Ti": ("Involutive controlatérale inverse Ti (−y, −x)", lambda x, y: (-y, -x)),
    "Td": ("Involutive controlatérale directe Td (y, x)", lambda x, y: (y, x)),
    "r": ("Rotation +90° (−y, x)", lambda x, y: (-y, x)),
    "r3": ("Rotation −90° (y, −x)", lambda x, y: (y, -x)),
}

# Substantifs non affectifs (cognitifs, cliniques/nosographiques, comportementaux,
# situationnels ou métaphoriques) ne satisfaisant pas le test « éprouver / ressentir de la/du [X] ».
FR_NON_AFFECTIVE_TERM_EXCLUSIONS: dict[str, str] = {
    # Cliniques / nosographiques / somatiques
    "aboulie": "clinique_nosographique_non_ressenti",
    "anesthésie": "somatique_ou_clinique_non_ressenti",
    "anhédonie": "clinique_nosographique_non_ressenti",
    "asthénie": "clinique_nosographique_non_ressenti",
    "dysthymie": "clinique_nosographique_non_ressenti",
    "émoussement": "clinique_descriptif_non_ressenti",
    "neurasthénie": "clinique_nosographique_non_ressenti",
    "tétanie": "somatique_ou_clinique_non_ressenti",
    # Cognitifs / dispositionnels / comportementaux
    "accueil": "comportemental_ou_dispositionnel_non_ressenti",
    "attention": "cognitif_non_ressenti",
    "clairvoyance": "cognitif_non_ressenti",
    "clarté": "cognitif_ou_descriptif_non_ressenti",
    "discernement": "cognitif_non_ressenti",
    "disponibilité": "dispositionnel_non_ressenti",
    "éclairement": "metaphorique_ou_cognitif_non_ressenti",
    "écoute": "comportemental_non_ressenti",
    "exploration": "comportemental_ou_cognitif_non_ressenti",
    "guet": "comportemental_non_ressenti",
    "illumination": "metaphorique_ou_cognitif_non_ressenti",
    "interrogation": "cognitif_non_ressenti",
    "lucidité": "cognitif_non_ressenti",
    "observation": "comportemental_ou_cognitif_non_ressenti",
    "présence": "dispositionnel_ou_cognitif_non_ressenti",
    "réceptivité": "dispositionnel_non_ressenti",
    "sagacité": "cognitif_non_ressenti",
    # Situationnels / techniques / métaphoriques
    "assise": "postural_ou_metaphorique_non_ressenti",
    "décompression": "technique_ou_metaphorique_non_ressenti",
    "désœuvrement": "situationnel_non_ressenti",
    "envol": "metaphorique_non_ressenti",
    "jaillissement": "metaphorique_non_ressenti",
    "oisiveté": "situationnel_non_ressenti",
    "sûreté": "securitaire_ou_dispositionnel_non_ressenti",
}

# ==============================================================================
# Validation lexicale automatique : règle des noms communs simples non combinés
# (implémentation pure Python sans dépendance NLTK pour exécution instantanée)
# ==============================================================================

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

# Participes ou adjectifs lexicalisés employés comme substantifs dans le corpus existant
# (signalés séparément en revue éditoriale dans le rapport d'audit).
FR_LEXICALIZED_PARTICIPLE_OR_ADJ_NOUNS: frozenset[str] = frozenset(
    {
        "allant",
        "complexe",
        "moral",
        "penchant",
        "repentir",
        "retenue",
        "tenue",
    }
)

# Adjectifs, participes non substantivés, verbes à l'infinitif et non-noms connus.
FR_NON_NOUN_EXCLUSIONS: frozenset[str] = frozenset(
    {
        # Adjectifs présents ou susceptibles d'apparaître dans le corpus affectif
        "arbitraire",
        "faible",
        "répulsif",
        # Adjectifs / participes affectifs courants (ex. épithètes d'anciennes locutions)
        "abattu",
        "absent",
        "abstinent",
        "actif",
        "active",
        "affligé",
        "agréable",
        "alerte",
        "amer",
        "angoissé",
        "anticipatoire",
        "anxieuse",
        "anxieux",
        "apparenté",
        "approbateur",
        "ardu",
        "assuré",
        "attentif",
        "attentive",
        "belligérant",
        "bienvenu",
        "blessé",
        "brûlant",
        "calmé",
        "calmée",
        "certain",
        "chaud",
        "chéri",
        "clair",
        "complexé",
        "compréhensif",
        "conformiste",
        "conservateur",
        "constant",
        "contemplatif",
        "contrarié",
        "contrariée",
        "coopératif",
        "craintif",
        "craintive",
        "croyant",
        "curieuse",
        "curieux",
        "damné",
        "débauché",
        "déconcerté",
        "déçu",
        "déçue",
        "défaillant",
        "défensif",
        "délicat",
        "démonstratif",
        "déprimé",
        "désagréable",
        "désemparé",
        "désespéré",
        "désinvolte",
        "désœuvré",
        "désœuvrée",
        "dévotionnel",
        "digne",
        "disponible",
        "disposé",
        "dominant",
        "doux",
        "drôle",
        "dur",
        "ébloui",
        "éblouie",
        "émoussé",
        "émoussée",
        "éteint",
        "éteinte",
        "étouffant",
        "étroit",
        "éveillé",
        "éveillée",
        "exploratoire",
        "extraverti",
        "faiblissant",
        "fainéant",
        "familier",
        "ferme",
        "féroce",
        "fidèle",
        "figé",
        "figée",
        "formel",
        "fort",
        "franc",
        "frémissant",
        "frissonnant",
        "froid",
        "frustré",
        "généreux",
        "grand",
        "guindé",
        "hardi",
        "harmonique",
        "hâve",
        "héroïque",
        "hésitant",
        "heurté",
        "heurtée",
        "hypocondriaque",
        "hystérique",
        "ignoble",
        "impartial",
        "impitoyable",
        "impudent",
        "inaccessible",
        "incurable",
        "indépendant",
        "indigné",
        "indiscret",
        "innocent",
        "insignifiant",
        "insurgé",
        "intelligent",
        "intensif",
        "intransigeant",
        "intrépide",
        "invalide",
        "invariable",
        "joli",
        "joyeuse",
        "joyeux",
        "juste",
        "laid",
        "large",
        "léger",
        "lent",
        "lisse",
        "long",
        "longue",
        "lourd",
        "loyal",
        "malade",
        "malchanceux",
        "malfaisant",
        "martial",
        "méchant",
        "mesquin",
        "militant",
        "modéré",
        "moelleux",
        "monotone",
        "morose",
        "moyen",
        "naturel",
        "navré",
        "navrée",
        "négatif",
        "nerveux",
        "neutre",
        "névrosé",
        "noble",
        "normal",
        "notable",
        "objectif",
        "obscur",
        "obsessif",
        "oisif",
        "ouvert",
        "ouverte",
        "paniquard",
        "paranoïaque",
        "paresseux",
        "partial",
        "passif",
        "passive",
        "patient",
        "pétillant",
        "petit",
        "positif",
        "possessif",
        "présent",
        "présente",
        "prodigue",
        "profond",
        "prompt",
        "propre",
        "pur",
        "radieux",
        "rapide",
        "réceptif",
        "réceptive",
        "réciproque",
        "reclus",
        "relâché",
        "relâchée",
        "repenti",
        "révolté",
        "riche",
        "robuste",
        "romantique",
        "rugueux",
        "sale",
        "sauvage",
        "serein",
        "sereine",
        "seul",
        "solitaire",
        "sombre",
        "sot",
        "souffrant",
        "sourd",
        "sourde",
        "sournois",
        "souverain",
        "spectaculaire",
        "stoïque",
        "stupide",
        "superbe",
        "supérieur",
        "sûr",
        "sûre",
        "surpris",
        "taquin",
        "téméraire",
        "tendu",
        "tendue",
        "terne",
        "tiède",
        "tourmenté",
        "tranquille",
        "uni",
        "vaincu",
        "vaste",
        "vénéneux",
        "vieux",
        "vrai",
        "zen",
        # Verbes à l'infinitif et interjections
        "beurk",
        "bouder",
        "chatouiller",
        "couver",
        "empester",
        "enlacer",
        "entraver",
        "flétrir",
        "frissonner",
        "impressionner",
        "maudire",
        "méditer",
        "ruminer",
        "zut",
    }
)

# Noms communs français avérés dont la terminaison ressemble à un suffixe
# adjectival, participial ou verbal (-é, -ée, -ant, -ent, -ique, -al, -el, -if, -ive, -aire, -ir, -oir, -re).
FR_TRUE_NOUN_ALLOWLIST: frozenset[str] = frozenset(
    {
        "accueil",
        "amitié",
        "anxiété",
        "apogée",
        "attente",
        "beauté",
        "bonté",
        "calme",
        "calvaire",
        "chagrin",
        "clarté",
        "contrariété",
        "corvée",
        "cruauté",
        "délire",
        "déplaisir",
        "désespoir",
        "désir",
        "détente",
        "devoir",
        "durée",
        "dureté",
        "écoute",
        "entente",
        "espoir",
        "esquive",
        "fermeté",
        "fiel",
        "fierté",
        "flambée",
        "foi",
        "guet",
        "hâte",
        "initiative",
        "inimitié",
        "ire",
        "loisir",
        "loyauté",
        "martyre",
        "mésentente",
        "moitié",
        "montée",
        "nausée",
        "néant",
        "panique",
        "pensée",
        "percée",
        "perspective",
        "pitié",
        "plaisir",
        "poussée",
        "pouvoir",
        "pureté",
        "régal",
        "sanctuaire",
        "santé",
        "satiété",
        "savoir",
        "scandale",
        "soif",
        "souvenir",
        "sûreté",
        "tourmente",
        "trouble",
        "vide",
        "volupté",
        "épouvante",
    }
)

_STRONG_FR_NOUN_SUFFIXES: tuple[str, ...] = (
    "tion",
    "sion",
    "xion",
    "ité",
    "eté",
    "isme",
    "ance",
    "ence",
    "esse",
    "itude",
    "erie",
    "rie",
    "phobie",
    "manie",
    "logie",
    "ment",
    "aison",
    "oison",
    "ade",
    "age",
    "ure",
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
    "oir",
)

_VERB_INF_SUFFIXES: tuple[str, ...] = ("er", "ir", "oir", "re")

_ADJ_PARTICIPLE_SUFFIXES: tuple[str, ...] = (
    "é",
    "ée",
    "és",
    "ées",
    "ant",
    "ante",
    "ants",
    "antes",
    "ent",
    "ente",
    "eux",
    "euse",
    "if",
    "ive",
    "ique",
    "able",
    "ible",
    "uble",
    "al",
    "ale",
    "el",
    "elle",
    "aire",
    "âtre",
    "esque",
)


def normalize_lexical_term(term: str) -> str:
    """Normalisation Unicode NFC + trim + minuscules pour les contrôles d'unicité lexicale."""
    return unicodedata.normalize("NFC", (term or "").strip()).lower()


def _detect_non_noun_reason(term_norm: str) -> str | None:
    """
    Détecte si un terme monolexical est un adjectif, un participe non substantivé
    ou un verbe à l'infinitif (heuristique déterministe pure Python).
    """
    if not term_norm:
        return "terme_vide"
    if term_norm in FR_NON_NOUN_EXCLUSIONS:
        return "exclusion_non_nom_curee"
    if term_norm in FR_TRUE_NOUN_ALLOWLIST or term_norm in FR_LEXICALIZED_PARTICIPLE_OR_ADJ_NOUNS:
        return None
    if term_norm.endswith(_STRONG_FR_NOUN_SUFFIXES):
        return None
    if term_norm.endswith(_ADJ_PARTICIPLE_SUFFIXES):
        return "morphologie_adjectif_ou_participe"
    if term_norm.endswith(_VERB_INF_SUFFIXES) and not term_norm.endswith(_NOMINAL_ENDINGS_OVER_VERB_SUFFIX):
        return "morphologie_verbe_infinitif"
    return None


def validate_lexical_unit(
    term: str | None,
    existing_terms: set[str] | frozenset[str] | dict[str, Any] | list[str] | tuple[str, ...] | None = None,
    *,
    allow_hyphen_nouns: bool = False,
    require_felt_affect: bool = True,
    allow_satellite_promotion: bool = False,
    canonical_anchors: set[str] | frozenset[str] | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Valide qu'une unité lexicale respecte la règle CARTOGRAFFECT des noms communs
    simples non combinés et affectifs :
      1. Si `term is None` : nœud géométrique latent (`latent_unlabelled`), valide sans libellé.
      2. Absence d'espace (terme monolexical non combiné, sans apostrophe ni épithète).
      3. Unicité globale :
         - Les 86 ancres canoniques (`anchor_86` / `canonical_anchors`) sont TOUJOURS interdites.
         - Si `allow_satellite_promotion=True`, un satellite existant (`base582_satellite`,
           `d4_1250`, etc. hors `set4` et hors `anchor_86`) peut être promu vers une
           sous-ancre dyadique (avec retrait consécutif de la couche satellites du viewer).
      4. Nature nominale et critère « état affectif ressenti » (« éprouver / ressentir de la/du [X] »).
    """
    if term is None:
        return {
            "term": None,
            "term_norm": "",
            "valid": True,
            "is_latent": True,
            "is_monolexical": True,
            "has_whitespace": False,
            "has_apostrophe": False,
            "has_hyphen": False,
            "is_unique": True,
            "is_canonical_anchor_collision": False,
            "is_promoted_satellite": False,
            "promoted_from_basin_id": None,
            "collision_sources": [],
            "is_non_noun_suspect": False,
            "non_noun_reason": None,
            "is_felt_affect": True,
            "non_affective_reason": None,
            "errors": [],
            "warnings": [],
        }

    raw = term.strip()
    term_norm = normalize_lexical_term(raw)
    errors: list[str] = []
    warnings: list[str] = []

    if not raw:
        return {
            "term": raw,
            "term_norm": term_norm,
            "valid": False,
            "is_latent": False,
            "is_monolexical": False,
            "has_whitespace": False,
            "has_apostrophe": False,
            "has_hyphen": False,
            "is_unique": True,
            "is_canonical_anchor_collision": False,
            "is_promoted_satellite": False,
            "promoted_from_basin_id": None,
            "collision_sources": [],
            "is_non_noun_suspect": True,
            "non_noun_reason": "terme_vide",
            "is_felt_affect": False,
            "non_affective_reason": "terme_vide",
            "errors": ["terme_vide"],
            "warnings": [],
        }

    has_whitespace = any(ch.isspace() for ch in raw)
    has_apostrophe = ("'" in raw) or ("\u2019" in raw)
    has_hyphen = any(ch in raw for ch in ("-", "–", "—"))

    is_monolexical = True
    if has_whitespace:
        is_monolexical = False
        errors.append("contient_espace_terme_combine")
    if has_apostrophe:
        is_monolexical = False
        errors.append("contient_apostrophe_ou_locution")
    if has_hyphen:
        if allow_hyphen_nouns and term_norm in FR_HYPHENATED_COMMON_NOUNS:
            warnings.append("nom_compose_trait_union")
        else:
            is_monolexical = False
            errors.append("contient_trait_d_union_terme_compose")

    # Vérification d'unicité globale (avec distinction ancre_86 intouchable vs satellite promouvable)
    is_unique = True
    is_canonical_anchor_collision = False
    is_promoted_satellite = False
    promoted_from_basin_id: int | None = None
    collision_sources: list[Any] = []

    if canonical_anchors is not None:
        if isinstance(canonical_anchors, dict):
            if term_norm in canonical_anchors:
                is_canonical_anchor_collision = True
                collision_sources.append({
                    "layer": "anchor_86",
                    "term": raw,
                    "ancre_86_id": canonical_anchors[term_norm],
                })
        elif term_norm in canonical_anchors:
            is_canonical_anchor_collision = True
            collision_sources.append({"layer": "anchor_86", "term": raw})

    if existing_terms is not None:
        matched_sources: list[Any] = []
        if isinstance(existing_terms, dict):
            if term_norm in existing_terms:
                src = existing_terms[term_norm]
                matched_sources = src if isinstance(src, list) else [src]
            else:
                for k, v in existing_terms.items():
                    if normalize_lexical_term(str(k)) == term_norm:
                        matched_sources = v if isinstance(v, list) else [v]
                        break
        else:
            if term_norm in existing_terms:
                matched_sources = [term_norm]
            else:
                for item in existing_terms:
                    if normalize_lexical_term(str(item)) == term_norm:
                        matched_sources = [str(item)]
                        break

        if matched_sources:
            if any(isinstance(s, dict) and s.get("layer") == "anchor_86" for s in matched_sources):
                is_canonical_anchor_collision = True
            has_set4_collision = any(isinstance(s, dict) and s.get("layer") == "set4" for s in matched_sources)
            has_sub_collision = any(isinstance(s, dict) and s.get("layer") == "sub_anchor_dyadic" for s in matched_sources)
            sat_sources = [
                s for s in matched_sources
                if isinstance(s, dict) and s.get("layer") not in ("anchor_86", "set4", "sub_anchor_dyadic")
            ]

            if allow_satellite_promotion and not is_canonical_anchor_collision and not has_set4_collision and not has_sub_collision and sat_sources:
                is_promoted_satellite = True
                for s in sat_sources:
                    aid = s.get("ancre_86_id")
                    if aid is not None:
                        promoted_from_basin_id = int(aid)
                        break
                warnings.append("satellite_promu_vers_sous_ancre")
            else:
                is_unique = False
                collision_sources.extend(matched_sources)

    if is_canonical_anchor_collision:
        is_unique = False
        errors.append("doublon_ancre_canonique_86")
    elif not is_unique:
        errors.append("doublon_lexical_existant")

    # Vérification morpho-lexicale (uniquement si pas déjà multi-mots avec espace/apostrophe)
    non_noun_reason: str | None = None
    is_non_noun_suspect = False
    if not has_whitespace and not has_apostrophe and not has_hyphen:
        non_noun_reason = _detect_non_noun_reason(term_norm)
        if non_noun_reason is not None:
            is_non_noun_suspect = True
            errors.append(f"non_nom_ou_adjectif_suspect:{non_noun_reason}")
        elif term_norm in FR_LEXICALIZED_PARTICIPLE_OR_ADJ_NOUNS:
            warnings.append("participe_ou_adjectif_lexicalise_en_nom")

    # Critère « état affectif ressenti » (« éprouver / ressentir de la/du [X] »)
    non_affective_reason = FR_NON_AFFECTIVE_TERM_EXCLUSIONS.get(term_norm)
    is_felt_affect = non_affective_reason is None
    if not is_felt_affect:
        tag = f"non_affectif_non_ressenti:{non_affective_reason}"
        if require_felt_affect:
            errors.append(tag)
        else:
            warnings.append(tag)

    return {
        "term": raw,
        "term_norm": term_norm,
        "valid": len(errors) == 0,
        "is_latent": False,
        "is_monolexical": is_monolexical,
        "has_whitespace": has_whitespace,
        "has_apostrophe": has_apostrophe,
        "has_hyphen": has_hyphen,
        "is_unique": is_unique,
        "is_canonical_anchor_collision": is_canonical_anchor_collision,
        "is_promoted_satellite": is_promoted_satellite,
        "promoted_from_basin_id": promoted_from_basin_id,
        "collision_sources": collision_sources,
        "is_non_noun_suspect": is_non_noun_suspect,
        "non_noun_reason": non_noun_reason,
        "is_felt_affect": is_felt_affect,
        "non_affective_reason": non_affective_reason,
        "errors": errors,
        "warnings": warnings,
    }


def collect_existing_corpus_terms(
    *,
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    d4_atlas_json: Path | None = DEFAULT_D4_ATLAS_JSON,
    closure_json: Path | None = DEFAULT_CLOSURE_JSON,
    prob_atlas_json: Path | None = DEFAULT_PROB_ATLAS_JSON,
    k1_mesh_json: Path | None = DEFAULT_K1_MESH_JSON,
    set4_csv: Path | None = DEFAULT_SET4_CSV,
) -> dict[str, list[dict[str, Any]]]:
    """
    Collecte l'index complet des termes existants (normalisés -> provenances) à travers
    les 86 ancres canoniques, les satellites Base 582, l'Atlas équilibré D4 (1 250),
    Clôture 880, Prob 714, Maillage K1 et l'Ensemble 4.
    """
    index: dict[str, list[dict[str, Any]]] = {}

    def _add(layer: str, raw_term: str | None, context: str, ancre_id: int | None = None) -> None:
        cleaned = (raw_term or "").strip()
        if not cleaned:
            return
        key = normalize_lexical_term(cleaned)
        rec: dict[str, Any] = {
            "layer": layer,
            "term": cleaned,
            "context": context,
        }
        if ancre_id is not None:
            rec["ancre_86_id"] = int(ancre_id)
        index.setdefault(key, []).append(rec)

    if bassins_json.is_file():
        b86 = json.loads(bassins_json.read_text(encoding="utf-8"))
        for aid_str, node in b86.items():
            aid = int(aid_str)
            lbl = str(node.get("label_fr") or "")
            z = node.get("coord", {}).get("z", "")
            _add("anchor_86", lbl, f"#{aid_str} Z{z}", ancre_id=aid)
            for item in node.get("bassin_clinique") or []:
                if isinstance(item, dict):
                    t = item.get("terme_fr") or ""
                    if item.get("statut_bassin") != "ANCRE_86":
                        _add("base582_satellite", t, f"#{aid_str} {lbl}", ancre_id=aid)

    for path_opt, layer_name in (
        (d4_atlas_json, "d4_1250"),
        (closure_json, "closure_880"),
        (prob_atlas_json, "prob_714"),
    ):
        if path_opt is not None and path_opt.is_file():
            data = json.loads(path_opt.read_text(encoding="utf-8"))
            for e in data.get("entrees") or []:
                if not isinstance(e, dict):
                    continue
                if e.get("is_anchor"):
                    continue
                raw_aid = e.get("ancre_86_id")
                aid = int(raw_aid) if raw_aid is not None else None
                _add(
                    layer_name,
                    e.get("terme_fr"),
                    f"#{e.get('ancre_86_id')} {e.get('ancre_label_fr', '')} Z{e.get('z', '')}",
                    ancre_id=aid,
                )

    if k1_mesh_json is not None and k1_mesh_json.is_file():
        k1 = json.loads(k1_mesh_json.read_text(encoding="utf-8"))
        for pair in k1.get("paires_satellites") or []:
            if not isinstance(pair, dict):
                continue
            pid = str(pair.get("pair_canon_id") or "")
            for side in ("satellite_a", "satellite_b"):
                obj = pair.get(side)
                if isinstance(obj, dict):
                    raw_aid = obj.get("ancre_86_id")
                    _add("k1_mesh", obj.get("terme_fr"), pid, ancre_id=int(raw_aid) if raw_aid is not None else None)
                elif isinstance(obj, str):
                    _add("k1_mesh", obj, pid)

    if set4_csv is not None and set4_csv.is_file():
        with set4_csv.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle, delimiter=";"):
                reg = str(row.get("registre_paire") or "SET4")
                _add("set4", row.get("terme_a"), reg)
                _add("set4", row.get("terme_b"), reg)

    return index


def collect_corpus_terms_by_role(
    *,
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    d4_atlas_json: Path | None = DEFAULT_D4_ATLAS_JSON,
    closure_json: Path | None = DEFAULT_CLOSURE_JSON,
    prob_atlas_json: Path | None = DEFAULT_PROB_ATLAS_JSON,
    k1_mesh_json: Path | None = DEFAULT_K1_MESH_JSON,
    set4_csv: Path | None = DEFAULT_SET4_CSV,
) -> dict[str, dict[str, Any]]:
    """
    Sépare explicitement les termes du corpus selon leur rôle topologique :
      - `canonical_anchors` : 86 ancres canoniques (terme_norm -> ancre_86_id, non promouvables)
      - `satellites` : satellites existants (terme_norm -> provenances, promouvables)
      - `set4` : modulateurs Ensemble 4 (interdits en promotion)
      - `all_terms` : index complet combiné.
    """
    all_terms = collect_existing_corpus_terms(
        bassins_json=bassins_json,
        d4_atlas_json=d4_atlas_json,
        closure_json=closure_json,
        prob_atlas_json=prob_atlas_json,
        k1_mesh_json=k1_mesh_json,
        set4_csv=set4_csv,
    )
    canonical_anchors: dict[str, int] = {}
    satellites: dict[str, list[dict[str, Any]]] = {}
    set4: dict[str, list[dict[str, Any]]] = {}

    for norm_k, sources in all_terms.items():
        for src in sources:
            layer = src.get("layer")
            if layer == "anchor_86":
                canonical_anchors[norm_k] = int(src["ancre_86_id"])
            elif layer == "set4":
                set4.setdefault(norm_k, []).append(src)
            else:
                satellites.setdefault(norm_k, []).append(src)

    return {
        "canonical_anchors": canonical_anchors,
        "satellites": satellites,
        "set4": set4,
        "all_terms": all_terms,
    }


def audit_corpus_lexicon(
    *,
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    d4_atlas_json: Path | None = DEFAULT_D4_ATLAS_JSON,
    closure_json: Path | None = DEFAULT_CLOSURE_JSON,
    prob_atlas_json: Path | None = DEFAULT_PROB_ATLAS_JSON,
    k1_mesh_json: Path | None = DEFAULT_K1_MESH_JSON,
    set4_csv: Path | None = DEFAULT_SET4_CSV,
    enriched_satellites: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Audite l'ensemble du lexique CARTOGRAFFECT (86 ancres, 1 250 entrées D4,
    antonymes/antagonistes, Ensemble 4 et les 1 164 satellites Z3–Z5 ainsi que leurs
    homologues involutifs et D4) sans bloquer le build sur les termes existants à normaliser.
    """
    existing_index = collect_existing_corpus_terms(
        bassins_json=bassins_json,
        d4_atlas_json=d4_atlas_json,
        closure_json=closure_json,
        prob_atlas_json=prob_atlas_json,
        k1_mesh_json=k1_mesh_json,
        set4_csv=set4_csv,
    )

    multiword_entries: list[dict[str, Any]] = []
    multiword_antonyms_map: dict[str, dict[str, Any]] = {}
    non_noun_suspects: list[dict[str, Any]] = []
    non_affective_suspects: list[dict[str, Any]] = []
    lexicalized_review: list[dict[str, Any]] = []
    hyphenated_nouns: list[dict[str, Any]] = []
    seen_single_audit: set[str] = set()

    def _register_multiword_antonym(raw_ant: str, field_name: str, source_term: str, ancre_label: str) -> None:
        key = normalize_lexical_term(raw_ant)
        rec = multiword_antonyms_map.get(key)
        if rec is None:
            rec = {
                "terme_fr": raw_ant,
                "terme_fr_norm": key,
                "fields": set(),
                "occurrences": 0,
                "sample_sources": [],
            }
            multiword_antonyms_map[key] = rec
        rec["fields"].add(field_name)
        rec["occurrences"] += 1
        if len(rec["sample_sources"]) < 5:
            rec["sample_sources"].append(f"{source_term} ({ancre_label})")

    def _audit_single_term(raw_term: str, source_layer: str, is_anchor: bool, ancre_label: str, z_val: Any, statut: str) -> None:
        key = normalize_lexical_term(raw_term)
        if key in seen_single_audit:
            return
        seen_single_audit.add(key)
        res = validate_lexical_unit(
            raw_term,
            existing_terms=None,
            allow_hyphen_nouns=True,
            require_felt_affect=False,
        )
        if not res["is_felt_affect"]:
            non_affective_suspects.append({
                "terme_fr": raw_term,
                "terme_fr_norm": key,
                "layer": source_layer,
                "is_anchor": is_anchor,
                "ancre_label_fr": ancre_label,
                "z": z_val,
                "statut_atlas": statut,
                "reason": res["non_affective_reason"],
            })
        if res["has_hyphen"]:
            hyphenated_nouns.append({
                "terme_fr": raw_term,
                "terme_fr_norm": key,
                "layer": source_layer,
                "ancre_label_fr": ancre_label,
                "z": z_val,
                "in_hyphen_allowlist": key in FR_HYPHENATED_COMMON_NOUNS,
            })
        elif res["is_non_noun_suspect"]:
            non_noun_suspects.append({
                "terme_fr": raw_term,
                "terme_fr_norm": key,
                "layer": source_layer,
                "is_anchor": is_anchor,
                "ancre_label_fr": ancre_label,
                "z": z_val,
                "statut_atlas": statut,
                "reason": res["non_noun_reason"],
            })
        elif "participe_ou_adjectif_lexicalise_en_nom" in res["warnings"]:
            lexicalized_review.append({
                "terme_fr": raw_term,
                "terme_fr_norm": key,
                "layer": source_layer,
                "ancre_label_fr": ancre_label,
                "z": z_val,
                "statut_atlas": statut,
                "note": "Participe ou adjectif lexicalisé comme nom commun en français (à confirmer selon la ligne éditoriale).",
            })

    total_d4_entries = 0
    if d4_atlas_json is not None and d4_atlas_json.is_file():
        d4 = json.loads(d4_atlas_json.read_text(encoding="utf-8"))
        entrees = d4.get("entrees") or []
        total_d4_entries = len(entrees)
        for e in entrees:
            t = str(e.get("terme_fr") or "").strip()
            is_anc = bool(e.get("is_anchor"))
            ancre_lbl = str(e.get("ancre_label_fr") or "")
            z_val = e.get("z")
            statut = str(e.get("statut_atlas") or "")
            if any(ch.isspace() for ch in t):
                multiword_entries.append({
                    "terme_fr": t,
                    "terme_fr_norm": normalize_lexical_term(t),
                    "layer": "d4_1250",
                    "is_anchor": is_anc,
                    "ancre_86_id": e.get("ancre_86_id"),
                    "ancre_label_fr": ancre_lbl,
                    "z": z_val,
                    "statut_atlas": statut,
                    "origine": str(e.get("origine") or ""),
                })
            else:
                _audit_single_term(t, "d4_1250", is_anc, ancre_lbl, z_val, statut)

        for e in entrees:
            t = str(e.get("terme_fr") or "").strip()
            ancre_lbl = str(e.get("ancre_label_fr") or "")
            z_val = e.get("z")
            statut = str(e.get("statut_atlas") or "")
            for afield in ("antonyme_lexical_fr", "antagoniste_geometrique_fr"):
                av = str(e.get(afield) or "").strip()
                if not av:
                    continue
                if any(ch.isspace() for ch in av):
                    _register_multiword_antonym(av, afield, t, ancre_lbl)
                else:
                    _audit_single_term(av, f"d4_{afield}", False, ancre_lbl, z_val, statut)

    if bassins_json.is_file():
        b86 = json.loads(bassins_json.read_text(encoding="utf-8"))
        for _aid_str, node in b86.items():
            ancre_lbl = str(node.get("label_fr") or "")
            z_val = node.get("coord", {}).get("z")
            for item in node.get("bassin_clinique") or []:
                if not isinstance(item, dict):
                    continue
                t = str(item.get("terme_fr") or "").strip()
                if t and not any(ch.isspace() for ch in t):
                    _audit_single_term(
                        t,
                        "base86",
                        item.get("statut_bassin") == "ANCRE_86",
                        ancre_lbl,
                        z_val,
                        str(item.get("statut_bassin") or ""),
                    )
                av = str(item.get("antonyme_lexical_fr") or "").strip()
                if av:
                    if any(ch.isspace() for ch in av):
                        _register_multiword_antonym(av, "base86_antonyme_lexical_fr", t, ancre_lbl)
                    else:
                        _audit_single_term(av, "base86_antonyme_lexical_fr", False, ancre_lbl, z_val, "ANTONYME")

    if set4_csv is not None and set4_csv.is_file():
        with set4_csv.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle, delimiter=";"):
                reg = str(row.get("registre_paire") or "SET4")
                for col in ("terme_a", "terme_b"):
                    t = str(row.get(col) or "").strip()
                    if not t:
                        continue
                    if any(ch.isspace() for ch in t):
                        multiword_entries.append({
                            "terme_fr": t,
                            "terme_fr_norm": normalize_lexical_term(t),
                            "layer": "set4",
                            "is_anchor": False,
                            "ancre_86_id": None,
                            "ancre_label_fr": reg,
                            "z": None,
                            "statut_atlas": reg,
                            "origine": "SET4",
                        })
                    else:
                        _audit_single_term(t, "set4", False, reg, None, reg)

    multiword_antonyms: list[dict[str, Any]] = []
    for rec in sorted(multiword_antonyms_map.values(), key=lambda r: r["terme_fr_norm"]):
        multiword_antonyms.append({
            "terme_fr": rec["terme_fr"],
            "terme_fr_norm": rec["terme_fr_norm"],
            "fields": sorted(rec["fields"]),
            "occurrences": rec["occurrences"],
            "sample_sources": rec["sample_sources"],
        })

    multiword_entries.sort(key=lambda r: (r["terme_fr_norm"], str(r.get("ancre_label_fr") or "")))
    non_noun_suspects.sort(key=lambda r: r["terme_fr_norm"])
    non_affective_suspects.sort(key=lambda r: r["terme_fr_norm"])
    lexicalized_review.sort(key=lambda r: r["terme_fr_norm"])
    hyphenated_nouns.sort(key=lambda r: r["terme_fr_norm"])

    roles = collect_corpus_terms_by_role(
        bassins_json=bassins_json,
        d4_atlas_json=d4_atlas_json,
        closure_json=closure_json,
        prob_atlas_json=prob_atlas_json,
        k1_mesh_json=k1_mesh_json,
        set4_csv=set4_csv,
    )
    canonical_anchors = roles["canonical_anchors"]

    sats_list = list(enriched_satellites or [])
    sats_by_norm = {str(s["terme_fr_norm"]): s for s in sats_list}
    flag_counts: Counter[str] = Counter()
    promoted_count = 0
    satellites_z35_audit: list[dict[str, Any]] = []

    for sat in sorted(sats_list, key=lambda s: (int(s["strata_z"]), int(s["ancre_86_id"]), str(s["terme_fr_norm"]))):
        flag = str(sat.get("lexical_audit_flag") or classify_lexical_audit_flag(str(sat["terme_fr"])))
        flag_counts[flag] += 1
        if sat.get("role") == "intermediate_anchor":
            promoted_count += 1

        inv_norm = str(sat.get("involutive_partner_norm") or "")
        inv_sat = sats_by_norm.get(inv_norm)
        inv_homologue = (
            {
                "terme_fr": inv_sat["terme_fr"],
                "terme_fr_norm": inv_sat["terme_fr_norm"],
                "operator": sat.get("involutive_operator", "e"),
                "lexical_audit_flag": inv_sat.get("lexical_audit_flag"),
            }
            if inv_sat is not None
            else None
        )

        d4_homologues: list[dict[str, Any]] = []
        hom_ops = sat.get("d4_homologue_ops") or {}
        for h_norm in sorted(hom_ops):
            if h_norm == sat["terme_fr_norm"]:
                continue
            h_sat = sats_by_norm.get(h_norm)
            if h_sat is not None:
                d4_homologues.append({
                    "terme_fr": h_sat["terme_fr"],
                    "terme_fr_norm": h_sat["terme_fr_norm"],
                    "operator": hom_ops[h_norm],
                    "lexical_audit_flag": h_sat.get("lexical_audit_flag"),
                })

        orbit_all_simple = (
            flag == "valid_affective_noun"
            and (inv_homologue is None or inv_homologue["lexical_audit_flag"] == "valid_affective_noun")
            and all(h["lexical_audit_flag"] == "valid_affective_noun" for h in d4_homologues)
        )

        satellites_z35_audit.append({
            "terme_fr": sat["terme_fr"],
            "terme_fr_norm": sat["terme_fr_norm"],
            "ancre_86_id": int(sat["ancre_86_id"]),
            "ancre_label_fr": sat["ancre_label_fr"],
            "strata_z": int(sat["strata_z"]),
            "role": sat["role"],
            "lexical_audit_flag": flag,
            "edge_anchors": sat.get("edge_anchors"),
            "gradient_profile": sat.get("gradient_profile"),
            "involutive_homologue": inv_homologue,
            "d4_homologues": d4_homologues,
            "orbit_all_simple_nouns": orbit_all_simple,
        })

    # Contrôle de bijection globale (86 ancres canoniques + satellites Z3–Z5 = 0 doublon)
    sat_norm_list = [str(s["terme_fr_norm"]) for s in sats_list]
    sat_counts = Counter(sat_norm_list)
    internal_dups = sorted(k for k, cnt in sat_counts.items() if cnt > 1)
    anchor_collisions = sorted(set(canonical_anchors.keys()) & set(sat_counts.keys()))
    duplicates_found = sorted(set(internal_dups) | set(anchor_collisions))

    n_multiword_anchors = sum(1 for r in multiword_entries if r["is_anchor"])
    n_multiword_satellites = len(multiword_entries) - n_multiword_anchors

    return {
        "schema_version": SCHEMA_VERSION,
        "report_type": "lexical_audit_simple_common_nouns_z35",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        "regle_nomenclature": (
            "Toutes les ancres intermédiaires promues et candidates prioritaires doivent être des "
            "noms communs (substantifs) français simples, non combinés et désignant un état affectif "
            "ressenti (test : « éprouver / ressentir de la/du [X] »), en bijection globale (0 doublon) "
            "sans jamais altérer les 86 ancres canoniques."
        ),
        "summary": {
            "total_unique_corpus_terms_indexed": len(existing_index),
            "total_d4_entries_audited": total_d4_entries,
            "canonical_anchors_count": len(canonical_anchors),
            "satellites_z35_audited": len(satellites_z35_audit),
            "satellites_valid_affective_noun": flag_counts["valid_affective_noun"],
            "satellites_compound_term": flag_counts["compound_term"],
            "satellites_non_affective_candidate": flag_counts["non_affective_candidate"],
            "intermediate_anchors_promoted": promoted_count,
            "global_duplicate_count": len(duplicates_found),
            "multiword_entries_total": len(multiword_entries),
            "multiword_anchors_count": n_multiword_anchors,
            "multiword_satellites_count": n_multiword_satellites,
            "multiword_antonyms_distinct_count": len(multiword_antonyms),
            "non_noun_suspects_count": len(non_noun_suspects),
            "non_affective_suspects_count": len(non_affective_suspects),
            "lexicalized_participles_or_adjectives_review_count": len(lexicalized_review),
            "hyphenated_compound_nouns_count": len(hyphenated_nouns),
        },
        "bijection_check": {
            "canonical_anchors_count": len(canonical_anchors),
            "satellites_z35_count": len(sat_counts),
            "total_corpus_count": len(canonical_anchors) + len(sat_counts),
            "duplicates_found": duplicates_found,
            "bijection_ok": len(duplicates_found) == 0,
        },
        "satellites_z35_audit": satellites_z35_audit,
        "non_noun_suspects": non_noun_suspects,
        "non_affective_suspects": non_affective_suspects,
        "lexicalized_participles_or_adjectives_review": lexicalized_review,
        "hyphenated_compound_nouns": hyphenated_nouns,
        "multiword_entries": multiword_entries,
        "multiword_antonyms": multiword_antonyms,
    }


def _clean_float(val: float, digits: int = 6) -> float:
    rounded = round(float(val), digits)
    return 0.0 if abs(rounded) < 1e-12 else rounded


def load_anchors_from_bassins(bassins_json: Path = DEFAULT_BASSINS_JSON) -> dict[int, dict[str, Any]]:
    """Charge les 86 ancres canoniques depuis `exports/cartograffect_bassins_86.json`."""
    raw = json.loads(bassins_json.read_text(encoding="utf-8"))
    return {int(k): v for k, v in raw.items()}


def edge_name_of_point(x: float, y: float) -> str:
    """Identifie le bord L1 (NE, SE, SW, NW) d'un point périphérique."""
    if x >= 0 and y >= 0:
        return "NE"
    if x >= 0 and y <= 0:
        return "SE"
    if x <= 0 and y <= 0:
        return "SW"
    return "NW"


def involutive_operator_for_edge(edge_name: str) -> str:
    """Retourne l'opérateur involutif continu exact (`Ti` sur NE/SW, `Td` sur NW/SE)."""
    if edge_name in ("NE", "SW"):
        return "Ti"
    return "Td"


def validate_adjacent_l1_edge(
    anchor_a: dict[str, Any], anchor_b: dict[str, Any]
) -> dict[str, Any]:
    """
    Vérifie que deux ancres A1 et A2 sont adjacentes sur une même arête L1 d'une strate Z >= 2 :
      - Z1 == Z2 == Z >= 2
      - |x1| + |y1| == |x2| + |y2| == 2Z - 2
      - |x1 - x2| == 1 et |y1 - y2| == 1 (distance L1 = 2)
      - x1 * x2 >= 0 et y1 * y2 >= 0 (même quadrant / même arête L1)
    """
    ca = anchor_a["coord"]
    cb = anchor_b["coord"]
    za, zb = int(ca["z"]), int(cb["z"])
    if za != zb:
        raise ValueError(
            f"Ancres sur des strates différentes : #{anchor_a['ancre_86_id']} (Z{za}) "
            f"vs #{anchor_b['ancre_86_id']} (Z{zb})."
        )
    if za < 2:
        raise ValueError(f"Arêtes L1 réservées aux couronnes périphériques Z >= 2 (reçu Z{za}).")

    xa, ya = int(ca["x"]), int(ca["y"])
    xb, yb = int(cb["x"]), int(cb["y"])
    radius = 2 * za - 2
    if abs(xa) + abs(ya) != radius or abs(xb) + abs(yb) != radius:
        raise ValueError(
            f"Ancre hors couronne L1 (R={radius}) : ({xa},{ya}) ou ({xb},{yb})."
        )
    if abs(xa - xb) != 1 or abs(ya - yb) != 1:
        raise ValueError(
            f"Les ancres #{anchor_a['ancre_86_id']} {anchor_a['label_fr']} ({xa},{ya}) et "
            f"#{anchor_b['ancre_86_id']} {anchor_b['label_fr']} ({xb},{yb}) ne sont pas adjacentes sur L1."
        )
    if xa * xb < 0 or ya * yb < 0:
        raise ValueError(
            f"Les ancres #{anchor_a['ancre_86_id']} et #{anchor_b['ancre_86_id']} ne partagent pas "
            f"la même arête de quadrant L1."
        )

    mx = (xa + xb) / 2.0
    my = (ya + yb) / 2.0
    if abs(abs(mx) + abs(my) - radius) > 1e-12:
        raise ValueError("Le milieu du segment quitte la couronne L1.")

    return {
        "strata_z": za,
        "crown_radius": radius,
        "edge_name": edge_name_of_point(mx, my),
    }


def compute_calibration_delta(
    coords_topo: dict[str, Any], coords_calib: dict[str, Any]
) -> dict[str, float]:
    """Calcule automatiquement l'écart (dx, dy, l1_shift) entre coords_calib et coords_topo."""
    dx = _clean_float(float(coords_calib["x"]) - float(coords_topo["x"]))
    dy = _clean_float(float(coords_calib["y"]) - float(coords_topo["y"]))
    l1_shift = _clean_float(abs(dx) + abs(dy))
    return {"dx": dx, "dy": dy, "l1_shift": l1_shift}


def compute_gradient_profile(
    x: float, y: float, *, is_central: bool = False, eps: float = 1e-6
) -> dict[str, str]:
    """
    Calcule le profil sémantique strict CARTOGRAFFECT sur les gradients X / Y :
      - Axe X (Attente) : X- Charge (non révisable) / X+ Décharge (révisable)
      - Axe Y (Contrôle) : Y+ Mobilisation cinétique (C+) / Y- Suspension cinétique (C-)
        (et JAMAIS une lecture hédonique simpliste)
      - Diagonale de congruence : X+Y+ (Double décharge) / X-Y- (Double charge)
      - Diagonale de compensation : X-Y+ (Contrôle primaire) / X+Y- (Contrôle secondaire)
    """
    if is_central:
        return {
            "epistemic_code": "A0",
            "epistemic_regime": "A0 (Neutre épistémique)",
            "kinetic_code": "C0",
            "kinetic_regime": "C0 (Neutre cinétique)",
            "structural_axis": "Axe central (A0C0)",
            "regime_detail": "Opérateur central auto-dual (A0 · C0)",
        }

    if x < -eps:
        ep_code = "A-"
        ep_reg = "A- (Charge · modèle non révisable)"
    elif x > eps:
        ep_code = "A+"
        ep_reg = "A+ (Décharge · modèle révisable)"
    else:
        ep_code = "A0"
        ep_reg = "A0 (Neutre épistémique)"

    if y > eps:
        kin_code = "C+"
        kin_reg = "C+ (Mobilisation · élan moteur d'approche)"
    elif y < -eps:
        kin_code = "C-"
        kin_reg = "C- (Suspension · repli de la puissance d'agir)"
    else:
        kin_code = "C0"
        kin_reg = "C0 (Neutre cinétique)"

    if x > eps and y > eps:
        axis = "Congruence (A+C+ / A-C-)"
        detail = "Double décharge (A+C+) : modèle révisable + monde contrôlable"
    elif x < -eps and y < -eps:
        axis = "Congruence (A+C+ / A-C-)"
        detail = "Double charge (A-C-) : modèle non révisable + monde incontrôlable"
    elif x < -eps and y > eps:
        axis = "Compensation primaire (A-C+)"
        detail = "Contrôle primaire (A-C+) : refus de révision compensé par mobilisation"
    elif x > eps and y < -eps:
        axis = "Compensation secondaire (A+C-)"
        detail = "Contrôle secondaire (A+C-) : acceptation de l'incontrôlabilité compensée par révision du modèle"
    elif abs(y) <= eps and abs(x) > eps:
        axis = "Axe X (Épistémique)"
        detail = "Gradient épistémique pur (A- / A+ en C0)"
    elif abs(x) <= eps and abs(y) > eps:
        axis = "Axe Y (Cinétique)"
        detail = "Gradient cinétique pur (C+ / C- en A0)"
    else:
        axis = "Axe central (A0C0)"
        detail = "Opérateur central auto-dual (A0 · C0)"

    return {
        "epistemic_code": ep_code,
        "epistemic_regime": ep_reg,
        "kinetic_code": kin_code,
        "kinetic_regime": kin_reg,
        "structural_axis": axis,
        "regime_detail": detail,
    }


def classify_lexical_audit_flag(term: str) -> str:
    """
    Classe un terme du corpus selon la contrainte lexicale stricte :
      - `valid_affective_noun` : nom commun simple non combiné désignant un état affectif ressenti
      - `compound_term` : terme combiné / multi-mots / apostrophe / trait d'union
      - `non_affective_candidate` : adjectif, participe, verbe ou terme cognitif/clinique/situationnel
    """
    res = validate_lexical_unit(
        term,
        existing_terms=None,
        allow_hyphen_nouns=False,
        require_felt_affect=True,
    )
    if not res["is_monolexical"]:
        return "compound_term"
    if (not res["is_felt_affect"]) or res["is_non_noun_suspect"]:
        return "non_affective_candidate"
    return "valid_affective_noun"


def build_perimeter_topology(
    anchors_by_id: dict[int, dict[str, Any]],
    strata: tuple[int, ...] = (3, 4, 5),
) -> dict[str, Any]:
    """
    Ordonne circulairement les ancres canoniques sur le périmètre L1 (|X| + |Y| = 2Z - 2)
    pour chaque strate Z ∈ {3, 4, 5} et identifie pour chaque ancre A ses deux voisines
    immédiates (A_prev, A_next) ainsi que les deux arêtes incidentes [A, A_prev] et [A, A_next].
    """
    by_z: dict[str, list[int]] = {}
    neighbors_by_anchor: dict[str, dict[str, Any]] = {}
    edges_by_z: dict[str, list[dict[str, Any]]] = {}

    for z in strata:
        ancs = [
            node
            for node in anchors_by_id.values()
            if int(node["coord"]["z"]) == z and str(node.get("type_geom")) != "Centre"
        ]
        ancs.sort(
            key=lambda n: math.atan2(float(n["coord"]["y"]), float(n["coord"]["x"])) % (2.0 * math.pi)
        )
        ordered_ids = [int(n["ancre_86_id"]) for n in ancs]
        by_z[f"Z{z}"] = ordered_ids

        z_edges: list[dict[str, Any]] = []
        n_len = len(ancs)
        for idx, anc in enumerate(ancs):
            aid = int(anc["ancre_86_id"])
            prev_anc = ancs[(idx - 1) % n_len]
            next_anc = ancs[(idx + 1) % n_len]
            prev_id = int(prev_anc["ancre_86_id"])
            next_id = int(next_anc["ancre_86_id"])

            validate_adjacent_l1_edge(anc, prev_anc)
            edge_meta_next = validate_adjacent_l1_edge(anc, next_anc)

            neighbors_by_anchor[str(aid)] = {
                "ancre_86_id": aid,
                "label_fr": str(anc["label_fr"]),
                "coord": {
                    "x": int(anc["coord"]["x"]),
                    "y": int(anc["coord"]["y"]),
                    "z": z,
                },
                "prev_id": prev_id,
                "prev_label": str(prev_anc["label_fr"]),
                "next_id": next_id,
                "next_label": str(next_anc["label_fr"]),
                "incident_edges": [[aid, prev_id], [aid, next_id]],
            }
            z_edges.append({
                "anchors": [aid, next_id],
                "labels": [str(anc["label_fr"]), str(next_anc["label_fr"])],
                "strata_z": z,
                "edge_name": edge_meta_next["edge_name"],
            })
        edges_by_z[f"Z{z}"] = z_edges

    return {
        "strata": list(strata),
        "by_z": by_z,
        "neighbors_by_anchor": neighbors_by_anchor,
        "edges_by_z": edges_by_z,
    }


def _build_coord_index(anchors_by_id: dict[int, dict[str, Any]]) -> dict[tuple[int, int, int], int]:
    return {
        (int(n["coord"]["x"]), int(n["coord"]["y"]), int(n["coord"]["z"])): aid
        for aid, n in anchors_by_id.items()
    }


def involutive_operator_for_satellite(entry: dict[str, Any]) -> str:
    """Retourne l'opérateur involutif exact (Ti, Td, r2 ou e) d'un satellite D4."""
    if str(entry.get("edge")) == "CENTRE" or entry.get("type_symetrie_base86") == "AUTO_DUAL_CENTRE":
        return "e"
    sym = str(entry.get("type_symetrie_base86") or "")
    if sym == "AXIAL_INVERSION_CENTRALE":
        return "r2"
    if sym == "CONTROLATERAL_INVERSE_Ti":
        return "Ti"
    if sym == "CONTROLATERAL_DIRECT_Td":
        return "Td"
    if sym == "DIAGONAL_INVERSION_CENTRALE":
        return "Ti" if float(entry["px"]) * float(entry["py"]) > 0 else "Td"
    return "e"


def d4_operator_between_satellites(
    src_entry: dict[str, Any],
    dst_entry: dict[str, Any],
    anchors_by_id: dict[int, dict[str, Any]],
) -> str:
    """
    Détermine l'opérateur D4 canonique envoyant le satellite `src_entry` vers son
    homologue `dst_entry` au sein du même multiplet D4, en respectant l'involutivité exacte.
    """
    if str(src_entry["terme_fr_norm"]) == str(dst_entry["terme_fr_norm"]):
        return "e"
    if str(dst_entry["terme_fr_norm"]) == str(src_entry.get("antagoniste_geometrique_norm") or ""):
        return involutive_operator_for_satellite(src_entry)

    sa = anchors_by_id[int(src_entry["ancre_86_id"])]["coord"]
    da = anchors_by_id[int(dst_entry["ancre_86_id"])]["coord"]
    src_xy = (int(sa["x"]), int(sa["y"]))
    dst_xy = (int(da["x"]), int(da["y"]))

    sym = str(src_entry.get("type_symetrie_base86") or "")
    if sym == "AXIAL_INVERSION_CENTRALE":
        candidates: tuple[str, ...] = ("r", "r3", "r2", "sigma_y", "sigma_x", "Ti", "Td")
    elif sym == "DIAGONAL_INVERSION_CENTRALE":
        if float(src_entry["px"]) * float(src_entry["py"]) > 0:
            candidates = ("Ti", "sigma_y", "r3", "sigma_x", "r", "r2", "Td")
        else:
            candidates = ("Td", "sigma_y", "r", "sigma_x", "r3", "r2", "Ti")
    else:
        candidates = ("e", "Ti", "Td", "r2", "r", "r3", "sigma_y", "sigma_x")

    for op in candidates:
        ox, oy = D4_OPERATORS[op][1](float(src_xy[0]), float(src_xy[1]))
        if (int(round(ox)), int(round(oy))) == dst_xy:
            return op

    raise ValueError(
        f"Aucun opérateur D4 trouvé entre {src_entry['terme_fr']} {src_xy} et {dst_entry['terme_fr']} {dst_xy}."
    )


def _locate_edge_for_satellite(
    px: float,
    py: float,
    anchor_id: int,
    anchors_by_id: dict[int, dict[str, Any]],
    neighbors_by_anchor: dict[str, dict[str, Any]],
) -> tuple[list[int], float]:
    """Identifie l'arête incidente [A1, A2] et le ratio t ∈ ]0, 1[ d'un satellite périphérique."""
    nb_info = neighbors_by_anchor[str(anchor_id)]
    anc = anchors_by_id[anchor_id]
    ax, ay = float(anc["coord"]["x"]), float(anc["coord"]["y"])

    for nb_id in (int(nb_info["prev_id"]), int(nb_info["next_id"])):
        nb = anchors_by_id[nb_id]
        bx, by = float(nb["coord"]["x"]), float(nb["coord"]["y"])
        dx = bx - ax
        dy = by - ay
        if abs(dx) < 1e-12 or abs(dy) < 1e-12:
            continue
        tx = (px - ax) / dx
        ty = (py - ay) / dy
        if abs(tx - ty) < 1e-5 and 0.0 < tx < 1.0:
            return [anchor_id, nb_id], _clean_float(tx, 6)

    raise AssertionError(
        f"Satellite périphérique ({px}, {py}) hors des arêtes incidentes de l'ancre #{anchor_id}."
    )


def _project_t_on_edge(
    x: float,
    y: float,
    edge_anchors: list[int],
    anchors_by_id: dict[int, dict[str, Any]],
) -> float:
    """Calcule la position normalisée t ∈ [0.01, 0.99] projetée sur le segment [A1, A2]."""
    a1 = anchors_by_id[int(edge_anchors[0])]["coord"]
    a2 = anchors_by_id[int(edge_anchors[1])]["coord"]
    vx = float(a2["x"]) - float(a1["x"])
    vy = float(a2["y"]) - float(a1["y"])
    denom = vx * vx + vy * vy
    if denom < 1e-12:
        return 0.5
    t = ((float(x) - float(a1["x"])) * vx + (float(y) - float(a1["y"])) * vy) / denom
    return _clean_float(max(0.01, min(0.99, t)), 6)


def _update_satellite_record(
    sat: dict[str, Any],
    anchors_by_id: dict[int, dict[str, Any]],
    *,
    role: str | None = None,
    edge_anchors: list[int] | None = None,
    edge_t: float | None = None,
    x_calib: float | None = None,
    y_calib: float | None = None,
) -> None:
    """Met à jour un enregistrement satellite avec recalcul automatique delta, edge_t et gradient_profile."""
    if role is not None:
        if role not in VALID_ROLES:
            raise ValueError(f"Rôle invalide : {role!r}. Attendus : {VALID_ROLES}.")
        sat["role"] = role

    if edge_anchors is not None and not sat.get("is_central"):
        if len(edge_anchors) != 2:
            raise ValueError(f"edge_anchors doit contenir 2 IDs (reçu {edge_anchors!r}).")
        ea, eb = int(edge_anchors[0]), int(edge_anchors[1])
        validate_adjacent_l1_edge(anchors_by_id[ea], anchors_by_id[eb])
        sat["edge_anchors"] = [ea, eb]
        sat["edge_anchor_labels"] = [
            str(anchors_by_id[ea]["label_fr"]),
            str(anchors_by_id[eb]["label_fr"]),
        ]

    if x_calib is not None and y_calib is not None:
        cx = _clean_float(x_calib)
        cy = _clean_float(y_calib)
        sat["coords_calib"] = {"x": cx, "y": cy, "z": int(sat["strata_z"])}
    elif edge_anchors is not None and not sat.get("is_central"):
        t_use = float(edge_t if edge_t is not None else (sat.get("edge_t") or 0.25))
        t_use = max(0.01, min(0.99, t_use))
        a1 = anchors_by_id[int(sat["edge_anchors"][0])]["coord"]
        a2 = anchors_by_id[int(sat["edge_anchors"][1])]["coord"]
        cx = _clean_float((1.0 - t_use) * float(a1["x"]) + t_use * float(a2["x"]))
        cy = _clean_float((1.0 - t_use) * float(a1["y"]) + t_use * float(a2["y"]))
        sat["coords_calib"] = {"x": cx, "y": cy, "z": int(sat["strata_z"])}

    if not sat.get("is_central") and sat.get("edge_anchors"):
        if edge_t is not None:
            sat["edge_t"] = _clean_float(max(0.01, min(0.99, float(edge_t))), 6)
        else:
            sat["edge_t"] = _project_t_on_edge(
                sat["coords_calib"]["x"],
                sat["coords_calib"]["y"],
                sat["edge_anchors"],
                anchors_by_id,
            )

    sat["calibration_delta"] = compute_calibration_delta(sat["coords_topo"], sat["coords_calib"])
    is_cen_zero = bool(
        sat.get("is_central") and float(sat["calibration_delta"]["l1_shift"]) <= 1e-12
    )
    sat["gradient_profile"] = compute_gradient_profile(
        float(sat["coords_calib"]["x"]),
        float(sat["coords_calib"]["y"]),
        is_central=is_cen_zero,
    )


def recalibrate_satellite(
    satellite: dict[str, Any],
    x_calib: float,
    y_calib: float,
    *,
    anchors_by_id: dict[int, dict[str, Any]] | None = None,
    role: str | None = None,
    edge_anchors: list[int] | None = None,
    edge_t: float | None = None,
) -> dict[str, Any]:
    """Retourne une copie recalibrée d'un satellite avec mise à jour de delta et gradient_profile."""
    updated = json.loads(json.dumps(satellite))
    if anchors_by_id is not None:
        _update_satellite_record(
            updated,
            anchors_by_id,
            role=role,
            edge_anchors=edge_anchors,
            edge_t=edge_t,
            x_calib=x_calib,
            y_calib=y_calib,
        )
    else:
        if role is not None:
            if role not in VALID_ROLES:
                raise ValueError(f"Rôle invalide : {role!r}.")
            updated["role"] = role
        updated["coords_calib"] = {
            "x": _clean_float(x_calib),
            "y": _clean_float(y_calib),
            "z": int(updated["strata_z"]),
        }
        updated["calibration_delta"] = compute_calibration_delta(
            updated["coords_topo"], updated["coords_calib"]
        )
        updated["gradient_profile"] = compute_gradient_profile(
            float(updated["coords_calib"]["x"]),
            float(updated["coords_calib"]["y"]),
            is_central=bool(updated.get("is_central") and updated["calibration_delta"]["l1_shift"] <= 1e-12),
        )
    return updated


def propagate_satellite_update(
    satellites_by_norm: dict[str, dict[str, Any]],
    terme_fr_norm: str,
    anchors_by_id: dict[int, dict[str, Any]],
    coord_index: dict[tuple[int, int, int], int] | None = None,
    *,
    role: str | None = None,
    edge_anchors: list[int] | None = None,
    edge_t: float | None = None,
    x_calib: float | None = None,
    y_calib: float | None = None,
    propagate_involutive: bool = True,
    propagate_d4: bool = False,
) -> list[str]:
    """
    Applique une promotion/recalibration/assignation d'arête sur un satellite Z3–Z5
    et propage symétriquement vers :
      1. L'antagoniste involutif exact (`Ti` (−y, −x) sur NE/SW, `Td` (y, x) sur NW/SE, `r2` (−x, −y) sur axes),
      2. L'orbite diédrale D4 complète (`propagate_d4=True`) sur tous les homologues du multiplet.
    """
    norm_key = normalize_lexical_term(terme_fr_norm)
    if norm_key not in satellites_by_norm:
        raise KeyError(f"Satellite introuvable dans le jeu unifié Z3–Z5 : {terme_fr_norm!r}.")

    c_idx = coord_index if coord_index is not None else _build_coord_index(anchors_by_id)
    src = satellites_by_norm[norm_key]
    _update_satellite_record(
        src,
        anchors_by_id,
        role=role,
        edge_anchors=edge_anchors,
        edge_t=edge_t,
        x_calib=x_calib,
        y_calib=y_calib,
    )
    updated_norms: list[str] = [norm_key]

    if src.get("is_central"):
        return updated_norms

    targets: list[tuple[str, str]] = []
    if propagate_d4:
        for h_norm, op in sorted((src.get("d4_homologue_ops") or {}).items()):
            if h_norm != norm_key and h_norm in satellites_by_norm:
                targets.append((h_norm, op))
    elif propagate_involutive:
        inv_norm = str(src.get("involutive_partner_norm") or "")
        if inv_norm and inv_norm in satellites_by_norm:
            targets.append((inv_norm, str(src.get("involutive_operator") or "e")))

    src_calib_x = float(src["coords_calib"]["x"])
    src_calib_y = float(src["coords_calib"]["y"])
    src_edge = src.get("edge_anchors")
    z = int(src["strata_z"])

    for h_norm, op in targets:
        h_sat = satellites_by_norm[h_norm]
        _, fn = D4_OPERATORS[op]

        h_edge_anchors: list[int] | None = None
        if src_edge and len(src_edge) == 2 and (edge_anchors is not None or x_calib is not None):
            a1 = anchors_by_id[int(src_edge[0])]["coord"]
            a2 = anchors_by_id[int(src_edge[1])]["coord"]
            p1x, p1y = fn(float(a1["x"]), float(a1["y"]))
            p2x, p2y = fn(float(a2["x"]), float(a2["y"]))
            k1 = (int(round(p1x)), int(round(p1y)), z)
            k2 = (int(round(p2x)), int(round(p2y)), z)
            if k1 in c_idx and k2 in c_idx:
                h_edge_anchors = [c_idx[k1], c_idx[k2]]

        hx, hy = (
            fn(src_calib_x, src_calib_y)
            if (x_calib is not None and y_calib is not None) or edge_anchors is not None
            else (None, None)
        )
        _update_satellite_record(
            h_sat,
            anchors_by_id,
            role=role,
            edge_anchors=h_edge_anchors,
            edge_t=src.get("edge_t") if h_edge_anchors is not None else None,
            x_calib=hx,
            y_calib=hy,
        )
        updated_norms.append(h_norm)

    return sorted(set(updated_norms))


def apply_satellite_calibration_overrides(
    satellites: list[dict[str, Any]],
    overrides: dict[str, dict[str, Any]],
    anchors_by_id: dict[int, dict[str, Any]],
    canonical_anchors: set[str] | frozenset[str] | dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Applique des promotions/calibrations exportées depuis le visualiseur sur les satellites
    Z3–Z5 (par `terme_fr_norm` ou `id`), sans jamais altérer les 86 ancres canoniques.
    """
    if canonical_anchors:
        for key in overrides:
            kn = normalize_lexical_term(str(key))
            if kn in canonical_anchors:
                raise ValueError(
                    f"Altération interdite d'une ancre canonique de la Base 86 : {key!r}."
                )

    out: list[dict[str, Any]] = []
    for sat in satellites:
        ov = overrides.get(sat["terme_fr_norm"]) or overrides.get(sat["id"])
        if ov is None:
            out.append(sat)
            continue
        updated = json.loads(json.dumps(sat))
        cc = ov.get("coords_calib")
        x_c = float(cc["x"]) if isinstance(cc, dict) and "x" in cc else ov.get("x")
        y_c = float(cc["y"]) if isinstance(cc, dict) and "y" in cc else ov.get("y")
        _update_satellite_record(
            updated,
            anchors_by_id,
            role=ov.get("role"),
            edge_anchors=ov.get("edge_anchors"),
            edge_t=ov.get("edge_t"),
            x_calib=float(x_c) if x_c is not None else None,
            y_calib=float(y_c) if y_c is not None else None,
        )
        out.append(updated)
    return out


def build_unified_intermediate_anchors_dataset(
    *,
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    d4_atlas_json: Path = DEFAULT_D4_ATLAS_JSON,
    calibration_overrides: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Construit la couche unifiée d'ancres intermédiaires recalibrables sur Z3, Z4 et Z5
    à partir de la Base 86 et de l'Atlas équilibré D4 (1 164 satellites Z3–Z5,
    0 doublon, 86 ancres canoniques intactes).
    """
    anchors_by_id = load_anchors_from_bassins(bassins_json)
    d4_data = json.loads(d4_atlas_json.read_text(encoding="utf-8"))
    perimeter_topology = build_perimeter_topology(anchors_by_id, strata=(3, 4, 5))
    neighbors_by_anchor = perimeter_topology["neighbors_by_anchor"]

    d4_entries = list(d4_data.get("entrees") or [])
    d4_by_norm = {str(e["terme_fr_norm"]): e for e in d4_entries}
    canonical_anchors = {
        normalize_lexical_term(str(node["label_fr"])): aid
        for aid, node in anchors_by_id.items()
    }

    # Indexer les multiplets D4 périphériques pour dériver d4_homologue_ops
    mult_members: dict[str, list[dict[str, Any]]] = {}
    for e in d4_entries:
        if e.get("is_anchor") or str(e.get("edge")) == "CENTRE":
            continue
        mid = str(e.get("d4_multiplet_id") or "")
        if mid:
            mult_members.setdefault(mid, []).append(e)

    satellites: list[dict[str, Any]] = []
    for e in d4_entries:
        if e.get("is_anchor"):
            continue
        z = int(e["z"])
        if z not in (3, 4, 5):
            raise ValueError(f"Satellite hors strates Z3–Z5 interdit : {e['terme_fr']} (Z{z}).")

        aid = int(e["ancre_86_id"])
        tnorm = str(e["terme_fr_norm"])
        if tnorm in canonical_anchors:
            raise ValueError(f"Collision avec une ancre canonique Base 86 : {e['terme_fr']!r}.")

        is_central = str(e.get("edge")) == "CENTRE"
        px = _clean_float(float(e["px"]))
        py = _clean_float(float(e["py"]))

        if is_central:
            edge_anchors = None
            edge_anchor_labels = None
            edge_t = None
            inv_op = "e"
            inv_partner_norm = ""
            inv_partner_fr = ""
            inv_partner_aid = None
            hom_ops: dict[str, str] = {}
        else:
            edge_anchors, edge_t = _locate_edge_for_satellite(
                px, py, aid, anchors_by_id, neighbors_by_anchor
            )
            edge_anchor_labels = [
                str(anchors_by_id[edge_anchors[0]]["label_fr"]),
                str(anchors_by_id[edge_anchors[1]]["label_fr"]),
            ]
            inv_op = involutive_operator_for_satellite(e)
            inv_partner_norm = str(e.get("antagoniste_geometrique_norm") or "")
            inv_partner = d4_by_norm.get(inv_partner_norm)
            inv_partner_fr = str(inv_partner["terme_fr"]) if inv_partner else str(e.get("antagoniste_geometrique_fr") or "")
            inv_partner_aid = int(inv_partner["ancre_86_id"]) if inv_partner else e.get("antagoniste_ancre_id")

            mid = str(e.get("d4_multiplet_id") or "")
            hom_ops = {}
            for peer in mult_members.get(mid, []):
                hom_ops[str(peer["terme_fr_norm"])] = d4_operator_between_satellites(
                    e, peer, anchors_by_id
                )

        coords_topo = {"x": px, "y": py, "z": z}
        coords_calib = {"x": px, "y": py, "z": z}
        grad_profile = compute_gradient_profile(px, py, is_central=is_central)
        lex_flag = classify_lexical_audit_flag(str(e["terme_fr"]))

        satellites.append({
            "id": str(e["id"]),
            "terme_fr": str(e["terme_fr"]),
            "terme_fr_norm": tnorm,
            "ancre_86_id": aid,
            "ancre_label_fr": str(anchors_by_id[aid]["label_fr"]),
            "strata_z": z,
            "edge": str(e["edge"]),
            "is_central": is_central,
            "role": "satellite",
            "edge_anchors": edge_anchors,
            "edge_anchor_labels": edge_anchor_labels,
            "edge_t": edge_t,
            "coords_topo": coords_topo,
            "coords_calib": coords_calib,
            "calibration_delta": {"dx": 0.0, "dy": 0.0, "l1_shift": 0.0},
            "gradient_profile": grad_profile,
            "lexical_audit_flag": lex_flag,
            "involutive_operator": inv_op,
            "involutive_partner_norm": inv_partner_norm,
            "involutive_partner_fr": inv_partner_fr,
            "involutive_partner_anchor_id": inv_partner_aid,
            "d4_orbit_id": str(e.get("d4_orbit_id") or ""),
            "d4_multiplet_id": str(e.get("d4_multiplet_id") or ""),
            "d4_homologue_ops": hom_ops,
            "statut_atlas": str(e.get("statut_atlas") or ""),
            "origine_cloture": str(e.get("origine_cloture") or ""),
        })

    if calibration_overrides:
        satellites = apply_satellite_calibration_overrides(
            satellites,
            calibration_overrides,
            anchors_by_id,
            canonical_anchors=canonical_anchors,
        )

    satellites.sort(key=lambda s: (int(s["strata_z"]), int(s["ancre_86_id"]), str(s["terme_fr_norm"])))

    # Invariants de contrôle
    z_counts: Counter[int] = Counter()
    role_counts: Counter[str] = Counter()
    flag_counts: Counter[str] = Counter()
    max_topo_l1_err = 0.0
    n_recalibrated = 0
    sum_topo_x = 0.0
    sum_topo_y = 0.0
    sum_calib_x = 0.0
    sum_calib_y = 0.0
    seen_norms: set[str] = set()

    for sat in satellites:
        tn = sat["terme_fr_norm"]
        if tn in seen_norms:
            raise ValueError(f"Doublon détecté dans les satellites Z3–Z5 : {tn!r}.")
        seen_norms.add(tn)

        z = int(sat["strata_z"])
        z_counts[z] += 1
        role_counts[str(sat["role"])] += 1
        flag_counts[str(sat["lexical_audit_flag"])] += 1

        tx, ty = float(sat["coords_topo"]["x"]), float(sat["coords_topo"]["y"])
        cx, cy = float(sat["coords_calib"]["x"]), float(sat["coords_calib"]["y"])
        sum_topo_x += tx
        sum_topo_y += ty
        sum_calib_x += cx
        sum_calib_y += cy
        if not sat["is_central"]:
            radius = 2 * z - 2
            max_topo_l1_err = max(max_topo_l1_err, abs(abs(tx) + abs(ty) - radius))
        if float(sat["calibration_delta"]["l1_shift"]) > 1e-12:
            n_recalibrated += 1

    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_type": "intermediate_anchors_z35",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        "axes_gradients": {
            "X": "Attente (Révisabilité épistémique) : X− Charge (non révisable) ↔ X+ Décharge (révisable)",
            "Y": "Contrôle (Régime cinétique, non valence hédonique) : Y+ Mobilisation (C+) ↔ Y− Suspension (C−)",
            "congruence": "X+Y+ (Double décharge) / X−Y− (Double charge)",
            "compensation": "X−Y+ (Contrôle primaire) / X+Y− (Contrôle secondaire)",
        },
        "perimeter_topology": perimeter_topology,
        "invariants": {
            "canonical_anchors_intact": len(canonical_anchors),
            "total_satellites_z35": len(satellites),
            "peripheral_satellites": sum(1 for s in satellites if not s["is_central"]),
            "central_satellites": sum(1 for s in satellites if s["is_central"]),
            "counts_by_z": {f"Z{z}": z_counts[z] for z in (3, 4, 5)},
            "counts_by_role": {r: role_counts[r] for r in VALID_ROLES},
            "counts_by_lexical_flag": {f: flag_counts[f] for f in LEXICAL_AUDIT_FLAGS},
            "n_recalibrated": n_recalibrated,
            "global_duplicates": 0,
            "max_topo_l1_err": _clean_float(max_topo_l1_err, 12),
            "sum_topo_xy": [_clean_float(sum_topo_x), _clean_float(sum_topo_y)],
            "sum_calib_xy": [_clean_float(sum_calib_x), _clean_float(sum_calib_y)],
        },
        "satellites": satellites,
    }
