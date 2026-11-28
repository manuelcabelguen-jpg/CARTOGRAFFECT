# Documentation de Synthèse — Pipeline Lexique CARTOGRAFFECT v3.0.0 (`reports/lexicon_v3/`)

**Compendium :** CARTOGRAFFECT (`v3.0.0`) · **Licence de ce document :** `CC-BY-4.0` ([`../../LICENSE-CC-BY-4.0.md`](../../LICENSE-CC-BY-4.0.md))  
**Code source du pipeline (`python/lexicon_pipeline/`) :** `AGPL-3.0-or-later` ([`../../LICENSE`](../../LICENSE)) · **Gouvernance FAIR4RS :** [`../../DATA_PROVENANCE.md`](../../DATA_PROVENANCE.md)

---

## 1. Architecture complète du pipeline (`01` → `05` + `run_all.py`)

Le pipeline lexical v3.0.0 projette les ressources lexicales et psychométriques françaises/anglaises sur la géométrie $L_1$ à surface pleine de **CARTOGRAFFECT v3.0.0** (Option 1A, Option 2a, Option 3b, 17 `FunctionalSubsector`, bijection Rolls bornée à $Z = 2$), tout en maintenant le noyau formel Lean 4 (`Cartograffect/`) strictement en lecture seule.

| Étape | Script (`python/lexicon_pipeline/`) | Rôle principal | Entrées clés | Sorties principales | Statut Git des sorties |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **MP1 / 1b / 1c** | [`01_ingest_normalize.py`](../../python/lexicon_pipeline/01_ingest_normalize.py) | Vérification SHA-256 des 4 sources brutes, audit DIMA 1+2, déduplication prioritaire (`3 373 → 3 342`), routage bi-hémisphérique sans perte $Z_+ / -Z$, ingestion FANCat & NRC-VAD v2.1 | `data/raw/*`, `data/config/z_plus_metaphor_exclusions.csv` | `dima_normalized.parquet`, `dima_z_minus_reserve.parquet`, `fancat_clean.parquet`, `dima_classes_summary.csv`, [`mp1_ingestion_audit.md`](mp1_ingestion_audit.md) | `*.parquet` ignorés ; CSV & rapport suivis |
| **MP2** | [`02_bridge_psychometrics.py`](../../python/lexicon_pipeline/02_bridge_psychometrics.py) | Régression de calibrage FANCat ↔ NRC-VAD ($N = 976$), résidualisation orthogonale $D_{\perp}$ sur NRC-VAD ($N = 54\,801$), pont FR→EN contrôlé sur $Z_+$ | `dima_normalized.parquet`, `fancat_clean.parquet`, `NRC-VAD-Lexicon-v2.1.txt`, `data/config/fr_en_bridge_overrides.csv` | `dima_z_plus_psychometrics.parquet`, [`mp2_calibration_report.md`](mp2_calibration_report.md) | `.parquet` ignoré ; CSV & rapport suivis |
| **MP3 / 3b** | [`03a_build_class_anchors_draft.py`](../../python/lexicon_pipeline/03a_build_class_anchors_draft.py) | Extraction en lecture seule des invariants Lean 4 ($Z \in \{0..2\}$, 17 sous-secteurs, Tableau 1b) et table d'ancrage clinique des 109 classes DIMA + 52 `subclass_overrides` (`APPROVED`) | `Cartograffect/*.lean` (RO), `dima_classes_summary.csv`, `dima_z_plus_psychometrics.parquet` | `canonical_z0_z2_anchors.json`, `dima_class_to_subsector_109.yaml` *(protégés sans `--overwrite-config`)*, [`mp3_anchors_review.md`](mp3_anchors_review.md) | Configs & rapport suivis |
| **MP4** | [`03_project_surface_v3.py`](../../python/lexicon_pipeline/03_project_surface_v3.py) | Filtrage clinique MP3b (`-12` vers $-Z$), projection sur la surface pleine $\|x\|+\|y\| \le 2\lfloor Z \rfloor - 2$, canal radial autonome $A \in [0.15, 1.00]$, `apportionRay`, attachement des satellites, tests Mann-Whitney & figures 300 dpi | `dima_z_plus_psychometrics.parquet`, `dima_class_to_subsector_109.yaml` (`APPROVED`), `canonical_z0_z2_anchors.json` | `lexicon_v3_master.parquet`, `lexicon_v3_master.tsv`, [`surface_Z3.png`](surface_Z3.png), [`surface_Z4.png`](surface_Z4.png), [`surface_Z5.png`](surface_Z5.png), [`mp4_projection_report.md`](mp4_projection_report.md) | `.parquet`/`.tsv` ignorés ; PNG & rapport suivis |
| **MP5** | [`04_compute_antagonism.py`](../../python/lexicon_pipeline/04_compute_antagonism.py) | Vérification involutive de $\mathcal{A}$ (`1 496/1 496`), appariement Top-3 découplé de $\|\Delta A\|$ ($w_{\|\Delta A\|}=0.0$), audit croisé des conflits DIMA | `lexicon_v3_master.parquet`, `dima_normalized.parquet`, `canonical_z0_z2_anchors.json` | `antagonism_pairs_v3.parquet`, `antagonism_pairs_v3.tsv`, `antagonism_audit_conflicts.csv`, [`mp5_antagonism_audit.md`](mp5_antagonism_audit.md) | Données brutes dérivées ignorées ; rapport suivi |
| **MP6 (Export)** | [`05_export_web_payload.py`](../../python/lexicon_pipeline/05_export_web_payload.py) | Séparation stricte par licence : export public CC-BY-4.0 anonymisé vs export local complet D3.js | `VERSION`, `DATA_PROVENANCE.md`, `data/config/*`, `data/processed/*` | `cartograffect_lexicon_v3_web_public.json` *(CC-BY-4.0)*, `cartograffect_lexicon_v3_web_local_full.json` *(dev local ignoré)* | Public suivi ; local full ignoré |
| **Tests** | [`test_lexicon_invariants.py`](../../python/lexicon_pipeline/test_lexicon_invariants.py) | Suite pytest bloquante (8 tests lexique + 11 tests moteur isomorphe = **19 tests**) | Sorties MP1–MP6, `Cartograffect/AffectiveTaxonomy.lean`, `DATA_PROVENANCE.md` | Verdict `PASS`/`FAIL` bloquant | Code test suivi |
| **Orchestrateur** | [`run_all.py`](../../python/lexicon_pipeline/run_all.py) | Exécution séquentielle horodatée `01 → 05` + `pytest` + `check_consistency.py --strict` (+ `--with-lean`), garde anti-écrasement des configs et contrôle `APPROVED` | Tous les scripts et garde-fous ci-dessus | Journal d'exécution horodaté & empreintes SHA-256 finales | Code orchestrateur suivi |

---

## 2. Commandes de reproduction en une ligne

Depuis la racine du compendium (avec les sources tierces autorisées présentes dans `data/raw/` conformément à [`../../DATA_PROVENANCE.md`](../../DATA_PROVENANCE.md)) :

- **Exécution complète reproductible (pipeline `01 → 05` + 19 tests `pytest` + garde-fou `--strict`) :**
  ```bash
  python python/lexicon_pipeline/run_all.py
  ```
- **Exécution complète incluant la compilation mécanique du noyau Lean 4 (`lake build`) :**
  ```bash
  python python/lexicon_pipeline/run_all.py --with-lean
  ```
- **Vérifications unitaires isolées :**
  ```bash
  python -m pytest -v python/
  python scripts/check_consistency.py --strict
  lake build
  ```

> **Protection des configurations éditées manuellement :** `run_all.py` n'écrase **jamais** les fichiers de `data/config/` (`z_plus_metaphor_exclusions.csv`, `fr_en_bridge_overrides.csv`, `canonical_z0_z2_anchors.json`, `dima_class_to_subsector_109.yaml`) et vérifie leurs empreintes SHA-256 avant/après exécution ainsi que `clinical_review_status == "APPROVED"`. La régénération explicite des fichiers de configuration exige `--overwrite-config`.

---

## 3. Tableau récapitulatif des effectifs (partition 100 % sans perte)

L'ingestion de DIMA 1 (`1 401` lignes brutes) et DIMA 2 (`1 972` lignes brutes) totalise **`3 373` lignes brutes**, consolidées sans perte en **`3 342` entrées uniques** sur la clé `(lemme_norm, part_disc, classe, categ)` (avec priorité `Z_PLUS_ACTIVE > Z_PLUS_SATELLITE > Z_MINUS_RESERVE > NON_LEXICAL_DISCARD`).

| Catégorie / Route | Origine & étape | Effectif | Part sur `3 342` DIMA | Ventilation / Détail | Artefact cible |
| :--- | :--- | ---: | ---: | :--- | :--- |
| **`Z_PLUS_ACTIVE`** | MP1c → MP3b → MP4 ($Z \in \{3, 4, 5\}$) | **542** | 16.22 % | `213` à $Z=3$, `193` à $Z=4$, `136` à $Z=5$ (unigrammes standard `ExpAffect`) | `lexicon_v3_master.parquet` |
| **`Z_PLUS_SATELLITE`** | MP1c → MP3b → MP4 ($Z \in \{3, 4, 5\}$) | **940** | 28.13 % | `384` à $Z=3$, `383` à $Z=4$, `173` à $Z=5$ (`VERB`, locutions MWE, `fam`/`vx` ; `0` orphelin) | `lexicon_v3_master.parquet` |
| **Bascule clinique MP3b → $-Z$** | MP3b (`move_to_z_minus_reserve`) | **12** | 0.36 % | `7` actives + `5` satellites sur 5 classes épistémiques/axiologiques (`Croyance`, `Croyance relig`, `Incrédulité`, `Incrédulité relig`, `Pudeur`) | Hors projection $Z_+$ |
| **Réserve $-Z$ (`Z_MINUS_RESERVE`)** | MP1b/c (`dima_z_minus_reserve`) | **1 367** | 40.90 % | `743` `CausAffect`, `302` `ObjAffect`, `138` `HumAffect`, `119` `ComportAffect`/`ParoleAffect`, `65` `CaractAffect` | `dima_z_minus_reserve.parquet` |
| **Écartés non lexicaux (`NON_LEXICAL_DISCARD`)** | MP1b/c | **481** | 14.39 % | `462` `GRAMMATICAL_ADV_PREP` (`ADVERB`, `PREP`, `ADVPREP`, `ADJRELAT`, ...) + `19` `META_CLASSIFIER` | `dima_normalized.parquet` |
| **Total DIMA dédupliqué** | **Conservation exacte** | **3 342** | **100.00 %** | `542 + 940 + 12 + 1 367 + 481 = 3 342` | `dima_normalized.parquet` |
| **États verrouillés Lean 4** | MP3 → MP4 (hors DIMA) | **14** | — | `11` canoniques $Z \in \{0, 1, 2\}$ (`Point de Veille`, `Surprise`, `Anticipation`, 8 prototypes) + `3` opérateurs centraux $Z \in \{3, 4, 5\}$ (`Émoi`, `Réserve`, `Recul`) | `lexicon_v3_master.parquet` |
| **Table maître `lexicon_v3_master`** | **Total projeté** | **1 496** | — | `14` verrouillés Lean 4 + `542` `Z_PLUS_ACTIVE` + `940` `Z_PLUS_SATELLITE` | `lexicon_v3_master.parquet` |

---

## 4. Résultats clés des Micro-Passes (MP2, MP4, MP5, MP6)

### 4.1 MP2 — Calibrage psychométrique FANCat ↔ NRC-VAD v2.1 & Dominance orthogonale $D_{\perp}$
- **Calibrage linéaire FANCat (1–9) → NRC-VAD $[-1, +1]$ ($N = 976$ paires exactes sur glose anglaise) :**
  - **Valence :** $r = 0.7872$ ($p = 1.12 \times 10^{-206}$), $\rho = 0.7456$, $R^2 = 0.6197$ ; $V_{\text{harm}} = -1.125610 + 0.231360 \cdot V_{\text{FAN}}$.
  - **Arousal :** $r = 0.5924$ ($p = 1.65 \times 10^{-93}$), $\rho = 0.5489$, $R^2 = 0.3509$ ; $A_{\text{harm}} = -1.058466 + 0.207195 \cdot A_{\text{FAN}}$.
- **Résidualisation orthogonale de la Dominance ($N = 54\,801$ termes NRC-VAD v2.1) :**
  - Avant résidualisation : $r(V, D) = 0.4730$ ($R^2 = 0.2237$, $\hat{\alpha} = 0.045167$, $\hat{\beta} = 0.411128$).
  - Après projection $D_{\perp} = \frac{D - (\hat{\alpha} + \hat{\beta} V)}{\max|\varepsilon|}$ : $r(V, D_{\perp}) = -5.516 \times 10^{-16}$ (`PASS`, borné dans $[-1, +1]$).
- **Qualité du pont FR→EN :** `96.36 %` d'ancrage direct sur `Z_PLUS_ACTIVE` (`529/549` avant filtrage MP3b ; `0/76` classe sous `30 %` ; `0` homographe FANCat parasite).

### 4.2 MP4 — Projection sur la surface pleine $L_1$ & séparation radiale en $A$
- **Invariants géométriques & Option 1A :** `1 496/1 496` respectent $\|x\|+\|y\| \le 2\lfloor Z \rfloor - 2$ (excès max `0.00e+00`) ; `1 429/1 429` périphériques DIMA vérifient $\|u_X\|+\|u_Y\| = 1$ et $A_{\text{norm}} \in [0.15, 1.00]$ ; `607/607` latéraux respectent la garde $\delta = 0.05$ (`[0.0500, 0.4500]`) ; `apportionRay` 100 % idempotent (`84/84` points entiers sur $Z \in \{2..5\}$) ; `0` violation Option 1A (`0` aversif en $Y > 0$) ; `0` chevauchement d'étiquettes sur les 3 figures 300 dpi ([`surface_Z3.png`](surface_Z3.png), [`surface_Z4.png`](surface_Z4.png), [`surface_Z5.png`](surface_Z5.png)).
- **Séparation radiale en activation autonome $A$ (tests de Mann-Whitney $U$ sur `Z_PLUS_ACTIVE`, lemmes uniques) :**
  - **Contraste Q3 ($Y < 0$, haute activation vs basse activation) :** médiane `0.8405` (IQR `0.0995`, $n=5$) vs `0.3837` (IQR `0.1813`, $n=4$), $U = 20.0$, $p_{\text{unilat}} = 9.7255 \times 10^{-3}$, **$r_{\text{rb}} = +1.0000$**.
  - **Contraste Q1/Q4 (états positifs haute vs basse activation) :** médiane `0.8699` (IQR `0.1523`, $n=4$) vs `0.2460` (IQR `0.0754`, $n=5$), $U = 20.0$, $p_{\text{unilat}} = 9.7255 \times 10^{-3}$, **$r_{\text{rb}} = +1.0000$**.

### 4.3 MP5 — Antagonisme involutif $\mathcal{A}$ & typologie des conflits DIMA
- **Vérification mécanique de $\mathcal{A}$ :** involutivité exacte $\mathcal{A}(\mathcal{A}(p)) = p$ sur `1 496/1 496` entrées (rayons continus et couronnes entières), échange controlatéral $|X| \leftrightarrow |Y|$ sur `607/607` latéraux, `59` points fixes (`centralOperator`).
- **Appariement Top-3 découplé ($w_{|\Delta A|} = 0.0$) :** `550` sources (`8` prototypes $Z=2$ + `542` `Z_PLUS_ACTIVE`) → `1 568` paires (`86.2 %` `same_Z_exact` sur les `529` actifs périphériques). Les régimes `iso_energetic` (`842` paires, `54.4 %`) et `asymmetric_arousal` (`705` paires, `45.6 %`) coexistent sans pénalité.
- **Audit croisé DIMA (`3 284` paires antonymiques dans `Z_PLUS_ACTIVE`, dont `59` `Entrées antonymes`) :**

| Catégorie analytique | Paires (`Z_PLUS_ACTIVE`) | Part (%) | Paires `Entrées antonymes` | Part `EA` (%) |
| :--- | ---: | ---: | ---: | ---: |
| `CONGRUENT_EXACT` | 498 | 15.2 % | 9 | 15.3 % |
| `CONGRUENT_CROSS_Z` | 623 | 19.0 % | 3 | 5.1 % |
| `CENTRAL_VS_CONTRALATERAL` | 150 | 4.6 % | 1 | 1.7 % |
| `INTRA_SECTOR_OR_AROUSAL_CONTRAST` | 131 | 4.0 % | 8 | 13.6 % |
| `OTHER_FUNCTIONAL_DIVERGENCE` | 1 882 | 57.3 % | 38 | 64.4 % |
| **Total** | **3 284** | **100.0 %** | **59** | **100.0 %** |

### 4.4 MP6 — Exports Web séparés par licence & tests bloquants
- **Export public CC-BY-4.0 ([`data/processed/cartograffect_lexicon_v3_web_public.json`](../../data/processed/cartograffect_lexicon_v3_web_public.json)) :** versionnable et synchronisable, contenant exclusivement la fondation canonique Lean 4 ($Z \in \{0,1,2\}$), les 3 opérateurs centraux ($Z \in \{3,4,5\}$), les 17 `FunctionalSubsector` + Tableau 1b, les métriques agrégées anonymisées, la démarcation épistémique et les empreintes SHA-256 de `DATA_PROVENANCE.md` (`0` lemme brut DIMA, `0` score brut FANCat/NRC-VAD).
- **Export local complet (`data/processed/cartograffect_lexicon_v3_web_local_full.json`) :** ignoré dans `.gitignore`, réservé au développement local / D3.js (`1 496` entrées indexées par `(Z, subsector_id, ring_A)` + Top-3 antagonistes).
- **Validation automatisée :** `19/19` tests `pytest` (dont `test_web_public_payload_no_third_party_leak`), `lake build` au vert et `python scripts/check_consistency.py --strict` (`PASS`).

---

## 5. Démarcation épistémique stricte v3.0.0

Conformément à [`../../DECISIONS_V3.md`](../../DECISIONS_V3.md) et [`../../FORMAL_AUDIT_PACK.md`](../../FORMAL_AUDIT_PACK.md) :

1. **Cœur normatif formel (`canonical_core` — Strate 0, $Z \in \{0, 1, 2\}$) :**
   - Formalisé et prouvé mécaniquement sous **Lean 4** (`Cartograffect/`, `8` modules normatifs, `148` théorèmes substantiels / `169` déclarations exportées, `0 sorry`, `0 native_decide`, `0` axiome personnalisé), avec bijection $2 \times 2$ de Rolls strictement bornée à $Z = 2$.
   - **Indépendant de toute ressource lexicale ou psychométrique externe** (DIMA, FANCat, NRC-VAD).
2. **Taxonomie structurée de l'Étude 1 (`structured_taxonomy_study1` — Strate 1, $Z \in \{3, 4, 5\}$) :**
   - Structurée par les `17` `FunctionalSubsector` (`8` paires conjuguées + centre fixe), la surface pleine $\|x\|+\|y\| \le 2\lfloor Z \rfloor - 2$ et le canal autonome $A$.
   - Le présent lexique projeté relève de l'exploration lexicale pré-enregistrée de l'Étude 1 (**statut `V3 = 0`** : aucune validation empirique comportementale ou clinique externe n'est encore revendiquée à ce stade).

---

## 6. Feuille de route prête pour la Phase II (pendant cognitif / axiologique $-Z$)

Le routage bi-hémisphérique sans perte (MP1b/c + MP3b) a constitué et isolé dès maintenant la matière première structurée de la future **Phase II ($-Z$)** sans aucune perte d'information et sans altérer le cœur $Z_+$ :

- **Corpus source prêt à l'emploi :** `data/processed/dima_z_minus_reserve.parquet` (`1 367` entrées directement routées en MP1c) + les `12` entrées épistémiques/axiologiques basculées lors de l'arbitrage clinique MP3b (`7` actives + `5` satellites sur `Croyance`, `Croyance relig`, `Incrédulité`, `Incrédulité relig`, `Pudeur`), soit **`1 379` entrées structurées** typées par `pruning_bucket` et `type`.
- **Ventilation fonctionnelle disponible pour la Phase II :**
  1. `Z_MINUS_CAUSAFFECT` (`743` entrées, `CausAffect`) — prédicats causaux / inducteurs d'affect.
  2. `Z_MINUS_OBJAFFECT` (`302` entrées, `ObjAffect`) — propriétés évaluatives / axiologiques attribuées à l'objet.
  3. `Z_MINUS_HUMAN_ROLE` (`138` entrées, `HumAffect`) — rôles humains, postures intersubjectives et statuts agentiques.
  4. `Z_MINUS_BEHAVIOR_SPEECH` (`119` entrées : `103 ComportAffect` + `16 ParoleAffect`) — manifestations comportementales et actes de parole expressifs.
  5. `Z_MINUS_TRAIT_CARACT` (`65` entrées, `CaractAffect`) — traits dispositionnels stables et vertus/vices caractériels.
  6. **Frontières épistémiques/axiologiques MP3b (`12` entrées)** — croyance, foi, incrédulité, pudeur.
- **Principes directeurs Phase II :** lecture exclusive depuis `dima_z_minus_reserve.parquet` et `dima_normalized.parquet` (zéro re-ingestion manuelle des classeurs Excel), formalisation préalable de la géométrie cognitive/axiologique $-Z$ en annexe dédiée sans modification du cœur normatif $Z_+$ (`Cartograffect/`), et maintien strict du cloisonnement des licences (`DATA_PROVENANCE.md` + séparation export public CC-BY-4.0 / export local dev).
