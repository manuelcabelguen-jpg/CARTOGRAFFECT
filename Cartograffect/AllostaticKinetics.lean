/-
Copyright (c) 2026 Manuel Cabelguen. All rights reserved.
SPDX-License-Identifier: AGPL-3.0-or-later
Author: Manuel Cabelguen
-/

import Cartograffect.PredictiveEngine
import Cartograffect.CoreAffect
import Cartograffect.AffectiveMatrix
import Cartograffect.AffectiveTaxonomy
import Cartograffect.PredictiveCircuit
import Cartograffect.EndToEndBridge

namespace Cartograffect

namespace AllostaticKinetics

open PredictiveEngine
open CoreAffect
open AffectiveMatrix
open AffectiveTaxonomy
open PredictiveCircuit
open EndToEndBridge

/-!
# Cinétique bi-échelle de la mobilisation allostatique — Option A2-β (`v3.1.0`)

Extension canonique vérifiée dédiée (hors des 8 modules normatifs cœur v3.0 à `148/169`,
`Init` uniquement, `0 sorry`, `0 native_decide`, `warningAsError := true`).

Formalise la dérivation cinétique **Option A2-β** de la mobilisation allostatique transversale
à partir de la trajectoire dans `(X, Y, Z)` et de la précision maintenue sur les écarts ascendants
(`piEps`), **sans ajouter de 4e coordonnée spatiale ni de canal autonome indépendant** :
1. **Mobilisation aiguë phasique `M_t` (`acuteMobilization`)** : fonctionnelle de la vitesse de
   transition `(wXY * d_1 + wZ * |ΔZ|)`, de la charge courante et de `piEps` ;
2. **Charge allostatique cumulée tonique `L_t` (`nextAllostaticLoad`)** : accumulateur entier
   borné (`λ_L / S < 1`) avec bonus de récupération `η_rec` à `Veille (0, 0, 0)` ou lors d'une
   résolution active (`Charge → Décharge`), sans rétroaction sur `(ρ, κ)` (A2-γ différée post-Étude 1).

Distinction clinique garantie : deux trajectoires aboutissant exactement aux mêmes coordonnées
`(X, Y, Z)` peuvent exhiber des profils opposés — crise aiguë sur terrain reposé (`M` haut, `L` bas)
vs épuisement chronique ralenti (`M` bas, `L` haut) — et l'inertie de récupération persiste après
le retour cognitif à `Veille (0, 0, 0)`.
-/

/-!
## 1. Paramètres validés et observables cinétiques bi-échelles (Option A2-β)
-/

/-- Paramètres entiers exacts de la cinétique allostatique bi-échelle Option A2-β.
    Échelle de normalisation `S = 2 * halfScale > 0`, facteur de mémoire `0 < lambdaL < S`. -/
structure AllostaticKineticsParams where
  halfScale   : Nat
  lambdaL     : Nat
  mMax        : Nat
  etaRec      : Nat
  wXY         : Nat
  wZ          : Nat
  wCharge     : Nat
  h_half_pos  : halfScale > 0
  h_lambda_pos : lambdaL > 0
  h_lambda_lt : lambdaL < 2 * halfScale
  h_mMax_pos  : mMax > 0
  h_eta_pos   : etaRec > 0
  h_wXY_pos   : wXY > 0
  h_wZ_pos    : wZ > 0
  h_wCharge_pos : wCharge > 0

/-- Paramétrisation canonique par défaut (`S = 1000`, `λ_L / S = 0.80`, `M_max = 1000`, `η_rec = 100`). -/
instance : Inhabited AllostaticKineticsParams where
  default := {
    halfScale     := 500
    lambdaL       := 800
    mMax          := 1000
    etaRec        := 100
    wXY           := 1
    wZ            := 2
    wCharge       := 1
    h_half_pos    := by decide
    h_lambda_pos  := by decide
    h_lambda_lt   := by decide
    h_mMax_pos    := by decide
    h_eta_pos     := by decide
    h_wXY_pos     := by decide
    h_wZ_pos      := by decide
    h_wCharge_pos := by decide
  }

/-- Distance `L1` horizontale entre deux positions `(X, Y)` du Noyau affectif. -/
def pointL1Dist (p q : CoreAffectPoint) : Nat :=
  (q.x - p.x).natAbs + (q.y - p.y).natAbs

/-- Amplitude verticale `|ΔZ|` entre deux strates hiérarchiques. -/
def verticalJump (p q : CoreAffectPoint) : Nat :=
  ((q.z : Int) - (p.z : Int)).natAbs

/-- Échelle entière exacte de normalisation radiale (`lcm(1, 2, 4, 6, 8) = 24`,
    zéro troncature sur toutes les strates normatives `Z = 0..5`, Arbitrage 2A). -/
def radialNormScale : Nat := 24

/-- Rayon effectif de normalisation `max(1, max(R(z_prev), R(z_curr)))`
    (`1` sur `Z ≤ 1`, puis `2, 4, 6, 8` sur `Z = 2..5`). -/
def effectiveCrownRadius (p q : CoreAffectPoint) : Nat :=
  max 1 (max (crownRadius p.z) (crownRadius q.z))

/-- Vitesse horizontale normalisée par `R(Z)` à l'échelle exacte `radialNormScale = 24` :
    `floor(24 * d_1(p, q) / R_eff)`. -/
def normalizedHorizontalStep (p q : CoreAffectPoint) : Nat :=
  (radialNormScale * pointL1Dist p q) / effectiveCrownRadius p q

/-- Vitesse de transition pondérée normalisée par `R(Z)` sur la trajectoire dans `(X, Y, Z)` (Arbitrage 2A). -/
def transitionVelocity (k : AllostaticKineticsParams) (p q : CoreAffectPoint) : Nat :=
  k.wXY * normalizedHorizontalStep p q + k.wZ * radialNormScale * verticalJump p q

/-- Nombre de gradients en régime de Charge (`-`) dans le couplage courant (`0`, `1` ou `2`). -/
def chargeCount (c : EngineCoupling) : Nat :=
  (if c.attente == .neg then 1 else 0) + (if c.controle == .neg then 1 else 0)

/-- Numérateur de l'engagement attentionnel radial `r₁ = (|X| + |Y|) / R(Z) ∈ [0, 1]` (Arbitrage 2A). -/
def radialEngagementNum (p : CoreAffectPoint) : Nat :=
  p.displacementSum

/-- Dénominateur de l'engagement attentionnel radial `max(1, R(Z))` (Arbitrage 2A). -/
def radialEngagementDen (p : CoreAffectPoint) : Nat :=
  max 1 (crownRadius p.z)

/-- Correspondance exacte entre la polarité d'un gradient et le signe d'une coordonnée. -/
def polarityMatchesCoord (pol : Polarity) (v : Int) : Bool :=
  match pol with
  | .zero => v == 0
  | .pos  => v > 0
  | .neg  => v < 0

/-- Cohérence géométrique exacte entre un couplage `(A, C)` et un point `(X, Y, Z)`
    sur la surface pleine `isValidFilledCoreAffect` (Arbitrage 2A). -/
def isCouplingPointCoherent (c : EngineCoupling) (p : CoreAffectPoint) : Prop :=
  isValidFilledCoreAffect p ∧
  if p.z ≤ 1 || c.isGlobalNeutrality then
    p.isCentral
  else
    p.isCentral ∨
    (polarityMatchesCoord c.attente p.x = true ∧ polarityMatchesCoord c.controle p.y = true)

/-- Mobilisation allostatique aiguë phasique `M_t` normalisée par `R(Z)` (échelle `radialNormScale = 24`),
    dérivée de la vitesse de transition, de la charge courante et de la précision ascendante `piEps`. -/
def acuteMobilization (k : AllostaticKineticsParams) (pPrev pCurr : CoreAffectPoint)
    (cCurr : EngineCoupling) (piEps : Nat) : Nat :=
  piEps * (transitionVelocity k pPrev pCurr + k.wCharge * radialNormScale * chargeCount cCurr)

/-- Mobilisation aiguë plafonnée à `k.mMax` pour la mise à jour de la charge cumulée `L_t`. -/
def cappedAcuteMobilization (k : AllostaticKineticsParams) (pPrev pCurr : CoreAffectPoint)
    (cCurr : EngineCoupling) (piEps : Nat) : Nat :=
  min (acuteMobilization k pPrev pCurr cCurr piEps) k.mMax

/-- Indicateur booléen exact de présence au Point de Veille `(0, 0, 0)`. -/
def isVeillePoint (p : CoreAffectPoint) : Bool :=
  p.x == 0 && p.y == 0 && p.z == 0

/-- Bonus de récupération allostatique : actif exclusivement au Point de Veille `(0, 0, 0)`
    ou lors d'une résolution active (`Charge → Décharge`). Une extinction passive (`Charge → Neutre`)
    hors Veille ne déclenche aucun bonus. -/
def recoveryBonus (k : AllostaticKineticsParams) (pCurr : CoreAffectPoint)
    (cPrev cCurr : EngineCoupling) : Nat :=
  if isVeillePoint pCurr || decide (activeResolutionCount cPrev cCurr > 0) then
    k.etaRec
  else
    0

/-- Récurrence entière exacte de la charge allostatique cumulée `L_{t+1}` (soustraction tronquée `Nat`). -/
def nextAllostaticLoad (k : AllostaticKineticsParams) (load : Nat)
    (pPrev pCurr : CoreAffectPoint) (cPrev cCurr : EngineCoupling) (piEps : Nat) : Nat :=
  (k.lambdaL * load) / (2 * k.halfScale)
    + cappedAcuteMobilization k pPrev pCurr cCurr piEps
    - recoveryBonus k pCurr cPrev cCurr

/-- Borne supérieure invariante exacte `L_max = floor(S * M_max / (S - λ_L))`. -/
def allostaticLoadBound (k : AllostaticKineticsParams) : Nat :=
  let s := 2 * k.halfScale
  (s * k.mMax) / (s - k.lambdaL)

/-- État cinétique de trajectoire couplant un point `(X, Y, Z)` aux deux observables `(M_t, L_t)`. -/
structure AllostaticKineticState where
  point      : CoreAffectPoint
  coupling   : EngineCoupling
  acuteM     : Nat
  cumulatedL : Nat
  deriving DecidableEq, Repr

/-- État initial au repos basal `Veille (0, 0, 0)` (`M = 0`, `L = 0`). -/
instance : Inhabited AllostaticKineticState where
  default := {
    point      := ⟨0, 0, 0⟩
    coupling   := ⟨.zero, .zero⟩
    acuteM     := 0
    cumulatedL := 0
  }

/-- Pas cinétique complet Option A2-β : la géométrie `(X, Y, Z)` provient exclusivement
    de `projectToCoreAffect sNext` et n'est jamais modifiée par `(M_t, L_t)`. -/
def stepKinetics (k : AllostaticKineticsParams) (st : AllostaticKineticState)
    (sNext : PredictiveEngineState) (piEps : Nat) : AllostaticKineticState :=
  let pNext := projectToCoreAffect sNext
  let cNext := sNext.currentCoupling
  { point      := pNext
    coupling   := cNext
    acuteM     := acuteMobilization k st.point pNext cNext piEps
    cumulatedL := nextAllostaticLoad k st.cumulatedL st.point pNext st.coupling cNext piEps }

/-- Évaluation de la Matrice affective en injectant la mobilisation aiguë dérivée `ks.acuteM`
    dans le champ scalaire interne `allostaticMobilization` (compatibilité Option A1 / A2-β). -/
def evaluateMatrixWithKinetics (s : PredictiveEngineState) (ks : AllostaticKineticState)
    (mapping : PhenomenologicalMapping := canonicalMapping) : AffectiveMatrixState :=
  evaluateMatrix (evaluateCoreAffect s) ks.acuteM mapping

/-- Opérateur unitaire de récupération tonique au Point de Veille `(0, 0, 0)` sans perturbation (`piEps = 0`). -/
def veilleRecoveryStep (k : AllostaticKineticsParams) (load : Nat) : Nat :=
  nextAllostaticLoad k load ⟨0, 0, 0⟩ ⟨0, 0, 0⟩ ⟨.zero, .zero⟩ ⟨.zero, .zero⟩ 0

/-!
## 2. Théorèmes certifiés (`Init` seul, `0 sorry`, `0 native_decide`)
-/

/-- [1/11] Invariance stricte de la projection du Noyau affectif sous la cinétique Option A2-β. -/
theorem kinetics_preserves_core_projection
    (k : AllostaticKineticsParams) (st : AllostaticKineticState)
    (sNext : PredictiveEngineState) (piEps : Nat)
    (ks : AllostaticKineticState) (mapping : PhenomenologicalMapping) :
    (stepKinetics k st sNext piEps).point = projectToCoreAffect sNext ∧
    isValidCoreAffect (stepKinetics k st sNext piEps).point ∧
    (evaluateMatrixWithKinetics sNext ks mapping).core = evaluateCoreAffect sNext := by
  refine ⟨rfl, engine_induces_valid_core_affect sNext, rfl⟩

/-- [2/11] Invariance stricte de l'antagoniste géométrique, de la valence et du pôle de Contrôle
    vis-à-vis de la cinétique `(M_t, L_t)` (préservation intégrale d'Option 1A). -/
theorem kinetics_preserves_antagonist
    (s : PredictiveEngineState) (ks1 ks2 : AllostaticKineticState)
    (mapping : PhenomenologicalMapping) :
    (evaluateMatrixWithKinetics s ks1 mapping).antagonist =
      (evaluateMatrixWithKinetics s ks2 mapping).antagonist ∧
    (evaluateMatrixWithKinetics s ks1 mapping).valence =
      (evaluateMatrixWithKinetics s ks2 mapping).valence ∧
    (evaluateMatrixWithKinetics s ks1 mapping).controlPole =
      (evaluateMatrixWithKinetics s ks2 mapping).controlPole ∧
    (evaluateMatrixWithKinetics s ks1 mapping).allostaticMobilization = ks1.acuteM :=
  ⟨rfl, rfl, rfl, rfl⟩

/-- [3/11] Nullité exacte de la mobilisation aiguë au repos homéostatique `Veille → Veille`. -/
theorem acuteMobilization_zero_at_veille_rest
    (k : AllostaticKineticsParams) (piEps : Nat) :
    acuteMobilization k ⟨0, 0, 0⟩ ⟨0, 0, 0⟩ ⟨.zero, .zero⟩ piEps = 0 := by
  unfold acuteMobilization transitionVelocity normalizedHorizontalStep effectiveCrownRadius
    pointL1Dist verticalJump chargeCount
  simp

/-- [4/11] Monotonie de la mobilisation aiguë `M_t` vis-à-vis de la précision ascendante `piEps`. -/
theorem acuteMobilization_monotone_in_piEps
    (k : AllostaticKineticsParams) (pPrev pCurr : CoreAffectPoint)
    (cCurr : EngineCoupling) {pi1 pi2 : Nat} (h : pi1 ≤ pi2) :
    acuteMobilization k pPrev pCurr cCurr pi1 ≤ acuteMobilization k pPrev pCurr cCurr pi2 := by
  unfold acuteMobilization
  exact Nat.mul_le_mul_right _ h

/-- [5] Dissociation clinique exacte entre intensité aiguë `M_t` et charge allostatique cumulée `L_t`
    sur une transition **strictement conforme Option 2a** (`Z = 2 → Z = 3`, `ΔZ = +1`) et cohérente
    géométriquement (`Dégoût (-1, -1, 2) → (-1, -3, 3)`, `piEps = 5` vs `piEps = 1`) :
    - crise aiguë sur terrain reposé (`M = 540`, `L = 540`) ;
    - épuisement chronique ralenti (`M = 48`, `L = 1648`). -/
theorem acute_vs_cumulated_dissociation :
    let k : AllostaticKineticsParams := default
    let startPt  : CoreAffectPoint := ⟨-1, -1, 2⟩
    let targetPt : CoreAffectPoint := ⟨-1, -3, 3⟩
    let targetC  : EngineCoupling  := ⟨.neg, .neg⟩
    let mAcute   := acuteMobilization k startPt targetPt targetC 5
    let lAcute   := nextAllostaticLoad k 0 startPt targetPt targetC targetC 5
    let mExhaust := acuteMobilization k targetPt targetPt targetC 1
    let lExhaust := nextAllostaticLoad k 2000 targetPt targetPt targetC targetC 1
    isValidVerticalStep2a startPt.z targetPt.z ∧
    isCouplingPointCoherent targetC startPt ∧
    isCouplingPointCoherent targetC targetPt ∧
    mAcute = 540 ∧ lAcute = 540 ∧
    mExhaust = 48 ∧ lExhaust = 1648 ∧
    mAcute > mExhaust ∧ lAcute < lExhaust := by
  refine ⟨Or.inr (Or.inl rfl), ?_, ?_, by decide, by decide, by decide, by decide, by decide, by decide⟩
  · exact ⟨Or.inr ⟨by decide, by decide⟩, Or.inr ⟨rfl, rfl⟩⟩
  · exact ⟨Or.inr ⟨by decide, by decide⟩, Or.inr ⟨rfl, rfl⟩⟩

/-- [6/11] Invariance de la borne supérieure exacte `L_max = floor(S * M_max / (S - λ_L))`
    pour la charge allostatique cumulée `L_t` (analogue exact de `charge_accumulator_bounded`). -/
theorem allostaticLoad_bounded
    (k : AllostaticKineticsParams) (load : Nat)
    (pPrev pCurr : CoreAffectPoint) (cPrev cCurr : EngineCoupling) (piEps : Nat)
    (h_le : load ≤ allostaticLoadBound k) :
    nextAllostaticLoad k load pPrev pCurr cPrev cCurr piEps ≤ allostaticLoadBound k := by
  let s := 2 * k.halfScale
  let l := k.lambdaL
  let m := k.mMax
  let lMax := (s * m) / (s - l)
  have hs_pos : 0 < s := by have := k.h_half_pos; omega
  have hl_lt : l < s := k.h_lambda_lt
  have hd_pos : 0 < s - l := by omega
  have hd_le : s - l ≤ s := by omega
  have h_sm_ge : (s - l) * m ≤ s * m := Nat.mul_le_mul_right m hd_le
  have hlMax_ge_m : m ≤ lMax := by
    have hq : m = ((s - l) * m) / (s - l) := (Nat.mul_div_right m hd_pos).symm
    rw [hq]
    exact Nat.div_le_div_right h_sm_ge
  have h_div_add : (s - l) * lMax + (s * m) % (s - l) = s * m := Nat.div_add_mod (s * m) (s - l)
  have h_mod_lt : (s * m) % (s - l) < s - l := Nat.mod_lt (s * m) hd_pos
  have h_decomp : (s - l) * lMax + l * lMax = s * lMax := by
    rw [← Nat.add_mul, Nat.sub_add_cancel (Nat.le_of_lt hl_lt)]
  have h_rhs_eq : s * (lMax - m + 1) + s * m = s * lMax + s := by
    rw [Nat.mul_add, Nat.mul_sub_left_distrib, Nat.mul_one]
    have h_sm : s * m ≤ s * lMax := Nat.mul_le_mul_left s hlMax_ge_m
    omega
  have h_lt_s : l * lMax < s * (lMax - m + 1) := by omega
  have h_div_lt : (l * lMax) / s < lMax - m + 1 := Nat.div_lt_of_lt_mul h_lt_s
  have h_ll_le : (l * load) / s ≤ (l * lMax) / s :=
    Nat.div_le_div_right (Nat.mul_le_mul_left l h_le)
  have h_cap_le : cappedAcuteMobilization k pPrev pCurr cCurr piEps ≤ m :=
    Nat.min_le_right _ _
  unfold nextAllostaticLoad
  change (l * load) / s + cappedAcuteMobilization k pPrev pCurr cCurr piEps
    - recoveryBonus k pCurr cPrev cCurr ≤ lMax
  omega

/-- Forme dépliée exacte de `veilleRecoveryStep`. -/
private theorem veilleRecoveryStep_eq (k : AllostaticKineticsParams) (load : Nat) :
    veilleRecoveryStep k load = (k.lambdaL * load) / (2 * k.halfScale) - k.etaRec := by
  unfold veilleRecoveryStep nextAllostaticLoad cappedAcuteMobilization acuteMobilization
    transitionVelocity normalizedHorizontalStep effectiveCrownRadius
    pointL1Dist verticalJump chargeCount recoveryBonus isVeillePoint
  simp

/-- [7/11] Décroissance stricte de la charge cumulée `L_t` lors de chaque pas de récupération à `Veille`. -/
theorem veille_recovery_strictly_decreases
    (k : AllostaticKineticsParams) (load : Nat) (h_pos : load > 0) :
    veilleRecoveryStep k load < load := by
  rw [veilleRecoveryStep_eq]
  have h_mul_lt : k.lambdaL * load < 2 * k.halfScale * load :=
    Nat.mul_lt_mul_of_pos_right k.h_lambda_lt h_pos
  have h_div_lt : (k.lambdaL * load) / (2 * k.halfScale) < load :=
    Nat.div_lt_of_lt_mul h_mul_lt
  omega

/-- [8/11] Unicité du point fixe basal `L = 0` pour la récupération tonique à `Veille`. -/
theorem veille_recovery_fixed_iff (k : AllostaticKineticsParams) (load : Nat) :
    veilleRecoveryStep k load = load ↔ load = 0 := by
  constructor
  · intro h
    cases load with
    | zero => rfl
    | succ n =>
      have hlt := veille_recovery_strictly_decreases k (n + 1) (Nat.zero_lt_succ n)
      omega
  · intro h
    subst h
    rw [veilleRecoveryStep_eq]
    simp

private theorem repeat_succ_apply {α : Type} (f : α → α) (n : Nat) (a : α) :
    Nat.repeat f (n + 1) a = Nat.repeat f n (f a) := by
  induction n with
  | zero => rfl
  | succ n ih => exact congrArg f ih

/-- [9/11] Convergence en temps fini vers `L = 0` à `Veille` (inertie bornée par `L_0` pas). -/
theorem veille_recovery_reaches_zero (k : AllostaticKineticsParams) :
    ∀ (n load : Nat), load ≤ n → Nat.repeat (veilleRecoveryStep k) n load = 0 := by
  intro n
  induction n with
  | zero =>
    intro load hle
    have : load = 0 := by omega
    subst this; rfl
  | succ n ih =>
    intro load hle
    rw [repeat_succ_apply]
    cases load with
    | zero =>
      have h0 : veilleRecoveryStep k 0 = 0 := (veille_recovery_fixed_iff k 0).mpr rfl
      rw [h0]
      exact ih 0 (Nat.zero_le n)
    | succ m =>
      have hlt := veille_recovery_strictly_decreases k (m + 1) (Nat.zero_lt_succ m)
      exact ih (veilleRecoveryStep k (m + 1)) (by omega)

/-- [10/11] Monotonie de la récupération tonique à `Veille` (un terrain plus chargé garde une charge ≥). -/
theorem veille_recovery_monotone
    (k : AllostaticKineticsParams) {load1 load2 : Nat} (hle : load1 ≤ load2) :
    veilleRecoveryStep k load1 ≤ veilleRecoveryStep k load2 := by
  rw [veilleRecoveryStep_eq, veilleRecoveryStep_eq]
  exact Nat.sub_le_sub_right (Nat.div_le_div_right (Nat.mul_le_mul_left k.lambdaL hle)) k.etaRec

/-- Avantage strict de la résolution active (`Charge → Décharge`) sur l'extinction passive
    (`Charge → Neutre` hors `Veille`) pour réduire la charge allostatique cumulée `L_{t+1}`,
    évalué sur **deux extrémités distinctes et géométriquement cohérentes `pAct` et `pPass`**
    respectant `isValidVerticalStep2a` et `isCouplingPointCoherent`. -/
theorem active_resolution_beats_passive_on_load
    (k : AllostaticKineticsParams) (load : Nat)
    (pPrev pAct pPass : CoreAffectPoint) (cPrev cAct cPass : EngineCoupling) (piEps : Nat)
    (_h_coh_prev : isCouplingPointCoherent cPrev pPrev)
    (_h_coh_act  : isCouplingPointCoherent cAct pAct)
    (_h_coh_pass : isCouplingPointCoherent cPass pPass)
    (_h_2a_act   : isValidVerticalStep2a pPrev.z pAct.z)
    (_h_2a_pass  : isValidVerticalStep2a pPrev.z pPass.z)
    (h_act_not_veille  : isVeillePoint pAct = false)
    (h_pass_not_veille : isVeillePoint pPass = false)
    (h_act  : activeResolutionCount cPrev cAct > 0)
    (h_pass : activeResolutionCount cPrev cPass = 0)
    (h_cap_le :
      cappedAcuteMobilization k pPrev pAct cAct piEps ≤
      cappedAcuteMobilization k pPrev pPass cPass piEps)
    (h_pos  : (k.lambdaL * load) / (2 * k.halfScale)
              + cappedAcuteMobilization k pPrev pAct cAct piEps > 0) :
    nextAllostaticLoad k load pPrev pAct cPrev cAct piEps <
    nextAllostaticLoad k load pPrev pPass cPrev cPass piEps := by
  have h_bon_act : recoveryBonus k pAct cPrev cAct = k.etaRec := by
    unfold recoveryBonus
    rw [h_act_not_veille]
    simp [h_act]
  have h_bon_pass : recoveryBonus k pPass cPrev cPass = 0 := by
    unfold recoveryBonus
    rw [h_pass_not_veille]
    simp [h_pass]
  have h_eta := k.h_eta_pos
  unfold nextAllostaticLoad
  rw [h_bon_act, h_bon_pass, Nat.sub_zero]
  omega

/-- Témoin canonique fermé d'`active_resolution_beats_passive_on_load` (Arbitrage 2A & Option 2a) :
    depuis `Colère (-1, 1, 2)` (`cPrev = (-, +)`), la résolution active vers `Désir (1, 1, 2)` (`(+, +)`)
    réduit strictement davantage la charge cumulée que l'extinction passive vers `Joie (0, 2, 2)` (`(0, +)`),
    les deux cibles étant à même distance `d₁ = 2`, même `ΔZ = 0`, et géométriquement cohérentes. -/
theorem active_resolution_beats_passive_canonical_witness :
    let k : AllostaticKineticsParams := default
    let pPrev : CoreAffectPoint := ⟨-1, 1, 2⟩
    let pAct  : CoreAffectPoint := ⟨1, 1, 2⟩
    let pPass : CoreAffectPoint := ⟨0, 2, 2⟩
    let cPrev : EngineCoupling  := ⟨.neg, .pos⟩
    let cAct  : EngineCoupling  := ⟨.pos, .pos⟩
    let cPass : EngineCoupling  := ⟨.zero, .pos⟩
    isCouplingPointCoherent cPrev pPrev ∧
    isCouplingPointCoherent cAct pAct ∧
    isCouplingPointCoherent cPass pPass ∧
    isValidVerticalStep2a pPrev.z pAct.z ∧
    isValidVerticalStep2a pPrev.z pPass.z ∧
    pointL1Dist pPrev pAct = pointL1Dist pPrev pPass ∧
    nextAllostaticLoad k 1000 pPrev pAct cPrev cAct 2 <
      nextAllostaticLoad k 1000 pPrev pPass cPrev cPass 2 ∧
    nextAllostaticLoad k 1000 pPrev pPass cPrev cPass 2 -
      nextAllostaticLoad k 1000 pPrev pAct cPrev cAct 2 = k.etaRec := by
  refine ⟨?_, ?_, ?_, Or.inl rfl, Or.inl rfl, by decide, by decide, by decide⟩
  · exact ⟨Or.inr ⟨by decide, by decide⟩, Or.inr ⟨rfl, rfl⟩⟩
  · exact ⟨Or.inr ⟨by decide, by decide⟩, Or.inr ⟨rfl, rfl⟩⟩
  · exact ⟨Or.inr ⟨by decide, by decide⟩, Or.inr ⟨rfl, rfl⟩⟩

/-- Invariance exacte par homothétie entre strates (Arbitrage 2A) :
    un quart de couronne sur `Z = 2` (`d₁ = 2, R = 2`) et le quart homothétique sur `Z = 5` (`d₁ = 8, R = 8`)
    produisent rigoureusement la même vitesse horizontale normalisée (`24`) et la même mobilisation aiguë. -/
theorem acuteMobilization_homothety_invariant (k : AllostaticKineticsParams)
    (c : EngineCoupling) (piEps : Nat) :
    normalizedHorizontalStep ⟨-2, 0, 2⟩ ⟨-1, 1, 2⟩ = 24 ∧
    normalizedHorizontalStep ⟨-8, 0, 5⟩ ⟨-4, 4, 5⟩ = 24 ∧
    acuteMobilization k ⟨-2, 0, 2⟩ ⟨-1, 1, 2⟩ c piEps =
      acuteMobilization k ⟨-8, 0, 5⟩ ⟨-4, 4, 5⟩ c piEps := by
  have h1 : normalizedHorizontalStep ⟨-2, 0, 2⟩ ⟨-1, 1, 2⟩ = 24 := by decide
  have h2 : normalizedHorizontalStep ⟨-8, 0, 5⟩ ⟨-4, 4, 5⟩ = 24 := by decide
  have hv1 : verticalJump ⟨-2, 0, 2⟩ ⟨-1, 1, 2⟩ = 0 := by decide
  have hv2 : verticalJump ⟨-8, 0, 5⟩ ⟨-4, 4, 5⟩ = 0 := by decide
  refine ⟨h1, h2, ?_⟩
  unfold acuteMobilization transitionVelocity
  rw [h1, h2, hv1, hv2]

/-- Découplage formel entre l'engagement attentionnel radial `r₁ = (|X| + |Y|) / R(Z)` (surface pleine)
    et la mobilisation allostatique transversale `(M_t, L_t)` (Arbitrage 2A) :
    (a) un même point intérieur `(-1, -1, 3)` (`r₁ = 1/2`) admet des `(M_t, L_t)` strictement distincts ;
    (b) `Calme (+1, -1, 2)` au périmètre (`r₁ = 1`) maintenu stationnaire a `M = 240` (seule la charge
        pragmatique résiduelle `-Y` contribue), strictement inférieur au point intérieur en transition
        `(-1, -1, 2) → (-1, -1, 3)` (`r₁ = 1/2`, `M = 480`). -/
theorem radial_engagement_decoupled_from_mobilization :
    let k : AllostaticKineticsParams := default
    let pInt   : CoreAffectPoint := ⟨-1, -1, 3⟩
    let pCalme : CoreAffectPoint := ⟨1, -1, 2⟩
    isValidFilledCoreAffect pInt ∧
    radialEngagementNum pInt = 2 ∧ radialEngagementDen pInt = 4 ∧
    acuteMobilization k ⟨-1, -1, 2⟩ pInt ⟨.neg, .neg⟩ 5 >
      acuteMobilization k pInt pInt ⟨.neg, .neg⟩ 1 ∧
    nextAllostaticLoad k 0 ⟨-1, -1, 2⟩ pInt ⟨.neg, .neg⟩ ⟨.neg, .neg⟩ 5 <
      nextAllostaticLoad k 2000 pInt pInt ⟨.neg, .neg⟩ ⟨.neg, .neg⟩ 1 ∧
    isValidCoreAffect pCalme ∧
    radialEngagementNum pCalme = 2 ∧ radialEngagementDen pCalme = 2 ∧
    acuteMobilization k pCalme pCalme ⟨.pos, .neg⟩ 10 = 240 ∧
    acuteMobilization k ⟨-1, -1, 2⟩ pInt ⟨.neg, .neg⟩ 5 >
      acuteMobilization k pCalme pCalme ⟨.pos, .neg⟩ 10 := by
  refine ⟨Or.inr ⟨by decide, by decide⟩, by decide, by decide, by decide, by decide,
    Or.inr ⟨by decide, by decide⟩, by decide, by decide, by decide, by decide⟩

/-- Conformité verticale stricte Option 2a de `stepKinetics` lorsque l'état courant est synchronisé
    avec `projectToCoreAffect sCurr`. -/
theorem stepKinetics_obeys_vertical_step_2a
    (k : AllostaticKineticsParams) (st : AllostaticKineticState)
    (sCurr : PredictiveEngineState) (piEps : Nat)
    (h_sync : st.point = projectToCoreAffect sCurr) :
    isValidVerticalStep2a st.point.z (stepKinetics k st (engineStep sCurr) piEps).point.z := by
  rw [h_sync]
  exact engineStep_obeys_vertical_step_2a sCurr

end AllostaticKinetics

end Cartograffect
