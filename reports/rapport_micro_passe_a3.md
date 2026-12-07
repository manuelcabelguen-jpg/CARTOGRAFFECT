# Rapport Micro-passe A3 — Découplage Antagonisme Régulateur / Antonymie Lexicale

- **Statut global** : `GO_PASS`
- **Grille active Base 86** : `582` termes (`Z_86 ∈ {0..5}`)

## 1. Suppression des conflits historiques par découplage orthogonal

| Source / État | `CROISEMENT_INTER_GROUPES_A_ARBITRER` | `COHERENT_MEME_GROUPE_POLE_IDENTIQUE_OU_AUTRE_SG` |
|---|---:|---:|
| Noyau brut `Z <= 5` (500 lignes) | 52 | 10 |
| Grille active A2 avant A3 (582 lignes) | 70 | 10 |
| **Grille active A3 (582 lignes)** | **0** | **0** |

## 2. Bloc A — Symétrie régulatrice formelle Base 86 (100 % involutive)

- **Involutivité stricte vérifiée** : `100.0 %` (582 / 582)

| `type_symetrie_base86` | Termes actifs |
|---|---:|
| `AUTO_DUAL_CENTRE` | 54 |
| `AXIAL_INVERSION_CENTRALE` | 67 |
| `CONTROLATERAL_DIRECT_Td` | 142 |
| `CONTROLATERAL_INVERSE_Ti` | 175 |
| `DIAGONAL_INVERSION_CENTRALE` | 144 |

## 3. Bloc B — Repère lexical sémantique (informatif, non géométrique)

- **Paires lexicales symétriques internes (`pair_id_lexical`)** : `137` (274 lignes)
- **Antonymes lexicaux unidirectionnels conservés à titre informatif** : `79`
- **Sans antonyme lexical** : `229`

| `alignement_geo_lexical` | Termes actifs | Paires symétriques (`pair_id_lexical`) |
|---|---:|---:|
| `ALIGNEMENT_ISOMORPHE` | 97 | 42 |
| `AUTO_DUAL_CENTRE` | 47 | 0 |
| `DIVERGENCE_SEMANTIQUE_DOCUMENTEE` | 176 | 55 |
| `EXACT_LEXICON_86` | 80 | 40 |
| `SANS_ANTONYME_LEXICAL` | 182 | 0 |

## 4. Correspondances canoniques `03_46_Correspondances_Base86`

- **Total correspondances** : `46` (attendu `46` = `6 + 8 + 8 + 12 + 12`)
- **Pondération VAD bassin** : `ANCRE_86:2.0|COMPLEMENT_Z05:1.0|RAPATRIE_Z67:0.5`

| `type_symetrie_base86` | Correspondances |
|---|---:|
| `AUTO_DUAL_CENTRE` | 6 |
| `AXIAL_INVERSION_CENTRALE` | 8 |
| `CONTROLATERAL_DIRECT_Td` | 12 |
| `CONTROLATERAL_INVERSE_Ti` | 12 |
| `DIAGONAL_INVERSION_CENTRALE` | 8 |

## 5. Contrôle hédonique et cohérence VAD (`coherence_valence_ancre`, seuil `|V| >= 0.15`)

| `coherence_valence_ancre` | Effectif |
|---|---:|
| `ANCRE_CENTRALE_AUTO_DUALE` | 32 |
| `COHERENT` | 345 |
| `DISCORDANT` | 22 |
| `NEUTRE_ABS_LT_015` | 19 |
| `SANS_NRC_VALENCE` | 164 |

- **Ancres périphériques évaluables (`|V| >= 0.15`) cohérentes** : `73 / 73`
- **Discordances signalées dans `reports/audit_vad_discordances.csv`** : `22`
