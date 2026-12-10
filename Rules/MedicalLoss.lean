import Std

namespace Rules.MedicalLoss

/-- One reporting entity's approved Medicaid contract, one reporting year and state.
Gross incurred claims include the applicable nonduplicated §438.8(e)(2) items,
apart from the deductions and fraud recovery credit explicitly supplied here. -/
structure Accounts where
  grossIncurredClaims : Nat
  providerRecoveries : Nat
  drugRebates : Nat
  fraudRecoveries : Nat
  fraudReductionExpense : Nat
  qualityActivities : Nat
  premiumRevenue : Nat
  eligibleTaxesFees : Nat
  classified : Option Bool
  deriving DecidableEq, Repr

inductive Plan where | standard | ltssOnly | unknown deriving Repr, DecidableEq
inductive Credibility where
  | noncredible | partlyCredible (adjustmentTenthsOfPoint : Nat) | full
  deriving Repr, DecidableEq

/-- Annual member months and percentage-point adjustments in tenths, from the
July 2017 CMCS bulletin, Table 1. Both end knots are partially credible. -/
private def table (p : Plan) : List (Nat × Nat) :=
  match p with
  | .standard => [(5400,84),(12000,57),(24000,40),(48000,29),(96000,20),(192000,15),(380000,10)]
  | .ltssOnly => [(630,84),(1000,67),(2000,47),(4000,34),(8000,24),(16000,17),(32000,12),(45000,10)]
  | .unknown => []

private def interpolate (months : Nat) : List (Nat × Nat) → Option Nat
  | a :: b :: rest =>
    if a.1 ≤ months && months ≤ b.1 then
      let width := b.1 - a.1
      let weighted := a.2 * (b.1 - months) + b.2 * (months - a.1)
      some ((2 * weighted + width) / (2 * width))
    else interpolate months (b :: rest)
  | _ => none

def credibility (p : Plan) (months : Nat) : Option Credibility := do
  let knots := table p
  let minimum ← knots.head?
  let maximum ← knots.getLast?
  if months < minimum.1 then return .noncredible
  if months > maximum.1 then return .full
  return .partlyCredible (← interpolate months knots)

inductive Minimum where | unknown | noHigherStandard | basisPoints (value : Nat)
  deriving DecidableEq, Repr
inductive Terms where | unknown | absent | required | documentedShortfall
  deriving DecidableEq, Repr
inductive Comparison where | presumedMet | atOrAbove | below | needsStateMinimum
  deriving DecidableEq, Repr
inductive Remittance where
  | noShortfall | noStateRequirement | needsContract | requiredAmountUnderContract
  | contractShortfall (centsNumerator denominator : Nat)
  deriving DecidableEq, Repr

structure Report where
  incurredClaimsCents : Nat
  numeratorCents : Nat
  adjustedPremiumCents : Nat
  credibilityClass : Credibility
  appliedAdjustmentTenthsOfPoint : Nat
  /-- Divide by adjustedPremiumCents for the exact adjusted MLR in basis points. -/
  adjustedBasisPointNumerator : Nat
  federal85Comparison : Comparison
  stateComparison : Comparison
  remittance : Remittance
  deriving DecidableEq, Repr

private def compareTarget (c : Credibility) (basisPointNumerator premium target : Nat) : Comparison :=
  if c == .noncredible then .presumedMet
  else if basisPointNumerator ≥ premium * target then .atOrAbove else .below

private def remit (c : Comparison) (terms : Terms) (gap : Nat) : Remittance :=
  match c, terms with
  | .presumedMet, _ | .atOrAbove, _ => .noShortfall
  | _, .absent => .noStateRequirement
  | .below, .required => .requiredAmountUnderContract
  | .below, .documentedShortfall => .contractShortfall gap 10000
  | _, _ => .needsContract

/-- A state minimum applies only under supplied state terms. The full-dollar
shortfall formula also requires an expressly supplied contractual formula. -/
def report (startDay endDay : Nat) (a : Accounts) (p : Plan) (months : Option Nat)
    (applyAdjustment : Option Bool) (minimum : Minimum) (terms : Terms) : Except String Report := do
  if startDay != 20221001 || endDay != 20230930 then throw "Outside the reviewed reporting year"
  if a.classified != some true then throw "Verify complete classified amounts, allocation and reporting population"
  if a.eligibleTaxesFees ≥ a.premiumRevenue then throw "Adjusted premium revenue must be positive"
  let gross := a.grossIncurredClaims + min a.fraudRecoveries a.fraudReductionExpense
  let deductions := a.providerRecoveries + a.drugRebates
  if gross < deductions then throw "Review claims recoveries and rebates against incurred claims"
  let some mm := months | throw "Member months not established"
  let some cred := credibility p mm | throw "Review plan type and credibility"
  let adjustment ← match cred, applyAdjustment with
    | .partlyCredible _, none => throw "Partial credibility: confirm use of the permitted adjustment"
    | .partlyCredible factor, some true => pure factor
    | _, _ => pure 0
  let target ← match minimum with
    | .unknown => pure none
    | .noHigherStandard => pure (some 8500)
    | .basisPoints b =>
      if b < 8500 then throw "A mandated state minimum must be at least 85 percent"
      pure (some b)
  let incurred := gross - deductions
  let numerator := incurred + a.qualityActivities
  let premium := a.premiumRevenue - a.eligibleTaxesFees
  let weighted := numerator * 10000 + premium * adjustment * 10
  let federal := compareTarget cred weighted premium 8500
  let state := match target with
    | some b => compareTarget cred weighted premium b
    | none => if cred == .noncredible then .presumedMet else .needsStateMinimum
  let gap := target.getD 0 * premium - weighted
  return ⟨incurred, numerator, premium, cred, adjustment, weighted, federal, state, remit state terms gap⟩

def illustration : Accounts := ⟨81100, 0, 0, 0, 0, 0, 100000, 0, some true⟩

/-- CMS CIB Example 1: 81.1% plus 5.8 percentage points for an LTSS-only plan. -/
theorem cms_ltss_example :
    (report 20221001 20230930 illustration .ltssOnly (some 1475) (some true) (.basisPoints 8500) .unknown).toOption =
    some ⟨81100, 81100, 100000, .partlyCredible 58, 58, 869000000, .atOrAbove, .atOrAbove, .noShortfall⟩ := by decide +kernel

theorem noncredible_presumption :
    (report 20221001 20230930 illustration .standard (some 400) none (.basisPoints 8500) .required).toOption =
    some ⟨81100, 81100, 100000, .noncredible, 0, 811000000, .presumedMet, .presumedMet, .noShortfall⟩ := by decide +kernel

theorem no_automatic_remittance :
    (report 20221001 20230930 illustration .standard (some 400000) none (.basisPoints 8500) .absent).toOption =
    some ⟨81100, 81100, 100000, .full, 0, 811000000, .below, .below, .noStateRequirement⟩ := by decide +kernel

example : credibility .standard 5400 = some (.partlyCredible 84) ∧ credibility .standard 5399 = some .noncredible ∧
    credibility .standard 380000 = some (.partlyCredible 10) ∧ credibility .standard 380001 = some .full ∧
    credibility .ltssOnly 629 = some .noncredible ∧ credibility .ltssOnly 45000 = some (.partlyCredible 10) ∧
    credibility .standard 100000 = some (.partlyCredible 20) := by decide
example : (report 20221001 20230930 illustration .standard (some 400000) none .noHigherStandard .documentedShortfall).toOption =
    some ⟨81100, 81100, 100000, .full, 0, 811000000, .below, .below, .contractShortfall 39000000 10000⟩ := by decide +kernel

/-- Gross $900, network recoveries $50, rebates $50 and an $8 fraud
recovery credit capped at $5. Eligible quality expenditures add $45.
Premiums of $1,010 less $10 in eligible fees produce exactly 85%. -/
example : (report 20221001 20230930
    ⟨90000, 5000, 5000, 800, 500, 4500, 101000, 1000, some true⟩
    .standard (some 400000) none .noHigherStandard .required).toOption =
    some ⟨80500, 85000, 100000, .full, 0, 850000000, .atOrAbove, .atOrAbove, .noShortfall⟩ := by decide +kernel

end Rules.MedicalLoss
