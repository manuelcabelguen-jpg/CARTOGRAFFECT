# Simulation générative de normothymie — 4 profils contrastés (Micro-passe N2)

> **Statut épistémique & avertissement heuristique :** Avertissement heuristique : ces indicateurs opérationnalisent la flexibilité dynamique sur la géométrie L1 de la Base 86 à titre purement descriptif et exploratoire ; ils ne constituent pas un instrument diagnostique ni une classification nosographique clinique. Toutes les trajectoires sont générées *in silico* sur le graphe exact des 86 états de `CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx` (aucune donnée clinique humaine, aucun score diagnostique).

## 1. Paramètres de simulation et invariants géométriques

- **Graine reproductible (`seed`)** : `42`
- **Volume simulé** : `200` trajectoires × `100` pas par profil = `80000` pas totaux
- **Validité géométrique `L1` (`0 <= Z <= 5`)** : `100.0%`
- **IC 95 % de cohorte** : bootstrap sur les médianes (`2000` rééchantillonnages)

## 2. Tableau comparatif des 5 indicateurs normothymiques (médianes et IC 95 %)

| Indicateur (métrique) | Profil A (Normothymie) | Profil B (Accumul. dépressive) | Profil C (Effraction anxieuse) | Profil D (Biais axial) | Kruskal-Wallis H (p) |
|---|---|---|---|---|---|
| 1. Dérive L1 à l'origine `d_origin` | 0.166 [0.151, 0.189] | 0.901 [0.886, 0.915] | 0.526 [0.486, 0.547] | 0.560 [0.520, 0.640] | H = 503.9 (p = 6.89e-109) |
| 1b. Barycentre `mean_X_norm` | -0.026 [-0.049, -0.013] | -0.326 [-0.335, -0.310] | -0.379 [-0.404, -0.348] | -0.010 [-0.020, -0.005] | — |
| 1c. Barycentre `mean_Y_norm` | -0.033 [-0.050, -0.018] | -0.563 [-0.581, -0.539] | 0.006 [-0.012, 0.036] | -0.013 [-0.039, -0.006] | — |
| 2. Entropie quadrantale `H_quad` | 0.865 [0.854, 0.884] | 0.215 [0.176, 0.249] | 0.723 [0.699, 0.740] | 0.000 [0.000, 0.272] | H = 554.1 (p = 9.19e-120) |
| 2b. Fréquence `Q2 (X-,Y+)` | 0.250 [0.223, 0.269] | 0.016 [0.011, 0.033] | 0.446 [0.400, 0.471] | 0.000 [0.000, 0.000] | H = 321.2 (p = 2.61e-69) |
| 2c. Fréquence `Q3 (X-,Y-)` | 0.272 [0.227, 0.316] | 0.917 [0.906, 0.935] | 0.335 [0.312, 0.364] | 0.000 [0.000, 0.226] | H = 335.5 (p = 2.10e-72) |
| 2d. Transitions `Q2 ↔ Q4` | 0.316 [0.286, 0.333] | 0.000 [0.000, 0.000] | 0.149 [0.129, 0.158] | 0.000 [0.000, 0.000] | H = 383.6 (p = 7.88e-83) |
| 2e. Bascules `Y → X` | 0.190 [0.169, 0.209] | 0.025 [0.018, 0.028] | 0.130 [0.115, 0.143] | 0.000 [0.000, 0.000] | H = 505.6 (p = 2.88e-109) |
| 3. Dissipation `tau_dissipation` (pas) | 13.50 [12.00, 14.50] | 93.00 [93.00, 94.00] | 94.00 [94.00, 95.00] | 30.75 [27.00, 35.00] | H = 587.3 (p = 5.70e-127) |
| 3b. Taux résorption complète | 0.800 [0.800, 0.800] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.500 [0.500, 0.500] | H = 566.8 (p = 1.62e-122) |
| 4. Autocorrélation `r1_Z` | 0.897 [0.888, 0.902] | 0.978 [0.976, 0.979] | 0.882 [0.871, 0.900] | 0.918 [0.902, 0.928] | — |
| 4b. Séjour strate `Z=3` (pas) | 2.12 [2.00, 2.25] | 1.50 [1.00, 2.00] | 1.00 [1.00, 1.17] | 8.00 [7.00, 8.58] | — |
| 4c. Séjour strate `Z=4` (pas) | 2.85 [2.57, 3.00] | 1.75 [1.50, 2.00] | 2.80 [2.60, 3.00] | 9.00 [6.00, 10.25] | — |
| 4d. Séjour strate `Z=5` (`inertia_Z5`) | 7.67 [7.00, 8.00] | 87.00 [85.00, 88.00] | 14.83 [13.67, 18.25] | 0.00 [0.00, 3.50] | H = 458.0 (p = 5.97e-99) |
| 4e. Taux verrouillage `Z=5` | 0.120 [0.110, 0.130] | 0.870 [0.855, 0.880] | 0.520 [0.480, 0.580] | 0.000 [0.000, 0.030] | H = 568.8 (p = 5.95e-123) |
| 5. Résidence axiale médiane (pas) | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 12.25 [11.00, 14.00] | H = 696.1 (p = 1.47e-150) |
| 5b. Indice `axial_instability_index` | 1.829 [1.654, 2.039] | 3.944 [3.333, 5.400] | 1.107 [0.934, 1.286] | 0.025 [0.015, 0.027] | H = 503.3 (p = 8.98e-109) |

## 3. Séparation statistique par rapport au Profil A (Mann-Whitney U bilatéral)

| Métrique clé | Profil B vs A (p, r_rb) | Profil C vs A (p, r_rb) | Profil D vs A (p, r_rb) |
|---|---|---|---|
| `d_origin` | p = 4.43e-66 (r = -0.993) | p = 9.32e-50 (r = -0.857) | p = 3.34e-34 (r = -0.705) |
| `H_quad` | p = 4.37e-63 (r = +0.969) | p = 4.97e-19 (r = +0.515) | p = 1.48e-63 (r = +0.962) |
| `tau_dissipation` | p = 2.97e-67 (r = -1.000) | p = 4.11e-67 (r = -0.999) | p = 1.62e-23 (r = -0.578) |
| `inertia_Z5` | p = 8.32e-67 (r = -0.998) | p = 2.07e-27 (r = -0.627) | p = 4.64e-05 (r = +0.233) |
| `axial_instability_index` | p = 5.77e-11 (r = -0.379) | p = 5.07e-08 (r = +0.315) | p = 6.08e-67 (r = +0.999) |
| `median_residence_axial` | p = 0.9943 (r = +0.000) | p = 0.0570 (r = -0.030) | p = 4.76e-76 (r = -1.000) |
| `freq_Q2` | p = 3.94e-43 (r = +0.792) | p = 4.05e-24 (r = -0.586) | p = 6.87e-13 (r = +0.407) |
| `freq_Q3` | p = 1.64e-62 (r = -0.965) | p = 0.0014 (r = -0.184) | p = 0.0011 (r = +0.186) |

## 4. Bassins Base 86 les plus fréquentés par profil

- **Profil A — Normothymie de référence** : Point de Veille `(0,0,0)` (12.7%), Anticipation `(0,0,2)` (12.2%), Surprise `(0,0,1)` (6.3%), Émoi `(0,0,3)` (5.0%), Réserve `(0,0,4)` (4.5%), Recul `(0,0,5)` (4.4%).
- **Profil B — Profil dépressif simulé (accumulation allostatique)** : Pessimisme `(-2,-6,5)` (19.8%), Fermeture `(-3,-5,5)` (19.2%), Désespoir `(-1,-7,5)` (13.6%), Désintérêt `(-4,-4,5)` (11.6%), Vulnérabilité `(-7,-1,5)` (3.4%), Désengagement `(-5,-3,5)` (3.4%).
- **Profil C — Profil anxieux / post-traumatique simulé (effraction)** : Impatience `(-7,1,5)` (7.9%), Vulnérabilité `(-7,-1,5)` (7.6%), Insécurité `(-6,2,5)` (5.1%), Méfiance `(-8,0,5)` (4.5%), Recul `(0,0,5)` (4.2%), Inquiétude `(-5,3,5)` (4.2%).
- **Profil D — Biais attentionnel / verrouillage d'un gradient** : Peur `(-2,0,2)` (12.2%), Tristesse `(0,-2,2)` (11.2%), Point de Veille `(0,0,0)` (7.7%), Langueur `(0,-6,4)` (7.1%), Anticipation `(0,0,2)` (6.7%), Crainte `(-4,0,3)` (6.5%).

## 5. Synthèse descriptive (sans inférence diagnostique)

- **Profil A (Normothymie)** : vérifie le gradient hiérarchique sans verrouillage (`sejour_Z3` = 2.12 < `sejour_Z4` = 2.85 < `sejour_Z5` = 7.67, taux verrouillage Z5 = 0.120), une entropie quadrantale élevée et une dissipation allostatique rapide vers `(0, 0, 0)`.
- **Profil B (Accumulation lente)** : présente la dérive Q3 en Z=5 la plus marquée, une inertie Z=5 massive et un allongement sévère de `tau_dissipation`.
- **Profil C (Effraction)** : se distingue par les percussions directes vers Z=5, une reconfiguration Q2 dominante en Z=3–4 et un faible taux de résorption complète vers `(0, 0, 0)`.
- **Profil D (Verrouillage d'un gradient)** : montre une résidence axiale médiane prolongée et un effondrement de `axial_instability_index` (affaiblissement de `P(axiale -> diagonale)`).

Figure associée : `reports/figures/simulation_normothymie_4profils.png`.
