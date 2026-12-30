# DATA_PROVENANCE — Traçabilité & Retrait des Jeux de Données Tiers (Standard FAIR4RS — v3.1.0)

**Compendium :** CARTOGRAFFECT (`v3.1.0`, manuscrit clinique `v3.0.0`) · **Licence de ce document :** `CC-BY-4.0` ([`LICENSE-CC-BY-4.0.md`](LICENSE-CC-BY-4.0.md))

Conformément aux principes **FAIR4RS**, **aucun jeu de données brut ou dérivé issu de corpus tiers n'est stocké, suivi ou requis sur `main`**. À la suite du nettoyage complet des tentatives lexicales antérieures (`extensions/lexicon/`, `archive/deprecated_synthetic_v2/`, `python/raw_db_consolidation/`, `Base 86 / Atlas D4`), le compendium `v3.1.0` — y compris l'extension vérifiée **`Cartograffect/TaxonomyVoieB246.lean`** (`11 ⊂ 86 ⊂ 246`), le module propre **Normothymie / ESM** (`CANON86`, `docs/protocole_esm_base86.md`, `python/normothymie_metrics.py`) et le **visualiseur canonique Tableau 1b 2D/3D** (`exports/cartograffect_tableau1b_2d3d.html`, `exports/tableau1b_v3.json`) — ne dépend d'**aucun corpus lexical tiers externe**.

> [!NOTE]
> **Périmètre épistémique `v3.1.0` (`0` corpus tiers, séparation stricte 2 périmètres `AGPL-3.0-or-later` / `CC-BY-4.0`) :** Le cœur normatif Lean 4 (`Cartograffect/`, 8 modules normatifs, `162` théorèmes substantiels / `183` déclarations exportées ; tag `v3.0.1` `d4bda0d` figé à `148/169`), les trois extensions vérifiées dédiées hors cœur (`PredictiveEngineCanonical.lean`, `16 + 5 = 21` déclarations ; `Cartograffect/AllostaticKinetics.lean`, Option A2-β, `15` déclarations ; `Cartograffect/TaxonomyVoieB246.lean`, `S4-b2`, `26` déclarations, chaîne `11 ⊂ 86 ⊂ 246`), le moteur Python exact (`python/cartograffect_predictive_engine.py`, `14` tests unitaires + `7` tests cinétiques Option A2-β), le protocole propre Normothymie / ESM (`CANON86`, `7` tests) et le visualiseur **Cartograffect Tableau 1b 2D/3D** (`exports/tableau1b_v3.json`, `110` repères sur `Z ∈ {0..5}`) dérivent exclusivement de l'architecture formelle et du manuscrit [`docs/01-Article_Cartograffect.md`](docs/01-Article_Cartograffect.md) (**zéro corpus tiers externe, zéro clause non commerciale**).

---

## 1. Historique de traçabilité et retrait des corpus tiers sur `main` / `v3.1.0` (`V3 = 0`)

Les corpus tiers ci-dessous avaient été utilisés dans des pipelines exploratoires antérieurs (`extensions/lexicon/`, `raw_db_consolidation/`, `Base 86`), intégralement retirés de `main`. Leurs références canoniques restent consignées ici uniquement pour la traçabilité bibliographique et FAIR4RS :

| Identifiant local historique (purgé de `main`) | Jeu de données & référence canonique | URL source canonique | Licence d'origine | Statut sur `main` / `v3.1.0` |
| :--- | :--- | :--- | :--- | :--- |
| `NRC-VAD-Lexicon-v2.1.txt` | **NRC Valence, Arousal, and Dominance (NRC-VAD) Lexicon v2.1** — Mohammad, S. M. (2018), *ACL 2018*, pp. 174–184 | https://saifmohammad.com/WebPages/nrc-vad.html *(publication : https://aclanthology.org/P18-1017/)* | **NRC Research License** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |
| `DIMA_GROUPE_1_v35-new.xlsx` | **DIMA — Dictionnaire électronique des Mots d'Affect, Groupe 1 (Catégorie I)** — Le Pesant, D. (2023), MoDyCo (CNRS UMR 7114 / Université Paris Nanterre) | https://modyco.fr/ *(ouvrage de référence : Classiques Garnier, 2023)* | **Droits d'auteur réservés** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |
| `DIMA_GROUPE_2_v35-new.xlsx` | **DIMA — Dictionnaire électronique des Mots d'Affect, Groupe 2 (Catégorie II)** — Le Pesant, D. (2023), MoDyCo (CNRS UMR 7114 / Université Paris Nanterre) | https://modyco.fr/ *(ouvrage de référence : Classiques Garnier, 2023)* | **Droits d'auteur réservés** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |
| `FANCatdatabaseRevisee.xlsx` | **FANCat — French Affective Norms for ten discrete emotion Categories** — Ric, F., Alexopoulos, T., Muller, D., & Aubé, B. (2013), *Behavior Research Methods*, 45(2), 414–421 | https://doi.org/10.3758/s13428-012-0276-z | **Matériel supplémentaire académique** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |

---

## 2. Retrait de l'ancienne branche Base 86 dérivée tiers & intégration propre Normothymie / ESM (`CANON86`)

L'ancien chantier opérationnel **Base 86** (contenant des exports dérivés annotés à partir de corpus externes et initialement isolé sur `feat/lexicon176-radial-surface`) a été **retiré** : seule la composante propre **Normothymie / ESM** (`docs/protocole_esm_base86.md`, `data/templates/esm_normothymie_template.csv`, `python/normothymie_metrics.py`, `scripts/simulate_normothymie_profiles.py`, `tests/test_normothymie_dynamics.py`), rebranchée directement sur **`CANON86`** (`Cartograffect/TaxonomyVoieB246.lean`, zéro fichier `.xlsx`, zéro corpus tiers, zéro clause NC), a été intégrée sur `main`.

- Aucun fichier actif du dépôt (`AGPL-3.0-or-later` / `CC-BY-4.0`) ni du site web public `www.cartograffect.com` ne contient de corpus tiers ni de restriction non commerciale (`NC`).
