#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Audit et révision des correspondances involutives par antonymie formelle
(noms communs simples, strates Z3, Z4 et Z5 — CARTOGRAFFECT Base 86).

Script strictement non destructif : lit `config/d4_balanced_atlas.json`,
`config/intermediate_anchors_z35.json`, `exports/cartograffect_bassins_86.json`
et `data/processed/base86_clinique/modulateurs_dispositionnels_paires_35.csv`
sans jamais les modifier avant validation humaine explicite.

Génère :
  - `reports/audit_antonymie_formelle_z3.md`
  - `reports/audit_antonymie_formelle_z3.json`

Support heuristique exploratoire : ne constitue pas un instrument diagnostique.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from python.dyadic_sub_anchors import (  # noqa: E402
    DEFAULT_BASSINS_JSON,
    DEFAULT_D4_ATLAS_JSON,
    DEFAULT_INTERMEDIATE_OUT_JSON,
    DEFAULT_SET4_CSV,
    classify_lexical_audit_flag,
    load_anchors_from_bassins,
    normalize_lexical_term,
)
from scripts.build_base86_clinique import (  # noqa: E402
    _configure_stdio,
    _rel_posix,
    _write_text_atomic,
)

SCHEMA_VERSION = "1.0.0"

DEFAULT_OUT_MD = REPO_ROOT / "reports" / "audit_antonymie_formelle_z3.md"
DEFAULT_OUT_JSON = REPO_ROOT / "reports" / "audit_antonymie_formelle_z3.json"

HEURISTIC_DISCLAIMER = (
    "Support heuristique exploratoire d'audit et de révision lexicale par antonymie "
    "formelle (Base 86 CARTOGRAFFECT, Z3–Z5) — ne constitue pas un instrument diagnostique."
)

# Termes monolexicaux existants mais non retenus comme états affectifs ressentis purs
# (critère : « éprouver / ressentir de la / du / de l'[X] ») : situationnels, cognitifs,
# rôles humains, objets/stimuli ou conduites comportementales.
SITUATIONAL_COGNITIVE_BEHAVIORAL_AUDIT: dict[str, str] = {
    "monotonie": "situationnel / temporel (caractère uniforme d'une situation, non affect ressenti)",
    "distraction": "cognitif / attentionnel (détournement de l'attention, non affect ressenti)",
    "fadeur": "propriété d'objet ou de stimulus (manque de relief, non affect ressenti)",
    "insipidité": "propriété de discours ou de stimulus (manque d'intérêt, non affect ressenti)",
    "menace": "stimulus ou fait situationnel extérieur (non affect ressenti)",
    "amateur": "rôle / personne (substantif agentif, non état affectif)",
    "appât": "objet ou leurre extérieur (non état affectif)",
    "répulsif": "adjectif / substance répulsive (non substantif affectif ressenti)",
    "problème": "situation ou difficulté objective (non état affectif)",
    "facilité": "propriété d'une tâche ou disposition instrumentale (non état affectif)",
    "popularité": "statut social externe (non affect ressenti)",
    "ostracisme": "sanction / exclusion sociale externe (non affect ressenti)",
    "abstinence": "conduite comportementale d'évitement ou privation volontaire",
    "abstention": "acte ou non-action délibérée (non état affectif)",
    "instinct": "disposition biologique générique (non état affectif ponctuel)",
    "esquive": "manœuvre comportementale d'évitement (non affect ressenti)",
    "divertissement": "activité ou occupation ludique (non affect ressenti)",
    "récréation": "activité ou pause récréative (non affect ressenti)",
    "évasion": "conduite ou fuite imaginaire/spatiale (non état affectif pur)",
    "empoisonnement": "événement ou atteinte physique (non état affectif)",
    "rebut": "objet écarté / refus matériel (non affect ressenti)",
    "tatillonnerie": "trait comportemental minutieux (non affect ressenti)",
    "caprice": "conduite ou fantaisie comportementale (non affect ressenti)",
    "crânerie": "attitude comportementale ostentatoire (non affect ressenti pur)",
    "pleurs": "manifestation physiologique plurielle (non état affectif simple au singulier)",
    "larmes": "manifestation physiologique plurielle (non état affectif simple)",
    "sanglot": "manifestation respiratoire/lacrymale (non état affectif)",
    "larmoiement": "manifestation physiologique lacrymale (non état affectif)",
    "éplorement": "manifestation extérieure de plainte (registre littéraire descriptif)",
    "tenue": "maintien comportemental ou posture (non état affectif)",
    "prestance": "allure ou maintien social (non état affectif)",
    "confort": "état matériel ou bien-être ambiant (non affect épistémique/cinétique tranché)",
    "inconfort": "gêne ambiante ou corporelle générique",
    "sensualité": "trait dispositionnel général (non affect ponctuel)",
    "ascétisme": "doctrine ou conduite de renoncement (non état affectif)",
    "besoin": "manque fonctionnel générique (non état affectif ressenti)",
    "merveille": "objet ou phénomène admiré (non état affectif)",
    "épiphanie": "événement ou révélation soudaine (non état affectif)",
    "sensibilité": "trait réactif générique (non antonyme épistémique spécifique en X)",
    "dégagement": "manœuvre physique/posturale ou registre ambigu (non détente affective pure)",
    "brio": "qualité d'exécution ou éclat comportemental (non affect A+C+ pur)",
    "panache": "attitude de bravoure ostentatoire (non affect A+C+ pur)",
    "lâcheté": "jugement moral / trait de caractère",
    "poltronnerie": "jugement de caractère",
    "pleutrerie": "jugement de caractère",
}

# Termes de registre familier, argotique ou vulgaire à normaliser pour homogénéité clinique.
COLLOQUIAL_REGISTER_TERMS: dict[str, str] = {
    "emmerde": "registre vulgaire (normaliser vers nom affectif clinique standard)",
    "emmerdement": "registre vulgaire (normaliser vers nom affectif clinique standard)",
    "enquiquinement": "registre familier (normaliser vers nom affectif clinique standard)",
    "pétoche": "registre familier (normaliser vers nom affectif clinique standard)",
    "frousse": "registre familier (normaliser vers nom affectif clinique standard)",
    "trouille": "registre familier (normaliser vers nom affectif clinique standard)",
    "venette": "registre familier (normaliser vers nom affectif clinique standard)",
    "rogne": "registre familier (normaliser vers nom affectif clinique standard)",
    "culot": "registre familier / comportemental (normaliser vers nom affectif clinique standard)",
}

# Paires Z3 explicitement reconnues comme antonymes formels canoniques bidirectionnels
# en noms communs simples et cohérents avec leur axe L1.
Z3_VALIDATED_KEYS: frozenset[tuple[int, str, int, str]] = frozenset(
    {
        # Z3_AXIAL (Axe Y Cinétique C+ <-> C-)
        (13, "effervescence", 14, "atonie"),
        (13, "empressement", 14, "indolence"),
        # Z3_DIAGONAL (Compensation Exaspération <-> Détente et Congruence Attrait <-> Retrait)
        (25, "agacement", 26, "aisance"),
        (25, "courroux", 26, "tranquillité"),
        (25, "crispation", 26, "délassement"),
        (25, "embêtement", 26, "amusement"),
        (25, "emportement", 26, "modération"),
        (25, "furie", 26, "suavité"),
        (25, "irascibilité", 26, "bonhomie"),
        (25, "irritabilité", 26, "souplesse"),
        (25, "nervosité", 26, "repos"),
        (25, "rage", 26, "ataraxie"),
        (25, "stress", 26, "décontraction"),
        (25, "tension", 26, "relaxation"),
        (25, "énervement", 26, "équanimité"),
        (27, "affriolement", 28, "inappétence"),
        (27, "appétence", 28, "abomination"),
        (27, "appétit", 28, "nausée"),
        (28, "répugnance", 27, "charme"),
        (27, "séduction", 28, "répulsion"),
        # Z3_LAT_1_3
        (17, "déconcertement", 23, "épatement"),
        (18, "excitabilité", 22, "sidération"),
        (18, "excitation", 22, "pétrification"),
        (18, "expansivité", 22, "frayeur"),
        (18, "ivresse", 22, "glacement"),
        (18, "surexcitation", 22, "figement"),
        (21, "affolement", 19, "accalmie"),
        (21, "agitation", 19, "répit"),
    }
)

# Critère 3 : Diagnostics de relocalisation d'axe / arête L1 en Z3.
Z3_RELOCATION_DIAGNOSTICS: dict[str, dict[str, str]] = {
    "alacrité": {
        "current_edge": "#13 Enthousiasme (0,4)",
        "recommended_edge": "#13 Enthousiasme ↔ #18 Euphorie (ou axe #14 Ennui / #16 Curiosité selon calibration X+Y+)",
        "rationale": (
            "L'alacrité combine allégresse vive et entrain ouvert (composante A+ révisable/hédonique "
            "forte en X+Y+), plus juste sur l'arête Enthousiasme ↔ Euphorie que comme pôle Y pur face à Ennui."
        ),
    },
    "réjouissance": {
        "current_edge": "#13 Enthousiasme (0,4)",
        "recommended_edge": "#13 Enthousiasme ↔ #18 Euphorie (X+Y+)",
        "rationale": (
            "Antonyme lexical actuel 'deuil' (#20 Chagrin) ; la réjouissance relève du quadrant "
            "Congruence A+C+ (Euphorie / Joie partagée) plutôt que du gradient cinétique pur C+ face à monotonie."
        ),
    },
    "engouement": {
        "current_edge": "#16 Curiosité (4,0)",
        "recommended_edge": "#16 Curiosité ↔ #27 Attrait / #13 Enthousiasme (X+Y+)",
        "rationale": (
            "L'engouement comporte une forte mobilisation cinétique C+ d'élan attractif ; en X pur "
            "(Curiosité en C0), privilégier l'ouverture épistémique pure sans emballement moteur."
        ),
    },
    "éveil": {
        "current_edge": "#16 Curiosité (4,0)",
        "recommended_edge": "#13 Enthousiasme ↔ #16 Curiosité (ou axe vertical Z0 Point de Veille)",
        "rationale": (
            "L'éveil désigne d'abord une mise en tension attentionnelle/vigile (Y+/Z0) opposée "
            "artificiellement au stimulus extérieur 'menace'."
        ),
    },
    "hardiesse": {
        "current_edge": "#16 Curiosité (4,0)",
        "recommended_edge": "#16 Curiosité ↔ #24 Aplomb (X+Y+)",
        "rationale": (
            "La hardiesse relève de l'audace/courage assertif (Aplomb / Courage) plutôt que de l'ouverture "
            "épistémique interrogative (Curiosité en C0)."
        ),
    },
    "vaillance": {
        "current_edge": "#16 Curiosité (4,0)",
        "recommended_edge": "#16 Curiosité ↔ #24 Aplomb (X+Y+)",
        "rationale": (
            "La vaillance traduit une fermeté agissante mobilisée (Aplomb/Courage) et non la curiosité épistémique."
        ),
    },
    "crânerie": {
        "current_edge": "#16 Curiosité (4,0)",
        "recommended_edge": "#16 Curiosité ↔ #24 Aplomb (X+Y+)",
        "rationale": (
            "Attitude de défi/fanfaronnade relevant de l'aplomb assertif (X+Y+) et non de l'ouverture épistémique."
        ),
    },
    "apeurement": {
        "current_edge": "#15 Crainte (-4,0)",
        "recommended_edge": "#15 Crainte ↔ #22 Effroi (X-Y-)",
        "rationale": "Frayeur commençante proche d'Effroi plutôt que fermeture cognitive pure.",
    },
    "frousse": {
        "current_edge": "#15 Crainte (-4,0)",
        "recommended_edge": "#15 Crainte ↔ #22 Effroi (X-Y-)",
        "rationale": "Peur vive familière relevant du versant Effroi/Peurs somatiques et registre à normaliser.",
    },
    "pétoche": {
        "current_edge": "#15 Crainte (-4,0)",
        "recommended_edge": "#15 Crainte ↔ #22 Effroi (X-Y-)",
        "rationale": "Registre familier proche d'Effroi/Panique plutôt que Crainte épistémique pure.",
    },
    "fatigue": {
        "current_edge": "#25 Exaspération (-2,2)",
        "recommended_edge": "#14 Ennui / Z4 Lassitude (C-)",
        "rationale": (
            "Inversion cinétique : la fatigue est une suspension/baisse d'énergie motrice (C-), "
            "incompatible avec Exaspération (A-C+ mobilisation compensatoire)."
        ),
    },
    "effondrement": {
        "current_edge": "#28 Retrait (-2,-2)",
        "recommended_edge": "#20 Chagrin ↔ #14 Ennui (A-C-)",
        "rationale": (
            "Prostration thymique profonde plus proche de Chagrin/Accablement que du retrait aversif (Dégoût)."
        ),
    },
    "tonicité": {
        "current_edge": "#18 Euphorie (1,3)",
        "recommended_edge": "#13 Enthousiasme ↔ #18 Euphorie (Y+)",
        "rationale": "La tonicité est une variable cinétique de tonus moteur (Y+), plus juste près d'Enthousiasme.",
    },
    "tonus": {
        "current_edge": "#18 Euphorie (1,3)",
        "recommended_edge": "#13 Enthousiasme ↔ #14 Ennui (axe Y+ ↔ Y-)",
        "rationale": "Le tonus s'oppose directement à atonie/affaissement sur l'axe vertical Cinétique Y.",
    },
    "allégresse": {
        "current_edge": "#18 Euphorie (1,3)",
        "recommended_edge": "#13 Enthousiasme ↔ #18 Euphorie (X+Y+)",
        "rationale": "Antonyme lexical actuel 'Amertume' (#20 Chagrin) ; mieux placée face à Chagrin/Mélancolie ou près d'Enthousiasme.",
    },
    "jubilation": {
        "current_edge": "#18 Euphorie (1,3)",
        "recommended_edge": "#13 Enthousiasme ↔ #18 Euphorie (X+Y+)",
        "rationale": "Antonyme lexical actuel 'Lassitude' (Y-) et non 'épouvante' ; recentrer sur Euphorie ↔ Chagrin.",
    },
    "gaieté": {
        "current_edge": "#18 Euphorie (1,3)",
        "recommended_edge": "#18 Euphorie ↔ #20 Chagrin (vs maussaderie)",
        "rationale": "Antonyme naturel 'maussaderie' / 'tristesse' (A-C-) plutôt qu''affres' (anxiété paroxystique).",
    },
    "pitié": {
        "current_edge": "#20 Chagrin (-1,-3)",
        "recommended_edge": "Z4 Compassion / Tendresse (relationnel)",
        "rationale": "Affect altruiste/relationnel centré sur autrui plutôt que tristesse endogène sur Chagrin.",
    },
    "commisération": {
        "current_edge": "#20 Chagrin (-1,-3)",
        "recommended_edge": "Z4 Compassion / Tendresse (relationnel)",
        "rationale": "Affect compassionnel interpersonnel plutôt qu'antonyme involutif d'Aplomb.",
    },
    "regret": {
        "current_edge": "#20 Chagrin (-1,-3)",
        "recommended_edge": "#20 Chagrin ↔ #14 Ennui",
        "rationale": "Bilan rétrospectif douloureux sans opposition formelle directe à 'culot' (#24 Aplomb).",
    },
    "commotion": {
        "current_edge": "#17 Consternation (-1,3)",
        "recommended_edge": "#12 Émoi (Centre Z3)",
        "rationale": "Choc émotionnel brutal quasi indifférencié (A0/C0), plus proche du centre Émoi.",
    },
    "saisissement": {
        "current_edge": "#17 Consternation (-1,3)",
        "recommended_edge": "#12 Émoi ↔ #17 Consternation",
        "rationale": "Sursaut brutal neutre/mixte qui peut être positif ou négatif (cf. pairage actuel avec éblouissement).",
    },
}

# Propositions complètes et sans doublon pour TOUTES les paires non-validées de Z3 (90/90) :
# Clé : (ancre_a_id, terme_a_norm, ancre_b_id, terme_b_norm)
# Valeur : (proposed_a, proposed_b, action_label, justification)
Z3_CURATED_PROPOSALS: dict[tuple[int, str, int, str], tuple[str, str, str, str]] = {
    # ===================== ORBITE Z3_AXIAL (18 paires révisées / 20) =====================
    (13, "alacrité", 14, "langueur terne"): (
        "vigueur",
        "torpeur",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « alacrité » vers #13↔#18 (X+Y+) et supprimer le composé « langueur terne » ; opposition cinétique canonique vigueur (C+) ↔ torpeur (C−).",
    ),
    (14, "distraction", 13, "ardeur créative"): (
        "ankylose",
        "zèle",
        "REAPPARIER",
        "Supprimer « distraction » (attentionnel) et « ardeur créative » (composé) ; paire cinétique simple ankylose (C−) ↔ zèle (C+).",
    ),
    (13, "effervescence créatrice", 14, "lassitude morale"): (
        "bouillonnement",
        "exténuation",
        "NORMALISER",
        "Réduire les deux composés en noms communs simples exacts : bouillonnement (C+) ↔ exténuation (C−).",
    ),
    (13, "enivrement vif", 14, "torpeur morne"): (
        "ébullition",
        "paresse",
        "NORMALISER",
        "Remplacer les deux composés LLM : ébullition (C+) ↔ paresse (C−).",
    ),
    (13, "entrain vif", 14, "affadissement"): (
        "célérité",
        "affadissement",
        "NORMALISER",
        "Conserver « affadissement » (simple) sur #14 et normaliser « entrain vif » en célérité (élan prompt C+).",
    ),
    (13, "pétulance", 14, "fadeur"): (
        "pétulance",
        "pesanteur",
        "NORMALISER",
        "Conserver « pétulance » sur #13 et remplacer « fadeur » (propriété d'objet) par pesanteur (suspension motrice C−).",
    ),
    (13, "réjouissance", 14, "monotonie"): (
        "diligence",
        "sommeil",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « réjouissance » vers #13↔#18 (X+Y+) et retirer « monotonie » (situationnel) ; remplacer par diligence (C+) ↔ sommeil (C−).",
    ),
    (13, "verve", 14, "insipidité"): (
        "verve",
        "défaillance",
        "NORMALISER",
        "Conserver « verve » sur #13 et remplacer « insipidité » (propriété de discours) par défaillance (relâche C−).",
    ),
    (15, "apeurement", 16, "hardiesse"): (
        "timidité",
        "candeur",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « hardiesse » (X+Y+) et « apeurement » (#15↔#22) ; sur l'axe épistémique X pur, opposer timidité (fermeture A−) ↔ candeur (ouverture A+).",
    ),
    (16, "engouement", 15, "appréhension"): (
        "captivation",
        "appréhension",
        "RELOCALISER",
        "Conserver « appréhension » (A−) sur #15 et relocaliser « engouement » (trop C+) en le remplaçant par captivation (aimantation épistémique A+ en C0).",
    ),
    (16, "soif de savoir", 15, "appréhension cognitive"): (
        "appétition",
        "frilosité",
        "NORMALISER",
        "Remplacer les deux composés LLM par appétition (élan épistémique A+) ↔ frilosité (retrait prudentiel A−).",
    ),
    (16, "étonnement curieux", 15, "effroi prudent"): (
        "intrigue",
        "indécision",
        "NORMALISER",
        "Remplacer les deux composés LLM par intrigue (tension interrogative A+) ↔ indécision (blocage dubitatif A−).",
    ),
    (16, "sensibilité", 15, "fermeture craintive"): (
        "franchise",
        "prévention",
        "NORMALISER",
        "Remplacer « sensibilité » (générique) et le composé LLM par franchise (ouverture A+) ↔ prévention (fermeture préalable A−).",
    ),
    (15, "frousse", 16, "vaillance"): (
        "repli",
        "adhésion",
        "RELOCALISER_ET_REAPPARIER",
        "Normaliser le registre familier « frousse » et relocaliser « vaillance » (#16↔#24) ; axe X : repli (A−) ↔ adhésion (A+).",
    ),
    (16, "éveil", 15, "menace"): (
        "crédulité",
        "incuriosité",
        "RELOCALISER_ET_REAPPARIER",
        "Retirer « menace » (stimulus externe) et relocaliser « éveil » (axe Y/Z0) ; axe X pur : crédulité (A+) ↔ incuriosité (A−).",
    ),
    (15, "pétoche", 16, "crânerie"): (
        "tergiversation",
        "assentiment",
        "RELOCALISER_ET_REAPPARIER",
        "Retirer « pétoche » (familier) et « crânerie » (comportemental) ; axe X : tergiversation (doute A−) ↔ assentiment (ouverture A+).",
    ),
    (15, "trouille", 16, "témérité exploratrice"): (
        "flottement",
        "opiniâtreté",
        "NORMALISER",
        "Remplacer familier + composé par flottement (incertitude craintive A−) ↔ opiniâtreté (fermeté exploratoire A+).",
    ),
    (15, "venette", 16, "intrépide curiosité"): (
        "vacillement",
        "héroïsme",
        "NORMALISER",
        "Remplacer familier + composé par vacillement (A−) ↔ héroïsme (dépassement de la peur A+).",
    ),

    # ===================== ORBITE Z3_DIAGONAL (32 paires révisées / 50) =====================
    (25, "caprice", 26, "pondération calme"): (
        "exacerbation",
        "contenance",
        "NORMALISER",
        "Remplacer « caprice » (comportemental) et le composé par exacerbation (A−C+) ↔ contenance (A+C−).",
    ),
    (25, "emmerde", 26, "aise"): (
        "ulcération",
        "aise",
        "NORMALISER",
        "Conserver « aise » sur #26 et normaliser le terme vulgaire « emmerde » en ulcération (A−C+).",
    ),
    (25, "emmerdement", 26, "divertissement"): (
        "acharnement",
        "bonace",
        "REAPPARIER",
        "Retirer vulgaire + activité ludique ; compensation stricte acharnement (A−C+) ↔ bonace (A+C−).",
    ),
    (25, "empoisonnement", 26, "délivrance"): (
        "étouffement",
        "délivrance",
        "NORMALISER",
        "Conserver « délivrance » sur #26 et remplacer « empoisonnement » (atteinte physique) par étouffement (oppression A−C+).",
    ),
    (25, "enquiquinement", 26, "évasion"): (
        "maugréement",
        "trêve",
        "REAPPARIER",
        "Retirer familier + conduite d'évasion ; maugréement (A−C+) ↔ trêve (A+C−).",
    ),
    (25, "fatigue", 26, "récréation"): (
        "déchaînement",
        "mesure",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « fatigue » (suspension C− sur Ennui) et retirer l'activité « récréation » ; déchaînement (A−C+) ↔ mesure (A+C−).",
    ),
    (25, "fureur", 26, "placidité calme"): (
        "fureur",
        "lénification",
        "NORMALISER",
        "Conserver « fureur » sur #25 et normaliser le composé pléonastique en lénification (apaisement A+C−).",
    ),
    (25, "problème", 26, "facilité"): (
        "surchauffe",
        "équilibre",
        "REAPPARIER",
        "Retirer les deux termes situationnels non affectifs ; surchauffe (A−C+) ↔ équilibre (A+C−).",
    ),
    (25, "rogne", 26, "douceur paisible"): (
        "brutalité",
        "bénignité",
        "NORMALISER",
        "Remplacer familier « rogne » et composé « douceur paisible » par brutalité (A−C+) ↔ bénignité (A+C−).",
    ),
    (25, "tatillonnerie", 26, "dégagement"): (
        "raideur",
        "relâchement",
        "REAPPARIER",
        "Remplacer trait comportemental + terme ambigu par raideur (tension A−C+) ↔ relâchement (A+C−).",
    ),
    (25, "virulence", 26, "aménité douce"): (
        "virulence",
        "bénévolence",
        "NORMALISER",
        "Conserver « virulence » sur #25 et normaliser le composé « aménité douce » en bénévolence (A+C−).",
    ),
    (25, "véhémence", 26, "accalmie tempérée"): (
        "véhémence",
        "adoucissement",
        "NORMALISER",
        "Conserver « véhémence » sur #25 et normaliser le composé en adoucissement (A+C−).",
    ),
    (27, "agrément", 28, "écœurement"): (
        "agrément",
        "désagrément",
        "REAPPARIER",
        "Aligner « agrément » (#27) avec son antonyme morphologique formel et bidirectionnel désagrément (#28).",
    ),
    (27, "allèchement", 28, "haut-le-cœur"): (
        "allèchement",
        "évitement",
        "NORMALISER",
        "Conserver « allèchement » sur #27 et normaliser le composé à trait d'union en évitement (retrait A−C−).",
    ),
    (27, "amateur", 28, "abstinence"): (
        "gourmandise",
        "refus",
        "REAPPARIER",
        "Retirer rôle humain « amateur » et conduite « abstinence » ; gourmandise (A+C+) ↔ refus (A−C−).",
    ),
    (27, "appât", 28, "répulsif"): (
        "féerie",
        "dérobade",
        "REAPPARIER",
        "Retirer objet « appât » et adjectif « répulsif » ; féerie (attraction A+C+) ↔ dérobade (retrait A−C−).",
    ),
    (27, "attirance vive", 28, "recul aversif"): (
        "splendeur",
        "fuite",
        "NORMALISER",
        "Remplacer les deux composés LLM par splendeur (fascination A+C+) ↔ fuite (retrait A−C−).",
    ),
    (27, "besoin", 28, "révulsion"): (
        "délices",
        "révulsion",
        "NORMALISER",
        "Conserver « révulsion » sur #28 et remplacer le manque générique « besoin » par délices (attrait vif A+C+).",
    ),
    (27, "curiosité gourmande", 28, "écœurement vif"): (
        "espièglerie",
        "mesquinerie",
        "NORMALISER",
        "Remplacer les deux composés LLM par espièglerie (élan ludique A+C+) ↔ mesquinerie (fermeture étriquée A−C−).",
    ),
    (27, "envoûtement doux", 28, "répugnance vive"): (
        "grâce",
        "vilenie",
        "NORMALISER",
        "Remplacer les deux composés LLM par grâce (charme attractif A+C+) ↔ vilenie (répulsion morale A−C−).",
    ),
    (27, "faveur immédiate", 28, "rejet immédiat"): (
        "complicité",
        "distance",
        "NORMALISER",
        "Remplacer les deux composés LLM par complicité (attrait A+C+) ↔ distance (retrait A−C−).",
    ),
    (27, "goût", 28, "déplaisance"): (
        "goût",
        "déplaisance",
        "REAPPARIER",
        "Paire lexicalement valide mais asymétrique ('antonyme_lexical_norm' pointe vers 'aversion') ; formaliser la bidirectionnalité goût ↔ déplaisance.",
    ),
    (27, "inclination vive", 28, "évitement brusque"): (
        "badinage",
        "éloignement",
        "NORMALISER",
        "Remplacer les deux composés LLM par badinage (attrait léger A+C+) ↔ éloignement (retrait A−C−).",
    ),
    (27, "instinct", 28, "esquive"): (
        "propension",
        "rétraction",
        "REAPPARIER",
        "Retirer « instinct » (biologique) et « esquive » (manœuvre) ; propension (A+C+) ↔ rétraction (A−C−).",
    ),
    (27, "magnétisme", 28, "rebut"): (
        "magnétisme",
        "écartement",
        "NORMALISER",
        "Conserver « magnétisme » sur #27 et remplacer l'objet « rebut » par écartement (retrait A−C−).",
    ),
    (27, "popularité", 28, "ostracisme"): (
        "chaleur",
        "petitesse",
        "REAPPARIER",
        "Retirer statuts sociaux externes ; chaleur (attrait A+C+) ↔ petitesse (retrait A−C−).",
    ),
    (27, "sensualité", 28, "ascétisme"): (
        "vibrance",
        "austérité",
        "REAPPARIER",
        "Remplacer trait/doctrine par vibrance (élan sensuel A+C+) ↔ austérité (fermeture restrictive A−C−).",
    ),
    (27, "sex-appeal", 28, "disgrâce"): (
        "éclat",
        "disgrâce",
        "NORMALISER",
        "Conserver « disgrâce » sur #28 et normaliser l'anglicisme à trait d'union en éclat (rayonnement attractif A+C+).",
    ),
    (27, "souhait", 28, "abstention"): (
        "souhait",
        "rigueur",
        "NORMALISER",
        "Conserver « souhait » sur #27 et remplacer l'acte « abstention » par rigueur (retrait sévère A−C−).",
    ),
    (27, "subjugation", 28, "atterrement"): (
        "apothéose",
        "déconfiture",
        "REAPPARIER",
        "Réaffecter « atterrement » (plus proche de Consternation/Chagrin) ; apothéose (A+C+) ↔ déconfiture (A−C−).",
    ),
    (28, "effondrement", 27, "élan attractif"): (
        "componction",
        "exultance",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « effondrement » (Chagrin/Ennui) et supprimer le composé « élan attractif » ; componction (A−C−) ↔ exultance (A+C+).",
    ),
    (27, "érotisme", 28, "dégoût froid"): (
        "érotisme",
        "chasteté",
        "NORMALISER",
        "Conserver « érotisme » sur #27 et normaliser le composé LLM en chasteté (retenue/retrait A−C−).",
    ),

    # ===================== ORBITE Z3_LAT_1_3 (40 paires révisées / 48) =====================
    (17, "accablement vif", 23, "émerveillement pur"): (
        "hébétement",
        "transfiguration",
        "NORMALISER",
        "Remplacer les deux composés LLM par hébétement (consternation A−C+) ↔ transfiguration (émerveillement A+C−).",
    ),
    (17, "atterrement vif", 23, "éclat admiratif"): (
        "obnubilation",
        "révélation",
        "NORMALISER",
        "Remplacer les deux composés LLM par obnubilation (consternation A−C+) ↔ révélation (émerveillement A+C−).",
    ),
    (17, "commotion", 23, "ravissement"): (
        "interdiction",
        "ravissement",
        "RELOCALISER",
        "Conserver « ravissement » (#23) et relocaliser « commotion » (#12 Émoi) ; remplacer par interdiction (suspension consternée).",
    ),
    (17, "déconvenue vive", 23, "merveille"): (
        "déconvenue",
        "époustouflement",
        "NORMALISER",
        "Simplifier le composé « déconvenue vive » en déconvenue et remplacer l'objet « merveille » par époustouflement.",
    ),
    (17, "désarroi consterné", 23, "fascination vive"): (
        "déroute",
        "étincellement",
        "NORMALISER",
        "Remplacer les deux composés LLM par déroute (A−C+) ↔ étincellement (éblouissement admiratif A+C−).",
    ),
    (17, "effarement aigu", 23, "transport admiratif"): (
        "étourdissement",
        "foudroiement",
        "NORMALISER",
        "Remplacer les deux composés LLM par étourdissement (A−C+) ↔ foudroiement (saisissement admiratif).",
    ),
    (17, "interdiction vive", 23, "sublimation admirative"): (
        "paralysie",
        "sagesse",
        "NORMALISER",
        "Remplacer les deux composés par paralysie (consternation figée) ↔ sagesse (accueil contemplatif A+C−).",
    ),
    (17, "saisissement", 23, "éblouissement"): (
        "navrement",
        "éblouissement",
        "RELOCALISER",
        "Conserver « éblouissement » (#23) et relocaliser « saisissement » (neutre sur Émoi) ; remplacer par navrement (consternation douloureuse).",
    ),
    (17, "sidération amère", 23, "enchantement vif"): (
        "déploration",
        "humilité",
        "NORMALISER",
        "Remplacer les deux composés LLM par déploration (A−C+) ↔ humilité (réception admirative A+C−).",
    ),
    (17, "stupeur consternée", 23, "épiphanie"): (
        "pression",
        "simplicité",
        "NORMALISER",
        "Remplacer le composé et l'événement « épiphanie » par pression (oppression consternée) ↔ simplicité (ouverture dépouillée A+C−).",
    ),
    (17, "stupeur vive", 23, "extase"): (
        "serrement",
        "extase",
        "NORMALISER",
        "Conserver « extase » (#23) et remplacer le composé « stupeur vive » par serrement (#17).",
    ),
    (18, "allégresse", 22, "horreur"): (
        "allégresse",
        "horreur",
        "RELOCALISER_ET_REAPPARIER",
        "Lexèmes valides mais asymétriques ('Amertume' / 'Contentement') ; réaligner allégresse ↔ horreur (A+C+ ↔ A−C−) et évaluer #13↔#18.",
    ),
    (18, "exubérance", 22, "terreur"): (
        "exubérance",
        "terreur",
        "REAPPARIER",
        "Lexèmes simples valides mais pointeurs divergents ('Mélancolie' / 'Harmonie') ; rendre bidirectionnel exubérance ↔ terreur.",
    ),
    (18, "gaieté", 22, "affres"): (
        "jubilance",
        "affres",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « gaieté » (antonyme naturel 'maussaderie' sur Chagrin) ; opposer jubilance (A+C+) ↔ affres (A−C−).",
    ),
    (18, "griserie", 22, "stupeur"): (
        "griserie",
        "stupeur",
        "REAPPARIER",
        "Paire pertinente mais asymétrique ('vivacité' sur griserie) ; valider en bidirectionnel griserie ↔ stupeur.",
    ),
    (18, "jubilation", 22, "épouvante"): (
        "galvanisation",
        "épouvante",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « jubilation » (antonyme actuel 'lassitude') vers #13↔#18 et opposer galvanisation (A+C+) ↔ épouvante (A−C−).",
    ),
    (18, "tonicité", 22, "effarouchement"): (
        "animation",
        "effarouchement",
        "RELOCALISER",
        "Conserver « effarouchement » (#22) et relocaliser « tonicité » (variable Y pure sur #13 Enthousiasme) ; remplacer par animation (A+C+).",
    ),
    (18, "tonus", 22, "affaissement"): (
        "impulsion",
        "affaissement",
        "RELOCALISER",
        "Relocaliser « tonus » (axe Y cinétique pur) ; remplacer sur #18↔#22 par impulsion (A+C+) ↔ affaissement (A−C−).",
    ),
    (21, "affolement aigu", 19, "délivrance vive"): (
        "frissonnement",
        "réassurance",
        "NORMALISER",
        "Remplacer les deux composés LLM par frissonnement (alarme aiguë A−C+) ↔ réassurance (apaisement confiant A+C−).",
    ),
    (21, "emballement panique", 19, "apaisement soudain"): (
        "trépidation",
        "impassibilité",
        "NORMALISER",
        "Remplacer les deux composés LLM par trépidation (A−C+) ↔ impassibilité (A+C−).",
    ),
    (21, "fébrilité", 19, "détresse apaisée"): (
        "fébrilité",
        "relâche",
        "NORMALISER",
        "Conserver « fébrilité » sur #21 et remplacer le composé oxymorique « détresse apaisée » par relâche (rémission A+C−).",
    ),
    (21, "hystérie", 19, "allègement"): (
        "tremblement",
        "allègement",
        "REAPPARIER",
        "Conserver « allègement » sur #19 ; remplacer « hystérie » (nosographique, pointant sur 'imperturbabilité') par tremblement (A−C+).",
    ),
    (21, "perte de pied", 19, "reprise d'assise"): (
        "chancellement",
        "concordance",
        "NORMALISER",
        "Normaliser les deux locutions en noms communs simples : chancellement (vacillement panique A−C+) ↔ concordance (assise rétablie A+C−).",
    ),
    (21, "sursaut affolé", 19, "souffle retrouvé"): (
        "tressaillement",
        "bénédiction",
        "NORMALISER",
        "Normaliser les deux composés en noms communs simples : tressaillement (A−C+) ↔ bénédiction (grâce apaisée A+C−).",
    ),
    (21, "tumulte aigu", 19, "détente soudaine"): (
        "palpitation",
        "recueil",
        "NORMALISER",
        "Normaliser les deux composés LLM : palpitation (embrasement anxieux A−C+) ↔ recueil (apaisement recueilli A+C−).",
    ),
    (21, "vertige panique", 19, "réassurance immédiate"): (
        "transes",
        "promesse",
        "NORMALISER",
        "Normaliser les deux composés LLM : transes (effroi agité A−C+) ↔ promesse (assurance confiante A+C−).",
    ),
    (19, "confort", 21, "inconfort"): (
        "cohésion",
        "essoufflement",
        "REAPPARIER",
        "Remplacer la paire ambiante « confort ↔ inconfort » par des affects épistémico-cinétiques nets : cohésion (A+C−) ↔ essoufflement (A−C+).",
    ),
    (19, "consolation", 21, "désarroi panique"): (
        "consolation",
        "trémulation",
        "NORMALISER",
        "Conserver « consolation » (#19) et remplacer le composé LLM par trémulation (agitation anxieuse #21).",
    ),
    (24, "assurance immédiate", 20, "peine"): (
        "combativité",
        "peine",
        "NORMALISER",
        "Conserver « peine » (#20) et remplacer le composé « assurance immédiate » par combativité (#24 A+C+).",
    ),
    (24, "brio", 20, "lamentation"): (
        "bravade",
        "lamentation",
        "NORMALISER",
        "Conserver « lamentation » (#20) et remplacer « brio » (qualité d'exécution) par bravade (#24 A+C+).",
    ),
    (24, "cran", 20, "crève-cœur"): (
        "cran",
        "râle",
        "NORMALISER",
        "Conserver « cran » (#24) et remplacer le composé à trait d'union « crève-cœur » par râle (plainte affective #20).",
    ),
    (24, "culot", 20, "regret"): (
        "turbulence",
        "doléance",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « regret » (#20↔#14) et normaliser familier « culot » ; turbulence (hardiesse A+C+) ↔ doléance (plainte chagrine A−C−).",
    ),
    (24, "panache", 20, "deuil"): (
        "émulation",
        "deuil",
        "NORMALISER",
        "Conserver « deuil » (#20) et remplacer « panache » (attitude ostentatoire) par émulation (élan assertif #24 A+C+).",
    ),
    (20, "commisération", 24, "fermeté d'âme"): (
        "gémissement",
        "obstination",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « commisération » vers Z4 relationnel et normaliser « fermeté d'âme » ; gémissement (A−C−) ↔ obstination (A+C+).",
    ),
    (20, "larmoiement", 24, "maîtrise"): (
        "plainte",
        "maîtrise",
        "NORMALISER",
        "Conserver « maîtrise » (#24) et remplacer la manifestation lacrymale « larmoiement » par plainte (#20).",
    ),
    (20, "pincement", 24, "dignité sereine"): (
        "pincement",
        "gravité",
        "NORMALISER",
        "Conserver « pincement » (#20) et normaliser « dignité sereine » en gravité (#24).",
    ),
    (20, "pitié", 24, "sang-froid résolu"): (
        "attrition",
        "prodigalité",
        "RELOCALISER_ET_REAPPARIER",
        "Relocaliser « pitié » vers Z4 Compassion et supprimer le composé « sang-froid résolu » ; attrition (chagrin pénitent A−C−) ↔ prodigalité (élan généreux A+C+).",
    ),
    (20, "sanglot", 24, "tenue"): (
        "noirceur",
        "entêtement",
        "NORMALISER",
        "Retirer « sanglot » (lacrymal) et « tenue » (maintien) ; noirceur (chagrin sombre A−C−) ↔ entêtement (tenacité assertive A+C+).",
    ),
    (20, "éplorement", 24, "prestance"): (
        "enlisement",
        "libéralité",
        "NORMALISER",
        "Retirer « éplorement » (descriptif) et « prestance » (maintien social) ; enlisement (A−C−) ↔ libéralité (générosité assurée A+C+).",
    ),
    (24, "résolution", 20, "pleurs"): (
        "résolution",
        "débâcle",
        "NORMALISER",
        "Conserver « résolution » (#24) et remplacer le pluriel lacrymal « pleurs » par débâcle (effondrement chagrin A−C−).",
    ),
}


def _describe_axis_regime(pair: dict[str, Any], sat_a: dict[str, Any], sat_b: dict[str, Any]) -> str:
    aid = int(pair["ancre_a_id"])
    bid = int(pair["ancre_b_id"])
    if {aid, bid} == {13, 14}:
        return "Axe Y cinétique strict (C+ Mobilisation Enthousiasme ↔ C− Suspension Ennui)"
    if {aid, bid} == {15, 16}:
        return "Axe X épistémique strict (A− Charge Crainte ↔ A+ Décharge Curiosité)"
    if {aid, bid} == {25, 26}:
        return "Compensation diagonale (A−C+ Exaspération ↔ A+C− Détente)"
    if {aid, bid} == {27, 28}:
        return "Congruence diagonale (A+C+ Attrait ↔ A−C− Retrait)"
    ga = sat_a.get("gradient_profile") or {}
    gb = sat_b.get("gradient_profile") or {}
    return f"{ga.get('structural_axis', '?')} ({ga.get('epistemic_code', '?')}{ga.get('kinetic_code', '?')} ↔ {gb.get('epistemic_code', '?')}{gb.get('kinetic_code', '?')})"


def evaluate_lexical_unit_strict(
    term: str,
    base_flag: str | None = None,
) -> dict[str, Any]:
    """Critère 1 : Évalue strictement l'unité lexicale (nom commun simple non combiné + affect ressenti)."""
    tnorm = normalize_lexical_term(term)
    flag = base_flag or classify_lexical_audit_flag(term)
    reasons: list[str] = []
    if flag == "compound_term":
        reasons.append("terme composé / multi-mots / trait d'union")
    elif flag == "non_affective_candidate":
        reasons.append("non substantif ou non affectif dans l'audit lexical")
    if tnorm in SITUATIONAL_COGNITIVE_BEHAVIORAL_AUDIT:
        reasons.append(f"non affectif ressenti ({SITUATIONAL_COGNITIVE_BEHAVIORAL_AUDIT[tnorm]})")
    if tnorm in COLLOQUIAL_REGISTER_TERMS:
        reasons.append(f"registre familier/vulgaire ({COLLOQUIAL_REGISTER_TERMS[tnorm]})")
    strict_ok = (flag == "valid_affective_noun") and (tnorm not in SITUATIONAL_COGNITIVE_BEHAVIORAL_AUDIT) and (
        tnorm not in COLLOQUIAL_REGISTER_TERMS
    )
    return {
        "terme_fr": term,
        "terme_fr_norm": tnorm,
        "lexical_audit_flag": flag,
        "strict_affective_simple": strict_ok,
        "issue_reasons": reasons,
    }


def _evaluate_pair_record(
    pair: dict[str, Any],
    ea: dict[str, Any],
    eb: dict[str, Any],
    sat_a: dict[str, Any],
    sat_b: dict[str, Any],
) -> dict[str, Any]:
    z = int(pair["z"])
    aid = int(pair["ancre_a_id"])
    bid = int(pair["ancre_b_id"])
    ta_norm = str(pair["terme_a_norm"])
    tb_norm = str(pair["terme_b_norm"])

    eval_a = evaluate_lexical_unit_strict(ea["terme_fr"], sat_a.get("lexical_audit_flag"))
    eval_b = evaluate_lexical_unit_strict(eb["terme_fr"], sat_b.get("lexical_audit_flag"))
    both_simple = eval_a["strict_affective_simple"] and eval_b["strict_affective_simple"]

    lex_a = str(ea.get("antonyme_lexical_norm") or "")
    lex_b = str(eb.get("antonyme_lexical_norm") or "")
    lexical_bidirectional = (lex_a == tb_norm) and (lex_b == ta_norm)

    has_llm = ("LLM" in str(ea.get("origine_cloture") or "")) or ("LLM" in str(eb.get("origine_cloture") or ""))
    has_colloquial = (ta_norm in COLLOQUIAL_REGISTER_TERMS) or (tb_norm in COLLOQUIAL_REGISTER_TERMS)

    reloc_a = Z3_RELOCATION_DIAGNOSTICS.get(ta_norm) if z == 3 else None
    reloc_b = Z3_RELOCATION_DIAGNOSTICS.get(tb_norm) if z == 3 else None

    if z == 3:
        key = (aid, ta_norm, bid, tb_norm)
        if key in Z3_VALIDATED_KEYS:
            status = "VALIDEE"
            action = "CONSERVER"
            prop_a, prop_b = ea["terme_fr"], eb["terme_fr"]
            rationale = (
                "Noms communs simples affectifs authentiques, registres homogènes et "
                "antonymie formelle bidirectionnelle alignée sur l'axe L1."
            )
            if not lexical_bidirectional:
                rationale += f" (Note méta atlas : antonyme déclaré actuel {lex_a!r} / {lex_b!r} à aligner)."
        else:
            prop_a, prop_b, action, rationale = Z3_CURATED_PROPOSALS[key]
            if "RELOCALISER" in action:
                status = "A_RELOCALISER"
            elif "REAPPARIER" in action:
                status = "A_REAPPARIER"
            else:
                status = "A_NORMALISER"
    else:
        # Audit automatique systématique sur Z4 (300 paires) et Z5 (140 paires)
        key = (aid, ta_norm, bid, tb_norm)
        divergent_lex = not lexical_bidirectional
        if not both_simple:
            status = "A_NORMALISER"
            action = "NORMALISER"
            rationale = "Au moins un pôle est composé, non affectif ressenti ou de registre familier."
        elif divergent_lex:
            status = "A_REAPPARIER"
            action = "REAPPARIER"
            rationale = f"Antonymes lexicaux divergents ({lex_a!r} vs {lex_b!r}) à réaligner."
        elif has_llm:
            status = "A_REAPPARIER"
            action = "REAPPARIER"
            rationale = "Paire issue de compléments LLM à auditer sémantiquement."
        else:
            status = "VALIDEE"
            action = "CONSERVER"
            rationale = "Pôles en noms communs simples avec antonymie lexicale bidirectionnelle."
        prop_a, prop_b = None, None

    return {
        "z": z,
        "orbit_id": str(ea.get("d4_orbit_id") or ""),
        "multiplet_id": str(ea.get("d4_multiplet_id") or ""),
        "type_symetrie": str(pair["type_symetrie"]),
        "axis_regime": _describe_axis_regime(pair, sat_a, sat_b),
        "ancre_a_id": aid,
        "ancre_a_label": str(ea.get("ancre_label_fr") or ""),
        "terme_a": str(ea["terme_fr"]),
        "terme_a_norm": ta_norm,
        "lex_flag_a": eval_a["lexical_audit_flag"],
        "strict_a_ok": eval_a["strict_affective_simple"],
        "issues_a": eval_a["issue_reasons"],
        "origine_a": str(ea.get("origine_cloture") or ""),
        "antonyme_lex_a": str(ea.get("antonyme_lexical_fr") or ""),
        "ancre_b_id": bid,
        "ancre_b_label": str(eb.get("ancre_label_fr") or ""),
        "terme_b": str(eb["terme_fr"]),
        "terme_b_norm": tb_norm,
        "lex_flag_b": eval_b["lexical_audit_flag"],
        "strict_b_ok": eval_b["strict_affective_simple"],
        "issues_b": eval_b["issue_reasons"],
        "origine_b": str(eb.get("origine_cloture") or ""),
        "antonyme_lex_b": str(eb.get("antonyme_lexical_fr") or ""),
        "both_simple_affective": both_simple,
        "lexical_bidirectional": lexical_bidirectional,
        "has_llm_origin": has_llm,
        "has_colloquial_register": has_colloquial,
        "status": status,
        "action": action,
        "relocation_a": reloc_a,
        "relocation_b": reloc_b,
        "proposed_a": prop_a,
        "proposed_b": prop_b,
        "rationale": rationale,
    }


def _load_set4_terms(set4_csv: Path) -> set[str]:
    out: set[str] = set()
    if not set4_csv.is_file():
        return out
    with set4_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            for col in ("terme_a", "terme_b"):
                val = str(row.get(col) or "").strip()
                if val:
                    out.add(normalize_lexical_term(val))
    return out


def verify_z3_proposals_bijection(
    z3_records: list[dict[str, Any]],
    d4_entries: list[dict[str, Any]],
    anchors_by_id: dict[int, dict[str, Any]],
    set4_terms: set[str],
) -> dict[str, Any]:
    """
    Vérifie formellement que les propositions Z3 :
      1. sont toutes des noms communs simples non combinés affectifs (`valid_affective_noun`),
      2. n'introduisent aucun doublon ni collision sur les 1 250 termes D4, les 86 ancres canoniques
         ni les 70 termes Set 4,
      3. conservent un effectif exact de 1 250 termes uniques post-simulation.
    """
    canonical_norms = {normalize_lexical_term(str(n["label_fr"])) for n in anchors_by_id.values()}
    d4_norms = {str(e["terme_fr_norm"]) for e in d4_entries}
    if len(d4_norms) != 1250:
        raise ValueError(f"Effectif D4 inattendu : {len(d4_norms)} != 1250.")

    replaced_old_norms: set[str] = set()
    new_introduced_counts: Counter[str] = Counter()
    errors: list[str] = []

    simulated_map: dict[str, str] = {n: n for n in d4_norms}

    for rec in z3_records:
        if rec["status"] == "VALIDEE":
            continue
        pa = str(rec["proposed_a"] or "")
        pb = str(rec["proposed_b"] or "")
        if not pa or not pb:
            errors.append(f"Proposition manquante pour {rec['terme_a']} <-> {rec['terme_b']}.")
            continue
        for label, orig_norm in ((pa, rec["terme_a_norm"]), (pb, rec["terme_b_norm"])):
            if any(ch.isspace() for ch in label) or "-" in label or "'" in label or "\u2019" in label:
                errors.append(f"Terme proposé non monolexical simple : {label!r}.")
            if classify_lexical_audit_flag(label) != "valid_affective_noun":
                errors.append(f"Flag lexical invalide pour {label!r} : {classify_lexical_audit_flag(label)}.")
            pn = normalize_lexical_term(label)
            if pn in SITUATIONAL_COGNITIVE_BEHAVIORAL_AUDIT or pn in COLLOQUIAL_REGISTER_TERMS:
                errors.append(f"Terme proposé non conforme au critère affectif ressenti/registre : {label!r}.")
            if pn in canonical_norms:
                errors.append(f"Collision ancre canonique Base 86 : {label!r}.")
            if pn in set4_terms:
                errors.append(f"Collision terme Set 4 : {label!r}.")
            if pn != orig_norm:
                replaced_old_norms.add(orig_norm)
                new_introduced_counts[pn] += 1
                if pn in d4_norms:
                    errors.append(f"Collision avec terme D4 existant : {label!r}.")
            simulated_map[orig_norm] = pn

    dup_new = sorted(k for k, v in new_introduced_counts.items() if v > 1)
    if dup_new:
        errors.append(f"Termes proposés en doublon : {dup_new}.")

    simulated_terms = list(simulated_map.values())
    if len(set(simulated_terms)) != 1250:
        errors.append(f"Effectif unique simulé = {len(set(simulated_terms))} != 1250.")

    if errors:
        raise ValueError("Échec du contrôle de bijection Z3 :\n- " + "\n- ".join(errors))

    return {
        "bijection_ok": True,
        "canonical_anchors_intact": len(canonical_norms),
        "total_d4_terms_before": len(d4_norms),
        "total_d4_terms_simulated_after": len(set(simulated_terms)),
        "z3_pairs_audited": len(z3_records),
        "z3_pairs_validated": sum(1 for r in z3_records if r["status"] == "VALIDEE"),
        "z3_pairs_revised": sum(1 for r in z3_records if r["status"] != "VALIDEE"),
        "new_simple_terms_introduced": len(new_introduced_counts),
        "preserved_simple_terms_count": sum(
            1
            for r in z3_records
            if r["status"] != "VALIDEE"
            for pn, orig in (
                (normalize_lexical_term(r["proposed_a"]), r["terme_a_norm"]),
                (normalize_lexical_term(r["proposed_b"]), r["terme_b_norm"]),
            )
            if pn == orig
        ),
        "duplicates_found": [],
    }


def audit_z3_central_satellites(
    d4_entries: list[dict[str, Any]],
    sat_by_norm: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Audite les 27 satellites centraux Z3 (#12 Émoi) et leur antonyme lexical externe."""
    out: list[dict[str, Any]] = []
    for e in sorted(d4_entries, key=lambda x: str(x["terme_fr_norm"])):
        if int(e["z"]) != 3 or int(e["ancre_86_id"]) != 12 or e.get("is_anchor"):
            continue
        sat = sat_by_norm.get(str(e["terme_fr_norm"]), {})
        ev_self = evaluate_lexical_unit_strict(e["terme_fr"], sat.get("lexical_audit_flag"))
        ant_fr = str(e.get("antonyme_lexical_fr") or "")
        ev_ant = evaluate_lexical_unit_strict(ant_fr) if ant_fr else {"strict_affective_simple": False, "issue_reasons": ["manquant"]}
        out.append({
            "terme_fr": str(e["terme_fr"]),
            "terme_fr_norm": str(e["terme_fr_norm"]),
            "strict_self_ok": ev_self["strict_affective_simple"],
            "self_issues": ev_self["issue_reasons"],
            "antonyme_lexical_fr": ant_fr,
            "strict_ant_ok": ev_ant["strict_affective_simple"],
            "ant_issues": ev_ant["issue_reasons"],
            "status": "VALIDEE" if (ev_self["strict_affective_simple"] and ev_ant["strict_affective_simple"]) else "A_NORMALISER",
        })
    return out


def format_audit_markdown_report(payload: dict[str, Any]) -> str:
    """Produit le rapport structuré `reports/audit_antonymie_formelle_z3.md`."""
    lines: list[str] = []
    z3_summary = payload["z3_summary"]
    bij = payload["bijection_verification"]

    lines.append("# Audit et révision des correspondances involutives par antonymie formelle (Z3 en priorité, synthèse Z4–Z5)")
    lines.append("")
    lines.append(f"> *{payload['avertissement_heuristique']}*")
    lines.append("")
    lines.append("## 1. Synthèse exécutive & critères appliqués")
    lines.append("")
    lines.append(f"- **Statut de modification :** Rapport propositionnel en lecture seule — `config/d4_balanced_atlas.json` et `config/intermediate_anchors_z35.json` restent **strictement inchangés** avant validation.")
    lines.append(f"- **Paires périphériques auditées :** **{payload['global_summary']['total_peripheral_sat_pairs']}** au total (`Z3 = {z3_summary['total_pairs']}`, `Z4 = {payload['z4_summary']['total_pairs']}`, `Z5 = {payload['z5_summary']['total_pairs']}`), plus **{len(payload['z3_central'])}** satellites centraux Z3 (`#12 Émoi`).")
    lines.append(f"- **Bilan Z3 ({z3_summary['total_pairs']} paires périphériques) :** **{z3_summary['by_status'].get('VALIDEE', 0)}** `VALIDEE` | **{z3_summary['by_status'].get('A_NORMALISER', 0)}** `A_NORMALISER` | **{z3_summary['by_status'].get('A_REAPPARIER', 0)}** `A_REAPPARIER` | **{z3_summary['by_status'].get('A_RELOCALISER', 0)}** `A_RELOCALISER`.")
    lines.append(f"- **Contrôle de bijection post-propositions :** `{bij['bijection_ok']}` — **{bij['total_d4_terms_simulated_after']}** termes distincts / **86** ancres canoniques intactes / **{len(bij['duplicates_found'])}** doublon (**{bij['new_simple_terms_introduced']}** nouveaux noms communs simples affectifs proposés).")
    lines.append("")
    lines.append("### Rappel des 3 critères stricts")
    lines.append("1. **Unité lexicale :** noms communs français simples non combinés (0 espace, 0 trait d'union, 0 apostrophe), singuliers et ressentis (*« éprouver / ressentir de la/du/de l'[X] »*, hors cognitif/situationnel/comportemental et hors registre argotique).")
    lines.append("2. **Antonymie formelle bidirectionnelle :** alignement symétrique entre régimes CARTOGRAFFECT ($Y$ cinétique $C+ \\leftrightarrow C-$ et NON valence hédonique ; $X$ épistémique $A- \\leftrightarrow A+$ ; Congruence $A+C+ \\leftrightarrow A-C-$ ; Compensation $A-C+ \\leftrightarrow A+C-$).")
    lines.append("3. **Cohérence d'axe / arête L1 :** repérage des termes mal localisés à réassigner sur une arête adjacente ou une strate/axe plus juste.")
    lines.append("")

    orbit_titles = {
        "Z3_AXIAL": "## 2. Orbite Z3_AXIAL — Ennui / Enthousiasme / Crainte / Curiosité (20 paires)",
        "Z3_DIAGONAL": "## 3. Orbite Z3_DIAGONAL — Exaspération / Détente & Attrait / Retrait (50 paires)",
        "Z3_LAT_1_3": "## 4. Orbite Z3_LAT_1_3 — Consternation / Émerveillement, Euphorie / Effroi, Panique / Soulagement & Aplomb / Chagrin (48 paires)",
    }

    for orb in ("Z3_AXIAL", "Z3_DIAGONAL", "Z3_LAT_1_3"):
        recs = [r for r in payload["z3_pairs"] if r["orbit_id"] == orb]
        val_recs = [r for r in recs if r["status"] == "VALIDEE"]
        rev_recs = [r for r in recs if r["status"] != "VALIDEE"]

        lines.append(orbit_titles[orb])
        lines.append("")
        lines.append(f"- **Validées :** {len(val_recs)} paire(s) · **À réviser (normaliser / réapparier / relocaliser) :** {len(rev_recs)} paire(s).")
        lines.append("")

        lines.append("### Paires actuelles validées")
        lines.append("")
        if val_recs:
            lines.append("| Multiplet | Arête / Axe | Pôle A (`terme_a`) | Pôle B (`terme_b`) | Statut |")
            lines.append("|---|---|---|---|---|")
            for r in val_recs:
                lines.append(
                    f"| `{r['multiplet_id']}` | #{r['ancre_a_id']} {r['ancre_a_label']} ↔ #{r['ancre_b_id']} {r['ancre_b_label']} | **{r['terme_a']}** | **{r['terme_b']}** | `{r['status']}` |"
                )
        else:
            lines.append("_Aucune paire validée sans réserve sur cette orbite._")
        lines.append("")

        lines.append("### Paires à normaliser, réapparier ou relocaliser (propositions en noms communs simples)")
        lines.append("")
        lines.append("| Multiplet | Pôle A → B actuels | Statut | Anomalie(s) détectée(s) | Proposition simple A ↔ B | Justification & relocalisation |")
        lines.append("|---|---|---|---|---|---|")
        for r in rev_recs:
            issues = []
            if r["issues_a"]:
                issues.append(f"A: {', '.join(r['issues_a'])}")
            if r["issues_b"]:
                issues.append(f"B: {', '.join(r['issues_b'])}")
            if not r["lexical_bidirectional"]:
                issues.append(f"asymétrie lex. (`{r['antonyme_lex_a']}` / `{r['antonyme_lex_b']}`)")
            issue_txt = " ; ".join(issues) if issues else "divergence de registre/axe"
            reloc_note = ""
            for rel in (r["relocation_a"], r["relocation_b"]):
                if rel:
                    reloc_note += f" **[Reloc → {rel['recommended_edge']}]**"
            lines.append(
                f"| `{r['multiplet_id']}` | #{r['ancre_a_id']} {r['ancre_a_label']} « {r['terme_a']} » ↔ #{r['ancre_b_id']} {r['ancre_b_label']} « {r['terme_b']} » | `{r['status']}` | {issue_txt} | **{r['proposed_a']} ↔ {r['proposed_b']}** | {r['rationale']}{reloc_note} |"
            )
        lines.append("")

    # Section 5 : Relocalisations d'axe / arête en Z3
    lines.append("## 5. Diagnostics de relocalisation d'axe / arête L1 en Z3 (Critère 3)")
    lines.append("")
    lines.append("| Terme | Position actuelle | Relocalisation proposée | Justification CARTOGRAFFECT |")
    lines.append("|---|---|---|---|")
    for tnorm, info in sorted(Z3_RELOCATION_DIAGNOSTICS.items()):
        lines.append(
            f"| **{tnorm}** | {info['current_edge']} | {info['recommended_edge']} | {info['rationale']} |"
        )
    lines.append("")

    # Section 6 : Satellites centraux Z3 (#12 Émoi)
    cen_val = [c for c in payload["z3_central"] if c["status"] == "VALIDEE"]
    cen_rev = [c for c in payload["z3_central"] if c["status"] != "VALIDEE"]
    lines.append(f"## 6. Audit du noyau central Z3 (`#12 Émoi`, {len(payload['z3_central'])} satellites)")
    lines.append("")
    lines.append(f"- **{len(cen_val)}** paires `terme ↔ antonyme externe` valides en noms communs simples ; **{len(cen_rev)}** à normaliser (antonymes composés ou non affectifs).")
    lines.append("")
    if cen_rev:
        lines.append("| Satellite (`#12 Émoi`) | Antonyme lexical actuel | Anomalie détectée |")
        lines.append("|---|---|---|")
        for c in cen_rev:
            iss = []
            if c["self_issues"]:
                iss.append("sat: " + ", ".join(c["self_issues"]))
            if c["ant_issues"]:
                iss.append("ant: " + ", ".join(c["ant_issues"]))
            lines.append(f"| **{c['terme_fr']}** | `{c['antonyme_lexical_fr']}` | {'; '.join(iss)} |")
        lines.append("")

    # Section 7 : Synthèse Z4–Z5
    lines.append("## 7. Synthèse d'audit automatisé sur Z4 (300 paires) et Z5 (140 paires)")
    lines.append("")
    lines.append("| Strate / Orbite | Paires périph. | `VALIDEE` | `A_NORMALISER` | `A_REAPPARIER` | Composés impliqués | Asymétries lex. | Exemples prioritaires à réviser |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for zkey in ("z4_summary", "z5_summary"):
        zs = payload[zkey]
        for orb_id, ob in sorted(zs["by_orbit"].items()):
            samples = ", ".join(ob["sample_flagged"][:3])
            lines.append(
                f"| `{orb_id}` | {ob['total']} | {ob['by_status'].get('VALIDEE', 0)} | {ob['by_status'].get('A_NORMALISER', 0)} | {ob['by_status'].get('A_REAPPARIER', 0)} | {ob['compound_involved']} | {ob['lex_asymmetry']} | {samples} |"
            )
    lines.append("")
    return "\n".join(lines) + "\n"


def run_audit(
    *,
    d4_atlas_json: Path = DEFAULT_D4_ATLAS_JSON,
    intermediate_json: Path = DEFAULT_INTERMEDIATE_OUT_JSON,
    bassins_json: Path = DEFAULT_BASSINS_JSON,
    set4_csv: Path = DEFAULT_SET4_CSV,
    out_md: Path = DEFAULT_OUT_MD,
    out_json: Path = DEFAULT_OUT_JSON,
    require_inputs: bool = False,
) -> dict[str, Any] | None:
    missing = [
        _rel_posix(p)
        for p in (d4_atlas_json, intermediate_json, bassins_json)
        if not p.is_file()
    ]
    if missing:
        msg = f"[SKIP] Fichier(s) requis absent(s) : {missing}"
        print(msg)
        if require_inputs:
            raise FileNotFoundError(msg)
        return None

    d4_data = json.loads(d4_atlas_json.read_text(encoding="utf-8"))
    interm_data = json.loads(intermediate_json.read_text(encoding="utf-8"))
    anchors_by_id = load_anchors_from_bassins(bassins_json)
    set4_terms = _load_set4_terms(set4_csv)

    d4_entries = list(d4_data.get("entrees") or [])
    ent_by_norm = {str(e["terme_fr_norm"]): e for e in d4_entries}
    sat_by_norm = {str(s["terme_fr_norm"]): s for s in interm_data.get("satellites", [])}

    all_records: list[dict[str, Any]] = []
    for p in d4_data.get("paires_peripheriques", []):
        ea = ent_by_norm[str(p["terme_a_norm"])]
        eb = ent_by_norm[str(p["terme_b_norm"])]
        if ea.get("is_anchor") or eb.get("is_anchor"):
            continue
        sa = sat_by_norm[str(p["terme_a_norm"])]
        sb = sat_by_norm[str(p["terme_b_norm"])]
        all_records.append(_evaluate_pair_record(p, ea, eb, sa, sb))

    z3_records = sorted(
        [r for r in all_records if r["z"] == 3],
        key=lambda r: (r["orbit_id"], r["multiplet_id"], r["ancre_a_id"], r["terme_a_norm"]),
    )
    z4_records = [r for r in all_records if r["z"] == 4]
    z5_records = [r for r in all_records if r["z"] == 5]

    bijection_check = verify_z3_proposals_bijection(
        z3_records=z3_records,
        d4_entries=d4_entries,
        anchors_by_id=anchors_by_id,
        set4_terms=set4_terms,
    )
    z3_central = audit_z3_central_satellites(d4_entries, sat_by_norm)

    def _summarize_stratum(recs: list[dict[str, Any]]) -> dict[str, Any]:
        by_status = Counter(r["status"] for r in recs)
        by_orb: dict[str, dict[str, Any]] = {}
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in recs:
            grouped[r["orbit_id"]].append(r)
        for orb_id, items in sorted(grouped.items()):
            st_c = Counter(i["status"] for i in items)
            comp_cnt = sum(
                1 for i in items if i["lex_flag_a"] == "compound_term" or i["lex_flag_b"] == "compound_term"
            )
            asym_cnt = sum(1 for i in items if not i["lexical_bidirectional"])
            sample_flagged = [
                f"{i['terme_a']} ↔ {i['terme_b']}"
                for i in sorted(items, key=lambda x: (x["status"] == "VALIDEE", x["terme_a_norm"]))
                if i["status"] != "VALIDEE"
            ][:5]
            by_orb[orb_id] = {
                "total": len(items),
                "by_status": dict(sorted(st_c.items())),
                "compound_involved": comp_cnt,
                "lex_asymmetry": asym_cnt,
                "sample_flagged": sample_flagged,
            }
        return {
            "total_pairs": len(recs),
            "by_status": dict(sorted(by_status.items())),
            "by_orbit": by_orb,
        }

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "report_type": "audit_formal_antonymy_z35",
        "avertissement_heuristique": HEURISTIC_DISCLAIMER,
        "source_files_read_only": {
            "d4_balanced_atlas": _rel_posix(d4_atlas_json),
            "intermediate_anchors_z35": _rel_posix(intermediate_json),
            "bassins_86": _rel_posix(bassins_json),
        },
        "global_summary": {
            "total_peripheral_sat_pairs": len(all_records),
            "z3_pairs": len(z3_records),
            "z4_pairs": len(z4_records),
            "z5_pairs": len(z5_records),
            "z3_central_sats": len(z3_central),
        },
        "z3_summary": _summarize_stratum(z3_records),
        "z4_summary": _summarize_stratum(z4_records),
        "z5_summary": _summarize_stratum(z5_records),
        "bijection_verification": bijection_check,
        "relocation_diagnostics_z3": Z3_RELOCATION_DIAGNOSTICS,
        "z3_pairs": z3_records,
        "z3_central": z3_central,
        "z4_z5_flagged_pairs": [r for r in (z4_records + z5_records) if r["status"] != "VALIDEE"],
    }

    md_text = format_audit_markdown_report(payload)
    json_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    _write_text_atomic(out_md, md_text)
    _write_text_atomic(out_json, json_text)

    sha_md = hashlib.sha256(out_md.read_bytes()).hexdigest()
    sha_json = hashlib.sha256(out_json.read_bytes()).hexdigest()
    return {
        "out_md": _rel_posix(out_md),
        "out_json": _rel_posix(out_json),
        "sha256_md": sha_md,
        "sha256_json": sha_json,
        "z3_summary": payload["z3_summary"],
        "z4_summary": payload["z4_summary"],
        "z5_summary": payload["z5_summary"],
        "bijection_verification": bijection_check,
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Audit non destructif par antonymie formelle (Z3 prioritaire, synthèse Z4–Z5)."
    )
    parser.add_argument("--d4-atlas", type=Path, default=DEFAULT_D4_ATLAS_JSON)
    parser.add_argument("--intermediate-anchors", type=Path, default=DEFAULT_INTERMEDIATE_OUT_JSON)
    parser.add_argument("--bassins-json", type=Path, default=DEFAULT_BASSINS_JSON)
    parser.add_argument("--set4-csv", type=Path, default=DEFAULT_SET4_CSV)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--require-inputs", action="store_true")
    args = parser.parse_args(argv)

    res = run_audit(
        d4_atlas_json=args.d4_atlas,
        intermediate_json=args.intermediate_anchors,
        bassins_json=args.bassins_json,
        set4_csv=args.set4_csv,
        out_md=args.out_md,
        out_json=args.out_json,
        require_inputs=args.require_inputs,
    )
    if res is None:
        return 0

    z3s = res["z3_summary"]
    bij = res["bijection_verification"]
    print(
        f"WROTE {res['out_md']} (sha256={res['sha256_md'][:16]}...) "
        f"& {res['out_json']} (sha256={res['sha256_json'][:16]}...)"
    )
    print(
        f"Z3 AUDIT ({z3s['total_pairs']} paires) : {z3s['by_status']} | "
        f"bijection_ok={bij['bijection_ok']} (1250 termes, 0 doublon, {bij['new_simple_terms_introduced']} nouveaux)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
