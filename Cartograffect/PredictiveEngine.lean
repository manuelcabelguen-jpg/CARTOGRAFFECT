/-
Copyright (c) 2026 Manuel Cabelguen. All rights reserved.
SPDX-License-Identifier: AGPL-3.0-or-later
Author: Manuel Cabelguen
-/

namespace Cartograffect

namespace PredictiveEngine

/-!
## 1. Types fondamentaux des gradients et régimes fonctionnels
-/

-- Source : Document 1, §4 (Le Moteur prédictif) & §5 (Le Noyau affectif)
/--
Polarité discrète d'un gradient d'incertitude :
- `neg`  (−) : état d'incertitude (faible confiance dans la capacité de résolution).
- `zero` (0) : état de neutralité (signal sous le seuil de saillance propre au gradient).
- `pos`  (+) : état de certitude (confiance élevée dans la capacité de résolution).
Ces signes qualifient exclusivement un état computationnel et non une valence.
-/
inductive Polarity : Type where
  | neg  : Polarity
  | zero : Polarity
  | pos  : Polarity
  deriving DecidableEq, Repr, Inhabited

-- Source : Document 1, Résumé & §4 (Le Moteur prédictif)
/--
Modalités fonctionnelles du traitement de l'écart de prédiction :
- `charge`    : accumulation de l'écart de prédiction.
- `neutral`   : maintien sous le seuil de saillance (ni charge ni décharge).
- `discharge` : dissipation de l'écart de prédiction.
-/
inductive FunctionalRegime : Type where
  | charge    : FunctionalRegime
  | neutral   : FunctionalRegime
  | discharge : FunctionalRegime
  deriving DecidableEq, Repr, Inhabited

-- Source : Document 1, §4 (Le Moteur prédictif)
/-- Associe chaque polarité de gradient à sa modalité fonctionnelle de résolution. -/
def Polarity.toRegime : Polarity → FunctionalRegime
  | .neg  => .charge
  | .zero => .neutral
  | .pos  => .discharge

-- Source : Document 1, §4 (Le Moteur prédictif) & §6.2 (Antagonismes formels)
/-- Opérateur d'inversion formelle de la polarité d'un gradient. -/
def Polarity.invert : Polarity → Polarity
  | .neg  => .pos
  | .zero => .zero
  | .pos  => .neg

-- Source : Document 1, §4 (Le Moteur prédictif)
/-- Conversion unitaire d'une polarité en entier signé {-1, 0, +1}. -/
def Polarity.toInt : Polarity → Int
  | .neg  => -1
  | .zero => 0
  | .pos  => 1

-- Source : Document 1, §4 (Le Moteur prédictif)
/-- Indique si le gradient est engagé (c'est-à-dire tranché positivement ou négativement). -/
def Polarity.isEngaged : Polarity → Bool
  | .zero => false
  | .neg  => true
  | .pos  => true

/-!
## 2. Signaux d'entrée, Interfaces et Opérations inférentielles
-/

-- Source : Document 1, §4 (Le Moteur prédictif) & §6.3 (Dynamique de la Matrice)
/--
Grandeur d'entrée du Moteur prédictif : l'écart de prédiction que l'organisme doit résorber.
Intègre l'invariant d'hystérésis (§6.3) : le seuil de résorption homéostatique est inférieur
ou égal au seuil d'activation sensorielle initial, créant une plage de rémanence temporaire.
-/
structure SalientDiscrepancy where
  magnitude           : Nat
  sensoryThreshold    : Nat
  resorptionThreshold : Nat
  h_hysteresis        : resorptionThreshold ≤ sensoryThreshold
  deriving Repr

-- Source : Document 1, §4 (Le Moteur prédictif)
/-- Instance par défaut représentant un écart nul en régime homéostatique basal. -/
instance : Inhabited SalientDiscrepancy where
  default := {
    magnitude           := 0
    sensoryThreshold    := 1
    resorptionThreshold := 1
    h_hysteresis        := Nat.le_refl 1
  }

-- Source : Document 1, §4 (Le Moteur prédictif)
/-- Vérifie si l'écart de prédiction franchit le seuil de saillance sensorielle. -/
def SalientDiscrepancy.isSensorilySalient (d : SalientDiscrepancy) : Bool :=
  decide (d.sensoryThreshold ≤ d.magnitude)

-- Source : Document 1, §6.3 (Dynamique de la Matrice)
/--
Vérifie si l'écart résiduel demeure dans la fenêtre de rémanence temporaire
(entre le seuil de résorption homéostatique et le seuil d'activation initial).
-/
def SalientDiscrepancy.isInRemanenceWindow (d : SalientDiscrepancy) : Bool :=
  decide (d.resorptionThreshold ≤ d.magnitude ∧ d.magnitude < d.sensoryThreshold)

-- Source : Document 1, §4 (Le Moteur prédictif - Interface Perceptive)
/--
Interface Perceptive (versant sensoriel et actif de la frontière) :
Évalue le gradient de Contrôle (C : contrôlabilité pragmatique de la situation)
à partir des signaux afférents confrontés aux effets attendus de l'action.
-/
structure PerceptiveInterface where
  controleGradient : Polarity
  deriving DecidableEq, Repr, Inhabited

-- Source : Document 1, §4 (Le Moteur prédictif - Interface Subjective)
/--
Interface Subjective (versant prédictif interne de la frontière) :
Évalue le gradient d'Attente (A : révisabilité épistémique du modèle interne)
et génère l'Anticipation (`descendingSuspension = true` : suspension descendante endogène
orientant vers `(0, 0, 2)` et les centres `Z ≥ 2` lorsque le couplage est neutre `(A0, C0)`,
infra-liminaire, ou sous le seuil d'engagement attentionnel).
-/
structure SubjectiveInterface where
  attenteGradient      : Polarity
  descendingSuspension : Bool
  deriving DecidableEq, Repr, Inhabited

-- Source : Document 1, §4 (Le Moteur prédictif - Interface Attentionnelle) & Document 2, Préambule
/--
Interface Attentionnelle (mécanisme de pondération de la précision) :
N'évalue aucun contenu propre et ne produit aucun gradient polarisé.
Attribue un niveau de précision global (`allocatedPrecision` comparé à `engagementThreshold`),
un couple de précisions relatives entières `(precisionA, precisionC)` régissant le partage
discret du rayon `R(Z) = 2Z - 2` entre Attente (Axe X) et Contrôle (Axe Y) dès `Z ≥ 3`,
et indexe la profondeur additionnelle (`persistenceDepth`) liée à la persistance d'un écart
non résolu. Par défaut `(precisionA, precisionC) = (1, 1)` (partage symétrique diagonal).
-/
structure AttentionalInterface where
  allocatedPrecision  : Nat
  engagementThreshold : Nat
  persistenceDepth    : Nat
  precisionA          : Nat := 1
  precisionC          : Nat := 1
  deriving DecidableEq, Repr

/-- Instance par défaut maintenant un partage symétrique `(precisionA, precisionC) = (1, 1)`. -/
instance : Inhabited AttentionalInterface where
  default := {
    allocatedPrecision  := 0
    engagementThreshold := 0
    persistenceDepth    := 0
    precisionA          := 1
    precisionC          := 1
  }

-- Source : Document 1, §4 (Le Moteur prédictif - Interface Attentionnelle)
/-- Vérifie si la précision allouée franchit le seuil d'engagement attentionnel. -/
def AttentionalInterface.isEngaged (att : AttentionalInterface) : Bool :=
  decide (att.engagementThreshold ≤ att.allocatedPrecision)

-- Source : Document 1, §4 (Le Moteur prédictif)
/--
Les quatre opérations inférentielles interdépendantes et non séquentielles
formant la boucle récursive de circulation entre les trois interfaces.
-/
inductive InferentialOperation : Type where
  | ascendingSensory     : InferentialOperation -- Versant perceptif : inférence sensorielle ascendante
  | actionImplementation : InferentialOperation -- Versant sensorimoteur : mise en œuvre de l'action
  | contextualGenerative : InferentialOperation -- Interface Subjective : inférence générative contextuelle
  | integrativeWeighting : InferentialOperation -- Interface Attentionnelle : inférence intégrative pondérée
  deriving DecidableEq, Repr, Inhabited

-- Source : Document 1, §4 (Le Moteur prédictif - Décomposition fonctionnelle des 3 interfaces)
/-- Les trois interfaces fonctionnelles composant le Moteur prédictif. -/
inductive EngineInterface : Type where
  | perceptive  : EngineInterface
  | subjective  : EngineInterface
  | attentional : EngineInterface
  deriving DecidableEq, Repr, Inhabited

-- Source : Document 1, §4 (Circulation entre les interfaces)
/-- Associe chacune des quatre opérations inférentielles à l'interface fonctionnelle qui la porte. -/
def InferentialOperation.carrierInterface : InferentialOperation → EngineInterface
  | .ascendingSensory     => .perceptive
  | .actionImplementation => .perceptive
  | .contextualGenerative => .subjective
  | .integrativeWeighting => .attentional

/-!
## 3. Espace des couplages (A/C) et État global du Moteur prédictif
-/

-- Source : Document 1, §4 (Le Moteur prédictif & Figure 1)
/--
Couplage des deux gradients d'incertitude produits par le Moteur prédictif :
- `attente`  (A) : révisabilité du modèle génératif (Interface Subjective).
- `controle` (C) : contrôlabilité de la situation (Interface Perceptive).
-/
structure EngineCoupling where
  attente  : Polarity
  controle : Polarity
  deriving DecidableEq, Repr, Inhabited

-- Source : Document 1, §4 (Le Moteur prédictif)
/--
Neutralité globale du système : correspond exclusivement à l'état conjoint (A0, C0)
du Point de Veille.
-/
def EngineCoupling.isGlobalNeutrality (c : EngineCoupling) : Bool :=
  !c.attente.isEngaged && !c.controle.isEngaged

-- Source : Document 1, §4 (Le Moteur prédictif) & §5.2 (Modulation attentionnelle)
/--
Engagement unidimensionnel (régime axial) : une seule dimension (A ou C) est engagée
tandis que l'autre demeure sous son seuil de saillance (neutre).
-/
def EngineCoupling.isSingleEngaged (c : EngineCoupling) : Bool :=
  (c.attente.isEngaged && !c.controle.isEngaged) ||
  (!c.attente.isEngaged && c.controle.isEngaged)

-- Source : Document 1, §4 (Le Moteur prédictif) & §5.2 (Modulation attentionnelle)
/--
Engagement bidimensionnel conjoint (régime diagonal) : les deux dimensions A et C
sont tranchées simultanément.
-/
def EngineCoupling.isDualEngaged (c : EngineCoupling) : Bool :=
  c.attente.isEngaged && c.controle.isEngaged

-- Source : Document 1, §4 (Le Moteur prédictif)
/--
Liste exhaustive des 9 combinaisons d'états des gradients (A, C), définissant
les 9 possibilités d'action sur la voie ascendante réflexive et les 9 politiques
d'action sur la voie descendante comportementale.
-/
def allCouplings : List EngineCoupling := [
  ⟨.zero, .zero⟩,
  ⟨.pos,  .zero⟩, ⟨.neg,  .zero⟩, ⟨.zero, .pos⟩, ⟨.zero, .neg⟩,
  ⟨.pos,  .pos⟩,  ⟨.pos,  .neg⟩,  ⟨.neg,  .pos⟩, ⟨.neg,  .neg⟩
]

-- Source : Document 1, §4 (Le Moteur prédictif) & §7 (Boucle d'inférence active)
/--
État global du Moteur prédictif réunissant la grandeur d'entrée (écart de prédiction),
les trois interfaces fonctionnelles (Perceptive, Subjective et Attentionnelle) et l'indicateur
scalaire `allostaticMobilization` (amplitude transversale de mobilisation allostatique de la
trajectoire, sans constituer une coordonnée ni un canal formel supplémentaire, Option 1A).
-/
structure PredictiveEngineState where
  discrepancy          : SalientDiscrepancy
  perceptive           : PerceptiveInterface
  subjective           : SubjectiveInterface
  attentional          : AttentionalInterface
  allostaticMobilization : Nat := 0
  deriving Repr, Inhabited

/-- Met à jour l'amplitude de mobilisation allostatique `a` indépendamment des gradients `(A, C)`. -/
def PredictiveEngineState.withAllostaticMobilization
    (s : PredictiveEngineState) (a : Nat) : PredictiveEngineState :=
  { s with allostaticMobilization := a }

-- Source : Document 1, §4 (Le Moteur prédictif)
/-- Extrait le couplage (A, C) courant produit par les Interfaces Subjective et Perceptive. -/
def PredictiveEngineState.currentCoupling (s : PredictiveEngineState) : EngineCoupling :=
  { attente  := s.subjective.attenteGradient
    controle := s.perceptive.controleGradient }

-- Source : Document 1, §7 (Arbitrage attentionnel - étape 5 de la boucle)
/--
Opérateur dynamique de rétroaction (Arbitrage attentionnel) :
Réinjecte les nouveaux gradients d'Attente (voie épistémique vers l'Interface Subjective)
et de Contrôle (voie pragmatique vers l'Interface Perceptive).
-/
def PredictiveEngineState.feedbackUpdate
    (s : PredictiveEngineState)
    (newA : Polarity)
    (newC : Polarity)
    (newPrecision : Nat) : PredictiveEngineState :=
  { s with
    subjective  := { s.subjective with attenteGradient := newA }
    perceptive  := { s.perceptive with controleGradient := newC }
    attentional := { s.attentional with allocatedPrecision := newPrecision } }

-- Source : Document 1, §7 & Arbitrage 4 (Arbitrage attentionnel pondéré par π_A, π_C)
/--
Opérateur complet de rétroaction attentionnelle avec mise à jour des précisions relatives `(π_A, π_C)` :
étend `feedbackUpdate` en actualisant conjointement le couplage `(newA, newC)`, la précision
globale `newPrecision` et le partage `(newPrecisionA, newPrecisionC)`.
-/
def PredictiveEngineState.feedbackUpdateWeighted
    (s : PredictiveEngineState)
    (newA : Polarity)
    (newC : Polarity)
    (newPrecision newPrecisionA newPrecisionC : Nat) : PredictiveEngineState :=
  { s with
    subjective  := { s.subjective with attenteGradient := newA }
    perceptive  := { s.perceptive with controleGradient := newC }
    attentional := { s.attentional with
      allocatedPrecision := newPrecision
      precisionA         := newPrecisionA
      precisionC         := newPrecisionC } }

-- Source : Document 1, §4, §6.3 & §7 (Dynamique séquentielle du Moteur prédictif — Résolution R5)
/--
Opérateur de transition séquentielle d'un pas du Moteur prédictif (`engineStep`) :
1. Sous le seuil de saillance sensorielle (`!discrepancy.isSensorilySalient`) :
   - Dans la fenêtre de rémanence (`isInRemanenceWindow`), l'état persiste par hystérésis.
   - Sous le seuil de résorption homéostatique, le moteur revient au régime basal
     du Point de Veille (`(A0, C0)`, sans suspension descendante ni engagement).
2. Sous écart sensoriellement saillant (`discrepancy.isSensorilySalient = true`) :
   - Si le couplage est encore neutre `(A0, C0)` : l'Interface Perceptive rompt la neutralité
     (amorçage ascendant de la Surprise `(0, 0, 1)` en l'absence de suspension préalable).
   - Sinon, si la suspension descendante est inactive et l'attention non engagée :
     l'Interface Subjective active `descendingSuspension := true` (orientation vers l'Anticipation `(0, 0, 2)`).
   - Sinon, si la précision attentionnelle demeure sous le seuil d'engagement :
     l'Interface Attentionnelle élève la précision au seuil (`allocatedPrecision := engagementThreshold`,
     déploiement sur la couronne).
   - Sinon (déjà engagé sur couronne avec écart persistant) : l'état actif est maintenu.
-/
def engineStep (s : PredictiveEngineState) : PredictiveEngineState :=
  let c := s.currentCoupling
  if !s.discrepancy.isSensorilySalient then
    if s.discrepancy.isInRemanenceWindow then
      s
    else if s.subjective.descendingSuspension then
      match s.attentional.persistenceDepth with
      | k + 1 =>
        { s with
          perceptive             := { controleGradient := .zero }
          subjective             := { attenteGradient := .zero, descendingSuspension := true }
          attentional            := { s.attentional with allocatedPrecision := 0, persistenceDepth := k }
          allostaticMobilization := 0 }
      | 0 =>
        { s with
          perceptive             := { controleGradient := .zero }
          subjective             := { attenteGradient := .zero, descendingSuspension := false }
          attentional            := { s.attentional with allocatedPrecision := 0, persistenceDepth := 0 }
          allostaticMobilization := 0 }
    else
      { s with
        perceptive             := { controleGradient := .zero }
        subjective             := { attenteGradient := .zero, descendingSuspension := false }
        attentional            := { s.attentional with allocatedPrecision := 0, persistenceDepth := 0 }
        allostaticMobilization := 0 }
  else if c.isGlobalNeutrality then
    if !s.subjective.descendingSuspension && s.attentional.isEngaged then
      { s with
        perceptive  := { controleGradient := .pos }
        attentional := { s.attentional with
          allocatedPrecision  := 0
          engagementThreshold := max 1 s.attentional.engagementThreshold
          persistenceDepth    := 0 } }
    else
      { s with perceptive := { controleGradient := .pos } }
  else if !s.subjective.descendingSuspension && !s.attentional.isEngaged then
    { s with
      subjective  := { s.subjective with descendingSuspension := true }
      attentional := { s.attentional with persistenceDepth := 0 } }
  else if !s.attentional.isEngaged then
    { s with attentional := { s.attentional with allocatedPrecision := s.attentional.engagementThreshold } }
  else
    s

/-- Pas élémentaire d'`engineStep` depuis la neutralité globale sous écart saillant non engagé :
    amorçage ascendant sur l'Interface Perceptive (`controleGradient := .pos`). -/
theorem engineStep_of_salient_neutral (s : PredictiveEngineState)
    (h_sal : s.discrepancy.isSensorilySalient = true)
    (h_neut : s.currentCoupling.isGlobalNeutrality = true)
    (h_uneng : s.attentional.isEngaged = false) :
    engineStep s = { s with perceptive := { controleGradient := .pos } } := by
  unfold engineStep
  simp [h_sal, h_neut, h_uneng]

/-- Pas élémentaire d'`engineStep` depuis la Surprise (`!descendingSuspension`, `!isEngaged`) :
    activation de la suspension descendante endogène (`descendingSuspension := true`) et
    normalisation `persistenceDepth := 0` (Option 2a : transition stricte `1 → 2`). -/
theorem engineStep_of_salient_nonneutral_unsuspended (s : PredictiveEngineState)
    (h_sal : s.discrepancy.isSensorilySalient = true)
    (h_non_neut : s.currentCoupling.isGlobalNeutrality = false)
    (h_nosusp : s.subjective.descendingSuspension = false)
    (h_uneng : s.attentional.isEngaged = false) :
    engineStep s =
      { s with
        subjective  := { s.subjective with descendingSuspension := true }
        attentional := { s.attentional with persistenceDepth := 0 } } := by
  unfold engineStep
  simp [h_sal, h_non_neut, h_nosusp, h_uneng]

/-- Pas élémentaire d'`engineStep` depuis la suspension endogène non engagée :
    élévation de la précision au seuil d'engagement (`allocatedPrecision := engagementThreshold`). -/
theorem engineStep_of_salient_nonneutral_suspended_unengaged (s : PredictiveEngineState)
    (h_sal : s.discrepancy.isSensorilySalient = true)
    (h_non_neut : s.currentCoupling.isGlobalNeutrality = false)
    (h_susp : s.subjective.descendingSuspension = true)
    (h_uneng : s.attentional.isEngaged = false) :
    engineStep s =
      { s with attentional := { s.attentional with allocatedPrecision := s.attentional.engagementThreshold } } := by
  unfold engineStep
  simp [h_sal, h_non_neut, h_susp, h_uneng]

/-!
## 4. Démonstration des invariants fondamentaux du Moteur prédictif
-/

/-- Invariant 1 : L'inversion de polarité d'un gradient est une involution stricte. -/
theorem Polarity.invert_involutive (p : Polarity) : p.invert.invert = p := by
  cases p <;> rfl

/-- Invariant 2 : Le régime neutre correspond exclusivement à la polarité nulle (0). -/
theorem Polarity.toRegime_neutral_iff (p : Polarity) :
    p.toRegime = .neutral ↔ p = .zero := by
  cases p <;> decide

/--
Invariant 3 (Doc. 1, §4) : La neutralité d'un seul gradient n'implique pas la neutralité
globale du système, puisque l'autre gradient peut simultanément être engagé.
-/
theorem single_neutral_not_global_neutral :
    ∃ c : EngineCoupling, c.attente = .zero ∧ c.isGlobalNeutrality = false := by
  refine ⟨⟨.zero, .pos⟩, rfl, rfl⟩

/--
Invariant 4 (Doc. 1, §4) : Le répertoire des couplages (A, C) comporte exactement
9 configurations distinctes (9 possibilités d'action réflexives / 9 politiques comportementales).
-/
theorem allCouplings_card : allCouplings.length = 9 := rfl

/--
Invariant 5 : Complétude de l'espace des couplages — tout couplage possible des gradients
d'Attente et de Contrôle appartient aux 9 combinaisons répertoriées.
-/
theorem mem_allCouplings (c : EngineCoupling) : c ∈ allCouplings := by
  cases c with
  | mk a ctrl =>
    cases a <;> cases ctrl <;> decide

/--
Invariant 6 (Trichotomie fonctionnelle du Moteur prédictif, Doc. 1, §4) :
Tout couplage (A, C) se répartit de manière mutuellement exclusive entre :
1. La neutralité globale (A0, C0),
2. L'engagement unidimensionnel (exactement un gradient tranché),
3. L'engagement bidimensionnel conjoint (les deux gradients tranchés).
-/
theorem coupling_regime_partition (c : EngineCoupling) :
    (c.isGlobalNeutrality = true ∧ c.isSingleEngaged = false ∧ c.isDualEngaged = false) ∨
    (c.isGlobalNeutrality = false ∧ c.isSingleEngaged = true ∧ c.isDualEngaged = false) ∨
    (c.isGlobalNeutrality = false ∧ c.isSingleEngaged = false ∧ c.isDualEngaged = true) := by
  cases c with
  | mk a ctrl =>
    cases a <;> cases ctrl <;> decide

/--
Invariant 7 (Rétroaction de l'arbitrage attentionnel, Doc. 1, §7) :
L'opérateur `feedbackUpdate` réinjecte exactement le nouveau couplage `(newA, newC)` et la
nouvelle précision allouée `newPrecision`, tout en conservant l'écart sensoriel d'entrée.
-/
theorem feedbackUpdate_couples_gradients
    (s : PredictiveEngineState) (newA newC : Polarity) (newPrecision : Nat) :
    (s.feedbackUpdate newA newC newPrecision).currentCoupling = ⟨newA, newC⟩ ∧
    (s.feedbackUpdate newA newC newPrecision).attentional.allocatedPrecision = newPrecision ∧
    (s.feedbackUpdate newA newC newPrecision).discrepancy = s.discrepancy :=
  ⟨rfl, rfl, rfl⟩

/--
Invariant 7bis (Rétroaction pondérée `(π_A, π_C)`, Arbitrage 4) :
L'opérateur `feedbackUpdateWeighted` réinjecte exactement `(newA, newC, newPrecision, newPrecisionA, newPrecisionC)`
tout en conservant l'écart sensoriel d'entrée.
-/
theorem feedbackUpdateWeighted_couples_precision
    (s : PredictiveEngineState) (newA newC : Polarity)
    (newPrecision newPrecisionA newPrecisionC : Nat) :
    (s.feedbackUpdateWeighted newA newC newPrecision newPrecisionA newPrecisionC).currentCoupling = ⟨newA, newC⟩ ∧
    (s.feedbackUpdateWeighted newA newC newPrecision newPrecisionA newPrecisionC).attentional.allocatedPrecision = newPrecision ∧
    (s.feedbackUpdateWeighted newA newC newPrecision newPrecisionA newPrecisionC).attentional.precisionA = newPrecisionA ∧
    (s.feedbackUpdateWeighted newA newC newPrecision newPrecisionA newPrecisionC).attentional.precisionC = newPrecisionC ∧
    (s.feedbackUpdateWeighted newA newC newPrecision newPrecisionA newPrecisionC).discrepancy = s.discrepancy :=
  ⟨rfl, rfl, rfl, rfl, rfl⟩

/--
Invariant 8 (Couverture des trois interfaces par la boucle inférentielle, Doc. 1, §4) :
Toute interface du Moteur prédictif est portée par au moins une opération inférentielle.
-/
theorem inferential_loop_covers_interfaces (iface : EngineInterface) :
    ∃ op : InferentialOperation, op.carrierInterface = iface := by
  cases iface
  · exact ⟨.ascendingSensory, rfl⟩
  · exact ⟨.contextualGenerative, rfl⟩
  · exact ⟨.integrativeWeighting, rfl⟩

/--
Invariant 9 (Rémanence dynamique du Moteur prédictif, Doc. 1, §6.3) :
Lorsque l'écart résiduel demeure dans la fenêtre de rémanence temporaire, `engineStep`
maintient l'état du Moteur inchangé par hystérésis.
-/
theorem engineStep_remanence (s : PredictiveEngineState)
    (h_rem : s.discrepancy.isInRemanenceWindow = true) :
    engineStep s = s := by
  unfold SalientDiscrepancy.isInRemanenceWindow at h_rem
  simp only [decide_eq_true_eq] at h_rem
  have h_nsal : s.discrepancy.isSensorilySalient = false := by
    unfold SalientDiscrepancy.isSensorilySalient
    simp only [decide_eq_false_iff_not, Nat.not_le]
    exact h_rem.2
  have h_rem_b : s.discrepancy.isInRemanenceWindow = true := by
    unfold SalientDiscrepancy.isInRemanenceWindow
    exact decide_eq_true h_rem
  unfold engineStep
  simp only [h_nsal, Bool.not_false, ↓reduceIte, h_rem_b]

/--
Invariant 10 (Progression séquentielle en quatre phases dans le Moteur, Doc. 1, §4 & §7 — R5) :
Depuis un état basal neutre soumis à un écart saillant non engagé (`s0`), trois applications
successives de `engineStep` font parcourir les quatre régimes séquentiels :
1. `s0` : neutralité sans suspension ni engagement (Veille),
2. `s1 = engineStep s0` : rupture perceptive non neutre sans suspension ni engagement (Surprise),
3. `s2 = engineStep s1` : activation de la suspension descendante endogène (Anticipation),
4. `s3 = engineStep s2` : franchissement du seuil d'engagement attentionnel (déploiement sur couronne).
-/
theorem engineStep_phase_progression (s0 : PredictiveEngineState)
    (h_sal : s0.discrepancy.isSensorilySalient = true)
    (h_neut : s0.currentCoupling.isGlobalNeutrality = true)
    (h_nosusp : s0.subjective.descendingSuspension = false)
    (h_uneng : s0.attentional.isEngaged = false) :
    let s1 := engineStep s0
    let s2 := engineStep s1
    let s3 := engineStep s2
    (s1.discrepancy.isSensorilySalient = true ∧ s1.currentCoupling.isGlobalNeutrality = false ∧
     s1.subjective.descendingSuspension = false ∧ s1.attentional.isEngaged = false) ∧
    (s2.discrepancy.isSensorilySalient = true ∧ s2.currentCoupling.isGlobalNeutrality = false ∧
     s2.subjective.descendingSuspension = true ∧ s2.attentional.isEngaged = false) ∧
    (s3.discrepancy.isSensorilySalient = true ∧ s3.currentCoupling.isGlobalNeutrality = false ∧
     s3.subjective.descendingSuspension = true ∧ s3.attentional.isEngaged = true) := by
  have h1 : engineStep s0 = { s0 with perceptive := { controleGradient := .pos } } := by
    unfold engineStep
    simp [h_sal, h_neut, h_uneng]
  have h_s1_neut : ({ s0 with perceptive := { controleGradient := .pos } } : PredictiveEngineState).currentCoupling.isGlobalNeutrality = false := by
    unfold PredictiveEngineState.currentCoupling EngineCoupling.isGlobalNeutrality Polarity.isEngaged
    simp
  have h2 : engineStep (engineStep s0) =
      { s0 with
        perceptive  := { controleGradient := .pos }
        subjective  := { s0.subjective with descendingSuspension := true }
        attentional := { s0.attentional with persistenceDepth := 0 } } := by
    rw [h1]
    unfold engineStep
    simp only [h_sal, Bool.not_true, ↓reduceIte, h_s1_neut, Bool.false_eq_true,
      h_nosusp, Bool.not_false, h_uneng, Bool.and_self]
  have h_s2_neut : ({ s0 with
        perceptive  := { controleGradient := .pos }
        subjective  := { s0.subjective with descendingSuspension := true }
        attentional := { s0.attentional with persistenceDepth := 0 } } : PredictiveEngineState).currentCoupling.isGlobalNeutrality = false := by
    unfold PredictiveEngineState.currentCoupling EngineCoupling.isGlobalNeutrality Polarity.isEngaged
    simp
  have h_s2_uneng : ({ s0.attentional with persistenceDepth := 0 } : AttentionalInterface).isEngaged = false :=
    h_uneng
  have h3 : engineStep (engineStep (engineStep s0)) =
      { s0 with
        perceptive  := { controleGradient := .pos }
        subjective  := { s0.subjective with descendingSuspension := true }
        attentional := { s0.attentional with
          allocatedPrecision := s0.attentional.engagementThreshold
          persistenceDepth   := 0 } } := by
    rw [h2]
    unfold engineStep
    simp only [h_sal, Bool.not_true, ↓reduceIte, h_s2_neut, Bool.false_eq_true,
      Bool.false_and, h_s2_uneng, Bool.not_false]
  have h_s3_neut : ({ s0 with
        perceptive  := { controleGradient := .pos }
        subjective  := { s0.subjective with descendingSuspension := true }
        attentional := { s0.attentional with
          allocatedPrecision := s0.attentional.engagementThreshold
          persistenceDepth   := 0 } } : PredictiveEngineState).currentCoupling.isGlobalNeutrality = false := by
    unfold PredictiveEngineState.currentCoupling EngineCoupling.isGlobalNeutrality Polarity.isEngaged
    simp
  have h_s3_eng : ({ s0 with
        perceptive  := { controleGradient := .pos }
        subjective  := { s0.subjective with descendingSuspension := true }
        attentional := { s0.attentional with
          allocatedPrecision := s0.attentional.engagementThreshold
          persistenceDepth   := 0 } } : PredictiveEngineState).attentional.isEngaged = true := by
    unfold AttentionalInterface.isEngaged
    simp
  dsimp only
  rw [h3, h2, h1]
  exact ⟨⟨h_sal, h_s1_neut, h_nosusp, h_uneng⟩,
         ⟨h_sal, h_s2_neut, rfl, h_uneng⟩,
         ⟨h_sal, h_s3_neut, rfl, h_s3_eng⟩⟩

end PredictiveEngine

end Cartograffect
