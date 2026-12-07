# Atlas Probabiliste Hybride (LLM + NRC-VAD + FANCat + DIMA) — Base 86 (Z ∈ {0..5})

> **Gouvernance & avertissement heuristique :** Avertissement heuristique : cet atlas probabiliste hybride (LLM + NRC-VAD + FANCat + DIMA) est un support descriptif et exploratoire pré-validation humaine ; il ne constitue pas un instrument diagnostique ni une étiquette nosographique clinique. Aucune modification n'a été apportée aux fichiers formels ni au classeur source `data/CARTOGRAFFECT_BASE_86_CLINIQUE.xlsx`.

## 1. Bilan global de couverture et invariants

| Indicateur | Avant (Base 86) | Après (Atlas probabiliste LLM) |
|---|---:|---:|
| Total entrées actives | `582` (`86` + `496`) | **`714`** (`86` + `496` + `132`) |
| Satellites en `Z <= 2` (socle sanctuarisé) | `0` | **`0`** |
| Ancres vides (`0` satellite en `Z=3..5`) | `8` | **`0`** |
| Bassins `Z=3..5` à `< 4` satellites | `33` | **`0`** (min = `4`, médiane = `6.0`) |
| Nouveaux affects Set 4 / LLM | `0` / `0` | **`58`** (`Set 4`) + **`74`** (`LLM`) |
| Couverture NRC-VAD sur nouveaux affects | — | **`132/132`** (`100.0%`) |
| Erreur géométrique `L1` max (`|X|+|Y|=2Z-2`) | `0.0` | **`0.0`** |

## 2. Calibration bayésienne hybride (leave-one-out sans circularité)

- **Régression empirique NRC-VAD** (`n = 381`) : $R^2_V = 0.5669$ ($\sigma_V = 0.4476$), $R^2_A = 0.2343$ ($\sigma_A = 0.4674$), $R^2_D = 0.3913$ ($\sigma_D = 0.3619$).
- **Régression empirique FANCat** (`n = 59`) : $R^2_V = 0.5002$, $R^2_A = 0.2915$ ; **DIMA** : `82` classes lissées.
- **Concordance sur les `496` satellites existants** : Top-1 = **`90.93%`**, Top-3 = **`94.96%`** (`451` confirmés, `25` conservés avec nuance, **`20`** reclassements proposés).
- **Cohérence sur les `132` ajouts** : accord Top-1 = **`96.21%`**, Top-3 = **`98.48%`** ; entropie moyenne `H_norm = 0.5180`, probabilité moyenne Top-1 = `0.3840`.

## 3. Comblement des 8 anciennes ancres vides (`Z = 3..5`)

| Ancre (coord.) | Sat. avant -> après | Nouveaux affects assignés (`origine`, `P(bassin)`, `V/A/D`) |
|---|---:|---|
| `#14` **Ennui** `(0,-4,Z3)` | `0 -> 7` | **insipidité** (`Set4`, P=0.58, V=-0.67); **fadeur** (`Set4`, P=0.58, V=-0.67); **monotonie** (`Set4`, P=0.56, V=-0.07); **indolence** (`Set4`, P=0.56, V=-0.74); **lassitude morale** (`LLM`, P=0.54, V=-0.79); **atonie** (`Set4`, P=0.53, V=-0.91) |
| `#41` **Vide** `(-1,-5,Z4)` | `0 -> 5` | **stase** (`Set4`, P=0.45, V=-0.33); **vacuité** (`Set4`, P=0.39, V=-0.67); **sécheresse** (`Set4`, P=0.38, V=-0.67); **dénuement** (`Set4`, P=0.35, V=-0.79); **inanité** (`Set4`, P=0.30, V=-1.00) |
| `#49` **Admiration** `(4,-2,Z4)` | `0 -> 5` | **louange** (`LLM`, P=0.39, V=+0.55); **égards** (`Set4`, P=0.39, V=+0.43); **hommage** (`LLM`, P=0.39, V=+0.67); **charité** (`Set4`, P=0.39, V=+0.84); **déférence** (`Set4`, P=0.37, V=+1.00) |
| `#59` **Invulnérabilité** `(1,7,Z5)` | `0 -> 5` | **inébranlabilité** (`Set4`, P=0.41, V=+0.33); **solidité** (`Set4`, P=0.40, V=+0.49); **robustesse** (`Set4`, P=0.38, V=+0.64); **invincibilité** (`Set4`, P=0.32, V=+1.00); **indestructibilité** (`Set4`, P=0.31, V=+1.00) |
| `#62` **Désenchantement** `(-2,6,Z5)` | `0 -> 6` | **platitude** (`Set4`, P=0.45, V=-0.04); **morosité cynique** (`LLM`, P=0.39, V=-0.67); **cynisme amer** (`LLM`, P=0.37, V=-0.79); **désillusion durable** (`LLM`, P=0.32, V=-0.89); **désillusionnement** (`LLM`, P=0.31, V=-0.90) |
| `#63` **Intolérance** `(-3,5,Z5)` | `0 -> 5` | **sectarisme** (`Set4`, P=0.47, V=-0.74); **dogmatisme** (`Set4`, P=0.46, V=-0.67); **fanatisme** (`Set4`, P=0.45, V=-0.46); **intransigeance** (`Set4`, P=0.45, V=-0.67); **sévérité** (`Set4`, P=0.45, V=-0.54) |
| `#67` **Patience** `(1,-7,Z5)` | `0 -> 4` | **longanimité** (`LLM`, P=0.43, V=+0.04); **placidité** (`LLM`, P=0.42, V=+0.67); **tolérance au délai** (`LLM`, P=0.36, V=+0.54); **attente sereine** (`LLM`, P=0.36, V=+0.65) |
| `#82` **Justice** `(7,-1,Z5)` | `0 -> 5` | **équité** (`Set4`, P=0.37, V=+0.64); **intégrité** (`Set4`, P=0.36, V=+0.70); **droiture** (`Set4`, P=0.36, V=+0.77); **rectitude** (`Set4`, P=0.34, V=+0.73); **probité** (`Set4`, P=0.27, V=-0.06) |

## 4. Propositions de reclassement parmi les 582 existants (`n = 20`)

| Terme | Bassin actuel (`P`) | Bassin proposé (`P`) | Ratio Bayes | VAD `(V, A, D)` | Justification LLM & empirique |
|---|---|---|---:|---|---|
| **pitié** | `#48` Affection (`0.000`) | `#20` **Chagrin** (`0.628`) | `29138846.6×` | `(-0.68, -0.20, -0.77)` | La pitié porte une affliction compatissante impuissante face à la souffrance d'autrui (V=-0.68, D=-0.77, Chagrin -1,-3,3). |
| **faiblesse** | `#36` Amour (`0.000`) | `#74` **Vulnérabilité** (`0.281`) | `1334492.9×` | `(-0.70, -0.58, -0.81)` | En psychologie affective (et NRC-VAD V=-0.70, D=-0.81), la faiblesse traduit une perte d'intégrité/vulnérabilité (-X, -Y) et non l'amour (+X, +Y). |
| **pugnacité** | `#58` Confiance (`0.000`) | `#34` **Envie** (`0.281`) | `981172.2×` | `(-0.61, +1.00, +1.00)` | La pugnacité reflète une combativité offensive sous tension (V=-0.61, A=+1.0, D=+1.0 : Frustration/Puissance) plutôt qu'une confiance pure (Y=0). |
| **suffisance** | `#46` Fierté (`0.000`) | `#44` **Mépris** (`0.315`) | `210937.9×` | `(-0.67, -0.49, +0.10)` | La suffisance ferme la révision épistémique et déprécie autrui (V=-0.67, Mépris -5,-1,4) plutôt que de relever de la fierté (+X). |
| **témérité** | `#58` Confiance (`0.000`) | `#30` **Exaltation** (`0.439`) | `161918.1×` | `(-0.27, +0.77, -0.13)` | La témérité désigne un emballement d'action risquée à très forte activation (A=+0.77, V=-0.27 : Exaltation 0,+6,4) plus qu'une confiance épistémique pure. |
| **arrogance** | `#46` Fierté (`0.000`) | `#44` **Mépris** (`0.377`) | `132456.1×` | `(-0.69, +0.10, +0.37)` | L'arrogance traduit une posture méprisante fermée à la révision (V=-0.69, -X, Z4 : Mépris) et non une fierté constructive. |
| **commisération** | `#48` Affection (`0.000`) | `#20` **Chagrin** (`0.522`) | `98528.4×` | `(-0.33, -0.67, -0.46)` | La commisération associe peine partagée et faible prise instrumentale (-X, -Y, Chagrin/Honte). |
| **lubricité** | `#27` Attrait (`0.000`) | `#34` **Envie** (`0.335`) | `19777.4×` | `(-1.00, +0.86, +0.30)` | Connotation normative fortement négative en lexique (V=-1.0, A=+0.86), traduisant une pulsion envahissante plus proche de l'Envie/Frustration que de l'Attrait. |
| **lasciveté** | `#27` Attrait (`0.000`) | `#34` **Envie** (`0.279`) | `17126.0×` | `(-0.71, +0.78, -0.56)` | Tonalité aversive marquée dans les normes lexicales (V=-0.71, A=+0.78), à réévaluer entre Attrait et Envie. |
| **concupiscence** | `#27` Attrait (`0.000`) | `#34` **Envie** (`0.399`) | `5518.5×` | `(-0.67, +1.00, +0.38)` | Désir excessif à valence négative normative (V=-0.67, A=+1.0), relevant d'une tension d'acquisition (-X, +Y). |
| **possessivité** | `#60` Attachement (`0.000`) | `#34` **Envie** (`0.403`) | `1247.3×` | `(-0.67, -0.67, +0.58)` | La possessivité manifeste une anxiété de perte et un contrôle jaloux (V=-0.67, -X, +Y : Envie/Insécurité) plutôt qu'un attachement confiant. |
| **Oppression** | `#69` Fermeture (`0.001`) | `#62` **Désenchantement** (`0.344`) | `662.8×` | `(-0.84, +0.35, +0.23)` | Poids vécu d'une contrainte injuste (V=-0.84, A=+0.35, D=+0.23), oscillant entre Fermeture (-3,-5,5) et Injustice (-1,+7,5). |
| **caprice** | `#27` Attrait (`0.001`) | `#25` **Exaspération** (`0.430`) | `371.1×` | `(-0.29, +0.32, -0.10)` | Mouvement d'humeur changeant et frustratif (V=-0.29, A=+0.32), intermédiaire entre Attrait et Exaspération. |
| **convoitise** | `#37` Ferveur (`0.001`) | `#34` **Envie** (`0.336`) | `263.3×` | `(-0.75, +0.67, -0.29)` | La convoitise exprime un désir possessif insatisfait tourné vers l'appropriation (Q2 Envie -2,+4,4) plutôt qu'une ferveur positive (Q1). |
| **avidité** | `#37` Ferveur (`0.004`) | `#34` **Envie** (`0.391`) | `112.8×` | `(-0.65, +0.56, +0.06)` | L'avidité relève d'une frustration d'acquisition insatiable (-X, +Y, Z4 : Envie) plutôt que d'une ferveur partagée (+X). |
| **démesure** | `#30` Exaltation (`0.012`) | `#50` **Frustration** (`0.307`) | `26.5×` | `(-0.67, +0.67, +0.94)` | La démesure porte un excès incontrôlé à valence négative (V=-0.67, A=+0.67, D=+0.94 : Frustration/Intolérance) plutôt qu'une exaltation pure. |
| **distraction** | `#26` Détente (`0.034`) | `#14` **Ennui** (`0.557`) | `16.4×` | `(+0.00, -0.96, -0.29)` | La distraction (V=0.0, A=-0.96) correspond à un relâchement de focalisation proche de l'Ennui (0,-4,3) ou de la Détente. |
| **bonheur** | `#65` Quiétude (`0.050`) | `#84` **Satisfaction** (`0.355`) | `7.2×` | `(+0.92, +0.46, +0.70)` | Réorientation empirique bayésienne (NRC-VAD / FANCat / DIMA) depuis #65 (Quiétude) vers #84 (Satisfaction). |
| **gaieté** | `#13` Enthousiasme (`0.180`) | `#18` **Euphorie** (`0.404`) | `2.2×` | `(+0.92, +0.59, +0.19)` | Réorientation empirique bayésienne (NRC-VAD / FANCat / DIMA) depuis #13 (Enthousiasme) vers #18 (Euphorie). |
| **Prostration** | `#70` Désespoir (`0.151`) | `#56` **Impuissance** (`0.306`) | `2.0×` | `(-0.67, -1.00, -0.67)` | Réorientation empirique bayésienne (NRC-VAD / FANCat / DIMA) depuis #70 (Désespoir) vers #56 (Impuissance). |

## 5. Livrables non destructifs générés

- `config/probabilistic_llm_atlas.json`
- `data/processed/base86_probabiliste_llm/cartograffect_atlas_probabiliste_llm.csv`
- `data/processed/base86_probabiliste_llm/cartograffect_atlas_probabiliste_llm.xlsx`
- `reports/atlas_probabiliste_llm_base86.json`
- `reports/atlas_probabiliste_llm_base86.md`
