#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Générateur déterministe du visualiseur CARTOGRAFFECT — Tableau 1b 2D / 3D (v3.0.0).

Source canonique unique :
  - `docs/01-Article_Cartograffect.md` (Tableau 1a & Tableau 1b, Z ∈ {0..5},
    17 sous-secteurs FunctionalSubsector, 8 paires antagonistes conjuguées,
    110 repères canoniques et structurés, Option 1A / 2a / 3b).

Zéro corpus tiers externe (0 DIMA, 0 NRC-VAD, 0 FANCat).
Produit de manière 100 % déterministe (UTF-8, LF, zéro CDN, zéro horodatage) :
  - `exports/tableau1b_v3.json` (CC-BY-4.0)
  - `exports/cartograffect_tableau1b_2d3d.html` (AGPL-3.0-or-later)
  - Optionnellement `--web-dir` pour synchroniser `data/tableau1b_v3.json`,
    `css/tableau1b_explorer.css` et `js/tableau1b_explorer.js`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any


THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
DEFAULT_ARTICLE_MD = REPO_ROOT / "docs" / "01-Article_Cartograffect.md"
DEFAULT_JSON_OUT = REPO_ROOT / "exports" / "tableau1b_v3.json"
DEFAULT_HTML_OUT = REPO_ROOT / "exports" / "cartograffect_tableau1b_2d3d.html"


# =============================================================================
# 1. DÉFINITION NORMATIVE v3.0.0 (TABLEAU 1a + TABLEAU 1b + LEAN 4)
# =============================================================================

STRATA_META: list[dict[str, Any]] = [
    {
        "z": 0,
        "radius_l1": 0,
        "name_fr": "Point de Veille",
        "name_en": "Wake Point",
        "operator_fr": "Point de Veille",
        "operator_en": "Wake Point",
        "status": "fondation_canonique",
        "status_label_fr": "Fondation canonique formelle (Lean 4)",
        "status_label_en": "Formal canonical foundation (Lean 4)",
        "register_fr": "Équilibre basal",
        "register_en": "Basal equilibrium",
        "object_fr": "Maintien homéostatique sous-seuil",
        "object_en": "Sub-threshold homeostatic maintenance",
        "desc_fr": "Origine structurale (0, 0, 0) et attracteur de repos allostatique de fond.",
        "desc_en": "Structural origin (0, 0, 0) and basal allostatic resting attractor.",
    },
    {
        "z": 1,
        "radius_l1": 0,
        "name_fr": "Surprise",
        "name_en": "Surprise",
        "operator_fr": "Surprise",
        "operator_en": "Surprise",
        "status": "fondation_canonique",
        "status_label_fr": "Fondation canonique formelle (Lean 4)",
        "status_label_en": "Formal canonical foundation (Lean 4)",
        "register_fr": "Alarme ascendante",
        "register_en": "Ascending alarm",
        "object_fr": "Détection d'un écart imprévu brut",
        "object_en": "Raw unexpected prediction-error detection",
        "desc_fr": "Opérateur ascendant de rupture (0, 0, 1) avant toute orientation sur X et Y.",
        "desc_en": "Ascending rupture operator (0, 0, 1) prior to any X/Y orientation.",
    },
    {
        "z": 2,
        "radius_l1": 2,
        "name_fr": "Affects primaires",
        "name_en": "Primary Affects",
        "operator_fr": "Anticipation",
        "operator_en": "Anticipation",
        "status": "fondation_canonique",
        "status_label_fr": "Fondation canonique formelle (Lean 4 + Rolls 2×2)",
        "status_label_en": "Formal canonical foundation (Lean 4 + Rolls 2×2)",
        "register_fr": "Affects primaires",
        "register_en": "Primary affects",
        "object_fr": "Réaction prélinguistique immédiate & matrice de Rolls (Rew±/Pun±)",
        "object_en": "Immediate pre-linguistic reaction & Rolls 2×2 matrix (Rew±/Pun±)",
        "desc_fr": "Couronne canonique R = 2 autour d'Anticipation (0, 0, 2) : 4 axiales (dont Peur/Tristesse instables P2) et 4 diagonales de Rolls.",
        "desc_en": "Canonical crown R = 2 around Anticipation (0, 0, 2): 4 axials (Fear/Sadness P2-unstable) and 4 Rolls diagonals.",
    },
    {
        "z": 3,
        "radius_l1": 4,
        "name_fr": "Émotions réactives",
        "name_en": "Reactive Emotions",
        "operator_fr": "Émoi",
        "operator_en": "Stir",
        "status": "taxonomie_etude1",
        "status_label_fr": "Taxonomie structurée (testable Étude 1)",
        "status_label_en": "Structured taxonomy (testable Study 1)",
        "register_fr": "Émotions réactives",
        "register_en": "Reactive emotions",
        "object_fr": "Cause inférée et situation immédiate",
        "object_en": "Inferred cause and immediate situation",
        "desc_fr": "Surface pleine |X| + |Y| ≤ 4 autour d'Émoi (0, 0, 3) : 16 rayons directionnels × 2 régimes radiaux (A haut / A bas).",
        "desc_en": "Filled surface |X| + |Y| ≤ 4 around Stir (0, 0, 3): 16 directional rays × 2 radial tiers (high A / low A).",
    },
    {
        "z": 4,
        "radius_l1": 6,
        "name_fr": "Sentiments réflexifs",
        "name_en": "Reflexive Feelings",
        "operator_fr": "Réserve",
        "operator_en": "Reserve",
        "status": "taxonomie_etude1",
        "status_label_fr": "Taxonomie structurée (testable Étude 1)",
        "status_label_en": "Structured taxonomy (testable Study 1)",
        "register_fr": "Sentiments réflexifs",
        "register_en": "Reflexive feelings",
        "object_fr": "Modèle de soi et relation à autrui",
        "object_en": "Self-model and relation to others",
        "desc_fr": "Surface pleine |X| + |Y| ≤ 6 autour de Réserve (0, 0, 4) — coupe de référence de la Figure 4.",
        "desc_en": "Filled surface |X| + |Y| ≤ 6 around Reserve (0, 0, 4) — Figure 4 reference cross-section.",
    },
    {
        "z": 5,
        "radius_l1": 8,
        "name_fr": "Dispositions & humeurs",
        "name_en": "Dispositions & Moods",
        "operator_fr": "Recul",
        "operator_en": "Stepping back",
        "status": "taxonomie_etude1",
        "status_label_fr": "Taxonomie structurée (testable Étude 1)",
        "status_label_en": "Structured taxonomy (testable Study 1)",
        "register_fr": "Dispositions / humeurs",
        "register_en": "Dispositions / moods",
        "object_fr": "Prévisibilité globale du monde",
        "object_en": "Global predictability of the world",
        "desc_fr": "Surface pleine |X| + |Y| ≤ 8 autour de Recul (0, 0, 5) : hyperparamètres lents des schémas affectifs durables.",
        "desc_en": "Filled surface |X| + |Y| ≤ 8 around Stepping back (0, 0, 5): slow hyperparameters of enduring affective priors.",
    },
]

# 8 paires antagonistes conjuguées (16 rayons périphériques) + centre fixe = 17 sous-secteurs Lean 4.
# Coordonnées unitaires L1 (|u_x| + |u_y| = 1) alignées sur AffectiveTaxonomy.lean & Figure 4.
PAIRS_SPEC: list[dict[str, Any]] = [
    {
        "pair_code": "A1",
        "block": "Bloc A",
        "block_label_fr": "Paires axiales et diagonales",
        "block_label_en": "Axial and diagonal pairs",
        "symmetry_type": "INVERSION_CENTRALE",
        "symmetry_label_fr": "Inversion centrale exacte (-X, -Y, Z)",
        "symmetry_label_en": "Exact central inversion (-X, -Y, Z)",
        "geometry": "axial",
        "pair_color": "#38bdf8",
        "pole_a": {
            "side": "first",
            "subsector_lean": "axialExpectationPos",
            "ray_label_fr": "Axe +X",
            "ray_label_en": "Axis +X",
            "ux": 1.0,
            "uy": 0.0,
            "quadrant": "Axis",
            "group_fr": "Attente +",
            "group_en": "Expectation +",
            "z2": {"fr": "Courage", "en": "Courage", "a": 0.72, "rolls": None, "p2_unstable": False},
            "z3": {
                "hi": {"fr": "Audace", "en": "Boldness", "a": 0.92},
                "lo": {"fr": "Curiosité", "en": "Curiosity", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Détermination", "en": "Determination", "a": 0.92},
                "lo": {"fr": "Confiance", "en": "Trust / Confidence", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Conviction", "en": "Conviction", "a": 0.92},
                "lo": {"fr": "Lucidité", "en": "Lucidity", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "axialExpectationNeg",
            "ray_label_fr": "Axe -X",
            "ray_label_en": "Axis -X",
            "ux": -1.0,
            "uy": 0.0,
            "quadrant": "Axis",
            "group_fr": "Attente −",
            "group_en": "Expectation −",
            "z2": {"fr": "Peur", "en": "Fear", "a": 0.86, "rolls": None, "p2_unstable": True},
            "z3": {
                "hi": {"fr": "Frayeur", "en": "Fright", "a": 0.92},
                "lo": {"fr": "Inquiétude", "en": "Worry", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Effroi", "en": "Dread", "a": 0.92},
                "lo": {"fr": "Méfiance", "en": "Distrust", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Épouvante", "en": "Horror / Terror-dread", "a": 0.92},
                "lo": {"fr": "Insécurité", "en": "Insecurity", "a": 0.40},
            },
        },
    },
    {
        "pair_code": "A2",
        "block": "Bloc A",
        "block_label_fr": "Paires axiales et diagonales",
        "block_label_en": "Axial and diagonal pairs",
        "symmetry_type": "INVERSION_CENTRALE",
        "symmetry_label_fr": "Inversion centrale exacte (-X, -Y, Z)",
        "symmetry_label_en": "Exact central inversion (-X, -Y, Z)",
        "geometry": "axial",
        "pair_color": "#a855f7",
        "pole_a": {
            "side": "first",
            "subsector_lean": "axialControlPos",
            "ray_label_fr": "Axe +Y",
            "ray_label_en": "Axis +Y",
            "ux": 0.0,
            "uy": 1.0,
            "quadrant": "Axis",
            "group_fr": "Contrôle +",
            "group_en": "Control +",
            "z2": {"fr": "Joie", "en": "Joy", "a": 0.78, "rolls": None, "p2_unstable": False},
            "z3": {
                "hi": {"fr": "Allégresse", "en": "Elation", "a": 0.92},
                "lo": {"fr": "Contentement", "en": "Contentment", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Euphorie", "en": "Euphoria", "a": 0.92},
                "lo": {"fr": "Bien-être", "en": "Well-being", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Jubilation", "en": "Jubilation", "a": 0.92},
                "lo": {"fr": "Épanouissement", "en": "Flourishing", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "axialControlNeg",
            "ray_label_fr": "Axe -Y",
            "ray_label_en": "Axis -Y",
            "ux": 0.0,
            "uy": -1.0,
            "quadrant": "Axis",
            "group_fr": "Contrôle −",
            "group_en": "Control −",
            "z2": {"fr": "Tristesse", "en": "Sadness", "a": 0.56, "rolls": None, "p2_unstable": True},
            "z3": {
                "hi": {"fr": "Chagrin", "en": "Grief / Sorrow", "a": 0.92},
                "lo": {"fr": "Mélancolie", "en": "Melancholy", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Affliction", "en": "Affliction", "a": 0.92},
                "lo": {"fr": "Lassitude", "en": "Weariness", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Désolation", "en": "Desolation", "a": 0.92},
                "lo": {"fr": "Abattement", "en": "Dejection", "a": 0.40},
            },
        },
    },
    {
        "pair_code": "D1",
        "block": "Bloc A",
        "block_label_fr": "Paires axiales et diagonales",
        "block_label_en": "Axial and diagonal pairs",
        "symmetry_type": "INVERSION_CENTRALE",
        "symmetry_label_fr": "Inversion centrale exacte (-X, -Y, Z)",
        "symmetry_label_en": "Exact central inversion (-X, -Y, Z)",
        "geometry": "diagonal",
        "pair_color": "#10b981",
        "pole_a": {
            "side": "first",
            "subsector_lean": "diagonalSynergyPos",
            "ray_label_fr": "Diag. Q1 (+X, +Y)",
            "ray_label_en": "Diag. Q1 (+X, +Y)",
            "ux": 0.5,
            "uy": 0.5,
            "quadrant": "Q1",
            "group_fr": "Synergie +",
            "group_en": "Synergy +",
            "z2": {"fr": "Désir", "en": "Desire", "a": 0.82, "rolls": "Rew+", "p2_unstable": False},
            "z3": {
                "hi": {"fr": "Enthousiasme", "en": "Enthusiasm", "a": 0.92},
                "lo": {"fr": "Attrait", "en": "Attraction", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Passion", "en": "Passion", "a": 0.92},
                "lo": {"fr": "Affection", "en": "Affection", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Amour", "en": "Love", "a": 0.92},
                "lo": {"fr": "Attachement", "en": "Attachment", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "diagonalSynergyNeg",
            "ray_label_fr": "Diag. Q3 (-X, -Y)",
            "ray_label_en": "Diag. Q3 (-X, -Y)",
            "ux": -0.5,
            "uy": -0.5,
            "quadrant": "Q3",
            "group_fr": "Synergie −",
            "group_en": "Synergy −",
            "z2": {"fr": "Dégoût", "en": "Disgust", "a": 0.76, "rolls": "Pun+", "p2_unstable": False},
            "z3": {
                "hi": {"fr": "Révulsion", "en": "Revulsion", "a": 0.92},
                "lo": {"fr": "Malaise", "en": "Unease", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Aversion", "en": "Aversion", "a": 0.92},
                "lo": {"fr": "Écœurement", "en": "Loathing", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Répulsion", "en": "Repulsion", "a": 0.92},
                "lo": {"fr": "Rejet durable", "en": "Enduring rejection", "a": 0.40},
            },
        },
    },
    {
        "pair_code": "D2",
        "block": "Bloc A",
        "block_label_fr": "Paires axiales et diagonales",
        "block_label_en": "Axial and diagonal pairs",
        "symmetry_type": "INVERSION_CENTRALE",
        "symmetry_label_fr": "Inversion centrale exacte (-X, -Y, Z)",
        "symmetry_label_en": "Exact central inversion (-X, -Y, Z)",
        "geometry": "diagonal",
        "pair_color": "#f59e0b",
        "pole_a": {
            "side": "first",
            "subsector_lean": "diagonalAgenticConfront",
            "ray_label_fr": "Diag. Q2 (-X, +Y)",
            "ray_label_en": "Diag. Q2 (-X, +Y)",
            "ux": -0.5,
            "uy": 0.5,
            "quadrant": "Q2",
            "group_fr": "Affrontement",
            "group_en": "Agentic confrontation",
            "z2": {"fr": "Colère", "en": "Anger", "a": 0.90, "rolls": "Rew−", "p2_unstable": False},
            "z3": {
                "hi": {"fr": "Exaspération", "en": "Exasperation", "a": 0.92},
                "lo": {"fr": "Agacement", "en": "Annoyance", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Rage", "en": "Rage", "a": 0.92},
                "lo": {"fr": "Contrariété", "en": "Vexation", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Haine", "en": "Hatred", "a": 0.92},
                "lo": {"fr": "Rancœur", "en": "Rancor", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "diagonalAccommodation",
            "ray_label_fr": "Diag. Q4 (+X, -Y)",
            "ray_label_en": "Diag. Q4 (+X, -Y)",
            "ux": 0.5,
            "uy": -0.5,
            "quadrant": "Q4",
            "group_fr": "Accommodation",
            "group_en": "Accommodation",
            "z2": {"fr": "Calme", "en": "Calm", "a": 0.35, "rolls": "Pun−", "p2_unstable": False},
            "z3": {
                "hi": {"fr": "Délivrance", "en": "Deliverance", "a": 0.92},
                "lo": {"fr": "Apaisement", "en": "Soothing", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Soulagement", "en": "Relief", "a": 0.92},
                "lo": {"fr": "Quiétude", "en": "Quietude", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Sagesse apaisée", "en": "Appeased wisdom", "a": 0.92},
                "lo": {"fr": "Paix intérieure", "en": "Inner peace", "a": 0.40},
            },
        },
    },
    {
        "pair_code": "L1",
        "block": "Bloc B",
        "block_label_fr": "Paires latérales contralatérales",
        "block_label_en": "Contralateral lateral pairs",
        "symmetry_type": "ECHANGE_CONTRALATERAL",
        "symmetry_label_fr": "Échange contralatéral |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "symmetry_label_en": "Contralateral swap |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "geometry": "lateral",
        "pair_color": "#eab308",
        "pole_a": {
            "side": "first",
            "subsector_lean": "lateralEpistemicMastery",
            "ray_label_fr": "Q1 dom. +X (+b, +a)",
            "ray_label_en": "Q1 dom. +X (+b, +a)",
            "ux": 2.0 / 3.0,
            "uy": 1.0 / 3.0,
            "quadrant": "Q1",
            "group_fr": "Attente + (lat.)",
            "group_en": "Expectation + (lat.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Élan", "en": "Drive / Surge", "a": 0.92},
                "lo": {"fr": "Satisfaction", "en": "Satisfaction", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Fierté", "en": "Pride", "a": 0.90},
                "lo": {"fr": "Estime", "en": "Self-esteem", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Optimisme actif", "en": "Active optimism", "a": 0.92},
                "lo": {"fr": "Espoir", "en": "Hope", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "lateralAversiveDistress",
            "ray_label_fr": "Q3 dom. -Y (-a, -b)",
            "ray_label_en": "Q3 dom. -Y (-a, -b)",
            "ux": -1.0 / 3.0,
            "uy": -2.0 / 3.0,
            "quadrant": "Q3",
            "group_fr": "Contrôle − (lat.)",
            "group_en": "Control − (lat.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Déception vive", "en": "Sharp disappointment", "a": 0.92},
                "lo": {"fr": "Découragement", "en": "Discouragement", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Honte", "en": "Shame", "a": 0.90},
                "lo": {"fr": "Résignation", "en": "Resignation", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Désespoir", "en": "Despair", "a": 0.92},
                "lo": {"fr": "Apathie", "en": "Apathy", "a": 0.40},
            },
        },
    },
    {
        "pair_code": "L2",
        "block": "Bloc B",
        "block_label_fr": "Paires latérales contralatérales",
        "block_label_en": "Contralateral lateral pairs",
        "symmetry_type": "ECHANGE_CONTRALATERAL",
        "symmetry_label_fr": "Échange contralatéral |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "symmetry_label_en": "Contralateral swap |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "geometry": "lateral",
        "pair_color": "#14b8a6",
        "pole_a": {
            "side": "first",
            "subsector_lean": "lateralApproachSynergy",
            "ray_label_fr": "Q1 dom. +Y (+a, +b)",
            "ray_label_en": "Q1 dom. +Y (+a, +b)",
            "ux": 1.0 / 3.0,
            "uy": 2.0 / 3.0,
            "quadrant": "Q1",
            "group_fr": "Contrôle + (lat.)",
            "group_en": "Control + (lat.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Assurance", "en": "Assurance", "a": 0.92},
                "lo": {"fr": "Plaisir paisible", "en": "Peaceful pleasure", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Exaltation", "en": "Exaltation", "a": 0.92},
                "lo": {"fr": "Sérénité", "en": "Serenity", "a": 0.38},
            },
            "z5": {
                "hi": {"fr": "Plénitude", "en": "Fulfillment", "a": 0.92},
                "lo": {"fr": "Sécurité", "en": "Safety / Security", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "lateralEpistemicClosure",
            "ray_label_fr": "Q3 dom. -X (-b, -a)",
            "ray_label_en": "Q3 dom. -X (-b, -a)",
            "ux": -2.0 / 3.0,
            "uy": -1.0 / 3.0,
            "quadrant": "Q3",
            "group_fr": "Attente − (lat.)",
            "group_en": "Expectation − (lat.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Alarme", "en": "Alarm", "a": 0.92},
                "lo": {"fr": "Anxiété", "en": "Anxiety", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Angoisse", "en": "Anguish", "a": 0.92},
                "lo": {"fr": "Appréhension diffuse", "en": "Diffuse apprehension", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Terreur", "en": "Terror", "a": 0.92},
                "lo": {"fr": "Tourment", "en": "Torment", "a": 0.40},
            },
        },
    },
    {
        "pair_code": "L3",
        "block": "Bloc B",
        "block_label_fr": "Paires latérales contralatérales",
        "block_label_en": "Contralateral lateral pairs",
        "symmetry_type": "ECHANGE_CONTRALATERAL",
        "symmetry_label_fr": "Échange contralatéral |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "symmetry_label_en": "Contralateral swap |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "geometry": "lateral",
        "pair_color": "#f43f5e",
        "pole_a": {
            "side": "first",
            "subsector_lean": "lateralAgenticConfront",
            "ray_label_fr": "Q2 dom. +Y (-a, +b)",
            "ray_label_en": "Q2 dom. +Y (-a, +b)",
            "ux": -1.0 / 3.0,
            "uy": 2.0 / 3.0,
            "quadrant": "Q2",
            "group_fr": "Contrôle + (affr.)",
            "group_en": "Control + (confront.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Frustration", "en": "Frustration", "a": 0.92},
                "lo": {"fr": "Opposition", "en": "Opposition", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Hostilité", "en": "Hostility", "a": 0.92},
                "lo": {"fr": "Ressentiment", "en": "Resentment", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Révolte", "en": "Revolt", "a": 0.92},
                "lo": {"fr": "Amertume", "en": "Bitterness", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "lateralReceptiveAccomm",
            "ray_label_fr": "Q4 dom. +X (+b, -a)",
            "ray_label_en": "Q4 dom. +X (+b, -a)",
            "ux": 2.0 / 3.0,
            "uy": -1.0 / 3.0,
            "quadrant": "Q4",
            "group_fr": "Attente + (accomm.)",
            "group_en": "Expectation + (accomm.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Résilience vive", "en": "Active resilience", "a": 0.92},
                "lo": {"fr": "Acceptation", "en": "Acceptance", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Endurance active", "en": "Active endurance", "a": 0.92},
                "lo": {"fr": "Patience", "en": "Patience", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Stoïcisme", "en": "Stoicism", "a": 0.92},
                "lo": {"fr": "Consentement lucide", "en": "Lucid consent", "a": 0.40},
            },
        },
    },
    {
        "pair_code": "L4",
        "block": "Bloc B",
        "block_label_fr": "Paires latérales contralatérales",
        "block_label_en": "Contralateral lateral pairs",
        "symmetry_type": "ECHANGE_CONTRALATERAL",
        "symmetry_label_fr": "Échange contralatéral |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "symmetry_label_en": "Contralateral swap |X| ↔ |Y| (-sgn(X)|Y|, -sgn(Y)|X|, Z)",
        "geometry": "lateral",
        "pair_color": "#06b6d4",
        "pole_a": {
            "side": "first",
            "subsector_lean": "lateralActiveContest",
            "ray_label_fr": "Q2 dom. -X (-b, +a)",
            "ray_label_en": "Q2 dom. -X (-b, +a)",
            "ux": -2.0 / 3.0,
            "uy": 1.0 / 3.0,
            "quadrant": "Q2",
            "group_fr": "Attente − (contest.)",
            "group_en": "Expectation − (contest.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Contestation", "en": "Contestation", "a": 0.92},
                "lo": {"fr": "Dépit", "en": "Spite / Pique", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Indignation", "en": "Indignation", "a": 0.92},
                "lo": {"fr": "Mépris froid", "en": "Cold contempt", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Défiance combative", "en": "Combative defiance", "a": 0.92},
                "lo": {"fr": "Cynisme", "en": "Cynicism", "a": 0.40},
            },
        },
        "pole_b": {
            "side": "second",
            "subsector_lean": "lateralSecondaryAccomm",
            "ray_label_fr": "Q4 dom. -Y (+a, -b)",
            "ray_label_en": "Q4 dom. -Y (+a, -b)",
            "ux": 1.0 / 3.0,
            "uy": -2.0 / 3.0,
            "quadrant": "Q4",
            "group_fr": "Contrôle − (accomm.)",
            "group_en": "Control − (accomm.)",
            "z2": None,
            "z3": {
                "hi": {"fr": "Répit vif", "en": "Sharp respite", "a": 0.92},
                "lo": {"fr": "Relâchement", "en": "Release", "a": 0.40},
            },
            "z4": {
                "hi": {"fr": "Détachement", "en": "Detachment", "a": 0.92},
                "lo": {"fr": "Lâcher-prise", "en": "Letting go", "a": 0.40},
            },
            "z5": {
                "hi": {"fr": "Recul serein", "en": "Serene stepping back", "a": 0.92},
                "lo": {"fr": "Abandon confiant", "en": "Trusting surrender", "a": 0.40},
            },
        },
    },
]


PRESETS_SPEC: list[dict[str, Any]] = [
    {
        "id": "preset_l1_fierte_honte",
        "title_fr": "Fierté ↔ Honte (L1 · |X|↔|Y|)",
        "title_en": "Pride ↔ Shame (L1 · |X|↔|Y|)",
        "focus_label": "Fierté",
        "z": 4,
        "note_fr": "Échange contralatéral iso-énergétique : Fierté (+b, +a) ↔ Honte (−a, −b) en Z = 4.",
        "note_en": "Iso-energetic contralateral swap: Pride (+b, +a) ↔ Shame (−a, −b) at Z = 4.",
    },
    {
        "id": "preset_l2_serenite_angoisse",
        "title_fr": "Sérénité [A bas] ↔ Angoisse [A haut] (L2)",
        "title_en": "Serenity [low A] ↔ Anguish [high A] (L2)",
        "focus_label": "Sérénité",
        "z": 4,
        "note_fr": "Antagonisme cognitif à activation A asymétrique (découplé de A′ = A) en Z = 4.",
        "note_en": "Cognitive antagonism with asymmetric activation A (decoupled from A′ = A) at Z = 4.",
    },
    {
        "id": "preset_d2_colere_calme",
        "title_fr": "Colère [Rew−] ↔ Calme [Pun−] (D2 · Z=2)",
        "title_en": "Anger [Rew−] ↔ Calm [Pun−] (D2 · Z=2)",
        "focus_label": "Colère",
        "z": 2,
        "note_fr": "Bijection 2×2 de Rolls bornée à Z = 2 : affrontement (−1,+1) vs accommodation (+1,−1).",
        "note_en": "Rolls 2×2 bijection bounded to Z = 2: confrontation (−1,+1) vs accommodation (+1,−1).",
    },
    {
        "id": "preset_d1_desir_degout",
        "title_fr": "Désir [Rew+] ↔ Dégoût [Pun+] (D1 · Z=2)",
        "title_en": "Desire [Rew+] ↔ Disgust [Pun+] (D1 · Z=2)",
        "focus_label": "Désir",
        "z": 2,
        "note_fr": "Bijection 2×2 de Rolls bornée à Z = 2 : synergie positive (+1,+1) vs rejet aversif (−1,−1).",
        "note_en": "Rolls 2×2 bijection bounded to Z = 2: positive synergy (+1,+1) vs aversive rejection (−1,−1).",
    },
    {
        "id": "preset_a1_peur_courage",
        "title_fr": "Peur ↔ Courage (A1 · Instable P2)",
        "title_en": "Fear ↔ Courage (A1 · P2 unstable)",
        "focus_label": "Peur",
        "z": 2,
        "note_fr": "Option 3b : seule Peur (−2,0,2) subit l'instabilité axiale P2 vers les diagonales, non Courage.",
        "note_en": "Option 3b: only Fear (−2,0,2) undergoes P2 axial instability toward diagonals, not Courage.",
    },
    {
        "id": "preset_l3_hostilite_patience",
        "title_fr": "Hostilité ↔ Patience (L3 · Z=4)",
        "title_en": "Hostility ↔ Patience (L3 · Z=4)",
        "focus_label": "Hostilité",
        "z": 4,
        "note_fr": "Affrontement agentique (−a, +b) opposé à l'accommodation réceptive (+b, −a).",
        "note_en": "Agentic confrontation (−a, +b) opposed to receptive accommodation (+b, −a).",
    },
    {
        "id": "preset_l1_espoir_desespoir",
        "title_fr": "Espoir ↔ Désespoir (L1 · Z=5)",
        "title_en": "Hope ↔ Despair (L1 · Z=5)",
        "focus_label": "Désespoir",
        "z": 5,
        "note_fr": "Humeurs Z = 5 (R = 8) : contraste maximal entre verrouillage dépressif et ouverture épistémique.",
        "note_en": "Z = 5 moods (R = 8): maximal contrast between depressive lock-in and epistemic openness.",
    },
]


SCENARIOS_SPEC: list[dict[str, Any]] = [
    {
        "id": "vignette_clinique",
        "title_fr": "Vignette clinique — Exaspération → Honte → Désespoir → Espoir",
        "title_en": "Clinical Vignette — Exasperation → Shame → Despair → Hope",
        "badge_fr": "Trajectoire & Leviers (+X vs +Y)",
        "badge_en": "Trajectory & Levers (+X vs +Y)",
        "text_fr": "Une évaluation perçue comme injuste déclenche Surprise (Z=1), puis Exaspération (Z=3, −X/+Y), bascule vers Honte (Z=4, −X/−Y) et Désespoir (Z=5). Le levier épistémique (+X) ouvre vers Abandon confiant puis Espoir (+X, +Y) avant le retour pas-à-pas vers Point de Veille (0,0,0).",
        "text_en": "An unfair evaluation triggers Surprise (Z=1), Exasperation (Z=3, −X/+Y), shifts into Shame (Z=4, −X/−Y) and Despair (Z=5). The epistemic lever (+X) unlocks Trusting surrender then Hope (+X, +Y) before stepwise return to Wake Point (0,0,0).",
        "steps": [
            "Point de Veille",
            "Surprise",
            "Colère",
            "Exaspération",
            "Honte",
            "Désespoir",
            "Abandon confiant",
            "Espoir",
            "Recul",
            "Réserve",
            "Émoi",
            "Anticipation",
            "Point de Veille",
        ],
    },
    {
        "id": "cafe_gate",
        "title_fr": "Exemple §7.3 — Du café gâté au Désespoir",
        "title_en": "Section 7.3 — From Spoiled Coffee to Despair",
        "badge_fr": "Escalade verticale Z=1 → Z=5",
        "badge_en": "Vertical escalation Z=1 → Z=5",
        "text_fr": "Un écart sensoriel immédiat produit Surprise (0,0,1) puis Dégoût (−1,−1,2). Si l'inférence s'impute à l'image de soi, la même polarité négative escalade via Malaise (Z=3) vers Honte (Z=4) et Désespoir (Z=5).",
        "text_en": "A sensory prediction error triggers Surprise (0,0,1) then Disgust (−1,−1,2). If attributed to self-worth, the negative polarity escalates via Unease (Z=3) to Shame (Z=4) and Despair (Z=5).",
        "steps": ["Point de Veille", "Surprise", "Dégoût", "Malaise", "Honte", "Désespoir"],
    },
    {
        "id": "instabilite_p2",
        "title_fr": "Prédiction P2 (Option 3b) — Bascule de la Peur vs Relaxation du Courage",
        "title_en": "Prediction P2 (Option 3b) — Fear Shift vs Courage Relaxation",
        "badge_fr": "Asymétrie Charge / Décharge",
        "badge_en": "Charge / Discharge Asymmetry",
        "text_fr": "En Z = 2, Peur (−2,0,2) en Charge négative présente une instabilité axiale (χ > 0) et bascule vers Colère (−1,+1,2) ou Dégoût (−1,−1,2), tandis que Courage (+2,0,2) relaxe directement vers Point de Veille (0,0,0) via court-circuit 2 → 0.",
        "text_en": "At Z = 2, negative-Charge Fear (−2,0,2) exhibits axial instability (χ > 0) shifting to Anger (−1,+1,2) or Disgust (−1,−1,2), whereas Courage (+2,0,2) relaxes directly to Wake Point (0,0,0) via the 2 → 0 shortcut.",
        "steps": ["Point de Veille", "Surprise", "Peur", "Colère", "Calme", "Point de Veille"],
    },
    {
        "id": "serenite_interieure",
        "title_fr": "Option 1A — Surface intérieure (Sérénité, A bas) & Dissipation 2 → 0",
        "title_en": "Option 1A — Interior Surface (Serenity, low A) & 2 → 0 Dissipation",
        "badge_fr": "Découplage Y / mobilisation allostatique",
        "badge_en": "Decoupled Y / allostatic mobilization",
        "text_fr": "En Z = 4, Exaltation (A = 0,92) et Sérénité (A = 0,38) partagent le même sous-secteur directionnel Q1 dom. +Y (+a, +b) tout en différant par la mobilisation allostatique transversale, avant résolution vers Sécurité (Z=5) puis dissipation pas-à-pas (5→4→3→2→0).",
        "text_en": "At Z = 4, Exaltation (A = 0.92) and Serenity (A = 0.38) share the same Q1 dom. +Y directional subsector (+a, +b) while differing in transversal allostatic mobilization, before resolving into Safety (Z=5) and stepwise dissipation (5→4→3→2→0).",
        "steps": [
            "Point de Veille",
            "Surprise",
            "Désir",
            "Assurance",
            "Exaltation",
            "Sérénité",
            "Sécurité",
            "Recul",
            "Réserve",
            "Émoi",
            "Anticipation",
            "Point de Veille",
        ],
    },
]


def _hedonic_polarity(x: float, y: float) -> str:
    if x > 1e-9 or (abs(x) <= 1e-9 and y > 1e-9):
        return "POS"
    if x < -1e-9 or (abs(x) <= 1e-9 and y < -1e-9):
        return "NEG"
    return "NEUTRE"


def _compute_antagonist_unit(ux: float, uy: float) -> tuple[float, float]:
    """Loi exacte par morceaux : (-x,-y) si xy=0 ; (-sgn(x)|y|, -sgn(y)|x|) sinon."""
    if abs(ux) < 1e-9 or abs(uy) < 1e-9:
        return (-ux, -uy)
    sx = 1.0 if ux > 0 else -1.0
    sy = 1.0 if uy > 0 else -1.0
    return (-sx * abs(uy), -sy * abs(ux))


def _describe_entry(
    label_fr: str,
    label_en: str,
    z: int,
    radial_tier: str,
    a_val: float,
    pair_spec: dict[str, Any] | None,
    pole_spec: dict[str, Any] | None,
    rolls: str | None,
    p2_unstable: bool,
) -> tuple[str, str]:
    if z == 0:
        return (
            "Origine structurale (0, 0, 0) : veille homéostatique de fond sous le seuil de saillance.",
            "Structural origin (0, 0, 0): basal homeostatic wakefulness below the salience threshold.",
        )
    if z == 1:
        return (
            "Opérateur ascendant de rupture (0, 0, 1) : enregistre un écart de prédiction saillant avant toute orientation X/Y.",
            "Ascending rupture operator (0, 0, 1): registers a salient prediction error prior to X/Y orientation.",
        )
    if radial_tier == "center":
        op_roles = {
            2: ("Opérateur descendant d'orientation prélinguistique (0, 0, 2) entouré des 8 prototypes.", "Descending pre-linguistic orientation operator (0, 0, 2) surrounded by 8 prototypes."),
            3: ("Opérateur central réactif (0, 0, 3) rattachant l'écart à une cause inférée immédiate.", "Reactive central operator (0, 0, 3) tying the prediction error to an immediate inferred cause."),
            4: ("Opérateur central réflexif (0, 0, 4) évaluant le modèle de soi et l'interaction avec autrui.", "Reflexive central operator (0, 0, 4) appraising the self-model and interpersonal relations."),
            5: ("Opérateur central dispositionnel (0, 0, 5) réglant les hyperparamètres lents de prévisibilité globale.", "Dispositional central operator (0, 0, 5) regulating slow global predictability priors."),
        }
        return op_roles[z]

    assert pair_spec is not None and pole_spec is not None
    ux, uy = pole_spec["ux"], pole_spec["uy"]
    x_dir = "révisabilité épistémique ouverte (+X)" if ux > 0 else ("non-révisabilité / immunisation (−X)" if ux < 0 else "attente neutre (X = 0)")
    y_dir = "contrôlabilité instrumentale (+Y)" if uy > 0 else ("limite objective d'action / faible contrôle (−Y)" if uy < 0 else "contrôle neutre (Y = 0)")
    x_dir_en = "open epistemic revisability (+X)" if ux > 0 else ("non-revisability / model lock-in (−X)" if ux < 0 else "neutral expectation (X = 0)")
    y_dir_en = "instrumental controllability (+Y)" if uy > 0 else ("objective action limit / low control (−Y)" if uy < 0 else "neutral control (Y = 0)")

    if z == 2:
        tier_fr = "Prototype canonique (Z = 2)"
        tier_en = "Canonical prototype (Z = 2)"
    elif radial_tier == "perimeter_A_high":
        tier_fr = f"Périmètre à haute activation autonome (A = {a_val:.2f})"
        tier_en = f"High autonomous-activation perimeter (A = {a_val:.2f})"
    else:
        tier_fr = f"Surface intérieure à activation modérée/basse (A = {a_val:.2f})"
        tier_en = f"Moderate/low autonomous-activation interior (A = {a_val:.2f})"

    extra_fr = ""
    extra_en = ""
    if rolls:
        rolls_desc = {
            "Rew+": "Bijection Rolls Rew+ (S+, ajout de récompense).",
            "Rew−": "Bijection Rolls Rew− (omission/retrait de récompense).",
            "Pun+": "Bijection Rolls Pun+ (S−, ajout de punition).",
            "Pun−": "Bijection Rolls Pun− (omission/retrait de punition, distinct de R−).",
        }[rolls]
        extra_fr = " " + rolls_desc
        extra_en = f" Rolls 2×2 contingency: {rolls}."
    if p2_unstable:
        extra_fr += " Pôle axial en Charge négative soumis à l'instabilité P2 (Option 3b)."
        extra_en += " Negative-Charge axial pole subject to P2 instability (Option 3b)."

    fr = f"{tier_fr} — Paire {pair_spec['pair_code']} ({pole_spec['subsector_lean']}) : {x_dir}, {y_dir}.{extra_fr}"
    en = f"{tier_en} — Pair {pair_spec['pair_code']} ({pole_spec['subsector_lean']}): {x_dir_en}, {y_dir_en}.{extra_en}"
    return fr, en


def parse_tableau1b_from_article(article_path: Path) -> dict[str, Any]:
    """Extrait et vérifie les repères du Tableau 1a/1b directement depuis docs/01-Article_Cartograffect.md."""
    text = article_path.read_text(encoding="utf-8")

    # Vérifier Tableau 1a
    t1a_ops = {0: "Point de Veille", 1: "Surprise", 2: "Anticipation", 3: "Émoi", 4: "Réserve", 5: "Recul"}
    for z, op in t1a_ops.items():
        if f"`{op} (0, 0, {z})`" not in text:
            raise ValueError(f"Tableau 1a désynchronisé dans {article_path.name} : opérateur {op} (0, 0, {z}) absent.")

    # Extraire les lignes du Tableau 1b
    start_marker = "**Tableau 1b."
    end_marker = "*Note de lecture du Tableau 1b"
    i0 = text.find(start_marker)
    i1 = text.find(end_marker, i0)
    if i0 < 0 or i1 < 0:
        raise ValueError("Bloc Tableau 1b introuvable dans docs/01-Article_Cartograffect.md.")
    block = text[i0:i1]

    rows: dict[str, list[str]] = {}
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 6:
            continue
        key_clean = re.sub(r"\*+", "", cells[0]).strip()
        if key_clean in {"A1", "A2", "D1", "D2", "L1", "L2", "L3", "L4", "17ᵉ"}:
            rows[key_clean] = cells

    expected_keys = {"A1", "A2", "D1", "D2", "L1", "L2", "L3", "L4", "17ᵉ"}
    if set(rows.keys()) != expected_keys:
        raise ValueError(f"Clés Tableau 1b inattendues : {sorted(rows.keys())}")

    return rows


def _clean_md_cell(s: str) -> str:
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\*([^*]+)\*", r"\1", s)
    return s.strip()


def build_tableau1b_dataset(article_path: Path = DEFAULT_ARTICLE_MD) -> dict[str, Any]:
    """Construit le jeu de données canonique complet (110 repères, Z=0..5) et le recoupe avec l'article."""
    parsed_rows = parse_tableau1b_from_article(article_path)

    entries: list[dict[str, Any]] = []
    by_label: dict[str, dict[str, Any]] = {}

    def add_entry(entry: dict[str, Any]) -> None:
        lbl = entry["label_fr"]
        if lbl in by_label:
            raise ValueError(f"Doublon détecté sur label_fr={lbl!r}")
        by_label[lbl] = entry
        entries.append(entry)

    # 1. Opérateurs centraux Z = 0..5
    for st in STRATA_META:
        z = int(st["z"])
        desc_fr, desc_en = _describe_entry(
            st["operator_fr"], st["operator_en"], z, "center", 0.0 if z == 0 else (0.65 if z == 1 else 0.12),
            None, None, None, False,
        )
        a_val = 0.0 if z == 0 else (0.65 if z == 1 else 0.12)
        add_entry({
            "id": f"Z{z}_CENTER",
            "label_fr": st["operator_fr"],
            "label_en": st["operator_en"],
            "z": z,
            "radius_l1": int(st["radius_l1"]),
            "stratum_status": st["status"],
            "pair_code": "17ᵉ",
            "block": "Centre",
            "pole_side": "center",
            "subsector_lean": "centralOperator",
            "geometry": "operator",
            "quadrant": "Centre",
            "group_fr": "Opérateur central",
            "group_en": "Central operator",
            "radial_tier": "center",
            "a": a_val,
            "ux": 0.0,
            "uy": 0.0,
            "x": 0.0,
            "y": 0.0,
            "x_frontier": 0.0,
            "y_frontier": 0.0,
            "hedonic_polarity": "NEUTRE",
            "symmetry_type": "AUTO_DUAL",
            "rolls_contingency": None,
            "p2_unstable": False,
            "radial_companion_id": None,
            "antagonist_ids": [f"Z{z}_CENTER"],
            "primary_antagonist_id": f"Z{z}_CENTER",
            "vertical_lineage_ids": [f"Z{zz}_CENTER" for zz in range(6)],
            "desc_fr": desc_fr,
            "desc_en": desc_en,
        })

    # 2. Paires A1, A2, D1, D2, L1..L4 sur Z = 2..5
    for pair in PAIRS_SPEC:
        pcode = pair["pair_code"]
        p_a = pair["pole_a"]
        p_b = pair["pole_b"]
        # Vérifier la loi contralatérale exacte sur les vecteurs unitaires
        exp_bx, exp_by = _compute_antagonist_unit(p_a["ux"], p_a["uy"])
        if abs(exp_bx - p_b["ux"]) > 1e-9 or abs(exp_by - p_b["uy"]) > 1e-9:
            raise ValueError(
                f"Incohérence antagoniste sur {pcode}: attendu ({exp_bx}, {exp_by}), trouvé ({p_b['ux']}, {p_b['uy']})"
            )

        for pole in (p_a, p_b):
            side = pole["side"]
            # Z = 2 (fondation canonique)
            if pole["z2"] is not None:
                z2_info = pole["z2"]
                r2 = 2.0
                a2 = float(z2_info["a"])
                x2 = round(a2 * r2 * pole["ux"], 4)
                y2 = round(a2 * r2 * pole["uy"], 4)
                xf2 = round(r2 * pole["ux"], 4)
                yf2 = round(r2 * pole["uy"], 4)
                desc_fr, desc_en = _describe_entry(
                    z2_info["fr"], z2_info["en"], 2, "canonical_z2", a2,
                    pair, pole, z2_info["rolls"], z2_info["p2_unstable"],
                )
                eid = f"Z2_{pcode}_{side}"
                lineage = [eid] + [f"Z{zz}_{pcode}_{side}_hi" for zz in (3, 4, 5)]
                add_entry({
                    "id": eid,
                    "label_fr": z2_info["fr"],
                    "label_en": z2_info["en"],
                    "z": 2,
                    "radius_l1": 2,
                    "stratum_status": "fondation_canonique",
                    "pair_code": pcode,
                    "block": pair["block"],
                    "pole_side": side,
                    "subsector_lean": pole["subsector_lean"],
                    "geometry": pair["geometry"],
                    "quadrant": pole["quadrant"],
                    "group_fr": pole["group_fr"],
                    "group_en": pole["group_en"],
                    "radial_tier": "perimeter_A_high" if a2 >= 0.6 else "interior_A_low",
                    "a": a2,
                    "ux": round(pole["ux"], 6),
                    "uy": round(pole["uy"], 6),
                    "x": x2,
                    "y": y2,
                    "x_frontier": xf2,
                    "y_frontier": yf2,
                    "hedonic_polarity": _hedonic_polarity(pole["ux"], pole["uy"]),
                    "symmetry_type": pair["symmetry_type"],
                    "rolls_contingency": z2_info["rolls"],
                    "p2_unstable": bool(z2_info["p2_unstable"]),
                    "radial_companion_id": None,
                    "antagonist_ids": [f"Z2_{pcode}_{'second' if side == 'first' else 'first'}"],
                    "primary_antagonist_id": f"Z2_{pcode}_{'second' if side == 'first' else 'first'}",
                    "vertical_lineage_ids": lineage,
                    "desc_fr": desc_fr,
                    "desc_en": desc_en,
                })

            # Z = 3, 4, 5 (Périmètre A haut & Surface intérieure A bas)
            for z in (3, 4, 5):
                r_z = float(2 * z - 2)
                z_data = pole[f"z{z}"]
                other_side = "second" if side == "first" else "first"
                for tier_key, tier_name in (("hi", "perimeter_A_high"), ("lo", "interior_A_low")):
                    item = z_data[tier_key]
                    a_val = float(item["a"])
                    x_val = round(a_val * r_z * pole["ux"], 4)
                    y_val = round(a_val * r_z * pole["uy"], 4)
                    xf_val = round(r_z * pole["ux"], 4)
                    yf_val = round(r_z * pole["uy"], 4)
                    eid = f"Z{z}_{pcode}_{side}_{tier_key}"
                    comp_key = "lo" if tier_key == "hi" else "hi"
                    comp_id = f"Z{z}_{pcode}_{side}_{comp_key}"
                    ant_same_tier = f"Z{z}_{pcode}_{other_side}_{tier_key}"
                    ant_other_tier = f"Z{z}_{pcode}_{other_side}_{comp_key}"
                    lineage = ([f"Z2_{pcode}_{side}"] if pole["z2"] is not None else []) + [
                        f"Z{zz}_{pcode}_{side}_{tier_key}" for zz in (3, 4, 5)
                    ]
                    desc_fr, desc_en = _describe_entry(
                        item["fr"], item["en"], z, tier_name, a_val, pair, pole, None, False
                    )
                    add_entry({
                        "id": eid,
                        "label_fr": item["fr"],
                        "label_en": item["en"],
                        "z": z,
                        "radius_l1": int(r_z),
                        "stratum_status": "taxonomie_etude1",
                        "pair_code": pcode,
                        "block": pair["block"],
                        "pole_side": side,
                        "subsector_lean": pole["subsector_lean"],
                        "geometry": pair["geometry"],
                        "quadrant": pole["quadrant"],
                        "group_fr": pole["group_fr"],
                        "group_en": pole["group_en"],
                        "radial_tier": tier_name,
                        "a": a_val,
                        "ux": round(pole["ux"], 6),
                        "uy": round(pole["uy"], 6),
                        "x": x_val,
                        "y": y_val,
                        "x_frontier": xf_val,
                        "y_frontier": yf_val,
                        "hedonic_polarity": _hedonic_polarity(pole["ux"], pole["uy"]),
                        "symmetry_type": pair["symmetry_type"],
                        "rolls_contingency": None,
                        "p2_unstable": False,
                        "radial_companion_id": comp_id,
                        "antagonist_ids": [ant_same_tier, ant_other_tier],
                        "primary_antagonist_id": ant_same_tier,
                        "vertical_lineage_ids": lineage,
                        "desc_fr": desc_fr,
                        "desc_en": desc_en,
                    })

    # 3. Audit de parité 100 % automatique contre docs/01-Article_Cartograffect.md
    if len(entries) != 110:
        raise ValueError(f"Effectif attendu = 110, obtenu = {len(entries)}")

    for pair in PAIRS_SPEC:
        pcode = pair["pair_code"]
        row = parsed_rows[pcode]
        # Vérifier Z=2
        if pair["pole_a"]["z2"] is not None:
            c_z2 = _clean_md_cell(row[2])
            for lbl in (pair["pole_a"]["z2"]["fr"], pair["pole_b"]["z2"]["fr"]):
                if lbl not in c_z2:
                    raise ValueError(f"Tableau 1b ({pcode}, Z=2): {lbl!r} absent de {c_z2!r}")
        # Vérifier Z=3, 4, 5
        for col_idx, z in ((3, 3), (4, 4), (5, 5)):
            cell_clean = _clean_md_cell(row[col_idx])
            for pole in (pair["pole_a"], pair["pole_b"]):
                for tier in ("hi", "lo"):
                    lbl = pole[f"z{z}"][tier]["fr"]
                    if lbl not in cell_clean:
                        raise ValueError(f"Tableau 1b ({pcode}, Z={z}): {lbl!r} absent de {cell_clean!r}")

    # 4. Construire les paires résumées et sous-secteurs Lean 4
    pairs_out: list[dict[str, Any]] = []
    subsectors_out: list[dict[str, Any]] = [
        {
            "subsector_lean": "centralOperator",
            "pair_code": "17ᵉ",
            "pole_side": "center",
            "ray_label_fr": "Centre fixe (0, 0, Z)",
            "ray_label_en": "Fixed center (0, 0, Z)",
            "ux": 0.0,
            "uy": 0.0,
            "quadrant": "Centre",
            "conjugate_subsector": "centralOperator",
        }
    ]
    for pair in PAIRS_SPEC:
        pa, pb = pair["pole_a"], pair["pole_b"]
        pairs_out.append({
            "pair_code": pair["pair_code"],
            "block": pair["block"],
            "block_label_fr": pair["block_label_fr"],
            "block_label_en": pair["block_label_en"],
            "symmetry_type": pair["symmetry_type"],
            "symmetry_label_fr": pair["symmetry_label_fr"],
            "symmetry_label_en": pair["symmetry_label_en"],
            "geometry": pair["geometry"],
            "pair_color": pair["pair_color"],
            "pole_a_subsector": pa["subsector_lean"],
            "pole_b_subsector": pb["subsector_lean"],
            "pole_a_ray_fr": pa["ray_label_fr"],
            "pole_b_ray_fr": pb["ray_label_fr"],
            "pole_a_ray_en": pa["ray_label_en"],
            "pole_b_ray_en": pb["ray_label_en"],
        })
        subsectors_out.append({
            "subsector_lean": pa["subsector_lean"],
            "pair_code": pair["pair_code"],
            "pole_side": "first",
            "ray_label_fr": pa["ray_label_fr"],
            "ray_label_en": pa["ray_label_en"],
            "ux": round(pa["ux"], 6),
            "uy": round(pa["uy"], 6),
            "quadrant": pa["quadrant"],
            "conjugate_subsector": pb["subsector_lean"],
        })
        subsectors_out.append({
            "subsector_lean": pb["subsector_lean"],
            "pair_code": pair["pair_code"],
            "pole_side": "second",
            "ray_label_fr": pb["ray_label_fr"],
            "ray_label_en": pb["ray_label_en"],
            "ux": round(pb["ux"], 6),
            "uy": round(pb["uy"], 6),
            "quadrant": pb["quadrant"],
            "conjugate_subsector": pa["subsector_lean"],
        })

    # Vérifier les références de scénarios et presets
    for pr in PRESETS_SPEC:
        if pr["focus_label"] not in by_label:
            raise ValueError(f"Preset focus_label inconnu : {pr['focus_label']}")
    scenarios_out: list[dict[str, Any]] = []
    for sc in SCENARIOS_SPEC:
        step_ids = []
        for lbl in sc["steps"]:
            if lbl not in by_label:
                raise ValueError(f"Scénario {sc['id']} référence un libellé inconnu : {lbl}")
            step_ids.append(by_label[lbl]["id"])
        scenarios_out.append({**sc, "step_ids": step_ids})

    return {
        "schema_version": "3.0.0-tableau1b",
        "version": "3.0.0",
        "title_fr": "CARTOGRAFFECT — Tableau 1b Normatif 2D / 3D (Option 1A, Z = 0..5)",
        "title_en": "CARTOGRAFFECT — Normative Table 1b 2D / 3D Explorer (Option 1A, Z = 0..5)",
        "source_manuscript": "docs/01-Article_Cartograffect.md",
        "license_data": "CC-BY-4.0",
        "license_code": "AGPL-3.0-or-later",
        "third_party_corpora": [],
        "strata_range": [0, 5],
        "total_landmarks": len(entries),
        "subsectors_count": len(subsectors_out),
        "conjugate_pairs_count": len(pairs_out),
        "strata": STRATA_META,
        "pairs": pairs_out,
        "subsectors": subsectors_out,
        "presets": PRESETS_SPEC,
        "scenarios": scenarios_out,
        "entries": entries,
    }


# =============================================================================
# 2. FEUILLE DE STYLES CSS (.t1b-root) — COMPATIBLE SITE & STANDALONE
# =============================================================================

EXPLORER_CSS = r"""/* CARTOGRAFFECT — Tableau 1b 2D/3D Explorer (v3.0.0 · AGPL-3.0-or-later) */
.t1b-root {
  --t1b-bg-page: #050811;
  --t1b-bg-panel: rgba(11, 17, 32, 0.92);
  --t1b-bg-card: rgba(15, 23, 42, 0.88);
  --t1b-bg-canvas: #070b14;
  --t1b-bg-input: #0b1222;
  --t1b-border: rgba(51, 65, 85, 0.72);
  --t1b-border-strong: rgba(100, 116, 139, 0.8);
  --t1b-text: #f1f5f9;
  --t1b-text-muted: #94a3b8;
  --t1b-accent: #38bdf8;
  --t1b-accent-soft: rgba(56, 189, 248, 0.16);
  --t1b-pink: #ec4899;
  --t1b-emerald: #10b981;
  --t1b-amber: #f59e0b;
  --t1b-rose: #f43f5e;
  --t1b-purple: #a855f7;
  --t1b-halo: rgba(7, 11, 20, 0.94);
  --t1b-grid-axis: rgba(148, 163, 184, 0.50);
  --t1b-ring-line: rgba(148, 163, 184, 0.34);
  --t1b-ring-strong: rgba(226, 232, 240, 0.78);
  --t1b-surface-a: rgba(30, 41, 59, 0.34);
  --t1b-surface-b: rgba(51, 65, 85, 0.22);
  --t1b-label-text: #e2e8f0;
  --t1b-label-sub: #94a3b8;
  --t1b-shadow: 0 18px 44px rgba(0, 0, 0, 0.45);
  color: var(--t1b-text);
  font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
}

.t1b-root.t1b-theme-light {
  --t1b-bg-page: #f1f5f9;
  --t1b-bg-panel: #ffffff;
  --t1b-bg-card: #f8fafc;
  --t1b-bg-canvas: #ffffff;
  --t1b-bg-input: #ffffff;
  --t1b-border: #cbd5e1;
  --t1b-border-strong: #64748b;
  --t1b-text: #0f172a;
  --t1b-text-muted: #475569;
  --t1b-accent: #0284c7;
  --t1b-accent-soft: rgba(2, 132, 199, 0.12);
  --t1b-halo: rgba(255, 255, 255, 0.96);
  --t1b-grid-axis: rgba(51, 65, 85, 0.48);
  --t1b-ring-line: rgba(100, 116, 139, 0.45);
  --t1b-ring-strong: #0f172a;
  --t1b-surface-a: #e2e8f0;
  --t1b-surface-b: #f1f5f9;
  --t1b-label-text: #0f172a;
  --t1b-label-sub: #475569;
  --t1b-shadow: 0 10px 28px rgba(15, 23, 42, 0.10);
}

.t1b-standalone-body {
  margin: 0;
  padding: 0;
  background: #050811;
  min-height: 100vh;
}
.t1b-root,
.t1b-root *,
.t1b-root *::before,
.t1b-root *::after {
  box-sizing: border-box;
}
.t1b-standalone-body.t1b-body-light {
  background: #f1f5f9;
}

.t1b-shell {
  width: 100%;
  max-width: 1440px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.t1b-standalone-body .t1b-shell {
  padding: 18px 20px 36px;
}

.t1b-panel {
  min-width: 0;
  background: var(--t1b-bg-panel);
  border: 1px solid var(--t1b-border);
  border-radius: 20px;
  padding: 16px;
  box-shadow: var(--t1b-shadow);
}

.t1b-subcard {
  background: var(--t1b-bg-card);
  border: 1px solid var(--t1b-border);
  border-radius: 14px;
  padding: 12px;
}

.t1b-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.t1b-between {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.t1b-mono {
  font-family: "JetBrains Mono", "Consolas", monospace;
}

.t1b-muted {
  color: var(--t1b-text-muted);
}

.t1b-title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--t1b-text);
}

.t1b-subtitle {
  margin: 2px 0 0;
  font-size: 0.76rem;
  color: var(--t1b-text-muted);
}

.t1b-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  border: 1px solid var(--t1b-border);
  background: var(--t1b-bg-card);
  color: var(--t1b-text);
}

.t1b-badge--canon {
  border-color: rgba(56, 189, 248, 0.45);
  background: rgba(56, 189, 248, 0.14);
  color: #38bdf8;
}
.t1b-theme-light .t1b-badge--canon {
  color: #0369a1;
}

.t1b-badge--study1 {
  border-color: rgba(16, 185, 129, 0.45);
  background: rgba(16, 185, 129, 0.14);
  color: #34d399;
}
.t1b-theme-light .t1b-badge--study1 {
  color: #047857;
}

.t1b-badge--rolls {
  border-color: rgba(245, 158, 11, 0.55);
  background: rgba(245, 158, 11, 0.16);
  color: #fbbf24;
}
.t1b-theme-light .t1b-badge--rolls {
  color: #b45309;
}

.t1b-badge--p2 {
  border-color: rgba(244, 63, 94, 0.55);
  background: rgba(244, 63, 94, 0.16);
  color: #fb7185;
}
.t1b-theme-light .t1b-badge--p2 {
  color: #be123c;
}

.t1b-btn {
  appearance: none;
  border: 1px solid var(--t1b-border);
  background: var(--t1b-bg-card);
  color: var(--t1b-text);
  border-radius: 10px;
  padding: 6px 11px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, transform 0.1s ease;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.t1b-btn:hover:not(:disabled) {
  border-color: var(--t1b-accent);
  background: var(--t1b-accent-soft);
}
.t1b-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
.t1b-btn.is-active {
  background: var(--t1b-accent);
  border-color: var(--t1b-accent);
  color: #04111d;
  font-weight: 700;
}
.t1b-theme-light .t1b-btn.is-active {
  color: #ffffff;
}

.t1b-btn--primary {
  background: linear-gradient(135deg, #0284c7, #6366f1);
  border-color: rgba(129, 140, 248, 0.6);
  color: #ffffff;
}
.t1b-btn--primary:hover:not(:disabled) {
  background: linear-gradient(135deg, #0ea5e9, #818cf8);
}

.t1b-btn--sm {
  padding: 4px 8px;
  font-size: 11px;
  border-radius: 8px;
}

.t1b-seg {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border-radius: 12px;
  background: var(--t1b-bg-canvas);
  border: 1px solid var(--t1b-border);
}

.t1b-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 10px;
  border: 1px solid var(--t1b-border);
  background: var(--t1b-bg-card);
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  user-select: none;
}
.t1b-toggle input {
  accent-color: #38bdf8;
  cursor: pointer;
}

.t1b-main-grid {
  display: grid;
  grid-template-columns: minmax(0, 2.35fr) minmax(320px, 370px);
  gap: 16px;
  align-items: start;
}
.t1b-viz-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}
.t1b-viz-grid.is-single {
  grid-template-columns: minmax(0, 1fr);
}

@media (max-width: 1180px) {
  .t1b-main-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 860px) {
  .t1b-viz-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.t1b-stage-box {
  position: relative;
  width: 100%;
  height: 520px;
  border-radius: 16px;
  border: 1px solid var(--t1b-border);
  background: var(--t1b-bg-canvas);
  overflow: hidden;
}
.t1b-viz-grid.is-single .t1b-stage-box {
  height: 600px;
}

.t1b-stage-box svg {
  width: 100%;
  height: 100%;
  display: block;
  user-select: none;
  cursor: grab;
}
.t1b-stage-box svg:active,
.t1b-stage-box canvas:active {
  cursor: grabbing;
}
.t1b-stage-box canvas {
  width: 100%;
  height: 100%;
  display: block;
  cursor: grab;
}

.t1b-panel.is-fullscreen {
  position: fixed !important;
  inset: 14px !important;
  z-index: 9999 !important;
  width: calc(100vw - 28px) !important;
  height: calc(100vh - 28px) !important;
  display: flex;
  flex-direction: column;
}
.t1b-panel.is-fullscreen .t1b-stage-box {
  flex: 1 1 auto;
  height: auto !important;
}

.t1b-canvas-hint {
  position: absolute;
  left: 10px;
  bottom: 8px;
  padding: 3px 8px;
  border-radius: 8px;
  font-size: 10.5px;
  background: rgba(5, 8, 17, 0.78);
  color: #cbd5e1;
  border: 1px solid rgba(100, 116, 139, 0.35);
  pointer-events: none;
}
.t1b-theme-light .t1b-canvas-hint {
  background: rgba(255, 255, 255, 0.90);
  color: #334155;
}

.t1b-tooltip {
  position: fixed;
  z-index: 10050;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.1s ease;
  max-width: 290px;
  padding: 9px 12px;
  border-radius: 12px;
  background: rgba(7, 11, 20, 0.96);
  color: #f8fafc;
  border: 1px solid rgba(56, 189, 248, 0.55);
  box-shadow: 0 14px 30px rgba(0, 0, 0, 0.55);
  font-size: 12px;
  line-height: 1.45;
}
.t1b-theme-light .t1b-tooltip {
  background: rgba(255, 255, 255, 0.98);
  color: #0f172a;
  border-color: #0284c7;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.16);
}

.t1b-inspector-kv {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.t1b-kv-box {
  background: var(--t1b-bg-canvas);
  border: 1px solid var(--t1b-border);
  border-radius: 11px;
  padding: 8px 10px;
}
.t1b-kv-label {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--t1b-text-muted);
  font-family: "JetBrains Mono", "Consolas", monospace;
}
.t1b-kv-val {
  font-size: 12.5px;
  font-weight: 700;
  margin-top: 2px;
  word-break: break-word;
}

.t1b-meter-track {
  width: 100%;
  height: 8px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.22);
  overflow: hidden;
  margin-top: 6px;
}
.t1b-meter-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #38bdf8, #f59e0b, #ef4444);
  transition: width 0.2s ease;
}

.t1b-input,
.t1b-select,
.t1b-textarea {
  width: 100%;
  background: var(--t1b-bg-input);
  color: var(--t1b-text);
  border: 1px solid var(--t1b-border);
  border-radius: 10px;
  padding: 7px 10px;
  font-size: 12.5px;
  font-family: inherit;
}
.t1b-input:focus,
.t1b-select:focus,
.t1b-textarea:focus {
  outline: none;
  border-color: var(--t1b-accent);
}

.t1b-filter-grid {
  display: grid;
  grid-template-columns: 1.6fr repeat(4, minmax(0, 1fr));
  gap: 10px;
}
@media (max-width: 980px) {
  .t1b-filter-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.t1b-table-wrap {
  width: 100%;
  overflow-x: auto;
  border-radius: 14px;
  border: 1px solid var(--t1b-border);
  background: var(--t1b-bg-canvas);
}

.t1b-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  text-align: left;
}
.t1b-table th {
  padding: 9px 10px;
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--t1b-accent);
  border-bottom: 1px solid var(--t1b-border);
  background: var(--t1b-bg-card);
}
.t1b-table td {
  padding: 8px 10px;
  border-bottom: 1px solid var(--t1b-border);
  vertical-align: top;
}
.t1b-table tr.t1b-block-row td {
  background: var(--t1b-accent-soft);
  font-weight: 700;
  color: var(--t1b-accent);
}

.t1b-term-pill {
  appearance: none;
  border: 1px solid var(--t1b-border);
  background: var(--t1b-bg-card);
  color: var(--t1b-text);
  border-radius: 8px;
  padding: 3px 7px;
  font-size: 11.5px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin: 2px;
  transition: all 0.12s ease;
}
.t1b-term-pill:hover {
  border-color: var(--t1b-accent);
}
.t1b-term-pill.is-selected {
  background: var(--t1b-accent);
  color: #04111d;
  border-color: var(--t1b-accent);
  font-weight: 700;
}
.t1b-theme-light .t1b-term-pill.is-selected {
  color: #ffffff;
}
.t1b-term-pill.is-antag {
  border-color: var(--t1b-emerald);
  box-shadow: 0 0 0 1px rgba(16, 185, 129, 0.45);
}

.t1b-dot-mini {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}
.t1b-dot-mini.is-hi {
  background: var(--t1b-text);
}
.t1b-dot-mini.is-lo {
  background: transparent;
  border: 1.8px solid var(--t1b-accent);
}

.t1b-cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}

.t1b-entry-card {
  border: 1px solid var(--t1b-border);
  background: var(--t1b-bg-card);
  border-radius: 12px;
  padding: 10px;
  cursor: pointer;
  text-align: left;
  color: var(--t1b-text);
  transition: border-color 0.15s ease, transform 0.1s ease;
}
.t1b-entry-card:hover {
  border-color: var(--t1b-accent);
  transform: translateY(-1px);
}
.t1b-entry-card.is-selected {
  border-color: var(--t1b-accent);
  box-shadow: 0 0 0 1px var(--t1b-accent);
  background: var(--t1b-accent-soft);
}

.t1b-scenario-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr);
  gap: 14px;
}
@media (max-width: 900px) {
  .t1b-scenario-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.t1b-legend-swatch {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--t1b-text-muted);
}

.t1b-hidden {
  display: none !important;
}
"""


# =============================================================================
# 3. MOTEUR JAVASCRIPT INTERACTIF 2D (SVG) + 3D (CANVAS HIDPI) — ZÉRO CDN
# =============================================================================

EXPLORER_JS = r"""/* ==========================================================================
   CARTOGRAFFECT — Explorateur Tableau 1b 2D (SVG) & 3D (Canvas HiDPI)
   v3.0.0 · Option 1A / 2a / 3b · 17 sous-secteurs · 110 repères (Z = 0..5)
   SPDX-License-Identifier: AGPL-3.0-or-later
   ========================================================================== */
(function () {
  "use strict";

  const QUAD_COLORS = {
    Q1: "#10b981",
    Q2: "#f59e0b",
    Q3: "#ef4444",
    Q4: "#38bdf8",
    Axis: "#a855f7",
    Centre: "#e2e8f0",
  };

  function stripAccents(str) {
    return String(str || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function fmtNum(v) {
    const r = Math.round(Number(v) * 100) / 100;
    const s = Number.isInteger(r) ? String(r) : r.toFixed(2).replace(/\.?0+$/, "");
    return r > 0 ? "+" + s : s;
  }

  function activationColor(a, isDark) {
    if (a <= 0.05) return isDark ? "#cbd5e1" : "#0f172a";
    if (a < 0.48) return "#0284c7";
    if (a < 0.78) return "#f59e0b";
    return "#ef4444";
  }

  function hexToRgba(hex, alpha) {
    const clean = hex.replace("#", "");
    const n = parseInt(clean, 16);
    const r = (n >> 16) & 255;
    const g = (n >> 8) & 255;
    const b = n & 255;
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  function createSvgEl(tag, attrs) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        el.setAttribute(k, String(v));
      }
    }
    return el;
  }

  function getLang() {
    if (window.__T1B_LANG_OVERRIDE__) return window.__T1B_LANG_OVERRIDE__;
    if (window.CartograffectI18n && typeof window.CartograffectI18n.getLang === "function") {
      return window.CartograffectI18n.getLang();
    }
    return "fr";
  }

  function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function initTableau1bExplorer(rootEl, dataset) {
    const byId = new Map();
    const byLabelLower = new Map();
    const pairByCode = new Map();
    const stratumByZ = new Map();

    dataset.strata.forEach((s) => stratumByZ.set(s.z, s));
    dataset.pairs.forEach((p) => pairByCode.set(p.pair_code, p));
    dataset.entries.forEach((e) => {
      byId.set(e.id, e);
      byLabelLower.set(stripAccents(e.label_fr), e);
      byLabelLower.set(stripAccents(e.label_en), e);
    });

    const state = {
      selectedId: null,
      hoveredId: null,
      activeZ: 4, // "all" or 0..5 (default Z=4 Fig. 4 cross-section)
      layoutMode: "split", // "split" | "2d" | "3d"
      theme: rootEl.classList.contains("t1b-theme-light") ? "light" : "dark",
      colorMode3D: "quadrant", // "quadrant" | "activation" | "pair"
      isolateLayer3D: false,
      showLabels3D: true,
      showL2Rival: true,
      showP2Arrows: true,
      showRollsTags: true,
      showAllChords: false,
      browserMode: "matrix", // "matrix" | "list"
      search: "",
      filterZ: "all",
      filterPair: "all",
      filterQuad: "all",
      filterTier: "all",
      activePathIds: [],
      pathCursor: -1,
      pathTimer: null,
      activeScenarioId: "vignette_clinique",
      cam2d: { tx: 0, ty: 0, scale: 1 },
      cam3d: { yaw: -0.68, pitch: 0.44, zoom: 1.0, autoRotate: false },
      hitNodes3D: [],
    };

    // Build DOM skeleton
    rootEl.innerHTML = buildSkeletonHTML(dataset);

    const els = {
      vizGrid: rootEl.querySelector("#t1bVizGrid"),
      panel2D: rootEl.querySelector("#t1bPanel2D"),
      panel3D: rootEl.querySelector("#t1bPanel3D"),
      stage2D: rootEl.querySelector("#t1bStage2D"),
      stage3D: rootEl.querySelector("#t1bStage3D"),
      svg2D: rootEl.querySelector("#t1bSvg2D"),
      canvas3D: rootEl.querySelector("#t1bCanvas3D"),
      tooltip: rootEl.querySelector("#t1bTooltip"),
      inspector: rootEl.querySelector("#t1bInspectorBody"),
      matrixContainer: rootEl.querySelector("#t1bMatrixContainer"),
      listContainer: rootEl.querySelector("#t1bListContainer"),
      browserCount: rootEl.querySelector("#t1bBrowserCount"),
      scenarioTitle: rootEl.querySelector("#t1bScenarioTitle"),
      scenarioBadge: rootEl.querySelector("#t1bScenarioBadge"),
      scenarioText: rootEl.querySelector("#t1bScenarioText"),
      scenarioPills: rootEl.querySelector("#t1bScenarioPills"),
      scenarioInput: rootEl.querySelector("#t1bScenarioInput"),
      presetNote: rootEl.querySelector("#t1bPresetNote"),
    };

    const ctx3d = els.canvas3D.getContext("2d");

    function labelOf(e) {
      return getLang() === "en" ? e.label_en : e.label_fr;
    }

    function selectEntry(id, opts = {}) {
      const entry = byId.get(id);
      if (!entry) return;
      state.selectedId = id;
      if (opts.syncZ !== false && state.activeZ !== "all") {
        state.activeZ = entry.z;
        syncStratumButtons();
      }
      renderAll();
    }

    function setActivePath(stepIds, meta = {}) {
      stopPathAnimation();
      state.activePathIds = stepIds.filter((id) => byId.has(id));
      state.pathCursor = state.activePathIds.length ? 0 : -1;
      if (meta.title) els.scenarioTitle.textContent = meta.title;
      if (meta.badge) els.scenarioBadge.textContent = meta.badge;
      if (meta.text) els.scenarioText.textContent = meta.text;
      renderScenarioPills();
      if (state.activePathIds.length) {
        const cur = byId.get(state.activePathIds[0]);
        if (cur) {
          state.selectedId = cur.id;
          if (state.activeZ !== "all") {
            state.activeZ = cur.z;
            syncStratumButtons();
          }
        }
      }
      renderAll();
    }

    function stopPathAnimation() {
      if (state.pathTimer) {
        clearInterval(state.pathTimer);
        state.pathTimer = null;
      }
      const playBtn = rootEl.querySelector("#t1bPathPlayBtn");
      if (playBtn) playBtn.textContent = getLang() === "en" ? "▶ Play" : "▶ Lire";
    }

    function stepPathForward() {
      if (!state.activePathIds.length) return;
      state.pathCursor = (state.pathCursor + 1) % state.activePathIds.length;
      const eid = state.activePathIds[state.pathCursor];
      const e = byId.get(eid);
      if (e) {
        state.selectedId = e.id;
        if (state.activeZ !== "all") {
          state.activeZ = e.z;
          syncStratumButtons();
        }
      }
      renderScenarioPills();
      renderAll();
    }

    function traceDissipationFrom(entry) {
      if (!entry) return;
      const chain = [entry.id];
      let z = entry.z;
      if (z === 0) {
        // already at rest
      } else if (z === 1) {
        chain.push("Z0_CENTER");
      } else {
        // Option 2a: step down Z -> Z-1 -> ... -> 2 -> 0 (shortcut 2 -> 0)
        for (let zz = z - 1; zz >= 2; zz -= 1) {
          chain.push(`Z${zz}_CENTER`);
        }
        chain.push("Z0_CENTER");
      }
      const en = getLang() === "en";
      setActivePath(chain, {
        title: en
          ? `Option 2a Dissipation — ${labelOf(entry)} → Wake Point`
          : `Dissipation Option 2a — ${labelOf(entry)} → Point de Veille`,
        badge: en ? "Stepwise ΔZ ∈ {-1,0,+1} & 2→0" : "Pas-à-pas ΔZ ∈ {-1,0,+1} & 2→0",
        text: en
          ? "Strict stepwise return across strata without revisiting Surprise (Z=1), using the unique 2 → 0 descending shortcut."
          : "Retour allostatique pas-à-pas strict sans repasser par Surprise (Z=1), via l'unique court-circuit descendant 2 → 0.",
      });
    }

    function syncStratumButtons() {
      rootEl.querySelectorAll("[data-t1b-z]").forEach((btn) => {
        const val = btn.dataset.t1bZ === "all" ? "all" : Number(btn.dataset.t1bZ);
        btn.classList.toggle("is-active", val === state.activeZ);
      });
    }

    function syncLayout() {
      const m = state.layoutMode;
      els.panel2D.classList.toggle("t1b-hidden", m === "3d");
      els.panel3D.classList.toggle("t1b-hidden", m === "2d");
      els.vizGrid.classList.toggle("is-single", m !== "split");
      rootEl.querySelectorAll("[data-t1b-layout]").forEach((btn) => {
        btn.classList.toggle("is-active", btn.dataset.t1bLayout === m);
      });
      setTimeout(() => {
        resize3DCanvas();
        render3D();
      }, 20);
    }

    // -----------------------------------------------------------------------
    // RENDER 2D SVG (Pure geometric L1 surface + anti-collision labels)
    // -----------------------------------------------------------------------
    function render2D() {
      const svg = els.svg2D;
      const isDark = state.theme === "dark";
      const en = getLang() === "en";
      const W = 780;
      const H = 660;
      const cx = W / 2;
      const cy = H / 2;
      const maxPlotR = 216;

      svg.innerHTML = "";
      svg.setAttribute("viewBox", `0 0 ${W} ${H}`);

      const bg = createSvgEl("rect", {
        x: 0,
        y: 0,
        width: W,
        height: H,
        fill: isDark ? "#070b14" : "#ffffff",
      });
      svg.appendChild(bg);

      // Defs (arrow marker for P2 & chords)
      const defs = createSvgEl("defs");
      const markerP2 = createSvgEl("marker", {
        id: "t1b-arr-p2",
        viewBox: "0 0 10 10",
        refX: 8,
        refY: 5,
        markerWidth: 6.5,
        markerHeight: 6.5,
        orient: "auto",
      });
      markerP2.appendChild(createSvgEl("path", { d: "M0,1 L10,5 L0,9 L2.5,5 Z", fill: "#f59e0b" }));
      defs.appendChild(markerP2);

      const markerAnt = createSvgEl("marker", {
        id: "t1b-arr-ant",
        viewBox: "0 0 10 10",
        refX: 8,
        refY: 5,
        markerWidth: 7,
        markerHeight: 7,
        orient: "auto-start-reverse",
      });
      markerAnt.appendChild(createSvgEl("path", { d: "M0,1 L10,5 L0,9 L2.5,5 Z", fill: "#10b981" }));
      defs.appendChild(markerAnt);
      svg.appendChild(defs);

      const viewport = createSvgEl("g", {
        transform: `translate(${cx + state.cam2d.tx}, ${cy + state.cam2d.ty}) scale(${state.cam2d.scale}) translate(${-cx}, ${-cy})`,
      });
      svg.appendChild(viewport);

      const isSuperposed = state.activeZ === "all";
      const refZ = isSuperposed ? 5 : Math.max(2, Number(state.activeZ));
      const refR = isSuperposed ? 8 : Math.max(2, 2 * refZ - 2);
      const pxPerUnit = maxPlotR / refR;

      const toPx = (x, y) => [cx + x * pxPerUnit, cy - y * pxPerUnit];

      // 1. Filled L1 diamond rings
      if (isSuperposed) {
        [5, 4, 3, 2].forEach((zLayer, idx) => {
          const rz = 2 * zLayer - 2;
          const rPx = rz * pxPerUnit;
          const pts = [
            `${cx},${cy - rPx}`,
            `${cx + rPx},${cy}`,
            `${cx},${cy + rPx}`,
            `${cx - rPx},${cy}`,
          ].join(" ");
          viewport.appendChild(
            createSvgEl("polygon", {
              points: pts,
              fill: idx % 2 === 0 ? (isDark ? "rgba(30,41,59,0.22)" : "#e2e8f0") : (isDark ? "rgba(51,65,85,0.22)" : "#f1f5f9"),
              stroke: isDark ? "rgba(148,163,184,0.45)" : "#475569",
              "stroke-width": zLayer === 5 ? 1.8 : 1.1,
            })
          );
        });
      } else if (Number(state.activeZ) >= 2) {
        const aRings = [1.0, 0.75, 0.5, 0.25];
        aRings.forEach((aFrac, idx) => {
          const rPx = refR * aFrac * pxPerUnit;
          const pts = [
            `${cx},${cy - rPx}`,
            `${cx + rPx},${cy}`,
            `${cx},${cy + rPx}`,
            `${cx - rPx},${cy}`,
          ].join(" ");
          const fillsDark = ["rgba(30,41,59,0.42)", "rgba(30,41,59,0.34)", "rgba(51,65,85,0.26)", "rgba(71,85,105,0.18)"];
          const fillsLight = ["#cbd5e1", "#dbe4ee", "#e8eef5", "#f4f7fb"];
          viewport.appendChild(
            createSvgEl("polygon", {
              points: pts,
              fill: isDark ? fillsDark[idx] : fillsLight[idx],
              stroke: idx === 0 ? (isDark ? "#cbd5e1" : "#0f172a") : (isDark ? "rgba(148,163,184,0.38)" : "#64748b"),
              "stroke-width": idx === 0 ? 2.0 : 0.9,
            })
          );
          const lbl = createSvgEl("text", {
            x: cx + rPx * 0.34,
            y: cy + rPx * 0.66 + 11,
            "text-anchor": "start",
            "font-size": 9.0,
            "font-weight": "bold",
            fill: isDark ? "#94a3b8" : "#334155",
            "paint-order": "stroke",
            stroke: isDark ? "#070b14" : "#ffffff",
            "stroke-width": 3,
          });
          lbl.textContent = `A = ${aFrac.toFixed(2).replace(".", ",")}`;
          viewport.appendChild(lbl);
        });
      } else {
        // Z=0 or Z=1 central operator spotlight
        viewport.appendChild(
          createSvgEl("circle", {
            cx,
            cy,
            r: 86,
            fill: isDark ? "rgba(56,189,248,0.08)" : "rgba(2,132,199,0.06)",
            stroke: isDark ? "rgba(56,189,248,0.4)" : "#0284c7",
            "stroke-dasharray": "4 4",
            "stroke-width": 1.3,
          })
        );
      }

      // 2. Rival L2 circle (Prediction P1)
      if (state.showL2Rival && (isSuperposed || Number(state.activeZ) >= 2)) {
        viewport.appendChild(
          createSvgEl("circle", {
            cx,
            cy,
            r: maxPlotR,
            fill: "none",
            stroke: isDark ? "#a78bfa" : "#6d28d9",
            "stroke-width": 1.4,
            "stroke-dasharray": "2 4",
          })
        );
      }

      // 3. 16 directional rays (when Z >= 2)
      if (isSuperposed || Number(state.activeZ) >= 2) {
        dataset.subsectors.forEach((sub) => {
          if (sub.pole_side === "center") return;
          if (Number(state.activeZ) === 2 && sub.ux !== 0 && sub.uy !== 0 && Math.abs(sub.ux) !== Math.abs(sub.uy)) {
            return; // Z=2 has 4 axes + 4 diagonals
          }
          const [rx, ry] = toPx(sub.ux * refR, sub.uy * refR);
          viewport.appendChild(
            createSvgEl("line", {
              x1: cx,
              y1: cy,
              x2: rx,
              y2: ry,
              stroke: isDark ? "rgba(148,163,184,0.28)" : "rgba(100,116,139,0.34)",
              "stroke-width": 0.9,
              "stroke-dasharray": "2.5 2.5",
            })
          );
        });
      }

      // 4. Axes +X/-X/+Y/-Y & Quadrant headers (Option 1A)
      const axisExtend = maxPlotR + 28;
      viewport.appendChild(createSvgEl("line", { x1: cx - axisExtend, y1: cy, x2: cx + axisExtend, y2: cy, stroke: isDark ? "rgba(203,213,225,0.45)" : "#334155", "stroke-width": 1.2 }));
      viewport.appendChild(createSvgEl("line", { x1: cx, y1: cy - axisExtend, x2: cx, y2: cy + axisExtend, stroke: isDark ? "rgba(203,213,225,0.45)" : "#334155", "stroke-width": 1.2 }));

      const axisTitles = [
        { x: cx + axisExtend + 8, y: cy + 4, anchor: "start", text: en ? "+X (Revisable)" : "+X (Révisable)" },
        { x: cx - axisExtend - 8, y: cy + 4, anchor: "end", text: en ? "−X (Locked)" : "−X (Bloqué)" },
        { x: cx, y: cy - axisExtend - 10, anchor: "middle", text: en ? "+Y (Controllable)" : "+Y (Contrôlable)" },
        { x: cx, y: cy + axisExtend + 16, anchor: "middle", text: en ? "−Y (Action Limit)" : "−Y (Limite d'action)" },
      ];
      axisTitles.forEach((ax) => {
        const t = createSvgEl("text", {
          x: ax.x,
          y: ax.y,
          "text-anchor": ax.anchor,
          "font-size": 10.5,
          "font-weight": "700",
          fill: isDark ? "#cbd5e1" : "#0f172a",
        });
        t.textContent = ax.text;
        viewport.appendChild(t);
      });

      const quadCorners = [
        { x: 24, y: 34, anchor: "start", t1: en ? "II · Agentic confrontation" : "II · Affrontement agentique", t2: "(−X, +Y)", c: QUAD_COLORS.Q2 },
        { x: W - 24, y: 34, anchor: "end", t1: en ? "I · Positive synergy" : "I · Synergie positive", t2: "(+X, +Y)", c: QUAD_COLORS.Q1 },
        { x: 24, y: H - 32, anchor: "start", t1: en ? "III · Low-control aversive" : "III · Faible contrôle aversif", t2: "(−X, −Y)", c: QUAD_COLORS.Q3 },
        { x: W - 24, y: H - 32, anchor: "end", t1: en ? "IV · Secondary accommodation" : "IV · Accommodation secondaire", t2: "(+X, −Y)", c: QUAD_COLORS.Q4 },
      ];
      quadCorners.forEach((q) => {
        const t = createSvgEl("text", { x: q.x, y: q.y, "text-anchor": q.anchor, "font-size": 11, "font-weight": "700", fill: q.c });
        t.textContent = q.t1;
        viewport.appendChild(t);
        const s = createSvgEl("text", { x: q.x, y: q.y + 13, "text-anchor": q.anchor, "font-size": 9.5, fill: isDark ? "#94a3b8" : "#475569" });
        s.textContent = q.t2;
        viewport.appendChild(s);
      });

      // 5. P2 Axial Instability arrows (Option 3b: Peur & Tristesse only in Z=2)
      if (state.showP2Arrows && (isSuperposed || Number(state.activeZ) === 2)) {
        const scaleR2 = isSuperposed ? 2 : 2;
        const peur = byId.get("Z2_A1_second");
        const trist = byId.get("Z2_A2_second");
        const colere = byId.get("Z2_D2_first");
        const degout = byId.get("Z2_D1_second");
        const calme = byId.get("Z2_D2_second");
        if (peur && trist && colere && degout && calme) {
          const drawP2Curve = (fromE, toE, bendX, bendY) => {
            const [x1, y1] = toPx(fromE.x, fromE.y);
            const [x2, y2] = toPx(toE.x, toE.y);
            const mx = (x1 + x2) / 2 + bendX;
            const my = (y1 + y2) / 2 + bendY;
            viewport.appendChild(
              createSvgEl("path", {
                d: `M ${x1},${y1} Q ${mx},${my} ${x2},${y2}`,
                fill: "none",
                stroke: "#f59e0b",
                "stroke-width": 1.6,
                "stroke-dasharray": "4 3",
                "marker-end": "url(#t1b-arr-p2)",
                opacity: 0.85,
              })
            );
          };
          drawP2Curve(peur, colere, -18, -14);
          drawP2Curve(peur, degout, -18, 14);
          drawP2Curve(trist, degout, -14, 18);
          drawP2Curve(trist, calme, 14, 18);
        }
      }

      // 6. Visible entries on active 2D view
      const visible = dataset.entries.filter((e) => {
        if (isSuperposed) return e.z >= 2 || e.id === "Z0_CENTER";
        return e.z === Number(state.activeZ);
      });

      const selected = state.selectedId ? byId.get(state.selectedId) : null;

      // 7. All conjugate chords (optional)
      if (state.showAllChords && !isSuperposed && Number(state.activeZ) >= 2) {
        const seen = new Set();
        visible.forEach((e) => {
          if (e.pole_side !== "first") return;
          const ant = byId.get(e.primary_antagonist_id);
          if (!ant) return;
          const key = [e.id, ant.id].sort().join("|");
          if (seen.has(key)) return;
          seen.add(key);
          const [x1, y1] = toPx(e.x, e.y);
          const [x2, y2] = toPx(ant.x, ant.y);
          const pMeta = pairByCode.get(e.pair_code);
          viewport.appendChild(
            createSvgEl("line", {
              x1,
              y1,
              x2,
              y2,
              stroke: pMeta ? pMeta.pair_color : "#38bdf8",
              "stroke-width": 1.15,
              "stroke-dasharray": e.symmetry_type === "ECHANGE_CONTRALATERAL" ? "4 3" : "2 3",
              opacity: 0.45,
            })
          );
        });
      }

      // 8. Active antagonism chord
      if (selected && selected.pole_side !== "center") {
        const antPrimary = byId.get(selected.primary_antagonist_id);
        const showChord = antPrimary && (isSuperposed || antPrimary.z === Number(state.activeZ));
        if (showChord && (isSuperposed || selected.z === Number(state.activeZ))) {
          const [sx, sy] = toPx(selected.x, selected.y);
          selected.antagonist_ids.forEach((aid, idx) => {
            const ant = byId.get(aid);
            if (!ant || (!isSuperposed && ant.z !== Number(state.activeZ))) return;
            const [ax, ay] = toPx(ant.x, ant.y);
            viewport.appendChild(
              createSvgEl("line", {
                x1: sx,
                y1: sy,
                x2: ax,
                y2: ay,
                stroke: idx === 0 ? "#10b981" : "#38bdf8",
                "stroke-width": idx === 0 ? 2.4 : 1.5,
                "stroke-dasharray": idx === 0 ? "6 3" : "3 3",
                "marker-start": idx === 0 ? "url(#t1b-arr-ant)" : "",
                "marker-end": idx === 0 ? "url(#t1b-arr-ant)" : "",
                opacity: idx === 0 ? 0.95 : 0.65,
              })
            );
          });
        }
      }

      // 9. Active scenario / dissipation trajectory on 2D
      if (state.activePathIds.length >= 2) {
        const pts = [];
        state.activePathIds.forEach((eid) => {
          const e = byId.get(eid);
          if (!e) return;
          if (!isSuperposed && e.z !== Number(state.activeZ) && e.pole_side !== "center") return;
          const [px, py] = toPx(e.x, e.y);
          pts.push([px, py, e]);
        });
        for (let i = 0; i < pts.length - 1; i += 1) {
          viewport.appendChild(
            createSvgEl("line", {
              x1: pts[i][0],
              y1: pts[i][1],
              x2: pts[i + 1][0],
              y2: pts[i + 1][1],
              stroke: "#ec4899",
              "stroke-width": 2.2,
              "stroke-dasharray": "5 3",
              opacity: 0.85,
            })
          );
        }
      }

      // 10. Draw nodes & smart anti-collision labels
      const placedBoxes = [];
      const antSet = new Set(selected ? selected.antagonist_ids : []);
      const compId = selected ? selected.radial_companion_id : null;

      // Sort so perimeter & selected are drawn crisply
      const sortedVisible = [...visible].sort((a, b) => {
        if (a.id === state.selectedId) return 1;
        if (b.id === state.selectedId) return -1;
        return a.a - b.a;
      });

      sortedVisible.forEach((e) => {
        const [px, py] = toPx(e.x, e.y);
        const isSel = e.id === state.selectedId;
        const isAnt = antSet.has(e.id);
        const isComp = e.id === compId;
        const qColor = QUAD_COLORS[e.quadrant] || "#94a3b8";
        const isHi = e.radial_tier === "perimeter_A_high";
        const gNode = createSvgEl("g", { style: "cursor:pointer" });

        if (isSel || isAnt || isComp) {
          gNode.appendChild(
            createSvgEl("circle", {
              cx: px,
              cy: py,
              r: isSel ? 12 : 10,
              fill: "none",
              stroke: isSel ? "#facc15" : (isAnt ? "#10b981" : "#ec4899"),
              "stroke-width": isSel ? 2.4 : 1.8,
              opacity: 0.9,
            })
          );
        }

        if (e.rolls_contingency && state.showRollsTags) {
          gNode.appendChild(
            createSvgEl("circle", {
              cx: px,
              cy: py,
              r: 9,
              fill: "none",
              stroke: "#fbbf24",
              "stroke-width": 1.3,
              "stroke-dasharray": "2 2",
            })
          );
        }

        if (e.pole_side === "center") {
          gNode.appendChild(
            createSvgEl("rect", {
              x: px - 5.5,
              y: py - 5.5,
              width: 11,
              height: 11,
              rx: 2.5,
              fill: isDark ? "#f8fafc" : "#0f172a",
              stroke: isDark ? "#070b14" : "#ffffff",
              "stroke-width": 1.5,
            })
          );
        } else if (isHi) {
          gNode.appendChild(
            createSvgEl("circle", {
              cx: px,
              cy: py,
              r: isSel ? 6.5 : 5.5,
              fill: qColor,
              stroke: isDark ? "#070b14" : "#ffffff",
              "stroke-width": 1.5,
            })
          );
        } else {
          gNode.appendChild(
            createSvgEl("circle", {
              cx: px,
              cy: py,
              r: isSel ? 6.2 : 5.2,
              fill: isDark ? "#070b14" : "#ffffff",
              stroke: qColor,
              "stroke-width": 2.3,
            })
          );
        }

        // Label placement with anti-collision
        const showLabel = !isSuperposed || e.z === 2 || (e.z === 5 && isHi) || isSel || isAnt;
        if (showLabel) {
          const textStr = e.rolls_contingency && state.showRollsTags
            ? `${labelOf(e)} [${e.rolls_contingency}]`
            : labelOf(e);
          const fontSize = isSel || isAnt ? 11 : (e.pole_side === "center" ? 10.5 : 9.6);
          const estW = textStr.length * fontSize * 0.56 + 10;
          const estH = 14;

          let lx, ly, anchor;
          if (e.pole_side === "center") {
            lx = px + 10;
            ly = py + 15;
            anchor = "start";
          } else {
            const dist = Math.hypot(px - cx, py - cy) || 1;
            const nx = (px - cx) / dist;
            const ny = (py - cy) / dist;
            const push = isHi ? 13 : 10;
            lx = px + nx * push;
            ly = py + ny * push + 3.5;
            anchor = nx > 0.18 ? "start" : (nx < -0.18 ? "end" : "middle");
            if (Math.abs(nx) <= 0.18 && ny > 0) ly += 5;
            if (Math.abs(nx) <= 0.18 && ny < 0) ly -= 4;
            if (Math.abs(ny) <= 0.18 && Math.abs(nx) > 0.8) ly -= 10;
          }

          // Nudge vertically if overlapping an already-placed label
          for (let attempt = 0; attempt < 8; attempt += 1) {
            const boxX = anchor === "start" ? lx : (anchor === "end" ? lx - estW : lx - estW / 2);
            const boxY = ly - estH + 2;
            const overlaps = placedBoxes.some(
              (b) => !(boxX + estW < b.x || boxX > b.x + b.w || boxY + estH < b.y || boxY > b.y + b.h)
            );
            if (!overlaps) {
              placedBoxes.push({ x: boxX, y: boxY, w: estW, h: estH });
              break;
            }
            ly += (attempt % 2 === 0 ? 1 : -1) * (attempt + 1) * 7.5;
          }

          const lbl = createSvgEl("text", {
            x: lx,
            y: ly,
            "text-anchor": anchor,
            "font-size": fontSize,
            "font-weight": isSel || isAnt ? "700" : "600",
            fill: isSel ? "#facc15" : (isAnt ? "#10b981" : (isDark ? "#e2e8f0" : "#0f172a")),
            "paint-order": "stroke",
            stroke: isDark ? "#070b14" : "#ffffff",
            "stroke-width": 3.4,
            "stroke-linejoin": "round",
          });
          lbl.textContent = textStr;
          gNode.appendChild(lbl);
        }

        gNode.addEventListener("mouseenter", (ev) => showTooltip(ev, e));
        gNode.addEventListener("mousemove", (ev) => moveTooltip(ev));
        gNode.addEventListener("mouseleave", hideTooltip);
        gNode.addEventListener("click", (ev) => {
          ev.stopPropagation();
          selectEntry(e.id, { syncZ: false });
        });

        viewport.appendChild(gNode);
      });
    }

    // -----------------------------------------------------------------------
    // RENDER 3D CANVAS (Pure HiDPI Painter's Algorithm Pyramid — zero CDN)
    // -----------------------------------------------------------------------
    function resize3DCanvas() {
      const rect = els.stage3D.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(300, Math.floor(rect.width));
      const h = Math.max(300, Math.floor(rect.height));
      if (els.canvas3D.width !== w * dpr || els.canvas3D.height !== h * dpr) {
        els.canvas3D.width = w * dpr;
        els.canvas3D.height = h * dpr;
      }
      ctx3d.setTransform(dpr, 0, 0, dpr, 0, 0);
      return { w, h };
    }

    function project3DPoint(x, y, z, w, h) {
      const yaw = state.cam3d.yaw;
      const pitch = state.cam3d.pitch;
      const cy = Math.cos(yaw);
      const sy = Math.sin(yaw);
      const cp = Math.cos(pitch);
      const sp = Math.sin(pitch);

      // Upright Z-elevation: pitch=0 is side profile (Z=5 at top, Z=0 at bottom), pitch~pi/2 is top-down
      const zCentered = (z - 2.5) * 1.95;
      const rx = x * cy - y * sy;
      const ry = x * sy + y * cy;
      const up = zCentered * cp + ry * sp;
      const depth = -ry * cp + zCentered * sp;

      const baseScale = Math.min(w, h) * 0.042 * state.cam3d.zoom;
      const camDist = 28;
      const persp = camDist / (camDist - depth * 0.52);
      return {
        sx: w / 2 + rx * baseScale * persp,
        sy: h / 2 - up * baseScale * persp,
        depth,
        scale: persp,
      };
    }

    function render3D() {
      const { w, h } = resize3DCanvas();
      const isDark = state.theme === "dark";
      const en = getLang() === "en";
      ctx3d.clearRect(0, 0, w, h);

      ctx3d.fillStyle = isDark ? "#070b14" : "#ffffff";
      ctx3d.fillRect(0, 0, w, h);

      const isSuperposed = state.activeZ === "all";
      const activeZNum = isSuperposed ? null : Number(state.activeZ);
      const baseLayers = state.isolateLayer3D && activeZNum !== null ? [activeZNum] : [0, 1, 2, 3, 4, 5];
      const layersToDraw = Math.sin(state.cam3d.pitch) < 0 ? [...baseLayers].reverse() : baseLayers;

      // Draw central vertical spine Z=0 -> Z=5
      const spine0 = project3DPoint(0, 0, 0, w, h);
      const spine5 = project3DPoint(0, 0, 5, w, h);
      ctx3d.save();
      ctx3d.beginPath();
      ctx3d.setLineDash([4, 4]);
      ctx3d.strokeStyle = isDark ? "rgba(148,163,184,0.42)" : "rgba(71,85,105,0.45)";
      ctx3d.lineWidth = 1.4;
      ctx3d.moveTo(spine0.sx, spine0.sy);
      ctx3d.lineTo(spine5.sx, spine5.sy);
      ctx3d.stroke();
      ctx3d.restore();

      // Draw pyramid ridge lines from Z=2 corners to Z=5 corners
      if (!state.isolateLayer3D) {
        const dirs = [[1, 0], [0, 1], [-1, 0], [0, -1]];
        ctx3d.save();
        ctx3d.strokeStyle = isDark ? "rgba(148,163,184,0.22)" : "rgba(100,116,139,0.28)";
        ctx3d.lineWidth = 1;
        dirs.forEach(([dx, dy]) => {
          const pLow = project3DPoint(dx * 2, dy * 2, 2, w, h);
          const pTop = project3DPoint(dx * 8, dy * 8, 5, w, h);
          ctx3d.beginPath();
          ctx3d.moveTo(pLow.sx, pLow.sy);
          ctx3d.lineTo(pTop.sx, pTop.sy);
          ctx3d.stroke();
        });
        ctx3d.restore();
      }

      // Draw each stratum L1 diamond
      layersToDraw.forEach((z) => {
        if (z < 2) return;
        const rz = 2 * z - 2;
        const isActiveLayer = activeZNum === null || activeZNum === z;
        const corners = [
          project3DPoint(0, rz, z, w, h),
          project3DPoint(rz, 0, z, w, h),
          project3DPoint(0, -rz, z, w, h),
          project3DPoint(-rz, 0, z, w, h),
        ];

        ctx3d.save();
        ctx3d.beginPath();
        corners.forEach((pt, idx) => (idx === 0 ? ctx3d.moveTo(pt.sx, pt.sy) : ctx3d.lineTo(pt.sx, pt.sy)));
        ctx3d.closePath();
        ctx3d.fillStyle = isActiveLayer
          ? (isDark ? "rgba(56,189,248,0.10)" : "rgba(2,132,199,0.09)")
          : (isDark ? "rgba(30,41,59,0.14)" : "rgba(148,163,184,0.10)");
        ctx3d.fill();
        ctx3d.strokeStyle = isActiveLayer
          ? (isDark ? "rgba(226,232,240,0.68)" : "rgba(15,23,42,0.75)")
          : (isDark ? "rgba(148,163,184,0.28)" : "rgba(100,116,139,0.32)");
        ctx3d.lineWidth = isActiveLayer ? 1.7 : 1.0;
        ctx3d.stroke();

        // Inner A = 0.50 iso-activation diamond
        if (isActiveLayer) {
          const inner = [
            project3DPoint(0, rz * 0.5, z, w, h),
            project3DPoint(rz * 0.5, 0, z, w, h),
            project3DPoint(0, -rz * 0.5, z, w, h),
            project3DPoint(-rz * 0.5, 0, z, w, h),
          ];
          ctx3d.beginPath();
          inner.forEach((pt, idx) => (idx === 0 ? ctx3d.moveTo(pt.sx, pt.sy) : ctx3d.lineTo(pt.sx, pt.sy)));
          ctx3d.closePath();
          ctx3d.setLineDash([3, 3]);
          ctx3d.strokeStyle = isDark ? "rgba(148,163,184,0.35)" : "rgba(100,116,139,0.42)";
          ctx3d.lineWidth = 0.9;
          ctx3d.stroke();
        }
        ctx3d.restore();

        // Stratum label on the side + subtle +X/+Y reference on highest drawn layer >= 2
        const tagPt = project3DPoint(rz + 0.6, 0, z, w, h);
        ctx3d.save();
        ctx3d.font = `600 10.5px "JetBrains Mono", monospace`;
        ctx3d.fillStyle = isActiveLayer ? (isDark ? "#38bdf8" : "#0369a1") : (isDark ? "#64748b" : "#94a3b8");
        ctx3d.fillText(`Z=${z}`, tagPt.sx + 4, tagPt.sy + 3);
        const refLayerZ = activeZNum !== null && activeZNum >= 2 && state.isolateLayer3D ? activeZNum : 5;
        if (z === refLayerZ) {
          const pXp = project3DPoint(rz + 0.7, 0.35, z, w, h);
          const pYp = project3DPoint(0, rz + 0.7, z, w, h);
          ctx3d.font = `700 10px "JetBrains Mono", monospace`;
          ctx3d.fillStyle = isDark ? "#cbd5e1" : "#334155";
          ctx3d.fillText("+X", pXp.sx + 2, pXp.sy - 6);
          ctx3d.fillText("+Y", pYp.sx - 6, pYp.sy - 4);
        }
        ctx3d.restore();
      });

      // Active antagonism chord in 3D
      const selected = state.selectedId ? byId.get(state.selectedId) : null;
      if (selected && selected.pole_side !== "center") {
        const pSel = project3DPoint(selected.x, selected.y, selected.z, w, h);
        selected.antagonist_ids.forEach((aid, idx) => {
          const ant = byId.get(aid);
          if (!ant) return;
          const pAnt = project3DPoint(ant.x, ant.y, ant.z, w, h);
          ctx3d.save();
          ctx3d.beginPath();
          ctx3d.setLineDash(idx === 0 ? [6, 3] : [3, 3]);
          ctx3d.strokeStyle = idx === 0 ? "#10b981" : "#38bdf8";
          ctx3d.lineWidth = idx === 0 ? 2.4 : 1.4;
          ctx3d.moveTo(pSel.sx, pSel.sy);
          ctx3d.lineTo(pAnt.sx, pAnt.sy);
          ctx3d.stroke();
          ctx3d.restore();
        });
      }

      // Active trajectory in 3D
      if (state.activePathIds.length >= 2) {
        const pathPts = state.activePathIds
          .map((id) => byId.get(id))
          .filter(Boolean)
          .map((e) => ({ e, p: project3DPoint(e.x, e.y, e.z, w, h) }));
        ctx3d.save();
        ctx3d.beginPath();
        pathPts.forEach((item, idx) => (idx === 0 ? ctx3d.moveTo(item.p.sx, item.p.sy) : ctx3d.lineTo(item.p.sx, item.p.sy)));
        ctx3d.strokeStyle = "#ec4899";
        ctx3d.lineWidth = 2.4;
        ctx3d.stroke();
        ctx3d.restore();
      }

      // Collect and depth-sort visible 3D nodes
      const visibleEntries = dataset.entries.filter((e) => !state.isolateLayer3D || activeZNum === null || e.z === activeZNum);
      const projected = visibleEntries.map((e) => {
        const pt = project3DPoint(e.x, e.y, e.z, w, h);
        return { e, ...pt };
      });
      projected.sort((a, b) => a.depth - b.depth);

      const antSet = new Set(selected ? selected.antagonist_ids : []);
      state.hitNodes3D = [];
      const pending3DLabels = [];

      projected.forEach((node) => {
        const e = node.e;
        const isSel = e.id === state.selectedId;
        const isAnt = antSet.has(e.id);
        const isActiveZ = activeZNum === null || e.z === activeZNum;
        const alpha = isActiveZ || isSel || isAnt ? 0.96 : 0.34;
        const pMeta = pairByCode.get(e.pair_code);
        let baseCol = QUAD_COLORS[e.quadrant] || "#94a3b8";
        if (state.colorMode3D === "activation") {
          baseCol = activationColor(e.a, isDark);
        } else if (state.colorMode3D === "pair" && pMeta) {
          baseCol = pMeta.pair_color;
        }
        const radius = (e.pole_side === "center" ? 5.2 : (e.radial_tier === "perimeter_A_high" ? 5.0 : 4.2)) * node.scale;

        ctx3d.save();
        if (isSel || isAnt) {
          ctx3d.beginPath();
          ctx3d.arc(node.sx, node.sy, radius + 4.5, 0, Math.PI * 2);
          ctx3d.strokeStyle = isSel ? "#facc15" : "#10b981";
          ctx3d.lineWidth = 2.2;
          ctx3d.stroke();
        }

        if (e.pole_side === "center") {
          ctx3d.fillStyle = hexToRgba(isDark ? "#f8fafc" : "#0f172a", alpha);
          ctx3d.strokeStyle = isDark ? "#070b14" : "#ffffff";
          ctx3d.lineWidth = 1.3;
          ctx3d.fillRect(node.sx - radius, node.sy - radius, radius * 2, radius * 2);
          ctx3d.strokeRect(node.sx - radius, node.sy - radius, radius * 2, radius * 2);
        } else if (e.radial_tier === "perimeter_A_high") {
          ctx3d.beginPath();
          ctx3d.arc(node.sx, node.sy, radius, 0, Math.PI * 2);
          ctx3d.fillStyle = hexToRgba(baseCol, alpha);
          ctx3d.fill();
          ctx3d.strokeStyle = isDark ? "#070b14" : "#ffffff";
          ctx3d.lineWidth = 1.2;
          ctx3d.stroke();
        } else {
          ctx3d.beginPath();
          ctx3d.arc(node.sx, node.sy, radius, 0, Math.PI * 2);
          ctx3d.fillStyle = isDark ? "#070b14" : "#ffffff";
          ctx3d.fill();
          ctx3d.strokeStyle = hexToRgba(baseCol, alpha);
          ctx3d.lineWidth = 2.0;
          ctx3d.stroke();
        }
        ctx3d.restore();

        const shouldLabel =
          state.showLabels3D &&
          (isSel ||
            isAnt ||
            e.pole_side === "center" ||
            (activeZNum !== null && e.z === activeZNum && (e.radial_tier === "perimeter_A_high" || state.isolateLayer3D)));
        if (shouldLabel) {
          const prio = isSel ? 4 : (isAnt ? 3 : (e.pole_side === "center" ? 2 : 1));
          pending3DLabels.push({ e, sx: node.sx, sy: node.sy, r: radius, isSel, isAnt, prio });
        }

        state.hitNodes3D.push({ e, sx: node.sx, sy: node.sy, r: Math.max(8, radius + 4) });
      });

      // Draw 3D labels after nodes with anti-collision box pruning
      pending3DLabels.sort((a, b) => b.prio - a.prio || a.e.id.localeCompare(b.e.id));
      const placed3DBoxes = [];
      ctx3d.save();
      pending3DLabels.forEach((item) => {
        const text = labelOf(item.e);
        const fontSize = item.isSel ? 11.2 : 9.8;
        ctx3d.font = `${item.isSel || item.isAnt ? "700" : "600"} ${fontSize}px "Inter", sans-serif`;
        const lx = item.sx + item.r + 5;
        const ly = item.sy + 3.5;
        const bw = ctx3d.measureText(text).width + 6;
        const bh = 14;
        const bx = lx - 2;
        const by = ly - 11;
        const collides = placed3DBoxes.some(
          (b) => !(bx + bw < b.x || bx > b.x + b.w || by + bh < b.y || by > b.y + b.h)
        );
        if (collides && !item.isSel && !item.isAnt) return;
        placed3DBoxes.push({ x: bx, y: by, w: bw, h: bh });
        ctx3d.lineWidth = 3.2;
        ctx3d.strokeStyle = isDark ? "rgba(7,11,20,0.94)" : "rgba(255,255,255,0.96)";
        ctx3d.strokeText(text, lx, ly);
        ctx3d.fillStyle = item.isSel ? "#facc15" : (item.isAnt ? "#10b981" : (isDark ? "#e2e8f0" : "#0f172a"));
        ctx3d.fillText(text, lx, ly);
      });
      ctx3d.restore();

      // Top-left 3D compass indicator
      ctx3d.save();
      ctx3d.font = `600 10.5px "JetBrains Mono", monospace`;
      ctx3d.fillStyle = isDark ? "#94a3b8" : "#475569";
      const zLbl = activeZNum === null ? (en ? "All Z=0..5" : "Toutes Z=0..5") : `Z = ${activeZNum}`;
      ctx3d.fillText(`${zLbl} · |X|+|Y| ≤ R(Z)`, 12, 20);
      ctx3d.restore();
    }

    // -----------------------------------------------------------------------
    // RENDER INSPECTOR
    // -----------------------------------------------------------------------
    function renderInspector() {
      const en = getLang() === "en";
      const e = state.selectedId ? byId.get(state.selectedId) : null;
      if (!e) {
        els.inspector.innerHTML = `<div class="t1b-subcard t1b-muted">${en ? "Select any state on the 2D or 3D map." : "Sélectionnez un repère sur la carte 2D ou 3D."}</div>`;
        return;
      }

      const st = stratumByZ.get(e.z);
      const pMeta = pairByCode.get(e.pair_code);
      const comp = e.radial_companion_id ? byId.get(e.radial_companion_id) : null;
      const antPri = byId.get(e.primary_antagonist_id);
      const antAlt = e.antagonist_ids.length > 1 ? byId.get(e.antagonist_ids[1]) : null;
      const tierBadge =
        e.pole_side === "center"
          ? (en ? "Central operator (A → 0)" : "Opérateur central (A → 0)")
          : e.radial_tier === "perimeter_A_high"
            ? (en ? "Perimeter (High A)" : "Périmètre (A élevé)")
            : (en ? "Interior surface (Low/Mod A)" : "Surface intérieure (A modéré/bas)");

      const polBadge =
        e.hedonic_polarity === "POS"
          ? `<span style="color:#10b981;font-weight:700">${en ? "Positive (+X / +Y)" : "Positive (+X / +Y)"}</span>`
          : e.hedonic_polarity === "NEG"
            ? `<span style="color:#ef4444;font-weight:700">${en ? "Negative (−X / −Y)" : "Négative (−X / −Y)"}</span>`
            : `<span class="t1b-muted">${en ? "Neutral (0, 0)" : "Neutre (0, 0)"}</span>`;

      const rollsHtml = e.rolls_contingency
        ? `<span class="t1b-badge t1b-badge--rolls">Rolls 2×2 : ${e.rolls_contingency}</span>`
        : "";
      const p2Html = e.p2_unstable
        ? `<span class="t1b-badge t1b-badge--p2">${en ? "P2 Axial Instability (Option 3b)" : "Instabilité axiale P2 (Option 3b)"}</span>`
        : "";

      const lineageHtml = (e.vertical_lineage_ids || [])
        .map((lid) => {
          const le = byId.get(lid);
          if (!le) return "";
          const activeCls = le.id === e.id ? "is-selected" : "";
          return `<button type="button" class="t1b-term-pill ${activeCls}" data-t1b-pick="${le.id}"><span class="t1b-mono">Z${le.z}</span> ${labelOf(le)}</button>`;
        })
        .join("");

      const compHtml = comp
        ? `<div class="t1b-subcard" style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <div>
              <div class="t1b-kv-label">${en ? "Same (X,Y,Z) · Radial Companion (Option 1A)" : "Même (X,Y,Z) · Compagnon radial (Option 1A)"}</div>
              <div style="font-size:12px;margin-top:2px;"><strong>${labelOf(comp)}</strong> <span class="t1b-mono t1b-muted">(A = ${comp.a.toFixed(2)})</span></div>
            </div>
            <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-pick="${comp.id}">${en ? "Switch ↔" : "Basculer ↔"}</button>
          </div>`
        : "";

      const antHtml =
        e.pole_side === "center"
          ? `<div class="t1b-subcard">
              <div class="t1b-kv-label">${en ? "Conjugate Antagonist A(0,0,Z)" : "Antagoniste conjugué A(0,0,Z)"}</div>
              <div style="font-size:12px;margin-top:4px;">${en ? "Auto-dual fixed center: A(0,0,Z) = (0,0,Z)" : "Centre fixe auto-dual : A(0, 0, Z) = (0, 0, Z)"}</div>
            </div>`
          : `<div class="t1b-subcard" style="border-color:rgba(16,185,129,0.45);">
              <div class="t1b-between">
                <span class="t1b-kv-label">${en ? "Conjugate Antagonist A(X,Y,Z)" : "Antagoniste conjugué A(X,Y,Z)"}</span>
                <span class="t1b-mono" style="font-size:10.5px;color:#10b981;">${pMeta ? (en ? pMeta.symmetry_label_en : pMeta.symmetry_label_fr) : ""}</span>
              </div>
              <div class="t1b-row" style="margin-top:8px;">
                ${antPri ? `<button type="button" class="t1b-btn t1b-btn--sm" data-t1b-pick="${antPri.id}"><strong>${labelOf(antPri)}</strong> <span class="t1b-mono">(A=${antPri.a.toFixed(2)})</span> →</button>` : ""}
                ${antAlt ? `<button type="button" class="t1b-btn t1b-btn--sm" data-t1b-pick="${antAlt.id}"><strong>${labelOf(antAlt)}</strong> <span class="t1b-mono">(A=${antAlt.a.toFixed(2)})</span> →</button>` : ""}
              </div>
              ${antAlt ? `<div class="t1b-muted" style="font-size:11px;margin-top:6px;">${en ? "Option 1A: A(X,Y,Z) couples directional rays without imposing A′ = A." : "Option 1A : A(X,Y,Z) couple les rayons directionnels sans imposer A′ = A."}</div>` : ""}
            </div>`;

      els.inspector.innerHTML = `
        <div style="display:flex;flex-direction:column;gap:10px;">
          <div class="t1b-row">
            <span class="t1b-badge ${e.z <= 2 ? "t1b-badge--canon" : "t1b-badge--study1"}">Z = ${e.z} · ${en ? st.status_label_en : st.status_label_fr}</span>
            ${rollsHtml}
            ${p2Html}
          </div>

          <div>
            <div style="display:flex;align-items:baseline;justify-content:space-between;gap:8px;">
              <h3 style="margin:0;font-size:1.4rem;font-weight:800;">${labelOf(e)}</h3>
              <span class="t1b-mono t1b-muted" style="font-size:12px;">${en ? e.label_fr : e.label_en}</span>
            </div>
            <div class="t1b-mono" style="font-size:11.5px;color:var(--t1b-accent);margin-top:2px;">
              ${e.pair_code} · ${e.subsector_lean}
            </div>
          </div>

          <p style="margin:0;font-size:12.5px;line-height:1.5;" class="t1b-muted">${en ? e.desc_en : e.desc_fr}</p>

          <div class="t1b-inspector-kv">
            <div class="t1b-kv-box">
              <div class="t1b-kv-label">${en ? "Surface coords (x, y, Z)" : "Coords surface (x, y, Z)"}</div>
              <div class="t1b-kv-val t1b-mono">(${fmtNum(e.x)}, ${fmtNum(e.y)}, ${e.z})</div>
            </div>
            <div class="t1b-kv-box">
              <div class="t1b-kv-label">${en ? "Unit ray (uX, uY)" : "Rayon unitaire (uX, uY)"}</div>
              <div class="t1b-kv-val t1b-mono">(${fmtNum(e.ux)}, ${fmtNum(e.uy)})</div>
            </div>
            <div class="t1b-kv-box">
              <div class="t1b-kv-label">${en ? "Radial tier" : "Régime radial"}</div>
              <div class="t1b-kv-val">${tierBadge}</div>
            </div>
            <div class="t1b-kv-box">
              <div class="t1b-kv-label">${en ? "Hedonic valence (P4)" : "Valence hédonique (P4)"}</div>
              <div class="t1b-kv-val">${polBadge}</div>
            </div>
          </div>

          <div class="t1b-kv-box">
            <div class="t1b-between">
              <span class="t1b-kv-label">${en ? "Autonomous activation channel A ∈ (0, 1]" : "Canal d'activation autonome A ∈ (0, 1]"}</span>
              <span class="t1b-mono" style="font-size:12px;font-weight:700;">A = ${e.a.toFixed(2)}</span>
            </div>
            <div class="t1b-meter-track"><div class="t1b-meter-fill" style="width:${Math.round(e.a * 100)}%"></div></div>
          </div>

          ${compHtml}
          ${antHtml}

          <div class="t1b-subcard">
            <div class="t1b-kv-label" style="margin-bottom:6px;">${en ? "Vertical Subsector Lineage (Z = 2..5)" : "Lignée verticale du sous-secteur (Z = 2..5)"}</div>
            <div class="t1b-row">${lineageHtml}</div>
          </div>

          <div class="t1b-row">
            <button type="button" class="t1b-btn t1b-btn--primary" id="t1bTraceDissBtn" style="flex:1 1 auto;justify-content:center;">
              ${en ? "Trace Option 2a Dissipation (Z → 0)" : "Tracer dissipation Option 2a (Z → 0)"}
            </button>
            <button type="button" class="t1b-btn" id="t1bClearPathBtn2">${en ? "Clear" : "Effacer"}</button>
          </div>
        </div>
      `;

      els.inspector.querySelectorAll("[data-t1b-pick]").forEach((btn) => {
        btn.addEventListener("click", () => selectEntry(btn.dataset.t1bPick));
      });
      const dissBtn = els.inspector.querySelector("#t1bTraceDissBtn");
      if (dissBtn) dissBtn.addEventListener("click", () => traceDissipationFrom(e));
      const clrBtn = els.inspector.querySelector("#t1bClearPathBtn2");
      if (clrBtn) clrBtn.addEventListener("click", () => setActivePath([], {}));
    }

    // -----------------------------------------------------------------------
    // RENDER INTERACTIVE TABLEAU 1b MATRIX & FILTERED LIST
    // -----------------------------------------------------------------------
    function renderBrowser() {
      const en = getLang() === "en";
      const q = stripAccents(state.search.trim());
      const filtered = dataset.entries.filter((e) => {
        if (state.filterZ !== "all" && e.z !== Number(state.filterZ)) return false;
        if (state.filterPair !== "all" && e.pair_code !== state.filterPair) return false;
        if (state.filterQuad !== "all" && e.quadrant !== state.filterQuad) return false;
        if (state.filterTier !== "all" && e.radial_tier !== state.filterTier) return false;
        if (q) {
          const hay = stripAccents(`${e.label_fr} ${e.label_en} ${e.pair_code} ${e.subsector_lean} ${e.group_fr}`);
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      els.browserCount.textContent = en
        ? `${filtered.length} / ${dataset.total_landmarks} landmarks displayed`
        : `${filtered.length} / ${dataset.total_landmarks} repères affichés`;

      els.matrixContainer.classList.toggle("t1b-hidden", state.browserMode !== "matrix");
      els.listContainer.classList.toggle("t1b-hidden", state.browserMode !== "list");

      const selected = state.selectedId ? byId.get(state.selectedId) : null;
      const antSet = new Set(selected ? selected.antagonist_ids : []);
      const filteredIds = new Set(filtered.map((e) => e.id));

      const pillHtml = (e) => {
        if (!e) return "";
        const dim = filteredIds.has(e.id) ? "" : "opacity:0.3;";
        const selCls = e.id === state.selectedId ? "is-selected" : (antSet.has(e.id) ? "is-antag" : "");
        const dotCls = e.pole_side === "center" ? "" : (e.radial_tier === "perimeter_A_high" ? "is-hi" : "is-lo");
        const dot = dotCls ? `<span class="t1b-dot-mini ${dotCls}"></span>` : "";
        const tag = e.rolls_contingency ? ` <span class="t1b-mono" style="font-size:10px;opacity:0.85;">[${e.rolls_contingency}]</span>` : "";
        return `<button type="button" class="t1b-term-pill ${selCls}" style="${dim}" data-t1b-pick="${e.id}">${dot}${labelOf(e)}${tag}</button>`;
      };

      // Matrix view (Tableau 1b structure)
      if (state.browserMode === "matrix") {
        let html = `<div class="t1b-table-wrap"><table class="t1b-table"><thead><tr>
          <th>${en ? "Pair" : "Paire"}</th>
          <th>${en ? "Conjugate rays & Lean 4 subsectors" : "Rayons conjugués & sous-secteurs Lean 4"}</th>
          <th>Z = 2 (${en ? "Canonical" : "Canonique"})</th>
          <th>Z = 3 (${en ? "High A / Low A" : "A haut / A bas"})</th>
          <th>Z = 4 (${en ? "High A / Low A" : "A haut / A bas"})</th>
          <th>Z = 5 (${en ? "High A / Low A" : "A haut / A bas"})</th>
        </tr></thead><tbody>`;

        let lastBlock = null;
        dataset.pairs.forEach((p) => {
          if (p.block !== lastBlock) {
            lastBlock = p.block;
            html += `<tr class="t1b-block-row"><td colspan="6">${p.block} — ${en ? p.block_label_en : p.block_label_fr} (${en ? p.symmetry_label_en : p.symmetry_label_fr})</td></tr>`;
          }
          const getAt = (z, side, tier) =>
            dataset.entries.find((e) => e.pair_code === p.pair_code && e.z === z && e.pole_side === side && (!tier || e.radial_tier === tier));

          const z2a = getAt(2, "first");
          const z2b = getAt(2, "second");
          const zCell = (z) => {
            const aHi = getAt(z, "first", "perimeter_A_high");
            const aLo = getAt(z, "first", "interior_A_low");
            const bHi = getAt(z, "second", "perimeter_A_high");
            const bLo = getAt(z, "second", "interior_A_low");
            return `<div>${pillHtml(aHi)} / ${pillHtml(aLo)}</div><div style="margin-top:3px;">↔ ${pillHtml(bHi)} / ${pillHtml(bLo)}</div>`;
          };

          html += `<tr>
            <td class="t1b-mono"><strong>${p.pair_code}</strong></td>
            <td><div><strong>${en ? p.pole_a_ray_en : p.pole_a_ray_fr}</strong> ↔ <strong>${en ? p.pole_b_ray_en : p.pole_b_ray_fr}</strong></div>
                <div class="t1b-mono t1b-muted" style="font-size:10.5px;">${p.pole_a_subsector} ↔ ${p.pole_b_subsector}</div></td>
            <td>${z2a && z2b ? `${pillHtml(z2a)} ↔ ${pillHtml(z2b)}` : `<span class="t1b-muted">— (${en ? "lateral from Z≥3" : "latéraux dès Z≥3"})</span>`}</td>
            <td>${zCell(3)}</td>
            <td>${zCell(4)}</td>
            <td>${zCell(5)}</td>
          </tr>`;
        });

        // 17th Center row (Z=0..5)
        html += `<tr class="t1b-block-row"><td colspan="6">17ᵉ — ${en ? "Fixed central operators (0, 0, Z)" : "Centre fixe (0, 0, Z) · Opérateurs d'orientation"}</td></tr><tr>
          <td class="t1b-mono"><strong>17ᵉ</strong></td>
          <td><span class="t1b-mono">centralOperator</span> · A → 0</td>
          <td>${pillHtml(byId.get("Z0_CENTER"))} ${pillHtml(byId.get("Z1_CENTER"))} ${pillHtml(byId.get("Z2_CENTER"))}</td>
          <td>${pillHtml(byId.get("Z3_CENTER"))}</td>
          <td>${pillHtml(byId.get("Z4_CENTER"))}</td>
          <td>${pillHtml(byId.get("Z5_CENTER"))}</td>
        </tr></tbody></table></div>`;
        els.matrixContainer.innerHTML = html;
        els.matrixContainer.querySelectorAll("[data-t1b-pick]").forEach((btn) => {
          btn.addEventListener("click", () => selectEntry(btn.dataset.t1bPick));
        });
      } else {
        // Cards list view
        els.listContainer.innerHTML = `<div class="t1b-cards-grid">${filtered
          .map((e) => {
            const selCls = e.id === state.selectedId ? "is-selected" : "";
            return `<button type="button" class="t1b-entry-card ${selCls}" data-t1b-pick="${e.id}">
              <div class="t1b-between">
                <strong style="font-size:13px;">${labelOf(e)}</strong>
                <span class="t1b-mono t1b-muted" style="font-size:10.5px;">Z=${e.z} · ${e.pair_code}</span>
              </div>
              <div class="t1b-mono" style="font-size:11px;color:var(--t1b-accent);margin-top:3px;">(${fmtNum(e.x)}, ${fmtNum(e.y)}, ${e.z}) · A=${e.a.toFixed(2)}</div>
              <div class="t1b-muted" style="font-size:11px;margin-top:3px;">${e.subsector_lean}</div>
            </button>`;
          })
          .join("")}</div>`;
        els.listContainer.querySelectorAll("[data-t1b-pick]").forEach((btn) => {
          btn.addEventListener("click", () => selectEntry(btn.dataset.t1bPick));
        });
      }
    }

    function renderScenarioPills() {
      if (!els.scenarioPills) return;
      els.scenarioPills.innerHTML = state.activePathIds
        .map((id, idx) => {
          const e = byId.get(id);
          if (!e) return "";
          const active = idx === state.pathCursor ? "is-selected" : "";
          return `<button type="button" class="t1b-term-pill ${active}" data-t1b-step="${idx}">
            <span class="t1b-mono">${idx + 1}.</span> ${labelOf(e)} <span class="t1b-mono t1b-muted">(Z${e.z})</span>
          </button>`;
        })
        .join("");
      els.scenarioPills.querySelectorAll("[data-t1b-step]").forEach((btn) => {
        btn.addEventListener("click", () => {
          stopPathAnimation();
          state.pathCursor = Number(btn.dataset.t1bStep);
          const eid = state.activePathIds[state.pathCursor];
          if (eid) selectEntry(eid);
          renderScenarioPills();
        });
      });
    }

    function analyzeFreeScenario(text) {
      const norm = stripAccents(text);
      const en = getLang() === "en";
      if (!norm.trim()) return;
      const matched = [];
      const seen = new Set();

      // Direct name matching across the 110 landmarks
      dataset.entries.forEach((e) => {
        if (norm.includes(stripAccents(e.label_fr)) || norm.includes(stripAccents(e.label_en))) {
          if (!seen.has(e.id)) {
            seen.add(e.id);
            matched.push(e);
          }
        }
      });

      // Keyword heuristics mapped strictly onto Tableau 1b landmarks
      const rules = [
        [/coler|nerf|agac|furie|anger|rage/, "Z3_D2_first_hi"],
        [/injust|hostil|frustr|revolt|rejet/, "Z4_L3_first_hi"],
        [/honte|coupabl|echec|humil|shame/, "Z4_L1_second_hi"],
        [/desespoir|vide|fatigue|epuis|despair/, "Z5_L1_second_hi"],
        [/peur|craint|effroi|alarme|paniqu|fear/, "Z2_A1_second"],
        [/anxiet|angoiss|inquiet|stress|anxious/, "Z4_L2_second_hi"],
        [/trist|chagrin|deuil|perte|sad|grief/, "Z2_A2_second"],
        [/accept|patien|lacher|stoic|calm|seren/, "Z4_L2_first_lo"],
        [/espoir|confian|fierte|joie|hope|pride|joy/, "Z5_L1_first_lo"],
      ];
      rules.forEach(([rx, eid]) => {
        if (rx.test(norm) && !seen.has(eid) && byId.has(eid)) {
          seen.add(eid);
          matched.push(byId.get(eid));
        }
      });

      matched.sort((a, b) => a.z - b.z);
      const stepIds = ["Z0_CENTER", "Z1_CENTER", ...matched.map((e) => e.id)];
      if (stepIds.length === 2) stepIds.push("Z2_CENTER");
      stepIds.push("Z0_CENTER");

      setActivePath(stepIds, {
        title: en ? "Heuristic Scenario Analysis (Non-diagnostic)" : "Analyse heuristique de scénario (non diagnostique)",
        badge: en ? `${stepIds.length} steps on Z=0..5` : `${stepIds.length} étapes sur Z=0..5`,
        text: en
          ? "Illustrative projection onto Tableau 1b landmarks: Surprise (Z=1) → matched appraisal/subsector states → Option 2a return toward Wake Point."
          : "Projection illustrative sur les repères du Tableau 1b : Surprise (Z=1) → états correspondants → retour Option 2a vers Point de Veille.",
      });
    }

    function showTooltip(ev, e) {
      const en = getLang() === "en";
      els.tooltip.innerHTML = `
        <div style="font-weight:700;font-size:13px;">${labelOf(e)} <span class="t1b-mono" style="opacity:0.7;">(${e.pair_code})</span></div>
        <div class="t1b-mono" style="font-size:11px;color:#38bdf8;">(${fmtNum(e.x)}, ${fmtNum(e.y)}, Z=${e.z}) · A = ${e.a.toFixed(2)}</div>
        <div style="font-size:11px;margin-top:3px;opacity:0.88;">${e.subsector_lean}</div>
        ${e.rolls_contingency ? `<div style="font-size:10.5px;color:#fbbf24;margin-top:2px;">Rolls 2×2 : ${e.rolls_contingency}</div>` : ""}
        <div style="font-size:10.5px;opacity:0.7;margin-top:3px;">${en ? "Click to inspect & trace conjugate antagonist" : "Cliquer pour inspecter & tracer l'antagoniste"}</div>
      `;
      els.tooltip.style.opacity = "1";
      moveTooltip(ev);
    }
    function moveTooltip(ev) {
      els.tooltip.style.left = `${Math.min(window.innerWidth - 310, ev.clientX + 14)}px`;
      els.tooltip.style.top = `${Math.min(window.innerHeight - 130, ev.clientY + 14)}px`;
    }
    function hideTooltip() {
      els.tooltip.style.opacity = "0";
    }

    function renderAll() {
      render2D();
      render3D();
      renderInspector();
      renderBrowser();
    }

    // -----------------------------------------------------------------------
    // WIRE EVENTS
    // -----------------------------------------------------------------------
    // Theme toggle
    rootEl.querySelector("#t1bThemeBtn").addEventListener("click", (ev) => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      rootEl.classList.toggle("t1b-theme-light", state.theme === "light");
      if (document.body.classList.contains("t1b-standalone-body")) {
        document.body.classList.toggle("t1b-body-light", state.theme === "light");
      }
      ev.currentTarget.textContent =
        state.theme === "dark"
          ? (getLang() === "en" ? "☀ Light (Fig. 4)" : "☀ Clair (Fig. 4)")
          : (getLang() === "en" ? "🌙 Dark" : "🌙 Sombre");
      renderAll();
    });

    // Layout mode
    rootEl.querySelectorAll("[data-t1b-layout]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.layoutMode = btn.dataset.t1bLayout;
        syncLayout();
      });
    });

    // Stratum Z selector
    rootEl.querySelectorAll("[data-t1b-z]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeZ = btn.dataset.t1bZ === "all" ? "all" : Number(btn.dataset.t1bZ);
        syncStratumButtons();
        renderAll();
      });
    });

    // Option toggles
    const bindCheck = (sel, key) => {
      const el = rootEl.querySelector(sel);
      if (el) {
        el.checked = Boolean(state[key]);
        el.addEventListener("change", () => {
          state[key] = el.checked;
          renderAll();
        });
      }
    };
    bindCheck("#t1bToggleL2", "showL2Rival");
    bindCheck("#t1bToggleP2", "showP2Arrows");
    bindCheck("#t1bToggleRolls", "showRollsTags");
    bindCheck("#t1bToggleAllChords", "showAllChords");
    bindCheck("#t1bToggle3DLbl", "showLabels3D");
    bindCheck("#t1bToggle3DIsolate", "isolateLayer3D");

    // 3D Color mode
    rootEl.querySelectorAll("[data-t1b-3dcol]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.colorMode3D = btn.dataset.t1b3dcol;
        rootEl.querySelectorAll("[data-t1b-3dcol]").forEach((b) => b.classList.toggle("is-active", b === btn));
        render3D();
      });
    });

    // 3D Camera presets
    rootEl.querySelectorAll("[data-t1b-cam]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.t1bCam;
        if (mode === "3q") {
          state.cam3d.yaw = -0.68;
          state.cam3d.pitch = 0.44;
          state.cam3d.zoom = 1.0;
        } else if (mode === "top") {
          state.cam3d.yaw = 0;
          state.cam3d.pitch = 1.48;
          state.cam3d.zoom = 1.0;
        } else if (mode === "side") {
          state.cam3d.yaw = 0;
          state.cam3d.pitch = 0.06;
          state.cam3d.zoom = 1.0;
        } else if (mode === "auto") {
          state.cam3d.autoRotate = !state.cam3d.autoRotate;
          btn.classList.toggle("is-active", state.cam3d.autoRotate);
        }
        render3D();
      });
    });

    // Presets
    rootEl.querySelectorAll("[data-t1b-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pr = dataset.presets.find((p) => p.id === btn.dataset.t1bPreset);
        if (!pr) return;
        const target = byLabelLower.get(stripAccents(pr.focus_label));
        if (target) {
          state.activeZ = pr.z;
          syncStratumButtons();
          if (els.presetNote) {
            els.presetNote.textContent = getLang() === "en" ? pr.note_en : pr.note_fr;
          }
          selectEntry(target.id);
        }
      });
    });

    rootEl.querySelector("#t1bRestBtn").addEventListener("click", () => {
      state.activePathIds = [];
      state.pathCursor = -1;
      stopPathAnimation();
      if (els.presetNote) els.presetNote.textContent = "";
      selectEntry("Z4_L1_first_hi", { syncZ: false });
    });

    // 2D Pan & Zoom
    let pan2d = null;
    els.svg2D.addEventListener("mousedown", (ev) => {
      pan2d = { x: ev.clientX, y: ev.clientY, tx: state.cam2d.tx, ty: state.cam2d.ty };
    });
    window.addEventListener("mousemove", (ev) => {
      if (pan2d) {
        state.cam2d.tx = pan2d.tx + (ev.clientX - pan2d.x);
        state.cam2d.ty = pan2d.ty + (ev.clientY - pan2d.y);
        render2D();
      }
    });
    window.addEventListener("mouseup", () => {
      pan2d = null;
    });
    els.stage2D.addEventListener(
      "wheel",
      (ev) => {
        if (!ev.ctrlKey) return;
        ev.preventDefault();
        const factor = ev.deltaY < 0 ? 1.12 : 0.89;
        state.cam2d.scale = Math.max(0.55, Math.min(3.2, state.cam2d.scale * factor));
        render2D();
      },
      { passive: false }
    );
    rootEl.querySelector("#t1b2dIn").addEventListener("click", () => {
      state.cam2d.scale = Math.min(3.2, state.cam2d.scale * 1.18);
      render2D();
    });
    rootEl.querySelector("#t1b2dOut").addEventListener("click", () => {
      state.cam2d.scale = Math.max(0.55, state.cam2d.scale / 1.18);
      render2D();
    });
    rootEl.querySelector("#t1b2dReset").addEventListener("click", () => {
      state.cam2d = { tx: 0, ty: 0, scale: 1 };
      render2D();
    });

    // 3D Orbit, Zoom & Click Hit-test
    let orbit3d = null;
    let moved3d = false;
    els.canvas3D.addEventListener("mousedown", (ev) => {
      orbit3d = { x: ev.clientX, y: ev.clientY, yaw: state.cam3d.yaw, pitch: state.cam3d.pitch };
      moved3d = false;
    });
    window.addEventListener("mousemove", (ev) => {
      if (orbit3d) {
        const dx = ev.clientX - orbit3d.x;
        const dy = ev.clientY - orbit3d.y;
        if (Math.hypot(dx, dy) > 4) moved3d = true;
        state.cam3d.yaw = orbit3d.yaw + dx * 0.008;
        state.cam3d.pitch = Math.max(-1.45, Math.min(1.52, orbit3d.pitch + dy * 0.008));
        render3D();
      }
    });
    window.addEventListener("mouseup", () => {
      orbit3d = null;
    });

    els.canvas3D.addEventListener("mousemove", (ev) => {
      if (orbit3d) return;
      const rect = els.canvas3D.getBoundingClientRect();
      const mx = ev.clientX - rect.left;
      const my = ev.clientY - rect.top;
      let hit = null;
      for (let i = state.hitNodes3D.length - 1; i >= 0; i -= 1) {
        const n = state.hitNodes3D[i];
        if (Math.hypot(mx - n.sx, my - n.sy) <= n.r) {
          hit = n.e;
          break;
        }
      }
      if (hit) {
        els.canvas3D.style.cursor = "pointer";
        showTooltip(ev, hit);
      } else {
        els.canvas3D.style.cursor = "grab";
        hideTooltip();
      }
    });
    els.canvas3D.addEventListener("mouseleave", hideTooltip);
    els.canvas3D.addEventListener("click", (ev) => {
      if (moved3d) return;
      const rect = els.canvas3D.getBoundingClientRect();
      const mx = ev.clientX - rect.left;
      const my = ev.clientY - rect.top;
      for (let i = state.hitNodes3D.length - 1; i >= 0; i -= 1) {
        const n = state.hitNodes3D[i];
        if (Math.hypot(mx - n.sx, my - n.sy) <= n.r) {
          selectEntry(n.e.id);
          break;
        }
      }
    });
    els.stage3D.addEventListener(
      "wheel",
      (ev) => {
        if (!ev.ctrlKey) return;
        ev.preventDefault();
        const factor = ev.deltaY < 0 ? 1.12 : 0.89;
        state.cam3d.zoom = Math.max(0.55, Math.min(2.8, state.cam3d.zoom * factor));
        render3D();
      },
      { passive: false }
    );
    rootEl.querySelector("#t1b3dIn").addEventListener("click", () => {
      state.cam3d.zoom = Math.min(2.8, state.cam3d.zoom * 1.18);
      render3D();
    });
    rootEl.querySelector("#t1b3dOut").addEventListener("click", () => {
      state.cam3d.zoom = Math.max(0.55, state.cam3d.zoom / 1.18);
      render3D();
    });
    rootEl.querySelector("#t1b3dReset").addEventListener("click", () => {
      state.cam3d.yaw = -0.68;
      state.cam3d.pitch = 0.44;
      state.cam3d.zoom = 1.0;
      render3D();
    });

    // Fullscreen buttons
    const toggleFull = (panel, btn) => {
      const full = panel.classList.toggle("is-fullscreen");
      btn.textContent = full ? (getLang() === "en" ? "✕ Close" : "✕ Fermer") : (getLang() === "en" ? "⛶ Expand" : "⛶ Agrandir");
      setTimeout(() => {
        resize3DCanvas();
        render3D();
      }, 30);
    };
    rootEl.querySelector("#t1b2dFull").addEventListener("click", (ev) => toggleFull(els.panel2D, ev.currentTarget));
    rootEl.querySelector("#t1b3dFull").addEventListener("click", (ev) => toggleFull(els.panel3D, ev.currentTarget));

    // Exports (SVG / PNG / JSON)
    rootEl.querySelector("#t1bExportSvg").addEventListener("click", () => {
      const serializer = new XMLSerializer();
      const src = serializer.serializeToString(els.svg2D);
      downloadBlob(new Blob([src], { type: "image/svg+xml;charset=utf-8" }), `cartograffect_tableau1b_z${state.activeZ}.svg`);
    });
    rootEl.querySelector("#t1bExportPng").addEventListener("click", () => {
      els.canvas3D.toBlob((blob) => {
        if (blob) downloadBlob(blob, `cartograffect_tableau1b_3d_z${state.activeZ}.png`);
      }, "image/png");
    });
    rootEl.querySelector("#t1bExportJson").addEventListener("click", () => {
      downloadBlob(new Blob([JSON.stringify(dataset, null, 2)], { type: "application/json;charset=utf-8" }), "cartograffect_tableau1b_v3.json");
    });

    // Browser filters
    rootEl.querySelector("#t1bSearchInput").addEventListener("input", (ev) => {
      state.search = ev.target.value;
      renderBrowser();
    });
    rootEl.querySelector("#t1bFilterZ").addEventListener("change", (ev) => {
      state.filterZ = ev.target.value;
      renderBrowser();
    });
    rootEl.querySelector("#t1bFilterPair").addEventListener("change", (ev) => {
      state.filterPair = ev.target.value;
      renderBrowser();
    });
    rootEl.querySelector("#t1bFilterQuad").addEventListener("change", (ev) => {
      state.filterQuad = ev.target.value;
      renderBrowser();
    });
    rootEl.querySelector("#t1bFilterTier").addEventListener("change", (ev) => {
      state.filterTier = ev.target.value;
      renderBrowser();
    });
    rootEl.querySelector("#t1bResetFilters").addEventListener("click", () => {
      state.search = "";
      state.filterZ = "all";
      state.filterPair = "all";
      state.filterQuad = "all";
      state.filterTier = "all";
      rootEl.querySelector("#t1bSearchInput").value = "";
      rootEl.querySelector("#t1bFilterZ").value = "all";
      rootEl.querySelector("#t1bFilterPair").value = "all";
      rootEl.querySelector("#t1bFilterQuad").value = "all";
      rootEl.querySelector("#t1bFilterTier").value = "all";
      renderBrowser();
    });
    rootEl.querySelectorAll("[data-t1b-bmode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.browserMode = btn.dataset.t1bBmode;
        rootEl.querySelectorAll("[data-t1b-bmode]").forEach((b) => b.classList.toggle("is-active", b === btn));
        renderBrowser();
      });
    });

    // Scenario lab
    rootEl.querySelectorAll("[data-t1b-scen]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sc = dataset.scenarios.find((s) => s.id === btn.dataset.t1bScen);
        if (!sc) return;
        state.activeScenarioId = sc.id;
        const en = getLang() === "en";
        setActivePath(sc.step_ids, {
          title: en ? sc.title_en : sc.title_fr,
          badge: en ? sc.badge_en : sc.badge_fr,
          text: en ? sc.text_en : sc.text_fr,
        });
      });
    });
    rootEl.querySelector("#t1bAnalyzeBtn").addEventListener("click", () => {
      analyzeFreeScenario(els.scenarioInput.value);
    });
    rootEl.querySelector("#t1bPathPlayBtn").addEventListener("click", (ev) => {
      if (state.pathTimer) {
        stopPathAnimation();
      } else {
        if (!state.activePathIds.length) {
          const defSc = dataset.scenarios[0];
          setActivePath(defSc.step_ids, { title: defSc.title_fr, badge: defSc.badge_fr, text: defSc.text_fr });
        }
        ev.currentTarget.textContent = getLang() === "en" ? "⏸ Pause" : "⏸ Pause";
        state.pathTimer = setInterval(stepPathForward, 1150);
      }
    });
    rootEl.querySelector("#t1bPathNextBtn").addEventListener("click", () => {
      stopPathAnimation();
      stepPathForward();
    });
    rootEl.querySelector("#t1bPathClearBtn").addEventListener("click", () => setActivePath([], {}));

    // Auto-rotation animation tick
    setInterval(() => {
      if (state.cam3d.autoRotate && state.layoutMode !== "2d") {
        state.cam3d.yaw += 0.014;
        render3D();
      }
    }, 32);

    window.addEventListener("resize", () => {
      resize3DCanvas();
      render3D();
    });

    window.addEventListener("cartograffect:lang-change", () => {
      renderAll();
      renderScenarioPills();
    });

    // Expose public bridge for external strata cards / URL links
    window.CartograffectTableau1b = {
      selectByLabel(name, zOpt) {
        const found = byLabelLower.get(stripAccents(name));
        if (found) {
          if (zOpt !== undefined && zOpt !== null) state.activeZ = Number(zOpt);
          syncStratumButtons();
          selectEntry(found.id);
        }
      },
      filterStratum(z) {
        state.activeZ = z === "all" ? "all" : Number(z);
        syncStratumButtons();
        const op = byId.get(`Z${state.activeZ}_CENTER`);
        if (op) state.selectedId = op.id;
        renderAll();
      },
      dataset,
    };

    // URL parameters & hash initialization (?id=...&z=... or #strate-X)
    const params = new URLSearchParams(window.location.search);
    const paramId = params.get("id") || params.get("highlight");
    const paramZ = params.get("z");
    const hash = window.location.hash;

    if (paramZ && /^[0-5]$/.test(paramZ)) {
      state.activeZ = Number(paramZ);
    } else if (hash && /^#strate-([0-5])$/.test(hash)) {
      state.activeZ = Number(hash.replace("#strate-", ""));
    }
    syncStratumButtons();

    let initEntry = paramId ? byLabelLower.get(stripAccents(paramId)) : null;
    if (!initEntry) {
      if (state.activeZ === 4) {
        initEntry = byId.get("Z4_L1_first_hi");
      } else if (state.activeZ !== "all") {
        initEntry =
          dataset.entries.find((e) => e.z === state.activeZ && e.radial_tier === "perimeter_A_high") ||
          byId.get(`Z${state.activeZ}_CENTER`);
      }
      if (!initEntry) initEntry = byId.get("Z4_L1_first_hi") || dataset.entries[0];
    }
    state.selectedId = initEntry.id;

    // Load default scenario pills without overriding initial selection
    const defSc = dataset.scenarios[0];
    if (defSc) {
      state.activePathIds = [];
      els.scenarioTitle.textContent = defSc.title_fr;
      els.scenarioBadge.textContent = defSc.badge_fr;
      els.scenarioText.textContent = defSc.text_fr;
    }

    syncLayout();
    renderAll();
  }

  function buildSkeletonHTML(dataset) {
    const presetBtns = dataset.presets
      .map((p) => `<button type="button" class="t1b-btn t1b-btn--sm" data-t1b-preset="${p.id}">${p.title_fr}</button>`)
      .join("");
    const pairOpts = dataset.pairs
      .map((p) => `<option value="${p.pair_code}">${p.pair_code} (${p.block})</option>`)
      .join("");
    const scenBtns = dataset.scenarios
      .map((s) => `<button type="button" class="t1b-btn t1b-btn--sm" data-t1b-scen="${s.id}">${s.title_fr.split("—")[0].trim()}</button>`)
      .join("");

    return `
      <div class="t1b-shell">
        <div id="t1bTooltip" class="t1b-tooltip"></div>

        <!-- Top Control Bar -->
        <section class="t1b-panel" style="display:flex;flex-direction:column;gap:10px;">
          <div class="t1b-between">
            <div>
              <div class="t1b-row">
                <span class="t1b-badge t1b-badge--canon">v3.0.0 &bull; Option 1A / 2a / 3b</span>
                <span class="t1b-badge t1b-badge--study1">17 sous-secteurs Lean 4 &bull; 110 repères (Z = 0..5)</span>
                <span class="t1b-badge">CC-BY-4.0 / AGPL-3.0</span>
              </div>
              <h2 class="t1b-title" style="margin-top:6px;">Cartograffect — Tableau 1b Interactif 2D &amp; 3D</h2>
              <p class="t1b-subtitle">Surface pleine L<sub>1</sub> <code>|X| + |Y| &le; R(Z)</code> &bull; Périmètre (<em>A</em> élevé) vs Surface intérieure (<em>A</em> modéré/bas) &bull; Antagonisme conjugué <code>A(X, Y, Z)</code></p>
            </div>
            <div class="t1b-row">
              <div class="t1b-seg" role="group" aria-label="Mode d'affichage">
                <button type="button" class="t1b-btn t1b-btn--sm is-active" data-t1b-layout="split">2D + 3D</button>
                <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-layout="2d">2D seul</button>
                <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-layout="3d">3D seul</button>
              </div>
              <button type="button" id="t1bThemeBtn" class="t1b-btn t1b-btn--sm">☀ Clair (Fig. 4)</button>
              <button type="button" id="t1bExportSvg" class="t1b-btn t1b-btn--sm">↓ SVG 2D</button>
              <button type="button" id="t1bExportPng" class="t1b-btn t1b-btn--sm">↓ PNG 3D</button>
              <button type="button" id="t1bExportJson" class="t1b-btn t1b-btn--sm">↓ JSON</button>
            </div>
          </div>

          <div class="t1b-row" style="padding-top:8px;border-top:1px solid var(--t1b-border);">
            <span class="t1b-mono t1b-muted" style="font-size:11px;">STRATES :</span>
            <div class="t1b-seg" role="group" aria-label="Sélecteur de strate Z">
              <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-z="0">Z=0 Veille</button>
              <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-z="1">Z=1 Surprise</button>
              <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-z="2">Z=2 Prototypes</button>
              <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-z="3">Z=3 Émotions</button>
              <button type="button" class="t1b-btn t1b-btn--sm is-active" data-t1b-z="4">Z=4 Sentiments (Fig. 4)</button>
              <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-z="5">Z=5 Humeurs</button>
              <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-z="all">Superposer Z2..Z5</button>
            </div>
            <label class="t1b-toggle"><input id="t1bToggleL2" type="checkbox"> Contour rival L<sub>2</sub> (P1)</label>
            <label class="t1b-toggle"><input id="t1bToggleP2" type="checkbox"> Instabilité P2 (Z=2)</label>
            <label class="t1b-toggle"><input id="t1bToggleRolls" type="checkbox"> Tags Rolls 2×2</label>
            <label class="t1b-toggle"><input id="t1bToggleAllChords" type="checkbox"> 8 cordes conjuguées</label>
          </div>

          <div class="t1b-row" style="padding-top:8px;border-top:1px solid var(--t1b-border);">
            <span class="t1b-mono t1b-muted" style="font-size:11px;">REPÈRES :</span>
            ${presetBtns}
            <button type="button" id="t1bRestBtn" class="t1b-btn t1b-btn--sm" style="margin-left:auto;">Réinitialiser</button>
          </div>
          <div id="t1bPresetNote" class="t1b-muted" style="font-size:11.5px;"></div>
        </section>

        <!-- Synchronized 2D + 3D + Inspector -->
        <section class="t1b-main-grid">
          <div id="t1bVizGrid" class="t1b-viz-grid">
            <!-- 2D Panel -->
            <article id="t1bPanel2D" class="t1b-panel" style="display:flex;flex-direction:column;gap:10px;">
              <div class="t1b-between">
                <div>
                  <h3 class="t1b-title">Coupe 2D — Surface pleine L<sub>1</sub></h3>
                  <p class="t1b-subtitle">Disque plein = Périmètre (A haut) &bull; Cercle creux = Intérieur (A bas) &bull; Carré = Centre</p>
                </div>
                <div class="t1b-row">
                  <button type="button" id="t1b2dIn" class="t1b-btn t1b-btn--sm">+</button>
                  <button type="button" id="t1b2dOut" class="t1b-btn t1b-btn--sm">&minus;</button>
                  <button type="button" id="t1b2dReset" class="t1b-btn t1b-btn--sm">Réinit.</button>
                  <button type="button" id="t1b2dFull" class="t1b-btn t1b-btn--sm">⛶ Agrandir</button>
                </div>
              </div>
              <div id="t1bStage2D" class="t1b-stage-box">
                <svg id="t1bSvg2D" role="img" aria-label="Carte 2D interactive Tableau 1b Cartograffect"></svg>
                <div class="t1b-canvas-hint">Glisser : déplacer &bull; Ctrl+Molette : zoom &bull; Clic : sélectionner</div>
              </div>
            </article>

            <!-- 3D Panel -->
            <article id="t1bPanel3D" class="t1b-panel" style="display:flex;flex-direction:column;gap:10px;">
              <div class="t1b-between">
                <div>
                  <h3 class="t1b-title">Empilement 3D — Couches Z = 0..5</h3>
                  <p class="t1b-subtitle">Fondation canonique Z=0..2 + Taxonomie Étude 1 Z=3..5</p>
                </div>
                <div class="t1b-row">
                  <button type="button" id="t1b3dIn" class="t1b-btn t1b-btn--sm">+</button>
                  <button type="button" id="t1b3dOut" class="t1b-btn t1b-btn--sm">&minus;</button>
                  <button type="button" id="t1b3dReset" class="t1b-btn t1b-btn--sm">Réinit.</button>
                  <button type="button" id="t1b3dFull" class="t1b-btn t1b-btn--sm">⛶ Agrandir</button>
                </div>
              </div>
              <div class="t1b-row" style="font-size:11px;">
                <div class="t1b-seg" role="group" aria-label="Couleur 3D">
                  <button type="button" class="t1b-btn t1b-btn--sm is-active" data-t1b-3dcol="quadrant">Quadrants</button>
                  <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-3dcol="activation">Activation A</button>
                  <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-3dcol="pair">8 Paires</button>
                </div>
                <div class="t1b-seg" role="group" aria-label="Caméra 3D">
                  <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-cam="3q">3/4</button>
                  <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-cam="top">Dessus</button>
                  <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-cam="side">Profil Z</button>
                  <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-cam="auto">Auto</button>
                </div>
                <label class="t1b-toggle"><input id="t1bToggle3DIsolate" type="checkbox"> Isoler Z</label>
                <label class="t1b-toggle"><input id="t1bToggle3DLbl" type="checkbox"> Étiquettes</label>
              </div>
              <div id="t1bStage3D" class="t1b-stage-box">
                <canvas id="t1bCanvas3D" aria-label="Pyramide 3D interactive Tableau 1b Cartograffect"></canvas>
                <div class="t1b-canvas-hint">Glisser : orbiter &bull; Ctrl+Molette : zoom &bull; Clic : sélectionner</div>
              </div>
            </article>
          </div>

          <!-- Inspector Column -->
          <aside class="t1b-panel" style="display:flex;flex-direction:column;gap:10px;">
            <div class="t1b-between" style="border-bottom:1px solid var(--t1b-border);padding-bottom:8px;">
              <h3 class="t1b-title">Fiche Computationnelle &amp; Contraste</h3>
            </div>
            <div id="t1bInspectorBody"></div>
          </aside>
        </section>

        <!-- Scenario & Trajectory Lab -->
        <section id="t1bScenarioLab" class="t1b-panel" style="display:flex;flex-direction:column;gap:12px;">
          <div class="t1b-between" style="border-bottom:1px solid var(--t1b-border);padding-bottom:10px;">
            <div>
              <h3 class="t1b-title">Simulateur de Trajectoires &amp; Vignettes Cliniques (Option 2a / 3b)</h3>
              <p class="t1b-subtitle">Escalade verticale et dissipation allostatique pas-à-pas animées simultanément en 2D et 3D</p>
            </div>
            <div class="t1b-row">${scenBtns}</div>
          </div>

          <div class="t1b-scenario-grid">
            <div style="display:flex;flex-direction:column;gap:8px;">
              <textarea id="t1bScenarioInput" rows="3" class="t1b-textarea" placeholder="Décrivez une situation (ex. évaluation injuste, honte, colère puis apaisement ou espoir...)"></textarea>
              <button type="button" id="t1bAnalyzeBtn" class="t1b-btn t1b-btn--primary" style="justify-content:center;">Projeter la trajectoire sur 2D / 3D</button>
            </div>
            <div class="t1b-subcard" style="display:flex;flex-direction:column;gap:8px;">
              <div class="t1b-between">
                <strong id="t1bScenarioTitle" style="font-size:13.5px;"></strong>
                <span id="t1bScenarioBadge" class="t1b-badge t1b-badge--canon"></span>
              </div>
              <p id="t1bScenarioText" class="t1b-muted" style="margin:0;font-size:12px;line-height:1.5;"></p>
              <div id="t1bScenarioPills" class="t1b-row"></div>
              <div class="t1b-row" style="margin-top:auto;">
                <button type="button" id="t1bPathPlayBtn" class="t1b-btn t1b-btn--sm">▶ Lire</button>
                <button type="button" id="t1bPathNextBtn" class="t1b-btn t1b-btn--sm">Étape →</button>
                <button type="button" id="t1bPathClearBtn" class="t1b-btn t1b-btn--sm">Effacer</button>
              </div>
            </div>
          </div>
        </section>

        <!-- Interactive Tableau 1b Matrix & Browser -->
        <section class="t1b-panel" style="display:flex;flex-direction:column;gap:12px;">
          <div class="t1b-between">
            <div>
              <h3 class="t1b-title">Matrice Complète du Tableau 1b (17 sous-secteurs · 110 repères)</h3>
              <p id="t1bBrowserCount" class="t1b-subtitle"></p>
            </div>
            <div class="t1b-row">
              <div class="t1b-seg" role="group">
                <button type="button" class="t1b-btn t1b-btn--sm is-active" data-t1b-bmode="matrix">Grille Tableau 1b</button>
                <button type="button" class="t1b-btn t1b-btn--sm" data-t1b-bmode="list">Cartes filtrées</button>
              </div>
              <button type="button" id="t1bResetFilters" class="t1b-btn t1b-btn--sm">Réinit. filtres</button>
            </div>
          </div>

          <div class="t1b-filter-grid">
            <input id="t1bSearchInput" type="search" class="t1b-input" placeholder="Rechercher FR / EN / sous-secteur (sans accents)...">
            <select id="t1bFilterZ" class="t1b-select">
              <option value="all">Toutes strates (Z=0..5)</option>
              <option value="0">Z = 0 (Point de Veille)</option>
              <option value="1">Z = 1 (Surprise)</option>
              <option value="2">Z = 2 (Prototypes)</option>
              <option value="3">Z = 3 (Émotions)</option>
              <option value="4">Z = 4 (Sentiments)</option>
              <option value="5">Z = 5 (Humeurs)</option>
            </select>
            <select id="t1bFilterPair" class="t1b-select">
              <option value="all">Toutes paires (A1..L4 + 17ᵉ)</option>
              ${pairOpts}
              <option value="17ᵉ">17ᵉ (Centre)</option>
            </select>
            <select id="t1bFilterQuad" class="t1b-select">
              <option value="all">Tous quadrants</option>
              <option value="Q1">Q1 (+X, +Y)</option>
              <option value="Q2">Q2 (−X, +Y)</option>
              <option value="Q3">Q3 (−X, −Y)</option>
              <option value="Q4">Q4 (+X, −Y)</option>
              <option value="Axis">Axes (±X / ±Y)</option>
              <option value="Centre">Centre (0, 0)</option>
            </select>
            <select id="t1bFilterTier" class="t1b-select">
              <option value="all">Tous régimes radiaux</option>
              <option value="perimeter_A_high">Périmètre (A élevé)</option>
              <option value="interior_A_low">Surface intérieure (A bas)</option>
              <option value="center">Opérateur central</option>
            </select>
          </div>

          <div id="t1bMatrixContainer"></div>
          <div id="t1bListContainer" class="t1b-hidden"></div>
        </section>
      </div>
    `;
  }

  function boot() {
    const rootEl = document.getElementById("tableau1b-explorer-root");
    if (!rootEl) return;

    if (window.__TABLEAU1B_DATA__) {
      initTableau1bExplorer(rootEl, window.__TABLEAU1B_DATA__);
      return;
    }

    const jsonUrl = rootEl.dataset.jsonUrl || "./data/tableau1b_v3.json";
    fetch(jsonUrl)
      .then((res) => {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then((data) => initTableau1bExplorer(rootEl, data))
      .catch((err) => {
        rootEl.innerHTML = `<div class="t1b-panel" style="color:#f87171;">Erreur de chargement de tableau1b_v3.json : ${err.message}</div>`;
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
"""


def build_standalone_html(dataset: dict[str, Any]) -> str:
    """Construit le visualiseur HTML 100 % autonome (zéro CDN, zéro fetch, LF)."""
    json_blob = json.dumps(dataset, ensure_ascii=False, separators=(",", ":"))
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"fr\">\n"
        "<head>\n"
        "  <meta charset=\"UTF-8\" />\n"
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
        "  <title>CARTOGRAFFECT — Tableau 1b 2D / 3D (v3.0.0 · Option 1A · 110 repères)</title>\n"
        "  <style>\n"
        f"{EXPLORER_CSS}\n"
        "  </style>\n"
        "</head>\n"
        "<body class=\"t1b-standalone-body\">\n"
        "  <div id=\"tableau1b-explorer-root\" class=\"t1b-root\"></div>\n"
        f"  <script>window.__TABLEAU1B_DATA__ = {json_blob};</script>\n"
        "  <script>\n"
        f"{EXPLORER_JS}\n"
        "  </script>\n"
        "</body>\n"
        "</html>\n"
    )


def _write_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass

    parser = argparse.ArgumentParser(
        description="Génère ou vérifie les exports Tableau 1b 2D/3D (v3.0.0)."
    )
    parser.add_argument("--article", type=Path, default=DEFAULT_ARTICLE_MD)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--output-html", type=Path, default=DEFAULT_HTML_OUT)
    parser.add_argument("--web-dir", type=Path, default=None, help="Répertoire racine du site web pour émettre data/, css/, js/.")
    parser.add_argument("--check", action="store_true", help="Vérifie le déterminisme sans écrire.")
    args = parser.parse_args(argv)

    dataset = build_tableau1b_dataset(args.article)
    json_text = json.dumps(dataset, indent=2, ensure_ascii=False) + "\n"
    html_text = build_standalone_html(dataset)

    if args.check:
        for path, expected, label in (
            (args.output_json, json_text, "JSON"),
            (args.output_html, html_text, "HTML"),
        ):
            if not path.is_file():
                print(f"ERROR: Fichier {label} manquant : {path}", file=sys.stderr)
                return 1
            actual = path.read_text(encoding="utf-8")
            if actual != expected:
                print(f"DESYNC: {path} diffère de la sortie déterministe attendue.", file=sys.stderr)
                return 1
        print(
            f"TABLEAU 1B CHECK OK : {dataset['total_landmarks']} repères, "
            f"{dataset['subsectors_count']} sous-secteurs, {dataset['conjugate_pairs_count']} paires conjuguées."
        )
        return 0

    _write_lf(args.output_json, json_text)
    _write_lf(args.output_html, html_text)
    print(f"WROTE {args.output_json.as_posix()} ({dataset['total_landmarks']} repères)")
    print(f"WROTE {args.output_html.as_posix()} ({len(html_text)} chars)")

    if args.web_dir is not None:
        _write_lf(args.web_dir / "data" / "tableau1b_v3.json", json_text)
        _write_lf(args.web_dir / "css" / "tableau1b_explorer.css", EXPLORER_CSS.strip() + "\n")
        _write_lf(args.web_dir / "js" / "tableau1b_explorer.js", EXPLORER_JS.strip() + "\n")
        print(f"SYNCED web assets into {args.web_dir.as_posix()}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
