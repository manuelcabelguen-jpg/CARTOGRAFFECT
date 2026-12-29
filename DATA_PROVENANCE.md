# DATA_PROVENANCE — Traçabilité & Retrait des Jeux de Données Tiers (Standard FAIR4RS — v3.1.0)

**Compendium :** CARTOGRAFFECT (`v3.1.0`, manuscrit clinique `v3.0.0`) · **Licence de ce document :** `CC-BY-4.0` ([`LICENSE-CC-BY-4.0.md`](LICENSE-CC-BY-4.0.md))

Conformément aux principes **FAIR4RS**, **aucun jeu de données brut ou dérivé issu de corpus tiers n'est stocké, suivi ou requis sur les branches `main` et `feat/v3.1-option-a2-kinetics`**. À la suite du nettoyage complet des tentatives lexicales antérieures (`extensions/lexicon/`, `archive/deprecated_synthetic_v2/`, `python/raw_db_consolidation/`, `Base 86 / Atlas D4`), le compendium `v3.1.0` — y compris l'extension vérifiée **`Cartograffect/TaxonomyVoieB246.lean`** (`11 ⊂ 86 ⊂ 246`) et le **visualiseur canonique Tableau 1b 2D/3D** (`exports/cartograffect_tableau1b_2d3d.html`, `exports/tableau1b_v3.json`) — ne dépend d'**aucun corpus lexical tiers externe**.

> [!NOTE]
> **Périmètre épistémique `v3.1.0` (`0` corpus tiers, séparation stricte 2 périmètres `AGPL-3.0-or-later` / `CC-BY-4.0`) :** Le cœur normatif Lean 4 (`Cartograffect/`, 8 modules normatifs, 148 théorèmes substantiels / 169 déclarations exportées), les trois extensions vérifiées dédiées hors cœur (`PredictiveEngineCanonical.lean`, `16 + 5 = 21` déclarations ; `Cartograffect/AllostaticKinetics.lean`, Option A2-β, `11` déclarations ; `Cartograffect/TaxonomyVoieB246.lean`, `S4-b2`, `14` déclarations, chaîne `11 ⊂ 86 ⊂ 246`), le moteur Python exact (`python/cartograffect_predictive_engine.py`, 11 tests unitaires + 6 tests cinétiques Option A2-β) et le visualiseur **Cartograffect Tableau 1b 2D/3D** (`exports/tableau1b_v3.json`, `110` repères sur `Z ∈ {0..5}`) dérivent exclusivement de l'architecture formelle et du manuscrit [`docs/01-Article_Cartograffect.md`](docs/01-Article_Cartograffect.md) (**zéro corpus tiers externe, zéro clause non commerciale**).

---

## 1. Historique de traçabilité et retrait des corpus tiers sur `main` / `v3.1.0` (`V3 = 0`)

Les corpus tiers ci-dessous avaient été utilisés dans des pipelines exploratoires antérieurs (`extensions/lexicon/`, `raw_db_consolidation/`, `Base 86`), intégralement retirés de `main` et de `feat/v3.1-option-a2-kinetics`. Leurs références canoniques restent consignées ici uniquement pour la traçabilité bibliographique et FAIR4RS :

| Identifiant local historique (purgé de `main`) | Jeu de données & référence canonique | URL source canonique | Licence d'origine | Statut sur `main` / `v3.1.0` |
| :--- | :--- | :--- | :--- | :--- |
| `NRC-VAD-Lexicon-v2.1.txt` | **NRC Valence, Arousal, and Dominance (NRC-VAD) Lexicon v2.1** — Mohammad, S. M. (2018), *ACL 2018*, pp. 174–184 | https://saifmohammad.com/WebPages/nrc-vad.html *(publication : https://aclanthology.org/P18-1017/)* | **NRC Research License** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |
| `DIMA_GROUPE_1_v35-new.xlsx` | **DIMA — Dictionnaire électronique des Mots d'Affect, Groupe 1 (Catégorie I)** — Le Pesant, D. (2023), MoDyCo (CNRS UMR 7114 / Université Paris Nanterre) | https://modyco.fr/ *(ouvrage de référence : Classiques Garnier, 2023)* | **Droits d'auteur réservés** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |
| `DIMA_GROUPE_2_v35-new.xlsx` | **DIMA — Dictionnaire électronique des Mots d'Affect, Groupe 2 (Catégorie II)** — Le Pesant, D. (2023), MoDyCo (CNRS UMR 7114 / Université Paris Nanterre) | https://modyco.fr/ *(ouvrage de référence : Classiques Garnier, 2023)* | **Droits d'auteur réservés** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |
| `FANCatdatabaseRevisee.xlsx` | **FANCat — French Affective Norms for ten discrete emotion Categories** — Ric, F., Alexopoulos, T., Muller, D., & Aubé, B. (2013), *Behavior Research Methods*, 45(2), 414–421 | https://doi.org/10.3758/s13428-012-0276-z | **Matériel supplémentaire académique** (non redistribuable) | **Retiré / Purgé** — zéro dépendance active |

---

## 2. Branche opérationnelle isolée (Base 86 / Normothymie)

Le chantier opérationnel **Base 86 / Normothymie** (incluant des exports dérivés annotés à partir de ces corpus externes, strictement non redistribuables à l'état brut) demeure **isolé hors de `main` et de `v3.1.0` sur la branche dédiée `feat/lexicon176-radial-surface`**.

- Le détail de la provenance, des sommes de contrôle et de la délimitation juridique propre à ces exports dérivés (usage de recherche et clinique non commercial uniquement, sous réserve des licences amont des corpus tiers ci-dessus) est documenté dans le fichier `DATA_PROVENANCE.md` de cette branche isolée (`feat/lexicon176-radial-surface:DATA_PROVENANCE.md`).
- Ce périmètre isolé n'affecte **jamais** les branches `main` ni `feat/v3.1-option-a2-kinetics`, ni aucun fichier de code source (`AGPL-3.0-or-later`), ni les textes, le manuscrit et les tables propres de l'auteur (`CC-BY-4.0`), ni le site web public `www.cartograffect.com`.
