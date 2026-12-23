# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests unitaires dédiés à la cinétique allostatique bi-échelle Option A2-β (v3.1.0),
vérifiant la parité entière exacte avec `Cartograffect/AllostaticKinetics.lean`.
"""

import unittest

from cartograffect_predictive_engine import (
    CinetiqueAllostatique,
    EtatCinetiqueAllostatique,
    ParametresCinetiqueAllostatique,
    antagoniste_noyau,
)


class TestCinetiqueAllostatiqueA2Beta(unittest.TestCase):
    def setUp(self) -> None:
        self.cin = CinetiqueAllostatique()

    def test_invariance_spatiale_et_antagoniste(self) -> None:
        e_repos = EtatCinetiqueAllostatique((0, 0, 0), (0, 0), 0, 0)
        e_fatigue = EtatCinetiqueAllostatique((-1, -3, 3), (-1, -1), 0, 2000)
        s1 = self.cin.pas_cinetique(e_repos, (-1, -3, 3), (-1, -1), pi_eps=10)
        s2 = self.cin.pas_cinetique(e_fatigue, (-1, -3, 3), (-1, -1), pi_eps=1)
        self.assertEqual(s1.coord_noyau, (-1, -3, 3))
        self.assertEqual(s2.coord_noyau, (-1, -3, 3))
        self.assertEqual(antagoniste_noyau(*s1.coord_noyau), antagoniste_noyau(*s2.coord_noyau))
        self.assertEqual(antagoniste_noyau(*s1.coord_noyau), (3, 1, 3))

    def test_dissociation_crise_aigue_vs_epuisement_parite_lean(self) -> None:
        # Témoin exact de `acute_vs_cumulated_dissociation` dans AllostaticKinetics.lean
        m_aigue = self.cin.mobilisation_aigue((0, 0, 0), (-1, -3, 3), (-1, -1), pi_eps=10)
        l_aigue = self.cin.prochaine_charge_allostatique(0, (0, 0, 0), (-1, -3, 3), (0, 0), (-1, -1), pi_eps=10)
        m_epuise = self.cin.mobilisation_aigue((-1, -3, 3), (-1, -3, 3), (-1, -1), pi_eps=1)
        l_epuise = self.cin.prochaine_charge_allostatique(2000, (-1, -3, 3), (-1, -3, 3), (-1, -1), (-1, -1), pi_eps=1)

        self.assertEqual(m_aigue, 120)
        self.assertEqual(l_aigue, 120)
        self.assertEqual(m_epuise, 2)
        self.assertEqual(l_epuise, 1602)
        self.assertGreater(m_aigue, m_epuise)
        self.assertLess(l_aigue, l_epuise)

    def test_borne_superieure_exacte_saturee(self) -> None:
        l_max = self.cin.params.borne_charge_allostatique
        self.assertEqual(l_max, 5000)
        etat = EtatCinetiqueAllostatique((0, 0, 0), (0, 0), 0, l_max)
        for _ in range(200):
            etat = self.cin.pas_cinetique(etat, (-1, -7, 5), (-1, -1), pi_eps=500)
            self.assertLessEqual(etat.charge_allostatique_cumulee, l_max)
        self.assertEqual(etat.charge_allostatique_cumulee, l_max)

    def test_recuperation_veille_strictement_decroissante_et_inertie(self) -> None:
        self.assertEqual(self.cin.mobilisation_aigue((0, 0, 0), (0, 0, 0), (0, 0), pi_eps=100), 0)
        self.assertEqual(self.cin.pas_recuperation_veille(0), 0)

        def steps_to_zero(l0: int) -> int:
            val = l0
            steps = 0
            while val > 0:
                nxt = self.cin.pas_recuperation_veille(val)
                self.assertLess(nxt, val)
                val = nxt
                steps += 1
            return steps

        t_faible = steps_to_zero(120)
        t_eleve = steps_to_zero(1602)
        self.assertGreater(t_faible, 0)
        self.assertGreater(t_eleve, t_faible)
        self.assertLessEqual(t_eleve, 1602)

    def test_resolution_active_bat_extinction_passive_sur_charge(self) -> None:
        l_act = self.cin.prochaine_charge_allostatique(
            1000, (-2, 0, 2), (2, 0, 2), (-1, 0), (+1, 0), pi_eps=2
        )
        l_pass = self.cin.prochaine_charge_allostatique(
            1000, (-2, 0, 2), (2, 0, 2), (-1, 0), (0, 0), pi_eps=2
        )
        self.assertLess(l_act, l_pass)
        self.assertEqual(l_pass - l_act, self.cin.params.eta_rec)

    def test_validation_parametres_et_coordonnees(self) -> None:
        with self.assertRaises(ValueError):
            ParametresCinetiqueAllostatique(half_scale=0)
        with self.assertRaises(ValueError):
            ParametresCinetiqueAllostatique(half_scale=500, lambda_l=1000)
        with self.assertRaises(ValueError):
            ParametresCinetiqueAllostatique(half_scale=500, lambda_l=0)
        with self.assertRaises(ValueError):
            ParametresCinetiqueAllostatique(m_max=0)
        with self.assertRaises(ValueError):
            ParametresCinetiqueAllostatique(eta_rec=0)
        with self.assertRaises(ValueError):
            self.cin.pas_cinetique(EtatCinetiqueAllostatique(), (1, 1, 1), (1, 1), pi_eps=1)


if __name__ == "__main__":
    unittest.main()
