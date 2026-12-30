# Protocole de collecte empirique ESM — Normothymie dynamique (`CANON86`)

**Licence de la documentation et des gabarits :** `CC-BY-4.0` (`LICENSE-CC-BY-4.0.md`)  
**Licence du code d'analyse compagnon :** `AGPL-3.0-or-later` (`LICENSE`)  
**Statut / intégration :** Intégré sur `main` (`v3.1.0`, `0` corpus tiers, `0` clause NC — l'ancienne branche Base 86 dérivée tiers `feat/lexicon176-radial-surface` a été retirée).  
**Source canonique des 86 ancres :** `Cartograffect/TaxonomyVoieB246.lean` (`CANON86`, Option 1A / `S5`, `0` fichier `.xlsx`).  
**Statut épistémique :** Pré-collecte (`V3 = 0` donnée humaine collectée).  
**Avertissement heuristique :** Ces variables et indicateurs opérationnalisent la flexibilité dynamique sur la géométrie pure `L1` de `CANON86` à titre purement descriptif et de recherche ; ils **ne constituent pas un instrument diagnostique** ni une classification nosographique clinique.

---

## 1. Objectif et positionnement non circulaire

Ce protocole définit le gabarit minimal de collecte par *Experience Sampling Method* (ESM / EMA) permettant d'alimenter directement le module `python/normothymie_metrics.py` via `map_esm_to_base86()`.

Pour éviter toute circularité sémantique entre les étiquettes lexicales de la Base 86 et les coordonnées `(X, Y, Z)` (manuscrit §8.2 ; `protocols/STAGE1_REGISTERED_REPORT_STUDY1.md`), les deux gradients continus (`controllabilite_Y_cont`, `revisabilite_X_cont`), la profondeur d'horizon (`horizon_objet_Z`) et l'activation subjective (`intensite_subjective`) sont **recueillis indépendamment et en amont** de toute sélection lexicale (`terme_choisi_base86`).

---

## 2. Schéma d'échantillonnage temporel (ESM)

- **Fréquence :** `5` signaux semi-aléatoires par jour pendant `7` à `14` jours (`35` à `70` signaux par participant).
- **Espacement minimal :** `90` minutes entre deux signaux consécutifs ; fenêtre d'ouverture de réponse de `20` minutes afin de préserver la validité écologique.
- **Horodatage :** ISO-8601 (`YYYY-MM-DDTHH:MM:SS`), trié chronologiquement par `participant_id`.

---

## 3. Dictionnaire des variables (`data/templates/esm_normothymie_template.csv`)

| Colonne | Type / Domaine | Ordre | Rôle et règle de codage |
|---|---|---|---|
| `participant_id` | Chaîne anonyme | Méta | Identifiant pseudonyme du participant (ex. `PART_EXEMPLE_01`). |
| `signal_timestamp` | ISO-8601 | Méta | Date et heure exactes du signal complété. |
| `controllabilite_Y_cont` | `[-3.0, +3.0]` ou `NS` | **Item 1** | **Contrôlabilité instrumentale perçue** (*« Dans quelle mesure sentez-vous pouvoir agir concrètement pour modifier cette situation ? »* ; `-3` = aucune prise d'action / limite objective, `+3` = pleine prise instrumentale). Case dédiée **`NS`** si non saillant. |
| `revisabilite_X_cont` | `[-3.0, +3.0]` ou `NS` | **Item 2** | **Révisabilité estimée des croyances** (*« Dans quelle mesure sentez-vous pouvoir réviser ou intégrer votre compréhension de ce qui arrive ? »* ; `-3` = modèle bloqué / irrévisable, `+3` = modèle ouvert / révisable). Case dédiée **`NS`** si non saillant. |
| `horizon_objet_Z` | `Z0`..`Z5` (ou `NA`) | **Item 3** | **Profondeur temporelle / abstraction de l'objet** : `Z0` = veille calme sans écart saillant ; `Z1` = rupture / surprise immédiate sans orientation ; `Z2` = réaction sensorimotrice immédiate ; `Z3` = épisode situé / cause immédiate ; `Z4` = modèle de soi / relationnel ; `Z5` = vision globale du monde / humeur durable. |
| `intensite_subjective` | `[0, 10]` | **Item 4** | **Contrôle discriminant** (mobilisation allostatique transversale `A`, Option 1A / Option A1 `v3.0.0`, paramètre scalaire interne `allostaticMobilization : Nat` découplé de `(X, Y, Z)` ; dérivation cinétique différée à Option A2 `v3.1`) : intensité corporelle / mobilisation perçue indépendante de `Z` et de `Y`. |
| `terme_choisi_base86` | Chaîne (optionnelle) | **Item 5** | Terme choisi librement *a posteriori* (pour contrôle de concordance externe uniquement ; jamais utilisé dans le calcul de `(X, Y, Z)`). |
| `contexte_code` | Catégorie courte | **Item 6** | Code de situation écologique (ex. `repos_matin`, `obstacle_tache`, `pause_reflexive`). |

### Distinction critique `NS` vs `0` vs `NA` (manuscrit §8.2)
- **`NS` (Non saillant)** : case explicite indiquant que le gradient considéré n'est pas activé au-dessus du seuil de saillance (`0.0` sur l'axe correspondant, permettant d'identifier les positions axiales et les centres opérateurs).
- **`0` (Neutre / ambivalent)** : le gradient est saillant mais équilibré entre pôles.
- **`NA` / vide sur `horizon_objet_Z`** : signal manqué (exclu proprement de la trajectoire par `map_esm_to_base86()`, comptabilisé dans `n_missed_signals`).

---

## 4. Passage continu → discret Base 86 (`map_esm_to_base86`)

La fonction `map_esm_to_base86()` dans `python/normothymie_metrics.py` convertit tout CSV conforme à ce gabarit en trajectoire `[(t, X_t, Y_t, Z_t), ...]` :

1. Pour `Z0` et `Z1`, la coordonnée est fixée à `(0, 0, 0)` (`Point de Veille`) ou `(0, 0, 1)` (`Surprise`).
2. Pour `Z ∈ {2, 3, 4, 5}`, si `X_cont` et `Y_cont` valent `0` (`NS`), l'état est projeté sur le centre opérateur `(0, 0, Z)`.
3. Sinon, `project_continuous_to_base86(x_cont, y_cont, Z)` répartit exactement le rayon `R(Z) = 2Z - 2` au prorata de `(|x_cont|, |y_cont|)` en préservant le signe des gradients (règle idempotente de répartition proportionnelle `apportionRay`, section 5.2).
4. Chaque point projeté est validé sur les 86 coordonnées `L1` de la Base 86, puis directement analysé par les 5 indicateurs de `NormothymieMetrics` — exactement le même pipeline que pour les trajectoires simulées.

---

## 5. Exemple d'exécution reproductible

```python
from python.normothymie_metrics import NormothymieMetrics, map_esm_to_base86

trajectories, meta = map_esm_to_base86(
    "data/templates/esm_normothymie_template.csv",
    return_metadata=True,
)
metrics = NormothymieMetrics(n_bootstrap=500, seed=42)
summary = metrics.summary(trajectories["PART_EXEMPLE_01"])
print(summary["vecteur_5_indicateurs"])
```

---

## 6. Articulation avec les prédictions empiriques P2 et P3

- **Prédiction P2 (instabilité axiale asymétrique)** : les observations où un seul gradient est saillant (`NS` sur l'autre axe, `Z >= 2`) permettent de mesurer directement la durée de résidence axiale et le ratio `P(axiale -> diagonale) / P(diagonale -> axiale)` (`axial_instability_index`), avec contrôle de la fréquence marginale d'occupation.
- **Prédiction P3 (inertie hiérarchique)** : la variable `horizon_objet_Z` (`Z0..Z5`), recueillie indépendamment de l'étiquette lexicale et contrôlée face à `intensite_subjective` (discriminant), permet de tester la progression de persistance temporelle `sejour_Z3 < sejour_Z4 < sejour_Z5` et le taux de dissipation allostatique `tau_dissipation` vers `(0, 0, 0)`.
