# Audit comparatif — Correspondance controlatérale parallèle vs controlatéral central

Document généré de façon déterministe à partir de `exports/cartograffect_bassins_86.json` (aucune donnée Base 86 modifiée).

## 1. Benchmark des 24 paires d'ancres latérales (48 ancres)

| Opérateur | Paires | Corresp. lexicales exactes | Valences NRC opposées | |V_A − V_B| moy | |V_A + V_B| moy |
|---|---:|---:|---:|---:|---:|
| `CONTROLATERAL_PARALLELE_Td_Ti` | 24 | **24 / 24** | 20 / 20 | 1.243 | 0.290 |
| `CONTROLATERAL_CENTRAL` | 24 | **0 / 24** | 21 / 21 | 1.247 | 0.332 |
| `PARALLELE_AXIAL_X` | 24 | **0 / 24** | 20 / 20 | 1.231 | 0.278 |
| `PARALLELE_AXIAL_Y` | 24 | **0 / 24** | 0 / 20 | 0.274 | 1.234 |

## 2. Arbitrage des 42 paires satellites isomorphes (placement continu sur |X| + |Y| = 2Z − 2)

- **Total paires satellites isomorphes** : **42** (36 parallèles + 6 controlatéral central)

| Mode géométrique | Effectif | Règle géométrique exacte |
|---|---:|---|
| `CONTROLATERAL_PARALLELE_Td` | 26 | `(py, px, pz)` sur NW <-> SE (parallèle à Émerveillement <-> Consternation et Détente <-> Exaspération) |
| `CONTROLATERAL_PARALLELE_Ti` | 9 | `(-py, -px, pz)` sur NE <-> SW (parallèle à Attrait <-> Retrait et Euphorie <-> Effroi) |
| `PARALLELE_AXIAL_X` | 1 | `(-px, +py, pz)` horizontal (`discrédit <-> crédit`) |
| `CONTROLATERAL_CENTRAL` | 6 | `(-px, -py, pz)` sur axes X/Y (justifié par inversion V/D NRC-VAD) |

### Détail des 7 paires axiales (1 parallèle axe X vs 6 controlatéral central)

| Z | Paire | Bassins | NRC-VAD A (V, D) | NRC-VAD B (V, D) | Mode retenu | Justification |
|---:|---|---|---|---|---|---|
| Z4 | couardise <-> bravoure | #32 Doute / #33 Assurance | V=None, D=None | V=0.8464, D=0.7424 | `CONTROLATERAL_CENTRAL` | Sommet axial X- <-> X+ avec inversion de dominance NRC-VAD (D négative en SW vs positive en NE) : (-x, -y). |
| Z5 | allant <-> avachissement | #55 Puissance / #56 Impuissance | V=None, D=None | V=None, D=None | `CONTROLATERAL_CENTRAL` | Sommet axial Y+ <-> Y- : une réflexion horizontale (x, -y) violerait la valence NRC négative sur Impuissance (X > 0) ; inversion (-x, -y). |
| Z5 | dynamisme <-> léthargie | #55 Puissance / #56 Impuissance | V=0.9375, D=0.833 | V=-0.612, D=-0.368 | `CONTROLATERAL_CENTRAL` | Sommet axial Y+ <-> Y- : une réflexion horizontale (x, -y) violerait la valence NRC négative sur Impuissance (X > 0) ; inversion (-x, -y). |
| Z5 | pusillanimité <-> témérité | #57 Méfiance / #58 Confiance | V=-0.667, D=-0.926 | V=-0.2707, D=-0.1285 | `CONTROLATERAL_CENTRAL` | Sommet axial X- <-> X+ avec inversion de dominance NRC-VAD (D négative en SW vs positive en NE) : (-x, -y). |
| Z5 | Élan <-> Inertie | #55 Puissance / #56 Impuissance | V=0.124, D=0.0 | V=-0.5803, D=-0.729 | `CONTROLATERAL_CENTRAL` | Sommet axial Y+ <-> Y- : une réflexion horizontale (x, -y) violerait la valence NRC négative sur Impuissance (X > 0) ; inversion (-x, -y). |
| Z5 | énergie <-> apathie | #55 Puissance / #56 Impuissance | V=0.888, D=0.736 | V=-0.6495, D=-0.7485 | `CONTROLATERAL_CENTRAL` | Sommet axial Y+ <-> Y- : une réflexion horizontale (x, -y) violerait la valence NRC négative sur Impuissance (X > 0) ; inversion (-x, -y). |
| Z5 | discrédit <-> crédit | #57 Méfiance / #58 Confiance | V=None, D=None | V=0.52, D=0.474 | `PARALLELE_AXIAL_X` | Sommet axial X- <-> X+ avec maintien du contrôle pragmatique élevé (Y > 0) : corde horizontale (-x, +y). |

## 3. Audit des 23 paires lexicales divergentes de même strate Z

Répartition des propositions d'arbitrage : `{'CANDIDAT_PROCHE_CONTROLATERAL_CENTRAL (dL1=2)': 2, 'CANDIDAT_PROCHE_Td_Ti_PARALLELE (dL1=2)': 5, 'DIVERGENCE_SEMANTIQUE_A_CONSERVER': 13, 'EXACT_PAR_X_REFLEXION_HORIZONTALE': 3}`.

| Z | dL1 min | Terme A | Terme B | Meilleur(s) opérateur(s) | Proposition |
|---:|---:|---|---|---|---|
| Z3 | 0 | consolation (#19 Soulagement, SE) | peine (#20 Chagrin, SW) | Par_X (-x,y) | `EXACT_PAR_X_REFLEXION_HORIZONTALE` |
| Z4 | 0 | déculpabilisation (#38 Sérénité, SE) | culpabilisation (#40 Honte, SW) | Par_X (-x,y) | `EXACT_PAR_X_REFLEXION_HORIZONTALE` |
| Z4 | 0 | dédain (#44 Mépris, SW) | prévenance (#48 Affection, SE) | Par_X (-x,y) | `EXACT_PAR_X_REFLEXION_HORIZONTALE` |
| Z3 | 2 | agitation (#21 Panique, NW) | décontraction (#26 Détente, SE) | Td (y,x), Central (-x,-y) | `CANDIDAT_PROCHE_Td_Ti_PARALLELE (dL1=2)` |
| Z3 | 2 | réjouissance (#13 Enthousiasme, Y+) | deuil (#20 Chagrin, SW) | Central (-x,-y), Par_Y (x,-y) | `CANDIDAT_PROCHE_CONTROLATERAL_CENTRAL (dL1=2)` |
| Z4 | 2 | blessure (#40 Honte, SW) | réconfort (#47 Épanouissement, NE) | Ti (-y,-x) | `CANDIDAT_PROCHE_Td_Ti_PARALLELE (dL1=2)` |
| Z4 | 2 | Rancœur (#35 Haine, NW) | Apaisement (#38 Sérénité, SE) | Central (-x,-y) | `CANDIDAT_PROCHE_CONTROLATERAL_CENTRAL (dL1=2)` |
| Z5 | 2 | mobilisation (#61 Engagement, NE) | démobilisation (#75 Détachement, SW) | Ti (-y,-x) | `CANDIDAT_PROCHE_Td_Ti_PARALLELE (dL1=2)` |
| Z5 | 2 | motivation (#61 Engagement, NE) | démotivation (#75 Détachement, SW) | Ti (-y,-x) | `CANDIDAT_PROCHE_Td_Ti_PARALLELE (dL1=2)` |
| Z5 | 2 | Paix (#66 Sécurité, SE) | Affliction (#72 Inquiétude, NW) | Td (y,x) | `CANDIDAT_PROCHE_Td_Ti_PARALLELE (dL1=2)` |
| Z3 | 4 | hébétude (#12 Émoi, CENTRE) | verve (#13 Enthousiasme, Y+) | Td (y,x), Ti (-y,-x), Central (-x,-y), Par_X (-x,y), Par_Y (x,-y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | adoration (#36 Amour, NE) | exécration (#53 Rejet, SW) | Ti (-y,-x), Central (-x,-y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | complaisance (#48 Affection, SE) | acrimonie (#50 Frustration, NW) | Td (y,x), Central (-x,-y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | délice (#47 Épanouissement, NE) | douleur (#50 Frustration, NW) | Par_X (-x,y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | fraternité (#48 Affection, SE) | hostilité (#53 Rejet, SW) | Par_X (-x,y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | jouissance (#47 Épanouissement, NE) | souffrance (#50 Frustration, NW) | Par_X (-x,y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | rancune (#35 Haine, NW) | pardon (#51 Acceptation, SE) | Td (y,x), Central (-x,-y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | sympathie (#48 Affection, SE) | antipathie (#53 Rejet, SW) | Par_X (-x,y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z4 | 4 | volupté (#47 Épanouissement, NE) | supplice (#50 Frustration, NW) | Par_X (-x,y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z5 | 4 | crédibilité (#58 Confiance, X+) | suspicion (#71 Insécurité, NW) | Central (-x,-y), Par_X (-x,y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z5 | 4 | désabusement (#75 Détachement, SW) | emballement (#85 Intérêt, NE) | Ti (-y,-x), Central (-x,-y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z5 | 4 | solidarité (#58 Confiance, X+) | solitude (#75 Détachement, SW) | Central (-x,-y), Par_X (-x,y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |
| Z5 | 6 | espérance (#79 Espoir, NE) | désespérance (#86 Désintérêt, SW) | Ti (-y,-x), Central (-x,-y) | `DIVERGENCE_SEMANTIQUE_A_CONSERVER` |

## 4. Densité continue par bord sur |X| + |Y| = 2Z − 2 (Z3..Z5)

| Strate | Bord | Ancres bord | Satellites bord | Total points bord | Longueur euclidienne bord |
|---|---|---:|---:|---:|---:|
| Z3 (R=4) | NW | 3 | 29 | 32 | 5.66 |
| Z3 (R=4) | SE | 3 | 14 | 17 | 5.66 |
| Z3 (R=4) | NE | 3 | 34 | 37 | 5.66 |
| Z3 (R=4) | SW | 3 | 27 | 30 | 5.66 |
| Z4 (R=6) | NW | 5 | 59 | 64 | 8.49 |
| Z4 (R=6) | SE | 5 | 46 | 51 | 8.49 |
| Z4 (R=6) | NE | 5 | 45 | 50 | 8.49 |
| Z4 (R=6) | SW | 5 | 40 | 45 | 8.49 |
| Z5 (R=8) | NW | 7 | 22 | 29 | 11.31 |
| Z5 (R=8) | SE | 7 | 17 | 24 | 11.31 |
| Z5 (R=8) | NE | 7 | 21 | 28 | 11.31 |
| Z5 (R=8) | SW | 7 | 43 | 50 | 11.31 |

