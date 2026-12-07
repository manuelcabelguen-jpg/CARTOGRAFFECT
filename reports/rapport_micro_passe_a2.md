# Rapport Micro-passe A2 — Rapatriement clinique Z6-Z7 & Réparation des paires

- **Statut global** : `GO_PASS`
- **Règles A2** : `config/rules_repatriation_z67.json` (`validation_status = PENDING_HUMAN_REVIEW_BEFORE_A3`)

## 1. Réconciliation globale du noyau (677 lignes)

| Strate / Ensemble | Effectif | Détail |
|---|---:|---|
| Ancres Base 86 (`Z ∈ {0..5}`) | 86 | 6 centres + 80 périphériques |
| Compléments natifs `Z ∈ {0..5}` | 376 | Après purge/quarantaine A1 (38) |
| Termes rapatriés `RAPATRIE_Z67` | 120 | Projetés vers `Z_86 ∈ {3..5}` (dont 23 overrides documentés) |
| **Grille active Base 86 A2** | **582** | **100 % en `Z_86 ∈ {0..5}`** |
| Quarantaine non affective totale | 44 | 38 (A1) + 6 (Z6-Z7) |
| Archive hors champ clinique Z6-Z7 | 51 | Mystique / ontologique / contemplatif / hors clinique |
| **Total noyau réconcilié** | **677** | `582 + 44 + 51 = 677` (0 perte silencieuse) |

## 2. Évolution du taux d'ancres vides (Base 86)

| Jalon | Ancres vides | Taux | Commentaire |
|---|---:|---:|---|
| Avant A1 (brut `Z <= 5`, 500 lignes) | 18 / 86 | 20.9 % | Baseline structurelle brute |
| Après A1 (grille clinique `Z <= 5`, 462 lignes) | 21 / 86 | 24.4 % | +3 ancres vidées par quarantaine A1 (`Assurance`, `Panique`, `Admiration`) |
| **Après A2 (rapatriement Z6-Z7 + réinjections Z0–Z2, 582 lignes)** | **8 / 75** | **10.7 %** | **−10 ancres vs brut (−13 vs A1) ; 11 ancres canoniques Z0–Z2 pures** |

- **13 ancres nouvellement peuplées par A2** : Panique, Aplomb, Retrait, Assurance, Défiance, Épanouissement, Puissance, Impuissance, Engagement, Injustice, Sécurité, Fermeture, Désespoir
- **8 ancres peuplables (Z3–Z5) demeurant sans complément après A2** : Ennui, Vide, Admiration, Invulnérabilité, Désenchantement, Intolérance, Patience, Justice
- **11 ancres canoniques pures en `Z0–Z2` (0 satellite)** : Point de Veille, Surprise, Anticipation, Joie, Tristesse, Peur, Courage, Colère, Calme, Désir, Dégoût

## 3. Répartition des modulateurs cliniques (`RAPATRIE_Z67`, n = 120)

| Modulateur clinique | Effectif |
|---|---:|
| `alerte_somatique` | 8 |
| `chronicisation_thymique` | 36 |
| `cible_therapeutique` | 19 |
| `inhibition_motrice` | 11 |
| `intensite_paroxystique` | 35 |
| `specialisation_relationnelle` | 11 |

## 4. Audit et réparation des paires involutives

| Périmètre | Total | `PAIRE_ACTIVE_BASE86` | `PAIRE_ORPHELINE_ARCHIVEE` | `PAIRE_ORPHELINE_QUARANTAINE_A1` | `PAIRE_ARCHIVEE_HORS_CLINIQUE` |
|---|---:|---:|---:|---:|---:|
| `Z05_INTERNE` | 101 | 76 | 0 | 25 | 0 |
| `CROSS_Z5_Z67` | 19 | 15 | 4 | 0 | 0 |
| `Z67_INTERNE` | 14 | 11 | 1 | 0 | 2 |
| `Z67_ANCRES_L176` | 46 | 15 | 17 | 0 | 14 |

- **Total liens orphelins cassés proprement et loggués** : `47` (`paires_involutives_ruptures_log.csv`).
- **Paires actives pointant vers un terme archivé ou inexistant** : `0`.

## 5. Points d'arbitrage soumis à validation humaine avant Micro-passe A3

- **Validation requise de `config/rules_repatriation_z67.json`** (`validation_status = PENDING_HUMAN_REVIEW_BEFORE_A3`).
- **2 extensions d'override à confirmer** (`origine_regle = exception_clinique_extension_a_valider_a2`) : CARTO_0471:Contentement->Satisfaction, CARTO_0474:Détresse->Désespoir.
- **20 termes complémentaires archivés hors clinique** (`origine_regle = archive_complementaire_hors_clinique_a2`) et **1 extension de quarantaine** (`CARTO_0485` `méforme` en symétrie de `forme`).
