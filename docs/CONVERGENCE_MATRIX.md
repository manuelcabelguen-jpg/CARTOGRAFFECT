# Matrice de Convergence et d'Arbitrage Épistémique — CARTOGRAFFECT (`v3.0.0`)

**Version :** `3.0.0` (refonte complète Phases 0 à 3 sur `v3.0.0-dev` — voir [`DECISIONS_V3.md`](../DECISIONS_V3.md) et [`FORMAL_AUDIT_PACK.md`](../FORMAL_AUDIT_PACK.md))  
**Hiérarchie épistémique appliquée :**
- **STRATE 0 (Cœur normatif v3.0.0 faisant autorité) :**
  - **Prouveur formel de référence unique : Lean 4 (`v4.35.0`, Lake `5.0.0`, `Init` uniquement, `warningAsError := true`)** — **8 modules normatifs** (`Cartograffect/`) certifiant **148 théorèmes substantiels** (**169 déclarations exportées**, **21 lemmes élémentaires isolés**, **8 théorèmes piliers**, `0 sorryAx`, `0 native_decide`, transparence complète sur `Classical.choice` dans [`FORMAL_AUDIT_PACK.md`](../FORMAL_AUDIT_PACK.md)), complétés par l'extension dédiée [`extensions/predictive_engine/PredictiveEngineCanonical.lean`](../extensions/predictive_engine/PredictiveEngineCanonical.lean) (**16 théorèmes propres `C1..C16`** + **5 auxiliaires `CE1..CE5`** = **21 déclarations**).
  - **Moteur numérique exact isomorphe :** [`python/cartograffect_predictive_engine.py`](../python/cartograffect_predictive_engine.py) (**11 tests unitaires** dans [`python/test_predictive_engine.py`](../python/test_predictive_engine.py)).
  - **Manuscrit théorique consolidé :** [`docs/01-Article_Cartograffect.md`](01-Article_Cartograffect.md) (Option 1A : `Y` contrôlabilité instrumentale stricte + canal autonome `A ≥ 0` ; Option 2a : dynamique verticale pas-à-pas stricte avec court-circuit unique `2 → 0` ; Option 3b : instabilité axiale P2 restreinte à la Charge négative `Peur`/`Tristesse` ; Arbitrage 4 : profondeur continue `Z ∈ [0, 5]`, surface pleine $|x| + |y| \le R(Z)$ à frontière de capacité $A = 1$, discrétisation canonique bornée à `Z ∈ {0, 1, 2}`, bijection $2 \times 2$ de Rolls `Rew±/Pun±` + prototype **Calme** en `Z = 2`, et taxonomie structurée Étude 1 en 17 sous-secteurs / 8 paires conjuguées).
- **ANNEXES EXPLORATOIRES HORS CŒUR NORMATIF :**
  - Pavage combinatoire historique à 176 entrées (`Z = 0..7`) : [`Cartograffect/Lexicon176.lean`](../Cartograffect/Lexicon176.lean) et [`docs/02-Inventaire_176.md`](02-Inventaire_176.md) (aucun import dans les 8 modules normatifs ni dans `PredictiveEngineCanonical.lean`).
  - Archive figée v2.1.0 des 5 prouveurs secondaires (`rocq/`, `agda/`, `dafny/`, `smt/`, `tla/` — TLA+/TLC requalifié en *bounded model checking* fini) : intouchée par principe d'économie, workflows CI basculés en `workflow_dispatch` (`[LEGACY v2.1 — ARCHIVED]`).
- **VISUALISEUR CANONIQUE v3.0.0 :**
  - [`exports/cartograffect_tableau1b_2d3d.html`](../exports/cartograffect_tableau1b_2d3d.html) & [`exports/tableau1b_v3.json`](../exports/tableau1b_v3.json) (générés par [`scripts/build_tableau1b_viewer.py`](../scripts/build_tableau1b_viewer.py)) : visualiseur interactif 2D/3D fidèle au Tableau 1b (`110` repères sur `Z = 0..5`, `17` sous-secteurs, `8` paires conjuguées, **zéro corpus tiers**).
- **STRATE 1 (Satellites exploratoires asservis à la Strate 0 — `V3 = 0`) :**
  - Les anciens pipelines lexicaux (`extensions/lexicon/`, `archive/deprecated_synthetic_v2/`, `python/raw_db_consolidation/`, `Base 86 / Atlas D4` basés sur `DIMA`, `NRC-VAD`, `FANCat`, `GRID-24`) ont été **intégralement purgés du dépôt** ([`DATA_PROVENANCE.md`](../DATA_PROVENANCE.md)).
  - [`extensions/in_silico/`](../extensions/in_silico/) : dépendances épinglées (`==`) et verrouillées (`uv.lock`), Expériences 1–3 en cohérence interne *in silico* (`V3 = 0`), Expériences 4–5 DSM-5 / HiTOP isolées en quarantaine dans `exploratory_synthetic/` (`SYNTHETIC EXPLORATORY ONLY — V3 = 0`).

---

## Partie 1 — Alignements descendants et limites connues des satellites face au cœur v3.0.0

### 1.1 Écarts entre `extensions/in_silico/` et le cœur normatif v3.0.0

| Domaine / Fichier satellite | État dans `extensions/in_silico/` (Strate 1) | Vérité canonique du cœur v3.0.0 (Strate 0) | Statut épistémique v3.0.0 |
| :--- | :--- | :--- | :--- |
| **Couverture des 5 prédictions falsifiables (Tableau 2)** | [`experiments/01_falsifiable_predictions.py`](../extensions/in_silico/experiments/01_falsifiable_predictions.py) exécute des tests de cohérence *in silico* (`V3 = 0`) : **P1** (requalifié en **test de cohérence numérique du projecteur budgétaire** `apply_budget_constraint`), **P2** (instabilité axiale en `Z = 2`), **P3** (inertie hiérarchique), **P4** et **P5**. | [`docs/01-Article_Cartograffect.md`](01-Article_Cartograffect.md) (Tableau 2) définit **5 prédictions empiriquement réfutables P1 à P5**, formalisées en v3.0.0 sous Options 1A, 2a et 3b : **P1** teste la frontière de capacité $A = 1$ ($L_1$ vs $L_2$) conjointement à la surface intérieure sous-saturée ($A < 1$), **P2** l'instabilité axiale restreinte à `Peur`/`Tristesse`, **P4** la priorité hédonique et l'antagonisme contralatéral sur rayons conjugués (`contralateral_swaps_amplitudes`), et les cibles de l'**Étude 1** portent sur la bijection de Rolls (`Rew±/Pun±`, **Calme** en `Z = 2`) et les **8 paires conjuguées (17 sous-secteurs)** du Tableau 1b. | **Requalifié (`V3 = 0`) — Alignement futur ouvert :** le banc *in silico* hérité de v2.x atteste une cohérence numérique interne sans validation humaine (`V3 = 0`) ; la mise à jour du simulateur `pymdp` vers la brisure Option 3b et le découplage `A ≥ 0` relève d'un chantier ultérieur distinct. |
| **Paramétrisation et arithmétique** | Simulateur POMDP continu/flottant (`pymdp` / JAX / NumPyro, dépendances épinglées `==` + `uv.lock`). | [`Cartograffect/PredictiveCircuit.lean`](../Cartograffect/PredictiveCircuit.lean) et [`python/cartograffect_predictive_engine.py`](../python/cartograffect_predictive_engine.py) opèrent en **arithmétique entière exacte (`ℤ`, `scale = 1 000`)** avec conservation exacte `4 * scale^6`. | **Cloisonné :** opérationnalisation probabiliste subordonnée destinée à l'inversion bayésienne synthétique (`V3 = 0`). |
| **Lexique 176 états dans `in_silico`** | [`data/lexicon_176.json`](../extensions/in_silico/data/lexicon_176.json) reflète l'annexe exploratoire `Cartograffect/Lexicon176.lean` (`Z = 0..7`). | En v3.0.0 (`DECISIONS_V3.md`, Arbitrage 4), seule la discrétisation `Z ∈ {0, 1, 2}` (11 états) est canonique ; le pavage 176 cases est une annexe exploratoire. | **Documenté (`V3 = 0`) :** conservé pour compatibilité des tests `in_silico` existants, hors cœur normatif v3.0.0. |

---

### 1.2 Purge intégrale des pipelines lexicaux antérieurs (`DIMA`, `NRC-VAD`, `FANCat`, `Base 86`)

Les tentatives lexicales antérieures (`extensions/lexicon/`, `archive/deprecated_synthetic_v2/`, `python/raw_db_consolidation/`, `Base 86 / Atlas D4`, Diamant 303, tables TSV v2 sous ancien axe `Y` hybride et corpus tiers `NRC-VAD-Lexicon-v2.1.txt`, `DIMA_GROUPE_*.xlsx`, `FANCatdatabaseRevisee.xlsx`) ont été **intégralement purgées du dépôt**. Le référentiel interactif v3.0.0 repose exclusivement sur les `110` repères normatifs du Tableau 1b (`exports/tableau1b_v3.json`, `exports/cartograffect_tableau1b_2d3d.html`). Voir [`DATA_PROVENANCE.md`](../DATA_PROVENANCE.md).

---

## Partie 2 — Tableau Honnête des Arbitrages (`v2.x` → `v3.0.0`)

Ce tableau distingue explicitement les décisions **verrouillées/purgées dans le code v3.0.0** des questions **empiriques demeurant ouvertes (`V3 = 0`)**, sans jamais présenter une purge ou un cloisonnement comme une validation empirique résolue :

| ID | Objet d'arbitrage | Décision appliquée en v3.0.0 | Statut exact |
| :---: | :--- | :--- | :---: |
| **V3-1A** | **Redéfinition stricte de l'axe `Y` et canal autonome `A ≥ 0`** | Retrait de l'ancienne fonction d'activation dérivée de `Y` dans `AffectiveMatrix.lean`, découplage formel dans `CoreAffect.lean` / `AffectiveTaxonomy.lean` et symétrie sémantique sur `Y−`. | **Verrouillé (cœur formel & manuscrit)** |
| **V3-2a** | **Dynamique verticale pas-à-pas stricte** | `ΔZ ∈ {-1, 0, +1}` avec court-circuit descendant unique `2 → 0` (`isValidVerticalStep2a`), retrait de la projection directe multi-strates dans `PredictiveEngineCanonical.lean` et le moteur Python. | **Verrouillé (cœur formel & manuscrit)** |
| **V3-3b** | **Périmètre de P2 (brisure Charge / Décharge)** | Instabilité axiale `χ > 0` restreinte aux 2 pôles en Charge négative (`Peur`, `Tristesse`), retrait de `antagonist_equivariant` dans `AffectiveDynamics.lean`. | **Verrouillé (cœur formel & manuscrit)** |
| **V3-4** | **Périmètre publiable `Z ∈ [0, 5]` & discrétisation `Z ∈ {0, 1, 2}`** | Discrétisation canonique bornée à `Z ∈ {0, 1, 2}` et bijection $2 \times 2$ de Rolls (`Rew±/Pun±`, prototype **Calme**) bornée à `Z = 2` ; surface pleine $\|x\| + \|y\| \le R(Z)$ (`A = 1` en frontière de capacité) et taxonomie structurée `Z = 2..5` en 17 sous-secteurs (8 paires conjuguées `A1..A2, D1..D2, L1..L4` + centre fixe) testable en Étude 1 ; `Lexicon176.lean` et `docs/02-Inventaire_176.md` relégués en annexe exploratoire. | **Verrouillé (cœur formel & manuscrit)** |
| **A1** | **Nomenclature canonique `Langueur` / `Rancœur` dans l'annexe lexicale** | Alignement descendant sur `Cartograffect/Lexicon176.lean` dans les tables actives. | **Aligné (annexe exploratoire)** |
| **A2** | **Expérience 1 *in silico* (P1–P5)** | P1 requalifié en test de cohérence numérique du projecteur budgétaire ; P2–P5 requalifiés en cohérence générative interne *in silico* (`V3 = 0`). | **Requalifié — Validation humaine ouverte (`V3 = 0`)** |
| **A3** | **GRID-24 / CPM-142 et banc GEW 3.0 / Plutchik** | Retrait intégral des artefacts synthétiques GRID-24 / CPM-142 (`archive/deprecated_synthetic_v2/`), suppression de `SchererGRID.lean`, retrait des surcharges manuelles GEW/Plutchik et rapport de **H2** et **H4** comme **non corroborées**. | **Purgé — Non corroboré sur H2/H4 (`V3 = 0`)** |
| **A4** | **Sanctuarisation des résultats *in silico* (Exp 1–3 vs Exp 4–5 DSM-5)** | Zéro métrique *in silico* dans le corps théorique ; Exp 4–5 DSM-5 / HiTOP isolées en quarantaine (`exploratory_synthetic/`, `SYNTHETIC EXPLORATORY ONLY — V3 = 0`). | **Cloisonné / En quarantaine — Aucune validation clinique (`V3 = 0`)** |
| **A5** | **Extension axiologique `Z⁻` (« Diamant 303 ») et tables TSV v2** | Hors périmètre normatif v3.0.0 ; Diamant 303 et tables TSV v2 intégralement purgés du dépôt. | **Purgé hors dépôt** |
| **A6** | **Gouvernance juridique & FAIR4RS (`v3.0.0`)** | Séparation physique OSI (`AGPL-3.0-or-later` pour le code) / `CC-BY-4.0` (manuscrit, docs, tables), 0 clause `NC` dans le code, retrait de `®`, épinglage `==` + `uv.lock`, `DATA_PROVENANCE.md`. | **Appliqué (Phase 3)** |
