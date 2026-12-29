/**
 * CARTOGRAFFECT : Tableau 1b Normatif v3.0 (5 couches Z=0..5)
 * Voie B active (246 états : 6 centres + 240 périphériques = 86 + 88◆ + 72■) ; Voie A historique dépréciée (198 états : -48 radiales intérieures [¼, ¾])
 * SPDX-License-Identifier: AGPL-3.0-or-later AND CC-BY-4.0
 */
(function (root) {
    'use strict';

    // =========================================================================
    // 1. DONNÉES EXACTES DU TABLEAU 1b (SOURCE DE VÉRITÉ : Z=0..5)
    // =========================================================================
    const CENTRES = [
        { z: 0, x: 0, y: 0, label: 'Point de Veille', kind: 'CENTRE', family: 'C', frac: '0', l1: '0' },
        { z: 1, x: 0, y: 0, label: 'Surprise', kind: 'CENTRE', family: 'C', frac: '0', l1: '0' },
        { z: 2, x: 0, y: 0, label: 'Anticipation', kind: 'CENTRE', family: 'C', frac: '0', l1: '0' },
        { z: 3, x: 0, y: 0, label: 'Émoi', kind: 'CENTRE', family: 'C', frac: '0', l1: '0' },
        { z: 4, x: 0, y: 0, label: 'Réserve', kind: 'CENTRE', family: 'C', frac: '0', l1: '0' },
        { z: 5, x: 0, y: 0, label: 'Recul', kind: 'CENTRE', family: 'C', frac: '0', l1: '0' }
    ];

    // Format: [z, xNum, xDen, yNum, yDen, leftTerm, rightTerm, kind, family, fracLabel]
    const RAW_PAIRS = [
        // --- Z = 2 (Sanctuaire canonique : 4 paires) ---
        [2, 2,1, 0,1, 'Courage', 'Peur', 'CANON86', 'A1', 'canon'],
        [2, 0,1, 2,1, 'Joie', 'Tristesse', 'CANON86', 'A2', 'canon'],
        [2, 1,1, 1,1, 'Désir', 'Dégoût', 'CANON86', 'D1', 'canon'],
        [2, -1,1, 1,1, 'Colère', 'Calme', 'CANON86', 'D2', 'canon'],

        // --- Z = 3 (R = 4 : 8 canon. + 4 rad. [1/2] + 8 tang. [1/2]) ---
        [3, 4,1, 0,1, 'Curiosité', 'Crainte', 'CANON86', 'A1', 'canon'],
        [3, 2,1, 0,1, 'Audace', 'Appréhension', 'DYAD_R', 'A1', '1/2'],
        [3, 0,1, 4,1, 'Enthousiasme', 'Ennui', 'CANON86', 'A2', 'canon'],
        [3, 0,1, 2,1, 'Plaisir', 'Déplaisir', 'DYAD_R', 'A2', '1/2'],
        [3, 2,1, 2,1, 'Attrait', 'Répulsion', 'CANON86', 'D1', 'canon'],
        [3, 1,1, 1,1, 'Ardeur', 'Écœurement', 'DYAD_R', 'D1', '1/2'],
        [3, -2,1, 2,1, 'Exaspération', 'Détente', 'CANON86', 'D2', 'canon'],
        [3, -1,1, 1,1, 'Crispation', 'Relaxation', 'DYAD_R', 'D2', '1/2'],

        [3, 5,2, 3,2, 'Exultation', 'Horreur', 'DYAD_T', 'L1', '1/2'],
        [3, 3,1, 1,1, 'Gaieté', 'Chagrin', 'CANON86', 'L1', 'canon'],
        [3, 7,2, 1,2, 'Liesse', 'Détresse', 'DYAD_T', 'L1', '1/2'],

        [3, 1,2, 7,2, 'Jubilation', 'Terreur', 'DYAD_T', 'L2', '1/2'],
        [3, 1,1, 3,1, 'Euphorie', 'Effroi', 'CANON86', 'L2', 'canon'],
        [3, 3,2, 5,2, 'Allégresse', 'Panique', 'DYAD_T', 'L2', '1/2'],

        [3, -1,2, 7,2, 'Emportement', 'Ravissement', 'DYAD_T', 'L3', '1/2'],
        [3, -1,1, 3,1, 'Fureur', 'Émerveillement', 'CANON86', 'L3', 'canon'],
        [3, -3,2, 5,2, 'Irritation', 'Fascination', 'DYAD_T', 'L3', '1/2'],

        [3, -5,2, 3,2, 'Dépit', 'Réconfort', 'DYAD_T', 'L4', '1/2'],
        [3, -3,1, 1,1, 'Agacement', 'Soulagement', 'CANON86', 'L4', 'canon'],
        [3, -7,2, 1,2, 'Énervement', 'Repos', 'DYAD_T', 'L4', '1/2'],

        // --- Z = 4 (R = 6 : 12 canon. + 4 rad. [1/2] + 20 tang. [3/4, 1/2, 1/4 + frontaliers 3/8, 5/8]) ---
        [4, 6,1, 0,1, 'Assurance', 'Doute', 'CANON86', 'A1', 'canon'],
        [4, 3,1, 0,1, 'Croyance', 'Incertitude', 'DYAD_R', 'A1', '1/2'],
        [4, 0,1, 6,1, 'Exaltation', 'Langueur', 'CANON86', 'A2', 'canon'],
        [4, 0,1, 3,1, 'Félicité', 'Affliction', 'DYAD_R', 'A2', '1/2'],
        [4, 3,1, 3,1, 'Estime', 'Aversion', 'CANON86', 'D1', 'canon'],
        [4, 3,2, 3,2, 'Passion', 'Répugnance', 'DYAD_R', 'D1', '1/2'],
        [4, -3,1, 3,1, 'Frustration', 'Acceptation', 'CANON86', 'D2', 'canon'],
        [4, -3,2, 3,2, 'Vexation', 'Légèreté', 'DYAD_R', 'D2', '1/2'],

        [4, 27,8, 21,8, 'Amour-propre', 'Humiliation', 'DYAD_T', 'L1', '5/8'],
        [4, 15,4, 9,4, 'Gratification', 'Culpabilité', 'DYAD_T', 'L1', '1/4'],
        [4, 4,1, 2,1, 'Fierté', 'Honte', 'CANON86', 'L1', 'canon'],
        [4, 9,2, 3,2, 'Communion', 'Accablement', 'DYAD_T', 'L1', '1/2'],
        [4, 5,1, 1,1, 'Épanouissement', 'Vide', 'CANON86', 'L1', 'canon'],
        [4, 21,4, 3,4, 'Délectation', 'Résignation', 'DYAD_T', 'L1', '3/4'],
        [4, 45,8, 3,8, 'Encouragement', 'Découragement', 'DYAD_T', 'L1', '3/8'],

        [4, 3,8, 45,8, 'Volupté', 'Supplice', 'DYAD_T', 'L2', '3/8'],
        [4, 3,4, 21,4, 'Sérénité', 'Angoisse', 'DYAD_T', 'L2', '3/4'],
        [4, 1,1, 5,1, 'Ferveur', 'Défiance', 'CANON86', 'L2', 'canon'],
        [4, 3,2, 9,2, 'Insouciance', 'Anxiété', 'DYAD_T', 'L2', '1/2'],
        [4, 2,1, 4,1, 'Amour', 'Mépris', 'CANON86', 'L2', 'canon'],
        [4, 9,4, 15,4, 'Plénitude', 'Manque', 'DYAD_T', 'L2', '1/4'],
        [4, 21,8, 27,8, 'Considération', 'Mésestime', 'DYAD_T', 'L2', '5/8'],

        [4, -3,8, 45,8, 'Cupidité', 'Générosité', 'DYAD_T', 'L3', '3/8'],
        [4, -3,4, 21,4, 'Envie', 'Gratitude', 'DYAD_T', 'L3', '3/4'],
        [4, -1,1, 5,1, 'Hostilité', 'Admiration', 'CANON86', 'L3', 'canon'],
        [4, -3,2, 9,2, 'Jalousie', 'Tendresse', 'DYAD_T', 'L3', '1/2'],
        [4, -2,1, 4,1, 'Haine', 'Affection', 'CANON86', 'L3', 'canon'],
        [4, -9,4, 15,4, 'Antipathie', 'Sympathie', 'DYAD_T', 'L3', '1/4'],
        [4, -21,8, 27,8, 'Cruauté', 'Gentillesse', 'DYAD_T', 'L3', '5/8'],

        [4, -27,8, 21,8, 'Antagonisme', 'Fraternité', 'DYAD_T', 'L4', '5/8'],
        [4, -15,4, 9,4, 'Ressentiment', 'Reconnaissance', 'DYAD_T', 'L4', '1/4'],
        [4, -4,1, 2,1, 'Rancœur', 'Attendrissement', 'CANON86', 'L4', 'canon'],
        [4, -9,2, 3,2, 'Rancune', 'Compassion', 'DYAD_T', 'L4', '1/2'],
        [4, -5,1, 1,1, 'Indignation', 'Apaisement', 'CANON86', 'L4', 'canon'],
        [4, -21,4, 3,4, 'Contrariété', 'Agrément', 'DYAD_T', 'L4', '3/4'],
        [4, -45,8, 3,8, 'Dédain', 'Sollicitude', 'DYAD_T', 'L4', '3/8'],

        // --- Z = 5 (R = 8 : 16 canon. + 4 rad. [1/2] + 16 tang. [1/2]) ---
        [5, 8,1, 0,1, 'Confiance', 'Méfiance', 'CANON86', 'A1', 'canon'],
        [5, 4,1, 0,1, 'Foi', 'Suspicion', 'DYAD_R', 'A1', '1/2'],
        [5, 0,1, 8,1, 'Puissance', 'Impuissance', 'CANON86', 'A2', 'canon'],
        [5, 0,1, 4,1, 'Exubérance', 'Mélancolie', 'DYAD_R', 'A2', '1/2'],
        [5, 4,1, 4,1, 'Intérêt', 'Désintérêt', 'CANON86', 'D1', 'canon'],
        [5, 2,1, 2,1, 'Appétence', 'Désabusement', 'DYAD_R', 'D1', '1/2'],
        [5, -4,1, 4,1, 'Insatisfaction', 'Satisfaction', 'CANON86', 'D2', 'canon'],
        [5, -2,1, 2,1, 'Mécontentement', 'Contentement', 'DYAD_R', 'D2', '1/2'],

        [5, 9,2, 7,2, 'Motivation', 'Démotivation', 'DYAD_T', 'L1', '1/2'],
        [5, 5,1, 3,1, 'Ouverture', 'Fermeture', 'CANON86', 'L1', 'canon'],
        [5, 11,2, 5,2, 'Enchantement', 'Désenchantement', 'DYAD_T', 'L1', '1/2'],
        [5, 6,1, 2,1, 'Optimisme', 'Pessimisme', 'CANON86', 'L1', 'canon'],
        [5, 13,2, 3,2, 'Entrain', 'Apathie', 'DYAD_T', 'L1', '1/2'],
        [5, 7,1, 1,1, 'Espoir', 'Désespoir', 'CANON86', 'L1', 'canon'],
        [5, 15,2, 1,2, 'Ambition', 'Défaitisme', 'DYAD_T', 'L1', '1/2'],

        [5, 1,2, 15,2, 'Bien-être', 'Mal-être', 'DYAD_T', 'L2', '1/2'],
        [5, 1,1, 7,1, 'Paix', 'Tourment', 'CANON86', 'L2', 'canon'],
        [5, 3,2, 13,2, 'Sécurité', 'Insécurité', 'DYAD_T', 'L2', '1/2'],
        [5, 2,1, 6,1, 'Attachement', 'Détachement', 'CANON86', 'L2', 'canon'],
        [5, 5,2, 11,2, 'Quiétude', 'Inquiétude', 'DYAD_T', 'L2', '1/2'],
        [5, 3,1, 5,1, 'Harmonie', 'Abattement', 'CANON86', 'L2', 'canon'],
        [5, 7,2, 9,2, 'Dynamisme', 'Léthargie', 'DYAD_T', 'L2', '1/2'],

        [5, -1,2, 15,2, 'Exécration', 'Révérence', 'DYAD_T', 'L3', '1/2'],
        [5, -1,1, 7,1, 'Révolte', 'Respect', 'CANON86', 'L3', 'canon'],
        [5, -3,2, 13,2, 'Hargne', 'Empathie', 'DYAD_T', 'L3', '1/2'],
        [5, -2,1, 6,1, 'Détestation', 'Adoration', 'CANON86', 'L3', 'canon'],
        [5, -5,2, 11,2, 'Inimitié', 'Amitié', 'DYAD_T', 'L3', '1/2'],
        [5, -3,1, 5,1, 'Malveillance', 'Bienveillance', 'CANON86', 'L3', 'canon'],
        [5, -7,2, 9,2, 'Misanthropie', 'Philanthropie', 'DYAD_T', 'L3', '1/2'],

        [5, -9,2, 7,2, 'Pugnacité', 'Affabilité', 'DYAD_T', 'L4', '1/2'],
        [5, -5,1, 3,1, 'Acrimonie', 'Prévenance', 'CANON86', 'L4', 'canon'],
        [5, -11,2, 5,2, 'Irritabilité', 'Béatitude', 'DYAD_T', 'L4', '1/2'],
        [5, -6,1, 2,1, 'Aigreur', 'Tranquillité', 'CANON86', 'L4', 'canon'],
        [5, -13,2, 3,2, 'Irascibilité', 'Aisance', 'DYAD_T', 'L4', '1/2'],
        [5, -7,1, 1,1, 'Impatience', 'Patience', 'CANON86', 'L4', 'canon'],
        [5, -15,2, 1,2, 'Véhémence', 'Aménité', 'DYAD_T', 'L4', '1/2']
    ];

    // Extension Voie B (+24 paires radiales aux anneaux radiaux [1/4] = 0.25 et [3/4] = 0.75 sur Bloc A, Z = 3..5)
    const RAW_PAIRS_B_EXTRA = [
        // --- Z = 3 (Bloc A : 1/4 et 3/4) ---
        [3, 1,1, 0,1, 'Sensibilité', 'Hésitation', 'DYAD_R', 'A1', '1/4'],
        [3, 3,1, 0,1, 'Empressement', 'Frayeur', 'DYAD_R', 'A1', '3/4'],
        [3, 0,1, 1,1, 'Réjouissance', 'Peine', 'DYAD_R', 'A2', '1/4'],
        [3, 0,1, 3,1, 'Hilarité', 'Deuil', 'DYAD_R', 'A2', '3/4'],
        [3, 1,2, 1,2, 'Goût', 'Révulsion', 'DYAD_R', 'D1', '1/4'],
        [3, 3,2, 3,2, 'Délice', 'Douleur', 'DYAD_R', 'D1', '3/4'],
        [3, -1,2, 1,2, 'Embêtement', 'Amusement', 'DYAD_R', 'D2', '1/4'],
        [3, -3,2, 3,2, 'Nervosité', 'Délassement', 'DYAD_R', 'D2', '3/4'],

        // --- Z = 4 (Bloc A : 1/4 et 3/4) ---
        [4, 3,2, 0,1, 'Espérance', 'Scepticisme', 'DYAD_R', 'A1', '1/4'],
        [4, 9,2, 0,1, 'Dévotion', 'Incrédulité', 'DYAD_R', 'A1', '3/4'],
        [4, 0,1, 3,2, 'Intimité', 'Solitude', 'DYAD_R', 'A2', '1/4'],
        [4, 0,1, 9,2, 'Jouissance', 'Souffrance', 'DYAD_R', 'A2', '3/4'],
        [4, 3,4, 3,4, 'Attirance', 'Regret', 'DYAD_R', 'D1', '1/4'],
        [4, 9,4, 9,4, 'Vénération', 'Remords', 'DYAD_R', 'D1', '3/4'],
        [4, -3,4, 3,4, 'Animosité', 'Complaisance', 'DYAD_R', 'D2', '1/4'],
        [4, -9,4, 9,4, 'Stress', 'Rêverie', 'DYAD_R', 'D2', '3/4'],

        // --- Z = 5 (Bloc A : 1/4 et 3/4) ---
        [5, 2,1, 0,1, 'Crédit', 'Soupçon', 'DYAD_R', 'A1', '1/4'],
        [5, 6,1, 0,1, 'Positivité', 'Cynisme', 'DYAD_R', 'A1', '3/4'],
        [5, 0,1, 2,1, 'Jovialité', 'Lassitude', 'DYAD_R', 'A2', '1/4'],
        [5, 0,1, 6,1, 'Bonheur', 'Malheur', 'DYAD_R', 'A2', '3/4'],
        [5, 1,1, 1,1, 'Emballement', 'Blasement', 'DYAD_R', 'D1', '1/4'],
        [5, 3,1, 3,1, 'Extase', 'Désaffection', 'DYAD_R', 'D1', '3/4'],
        [5, -1,1, 1,1, 'Amertume', 'Confort', 'DYAD_R', 'D2', '1/4'],
        [5, -3,1, 3,1, 'Virulence', 'Pondération', 'DYAD_R', 'D2', '3/4']
    ];

    // =========================================================================
    // 2. MÉTADONNÉES NORMATIVES (cartograffect_tableau1b_v3.json)
    // =========================================================================
    const STRATA_META = [
        {
            z: 0,
            radius_l1: 0,
            name_fr: 'Point de Veille',
            name_en: 'Wake Point',
            operator_fr: 'Point de Veille',
            operator_en: 'Wake Point',
            status: 'fondation_canonique',
            status_label_fr: 'Fondation canonique formelle (Lean 4)',
            status_label_en: 'Formal canonical foundation (Lean 4)',
            register_fr: 'Équilibre basal',
            register_en: 'Basal equilibrium',
            object_fr: 'Maintien homéostatique sous-seuil',
            object_en: 'Sub-threshold homeostatic maintenance',
            desc_fr: 'Origine structurale (0, 0, 0) et attracteur de repos allostatique de fond.',
            desc_en: 'Structural origin (0, 0, 0) and basal allostatic resting attractor.'
        },
        {
            z: 1,
            radius_l1: 0,
            name_fr: 'Surprise',
            name_en: 'Surprise',
            operator_fr: 'Surprise',
            operator_en: 'Surprise',
            status: 'fondation_canonique',
            status_label_fr: 'Fondation canonique formelle (Lean 4)',
            status_label_en: 'Formal canonical foundation (Lean 4)',
            register_fr: 'Alarme ascendante',
            register_en: 'Ascending alarm',
            object_fr: "Détection d'un écart imprévu brut",
            object_en: 'Raw unexpected prediction-error detection',
            desc_fr: 'Opérateur ascendant de rupture (0, 0, 1) avant toute orientation sur X et Y.',
            desc_en: 'Ascending rupture operator (0, 0, 1) prior to any X/Y orientation.'
        },
        {
            z: 2,
            radius_l1: 2,
            name_fr: 'Affects primaires',
            name_en: 'Primary Affects',
            operator_fr: 'Anticipation',
            operator_en: 'Anticipation',
            status: 'fondation_canonique',
            status_label_fr: 'Fondation canonique formelle (Lean 4 + Rolls 2×2)',
            status_label_en: 'Formal canonical foundation (Lean 4 + Rolls 2×2)',
            register_fr: 'Affects primaires',
            register_en: 'Primary affects',
            object_fr: 'Réaction prélinguistique immédiate & matrice de Rolls (Rew±/Pun±)',
            object_en: 'Immediate pre-linguistic reaction & Rolls 2×2 matrix (Rew±/Pun±)',
            desc_fr: "Couronne canonique R = 2 autour d'Anticipation (0, 0, 2) : 4 axiales (dont Peur/Tristesse instables P2) et 4 diagonales de Rolls.",
            desc_en: 'Canonical crown R = 2 around Anticipation (0, 0, 2): 4 axials (Fear/Sadness P2-unstable) and 4 Rolls diagonals.'
        },
        {
            z: 3,
            radius_l1: 4,
            name_fr: 'Émotions réactives',
            name_en: 'Reactive Emotions',
            operator_fr: 'Émoi',
            operator_en: 'Stir',
            status: 'taxonomie_etude1',
            status_label_fr: 'Taxonomie structurée (testable Étude 1)',
            status_label_en: 'Structured taxonomy (testable Study 1)',
            register_fr: 'Émotions réactives',
            register_en: 'Reactive emotions',
            object_fr: 'Cause inférée et situation immédiate',
            object_en: 'Inferred cause and immediate situation',
            desc_fr: "Surface pleine |X| + |Y| ≤ 4 autour d'Émoi (0, 0, 3) : 16 rayons directionnels, anneaux radiaux intérieurs et dyadiques tangentielles.",
            desc_en: 'Filled surface |X| + |Y| ≤ 4 around Stir (0, 0, 3): 16 directional rays, inner radial rings, and tangential dyadics.'
        },
        {
            z: 4,
            radius_l1: 6,
            name_fr: 'Sentiments réflexifs',
            name_en: 'Reflexive Feelings',
            operator_fr: 'Réserve',
            operator_en: 'Reserve',
            status: 'taxonomie_etude1',
            status_label_fr: 'Taxonomie structurée (testable Étude 1)',
            status_label_en: 'Structured taxonomy (testable Study 1)',
            register_fr: 'Sentiments réflexifs',
            register_en: 'Reflexive feelings',
            object_fr: 'Modèle de soi et relation à autrui',
            object_en: 'Self-model and relation to others',
            desc_fr: "Surface pleine |X| + |Y| ≤ 6 autour de Réserve (0, 0, 4), strate réflexive de référence (coupe Z = 4 ; la Figure 4 de l'article présente la projection canonique Z = 0..5 à 86 entrées).",
            desc_en: 'Filled surface |X| + |Y| ≤ 6 around Reserve (0, 0, 4), reference reflexive stratum (Z = 4 cross-section; Figure 4 in the paper presents the 86-entry canonical Z = 0..5 projection).'
        },
        {
            z: 5,
            radius_l1: 8,
            name_fr: 'Dispositions & humeurs',
            name_en: 'Dispositions & Moods',
            operator_fr: 'Recul',
            operator_en: 'Stepping back',
            status: 'taxonomie_etude1',
            status_label_fr: 'Taxonomie structurée (testable Étude 1)',
            status_label_en: 'Structured taxonomy (testable Study 1)',
            register_fr: 'Dispositions / humeurs',
            register_en: 'Dispositions / moods',
            object_fr: 'Prévisibilité globale du monde',
            object_en: 'Global predictability of the world',
            desc_fr: 'Surface pleine |X| + |Y| ≤ 8 autour de Recul (0, 0, 5) : hyperparamètres lents des schémas affectifs durables. 89 états en version étendue Voie B (1 + 32 + 32◆ + 24■) : 1 opérateur + 32 canoniques entiers sur R = 8 + 56 positions dyadiques/radiales retenues sans redondance (32 tangentielles [½] + 24 radiales [¼, ½, ¾]).',
            desc_en: 'Filled surface |X| + |Y| ≤ 8 around Stepping back (0, 0, 5): slow hyperparameters of enduring affective priors. 89 states in Path B extended mode (1 + 32 + 32◆ + 24■): 1 operator + 32 integer canonicals on R = 8 + 56 non-redundant dyadic/radial positions (32 tangential [½] + 24 radial [¼, ½, ¾]).'
        }
    ];

    const FAMILY_META = {
        A1: {
            code: 'A1',
            block: 'Bloc A',
            symmetry: 'INVERSION_CENTRALE',
            color: '#0284c7',
            label_fr: 'A1 : Axe Attente (±X, 0)',
            label_en: 'A1: Expectation Axis (±X, 0)',
            short_fr: 'A1 · Axe ±X',
            short_en: 'A1 · Axis ±X'
        },
        A2: {
            code: 'A2',
            block: 'Bloc A',
            symmetry: 'INVERSION_CENTRALE',
            color: '#7c3aed',
            label_fr: 'A2 : Axe Contrôle (0, ±Y)',
            label_en: 'A2: Control Axis (0, ±Y)',
            short_fr: 'A2 · Axe ±Y',
            short_en: 'A2 · Axis ±Y'
        },
        D1: {
            code: 'D1',
            block: 'Bloc A',
            symmetry: 'INVERSION_CENTRALE',
            color: '#059669',
            label_fr: 'D1 : Diagonale Q1↔Q3 (Rew+ ↔ Pun+)',
            label_en: 'D1: Diagonal Q1↔Q3 (Rew+ ↔ Pun+)',
            short_fr: 'D1 · Diag. Q1/Q3',
            short_en: 'D1 · Diag. Q1/Q3'
        },
        D2: {
            code: 'D2',
            block: 'Bloc A',
            symmetry: 'INVERSION_CENTRALE',
            color: '#d97706',
            label_fr: 'D2 : Diagonale Q2↔Q4 (Rew− ↔ Pun−)',
            label_en: 'D2: Diagonal Q2↔Q4 (Rew− ↔ Pun−)',
            short_fr: 'D2 · Diag. Q2/Q4',
            short_en: 'D2 · Diag. Q2/Q4'
        },
        L1: {
            code: 'L1',
            block: 'Bloc B',
            symmetry: 'ECHANGE_CONTRALATERAL',
            color: '#0891b2',
            label_fr: 'L1 : Q1 dom.+X ↔ Q3 dom.−Y',
            label_en: 'L1: Q1 dom.+X ↔ Q3 dom.−Y',
            short_fr: 'L1 · Q1+X / Q3−Y',
            short_en: 'L1 · Q1+X / Q3−Y'
        },
        L2: {
            code: 'L2',
            block: 'Bloc B',
            symmetry: 'ECHANGE_CONTRALATERAL',
            color: '#0f766e',
            label_fr: 'L2 : Q1 dom.+Y ↔ Q3 dom.−X',
            label_en: 'L2: Q1 dom.+Y ↔ Q3 dom.−X',
            short_fr: 'L2 · Q1+Y / Q3−X',
            short_en: 'L2 · Q1+Y / Q3−X'
        },
        L3: {
            code: 'L3',
            block: 'Bloc B',
            symmetry: 'ECHANGE_CONTRALATERAL',
            color: '#e11d48',
            label_fr: 'L3 : Q2 dom.+Y ↔ Q4 dom.+X',
            label_en: 'L3: Q2 dom.+Y ↔ Q4 dom.+X',
            short_fr: 'L3 · Q2+Y / Q4+X',
            short_en: 'L3 · Q2+Y / Q4+X'
        },
        L4: {
            code: 'L4',
            block: 'Bloc B',
            symmetry: 'ECHANGE_CONTRALATERAL',
            color: '#db2777',
            label_fr: 'L4 : Q2 dom.−X ↔ Q4 dom.−Y',
            label_en: 'L4: Q2 dom.−X ↔ Q4 dom.−Y',
            short_fr: 'L4 · Q2−X / Q4−Y',
            short_en: 'L4 · Q2−X / Q4−Y'
        },
        C: {
            code: 'C',
            block: 'Centre',
            symmetry: 'AUTO_DUAL',
            color: '#475569',
            label_fr: 'C : 17ᵉ Opérateurs Centraux (0, 0, Z)',
            label_en: 'C: 17th Central Operators (0, 0, Z)',
            short_fr: 'Centres (0,0,Z)',
            short_en: 'Centers (0,0,Z)'
        }
    };

    const SECTOR_COLORS = {
        'Contrôle +': '#0284c7',
        'Contrôle −': '#4338ca',
        'Attente +': '#059669',
        'Attente −': '#7c3aed',
        'Synergie +': '#db2777',
        'Synergie −': '#475569',
        'Affrontement': '#e11d48',
        'Accommodation': '#0891b2',
        'Opérateur central': '#6d28d9'
    };

    const SECTOR_ORDER = [
        { key: 'Contrôle +', fr: 'Contrôle +', en: 'Control +' },
        { key: 'Contrôle −', fr: 'Contrôle −', en: 'Control −' },
        { key: 'Attente +', fr: 'Attente +', en: 'Expectation +' },
        { key: 'Attente −', fr: 'Attente −', en: 'Expectation −' },
        { key: 'Synergie +', fr: 'Synergie +', en: 'Synergy +' },
        { key: 'Synergie −', fr: 'Synergie −', en: 'Synergy −' },
        { key: 'Affrontement', fr: 'Affrontement', en: 'Confrontation' },
        { key: 'Accommodation', fr: 'Accommodation', en: 'Accommodation' },
        { key: 'Opérateur central', fr: 'Opérateur central', en: 'Central Operator' }
    ];

    const ROLLS_MAP = {
        'Désir': { code: 'Rew+', fr: 'Rolls 2×2 · Rew+ (Récompense)', en: 'Rolls 2×2 · Rew+ (Reward presentation)' },
        'Dégoût': { code: 'Pun+', fr: 'Rolls 2×2 · Pun+ (Punition)', en: 'Rolls 2×2 · Pun+ (Punishment presentation)' },
        'Colère': { code: 'Rew−', fr: 'Rolls 2×2 · Rew− (Omission / Obstacle)', en: 'Rolls 2×2 · Rew− (Reward omission)' },
        'Calme': { code: 'Pun−', fr: 'Rolls 2×2 · Pun− (Évitement réussi)', en: 'Rolls 2×2 · Pun− (Punishment omission)' }
    };

    const P2_UNSTABLE_SET = new Set(['Peur', 'Tristesse']);

    const PRESETS = [
        {
            id: 'preset_l1_fierte_honte',
            title_fr: 'Fierté ↔ Honte (L1)',
            title_en: 'Pride ↔ Shame (L1)',
            focus_label: 'Fierté',
            z: 4
        },
        {
            id: 'preset_l2_serenite_angoisse',
            title_fr: 'Sérénité ↔ Angoisse (L2)',
            title_en: 'Serenity ↔ Anguish (L2)',
            focus_label: 'Sérénité',
            z: 4
        },
        {
            id: 'preset_d2_colere_calme',
            title_fr: 'Colère ↔ Calme (D2 · Z=2)',
            title_en: 'Anger ↔ Calm (D2 · Z=2)',
            focus_label: 'Colère',
            z: 2
        },
        {
            id: 'preset_d1_desir_degout',
            title_fr: 'Désir ↔ Dégoût (D1 · Z=2)',
            title_en: 'Desire ↔ Disgust (D1 · Z=2)',
            focus_label: 'Désir',
            z: 2
        },
        {
            id: 'preset_a1_peur_courage',
            title_fr: 'Peur ↔ Courage (A1 · P2)',
            title_en: 'Fear ↔ Courage (A1 · P2)',
            focus_label: 'Peur',
            z: 2
        },
        {
            id: 'preset_l3_haine_affection',
            title_fr: 'Haine ↔ Affection (L3)',
            title_en: 'Hatred ↔ Affection (L3)',
            focus_label: 'Haine',
            z: 4
        },
        {
            id: 'preset_l1_espoir_desespoir',
            title_fr: 'Espoir ↔ Désespoir (L1 · Z=5)',
            title_en: 'Hope ↔ Despair (L1 · Z=5)',
            focus_label: 'Désespoir',
            z: 5
        }
    ];

    const SCENARIOS = {
        cafe: {
            id: 'cafe',
            btn_fr: 'Café gâté (§7.3)',
            btn_en: 'Spoiled coffee (§7.3)',
            title_fr: 'Exemple §7.3 : Du café gâté au Désespoir',
            title_en: 'Section 7.3: From Spoiled Coffee to Despair',
            badge_fr: 'Escalade verticale Z=0 → Z=5',
            badge_en: 'Vertical escalation Z=0 → Z=5',
            text_fr: "Un écart sensoriel immédiat produit Surprise (0,0,1) puis Dégoût (−1,−1,2). Si l'inférence s'impute à l'image de soi, la même polarité négative escalade via Écœurement (−1,−1,3) vers Honte (−2,−4,4) et Désespoir (−1,−7,5).",
            text_en: 'A sensory prediction error triggers Surprise (0,0,1) then Disgust (−1,−1,2). If attributed to self-worth, the same negative polarity escalates via Sickening (−1,−1,3) to Shame (−2,−4,4) and Despair (−1,−7,5).',
            steps: ['Point de Veille', 'Surprise', 'Dégoût', 'Écœurement', 'Honte', 'Désespoir']
        },
        vignette: {
            id: 'vignette',
            btn_fr: 'Vignette clinique',
            btn_en: 'Clinical vignette',
            title_fr: 'Vignette clinique : Exaspération → Honte → Désespoir → Espoir',
            title_en: 'Clinical Vignette: Exasperation → Shame → Despair → Hope',
            badge_fr: 'Trajectoire & Leviers (+X vs +Y)',
            badge_en: 'Trajectory & Levers (+X vs +Y)',
            text_fr: "Une situation vécue comme injuste déclenche Surprise (Z=1), Colère (Z=2) puis Exaspération (−2,+2,3), bascule vers Honte (−2,−4,4) et Désespoir (−1,−7,5). Le levier épistémique (+X) réouvre vers Tranquillité (+2,−6,5) puis Espoir (+7,+1,5) avant le retour pas-à-pas (5→4→3→2→0) vers Point de Veille.",
            text_en: 'A perceived injustice triggers Surprise (Z=1), Anger (Z=2), then Exasperation (−2,+2,3), shifts into Shame (−2,−4,4) and Despair (−1,−7,5). The epistemic lever (+X) opens toward Tranquility (+2,−6,5) then Hope (+7,+1,5) before stepwise return (5→4→3→2→0) to Wake Point.',
            steps: ['Point de Veille', 'Surprise', 'Colère', 'Exaspération', 'Honte', 'Désespoir', 'Tranquillité', 'Espoir', 'Recul', 'Réserve', 'Émoi', 'Anticipation', 'Point de Veille']
        },
        p2: {
            id: 'p2',
            btn_fr: 'Instabilité P2 (3b)',
            btn_en: 'P2 Instability (3b)',
            title_fr: 'Prédiction P2 (Option 3b) : Bascule de la Peur vs Relaxation',
            title_en: 'Prediction P2 (Option 3b): Fear Shift vs Relaxation',
            badge_fr: 'Asymétrie Charge / Décharge (Z=2)',
            badge_en: 'Charge / Discharge Asymmetry (Z=2)',
            text_fr: "En Z = 2, Peur (−2,0,2) en Charge négative présente une instabilité axiale (indice d'asymétrie de transition χ > 0) et bascule vers Colère (−1,+1,2) puis Calme (+1,−1,2), avant le court-circuit unique 2 → 0 vers le Point de Veille (0,0,0).",
            text_en: 'At Z = 2, negative-Charge Fear (−2,0,2) exhibits axial instability (transition asymmetry index χ > 0) shifting to Anger (−1,+1,2) and Calm (+1,−1,2), prior to the unique 2 → 0 shortcut to Wake Point (0,0,0).',
            steps: ['Point de Veille', 'Surprise', 'Peur', 'Colère', 'Calme', 'Point de Veille']
        },
        serenite: {
            id: 'serenite',
            btn_fr: 'Sérénité tangentielle (1A)',
            btn_en: 'Tangential Serenity (1A)',
            title_fr: 'Option 1A : Glissement tangentiel DYAD_T (Sérénité / Sécurité) & Dissipation 5 → 0',
            title_en: 'Option 1A: Tangential DYAD_T Shift (Serenity / Safety) & 5 → 0 Dissipation',
            badge_fr: 'Périmètre externe r₁ = 1,00 & mobilisation basse (2A)',
            badge_en: 'Outer perimeter r₁ = 1.00 & low mobilization (2A)',
            text_fr: 'Progression dans le secteur Q1/L2 (Désir Z=2 → Allégresse Z=3 → Exaltation Z=4) puis glissement tangentiel sur le périmètre externe (DYAD_T, r₁ = 1,00) vers Sérénité (+3/4, +21/4, 4, |X|+|Y|=6=R(4)) et Sécurité (+3/2, +13/2, 5, |X|+|Y|=8=R(5)), à mobilisation allostatique transversale basse (note 2A), avant la dissipation 5→4→3→2→0.',
            text_en: 'Ascent along Q1/L2 (Desire Z=2 → Cheerfulness Z=3 → Exaltation Z=4), tangential outer-perimeter shift (DYAD_T, r₁ = 1.00) to Serenity (+3/4, +21/4, 4, |X|+|Y|=6=R(4)) and Safety (+3/2, +13/2, 5, |X|+|Y|=8=R(5)) with low transversal allostatic mobilization (note 2A), then 5→4→3→2→0 dissipation.',
            steps: ['Point de Veille', 'Surprise', 'Désir', 'Allégresse', 'Exaltation', 'Sérénité', 'Sécurité', 'Recul', 'Réserve', 'Émoi', 'Anticipation', 'Point de Veille']
        }
    };

    // =========================================================================
    // 3. FONCTIONS MATHÉMATIQUES & CLASSIFICATION OPTION 1A
    // =========================================================================
    function fmtFrac(num, den) {
        if (num === 0) return '0';
        const sign = num > 0 ? '+' : '−';
        const a = Math.abs(num);
        return den === 1 ? `${sign}${a}` : `${sign}${a}/${den}`;
    }

    function computeAntagonist(x, y) {
        if (x === 0 || y === 0 || Math.abs(Math.abs(x) - Math.abs(y)) < 1e-9) {
            return [-x, -y];
        }
        const sx = x > 0 ? 1 : -1;
        const sy = y > 0 ? 1 : -1;
        return [-sx * Math.abs(y), -sy * Math.abs(x)];
    }

    function computeAntagonistFrac(xn, xd, yn, yd) {
        if (xn === 0 || yn === 0 || Math.abs(xn) * yd === Math.abs(yn) * xd) {
            return [-xn, xd, -yn, yd];
        }
        const sx = xn > 0 ? 1 : -1;
        const sy = yn > 0 ? 1 : -1;
        return [-sx * Math.abs(yn), yd, -sy * Math.abs(xn), xd];
    }

    function classifyOption1ASector(x, y) {
        if (x === 0 && y === 0) return 'Opérateur central';
        const ax = Math.abs(x);
        const ay = Math.abs(y);
        if (Math.abs(ax - ay) < 1e-9) {
            if (x > 0 && y > 0) return 'Synergie +';
            if (x < 0 && y < 0) return 'Synergie −';
            if (x < 0 && y > 0) return 'Affrontement';
            return 'Accommodation';
        }
        if (ay > ax) return y > 0 ? 'Contrôle +' : 'Contrôle −';
        return x > 0 ? 'Attente +' : 'Attente −';
    }

    function geometryType(x, y) {
        if (x === 0 && y === 0) return 'operator';
        if (x === 0 || y === 0) return 'axial';
        if (Math.abs(Math.abs(x) - Math.abs(y)) < 1e-9) return 'diagonal';
        return 'lateral';
    }

    function getQuadrant(x, y, en) {
        if (x === 0 && y === 0) return en ? 'Center (0, 0)' : 'Centre (0, 0)';
        if (x === 0 || y === 0) {
            if (x > 0) return en ? 'Axis +X (Expectation +)' : 'Axe +X (Attente +)';
            if (x < 0) return en ? 'Axis −X (Expectation −)' : 'Axe −X (Attente −)';
            if (y > 0) return en ? 'Axis +Y (Control +)' : 'Axe +Y (Contrôle +)';
            return en ? 'Axis −Y (Control −)' : 'Axe −Y (Contrôle −)';
        }
        if (x > 0 && y > 0) return en ? 'Q1 (+X, +Y) · Synergy' : 'Q1 (+X, +Y) · Synergie';
        if (x < 0 && y > 0) return en ? 'Q2 (−X, +Y) · Agentic' : 'Q2 (−X, +Y) · Affrontement';
        if (x < 0 && y < 0) return en ? 'Q3 (−X, −Y) · Distress/Closure' : 'Q3 (−X, −Y) · Détresse/Ferm.';
        return en ? 'Q4 (+X, −Y) · Accommodation' : 'Q4 (+X, −Y) · Accomm.';
    }

    function getValence(x, y, en) {
        if (x > 0) return { label: en ? 'Positive (+X primacy)' : 'Positive (primauté +X)', polarity: 'positive' };
        if (x < 0) return { label: en ? 'Negative (−X primacy)' : 'Négative (primauté −X)', polarity: 'negative' };
        if (y > 0) return { label: en ? 'Positive (+Y axial tie-break)' : 'Positive (départage +Y axial)', polarity: 'positive' };
        if (y < 0) return { label: en ? 'Negative (−Y axial tie-break)' : 'Négative (départage −Y axial)', polarity: 'negative' };
        return { label: en ? 'Neutral pre-valenced (0, 0)' : 'Neutre pré-valencé (0, 0)', polarity: 'neutral' };
    }

    function getControlRegime(x, y, en) {
        if (x === 0 && y === 0) return { label: en ? 'Basal / Central Suspension' : 'Régime basal / Suspens central', color: '#475569' };
        if (y > 0 && x < 0) return { label: en ? 'Ergotropic confrontation (−X, +Y)' : 'Affrontement ergotropique (−X, +Y)', color: '#e11d48' };
        if (y > 0 && x > 0) return { label: en ? 'Positive approach synergy (+X, +Y)' : 'Synergie d’approche (+X, +Y)', color: '#db2777' };
        if (y > 0 && x === 0) return { label: en ? 'Axial discharge · Action (+Y)' : 'Décharge axiale · Action (+Y)', color: '#0284c7' };
        if (y < 0 && x > 0) return { label: en ? 'Trophotropic accommodation (+X, −Y)' : 'Accommodation trophotropique (+X, −Y)', color: '#059669' };
        if (y < 0 && x < 0) return { label: en ? 'Aversive low-control charge (−X, −Y)' : 'Charge aversive faible prise (−X, −Y)', color: '#b45309' };
        if (y < 0 && x === 0) return { label: en ? 'Axial charge · Withdrawal (−Y · P2)' : 'Charge axiale · Repli (−Y · P2)', color: '#7c3aed' };
        if (x > 0) return { label: en ? 'Epistemic opening (+X, Y=0)' : 'Ouverture épistémique (+X, Y=0)', color: '#0284c7' };
        return { label: en ? 'Epistemic inhibition (−X, Y=0 · P2)' : 'Inhibition / menace (−X, Y=0 · P2)', color: '#7c3aed' };
    }

    function getClinicalReading(node, en) {
        const maxR = node.z >= 2 ? 2 * node.z - 2 : 0;
        const l1 = Math.abs(node.x) + Math.abs(node.y);
        const radialA = (node.kind === 'CENTRE' || maxR === 0)
            ? (en ? '0.00 (center · r₁ attentional engagement ≠ allostatic mobilization)' : '0.00 (centre · r₁ engagement attentionnel ≠ mobilisation allostatique)')
            : `${(l1 / maxR).toFixed(2)} (r₁ ${en ? 'attentional ≠ allostatic' : 'attentionnel ≠ allostatique'})`;
        const evalX = node.x > 0
            ? (en ? 'Revisable expectations (+X: epistemic discharge)' : 'Attentes révisables (+X : décharge épistémique)')
            : (node.x < 0
                ? (en ? 'Blocked expectations (−X: epistemic charge)' : 'Attentes bloquées (−X : charge épistémique)')
                : (en ? 'Expectation below threshold (X = 0)' : 'Attente sous-seuil (X = 0)'));
        const evalY = node.y > 0
            ? (en ? 'Perceived instrumental leverage (+Y: primary control)' : 'Prise instrumentale perçue (+Y : contrôle primaire)')
            : (node.y < 0
                ? (en ? 'Objective action limit (−Y: accommodation / low leverage)' : 'Limite objective d’action (−Y : faible prise / accommodation)')
                : (en ? 'Neutral pragmatic control (Y = 0)' : 'Contrôle neutre (Y = 0)'));

        let regCue = en
            ? 'Attentional suspension enabling reorientation between internal model revision (X) and pragmatic action (Y).'
            : 'Suspension attentionnelle permettant la réorientation entre révision interne (X) et action (Y).';
        if (node.x < 0 && node.y < 0) {
            regCue = en
                ? 'Aversive charge zone (−X, −Y): identify an accessible concrete lever (+Y) or soften a rigid expectation (+X), or transit via the central operator.'
                : 'Zone de charge aversive (−X, −Y) : repérer un levier concret accessible (+Y) ou assouplir une attente rigide (+X), ou transiter par l’opérateur central.';
        } else if (node.x < 0 && node.y > 0) {
            regCue = en
                ? 'Agentic confrontation (−X, +Y): channel action impulse onto the actual obstacle or discern what calls for secondary accommodation (Q4).'
                : 'Affrontement agentique (−X, +Y) : canaliser l’élan d’action sur l’obstacle réel ou distinguer ce qui appelle une accommodation (Q4).';
        } else if (node.x > 0 && node.y < 0) {
            regCue = en
                ? 'Adaptive accommodation (+X, −Y): calmed secondary regulation facing an objective limit (distinct from Q3 helplessness).'
                : 'Accommodation adaptative (+X, −Y) : régulation secondaire apaisée face à une limite objective d’action (sans confusion avec l’impuissance Q3).';
        } else if (node.x > 0 && node.y > 0) {
            regCue = en
                ? 'Synergy and resource zone (+X, +Y): congruence between internal model openness and action capacity.'
                : 'Zone de synergie et de ressource (+X, +Y) : congruence entre ouverture du modèle interne et capacité d’action.';
        } else if (node.x === 0 && node.y < 0) {
            regCue = en
                ? 'Axial loss-of-leverage pole (0, −Y): monitor potential bifurcation toward Q3 (locked model) or Q4 (revisable model).'
                : 'Pôle axial de perte de prise (0, −Y) : surveiller la bifurcation possible vers Q3 (si modèle bloqué) ou Q4 (si révision possible).';
        } else if (node.x < 0 && node.y === 0) {
            regCue = en
                ? 'Axial threat/uncertainty pole (−X, 0): clarify whether instrumental leverage (+Y) or an objective limit (−Y) applies.'
                : 'Pôle axial de menace/incertitude (−X, 0) : clarifier l’existence d’une prise instrumentale (+Y) ou d’une limite objective (−Y).';
        }

        const stMeta = STRATA_META[node.z] || STRATA_META[0];
        const register = node.kind === 'CENTRE'
            ? (en ? `Central suspension operator (Z = ${node.z})` : `Opérateur central de suspension (Z = ${node.z})`)
            : (en ? `${stMeta.register_en}: ${stMeta.object_en}` : `${stMeta.register_fr} : ${stMeta.object_fr}`);

        const status = node.z <= 2
            ? (en ? 'Normative Core (Lean 4 · Z=0..2)' : 'Cœur Normatif (Lean 4 · Z=0..2)')
            : (en ? 'Structured Taxonomy (Study 1 · Option 1A)' : 'Taxonomie Étude 1 · Option 1A');

        return {
            radialA,
            evalX,
            evalY,
            regCue,
            register,
            status,
            quadrant: getQuadrant(node.x, node.y, en),
            valence: getValence(node.x, node.y, en),
            controlRegime: getControlRegime(node.x, node.y, en)
        };
    }

    function runMathAudit(nodes) {
        const seen = new Set();
        let dups = 0;
        let invOk = 0;
        let maxBaryErr = 0;
        let d4Ok = true;
        const byZ = { 2: [], 3: [], 4: [], 5: [] };

        for (const n of nodes) {
            const kl = n.label.toLowerCase();
            if (seen.has(kl)) dups++;
            seen.add(kl);
            const p = nodes[n.partnerId];
            if (p) {
                const [bx, by] = computeAntagonist(p.x, p.y);
                if (Math.abs(bx - n.x) < 1e-9 && Math.abs(by - n.y) < 1e-9) invOk++;
            }
            if (n.z >= 2 && n.kind !== 'CENTRE') byZ[n.z].push(n);
        }

        for (const z of [2, 3, 4, 5]) {
            const pts = byZ[z];
            const sx = pts.reduce((s, p) => s + p.x, 0);
            const sy = pts.reduce((s, p) => s + p.y, 0);
            maxBaryErr = Math.max(maxBaryErr, Math.abs(sx), Math.abs(sy));
            const keySet = new Set(pts.map((p) => `${p.x.toFixed(4)},${p.y.toFixed(4)}`));
            for (const p of pts) {
                const sym = [
                    [-p.x, p.y], [p.x, -p.y], [-p.x, -p.y],
                    [p.y, p.x], [-p.y, -p.x], [-p.y, p.x], [p.y, -p.x]
                ];
                for (const [qx, qy] of sym) {
                    if (!keySet.has(`${qx.toFixed(4)},${qy.toFixed(4)}`)) d4Ok = false;
                }
            }
        }
        return { total: nodes.length, invOk, dups, maxBaryErr, d4Ok };
    }

    function buildDataset(tierMode) {
        const mode = tierMode === 'B' ? 'B' : 'A';
        const nodes = [];
        const byLabel = new Map();

        for (const c of CENTRES) {
            const node = {
                id: nodes.length,
                z: c.z,
                x: 0,
                y: 0,
                xFrac: '0',
                yFrac: '0',
                label: c.label,
                name: c.label,
                kind: 'CENTRE',
                family: 'C',
                frac: 'centre',
                tier: 'A',
                partnerLabel: c.label,
                partnerId: null,
                side: 'centre',
                l1: 0,
                aRad: 0,
                geometry: 'operator',
                sectorGroup: 'Opérateur central',
                rolls: null,
                p2Unstable: false,
                code: `X0/Y0/Z${c.z}`
            };
            node.partnerId = node.id;
            nodes.push(node);
            byLabel.set(node.label.toLowerCase(), node);
        }

        const activePairs = mode === 'B'
            ? [...RAW_PAIRS.map((p) => [...p, 'A']), ...RAW_PAIRS_B_EXTRA.map((p) => [...p, 'B'])]
            : RAW_PAIRS.map((p) => [...p, 'A']);

        for (const [z, xn, xd, yn, yd, left, right, kind, family, frac, tierTag] of activePairs) {
            const [axn, axd, ayn, ayd] = computeAntagonistFrac(xn, xd, yn, yd);
            const x1 = xn / xd;
            const y1 = yn / yd;
            const x2 = axn / axd;
            const y2 = ayn / ayd;
            const maxR = Math.max(1, 2 * z - 2);

            const idA = nodes.length;
            const idB = nodes.length + 1;

            const l1A = Math.abs(x1) + Math.abs(y1);
            const xfA = fmtFrac(xn, xd);
            const yfA = fmtFrac(yn, yd);
            const nodeA = {
                id: idA,
                z,
                x: x1,
                y: y1,
                xFrac: xfA,
                yFrac: yfA,
                label: left,
                name: left,
                kind,
                family,
                frac,
                tier: tierTag,
                partnerLabel: right,
                partnerId: idB,
                side: 'L',
                l1: l1A,
                aRad: l1A / maxR,
                geometry: geometryType(x1, y1),
                sectorGroup: classifyOption1ASector(x1, y1),
                rolls: z === 2 ? (ROLLS_MAP[left] || null) : null,
                p2Unstable: z === 2 && P2_UNSTABLE_SET.has(left),
                code: `X${xfA}/Y${yfA}/Z${z}`
            };

            const l1B = Math.abs(x2) + Math.abs(y2);
            const xfB = fmtFrac(axn, axd);
            const yfB = fmtFrac(ayn, ayd);
            const nodeB = {
                id: idB,
                z,
                x: x2,
                y: y2,
                xFrac: xfB,
                yFrac: yfB,
                label: right,
                name: right,
                kind,
                family,
                frac,
                tier: tierTag,
                partnerLabel: left,
                partnerId: idA,
                side: 'R',
                l1: l1B,
                aRad: l1B / maxR,
                geometry: geometryType(x2, y2),
                sectorGroup: classifyOption1ASector(x2, y2),
                rolls: z === 2 ? (ROLLS_MAP[right] || null) : null,
                p2Unstable: z === 2 && P2_UNSTABLE_SET.has(right),
                code: `X${xfB}/Y${yfB}/Z${z}`
            };

            nodes.push(nodeA, nodeB);
            byLabel.set(left.toLowerCase(), nodeA);
            byLabel.set(right.toLowerCase(), nodeB);
        }

        const audit = runMathAudit(nodes);
        return { tierMode: mode, nodes, byLabel, audit };
    }

    function getAxialChain(node, nodes) {
        if (!node || !Array.isArray(nodes)) return { exact: true, nodes: [] };
        if (node.kind === 'CENTRE') {
            return {
                exact: true,
                nodes: nodes.filter((m) => m.kind === 'CENTRE').sort((a, b) => a.z - b.z)
            };
        }
        const l1 = Math.abs(node.x) + Math.abs(node.y);
        const maxR = 2 * node.z - 2;
        const aRad = maxR > 0 ? l1 / maxR : 0;
        const ux = node.x / l1;
        const uy = node.y / l1;
        const isPerim = aRad >= 0.99;

        const sameRing = (m) => {
            if (m.kind === 'CENTRE') return false;
            const ml1 = Math.abs(m.x) + Math.abs(m.y);
            const ma = ml1 / (2 * m.z - 2);
            return isPerim ? ma >= 0.99 : Math.abs(ma - aRad) < 0.02;
        };

        const exactNodes = nodes.filter((m) => {
            if (!sameRing(m)) return false;
            const ml1 = Math.abs(m.x) + Math.abs(m.y);
            return Math.abs(m.x / ml1 - ux) + Math.abs(m.y / ml1 - uy) < 1e-6;
        }).sort((a, b) => a.z - b.z);

        if (exactNodes.length > 1 || !isPerim) {
            return { exact: true, nodes: exactNodes };
        }

        const interNodes = nodes.filter((m) => {
            if (!sameRing(m)) return false;
            if (Math.sign(m.x) !== Math.sign(node.x) || Math.sign(m.y) !== Math.sign(node.y)) return false;
            const ml1 = Math.abs(m.x) + Math.abs(m.y);
            return Math.abs(m.x / ml1 - ux) + Math.abs(m.y / ml1 - uy) < 0.05;
        }).sort((a, b) => a.z - b.z);

        return { exact: false, nodes: interNodes };
    }

    function computeDissipationPath(startNode, nodes) {
        if (!startNode || !Array.isArray(nodes)) return [];
        const findCenter = (z) => nodes.find((n) => n.kind === 'CENTRE' && n.z === z);
        const steps = [startNode];
        if (startNode.z >= 2 && startNode.kind !== 'CENTRE') {
            const cZ = findCenter(startNode.z);
            if (cZ) steps.push(cZ);
        }
        // Option 2a : descente ΔZ = −1 avec court-circuit unique 2 → 0 (saute Surprise Z=1)
        for (let z = startNode.z - 1; z >= 0; z--) {
            if (z === 1 && startNode.z >= 2) continue;
            const op = findCenter(z);
            if (op) steps.push(op);
        }
        return steps;
    }

    root.CartograffectTableau1b = {
        CENTRES,
        RAW_PAIRS,
        RAW_PAIRS_B_EXTRA,
        STRATA_META,
        FAMILY_META,
        SECTOR_COLORS,
        SECTOR_ORDER,
        PRESETS,
        SCENARIOS,
        fmtFrac,
        computeAntagonist,
        computeAntagonistFrac,
        classifyOption1ASector,
        geometryType,
        getQuadrant,
        getValence,
        getControlRegime,
        getClinicalReading,
        runMathAudit,
        buildDataset,
        getAxialChain,
        computeDissipationPath
    };
})(typeof window !== 'undefined' ? window : globalThis);
