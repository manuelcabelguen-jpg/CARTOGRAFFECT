# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Suite de tests unitaires pour `cartograffect_predictive_engine.py`,
vérifiant la parité exacte v3.0 avec le noyau formel Lean 4 (`DECISIONS_V3.md` :
Options 1A, 2a, 3b et discrétisation bornée, `z_max = 5` par défaut, fondation `Z = 2`).
"""

import unittest
import numpy as np

from cartograffect_predictive_engine import (
    CATALOGUE_ETATS,
    INDEX_PAR_AC,
    ORDRE_ATTENTE,
    ORDRE_CONTROLE,
    CircuitCirculaireCartograffect,
    ContingenceRollsZ2,
    DiagnosticRupturesErgodicite,
    DomainePossiblesAttentionnel,
    EtatCircuitCirculaire,
    EtatCorpsEnvironnement,
    EtatLoiUnifiee,
    EtatsCachesPerceptifs,
    EtatsCachesSubjectifs,
    InterfaceAttentionnelle,
    MoteurPredictifCartograffect,
    ParametresLoiUnifiee,
    ParametresMoteur,
    ReponseIsoleeCircuit,
    SimulateurUnifieCartograffect,
    antagoniste_noyau,
    assembler_reponses_isolees,
    budget_spatial,
    calculer_reduction_information,
    canaux_retour_croisement_ii,
    classifier_coherence,
    compter_resolutions_actives,
    contingence_couplage_z2,
    contingence_diagonale_z2,
    entropie_shannon_bits,
    est_transition_verticale_valide_2a,
    est_valide_noyau_affectif,
    mettre_a_jour_accumulateur,
    mettre_a_jour_strate_r5,
    noyau_profondeur_canonique_poids,
    partage_precision_logistique,
    partage_precision_rationnel,
    position_croisement_i,
    SEUILS_DESCENTE_DEFAUT,
    SEUILS_MONTEE_DEFAUT,
    position_croisement_ii,
    potentiel_lyapunov,
    projeter_noyau_affectif,
    rayon_couronne,
    repartir_rayon,
    secteur_dominant_xy,
    transduction_l1,
    transduction_l1_inverse,
)


class TestTopologieEtGeometrie(unittest.TestCase):
    def test_bijection_l1_et_transposition_croisements(self) -> None:
        positions_i = set()
        positions_ii = set()
        canaux_subj = set()
        canaux_perc = set()
        for a in ORDRE_ATTENTE:
            for c in ORDRE_CONTROLE:
                x, y, z0 = transduction_l1(a, c)
                self.assertEqual(z0, 0)
                if a == 0 and c == 0:
                    self.assertEqual((x, y), (0, 0))
                else:
                    self.assertEqual(abs(x) + abs(y), 2)
                self.assertEqual(transduction_l1_inverse(x, y), (a, c))

                pi = position_croisement_i(a, c)
                pii = position_croisement_ii(a, c)
                self.assertEqual(pii, (pi[1], pi[0]))
                positions_i.add(pi)
                positions_ii.add(pii)

                cs, cp = canaux_retour_croisement_ii(a, c)
                canaux_subj.add((cs.regime_a, cs.contexte_c))
                canaux_perc.add((cp.regime_c, cp.contexte_a))

        self.assertEqual(len(positions_i), 9)
        self.assertEqual(len(positions_ii), 9)
        self.assertEqual(len(canaux_subj), 9)
        self.assertEqual(len(canaux_perc), 9)
        self.assertEqual(position_croisement_i(0, 0), (0, 2))
        self.assertEqual(position_croisement_ii(0, 0), (2, 0))

    def test_geometrie_noyau_affectif_et_secteurs_neutres_1a(self) -> None:
        self.assertEqual(projeter_noyau_affectif(0, 0, 0, suspension_descendante=False), (0, 0, 0))
        self.assertEqual(projeter_noyau_affectif(0, 0, 2, suspension_descendante=False), (0, 0, 0))
        self.assertEqual(projeter_noyau_affectif(0, 0, 2, suspension_descendante=True), (0, 0, 2))
        self.assertEqual(projeter_noyau_affectif(0, 0, 5, suspension_descendante=True), (0, 0, 5))
        self.assertEqual(projeter_noyau_affectif(-1, +1, 1), (0, 0, 1))

        for z in (0, 1, 2, 3, 4, 5):
            for a in ORDRE_ATTENTE:
                for c in ORDRE_CONTROLE:
                    for pa, pc in ((1, 1), (1, 3), (3, 1)):
                        pt = projeter_noyau_affectif(a, c, z, pi_a=pa, pi_c=pc, suspension_descendante=True)
                        self.assertTrue(est_valide_noyau_affectif(*pt))
                        ant = antagoniste_noyau(*pt)
                        self.assertTrue(est_valide_noyau_affectif(*ant))
                        self.assertEqual(antagoniste_noyau(*ant), pt)

        # Nomenclature fonctionnelle neutre Option 1A (sans assimilation (-X, +Y) -> joie)
        self.assertEqual(secteur_dominant_xy(-1, 3), "controlPos")
        self.assertEqual(secteur_dominant_xy(1, -3), "controlNeg")
        self.assertEqual(secteur_dominant_xy(-3, 1), "expectationNeg")
        self.assertEqual(secteur_dominant_xy(3, -1), "expectationPos")
        self.assertIsNone(secteur_dominant_xy(-1, 1))
        self.assertIsNone(secteur_dominant_xy(0, 0))

        self.assertEqual(projeter_noyau_affectif(-1, +1, 3, pi_a=1, pi_c=3), (-1, 3, 3))
        self.assertEqual(antagoniste_noyau(-1, 3, 3), (3, -1, 3))
        self.assertEqual(rayon_couronne(0), 0)
        self.assertEqual(rayon_couronne(1), 0)
        self.assertEqual(rayon_couronne(5), 8)
        self.assertEqual(repartir_rayon(0, 1, 5), (1, 1))
        self.assertFalse(est_valide_noyau_affectif(-1, 1, 0))


class TestMatriceMarkovEtAsymetrieP2Option3b(unittest.TestCase):
    def test_parite_exacte_avec_noyau_entier_lean(self) -> None:
        params = ParametresMoteur(
            rho=0.60, kappa=0.60, delta_a=0.15, delta_c=0.10,
            gamma_a=0.70, gamma_c=0.70, epsilon=0.15,
            q_pos_a=0.35, q_pos_c=0.35, chi=0.25, beta=0.0,
        )
        moteur = MoteurPredictifCartograffect(params)
        W = moteur.construire_noyau_entier(scale=100)
        T = moteur.construire_matrice_transition(gain_precision=1.0, niveau_z=2)

        somme_attendue = 4 * (100 ** 6)
        self.assertTrue(np.all(W.sum(axis=1) == somme_attendue))
        self.assertTrue(np.allclose(T, W / somme_attendue, atol=1e-12))
        self.assertTrue(np.allclose(T.sum(axis=1), 1.0, atol=1e-12))

    def test_loi_lyapunov_canonique_libre(self) -> None:
        p = 0.8
        moteur = MoteurPredictifCartograffect(ParametresMoteur.canonique_libre(p))
        T = moteur.construire_matrice_transition()
        V = [potentiel_lyapunov(n.a, n.c) for n in CATALOGUE_ETATS]

        for i in range(9):
            for j in range(9):
                if T[i, j] > 0.0:
                    self.assertLessEqual(V[j], V[i])

        eigs_sorted = np.sort(np.real(np.linalg.eigvals(T)))
        diag_sorted = np.sort(np.diag(T))
        self.assertTrue(np.allclose(eigs_sorted, diag_sorted, atol=1e-12))

        rapport = moteur.analyser_dynamique()
        self.assertTrue(rapport.convergence_veille_garantie)
        for n in CATALOGUE_ETATS:
            cle = f"{n.code} {n.couplage_croisement_ii}"
            self.assertAlmostEqual(rapport.temps_absorption_moyens[cle], V[n.index] / p, places=4)

    def test_asymetrie_p2_option_3b_charge_negative_uniquement(self) -> None:
        # 1. Noyau markovien 9x9 à bruit exogène nul (epsilon = 0, chi = 0.25 > 0) :
        #    seuls les 2 pôles en Charge négative (Peur, Tristesse) bifurquent vers les diagonales.
        p_3b = ParametresMoteur(
            rho=0.60, kappa=0.60, gamma_a=0.70, gamma_c=0.70,
            epsilon=0.0, q_pos_a=0.35, q_pos_c=0.35, chi=0.25,
        )
        W = MoteurPredictifCartograffect(p_3b).construire_noyau_entier(scale=100)

        idx_peur = INDEX_PAR_AC[(-1, 0)]
        idx_tristesse = INDEX_PAR_AC[(0, -1)]
        idx_courage = INDEX_PAR_AC[(+1, 0)]
        idx_joie = INDEX_PAR_AC[(0, +1)]
        idx_desir = INDEX_PAR_AC[(+1, +1)]
        idx_colere = INDEX_PAR_AC[(-1, +1)]
        idx_calme = INDEX_PAR_AC[(+1, -1)]
        idx_degout = INDEX_PAR_AC[(-1, -1)]

        # Peur (-2, 0, 2) -> Colère et Dégoût > 0
        self.assertGreater(int(W[idx_peur, idx_colere]), 0)
        self.assertGreater(int(W[idx_peur, idx_degout]), 0)
        # Tristesse (0, -2, 2) -> Calme et Dégoût > 0
        self.assertGreater(int(W[idx_tristesse, idx_calme]), 0)
        self.assertGreater(int(W[idx_tristesse, idx_degout]), 0)
        # Courage (2, 0, 2) et Joie (0, 2, 2) -> 0 auto-déstabilisation vers les diagonales à bruit nul
        self.assertEqual(int(W[idx_courage, idx_desir]), 0)
        self.assertEqual(int(W[idx_courage, idx_calme]), 0)
        self.assertEqual(int(W[idx_joie, idx_desir]), 0)
        self.assertEqual(int(W[idx_joie, idx_colere]), 0)

        # 2. Parité exacte sur le noyau inter-strates `noyau_profondeur_canonique_poids` (canonicalDepthWeight)
        self.assertGreater(
            noyau_profondeur_canonique_poids((-2, 0, 2), (-2, 2, 3)),
            noyau_profondeur_canonique_poids((-2, 0, 2), (-4, 0, 3)),
        )
        self.assertGreater(
            noyau_profondeur_canonique_poids((0, -2, 2), (2, -2, 3)),
            noyau_profondeur_canonique_poids((0, -2, 2), (0, -4, 3)),
        )
        self.assertEqual(noyau_profondeur_canonique_poids((2, 0, 2), (2, 2, 3)), 0)
        self.assertEqual(noyau_profondeur_canonique_poids((2, 0, 2), (2, -2, 3)), 0)
        self.assertEqual(noyau_profondeur_canonique_poids((0, 2, 2), (2, 2, 3)), 0)
        self.assertEqual(noyau_profondeur_canonique_poids((0, 2, 2), (-2, 2, 3)), 0)
        # Brisure explicite de l'équivariance dynamique sous l'antagoniste statique
        ant_p = antagoniste_noyau(-2, 0, 2)
        ant_q = antagoniste_noyau(-2, 2, 3)
        self.assertNotEqual(
            noyau_profondeur_canonique_poids((-2, 0, 2), (-2, 2, 3)),
            noyau_profondeur_canonique_poids(ant_p, ant_q),
        )

    def test_ergodicite_et_contre_exemples_eps_1(self) -> None:
        rep_ok = MoteurPredictifCartograffect(ParametresMoteur.homeostasique(epsilon=0.15)).analyser_dynamique()
        self.assertTrue(rep_ok.ergodique_global)
        self.assertEqual(rep_ok.rang_systeme_stationnaire, 9)
        self.assertEqual(rep_ok.nb_eigs_unitaires, 1)
        self.assertGreater(min(rep_ok.distribution_stationnaire.values()), 0.0)

        rep_eps1 = MoteurPredictifCartograffect(ParametresMoteur.homeostasique(epsilon=1.0)).analyser_dynamique()
        self.assertFalse(rep_eps1.ergodique_global)
        self.assertEqual(rep_eps1.indice_coherence_stationnaire, 0.0)

        p_sym_eps1 = ParametresMoteur(
            rho=0.50, kappa=0.50, delta_a=0.30, delta_c=0.30,
            gamma_a=0.70, gamma_c=0.70, epsilon=1.0, q_pos_a=0.35, q_pos_c=0.35, chi=0.25,
        )
        rep_sym_eps1 = MoteurPredictifCartograffect(p_sym_eps1).analyser_dynamique()
        self.assertTrue(rep_sym_eps1.ergodique_global)

        p_pass = ParametresMoteur(
            rho=0.50, kappa=0.50, delta_a=0.20, delta_c=0.20,
            gamma_a=0.50, gamma_c=0.50, epsilon=0.0, q_pos_a=0.0, q_pos_c=0.0, chi=0.0,
        )
        T_pass = MoteurPredictifCartograffect(p_pass).construire_matrice_transition()
        V_vec = np.array([potentiel_lyapunov(n.a, n.c) for n in CATALOGUE_ETATS], dtype=float)
        idx_peur = INDEX_PAR_AC[(-1, 0)]
        derive_peur = float(V_vec[idx_peur] - (T_pass[idx_peur] @ V_vec))
        self.assertAlmostEqual(derive_peur, 0.50 + 2 * 0.20, places=12)


class TestCircuitCirculaireEtMobilisation1A(unittest.TestCase):
    def test_point_fixe_veille_et_invariance_mobilisation_1a(self) -> None:
        circuit = CircuitCirculaireCartograffect()

        veille = EtatCircuitCirculaire.veille_basale()
        tr_v = circuit.executer_cycle_6_operations(veille, t=0)
        self.assertEqual(tr_v.coord_noyau_affectif, (0, 0, 0))
        self.assertEqual(tr_v.etat_suivant, veille)

        # Option 1A : deux états identiques sur (A, C, Z) mais d'amplitude de mobilisation allostatique distincte
        # projettent exactement sur la même coordonnée (X, Y, Z) sans constituer un canal spatial supplémentaire.
        base_kwargs = dict(
            subjectif_cache=EtatsCachesSubjectifs(ecart_modele=2, revisable=False, suspension_descendante=True),
            perceptif_cache=EtatsCachesPerceptifs(ecart_afferent=2, controlable=False),
            corps_env=EtatCorpsEnvironnement(perturbation_exogene=0),
            attention=InterfaceAttentionnelle(precision_allouee=2, seuil_engagement=1, profondeur_persistance=1, precision_a=1, precision_c=3),
        )
        etat_angoisse_mob_forte = EtatCircuitCirculaire(**base_kwargs, mobilisation_allostatique=0.92)
        etat_desespoir_mob_faible = EtatCircuitCirculaire(**base_kwargs, mobilisation_allostatique=0.12)

        tr_haut = circuit.executer_cycle_6_operations(etat_angoisse_mob_forte)
        tr_bas = circuit.executer_cycle_6_operations(etat_desespoir_mob_faible)
        self.assertEqual(tr_haut.coord_noyau_affectif, (-1, -3, 3))
        self.assertEqual(tr_bas.coord_noyau_affectif, (-1, -3, 3))
        p_haut = CircuitCirculaireCartograffect.vers_coordonnees_cartograffect(tr_haut)
        p_bas = CircuitCirculaireCartograffect.vers_coordonnees_cartograffect(tr_bas)
        self.assertEqual(p_haut["coordonnees_noyau"], p_bas["coordonnees_noyau"])
        self.assertAlmostEqual(p_haut["mobilisation_allostatique"], 0.92)
        self.assertAlmostEqual(p_bas["mobilisation_allostatique"], 0.12)

        with self.assertRaises(ValueError):
            EtatCircuitCirculaire(**base_kwargs, mobilisation_allostatique=-0.1)


class TestLoiUnifieeEtPasAPasOption2a(unittest.TestCase):
    def test_z_max_5_par_defaut_et_pas_a_pas_strict_2a(self) -> None:
        sim = SimulateurUnifieCartograffect()
        self.assertEqual(sim.params_loi.z_max, 5)

        e = EtatLoiUnifiee(ac=(-1, -1), r_accumulateur=0.0, z_strate=0, rho_hat=0.5, kappa_hat=0.5)
        traces = sim.simuler_sequence(e, [(-1, -1)] * 40, maj_efficacites=False)
        for tr in traces:
            self.assertLessEqual(tr.r_suivant, sim.params_loi.borne_accumulateur + 1e-12)
            self.assertTrue(est_valide_noyau_affectif(*tr.coord_noyau_suivante))
            self.assertTrue(est_transition_verticale_valide_2a(tr.z_precedent, tr.z_suivant))
        self.assertEqual(traces[-1].z_suivant, 5)

        # Court-circuit descendant unique 2 -> 0 (sans passage par Surprise Z = 1)
        self.assertEqual(mettre_a_jour_strate_r5(2, 0.0), 0)
        self.assertEqual(mettre_a_jour_strate_r5(1, 0.0), 0)
        self.assertEqual(mettre_a_jour_strate_r5(3, 0.0), 2)
        self.assertTrue(est_transition_verticale_valide_2a(2, 0))
        self.assertFalse(est_transition_verticale_valide_2a(2, 1))
        self.assertFalse(est_transition_verticale_valide_2a(0, 5))
        self.assertFalse(est_transition_verticale_valide_2a(5, 2))

    def test_assemblage_reponses_isolees_rejette_sauts_directs_2a(self) -> None:
        with self.assertRaises(ValueError):
            DomainePossiblesAttentionnel(0, 0, 0)
        # Saut direct 0 -> 5 ou 1 -> 5 interdit par Option 2a
        with self.assertRaises(ValueError):
            assembler_reponses_isolees(
                ReponseIsoleeCircuit("A", -1),
                ReponseIsoleeCircuit("C", +1),
                z_precedent=0,
                z_cible=5,
            )
        with self.assertRaises(ValueError):
            assembler_reponses_isolees(
                ReponseIsoleeCircuit("A", -1),
                ReponseIsoleeCircuit("C", +1),
                z_precedent=2,
                z_cible=1,
            )

        # Cascade séquentielle rapide 0 -> 1 -> 2 -> 3 -> 4 -> 5 autorisée pas-à-pas
        z_prev = 0
        for z_step in (1, 2, 3, 4, 5):
            asm = assembler_reponses_isolees(
                ReponseIsoleeCircuit("A", -1),
                ReponseIsoleeCircuit("C", +1),
                z_precedent=z_prev,
                z_cible=z_step,
                pi_a=1,
                pi_c=3,
            )
            self.assertEqual(asm.z_courant, z_step)
            payload = asm.vers_export_octaedrique()
            self.assertTrue(payload["valide_noyau_affectif"])
            self.assertTrue(payload["transition_2a_valide"])
            self.assertIn("in R_+^2", payload["typage_bayesien_v3"])
            z_prev = z_step

    def test_reduction_information_et_diagnostic_ruptures(self) -> None:
        h_p, h_r, dh = calculer_reduction_information([1.0 / 9.0] * 9)
        self.assertAlmostEqual(h_p, np.log2(9.0), places=10)
        self.assertEqual(h_r, 0.0)
        self.assertAlmostEqual(dh, np.log2(9.0), places=10)
        self.assertEqual(entropie_shannon_bits([1.0, 0.0, 0.0]), 0.0)

        diag_sain = MoteurPredictifCartograffect(
            ParametresMoteur.homeostasique(epsilon=0.05)
        ).diagnostiquer_ruptures_ergodicite()
        self.assertIsInstance(diag_sain, DiagnosticRupturesErgodicite)
        self.assertTrue(diag_sain.est_ergodique_sain)


class TestContingencesRollsZ2(unittest.TestCase):
    def test_bijection_rolls_2x2_antagonisme_et_borne_z2(self) -> None:
        # 1. Bijection exacte 2x2 de Rolls (2014) sur les 4 diagonales de Z = 2
        attendus = {
            (1, 1): ("Rew+", "S+", "reward", "delivery", "favorable", "Désir"),
            (-1, 1): ("Rew-", "¬S+", "reward", "omission", "aversive", "Colère"),
            (-1, -1): ("Pun+", "S-", "punishment", "delivery", "aversive", "Dégoût"),
            (1, -1): ("Pun-", "¬S-", "punishment", "omission", "favorable", "Calme"),
        }
        vues = set()
        for (x, y), (code, sym, cls, op, issue, proto) in attendus.items():
            reg = contingence_diagonale_z2(x, y, 2)
            assert reg is not None
            self.assertEqual(reg.code, code)
            self.assertEqual(reg.symbole_rolls, sym)
            self.assertEqual(reg.classe_stimulus, cls)
            self.assertEqual(reg.operation, op)
            self.assertEqual(reg.issue_adaptative, issue)
            self.assertEqual(reg.prototype_z2, proto)
            self.assertEqual(reg.coordonnee_z2, (x, y, 2))
            self.assertEqual(ContingenceRollsZ2.depuis_paire(cls, op), reg)
            vues.add(reg.code)
        self.assertEqual(len(vues), 4)

        # 2. Symétrie d'antagonisme exacte : Rew+ <-> Pun+ (Désir <-> Dégoût) et Rew- <-> Pun- (Colère <-> Calme)
        desir = contingence_diagonale_z2(1, 1, 2)
        degout = contingence_diagonale_z2(-1, -1, 2)
        colere = contingence_diagonale_z2(-1, 1, 2)
        calme = contingence_diagonale_z2(1, -1, 2)
        assert desir is not None and degout is not None and colere is not None and calme is not None
        self.assertEqual(desir.antagoniste, degout)
        self.assertEqual(degout.antagoniste, desir)
        self.assertEqual(colere.antagoniste, calme)
        self.assertEqual(calme.antagoniste, colere)
        for (x, y) in attendus:
            reg = contingence_diagonale_z2(x, y, 2)
            ant_reg = contingence_diagonale_z2(*antagoniste_noyau(x, y, 2))
            assert reg is not None and ant_reg is not None
            self.assertEqual(ant_reg, reg.antagoniste)
            self.assertNotEqual(ant_reg.classe_stimulus, reg.classe_stimulus)
            self.assertNotEqual(ant_reg.issue_adaptative, reg.issue_adaptative)
            self.assertEqual(ant_reg.operation, reg.operation)

        # 3. Pôles axiaux et centre pré-contingents, et aucun relèvement universel sur Z != 2 (Z = 3..7)
        for pt_axial in ((0, 0, 2), (2, 0, 2), (-2, 0, 2), (0, 2, 2), (0, -2, 2)):
            self.assertIsNone(contingence_diagonale_z2(*pt_axial))
        for a in ORDRE_ATTENTE:
            for c in ORDRE_CONTROLE:
                expected_z2 = contingence_couplage_z2(a, c)
                for pa, pc in ((1, 1), (1, 3), (3, 1)):
                    pt2 = projeter_noyau_affectif(a, c, 2, pi_a=pa, pi_c=pc, suspension_descendante=True)
                    self.assertEqual(contingence_diagonale_z2(*pt2), expected_z2)
                    for z_hors in (0, 1, 3, 4, 5, 6, 7):
                        ptz = projeter_noyau_affectif(a, c, z_hors, pi_a=pa, pi_c=pc, suspension_descendante=True)
                        self.assertIsNone(contingence_diagonale_z2(*ptz))


class TestPariteV31Lots(unittest.TestCase):
    def test_p2_synchrone_borne_et_asynchrone_inconditionnel_3b_et_primitivite(self) -> None:
        idx_peur = INDEX_PAR_AC[(-1, 0)]
        idx_tris = INDEX_PAR_AC[(0, -1)]
        idx_cour = INDEX_PAR_AC[(+1, 0)]
        idx_joie = INDEX_PAR_AC[(0, +1)]
        idx_col = INDEX_PAR_AC[(-1, +1)]
        idx_deg = INDEX_PAR_AC[(-1, -1)]
        idx_des = INDEX_PAR_AC[(+1, +1)]
        idx_cal = INDEX_PAR_AC[(+1, -1)]

        # Hors borne (rho = 0.80, beta = 0.0), le noyau synchrone inverse P2
        p_inv = ParametresMoteur(
            rho=0.80, kappa=0.80, delta_a=0.0, delta_c=0.0,
            gamma_a=0.70, gamma_c=0.70, epsilon=0.15,
            q_pos_a=0.35, q_pos_c=0.35, chi=0.25, beta=0.0,
        )
        W_inv = MoteurPredictifCartograffect(p_inv).construire_noyau_entier(scale=100)
        self.assertLess(int(W_inv[idx_peur, idx_col]), int(W_inv[idx_peur, idx_des]))

        # Sous borne 2*rho + delta_a < 1, le noyau synchrone satisfait P2 (d1=2 > d1=4)
        p_sync = ParametresMoteur(
            rho=0.40, kappa=0.40, delta_a=0.0, delta_c=0.0,
            gamma_a=0.30, gamma_c=0.30, epsilon=0.10,
            q_pos_a=0.50, q_pos_c=0.50, chi=0.25, beta=0.0,
        )
        W_sync = MoteurPredictifCartograffect(p_sync).construire_noyau_entier(scale=100)
        self.assertGreater(int(W_sync[idx_peur, idx_col]), int(W_sync[idx_peur, idx_des]))
        self.assertGreater(int(W_sync[idx_peur, idx_deg]), int(W_sync[idx_peur, idx_cal]))
        self.assertGreater(int(W_sync[idx_tris, idx_cal]), int(W_sync[idx_tris, idx_des]))
        self.assertGreater(int(W_sync[idx_tris, idx_deg]), int(W_sync[idx_tris, idx_col]))
        # Primitivité W^3 > 0 (synchrone)
        T_sync = MoteurPredictifCartograffect(p_sync).construire_matrice_transition()
        self.assertGreater(float(np.min(np.linalg.matrix_power(T_sync, 3))), 0.0)

        # Noyau asynchrone (Glauber mono-axe) : P2 inconditionnel même à rho = 0.80
        W_async = MoteurPredictifCartograffect(p_inv).construire_noyau_entier_asynchrone(scale=100)
        self.assertTrue(np.all(W_async.sum(axis=1) == 4 * (100 ** 3)))
        self.assertEqual(int(W_async[idx_peur, idx_des]), 0)
        self.assertEqual(int(W_async[idx_peur, idx_cal]), 0)
        self.assertGreater(int(W_async[idx_peur, idx_col] + W_async[idx_peur, idx_deg]), 0)
        self.assertEqual(int(W_async[idx_tris, idx_des]), 0)
        self.assertEqual(int(W_async[idx_tris, idx_col]), 0)
        self.assertGreater(int(W_async[idx_tris, idx_cal] + W_async[idx_tris, idx_deg]), 0)
        # Asymétrie Charge/Décharge Option 3b pour epsilon > 0
        self.assertGreater(
            int(W_async[idx_peur, idx_col] + W_async[idx_peur, idx_deg]),
            int(W_async[idx_cour, idx_des] + W_async[idx_cour, idx_cal]),
        )
        self.assertGreater(
            int(W_async[idx_tris, idx_cal] + W_async[idx_tris, idx_deg]),
            int(W_async[idx_joie, idx_des] + W_async[idx_joie, idx_col]),
        )
        # Primitivité T_async^4 > 0
        T_async = MoteurPredictifCartograffect(p_inv).construire_matrice_transition_asynchrone()
        self.assertTrue(np.allclose(T_async.sum(axis=1), 1.0, atol=1e-12))
        self.assertGreater(float(np.min(np.linalg.matrix_power(T_async, 4))), 0.0)

        # À epsilon = 0, Courage/Joie ont 0 transition diagonale
        p_eps0 = ParametresMoteur(
            rho=0.80, kappa=0.80, delta_a=0.0, delta_c=0.0,
            gamma_a=0.70, gamma_c=0.70, epsilon=0.0,
            q_pos_a=0.35, q_pos_c=0.35, chi=0.25, beta=0.0,
        )
        W_a0 = MoteurPredictifCartograffect(p_eps0).construire_noyau_entier_asynchrone(scale=100)
        for dst in (idx_des, idx_cal, idx_col, idx_deg):
            self.assertEqual(int(W_a0[idx_cour, dst]), 0)
            self.assertEqual(int(W_a0[idx_joie, dst]), 0)
        self.assertGreater(int(W_a0[idx_peur, idx_col] + W_a0[idx_peur, idx_deg]), 0)

    def test_p3_signe_mod_reflexif_et_ergodicite_gamma_a_zero(self) -> None:
        # P3 : plus Z est profond, plus rho_eff diminue (inertie de révision accrue)
        p_p3 = ParametresMoteur(
            rho=0.50, kappa=0.50, delta_a=0.0, delta_c=0.0,
            gamma_a=0.70, gamma_c=0.70, epsilon=0.10,
            q_pos_a=0.35, q_pos_c=0.35, chi=0.25, feedback_reflexive=0.5,
        )
        m = MoteurPredictifCartograffect(p_p3)
        T2 = m.construire_matrice_transition(niveau_z=2)
        T5 = m.construire_matrice_transition(niveau_z=5)
        idx_peur = INDEX_PAR_AC[(-1, 0)]
        idx_cour = INDEX_PAR_AC[(+1, 0)]
        self.assertLess(T5[idx_peur, idx_cour], T2[idx_peur, idx_cour])

        # Ergodicité à gamma_a = 0 : delta_a = 0 non-ergodique vs delta_a > 0 ergodique
        p_trap = ParametresMoteur(
            rho=0.50, kappa=0.50, delta_a=0.0, delta_c=0.10,
            gamma_a=0.0, gamma_c=0.70, epsilon=0.15,
            q_pos_a=0.35, q_pos_c=0.35, chi=0.25,
        )
        rep_trap = MoteurPredictifCartograffect(p_trap).analyser_dynamique()
        self.assertFalse(rep_trap.ergodique_global)

        p_ok = ParametresMoteur(
            rho=0.50, kappa=0.50, delta_a=0.10, delta_c=0.10,
            gamma_a=0.0, gamma_c=0.70, epsilon=0.15,
            q_pos_a=0.35, q_pos_c=0.35, chi=0.25,
        )
        rep_ok = MoteurPredictifCartograffect(p_ok).analyser_dynamique()
        self.assertTrue(rep_ok.ergodique_global)
        self.assertGreater(min(rep_ok.distribution_stationnaire.values()), 0.0)

    def test_parite_alpha_rationnel_seuils_3a_et_circuit_option_2a(self) -> None:
        # Parité bit-à-bit avec Lean `UnifiedDynamicsParams.default` (alphaCharge = 25, thetaUp/Down)
        self.assertEqual(SEUILS_MONTEE_DEFAUT[:6], (0.6, 0.8, 1.0, 1.2, 1.4, 1.6))
        self.assertEqual(SEUILS_DESCENTE_DEFAUT[:6], (0.3, 0.5, 0.7, 0.9, 1.1, 1.3))
        pa, pc = partage_precision_rationnel(10, 90, -1, +1)
        self.assertEqual((pa, pc), (239, 761))
        self.assertEqual(pa + pc, 1000)
        self.assertEqual(repartir_rayon(1, pa, pc), (1, 3))
        # Double Charge (-1, -1) annule alpha
        self.assertEqual(
            partage_precision_rationnel(40, 60, -1, -1, alpha_charge=25),
            partage_precision_rationnel(40, 60, -1, -1, alpha_charge=0),
        )

        # Descente Option 2a sur CircuitCirculaireCartograffect depuis Z = 4 (périphérie)
        circuit = CircuitCirculaireCartograffect()
        etat = EtatCircuitCirculaire(
            subjectif_cache=EtatsCachesSubjectifs(ecart_modele=1, revisable=True, suspension_descendante=True),
            perceptif_cache=EtatsCachesPerceptifs(ecart_afferent=1, controlable=True),
            corps_env=EtatCorpsEnvironnement(perturbation_exogene=0),
            attention=InterfaceAttentionnelle(precision_allouee=2, seuil_engagement=1, profondeur_persistance=2, precision_a=1, precision_c=1),
        )
        z_seq = []
        for t in range(5):
            tr = circuit.executer_cycle_6_operations(etat, t=t)
            z_seq.append(tr.coord_noyau_affectif[2])
            etat = tr.etat_suivant
        z_seq.append(circuit.op3_croisement_i_perceptible(etat)[1][2])
        # (4 périphérie) -> (4 centre) -> (3 centre) -> (2 centre) -> (0 Veille) -> (0 Veille)
        self.assertEqual(z_seq, [4, 4, 3, 2, 0, 0])
        for z0, z1 in zip(z_seq, z_seq[1:]):
            self.assertTrue(est_transition_verticale_valide_2a(z0, z1))


if __name__ == "__main__":
    unittest.main()
