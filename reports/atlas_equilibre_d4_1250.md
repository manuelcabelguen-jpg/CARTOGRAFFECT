# Atlas Équilibré Diédral D4 — Complétude et correspondances à tous les niveaux (1 250 entrées)

> **Gouvernance** : Avertissement heuristique : cet atlas équilibré D4 (1 250 entrées, complément LLM + 2141) est un support exploratoire d'équilibre géométrique et lexical soumis à validation humaine ; il ne constitue pas un instrument diagnostique ni un score clinique.
> Mode : `ATLAS_EQUILIBRE_DIEDRAL_D4_BASE86` · Statut : `A_VALIDER_HUMAIN` · Sans modification des fichiers formels ni de `CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`.

## 1. Invariants d'équilibre absolu (tous niveaux `Z0..Z5`)

| Indicateur | Atlas Clos (880) | Atlas Équilibré D4 (1 250) |
|---|---:|---:|
| Effectif total | 880 | **1250** (+370 : 65 corpus 2141 + 305 LLM) |
| Sanctuaire `Z <= 2` (satellites) | 0 | **0** |
| Barycentre **brut** `(ΣX, ΣY)` global | `(+104.0, +156.0)` | **`[0.0, 0.0]`** (nul sur chaque `Z0..Z5`) |
| Quadrants périphériques (`Q1 / Q2 / Q3 / Q4`) | `187 / 186 / 187 / 186` | **`279 / 279 / 279 / 279`** |
| Ratio `Td / Ti` (global & `Z3/Z4/Z5`) | `1.008` (`240 / 238`) | **`1.0`** (`400 / 400` ; `1.0` sur `Z3`, `Z4`, `Z5`) |
| Orbites diédrales `D4` égalisées | `1 / 12` | **`12 / 12`** (`193` multiplets 4-uplets/8-uplets) |
| Paires involutives satellites (`f(f(p)) = p`) | `373` | **`558`** (`0` orphelin) |
| Antonymes centraux internes à l'atlas | `48 / 53` | **`53 / 53`** (`100 %` internes) |
| Voronoï / Polarité hédonique / Off-axis Lean 4 | `0 / 0 / 0` | **`0 / 0 / 0`** |
| Erreurs L1 max / miroir max | `0.0 / 0.0` | **`0.0 / 0.0`** |

## 2. Les 12 orbites diédrales `D4` équilibrées (`Z3`, `Z4`, `Z5`)

| Orbite `D4` | Strate | Ancres | Satellites / ancre | Total orbite | Sommets de l'orbite |
|---|---|---:|---:|---:|---|
| `Z3_AXIAL` | Z3 | 4 | **10** | 40 | #13 Enthousiasme · #14 Ennui · #15 Crainte · #16 Curiosité |
| `Z3_DIAGONAL` | Z3 | 4 | **25** | 100 | #25 Exaspération · #26 Détente · #27 Attrait · #28 Retrait |
| `Z3_LAT_1_3` | Z3 | 8 | **12** | 96 | #17 Consternation · #18 Euphorie · #19 Soulagement · #20 Chagrin · #21 Panique · #22 Effroi · #23 Émerveillement · #24 Aplomb |
| `Z4_AXIAL` | Z4 | 4 | **9** | 36 | #30 Exaltation · #31 Langueur · #32 Doute · #33 Assurance |
| `Z4_DIAGONAL` | Z4 | 4 | **19** | 76 | #50 Frustration · #51 Acceptation · #52 Estime · #53 Rejet |
| `Z4_LAT_1_5` | Z4 | 8 | **39** | 312 | #35 Haine · #36 Amour · #39 Plénitude · #41 Vide · #43 Manque · #44 Mépris · #47 Épanouissement · #48 Affection |
| `Z4_LAT_2_4` | Z4 | 8 | **22** | 176 | #34 Envie · #37 Ferveur · #38 Sérénité · #40 Honte · #42 Anxiété · #45 Défiance · #46 Fierté · #49 Admiration |
| `Z5_AXIAL` | Z5 | 4 | **6** | 24 | #55 Puissance · #56 Impuissance · #57 Méfiance · #58 Confiance |
| `Z5_DIAGONAL` | Z5 | 4 | **10** | 40 | #83 Insatisfaction · #84 Satisfaction · #85 Intérêt · #86 Désintérêt |
| `Z5_LAT_1_7` | Z5 | 8 | **9** | 72 | #59 Invulnérabilité · #64 Injustice · #67 Patience · #70 Désespoir · #73 Impatience · #74 Vulnérabilité · #79 Espoir · #82 Justice |
| `Z5_LAT_2_6` | Z5 | 8 | **11** | 88 | #60 Attachement · #62 Désenchantement · #66 Sécurité · #68 Pessimisme · #71 Insécurité · #75 Détachement · #77 Optimisme · #80 Enchantement |
| `Z5_LAT_3_5` | Z5 | 8 | **7** | 56 | #61 Engagement · #63 Intolérance · #65 Quiétude · #69 Fermeture · #72 Inquiétude · #76 Désengagement · #78 Ouverture · #81 Tolérance |

## 3. Audit psychométrique `NRC-VAD` (`ΔV = V_pos − V_neg`, Wilcoxon bilatéral)

| Sous-ensemble | N paires (VAD) | Concordance (`ΔV > 0`) | `ΔV` médian | Statistique Wilcoxon | Valeur p |
|---|---:|---:|---:|---:|---:|
| Global périphérie (40 ancres + 558 paires satellites) | 470 | 99.57% (468/470) | 1.3455 | 18.0 | `1.125e-78` |
| 40 paires d'ancres canoniques Z2–Z5 | 33 | 100.0% (33/33) | 1.3085 | 0.0 | `2.328e-10` |
| 558 paires satellites Z3–Z5 | 437 | 99.54% (435/437) | 1.35 | 18.0 | `2.785e-73` |
| 185 nouvelles paires complémentaires D4 | 185 | 100.0% (185/185) | 1.415 | 0.0 | `4.136e-32` |
