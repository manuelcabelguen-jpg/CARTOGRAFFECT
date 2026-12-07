# Audit et révision des correspondances involutives par antonymie formelle (Z3 en priorité, synthèse Z4–Z5)

> *Support heuristique exploratoire d'audit et de révision lexicale par antonymie formelle (Base 86 CARTOGRAFFECT, Z3–Z5) — ne constitue pas un instrument diagnostique.*

## 1. Synthèse exécutive & critères appliqués

- **Statut de modification :** Rapport propositionnel en lecture seule — `config/d4_balanced_atlas.json` et `config/intermediate_anchors_z35.json` restent **strictement inchangés** avant validation.
- **Paires périphériques auditées :** **558** au total (`Z3 = 118`, `Z4 = 300`, `Z5 = 140`), plus **27** satellites centraux Z3 (`#12 Émoi`).
- **Bilan Z3 (118 paires périphériques) :** **28** `VALIDEE` | **54** `A_NORMALISER` | **17** `A_REAPPARIER` | **19** `A_RELOCALISER`.
- **Contrôle de bijection post-propositions :** `True` — **1250** termes distincts / **86** ancres canoniques intactes / **0** doublon (**139** nouveaux noms communs simples affectifs proposés).

### Rappel des 3 critères stricts
1. **Unité lexicale :** noms communs français simples non combinés (0 espace, 0 trait d'union, 0 apostrophe), singuliers et ressentis (*« éprouver / ressentir de la/du/de l'[X] »*, hors cognitif/situationnel/comportemental et hors registre argotique).
2. **Antonymie formelle bidirectionnelle :** alignement symétrique entre régimes CARTOGRAFFECT ($Y$ cinétique $C+ \leftrightarrow C-$ et NON valence hédonique ; $X$ épistémique $A- \leftrightarrow A+$ ; Congruence $A+C+ \leftrightarrow A-C-$ ; Compensation $A-C+ \leftrightarrow A+C-$).
3. **Cohérence d'axe / arête L1 :** repérage des termes mal localisés à réassigner sur une arête adjacente ou une strate/axe plus juste.

## 2. Orbite Z3_AXIAL — Ennui / Enthousiasme / Crainte / Curiosité (20 paires)

- **Validées :** 2 paire(s) · **À réviser (normaliser / réapparier / relocaliser) :** 18 paire(s).

### Paires actuelles validées

| Multiplet | Arête / Axe | Pôle A (`terme_a`) | Pôle B (`terme_b`) | Statut |
|---|---|---|---|---|
| `Z3_AXIAL__003` | #13 Enthousiasme ↔ #14 Ennui | **effervescence** | **atonie** | `VALIDEE` |
| `Z3_AXIAL__005` | #13 Enthousiasme ↔ #14 Ennui | **empressement** | **indolence** | `VALIDEE` |

### Paires à normaliser, réapparier ou relocaliser (propositions en noms communs simples)

| Multiplet | Pôle A → B actuels | Statut | Anomalie(s) détectée(s) | Proposition simple A ↔ B | Justification & relocalisation |
|---|---|---|---|---|---|
| `Z3_AXIAL__001` | #13 Enthousiasme « alacrité » ↔ #14 Ennui « langueur terne » | `A_RELOCALISER` | B: terme composé / multi-mots / trait d'union | **vigueur ↔ torpeur** | Relocaliser « alacrité » vers #13↔#18 (X+Y+) et supprimer le composé « langueur terne » ; opposition cinétique canonique vigueur (C+) ↔ torpeur (C−). **[Reloc → #13 Enthousiasme ↔ #18 Euphorie (ou axe #14 Ennui / #16 Curiosité selon calibration X+Y+)]** |
| `Z3_AXIAL__001` | #15 Crainte « apeurement » ↔ #16 Curiosité « hardiesse » | `A_RELOCALISER` | divergence de registre/axe | **timidité ↔ candeur** | Relocaliser « hardiesse » (X+Y+) et « apeurement » (#15↔#22) ; sur l'axe épistémique X pur, opposer timidité (fermeture A−) ↔ candeur (ouverture A+). **[Reloc → #15 Crainte ↔ #22 Effroi (X-Y-)]** **[Reloc → #16 Curiosité ↔ #24 Aplomb (X+Y+)]** |
| `Z3_AXIAL__002` | #14 Ennui « distraction » ↔ #13 Enthousiasme « ardeur créative » | `A_REAPPARIER` | A: non affectif ressenti (cognitif / attentionnel (détournement de l'attention, non affect ressenti)) ; B: terme composé / multi-mots / trait d'union | **ankylose ↔ zèle** | Supprimer « distraction » (attentionnel) et « ardeur créative » (composé) ; paire cinétique simple ankylose (C−) ↔ zèle (C+). |
| `Z3_AXIAL__002` | #16 Curiosité « engouement » ↔ #15 Crainte « appréhension » | `A_RELOCALISER` | divergence de registre/axe | **captivation ↔ appréhension** | Conserver « appréhension » (A−) sur #15 et relocaliser « engouement » (trop C+) en le remplaçant par captivation (aimantation épistémique A+ en C0). **[Reloc → #16 Curiosité ↔ #27 Attrait / #13 Enthousiasme (X+Y+)]** |
| `Z3_AXIAL__003` | #16 Curiosité « soif de savoir » ↔ #15 Crainte « appréhension cognitive » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **appétition ↔ frilosité** | Remplacer les deux composés LLM par appétition (élan épistémique A+) ↔ frilosité (retrait prudentiel A−). |
| `Z3_AXIAL__004` | #13 Enthousiasme « effervescence créatrice » ↔ #14 Ennui « lassitude morale » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **bouillonnement ↔ exténuation** | Réduire les deux composés en noms communs simples exacts : bouillonnement (C+) ↔ exténuation (C−). |
| `Z3_AXIAL__004` | #16 Curiosité « étonnement curieux » ↔ #15 Crainte « effroi prudent » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **intrigue ↔ indécision** | Remplacer les deux composés LLM par intrigue (tension interrogative A+) ↔ indécision (blocage dubitatif A−). |
| `Z3_AXIAL__005` | #16 Curiosité « sensibilité » ↔ #15 Crainte « fermeture craintive » | `A_NORMALISER` | A: non affectif ressenti (trait réactif générique (non antonyme épistémique spécifique en X)) ; B: terme composé / multi-mots / trait d'union ; asymétrie lex. (`insensibilité` / `sensibilité`) | **franchise ↔ prévention** | Remplacer « sensibilité » (générique) et le composé LLM par franchise (ouverture A+) ↔ prévention (fermeture préalable A−). |
| `Z3_AXIAL__006` | #13 Enthousiasme « enivrement vif » ↔ #14 Ennui « torpeur morne » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **ébullition ↔ paresse** | Remplacer les deux composés LLM : ébullition (C+) ↔ paresse (C−). |
| `Z3_AXIAL__006` | #15 Crainte « frousse » ↔ #16 Curiosité « vaillance » | `A_RELOCALISER` | A: registre familier/vulgaire (registre familier (normaliser vers nom affectif clinique standard)) | **repli ↔ adhésion** | Normaliser le registre familier « frousse » et relocaliser « vaillance » (#16↔#24) ; axe X : repli (A−) ↔ adhésion (A+). **[Reloc → #15 Crainte ↔ #22 Effroi (X-Y-)]** **[Reloc → #16 Curiosité ↔ #24 Aplomb (X+Y+)]** |
| `Z3_AXIAL__007` | #13 Enthousiasme « entrain vif » ↔ #14 Ennui « affadissement » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union | **célérité ↔ affadissement** | Conserver « affadissement » (simple) sur #14 et normaliser « entrain vif » en célérité (élan prompt C+). |
| `Z3_AXIAL__007` | #16 Curiosité « éveil » ↔ #15 Crainte « menace » | `A_RELOCALISER` | B: non affectif ressenti (stimulus ou fait situationnel extérieur (non affect ressenti)) | **crédulité ↔ incuriosité** | Retirer « menace » (stimulus externe) et relocaliser « éveil » (axe Y/Z0) ; axe X pur : crédulité (A+) ↔ incuriosité (A−). **[Reloc → #13 Enthousiasme ↔ #16 Curiosité (ou axe vertical Z0 Point de Veille)]** |
| `Z3_AXIAL__008` | #13 Enthousiasme « pétulance » ↔ #14 Ennui « fadeur » | `A_NORMALISER` | B: non affectif ressenti (propriété d'objet ou de stimulus (manque de relief, non affect ressenti)) | **pétulance ↔ pesanteur** | Conserver « pétulance » sur #13 et remplacer « fadeur » (propriété d'objet) par pesanteur (suspension motrice C−). |
| `Z3_AXIAL__008` | #15 Crainte « pétoche » ↔ #16 Curiosité « crânerie » | `A_RELOCALISER` | A: registre familier/vulgaire (registre familier (normaliser vers nom affectif clinique standard)) ; B: non affectif ressenti (attitude comportementale ostentatoire (non affect ressenti pur)) | **tergiversation ↔ assentiment** | Retirer « pétoche » (familier) et « crânerie » (comportemental) ; axe X : tergiversation (doute A−) ↔ assentiment (ouverture A+). **[Reloc → #15 Crainte ↔ #22 Effroi (X-Y-)]** **[Reloc → #16 Curiosité ↔ #24 Aplomb (X+Y+)]** |
| `Z3_AXIAL__009` | #13 Enthousiasme « réjouissance » ↔ #14 Ennui « monotonie » | `A_RELOCALISER` | B: non affectif ressenti (situationnel / temporel (caractère uniforme d'une situation, non affect ressenti)) ; asymétrie lex. (`deuil` / `réjouissance`) | **diligence ↔ sommeil** | Relocaliser « réjouissance » vers #13↔#18 (X+Y+) et retirer « monotonie » (situationnel) ; remplacer par diligence (C+) ↔ sommeil (C−). **[Reloc → #13 Enthousiasme ↔ #18 Euphorie (X+Y+)]** |
| `Z3_AXIAL__009` | #15 Crainte « trouille » ↔ #16 Curiosité « témérité exploratrice » | `A_NORMALISER` | A: registre familier/vulgaire (registre familier (normaliser vers nom affectif clinique standard)) ; B: terme composé / multi-mots / trait d'union | **flottement ↔ opiniâtreté** | Remplacer familier + composé par flottement (incertitude craintive A−) ↔ opiniâtreté (fermeté exploratoire A+). |
| `Z3_AXIAL__010` | #13 Enthousiasme « verve » ↔ #14 Ennui « insipidité » | `A_NORMALISER` | B: non affectif ressenti (propriété de discours ou de stimulus (manque d'intérêt, non affect ressenti)) ; asymétrie lex. (`hébétude` / `verve`) | **verve ↔ défaillance** | Conserver « verve » sur #13 et remplacer « insipidité » (propriété de discours) par défaillance (relâche C−). |
| `Z3_AXIAL__010` | #15 Crainte « venette » ↔ #16 Curiosité « intrépide curiosité » | `A_NORMALISER` | A: registre familier/vulgaire (registre familier (normaliser vers nom affectif clinique standard)) ; B: terme composé / multi-mots / trait d'union | **vacillement ↔ héroïsme** | Remplacer familier + composé par vacillement (A−) ↔ héroïsme (dépassement de la peur A+). |

## 3. Orbite Z3_DIAGONAL — Exaspération / Détente & Attrait / Retrait (50 paires)

- **Validées :** 18 paire(s) · **À réviser (normaliser / réapparier / relocaliser) :** 32 paire(s).

### Paires actuelles validées

| Multiplet | Arête / Axe | Pôle A (`terme_a`) | Pôle B (`terme_b`) | Statut |
|---|---|---|---|---|
| `Z3_DIAGONAL__001` | #25 Exaspération ↔ #26 Détente | **agacement** | **aisance** | `VALIDEE` |
| `Z3_DIAGONAL__001` | #27 Attrait ↔ #28 Retrait | **affriolement** | **inappétence** | `VALIDEE` |
| `Z3_DIAGONAL__003` | #25 Exaspération ↔ #26 Détente | **courroux** | **tranquillité** | `VALIDEE` |
| `Z3_DIAGONAL__004` | #25 Exaspération ↔ #26 Détente | **crispation** | **délassement** | `VALIDEE` |
| `Z3_DIAGONAL__005` | #25 Exaspération ↔ #26 Détente | **embêtement** | **amusement** | `VALIDEE` |
| `Z3_DIAGONAL__006` | #27 Attrait ↔ #28 Retrait | **appétence** | **abomination** | `VALIDEE` |
| `Z3_DIAGONAL__007` | #27 Attrait ↔ #28 Retrait | **appétit** | **nausée** | `VALIDEE` |
| `Z3_DIAGONAL__009` | #25 Exaspération ↔ #26 Détente | **emportement** | **modération** | `VALIDEE` |
| `Z3_DIAGONAL__010` | #28 Retrait ↔ #27 Attrait | **répugnance** | **charme** | `VALIDEE` |
| `Z3_DIAGONAL__013` | #25 Exaspération ↔ #26 Détente | **furie** | **suavité** | `VALIDEE` |
| `Z3_DIAGONAL__014` | #25 Exaspération ↔ #26 Détente | **irascibilité** | **bonhomie** | `VALIDEE` |
| `Z3_DIAGONAL__015` | #25 Exaspération ↔ #26 Détente | **irritabilité** | **souplesse** | `VALIDEE` |
| `Z3_DIAGONAL__016` | #25 Exaspération ↔ #26 Détente | **nervosité** | **repos** | `VALIDEE` |
| `Z3_DIAGONAL__018` | #25 Exaspération ↔ #26 Détente | **Rage** | **Ataraxie** | `VALIDEE` |
| `Z3_DIAGONAL__020` | #25 Exaspération ↔ #26 Détente | **stress** | **décontraction** | `VALIDEE` |
| `Z3_DIAGONAL__022` | #25 Exaspération ↔ #26 Détente | **tension** | **relaxation** | `VALIDEE` |
| `Z3_DIAGONAL__023` | #27 Attrait ↔ #28 Retrait | **séduction** | **répulsion** | `VALIDEE` |
| `Z3_DIAGONAL__025` | #25 Exaspération ↔ #26 Détente | **énervement** | **Équanimité** | `VALIDEE` |

### Paires à normaliser, réapparier ou relocaliser (propositions en noms communs simples)

| Multiplet | Pôle A → B actuels | Statut | Anomalie(s) détectée(s) | Proposition simple A ↔ B | Justification & relocalisation |
|---|---|---|---|---|---|
| `Z3_DIAGONAL__002` | #25 Exaspération « caprice » ↔ #26 Détente « pondération calme » | `A_NORMALISER` | A: non affectif ressenti (conduite ou fantaisie comportementale (non affect ressenti)) ; B: terme composé / multi-mots / trait d'union | **exacerbation ↔ contenance** | Remplacer « caprice » (comportemental) et le composé par exacerbation (A−C+) ↔ contenance (A+C−). |
| `Z3_DIAGONAL__002` | #27 Attrait « agrément » ↔ #28 Retrait « écœurement » | `A_REAPPARIER` | asymétrie lex. (`contrariété` / `fascination`) | **agrément ↔ désagrément** | Aligner « agrément » (#27) avec son antonyme morphologique formel et bidirectionnel désagrément (#28). |
| `Z3_DIAGONAL__003` | #27 Attrait « allèchement » ↔ #28 Retrait « haut-le-cœur » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union | **allèchement ↔ évitement** | Conserver « allèchement » sur #27 et normaliser le composé à trait d'union en évitement (retrait A−C−). |
| `Z3_DIAGONAL__004` | #27 Attrait « amateur » ↔ #28 Retrait « abstinence » | `A_REAPPARIER` | A: non affectif ressenti (rôle / personne (substantif agentif, non état affectif)) ; B: non affectif ressenti (conduite comportementale d'évitement ou privation volontaire) | **gourmandise ↔ refus** | Retirer rôle humain « amateur » et conduite « abstinence » ; gourmandise (A+C+) ↔ refus (A−C−). |
| `Z3_DIAGONAL__005` | #27 Attrait « appât » ↔ #28 Retrait « répulsif » | `A_REAPPARIER` | A: non affectif ressenti (objet ou leurre extérieur (non état affectif)) ; B: non substantif ou non affectif dans l'audit lexical, non affectif ressenti (adjectif / substance répulsive (non substantif affectif ressenti)) | **féerie ↔ dérobade** | Retirer objet « appât » et adjectif « répulsif » ; féerie (attraction A+C+) ↔ dérobade (retrait A−C−). |
| `Z3_DIAGONAL__006` | #25 Exaspération « emmerde » ↔ #26 Détente « aise » | `A_NORMALISER` | A: registre familier/vulgaire (registre vulgaire (normaliser vers nom affectif clinique standard)) | **ulcération ↔ aise** | Conserver « aise » sur #26 et normaliser le terme vulgaire « emmerde » en ulcération (A−C+). |
| `Z3_DIAGONAL__007` | #25 Exaspération « emmerdement » ↔ #26 Détente « divertissement » | `A_REAPPARIER` | A: registre familier/vulgaire (registre vulgaire (normaliser vers nom affectif clinique standard)) ; B: non affectif ressenti (activité ou occupation ludique (non affect ressenti)) ; asymétrie lex. (`divertissement` / `tracas`) | **acharnement ↔ bonace** | Retirer vulgaire + activité ludique ; compensation stricte acharnement (A−C+) ↔ bonace (A+C−). |
| `Z3_DIAGONAL__008` | #25 Exaspération « empoisonnement » ↔ #26 Détente « délivrance » | `A_NORMALISER` | A: non affectif ressenti (événement ou atteinte physique (non état affectif)) | **étouffement ↔ délivrance** | Conserver « délivrance » sur #26 et remplacer « empoisonnement » (atteinte physique) par étouffement (oppression A−C+). |
| `Z3_DIAGONAL__008` | #27 Attrait « attirance vive » ↔ #28 Retrait « recul aversif » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **splendeur ↔ fuite** | Remplacer les deux composés LLM par splendeur (fascination A+C+) ↔ fuite (retrait A−C−). |
| `Z3_DIAGONAL__009` | #27 Attrait « besoin » ↔ #28 Retrait « révulsion » | `A_NORMALISER` | A: non affectif ressenti (manque fonctionnel générique (non état affectif ressenti)) | **délices ↔ révulsion** | Conserver « révulsion » sur #28 et remplacer le manque générique « besoin » par délices (attrait vif A+C+). |
| `Z3_DIAGONAL__010` | #25 Exaspération « enquiquinement » ↔ #26 Détente « évasion » | `A_REAPPARIER` | A: registre familier/vulgaire (registre familier (normaliser vers nom affectif clinique standard)) ; B: non affectif ressenti (conduite ou fuite imaginaire/spatiale (non état affectif pur)) | **maugréement ↔ trêve** | Retirer familier + conduite d'évasion ; maugréement (A−C+) ↔ trêve (A+C−). |
| `Z3_DIAGONAL__011` | #25 Exaspération « fatigue » ↔ #26 Détente « récréation » | `A_RELOCALISER` | B: non affectif ressenti (activité ou pause récréative (non affect ressenti)) ; asymétrie lex. (`vitalité` / `fatigue`) | **déchaînement ↔ mesure** | Relocaliser « fatigue » (suspension C− sur Ennui) et retirer l'activité « récréation » ; déchaînement (A−C+) ↔ mesure (A+C−). **[Reloc → #14 Ennui / Z4 Lassitude (C-)]** |
| `Z3_DIAGONAL__011` | #27 Attrait « curiosité gourmande » ↔ #28 Retrait « écœurement vif » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **espièglerie ↔ mesquinerie** | Remplacer les deux composés LLM par espièglerie (élan ludique A+C+) ↔ mesquinerie (fermeture étriquée A−C−). |
| `Z3_DIAGONAL__012` | #25 Exaspération « Fureur » ↔ #26 Détente « placidité calme » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union | **fureur ↔ lénification** | Conserver « fureur » sur #25 et normaliser le composé pléonastique en lénification (apaisement A+C−). |
| `Z3_DIAGONAL__012` | #27 Attrait « envoûtement doux » ↔ #28 Retrait « répugnance vive » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **grâce ↔ vilenie** | Remplacer les deux composés LLM par grâce (charme attractif A+C+) ↔ vilenie (répulsion morale A−C−). |
| `Z3_DIAGONAL__013` | #27 Attrait « faveur immédiate » ↔ #28 Retrait « rejet immédiat » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **complicité ↔ distance** | Remplacer les deux composés LLM par complicité (attrait A+C+) ↔ distance (retrait A−C−). |
| `Z3_DIAGONAL__014` | #27 Attrait « goût » ↔ #28 Retrait « déplaisance » | `A_REAPPARIER` | asymétrie lex. (`aversion` / `goût`) | **goût ↔ déplaisance** | Paire lexicalement valide mais asymétrique ('antonyme_lexical_norm' pointe vers 'aversion') ; formaliser la bidirectionnalité goût ↔ déplaisance. |
| `Z3_DIAGONAL__015` | #27 Attrait « inclination vive » ↔ #28 Retrait « évitement brusque » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **badinage ↔ éloignement** | Remplacer les deux composés LLM par badinage (attrait léger A+C+) ↔ éloignement (retrait A−C−). |
| `Z3_DIAGONAL__016` | #27 Attrait « instinct » ↔ #28 Retrait « esquive » | `A_REAPPARIER` | A: non affectif ressenti (disposition biologique générique (non état affectif ponctuel)) ; B: non affectif ressenti (manœuvre comportementale d'évitement (non affect ressenti)) | **propension ↔ rétraction** | Retirer « instinct » (biologique) et « esquive » (manœuvre) ; propension (A+C+) ↔ rétraction (A−C−). |
| `Z3_DIAGONAL__017` | #25 Exaspération « problème » ↔ #26 Détente « facilité » | `A_REAPPARIER` | A: non affectif ressenti (situation ou difficulté objective (non état affectif)) ; B: non affectif ressenti (propriété d'une tâche ou disposition instrumentale (non état affectif)) | **surchauffe ↔ équilibre** | Retirer les deux termes situationnels non affectifs ; surchauffe (A−C+) ↔ équilibre (A+C−). |
| `Z3_DIAGONAL__017` | #27 Attrait « magnétisme » ↔ #28 Retrait « rebut » | `A_NORMALISER` | B: non affectif ressenti (objet écarté / refus matériel (non affect ressenti)) | **magnétisme ↔ écartement** | Conserver « magnétisme » sur #27 et remplacer l'objet « rebut » par écartement (retrait A−C−). |
| `Z3_DIAGONAL__018` | #27 Attrait « popularité » ↔ #28 Retrait « ostracisme » | `A_REAPPARIER` | A: non affectif ressenti (statut social externe (non affect ressenti)) ; B: non affectif ressenti (sanction / exclusion sociale externe (non affect ressenti)) ; asymétrie lex. (`impopularité` / `popularité`) | **chaleur ↔ petitesse** | Retirer statuts sociaux externes ; chaleur (attrait A+C+) ↔ petitesse (retrait A−C−). |
| `Z3_DIAGONAL__019` | #25 Exaspération « rogne » ↔ #26 Détente « douceur paisible » | `A_NORMALISER` | A: registre familier/vulgaire (registre familier (normaliser vers nom affectif clinique standard)) ; B: terme composé / multi-mots / trait d'union | **brutalité ↔ bénignité** | Remplacer familier « rogne » et composé « douceur paisible » par brutalité (A−C+) ↔ bénignité (A+C−). |
| `Z3_DIAGONAL__019` | #27 Attrait « sensualité » ↔ #28 Retrait « ascétisme » | `A_REAPPARIER` | A: non affectif ressenti (trait dispositionnel général (non affect ponctuel)) ; B: non affectif ressenti (doctrine ou conduite de renoncement (non état affectif)) | **vibrance ↔ austérité** | Remplacer trait/doctrine par vibrance (élan sensuel A+C+) ↔ austérité (fermeture restrictive A−C−). |
| `Z3_DIAGONAL__020` | #27 Attrait « sex-appeal » ↔ #28 Retrait « disgrâce » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union | **éclat ↔ disgrâce** | Conserver « disgrâce » sur #28 et normaliser l'anglicisme à trait d'union en éclat (rayonnement attractif A+C+). |
| `Z3_DIAGONAL__021` | #25 Exaspération « tatillonnerie » ↔ #26 Détente « dégagement » | `A_REAPPARIER` | A: non affectif ressenti (trait comportemental minutieux (non affect ressenti)) ; B: non affectif ressenti (manœuvre physique/posturale ou registre ambigu (non détente affective pure)) | **raideur ↔ relâchement** | Remplacer trait comportemental + terme ambigu par raideur (tension A−C+) ↔ relâchement (A+C−). |
| `Z3_DIAGONAL__021` | #27 Attrait « souhait » ↔ #28 Retrait « abstention » | `A_NORMALISER` | B: non affectif ressenti (acte ou non-action délibérée (non état affectif)) | **souhait ↔ rigueur** | Conserver « souhait » sur #27 et remplacer l'acte « abstention » par rigueur (retrait sévère A−C−). |
| `Z3_DIAGONAL__022` | #27 Attrait « subjugation » ↔ #28 Retrait « atterrement » | `A_REAPPARIER` | divergence de registre/axe | **apothéose ↔ déconfiture** | Réaffecter « atterrement » (plus proche de Consternation/Chagrin) ; apothéose (A+C+) ↔ déconfiture (A−C−). |
| `Z3_DIAGONAL__023` | #25 Exaspération « virulence » ↔ #26 Détente « aménité douce » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union ; asymétrie lex. (`indulgence` / `virulence`) | **virulence ↔ bénévolence** | Conserver « virulence » sur #25 et normaliser le composé « aménité douce » en bénévolence (A+C−). |
| `Z3_DIAGONAL__024` | #25 Exaspération « véhémence » ↔ #26 Détente « accalmie tempérée » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union | **véhémence ↔ adoucissement** | Conserver « véhémence » sur #25 et normaliser le composé en adoucissement (A+C−). |
| `Z3_DIAGONAL__024` | #28 Retrait « effondrement » ↔ #27 Attrait « élan attractif » | `A_RELOCALISER` | B: terme composé / multi-mots / trait d'union | **componction ↔ exultance** | Relocaliser « effondrement » (Chagrin/Ennui) et supprimer le composé « élan attractif » ; componction (A−C−) ↔ exultance (A+C+). **[Reloc → #20 Chagrin ↔ #14 Ennui (A-C-)]** |
| `Z3_DIAGONAL__025` | #27 Attrait « érotisme » ↔ #28 Retrait « dégoût froid » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union | **érotisme ↔ chasteté** | Conserver « érotisme » sur #27 et normaliser le composé LLM en chasteté (retenue/retrait A−C−). |

## 4. Orbite Z3_LAT_1_3 — Consternation / Émerveillement, Euphorie / Effroi, Panique / Soulagement & Aplomb / Chagrin (48 paires)

- **Validées :** 8 paire(s) · **À réviser (normaliser / réapparier / relocaliser) :** 40 paire(s).

### Paires actuelles validées

| Multiplet | Arête / Axe | Pôle A (`terme_a`) | Pôle B (`terme_b`) | Statut |
|---|---|---|---|---|
| `Z3_LAT_1_3__001` | #21 Panique ↔ #19 Soulagement | **Affolement** | **accalmie** | `VALIDEE` |
| `Z3_LAT_1_3__002` | #18 Euphorie ↔ #22 Effroi | **excitabilité** | **Sidération** | `VALIDEE` |
| `Z3_LAT_1_3__003` | #18 Euphorie ↔ #22 Effroi | **excitation** | **Pétrification** | `VALIDEE` |
| `Z3_LAT_1_3__004` | #17 Consternation ↔ #23 Émerveillement | **déconcertement** | **épatement** | `VALIDEE` |
| `Z3_LAT_1_3__004` | #18 Euphorie ↔ #22 Effroi | **expansivité** | **frayeur** | `VALIDEE` |
| `Z3_LAT_1_3__008` | #18 Euphorie ↔ #22 Effroi | **ivresse** | **glacement** | `VALIDEE` |
| `Z3_LAT_1_3__010` | #18 Euphorie ↔ #22 Effroi | **surexcitation** | **figement** | `VALIDEE` |
| `Z3_LAT_1_3__011` | #21 Panique ↔ #19 Soulagement | **agitation** | **répit** | `VALIDEE` |

### Paires à normaliser, réapparier ou relocaliser (propositions en noms communs simples)

| Multiplet | Pôle A → B actuels | Statut | Anomalie(s) détectée(s) | Proposition simple A ↔ B | Justification & relocalisation |
|---|---|---|---|---|---|
| `Z3_LAT_1_3__001` | #17 Consternation « accablement vif » ↔ #23 Émerveillement « émerveillement pur » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **hébétement ↔ transfiguration** | Remplacer les deux composés LLM par hébétement (consternation A−C+) ↔ transfiguration (émerveillement A+C−). |
| `Z3_LAT_1_3__001` | #18 Euphorie « Allégresse » ↔ #22 Effroi « Horreur » | `A_RELOCALISER` | asymétrie lex. (`Amertume` / `Contentement`) | **allégresse ↔ horreur** | Lexèmes valides mais asymétriques ('Amertume' / 'Contentement') ; réaligner allégresse ↔ horreur (A+C+ ↔ A−C−) et évaluer #13↔#18. **[Reloc → #13 Enthousiasme ↔ #18 Euphorie (X+Y+)]** |
| `Z3_LAT_1_3__001` | #20 Chagrin « commisération » ↔ #24 Aplomb « fermeté d'âme » | `A_RELOCALISER` | B: terme composé / multi-mots / trait d'union | **gémissement ↔ obstination** | Relocaliser « commisération » vers Z4 relationnel et normaliser « fermeté d'âme » ; gémissement (A−C−) ↔ obstination (A+C+). **[Reloc → Z4 Compassion / Tendresse (relationnel)]** |
| `Z3_LAT_1_3__002` | #17 Consternation « atterrement vif » ↔ #23 Émerveillement « éclat admiratif » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **obnubilation ↔ révélation** | Remplacer les deux composés LLM par obnubilation (consternation A−C+) ↔ révélation (émerveillement A+C−). |
| `Z3_LAT_1_3__002` | #21 Panique « hystérie » ↔ #19 Soulagement « allègement » | `A_REAPPARIER` | asymétrie lex. (`imperturbabilité` / `hystérie`) | **tremblement ↔ allègement** | Conserver « allègement » sur #19 ; remplacer « hystérie » (nosographique, pointant sur 'imperturbabilité') par tremblement (A−C+). |
| `Z3_LAT_1_3__002` | #24 Aplomb « cran » ↔ #20 Chagrin « crève-cœur » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union | **cran ↔ râle** | Conserver « cran » (#24) et remplacer le composé à trait d'union « crève-cœur » par râle (plainte affective #20). |
| `Z3_LAT_1_3__003` | #17 Consternation « commotion » ↔ #23 Émerveillement « ravissement » | `A_RELOCALISER` | divergence de registre/axe | **interdiction ↔ ravissement** | Conserver « ravissement » (#23) et relocaliser « commotion » (#12 Émoi) ; remplacer par interdiction (suspension consternée). **[Reloc → #12 Émoi (Centre Z3)]** |
| `Z3_LAT_1_3__003` | #21 Panique « emballement panique » ↔ #19 Soulagement « apaisement soudain » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **trépidation ↔ impassibilité** | Remplacer les deux composés LLM par trépidation (A−C+) ↔ impassibilité (A+C−). |
| `Z3_LAT_1_3__003` | #24 Aplomb « panache » ↔ #20 Chagrin « deuil » | `A_NORMALISER` | A: non affectif ressenti (attitude de bravoure ostentatoire (non affect A+C+ pur)) ; asymétrie lex. (`deuil` / `réjouissance`) | **émulation ↔ deuil** | Conserver « deuil » (#20) et remplacer « panache » (attitude ostentatoire) par émulation (élan assertif #24 A+C+). |
| `Z3_LAT_1_3__004` | #19 Soulagement « confort » ↔ #21 Panique « inconfort » | `A_REAPPARIER` | A: non affectif ressenti (état matériel ou bien-être ambiant (non affect épistémique/cinétique tranché)) ; B: non affectif ressenti (gêne ambiante ou corporelle générique) | **cohésion ↔ essoufflement** | Remplacer la paire ambiante « confort ↔ inconfort » par des affects épistémico-cinétiques nets : cohésion (A+C−) ↔ essoufflement (A−C+). |
| `Z3_LAT_1_3__004` | #24 Aplomb « brio » ↔ #20 Chagrin « lamentation » | `A_NORMALISER` | A: non affectif ressenti (qualité d'exécution ou éclat comportemental (non affect A+C+ pur)) ; asymétrie lex. (`lamentation` / `hilarité`) | **bravade ↔ lamentation** | Conserver « lamentation » (#20) et remplacer « brio » (qualité d'exécution) par bravade (#24 A+C+). |
| `Z3_LAT_1_3__005` | #17 Consternation « déconvenue vive » ↔ #23 Émerveillement « merveille » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: non affectif ressenti (objet ou phénomène admiré (non état affectif)) | **déconvenue ↔ époustouflement** | Simplifier le composé « déconvenue vive » en déconvenue et remplacer l'objet « merveille » par époustouflement. |
| `Z3_LAT_1_3__005` | #18 Euphorie « Exubérance » ↔ #22 Effroi « Terreur » | `A_REAPPARIER` | asymétrie lex. (`Mélancolie` / `Harmonie`) | **exubérance ↔ terreur** | Lexèmes simples valides mais pointeurs divergents ('Mélancolie' / 'Harmonie') ; rendre bidirectionnel exubérance ↔ terreur. |
| `Z3_LAT_1_3__005` | #19 Soulagement « consolation » ↔ #21 Panique « désarroi panique » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union ; asymétrie lex. (`peine` / `consolation`) | **consolation ↔ trémulation** | Conserver « consolation » (#19) et remplacer le composé LLM par trémulation (agitation anxieuse #21). |
| `Z3_LAT_1_3__005` | #20 Chagrin « larmoiement » ↔ #24 Aplomb « maîtrise » | `A_NORMALISER` | A: non affectif ressenti (manifestation physiologique lacrymale (non état affectif)) | **plainte ↔ maîtrise** | Conserver « maîtrise » (#24) et remplacer la manifestation lacrymale « larmoiement » par plainte (#20). |
| `Z3_LAT_1_3__006` | #17 Consternation « désarroi consterné » ↔ #23 Émerveillement « fascination vive » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **déroute ↔ étincellement** | Remplacer les deux composés LLM par déroute (A−C+) ↔ étincellement (éblouissement admiratif A+C−). |
| `Z3_LAT_1_3__006` | #18 Euphorie « gaieté » ↔ #22 Effroi « affres » | `A_RELOCALISER` | asymétrie lex. (`maussaderie` / `gaieté`) | **jubilance ↔ affres** | Relocaliser « gaieté » (antonyme naturel 'maussaderie' sur Chagrin) ; opposer jubilance (A+C+) ↔ affres (A−C−). **[Reloc → #18 Euphorie ↔ #20 Chagrin (vs maussaderie)]** |
| `Z3_LAT_1_3__006` | #21 Panique « affolement aigu » ↔ #19 Soulagement « délivrance vive » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **frissonnement ↔ réassurance** | Remplacer les deux composés LLM par frissonnement (alarme aiguë A−C+) ↔ réassurance (apaisement confiant A+C−). |
| `Z3_LAT_1_3__006` | #24 Aplomb « assurance immédiate » ↔ #20 Chagrin « peine » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; asymétrie lex. (`peine` / `consolation`) | **combativité ↔ peine** | Conserver « peine » (#20) et remplacer le composé « assurance immédiate » par combativité (#24 A+C+). |
| `Z3_LAT_1_3__007` | #17 Consternation « effarement aigu » ↔ #23 Émerveillement « transport admiratif » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **étourdissement ↔ foudroiement** | Remplacer les deux composés LLM par étourdissement (A−C+) ↔ foudroiement (saisissement admiratif). |
| `Z3_LAT_1_3__007` | #18 Euphorie « griserie » ↔ #22 Effroi « stupeur » | `A_REAPPARIER` | asymétrie lex. (`stupeur` / `vivacité`) | **griserie ↔ stupeur** | Paire pertinente mais asymétrique ('vivacité' sur griserie) ; valider en bidirectionnel griserie ↔ stupeur. |
| `Z3_LAT_1_3__007` | #20 Chagrin « pincement » ↔ #24 Aplomb « dignité sereine » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union | **pincement ↔ gravité** | Conserver « pincement » (#20) et normaliser « dignité sereine » en gravité (#24). |
| `Z3_LAT_1_3__007` | #21 Panique « tumulte aigu » ↔ #19 Soulagement « détente soudaine » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **palpitation ↔ recueil** | Normaliser les deux composés LLM : palpitation (embrasement anxieux A−C+) ↔ recueil (apaisement recueilli A+C−). |
| `Z3_LAT_1_3__008` | #17 Consternation « interdiction vive » ↔ #23 Émerveillement « sublimation admirative » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **paralysie ↔ sagesse** | Remplacer les deux composés par paralysie (consternation figée) ↔ sagesse (accueil contemplatif A+C−). |
| `Z3_LAT_1_3__008` | #20 Chagrin « pitié » ↔ #24 Aplomb « sang-froid résolu » | `A_RELOCALISER` | B: terme composé / multi-mots / trait d'union | **attrition ↔ prodigalité** | Relocaliser « pitié » vers Z4 Compassion et supprimer le composé « sang-froid résolu » ; attrition (chagrin pénitent A−C−) ↔ prodigalité (élan généreux A+C+). **[Reloc → Z4 Compassion / Tendresse (relationnel)]** |
| `Z3_LAT_1_3__008` | #21 Panique « Fébrilité » ↔ #19 Soulagement « détresse apaisée » | `A_NORMALISER` | B: terme composé / multi-mots / trait d'union | **fébrilité ↔ relâche** | Conserver « fébrilité » sur #21 et remplacer le composé oxymorique « détresse apaisée » par relâche (rémission A+C−). |
| `Z3_LAT_1_3__009` | #17 Consternation « saisissement » ↔ #23 Émerveillement « éblouissement » | `A_RELOCALISER` | divergence de registre/axe | **navrement ↔ éblouissement** | Conserver « éblouissement » (#23) et relocaliser « saisissement » (neutre sur Émoi) ; remplacer par navrement (consternation douloureuse). **[Reloc → #12 Émoi ↔ #17 Consternation]** |
| `Z3_LAT_1_3__009` | #18 Euphorie « Jubilation » ↔ #22 Effroi « épouvante » | `A_RELOCALISER` | asymétrie lex. (`Lassitude` / `Jubilation`) | **galvanisation ↔ épouvante** | Relocaliser « jubilation » (antonyme actuel 'lassitude') vers #13↔#18 et opposer galvanisation (A+C+) ↔ épouvante (A−C−). **[Reloc → #13 Enthousiasme ↔ #18 Euphorie (X+Y+)]** |
| `Z3_LAT_1_3__009` | #21 Panique « perte de pied » ↔ #19 Soulagement « reprise d'assise » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **chancellement ↔ concordance** | Normaliser les deux locutions en noms communs simples : chancellement (vacillement panique A−C+) ↔ concordance (assise rétablie A+C−). |
| `Z3_LAT_1_3__009` | #24 Aplomb « résolution » ↔ #20 Chagrin « pleurs » | `A_NORMALISER` | B: non affectif ressenti (manifestation physiologique plurielle (non état affectif simple au singulier)) | **résolution ↔ débâcle** | Conserver « résolution » (#24) et remplacer le pluriel lacrymal « pleurs » par débâcle (effondrement chagrin A−C−). |
| `Z3_LAT_1_3__010` | #17 Consternation « sidération amère » ↔ #23 Émerveillement « enchantement vif » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **déploration ↔ humilité** | Remplacer les deux composés LLM par déploration (A−C+) ↔ humilité (réception admirative A+C−). |
| `Z3_LAT_1_3__010` | #21 Panique « vertige panique » ↔ #19 Soulagement « réassurance immédiate » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **transes ↔ promesse** | Normaliser les deux composés LLM : transes (effroi agité A−C+) ↔ promesse (assurance confiante A+C−). |
| `Z3_LAT_1_3__010` | #24 Aplomb « culot » ↔ #20 Chagrin « regret » | `A_RELOCALISER` | A: registre familier/vulgaire (registre familier / comportemental (normaliser vers nom affectif clinique standard)) | **turbulence ↔ doléance** | Relocaliser « regret » (#20↔#14) et normaliser familier « culot » ; turbulence (hardiesse A+C+) ↔ doléance (plainte chagrine A−C−). **[Reloc → #20 Chagrin ↔ #14 Ennui]** |
| `Z3_LAT_1_3__011` | #17 Consternation « stupeur consternée » ↔ #23 Émerveillement « Épiphanie » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: non affectif ressenti (événement ou révélation soudaine (non état affectif)) | **pression ↔ simplicité** | Remplacer le composé et l'événement « épiphanie » par pression (oppression consternée) ↔ simplicité (ouverture dépouillée A+C−). |
| `Z3_LAT_1_3__011` | #18 Euphorie « tonicité » ↔ #22 Effroi « effarouchement » | `A_RELOCALISER` | divergence de registre/axe | **animation ↔ effarouchement** | Conserver « effarouchement » (#22) et relocaliser « tonicité » (variable Y pure sur #13 Enthousiasme) ; remplacer par animation (A+C+). **[Reloc → #13 Enthousiasme ↔ #18 Euphorie (Y+)]** |
| `Z3_LAT_1_3__011` | #20 Chagrin « sanglot » ↔ #24 Aplomb « tenue » | `A_NORMALISER` | A: non affectif ressenti (manifestation respiratoire/lacrymale (non état affectif)) ; B: non affectif ressenti (maintien comportemental ou posture (non état affectif)) | **noirceur ↔ entêtement** | Retirer « sanglot » (lacrymal) et « tenue » (maintien) ; noirceur (chagrin sombre A−C−) ↔ entêtement (tenacité assertive A+C+). |
| `Z3_LAT_1_3__012` | #17 Consternation « stupeur vive » ↔ #23 Émerveillement « extase » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union | **serrement ↔ extase** | Conserver « extase » (#23) et remplacer le composé « stupeur vive » par serrement (#17). |
| `Z3_LAT_1_3__012` | #18 Euphorie « tonus » ↔ #22 Effroi « affaissement » | `A_RELOCALISER` | asymétrie lex. (`épuisement` / `tonus`) | **impulsion ↔ affaissement** | Relocaliser « tonus » (axe Y cinétique pur) ; remplacer sur #18↔#22 par impulsion (A+C+) ↔ affaissement (A−C−). **[Reloc → #13 Enthousiasme ↔ #14 Ennui (axe Y+ ↔ Y-)]** |
| `Z3_LAT_1_3__012` | #20 Chagrin « éplorement » ↔ #24 Aplomb « prestance » | `A_NORMALISER` | A: non affectif ressenti (manifestation extérieure de plainte (registre littéraire descriptif)) ; B: non affectif ressenti (allure ou maintien social (non état affectif)) | **enlisement ↔ libéralité** | Retirer « éplorement » (descriptif) et « prestance » (maintien social) ; enlisement (A−C−) ↔ libéralité (générosité assurée A+C+). |
| `Z3_LAT_1_3__012` | #21 Panique « sursaut affolé » ↔ #19 Soulagement « souffle retrouvé » | `A_NORMALISER` | A: terme composé / multi-mots / trait d'union ; B: terme composé / multi-mots / trait d'union | **tressaillement ↔ bénédiction** | Normaliser les deux composés en noms communs simples : tressaillement (A−C+) ↔ bénédiction (grâce apaisée A+C−). |

## 5. Diagnostics de relocalisation d'axe / arête L1 en Z3 (Critère 3)

| Terme | Position actuelle | Relocalisation proposée | Justification CARTOGRAFFECT |
|---|---|---|---|
| **alacrité** | #13 Enthousiasme (0,4) | #13 Enthousiasme ↔ #18 Euphorie (ou axe #14 Ennui / #16 Curiosité selon calibration X+Y+) | L'alacrité combine allégresse vive et entrain ouvert (composante A+ révisable/hédonique forte en X+Y+), plus juste sur l'arête Enthousiasme ↔ Euphorie que comme pôle Y pur face à Ennui. |
| **allégresse** | #18 Euphorie (1,3) | #13 Enthousiasme ↔ #18 Euphorie (X+Y+) | Antonyme lexical actuel 'Amertume' (#20 Chagrin) ; mieux placée face à Chagrin/Mélancolie ou près d'Enthousiasme. |
| **apeurement** | #15 Crainte (-4,0) | #15 Crainte ↔ #22 Effroi (X-Y-) | Frayeur commençante proche d'Effroi plutôt que fermeture cognitive pure. |
| **commisération** | #20 Chagrin (-1,-3) | Z4 Compassion / Tendresse (relationnel) | Affect compassionnel interpersonnel plutôt qu'antonyme involutif d'Aplomb. |
| **commotion** | #17 Consternation (-1,3) | #12 Émoi (Centre Z3) | Choc émotionnel brutal quasi indifférencié (A0/C0), plus proche du centre Émoi. |
| **crânerie** | #16 Curiosité (4,0) | #16 Curiosité ↔ #24 Aplomb (X+Y+) | Attitude de défi/fanfaronnade relevant de l'aplomb assertif (X+Y+) et non de l'ouverture épistémique. |
| **effondrement** | #28 Retrait (-2,-2) | #20 Chagrin ↔ #14 Ennui (A-C-) | Prostration thymique profonde plus proche de Chagrin/Accablement que du retrait aversif (Dégoût). |
| **engouement** | #16 Curiosité (4,0) | #16 Curiosité ↔ #27 Attrait / #13 Enthousiasme (X+Y+) | L'engouement comporte une forte mobilisation cinétique C+ d'élan attractif ; en X pur (Curiosité en C0), privilégier l'ouverture épistémique pure sans emballement moteur. |
| **fatigue** | #25 Exaspération (-2,2) | #14 Ennui / Z4 Lassitude (C-) | Inversion cinétique : la fatigue est une suspension/baisse d'énergie motrice (C-), incompatible avec Exaspération (A-C+ mobilisation compensatoire). |
| **frousse** | #15 Crainte (-4,0) | #15 Crainte ↔ #22 Effroi (X-Y-) | Peur vive familière relevant du versant Effroi/Peurs somatiques et registre à normaliser. |
| **gaieté** | #18 Euphorie (1,3) | #18 Euphorie ↔ #20 Chagrin (vs maussaderie) | Antonyme naturel 'maussaderie' / 'tristesse' (A-C-) plutôt qu''affres' (anxiété paroxystique). |
| **hardiesse** | #16 Curiosité (4,0) | #16 Curiosité ↔ #24 Aplomb (X+Y+) | La hardiesse relève de l'audace/courage assertif (Aplomb / Courage) plutôt que de l'ouverture épistémique interrogative (Curiosité en C0). |
| **jubilation** | #18 Euphorie (1,3) | #13 Enthousiasme ↔ #18 Euphorie (X+Y+) | Antonyme lexical actuel 'Lassitude' (Y-) et non 'épouvante' ; recentrer sur Euphorie ↔ Chagrin. |
| **pitié** | #20 Chagrin (-1,-3) | Z4 Compassion / Tendresse (relationnel) | Affect altruiste/relationnel centré sur autrui plutôt que tristesse endogène sur Chagrin. |
| **pétoche** | #15 Crainte (-4,0) | #15 Crainte ↔ #22 Effroi (X-Y-) | Registre familier proche d'Effroi/Panique plutôt que Crainte épistémique pure. |
| **regret** | #20 Chagrin (-1,-3) | #20 Chagrin ↔ #14 Ennui | Bilan rétrospectif douloureux sans opposition formelle directe à 'culot' (#24 Aplomb). |
| **réjouissance** | #13 Enthousiasme (0,4) | #13 Enthousiasme ↔ #18 Euphorie (X+Y+) | Antonyme lexical actuel 'deuil' (#20 Chagrin) ; la réjouissance relève du quadrant Congruence A+C+ (Euphorie / Joie partagée) plutôt que du gradient cinétique pur C+ face à monotonie. |
| **saisissement** | #17 Consternation (-1,3) | #12 Émoi ↔ #17 Consternation | Sursaut brutal neutre/mixte qui peut être positif ou négatif (cf. pairage actuel avec éblouissement). |
| **tonicité** | #18 Euphorie (1,3) | #13 Enthousiasme ↔ #18 Euphorie (Y+) | La tonicité est une variable cinétique de tonus moteur (Y+), plus juste près d'Enthousiasme. |
| **tonus** | #18 Euphorie (1,3) | #13 Enthousiasme ↔ #14 Ennui (axe Y+ ↔ Y-) | Le tonus s'oppose directement à atonie/affaissement sur l'axe vertical Cinétique Y. |
| **vaillance** | #16 Curiosité (4,0) | #16 Curiosité ↔ #24 Aplomb (X+Y+) | La vaillance traduit une fermeté agissante mobilisée (Aplomb/Courage) et non la curiosité épistémique. |
| **éveil** | #16 Curiosité (4,0) | #13 Enthousiasme ↔ #16 Curiosité (ou axe vertical Z0 Point de Veille) | L'éveil désigne d'abord une mise en tension attentionnelle/vigile (Y+/Z0) opposée artificiellement au stimulus extérieur 'menace'. |

## 6. Audit du noyau central Z3 (`#12 Émoi`, 27 satellites)

- **20** paires `terme ↔ antonyme externe` valides en noms communs simples ; **7** à normaliser (antonymes composés ou non affectifs).

| Satellite (`#12 Émoi`) | Antonyme lexical actuel | Anomalie détectée |
|---|---|---|
| **abasourdissement** | `sang-froid` | ant: terme composé / multi-mots / trait d'union |
| **ahurissement** | `clairvoyance` | ant: non substantif ou non affectif dans l'audit lexical |
| **bouleversement** | `stabilité tranquille` | ant: terme composé / multi-mots / trait d'union |
| **chamboulement** | `apaisement durable` | ant: terme composé / multi-mots / trait d'union |
| **désorientation** | `certitude tranquille` | ant: terme composé / multi-mots / trait d'union |
| **prémonition** | `insouciance sereine` | ant: terme composé / multi-mots / trait d'union |
| **étonnement** | `routine éteinte` | ant: terme composé / multi-mots / trait d'union |

## 7. Synthèse d'audit automatisé sur Z4 (300 paires) et Z5 (140 paires)

| Strate / Orbite | Paires périph. | `VALIDEE` | `A_NORMALISER` | `A_REAPPARIER` | Composés impliqués | Asymétries lex. | Exemples prioritaires à réviser |
|---|---|---|---|---|---|---|---|
| `Z4_AXIAL` | 18 | 8 | 7 | 3 | 7 | 3 | certitude tranquille ↔ incertitude, ferveur exaltée ↔ alourdissement, fièvre créatrice ↔ somnolence |
| `Z4_DIAGONAL` | 38 | 9 | 18 | 11 | 18 | 13 | acrimonie ↔ acquiescement, aigreur ↔ mansuétude apaisée, allergie ↔ réceptivité estimante |
| `Z4_LAT_1_5` | 156 | 48 | 86 | 22 | 85 | 16 | absence cuisante ↔ réplétion douce, accueil amoureux ↔ ostracisme hautain, admiration aimante ↔ opprobre |
| `Z4_LAT_2_4` | 88 | 17 | 63 | 8 | 62 | 10 | acrimonie envieuse ↔ égards, acrophobie ↔ calme des hauteurs, adhésion fervente ↔ mise à distance |
| `Z5_AXIAL` | 12 | 6 | 3 | 3 | 2 | 6 | croyance ↔ paranoïa, crédibilité ↔ soupçon permanent, fiabilité ↔ défiance chronique |
| `Z5_DIAGONAL` | 20 | 8 | 5 | 7 | 5 | 7 | contrariété ↔ Contentement, créativité ↔ épuisement, curiosité durable ↔ indifférence lasse |
| `Z5_LAT_1_7` | 36 | 9 | 23 | 4 | 21 | 6 | abus de pouvoir ↔ légitimité, Accablement ↔ ressourcement espéré, agitation urgente ↔ attente sereine |
| `Z5_LAT_2_6` | 44 | 11 | 23 | 10 | 23 | 11 | allant optimiste ↔ découragement chronique, allégeance ↔ aliénation, confiance optimiste ↔ noirceur d'esprit |
| `Z5_LAT_3_5` | 28 | 9 | 13 | 6 | 11 | 7 | accueil bienveillant ↔ repli rigide, Affliction ↔ Félicité, alarme ↔ apaisement durable |

