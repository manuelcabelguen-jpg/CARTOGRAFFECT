# Validation convergente & discriminante NRC-VAD — Base 86 (Micro-Passe V1)

## 1. Gouvernance, invariants et assertions d'entrée

- **Géométrie** : coordonnées canoniques pures `(X, Y, Z)` sur losanges L1 (`R = |X| + |Y| = 2Z - 2` sur la périphérie, `R = 0` au centre).
- **Sanctuarisation du noyau canonique `Z <= 2`** : `nb_satellites_Z02 = 0` (strictement 0 satellite en `Z <= 2`).
- **Ancres canoniques (`ANCRE_86`)** : `86` (`Z <= 2` : `11` dont `Z=0:1, Z=1:1, Z=2:9` ; `Z ∈ {3,4,5}` : `75` dont `Z=3:17, Z=4:25, Z=5:33`).
- **Effectifs actifs totaux** : `n_actifs_total = 582` (`Z0=1, Z1=1, Z2=9, Z3=163, Z4=242, Z5=166` ; `ANCRE_86=86`, `COMPLEMENT_Z05=376`, `RAPATRIE_Z67=120`).
- **Couverture psychométrique globale** : `n_nrc_vad_total = 418`, `n_fancat_total = 60`, `union VAD/FANCat = 419`, `double couverture = 59` (périphérie `n = 528` : `NRC-VAD = 381`, `FANCat = 59`).
- **Concordance Excel ↔ visualiseur** : `True` (écarts : `0`).

## 2. Synthèse comparative H1, H2, H3 et validité discriminante de Z (IC 95 % bootstrap, 2 000 tirages, seed = 42)

| Sous-échantillon | n (X≠0) | H1: ρ(X,V) [IC95%] | H1: OLS R² (V~X+Y) | H1: d(X+ vs X−) | H1: Concord. signe | H2: ρ(Y,A) [IC95%] | H2: ρ(D_comp,A) [IC95%] | H2: KW H (A) | H2: d(Y+ vs Y−) | H3: ρ(D_cong,D) [IC95%] | H3: OLS R² (D~X+Y) | Discr: ρ(Z,|V|) (p) |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|---|
| **S1** | 381 (360) | +0.663 [+0.612, +0.710] | 0.567 | 3.32 | 92.5% | +0.428 [+0.348, +0.510] | +0.447 [+0.363, +0.529] | 82.7 | 1.08 | +0.636 [+0.564, +0.699] | 0.391 | +0.089 (0.0820) |
| **S1b** | 373 (354) | +0.661 [+0.606, +0.707] | 0.565 | 3.28 | 92.4% | +0.423 [+0.339, +0.501] | +0.440 [+0.354, +0.530] | 80.1 | 1.06 | +0.630 [+0.556, +0.695] | 0.385 | +0.110 (0.0338) |
| **S2** | 73 (66) | +0.747 [+0.649, +0.812] | 0.673 | 6.02 | 100.0% | +0.426 [+0.215, +0.603] | +0.493 [+0.287, +0.660] | 11.1 | 0.85 | +0.748 [+0.613, +0.843] | 0.599 | -0.065 (0.5854) |
| **S3** | 210 (205) | +0.645 [+0.567, +0.711] | 0.500 | 2.55 | 87.3% | +0.315 [+0.187, +0.432] | +0.396 [+0.266, +0.514] | 42.6 | 0.79 | +0.570 [+0.466, +0.665] | 0.288 | +0.087 (0.2099) |
| **S4** | 98 (89) | +0.554 [+0.354, +0.699] | 0.688 | 6.65 | 98.9% | +0.573 [+0.417, +0.693] | +0.495 [+0.335, +0.635] | 37.9 | 1.93 | +0.680 [+0.553, +0.775] | 0.492 | +0.168 (0.0992) |
| **S4_override_false** | 75 (66) | +0.637 [+0.452, +0.749] | 0.716 | 6.14 | 98.5% | +0.654 [+0.498, +0.758] | +0.533 [+0.352, +0.677] | 35.4 | 2.36 | +0.719 [+0.580, +0.811] | 0.557 | +0.150 (0.2003) |
| **S4_override_true** | 23 (23) | +0.233 [-0.281, +0.677] | 0.583 | 8.80 | 100.0% | +0.273 [-0.139, +0.640] | +0.249 [-0.230, +0.659] | 5.0 | 0.85 | +0.461 [+0.084, +0.750] | 0.219 | +0.178 (0.4165) |

### Détails OLS et validité discriminante sur S1 (`Z ∈ {2..5}`, n = 381) et S1b (`Z ∈ {3..5}`, n = 373)

- **OLS Valence (`nrc_valence ~ X_norm + Y_norm`, S1)** : $R^2 = 0.5669$, $R^2_{\text{adj}} = 0.5646$, $\beta_X = +0.8691$ ($p = 4.50e-70$), $\beta_Y = +0.0942$ ($p = 0.0225$).
- **OLS Arousal (`nrc_arousal ~ X_norm + Y_norm`, S1)** : $R^2 = 0.2343$, $R^2_{\text{adj}} = 0.2302$, $\beta_X = -0.1694$ ($p = 4.57e-05$), $\beta_Y = +0.4282$ ($p = 5.81e-21$).
- **Gradient cinétique Arousal sur S1** : `Y+` ($n=189$, $\mu=+0.362$) > `Y0` ($n=32$, $\mu=+0.057$) > `Y-` ($n=160$, $\mu=-0.146$) ; Mann-Whitney `Y+` vs `Y-` : $U = 23330.5$, $p = 2.27e-18$, $d = 1.08$.
- **OLS Dominance (`nrc_dominance ~ X_norm + Y_norm`, S1)** : $R^2 = 0.3913$, $R^2_{\text{adj}} = 0.3880$, $\beta_X = +0.4211$ ($p = 3.80e-33$), $\beta_Y = +0.2684$ ($p = 9.00e-15$).
- **Validité discriminante de Z (S1)** : $\rho(Z, V) = +0.018$ ($p=0.7324$), $\rho(Z, |V|) = +0.089$ ($p=0.0820$), $\rho(Z, A) = -0.202$ ($p=7.28e-05$), $\rho(Z, D) = -0.003$ ($p=0.9576$).
- **Validité discriminante de Z (S1b, hors Z=2)** : $\rho(Z, V) = +0.014$ ($p=0.7817$), $\rho(Z, |V|) = +0.110$ ($p=0.0338$), $\rho(Z, A) = -0.202$ ($p=8.54e-05$), $\rho(Z, D) = +0.001$ ($p=0.9922$).

## 3. Réplication indépendante FANCat

| Échantillon FANCat | n | ρ(X_norm, V_FC) [IC95%] | r(X_norm, V_FC) | OLS R² (V_FC) | ρ(Y_norm, A_FC) [IC95%] | ρ(D_comp, A_FC) [IC95%] | OLS R² (A_FC) |
|---|---:|---|---|---:|---|---|---:|
| **FANCat_S1_peripherie** | 59 | +0.638 [+0.511, +0.710] | +0.694 | 0.500 | +0.548 [+0.325, +0.728] | +0.470 [+0.236, +0.670] | 0.292 |
| **FANCat_global** | 60 | +0.637 [+0.495, +0.709] | +0.685 | 0.487 | +0.540 [+0.316, +0.724] | +0.463 [+0.225, +0.662] | 0.279 |
| **FANCat_S1b** | 53 | +0.654 [+0.516, +0.730] | +0.706 | 0.505 | +0.529 [+0.283, +0.728] | +0.430 [+0.177, +0.651] | 0.268 |
| **FANCat_S2_ancres** | 20 | +0.588 [+0.189, +0.763] | +0.672 | 0.510 | +0.873 [+0.679, +0.948] | +0.659 [+0.392, +0.821] | 0.741 |
| **FANCat_S3_natifs** | 26 | +0.367 [-0.090, +0.664] | +0.539 | 0.316 | +0.271 [-0.157, +0.618] | +0.351 [-0.061, +0.676] | 0.080 |
| **FANCat_S4_extensions** | 13 | +0.541 [-0.065, +0.838] | +0.825 | 0.681 | +0.617 [+0.055, +0.955] | +0.366 [-0.265, +0.858] | 0.364 |

## 4. Contraste apparié sur les paires canoniques et satellites isomorphes

| Type de paire | Total paires | Paires NRC complet | Opposition de signe (%) [IC95%] | ΔV positif (%) | ΔV moyen [IC95%] | ΔV médian | Wilcoxon W | p-value |
|---|---:|---:|---|---:|---|---:|---:|---:|
| `EXACT_LEXICON_86` | 40 | 33 | 33/33 (100.0%) [100.0, 100.0] | 33/33 (100.0%) | +1.295 [+1.195, +1.389] | +1.308 | 0.0 | 2.33e-10 |
| `ALIGNEMENT_ISOMORPHE` | 42 | 23 | 21/23 (91.3%) [78.3, 100.0] | 23/23 (100.0%) | +1.331 [+1.125, +1.511] | +1.538 | 0.0 | 2.38e-07 |

## 5. H4 — Robustesse des extensions cliniques et audit des discordances

- **Comparaison S3 (natifs, n=210) vs S4 (extensions, n=98)** : concordance de signe `S3 = 87.3%` vs `S4 = 98.9%` (Fisher exact $p = 0.0007$) ; $\Delta \rho(X,V) = +0.091$ (IC 95 % [-0.076, +0.294], $p_{\text{boot}} = 0.3250$) ; $\Delta \rho(Y,A) = -0.257$ ($p_{\text{boot}} = 0.0110$).
- **Sous-analyse S4 `override_subsector == False` (n=75, X+: 22, X-: 44) vs `True` (n=23, X+: 2, X-: 21)** : concordance `False = 98.5%` vs `True = 100.0%` (Fisher $p = 1.0000$). La baisse de $\rho(X, V)$ dans `override_subsector == True` ($+0.233$ vs $+0.637$) s'explique par une restriction sévère de variance sur $X$ (21/23 termes sont en `X < 0`, seulement 2 en `X > 0`), tout en maintenant 100 % de concordance de signe.
- **Audit des discordances (`reports/vad_discordances_base86.csv`)** : **27** lignes sur 360 (`X ≠ 0` avec NRC-VAD), dont **25** inversions strictes (`X·V < 0`) et **2** valences nulles (`V = 0`). Répartition par statut : `ANCRE_86 = 0`, `COMPLEMENT_Z05 = 26`, `RAPATRIE_Z67 = 1` (`nostalgie`).

## 6. Descriptif des 6 ancres centrales (`type_geom == 'Centre'`, R = 0)

| Z_86 | Ancre canonique | n_total (strate) | n_NRC (strate) | Valence (ancre) | Arousal (ancre) | Dominance (ancre) | Valence moy. strate | Arousal moy. strate |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | Point de Veille | 1 | 0 | — | — | — | — | — |
| 1 | Surprise | 1 | 1 | +0.750 | +0.644 | +0.194 | +0.750 | +0.644 |
| 2 | Anticipation | 1 | 1 | +0.396 | +0.078 | +0.422 | +0.396 | +0.078 |
| 3 | Émoi | 28 | 15 | -0.386 | +0.607 | -0.401 | -0.309 | +0.329 |
| 4 | Réserve | 13 | 11 | +0.170 | -0.422 | +0.178 | -0.007 | -0.199 |
| 5 | Recul | 10 | 9 | — | — | — | -0.064 | -0.568 |
