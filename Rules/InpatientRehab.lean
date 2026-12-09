import Std.Time

namespace Rules.InpatientRehab

inductive Disposition where
  | home | transfer | expired
  deriving Repr, DecidableEq

inductive Interruption where
  | none
  | sameFacility (left returned : Int)
  | separateOrUnknown
  deriving Repr, DecidableEq

/-- Calendar-day numbers. The departure day is the first of the three calendar days.
    The admission/return and final discharge represent a single completed ordinary claim. -/
def lengthOfStay (admitted discharged : Int) (gap : Interruption) : Except String Nat := do
  if discharged < admitted then throw "Discharge precedes admission."
  let away ← match gap with
    | .none => pure 0
    | .sameFacility left returned => do
      if left < admitted || returned < left || discharged < returned then
        throw "The recorded interruption falls outside the stay."
      if returned - left > 2 then throw "Return is outside the interrupted-stay window. Review separate admissions."
      pure (returned - left)
    | .separateOrUnknown => throw "Separate admissions or an unverified interruption require episode review."
  return max 1 (discharged - admitted - away).toNat

structure Cmg where
  code : String
  weight10000 : Nat
  averageDays : Nat
  deriving Repr, DecidableEq

def shortTransfer (d : Disposition) (days average : Nat) : Bool :=
  d == .transfer && days < average

theorem transfer_at_average_is_full (average : Nat) : shortTransfer .transfer average average = false := by
  simp [shortTransfer]

private def orthopedic (code : String) : Bool :=
  match code.toList with
  | '0' :: group :: _ => ['7', '8', '9'].contains group
  | _ => false

def pricedCmg (d : Disposition) (days : Nat) (c : Cmg) : Cmg :=
  if shortTransfer d days c.averageDays then c
  else if days ≤ 3 then ⟨"5001", 1710, 2⟩
  else if d != .expired then c
  else if orthopedic c.code then
    if days < 14 then ⟨"5101", 7522, 8⟩ else ⟨"5102", 17926, 16⟩
  else if days < 16 then ⟨"5103", 9195, 9⟩ else ⟨"5104", 23834, 23⟩

theorem short_transfer_retains_submitted (c : Cmg) (days : Nat) (h : days < c.averageDays) :
    pricedCmg .transfer days c = c := by simp [pricedCmg, shortTransfer, h]

structure Facility where
  fullQuality : Bool
  wage10000 : Nat
  rural10000 : Nat
  lowIncome10000 : Nat
  teaching10000 : Nat
  deriving Repr, DecidableEq

structure Amount where
  cmg : Cmg
  transfer : Bool
  standardCents : Nat
  federalCents : Nat
  lowIncomeCents : Nat
  teachingCents : Nat
  deriving Repr, DecidableEq

def Amount.totalCents (a : Amount) := a.federalCents + a.lowIncomeCents + a.teachingCents

private def nearest (n denominator : Nat) := (n + denominator / 2) / denominator

/-- IRF Pricer's positive-dollar truncations and independent cent rounding. Direct callers
    attest to one ordinary covered, full federal claim and the external table/PSF inputs. -/
def calculate (days : Nat) (disposition : Disposition) (submitted : Cmg) (f : Facility) :
    Except String Amount := do
  if days == 0 || submitted.weight10000 == 0 || submitted.averageDays == 0 || f.wage10000 == 0 ||
      ![10000, 10993, 11490].contains f.rural10000 then
    throw "A covered stay and eligible CMG and facility factors are required."
  let c := pricedCmg disposition days submitted
  let transfer := shortTransfer disposition days submitted.averageDays
  let dollars := if f.fullQuality then 18907 else 18539
  let standard := if transfer then
      (dollars * 10000 / c.averageDays) * (2 * days + 1) * c.weight10000 / 2000000
    else dollars * c.weight10000 / 100
  let laborMicros := standard * 744 * f.wage10000 / 1000
  let nonLaborMicros := standard * 2560
  let federal := nearest ((laborMicros + nonLaborMicros) * f.rural10000) 100000000
  return ⟨c, transfer, standard, federal, nearest (federal * f.lowIncome10000) 10000,
    nearest (federal * f.teaching10000) 10000⟩

/-- The Pricer keeps the adjusted fixed loss in millionths of a dollar until after
    it compares facility costs with the complete threshold. Its displayed threshold
    truncates to cents. Early cent rounding can change the result. -/
def outlierThresholdMicros (a : Amount) (f : Facility) : Nat :=
  let labor := nearest (12043 * 744 * f.wage10000) 10
  let nonLabor := 12043 * 256000
  let fixedLoss := nearest ((labor + nonLabor) * f.rural10000 *
    (10000 + f.lowIncome10000 + f.teaching10000)) 100000000
  a.totalCents * 10000 + fixedLoss

structure Outlier where
  estimatedCostCents : Nat
  thresholdMicros : Nat
  outlierCents : Nat
  prospectiveCents : Nat
  deriving Repr, DecidableEq

/-- Marginal payment at 80 percent of positive excess cost; Pricer indicator 1
    suppresses this add-on. Indicator 0 pays the ordinary calculated amount. -/
def outlierPayment (a : Amount) (f : Facility) (chargesCents ccr1000 : Nat)
    (suppressed : Bool) : Except String Outlier := do
  if ccr1000 == 0 || ccr1000 > 9999 || chargesCents > 999999999 then
    throw "Covered charges and the effective IRF cost-to-charge ratio must fit the CMS claim fields."
  let estimated := nearest (chargesCents * ccr1000) 1000
  let threshold := outlierThresholdMicros a f
  let extra := if suppressed then 0 else nearest (4 * (estimated * 10000 - threshold)) 50000
  return ⟨estimated, threshold, extra, a.totalCents + extra⟩

/-- A single or verified day-weighted historical CCR is compared with the
    actual period CCR. The $500,000 test is strict and the 10-point test inclusive. -/
def routineReconciliation (weightedPrior actual periodPaymentsCents : Nat) : Bool :=
  decide (50000000 < periodPaymentsCents ∧
    (weightedPrior + 100 ≤ actual ∨ actual + 100 ≤ weightedPrior))

theorem reconciliation_threshold_boundaries :
    routineReconciliation 400 500 50000000 = false ∧
    routineReconciliation 400 500 50000001 = true ∧
    routineReconciliation 400 301 50000001 = false ∧
    routineReconciliation 400 300 50000001 = true := by decide +kernel

/-- Amount credited to (positive) or debited from (negative) the provider before
    the cost-report-wide time-value adjustment. The old value is from the paid claim. -/
def reconciliationPrincipal (observed revised : Nat) : Int :=
  (revised : Int) - (observed : Int)

theorem unchanged_outlier_principal (paid : Nat) : reconciliationPrincipal paid paid = 0 := by
  simp [reconciliationPrincipal]

theorem near_threshold_cent_witness :
    let a : Amount := ⟨⟨"0101", 7394, 8⟩, false, 1397983, 1192563, 76801, 0⟩
    let f : Facility := ⟨true, 8025, 10000, 644, 0⟩
    (outlierPayment a f 3991326 592 false).toOption.map Outlier.outlierCents = some 0 ∧
    (outlierPayment a f 3991327 592 false).toOption.map Outlier.outlierCents = some 1 := by
  decide +kernel

example : (lengthOfStay 0 10 (.sameFacility 4 6)).toOption = some 8 := by decide +kernel
example : (pricedCmg .expired 13 ⟨"0801", 18000, 12⟩).code = "5101" := by decide +kernel
example : (pricedCmg .expired 16 ⟨"0101", 7394, 8⟩).code = "5104" := by decide +kernel
/-- Same synthetic no-tier stay and real historical provider factors (26T025).
    Only the Missouri area index changes between the two agency tables. -/
theorem rural_missouri_correction_witness :
    let component := fun (w : Nat) =>
      ((calculate 10 .home ⟨"0101", 7394, 8⟩ ⟨true, w, 11490, 176, 0⟩).toOption.map Amount.totalCents)
    component 7887 = some 1377589 ∧ component 7941 = some 1384157 := by decide +kernel

end Rules.InpatientRehab
