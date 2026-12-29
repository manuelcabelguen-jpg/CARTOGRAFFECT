#!/usr/bin/env node
/*
 * Copyright (c) 2026 Manuel Cabelguen.
 * SPDX-License-Identifier: AGPL-3.0-or-later
 *
 * Deterministic Lean 4 generator for the Voie B (246 states) taxonomy lattice
 * aligned with arbitration S4-b2 (11 ⊂ 86 ⊂ 246; Voie A 198 deprecated).
 *
 * Source of truth: extensions/tableau1b/tableau1b_data.js (synced from
 * 01_SITE_WEB/js/tableau1b_data.js, zero third-party corpora, zero NC clause).
 *
 * Outputs ONLY: Cartograffect/TaxonomyVoieB246.lean (UTF-8, LF).
 * Does NOT generate exports/tableau1b_v3_198_246.json (anti-duplication).
 *
 * Usage:
 *   node scripts/export_taxonomy_voie_b_246.js          # write Lean module
 *   node scripts/export_taxonomy_voie_b_246.js --check  # verify byte-exact parity
 */
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(ROOT, 'extensions', 'tableau1b', 'tableau1b_data.js');
const OUT_LEAN = path.join(ROOT, 'Cartograffect', 'TaxonomyVoieB246.lean');

require(SRC);
const TB = globalThis.CartograffectTableau1b;
if (!TB) throw new Error('CartograffectTableau1b not found in ' + SRC);

const srcBytes = fs.readFileSync(SRC);
const srcSha256 = crypto.createHash('sha256').update(srcBytes).digest('hex');

const leanStr = (s) => '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"';
const leanInt = (n) => (n < 0 ? `(${n})` : `${n}`);
const kindCtor = { CANON86: '.canon86', DYAD_R: '.dyadR', DYAD_T: '.dyadT' };

function leanPair(p) {
    const [z, xn, xd, yn, yd, left, right, kind, family, frac] = p;
    if (!kindCtor[kind]) throw new Error('Unknown kind: ' + kind);
    return `  ⟨${z}, ⟨${leanInt(xn)}, ${xd}⟩, ⟨${leanInt(yn)}, ${yd}⟩, ${leanStr(left)}, ${leanStr(right)}, ${kindCtor[kind]}, ${leanStr(family)}, ${leanStr(frac)}⟩`;
}

function generateLean() {
    const centres = TB.CENTRES;
    const centresZ012 = centres.filter((c) => c.z <= 2);
    const allPairs = [...TB.RAW_PAIRS, ...TB.RAW_PAIRS_B_EXTRA];
    const pairsCanon86 = TB.RAW_PAIRS.filter((p) => p[7] === 'CANON86');
    const pairsZ2 = pairsCanon86.filter((p) => p[0] === 2);

    const dsB = TB.buildDataset('B');
    if (centres.length !== 6) throw new Error(`Expected 6 centres, got ${centres.length}`);
    if (centresZ012.length !== 3) throw new Error(`Expected 3 centres Z<=2, got ${centresZ012.length}`);
    if (pairsZ2.length !== 4) throw new Error(`Expected 4 Z=2 pairs, got ${pairsZ2.length}`);
    if (pairsCanon86.length !== 40) throw new Error(`Expected 40 CANON86 pairs, got ${pairsCanon86.length}`);
    if (allPairs.length !== 120) throw new Error(`Expected 120 Voie B pairs, got ${allPairs.length}`);
    if (dsB.nodes.length !== 246) throw new Error(`Expected 246 Voie B nodes, got ${dsB.nodes.length}`);

    // Build canonical label order matching Lean `labelsVoieB`
    const labelsVoieB = [
        ...centres.map((c) => c.label),
        ...allPairs.flatMap((p) => [p[5], p[6]])
    ];
    // Sort strictly by UTF-16/Unicode codepoint order to match Lean's `String.lt`
    const indexedLabels = labelsVoieB.map((label, idx) => ({ label, idx }));
    indexedLabels.sort((a, b) => (a.label < b.label ? -1 : a.label > b.label ? 1 : 0));
    for (let i = 0; i + 1 < indexedLabels.length; i++) {
        if (indexedLabels[i].label === indexedLabels[i + 1].label) {
            throw new Error(`Duplicate label in Voie B: ${indexedLabels[i].label}`);
        }
    }

    const sortedPairsLean = [];
    for (let i = 0; i < indexedLabels.length; i += 4) {
        const chunk = indexedLabels
            .slice(i, i + 4)
            .map((e) => `(${leanStr(e.label)}, ${e.idx})`)
            .join(', ');
        sortedPairsLean.push('  ' + chunk);
    }

    // Exact JS mirror of Lean `antagonist` and `scale8` for coords8 Nodup witnesses
    function antagJS(xn, xd, yn, yd) {
        const isZeroX = xn === 0;
        const isZeroY = yn === 0;
        const absEq = Math.abs(xn) * yd === Math.abs(yn) * xd;
        if (isZeroX || isZeroY || absEq) {
            return [[-xn, xd], [-yn, yd]];
        }
        const sx = xn > 0 ? 1 : -1;
        const sy = yn > 0 ? 1 : -1;
        return [[-sx * Math.abs(yn), yd], [-sy * Math.abs(xn), xd]];
    }
    const scale8JS = (n, d) => n * (8 / d);
    const coords8WitnessLean = {};
    for (const z of [2, 3, 4, 5]) {
        const list = [];
        for (const p of allPairs) {
            if (p[0] !== z) continue;
            const [z_, xn, xd, yn, yd] = p;
            list.push([scale8JS(xn, xd), scale8JS(yn, yd)]);
            const [[axn, axd], [ayn, ayd]] = antagJS(xn, xd, yn, yd);
            list.push([scale8JS(axn, axd), scale8JS(ayn, ayd)]);
        }
        const indexed = list.map((pt, idx) => ({ x: pt[0], y: pt[1], idx }));
        indexed.sort((a, b) => (a.x !== b.x ? a.x - b.x : a.y - b.y));
        for (let i = 0; i + 1 < indexed.length; i++) {
            if (indexed[i].x === indexed[i + 1].x && indexed[i].y === indexed[i + 1].y) {
                throw new Error(`Duplicate coords8 at Z=${z}: (${indexed[i].x}, ${indexed[i].y})`);
            }
        }
        const chunks = [];
        for (let i = 0; i < indexed.length; i += 4) {
            chunks.push(
                '  ' +
                    indexed
                        .slice(i, i + 4)
                        .map((e) => `((${leanInt(e.x)}, ${leanInt(e.y)}), ${e.idx})`)
                        .join(', ')
            );
        }
        coords8WitnessLean[z] = { count: list.length, body: chunks.join(',\n') };
    }

    const lines = `/-
Copyright (c) 2026 Manuel Cabelguen. All rights reserved.
SPDX-License-Identifier: AGPL-3.0-or-later
Author: Manuel Cabelguen

AUTO-GENERATED by scripts/export_taxonomy_voie_b_246.js — do not edit by hand.
Source: extensions/tableau1b/tableau1b_data.js (sha256 ${srcSha256}).

Taxonomie étendue Voie B (arbitrage S4-b2, Z = 0..5, hors 8 modules normatifs cœur) :
* Chaîne contractuelle active : 11 ⊂ 86 ⊂ 246
  - Fondation canonique formelle (Z ∈ {0, 1, 2}) : 11 états = 3 centres + 2 × 4 paires Z = 2
  - Taxonomie canonique entière (CANON86, Z = 0..5) : 86 états = 6 centres + 2 × 40 paires entières
  - Taxonomie étendue Voie B (Z = 0..5) : 246 états = 6 centres + 2 × 120 paires antagonistes
* Note S4-b2 : l'ancienne projection Voie A (198 états) est dépréciée au profit de la Voie B (246).
* Zéro corpus tiers (0 DIMA, 0 NRC-VAD, 0 FANCat), zéro clause NC, Init seul, 0 sorry, 0 native_decide.
-/

import Cartograffect.CoreAffect
import Cartograffect.AffectiveMatrix
import Cartograffect.AffectiveTaxonomy
import Cartograffect.OperantFactorization

namespace Cartograffect.TaxonomyVoieB246

/-- Exact dyadic coordinate \`num / den\` (den > 0). -/
structure Frac where
  num : Int
  den : Nat
  deriving Repr, DecidableEq

namespace Frac
/-- Cross-multiplied equality of absolute values: |a| = |b|. -/
def absEq (a b : Frac) : Bool :=
  a.num.natAbs * b.den == b.num.natAbs * a.den
def neg (a : Frac) : Frac := ⟨-a.num, a.den⟩
def isZero (a : Frac) : Bool := a.num == 0
/-- Exact rational equality. -/
def eqv (a b : Frac) : Bool := a.num * b.den == b.num * a.den
/-- Exact integer scaling by 8 for dyadic fractions with denominator dividing 8. -/
def scale8 (a : Frac) : Int := a.num * ((8 / a.den : Nat) : Int)
end Frac

inductive Kind where
  | canon86 | dyadR | dyadT
  deriving Repr, DecidableEq

/-- One antagonist pair: the left pole with exact dyadic coordinates and the right pole label. -/
structure Pair where
  z : Nat
  x : Frac
  y : Frac
  left : String
  right : String
  kind : Kind
  family : String
  frac : String
  deriving Repr, DecidableEq

/-- Piecewise involutive antagonist A(x, y):
    - axial / diagonal: point reflection (-x, -y)
    - lateral: signed swap (-sgn(x)|y|, -sgn(y)|x|)
    Mirrors \`computeAntagonistFrac\` in \`extensions/tableau1b/tableau1b_data.js\`. -/
def antagonist (x y : Frac) : Frac × Frac :=
  if x.isZero || y.isZero || Frac.absEq x y then (x.neg, y.neg)
  else
    let sx : Int := if x.num > 0 then 1 else -1
    let sy : Int := if y.num > 0 then 1 else -1
    (⟨-sx * (y.num.natAbs : Int), y.den⟩, ⟨-sy * (x.num.natAbs : Int), x.den⟩)

/-- The six central operators (Z = 0..5). -/
def centres : List (Nat × String) :=
  [${centres.map((c) => `(${c.z}, ${leanStr(c.label)})`).join(', ')}]

/-- The three canonical foundation centres (Z ∈ {0, 1, 2}). -/
def centresZ012 : List (Nat × String) :=
  [${centresZ012.map((c) => `(${c.z}, ${leanStr(c.label)})`).join(', ')}]

/-- The four canonical primary crown pairs (Z = 2). -/
def pairsZ2 : List Pair := [
${pairsZ2.map(leanPair).join(',\n')}
]

/-- The forty canonical integer pairs (CANON86, Z = 2..5). -/
def pairsCanon86 : List Pair := [
${pairsCanon86.map(leanPair).join(',\n')}
]

/-- All 120 antagonist pairs of the active Voie B lattice (Z = 2..5). -/
def pairsVoieB : List Pair := [
${allPairs.map(leanPair).join(',\n')}
]

/-- Number of states: centres + both poles of every pair. -/
def stateCount (cs : List (Nat × String)) (ps : List Pair) : Nat :=
  cs.length + 2 * ps.length

/-- All 246 state labels of Voie B in canonical order. -/
def labelsVoieB : List String :=
  centres.map Prod.snd ++ pairsVoieB.flatMap (fun p => [p.left, p.right])

/-- Array view for O(1) witness verification of label uniqueness. -/
private def labelsVoieBArr : Array String := labelsVoieB.toArray

/-- Sorted witness table \`(label, index in labelsVoieB)\` proving pairwise distinctness. -/
private def sortedLabelWitness : List (String × Nat) := [
${sortedPairsLean.join(',\n')}
]

private def isStrictlySortedStrings : List String → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => decide (a < b) && isStrictlySortedStrings (b :: rest)

private theorem lt_trans_str {a b c : String} (h1 : a < b) (h2 : b < c) : a < c :=
  String.lt_trans h1 h2

private theorem strictlySorted_not_mem_head :
    ∀ (a : String) (xs : List String),
      (∀ b ∈ xs, a < b) → a ∉ xs := by
  intro a xs hlt hmem
  have := hlt a hmem
  exact String.lt_irrefl a this

private theorem strictlySorted_head_lt_all :
    ∀ (a : String) (xs : List String),
      isStrictlySortedStrings (a :: xs) = true → ∀ b ∈ xs, a < b := by
  intro a xs
  induction xs generalizing a with
  | nil => intro _ b hb; cases hb
  | cons c rest ih =>
    intro hs b hb
    simp only [isStrictlySortedStrings, Bool.and_eq_true, decide_eq_true_eq] at hs
    rcases List.mem_cons.mp hb with rfl | hb'
    · exact hs.1
    · exact lt_trans_str hs.1 (ih c hs.2 b hb')

private theorem strictlySorted_nodup :
    ∀ (xs : List String), isStrictlySortedStrings xs = true → xs.Nodup := by
  intro xs
  induction xs with
  | nil => intro _; exact List.nodup_nil
  | cons a rest ih =>
    intro hs
    have h_all : ∀ b ∈ rest, a < b := strictlySorted_head_lt_all a rest hs
    have h_rest : isStrictlySortedStrings rest = true := by
      cases rest with
      | nil => rfl
      | cons c r' =>
        simp only [isStrictlySortedStrings, Bool.and_eq_true] at hs
        exact hs.2
    exact List.nodup_cons.mpr ⟨strictlySorted_not_mem_head a rest h_all, ih h_rest⟩

private theorem nodup_length_le_of_subset {α : Type} [DecidableEq α] :
    ∀ (xs ys : List α), xs.Nodup → (∀ a ∈ xs, a ∈ ys) → xs.length ≤ ys.length := by
  intro xs
  induction xs with
  | nil => intro ys _ _; exact Nat.zero_le _
  | cons a t ih =>
    intro ys hnd hsub
    rcases List.nodup_cons.mp hnd with ⟨hnotmem, ht_nd⟩
    have ha_in : a ∈ ys := hsub a (List.mem_cons_self)
    have hsub' : ∀ b ∈ t, b ∈ ys.erase a := by
      intro b hb
      have hba : b ≠ a := fun h => hnotmem (h ▸ hb)
      exact List.mem_erase_of_ne hba |>.mpr (hsub b (List.mem_cons_of_mem a hb))
    have hle := ih (ys.erase a) ht_nd hsub'
    have hlen_er : (ys.erase a).length + 1 = ys.length := by
      have h1 := List.length_erase_of_mem ha_in
      have h2 := List.length_pos_of_mem ha_in
      omega
    simp only [List.length_cons]
    omega

private theorem mem_of_arr_getElem? {α : Type} {xs : List α} {i : Nat} {s : α}
    (h : xs.toArray[i]? = some s) : s ∈ xs := by
  cases Nat.lt_or_ge i xs.toArray.size with
  | inr hge =>
    have hnone : xs.toArray[i]? = none := Array.getElem?_eq_none hge
    rw [hnone] at h
    cases h
  | inl hi =>
    have hsome : xs.toArray[i]? = some xs.toArray[i] := Array.getElem?_eq_getElem hi
    rw [hsome] at h
    injection h with heq
    subst heq
    have hi' : i < xs.length := by simpa [List.size_toArray] using hi
    simp

private theorem ne_of_mem_erase_of_nodup {α : Type} [DecidableEq α] {a b : α} :
    ∀ (xs : List α), xs.Nodup → a ∈ xs.erase b → a ≠ b
  | [], _, h => by cases h
  | c :: cs, hnd, h => by
    rcases List.nodup_cons.mp hnd with ⟨hnc, hnd'⟩
    by_cases hcb : c = b
    · subst hcb
      rw [List.erase_cons_head] at h
      exact fun hab => hnc (hab ▸ h)
    · have hne : (c == b) = false := beq_false_of_ne hcb
      rw [List.erase_cons_tail (by simp [hne])] at h
      rcases List.mem_cons.mp h with rfl | h'
      · exact hcb
      · exact ne_of_mem_erase_of_nodup cs hnd' h'

private theorem sorted_witness_valid :
    sortedLabelWitness.length = 246 ∧
    isStrictlySortedStrings (sortedLabelWitness.map Prod.fst) = true ∧
    sortedLabelWitness.all (fun p => labelsVoieBArr[p.2]? == some p.1) = true := by
  set_option maxRecDepth 4096 in decide

private theorem nodup_of_subset_same_len {α : Type} [DecidableEq α] :
    ∀ (ys xs : List α), xs.Nodup → (∀ a ∈ xs, a ∈ ys) → xs.length = ys.length → ys.Nodup := by
  intro ys
  induction ys with
  | nil => intro _ _ _ _; exact List.nodup_nil
  | cons b ys' ih =>
    intro xs hnd hsub hlen
    by_cases hb_in_xs : b ∈ xs
    · have hsub_tail : ∀ a ∈ xs.erase b, a ∈ ys' := by
        intro a ha
        have hab : a ≠ b := ne_of_mem_erase_of_nodup xs hnd ha
        rcases List.mem_cons.mp (hsub a (List.mem_of_mem_erase ha)) with rfl | hmem
        · exact absurd rfl hab
        · exact hmem
      have hlen_er : (xs.erase b).length + 1 = xs.length := by
        have h1 := List.length_erase_of_mem hb_in_xs
        have h2 := List.length_pos_of_mem hb_in_xs
        omega
      by_cases hb_tail : b ∈ ys'
      · have hsub_er2 : ∀ a ∈ xs.erase b, a ∈ ys'.erase b := by
          intro a ha
          have hab : a ≠ b := ne_of_mem_erase_of_nodup xs hnd ha
          exact (List.mem_erase_of_ne hab).mpr (hsub_tail a ha)
        have hle2 := nodup_length_le_of_subset (xs.erase b) (ys'.erase b) (hnd.erase b) hsub_er2
        have hlen_y : (ys'.erase b).length + 1 = ys'.length := by
          have h1 := List.length_erase_of_mem hb_tail
          have h2 := List.length_pos_of_mem hb_tail
          omega
        simp only [List.length_cons] at hlen
        omega
      · have hlen_tail : (xs.erase b).length = ys'.length := by
          simp only [List.length_cons] at hlen
          omega
        exact List.nodup_cons.mpr ⟨hb_tail, ih (xs.erase b) (hnd.erase b) hsub_tail hlen_tail⟩
    · have hsub' : ∀ a ∈ xs, a ∈ ys' := by
        intro a ha
        rcases List.mem_cons.mp (hsub a ha) with rfl | hmem
        · exact absurd ha hb_in_xs
        · exact hmem
      have hle := nodup_length_le_of_subset xs ys' hnd hsub'
      simp only [List.length_cons] at hlen
      omega

/-- Scaled integer coordinates \`(8x, 8y)\` for every pole of stratum \`z\`. -/
def coords8 (z : Nat) : List (Int × Int) :=
  (pairsVoieB.filter (fun p => p.z == z)).flatMap fun p =>
    let a := antagonist p.x p.y
    [(p.x.scale8, p.y.scale8), (a.1.scale8, a.2.scale8)]

/-- Barycentre sums \`(sum 8x, sum 8y)\` on stratum \`z\`. -/
def barycentre8 (z : Nat) : Int × Int :=
  (coords8 z).foldl (fun acc pt => (acc.1 + pt.1, acc.2 + pt.2)) (0, 0)

/-!
## Théorèmes certifiés (\`Init\` pur, \`0 sorry\`, \`0 native_decide\`)
-/

theorem centres_card : centres.length = 6 := by decide
theorem pairsVoieB_card : pairsVoieB.length = 120 := by decide

/-- **Fondation canonique formelle : 11 états (Z ∈ {0, 1, 2}).** -/
theorem canon11_card : stateCount centresZ012 pairsZ2 = 11 := by decide
/-- **Taxonomie canonique entière (CANON86) : 86 états (Z = 0..5).** -/
theorem canon86_card : stateCount centres pairsCanon86 = 86 := by decide
/-- **Taxonomie étendue Voie B : 246 états (Z = 0..5).** -/
theorem voieB_card : stateCount centres pairsVoieB = 246 := by decide

/-- **Chaîne contractuelle d'inclusion S4-b2 : \`11 ⊂ 86 ⊂ 246\`.** -/
theorem inclusion_chain_11_86_246 :
    centresZ012.all (fun c => centres.contains c) = true ∧
    pairsZ2.all (fun p => pairsCanon86.contains p) = true ∧
    pairsCanon86.all (fun p => pairsVoieB.contains p) = true := by
  decide

/-- The piecewise antagonist map is an exact involution on all 120 pairs of Voie B. -/
theorem antagonist_involutive_voieB :
    pairsVoieB.all (fun p =>
      let a := antagonist p.x p.y
      let b := antagonist a.1 a.2
      Frac.eqv b.1 p.x && Frac.eqv b.2 p.y) = true := by
  decide

/-- Every pair lies within its stratum's L1 crown bound \`|x| + |y| ≤ 2Z − 2\`. -/
theorem l1_within_ring_voieB :
    pairsVoieB.all (fun p =>
      p.x.num.natAbs * p.y.den + p.y.num.natAbs * p.x.den
        ≤ (2 * p.z - 2) * p.x.den * p.y.den) = true := by
  decide

/-- Every dyadic denominator in Voie B divides 8 (\`∈ {1, 2, 4, 8}\`), making \`scale8\` exact. -/
theorem all_den_div_8_voieB :
    pairsVoieB.all (fun p =>
      (p.x.den == 1 || p.x.den == 2 || p.x.den == 4 || p.x.den == 8) &&
      (p.y.den == 1 || p.y.den == 2 || p.y.den == 4 || p.y.den == 8)) = true := by
  decide

/-- Exact zero barycentre on every populated stratum \`Z ∈ {2, 3, 4, 5}\`. -/
theorem zero_barycentre_voieB :
    barycentre8 2 = (0, 0) ∧
    barycentre8 3 = (0, 0) ∧
    barycentre8 4 = (0, 0) ∧
    barycentre8 5 = (0, 0) := by
  set_option maxRecDepth 4096 in decide

/-- General algebraic lemma: closure under the two Coxeter generators \`(-x, y)\` and \`(y, x)\`
    implies closure under all 8 symmetries of the dihedral group \`D_4\`. -/
theorem d4_full_group_closed_of_generators
    (P : Int × Int → Prop)
    (h_reflX : ∀ x y, P (x, y) → P (-x, y))
    (h_swap  : ∀ x y, P (x, y) → P (y, x))
    (x y : Int) (h : P (x, y)) :
    P (x, y) ∧ P (-x, y) ∧ P (x, -y) ∧ P (-x, -y) ∧
    P (y, x) ∧ P (-y, x) ∧ P (y, -x) ∧ P (-y, -x) := by
  have h1 := h_reflX x y h
  have h2 := h_swap x y h
  have h3 := h_reflX y x h2
  have h4 := h_swap (-y) x h3
  have h5 := h_reflX x (-y) h4
  have h6 := h_swap (-x) (-y) h5
  have h7 : P (y, -x) := by
    have := h_reflX (-y) (-x) h6
    rwa [Int.neg_neg] at this
  exact ⟨h, h1, h4, h5, h2, h3, h7, h6⟩

/-- Both \`D_4\` generators \`(-x, y)\` and \`(y, x)\` preserve every stratum \`Z ∈ {2, 3, 4, 5}\`. -/
theorem d4_generators_closed_voieB :
    [2, 3, 4, 5].all (fun z =>
      let cs := coords8 z
      cs.all (fun pt =>
        cs.any (fun q => q.1 == -pt.1 && q.2 == pt.2) &&
        cs.any (fun q => q.1 == pt.2 && q.2 == pt.1))) = true := by
  have hz2 : (let cs := coords8 2; cs.all (fun pt => cs.any (fun q => q.1 == -pt.1 && q.2 == pt.2) && cs.any (fun q => q.1 == pt.2 && q.2 == pt.1))) = true := by
    set_option maxRecDepth 4096 in decide
  have hz3 : (let cs := coords8 3; cs.all (fun pt => cs.any (fun q => q.1 == -pt.1 && q.2 == pt.2) && cs.any (fun q => q.1 == pt.2 && q.2 == pt.1))) = true := by
    set_option maxRecDepth 4096 in decide
  have hz4 : (let cs := coords8 4; cs.all (fun pt => cs.any (fun q => q.1 == -pt.1 && q.2 == pt.2) && cs.any (fun q => q.1 == pt.2 && q.2 == pt.1))) = true := by
    set_option maxRecDepth 16384 in decide
  have hz5 : (let cs := coords8 5; cs.all (fun pt => cs.any (fun q => q.1 == -pt.1 && q.2 == pt.2) && cs.any (fun q => q.1 == pt.2 && q.2 == pt.1))) = true := by
    set_option maxRecDepth 32768 in decide
  simp [hz2, hz3, hz4, hz5]

/-- Exact label count for Voie B: 246 entries. -/
theorem labels_voieB_card : labelsVoieB.length = 246 := by
  have hflat : ∀ (ps : List Pair), (ps.flatMap (fun p => [p.left, p.right])).length = 2 * ps.length := by
    intro ps
    induction ps with
    | nil => rfl
    | cons _ t ih => simp only [List.flatMap_cons, List.length_append, List.length_cons, List.length_nil, ih]; omega
  simp only [labelsVoieB, List.length_append, List.length_map, hflat, centres_card, pairsVoieB_card]

/-- Pairwise uniqueness of all 246 labels in Voie B (certified without \`native_decide\`). -/
theorem labels_voieB_unique : labelsVoieB.Nodup := by
  rcases sorted_witness_valid with ⟨hw_len, hw_sorted, hw_all⟩
  have hkeys_nd : (sortedLabelWitness.map Prod.fst).Nodup :=
    strictlySorted_nodup _ hw_sorted
  have hkeys_len : (sortedLabelWitness.map Prod.fst).length = labelsVoieB.length := by
    rw [List.length_map, hw_len, labels_voieB_card]
  have hkeys_sub : ∀ s ∈ sortedLabelWitness.map Prod.fst, s ∈ labelsVoieB := by
    intro s hs
    rcases List.mem_map.mp hs with ⟨p, hp, rfl⟩
    have hok : (labelsVoieBArr[p.2]? == some p.1) = true := (List.all_eq_true.mp hw_all) p hp
    have heq : labelsVoieB.toArray[p.2]? = some p.1 := by
      simpa [labelsVoieBArr] using hok
    exact mem_of_arr_getElem? heq
  exact nodup_of_subset_same_len labelsVoieB
    (sortedLabelWitness.map Prod.fst) hkeys_nd hkeys_sub hkeys_len

/-!
## Zéro collision géométrique (\`(coords8 z).Nodup\`), ponts cœur et équivariance \`D4\` (\`v3.1.0\`)
-/

private def pairLt (a b : Int × Int) : Prop :=
  a.1 < b.1 ∨ (a.1 = b.1 ∧ a.2 < b.2)

private def pairLtB (a b : Int × Int) : Bool :=
  decide (a.1 < b.1) || (a.1 == b.1 && decide (a.2 < b.2))

private theorem pairLtB_iff (a b : Int × Int) : pairLtB a b = true ↔ pairLt a b := by
  simp [pairLtB, pairLt]

private theorem pairLt_irrefl (a : Int × Int) : ¬ pairLt a a := by
  unfold pairLt; omega

private theorem pairLt_trans {a b c : Int × Int} (h1 : pairLt a b) (h2 : pairLt b c) : pairLt a c := by
  unfold pairLt at *; omega

private def isStrictlySortedPairs : List (Int × Int) → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => pairLtB a b && isStrictlySortedPairs (b :: rest)

private theorem strictlySortedPairs_head_lt_all :
    ∀ (a : Int × Int) (xs : List (Int × Int)),
      isStrictlySortedPairs (a :: xs) = true → ∀ b ∈ xs, pairLt a b := by
  intro a xs
  induction xs generalizing a with
  | nil => intro _ b hb; cases hb
  | cons c rest ih =>
    intro hs b hb
    simp only [isStrictlySortedPairs, Bool.and_eq_true, pairLtB_iff] at hs
    rcases List.mem_cons.mp hb with rfl | hb'
    · exact hs.1
    · exact pairLt_trans hs.1 (ih c hs.2 b hb')

private theorem strictlySortedPairs_nodup :
    ∀ (xs : List (Int × Int)), isStrictlySortedPairs xs = true → xs.Nodup := by
  intro xs
  induction xs with
  | nil => intro _; exact List.nodup_nil
  | cons a rest ih =>
    intro hs
    have h_all : ∀ b ∈ rest, pairLt a b := strictlySortedPairs_head_lt_all a rest hs
    have h_not_mem : a ∉ rest := fun hmem => pairLt_irrefl a (h_all a hmem)
    have h_rest : isStrictlySortedPairs rest = true := by
      cases rest with
      | nil => rfl
      | cons c r' =>
        simp only [isStrictlySortedPairs, Bool.and_eq_true] at hs
        exact hs.2
    exact List.nodup_cons.mpr ⟨h_not_mem, ih h_rest⟩

private theorem nodup_of_pair_witness (z : Nat) (witness : List ((Int × Int) × Nat))
    (hlen : witness.length = (coords8 z).length)
    (hsorted : isStrictlySortedPairs (witness.map Prod.fst) = true)
    (hall : witness.all (fun p => (coords8 z).toArray[p.2]? == some p.1) = true) :
    (coords8 z).Nodup := by
  have hkeys_nd : (witness.map Prod.fst).Nodup := strictlySortedPairs_nodup _ hsorted
  have hkeys_len : (witness.map Prod.fst).length = (coords8 z).length := by
    rw [List.length_map, hlen]
  have hkeys_sub : ∀ pt ∈ witness.map Prod.fst, pt ∈ coords8 z := by
    intro pt hpt
    rcases List.mem_map.mp hpt with ⟨p, hp, rfl⟩
    have hok : ((coords8 z).toArray[p.2]? == some p.1) = true := (List.all_eq_true.mp hall) p hp
    exact mem_of_arr_getElem? (beq_iff_eq.mp hok)
  exact nodup_of_subset_same_len (coords8 z) (witness.map Prod.fst) hkeys_nd hkeys_sub hkeys_len

private def sortedCoords8Witness2 : List ((Int × Int) × Nat) := [
${coords8WitnessLean[2].body}
]

private def sortedCoords8Witness3 : List ((Int × Int) × Nat) := [
${coords8WitnessLean[3].body}
]

private def sortedCoords8Witness4 : List ((Int × Int) × Nat) := [
${coords8WitnessLean[4].body}
]

private def sortedCoords8Witness5 : List ((Int × Int) × Nat) := [
${coords8WitnessLean[5].body}
]

private theorem coords8_witness2_valid :
    sortedCoords8Witness2.length = (coords8 2).length ∧
    isStrictlySortedPairs (sortedCoords8Witness2.map Prod.fst) = true ∧
    sortedCoords8Witness2.all (fun p => (coords8 2).toArray[p.2]? == some p.1) = true := by
  set_option maxRecDepth 4096 in decide

private theorem coords8_witness3_valid :
    sortedCoords8Witness3.length = (coords8 3).length ∧
    isStrictlySortedPairs (sortedCoords8Witness3.map Prod.fst) = true ∧
    sortedCoords8Witness3.all (fun p => (coords8 3).toArray[p.2]? == some p.1) = true := by
  set_option maxRecDepth 8192 in decide

private theorem coords8_witness4_valid :
    sortedCoords8Witness4.length = (coords8 4).length ∧
    isStrictlySortedPairs (sortedCoords8Witness4.map Prod.fst) = true ∧
    sortedCoords8Witness4.all (fun p => (coords8 4).toArray[p.2]? == some p.1) = true := by
  set_option maxRecDepth 16384 in decide

private theorem coords8_witness5_valid :
    sortedCoords8Witness5.length = (coords8 5).length ∧
    isStrictlySortedPairs (sortedCoords8Witness5.map Prod.fst) = true ∧
    sortedCoords8Witness5.all (fun p => (coords8 5).toArray[p.2]? == some p.1) = true := by
  set_option maxRecDepth 16384 in decide

/-- Zéro collision géométrique sur \`Z = 2\` (\`8\` coordonnées distinctes). -/
theorem coords8_nodup_z2 : (coords8 2).Nodup :=
  nodup_of_pair_witness 2 sortedCoords8Witness2
    coords8_witness2_valid.1 coords8_witness2_valid.2.1 coords8_witness2_valid.2.2

/-- Zéro collision géométrique sur \`Z = 3\` (\`56\` coordonnées distinctes). -/
theorem coords8_nodup_z3 : (coords8 3).Nodup :=
  nodup_of_pair_witness 3 sortedCoords8Witness3
    coords8_witness3_valid.1 coords8_witness3_valid.2.1 coords8_witness3_valid.2.2

/-- Zéro collision géométrique sur \`Z = 4\` (\`88\` coordonnées distinctes). -/
theorem coords8_nodup_z4 : (coords8 4).Nodup :=
  nodup_of_pair_witness 4 sortedCoords8Witness4
    coords8_witness4_valid.1 coords8_witness4_valid.2.1 coords8_witness4_valid.2.2

/-- Zéro collision géométrique sur \`Z = 5\` (\`88\` coordonnées distinctes). -/
theorem coords8_nodup_z5 : (coords8 5).Nodup :=
  nodup_of_pair_witness 5 sortedCoords8Witness5
    coords8_witness5_valid.1 coords8_witness5_valid.2.1 coords8_witness5_valid.2.2

/-- **Zéro collision géométrique globale sur toute la taxonomie étendue Voie B (\`240\` périphériques).** -/
theorem coords8_nodup_voieB :
    (coords8 2).Nodup ∧ (coords8 3).Nodup ∧ (coords8 4).Nodup ∧ (coords8 5).Nodup :=
  ⟨coords8_nodup_z2, coords8_nodup_z3, coords8_nodup_z4, coords8_nodup_z5⟩

/-- **Pont vers \`CoreAffect.CentralOperator\` :** concordance exacte des 3 centres fondationnels \`Z ∈ {0, 1, 2}\`. -/
theorem centresZ012_bridge_core :
    centresZ012 =
      [(CoreAffect.CentralOperator.pointDeVeille.toPoint.z, "Point de Veille"),
       (CoreAffect.CentralOperator.surprise.toPoint.z, "Surprise"),
       (CoreAffect.CentralOperator.anticipation.toPoint.z, "Anticipation")] := by
  decide

/-- **Pont vers \`AffectiveMatrix.PrimaryCrownPrototype\` et \`OperantFactorization.diagToContingency\` :**
    les \`8\` pôles de \`pairsZ2\` coïncident exactement avec les \`8\` prototypes de la première couronne
    et les \`2\` paires diagonales portent exactement la bijection Rolls \`2 × 2\`. -/
theorem pairsZ2_bridge_prototypes :
    (pairsZ2.flatMap fun p =>
      let a := antagonist p.x p.y
      [CoreAffect.CoreAffectPoint.mk p.x.num p.y.num p.z,
       CoreAffect.CoreAffectPoint.mk a.1.num a.2.num p.z]) =
    [AffectiveMatrix.PrimaryCrownPrototype.courage.toPoint,
     AffectiveMatrix.PrimaryCrownPrototype.peur.toPoint,
     AffectiveMatrix.PrimaryCrownPrototype.joie.toPoint,
     AffectiveMatrix.PrimaryCrownPrototype.tristesse.toPoint,
     AffectiveMatrix.PrimaryCrownPrototype.desir.toPoint,
     AffectiveMatrix.PrimaryCrownPrototype.degout.toPoint,
     AffectiveMatrix.PrimaryCrownPrototype.colere.toPoint,
     AffectiveMatrix.PrimaryCrownPrototype.calme.toPoint] ∧
    OperantFactorization.diagToContingency AffectiveMatrix.PrimaryCrownPrototype.desir.toPoint = some .rewPlus ∧
    OperantFactorization.diagToContingency AffectiveMatrix.PrimaryCrownPrototype.degout.toPoint = some .punPlus ∧
    OperantFactorization.diagToContingency AffectiveMatrix.PrimaryCrownPrototype.colere.toPoint = some .rewMinus ∧
    OperantFactorization.diagToContingency AffectiveMatrix.PrimaryCrownPrototype.calme.toPoint = some .punMinus := by
  decide

private def isValidCoreB (pt : CoreAffect.CoreAffectPoint) : Bool :=
  (pt.x == 0 && pt.y == 0) || (decide (pt.z ≥ 2) && decide (pt.displacementSum = CoreAffect.crownRadius pt.z))

private theorem isValidCoreB_sound (pt : CoreAffect.CoreAffectPoint) (h : isValidCoreB pt = true) :
    CoreAffect.isValidCoreAffect pt := by
  simp only [isValidCoreB, Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at h
  rcases h with ⟨hx, hy⟩ | ⟨hz, hd⟩
  · exact Or.inl ⟨hx, hy⟩
  · exact Or.inr ⟨hz, hd⟩

private theorem pairsCanon86_bridge_bool :
    pairsCanon86.all (fun p =>
      let a := antagonist p.x p.y
      let ptL : CoreAffect.CoreAffectPoint := ⟨p.x.num, p.y.num, p.z⟩
      let ptR : CoreAffect.CoreAffectPoint := ⟨a.1.num, a.2.num, p.z⟩
      p.x.den == 1 && p.y.den == 1 &&
      isValidCoreB ptL && isValidCoreB ptR &&
      ptR == AffectiveMatrix.antagonistPoint ptL) = true := by
  decide

/-- **Pont intégral \`CANON86 ↔ CoreAffect & AffectiveMatrix\` :**
    toutes les \`40\` paires entières de \`pairsCanon86\` ont dénominateur \`1\`, leurs \`80\` pôles
    satisfont \`CoreAffect.isValidCoreAffect\`, et \`TaxonomyVoieB246.antagonist\` coïncide exactement
    avec \`AffectiveMatrix.antagonistPoint\`. -/
theorem pairsCanon86_bridge_core_affect (p : Pair) (hp : p ∈ pairsCanon86) :
    let a := antagonist p.x p.y
    let ptL : CoreAffect.CoreAffectPoint := ⟨p.x.num, p.y.num, p.z⟩
    let ptR : CoreAffect.CoreAffectPoint := ⟨a.1.num, a.2.num, p.z⟩
    p.x.den = 1 ∧ p.y.den = 1 ∧
    CoreAffect.isValidCoreAffect ptL ∧
    CoreAffect.isValidCoreAffect ptR ∧
    ptR = AffectiveMatrix.antagonistPoint ptL := by
  have h := (List.all_eq_true.mp pairsCanon86_bridge_bool) p hp
  simp only [Bool.and_eq_true, beq_iff_eq] at h
  rcases h with ⟨⟨⟨⟨hdx, hdy⟩, hL⟩, hR⟩, hEq⟩
  exact ⟨hdx, hdy, isValidCoreB_sound _ hL, isValidCoreB_sound _ hR, hEq⟩

/-- **Surface pleine Voie B (\`Arbitrage 2A\`) :** à l'échelle entière \`×8\`, les \`120\` paires
    et leurs antagonistes satisfont \`|8x| + |8y| ≤ 8 * R(Z)\`. -/
theorem pairsVoieB_scale8_valid_filled :
    pairsVoieB.all (fun p =>
      let a := antagonist p.x p.y
      p.z ≥ 2 &&
      p.x.scale8.natAbs + p.y.scale8.natAbs ≤ 8 * CoreAffect.crownRadius p.z &&
      a.1.scale8.natAbs + a.2.scale8.natAbs ≤ 8 * CoreAffect.crownRadius p.z) = true := by
  decide

/-- Générateur de Coxeter \`D4\` : réflexion horizontale \`(x, y) ↦ (-x, y)\`. -/
def d4ReflX (pt : Frac × Frac) : Frac × Frac := (pt.1.neg, pt.2)

/-- Générateur de Coxeter \`D4\` : transposition diagonale \`(x, y) ↦ (y, x)\`. -/
def d4Swap (pt : Frac × Frac) : Frac × Frac := (pt.2, pt.1)

/-- Équivariance algébrique exacte de \`antagonist\` sous la réflexion \`(x, y) ↦ (-x, y)\`. -/
theorem antagonist_equivariant_reflX (x y : Frac) :
    antagonist x.neg y = d4ReflX (antagonist x y) := by
  unfold antagonist d4ReflX Frac.neg Frac.isZero Frac.absEq
  have hneg_zero : ((-x.num) == 0) = (x.num == 0) := by
    by_cases hx : x.num = 0
    · simp [hx]
    · have hne : -x.num ≠ 0 := by omega
      simp [beq_false_of_ne hx, beq_false_of_ne hne]
  have hneg_abs : (-x.num).natAbs = x.num.natAbs := Int.natAbs_neg x.num
  simp only [hneg_zero, hneg_abs]
  split
  · simp [Int.neg_neg]
  · by_cases hx_pos : x.num > 0
    · have hnx : ¬ (-x.num > 0) := by omega
      simp only [hx_pos, hnx, ↓reduceIte]
      ext <;> simp [Int.neg_mul]
    · have hnx : -x.num > 0 := by
        have hnot : ¬(x.num = 0) := by
          intro hx
          rename_i hcond
          apply hcond
          simp [hx]
        omega
      simp only [hx_pos, hnx, ↓reduceIte]
      ext <;> simp [Int.neg_mul]

/-- Équivariance algébrique exacte de \`antagonist\` sous la transposition \`(x, y) ↦ (y, x)\`. -/
theorem antagonist_equivariant_swap (x y : Frac) :
    antagonist y x = d4Swap (antagonist x y) := by
  unfold antagonist d4Swap Frac.neg Frac.isZero Frac.absEq
  have h_or : (y.num == 0 || x.num == 0 || y.num.natAbs * x.den == x.num.natAbs * y.den) =
              (x.num == 0 || y.num == 0 || x.num.natAbs * y.den == y.num.natAbs * x.den) := by
    rw [Bool.or_comm (y.num == 0) (x.num == 0)]
    by_cases heq : x.num.natAbs * y.den = y.num.natAbs * x.den
    · simp [heq]
    · have heq' : y.num.natAbs * x.den ≠ x.num.natAbs * y.den := fun h => heq h.symm
      simp [beq_false_of_ne heq, beq_false_of_ne heq']
  rw [h_or]
  split <;> rfl

/-- **Équivariance \`D4\` globale de \`antagonist\`** (commutation avec les deux générateurs de Coxeter,
    en contraste explicite avec la brisure de symétrie dynamique P2 Option 3b). -/
theorem d4_equivariance_antagonist (x y : Frac) :
    antagonist x.neg y = d4ReflX (antagonist x y) ∧
    antagonist y x = d4Swap (antagonist x y) :=
  ⟨antagonist_equivariant_reflX x y, antagonist_equivariant_swap x y⟩

end Cartograffect.TaxonomyVoieB246
`;
    return lines;
}

const leanContent = generateLean();

if (process.argv.includes('--check')) {
    if (!fs.existsSync(OUT_LEAN)) {
        console.error('MISSING:', path.relative(ROOT, OUT_LEAN));
        process.exit(1);
    }
    const existing = fs.readFileSync(OUT_LEAN, 'utf8');
    if (existing !== leanContent) {
        console.error('DESYNC:', path.relative(ROOT, OUT_LEAN), 'differs from generator output.');
        process.exit(1);
    }
    console.log(`TAXONOMY VOIE B 246 CHECK OK : sha256=${srcSha256.slice(0, 16)}... (11 ⊂ 86 ⊂ 246)`);
    process.exit(0);
}

fs.mkdirSync(path.dirname(OUT_LEAN), { recursive: true });
fs.writeFileSync(OUT_LEAN, leanContent, 'utf8');
console.log(`WROTE ${path.relative(ROOT, OUT_LEAN)} (sha256=${srcSha256.slice(0, 16)}..., 11 ⊂ 86 ⊂ 246, 0 JSON duplicated)`);
