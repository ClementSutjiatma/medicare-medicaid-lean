import Rules.Crossover
import Rules.SourceTime

namespace Rules.CrossoverComparisons
open Rules.SourceTime

inductive State where | ks | ms | nh | sc | sc2011 deriving DecidableEq
inductive Class where | office | inpatient | snf | hospice | homeHealth | homeHealthExhausted | medicareOnly | partBFacility deriving DecidableEq

structure Facts where
  programVerified : Bool
  verified : Bool
  start : EventDay
  finish : EventDay
  membership : AccessDay
  remittance : AccessDay
  basis : AccessDay
  kind : Class
  approved : Nat
  primary : Nat
  ded : Nat
  coins : Nat
  fee : Option Nat
  observed : Option Nat

structure Result where
  amount : Option Nat
  first : Option Nat
  second : Option Nat
  detail : String

def reconciled (a b : Nat) (label : String) : Result :=
  ⟨if a == b then some a else none, some a, some b, label⟩

def southCarolinaBase (medicareRate : Nat) : Option Nat :=
  if medicareRate % 4 == 0 then some (3 * (medicareRate / 4)) else none

def calculate (st : State) (service processed : EventDay) (asOf : AccessDay) (f : Facts) : Except String Result := do
  let serviceStart := if st == .sc2011 then 20110801 else 20261201
  let processStart := if st == .sc2011 then 20110809 else 20261201
  let finish := if st == .sc2011 then 20110901 else 20261210
  if !(serviceStart ≤ service.value && processStart ≤ processed.value && service.value ≤ processed.value && processed.value < finish &&
       processed.value ≤ asOf.value) then throw "Service, processing or cutoff outside reviewed dates."
  if !f.programVerified || !f.verified || !(f.start.value ≤ service.value && service.value ≤ f.finish.value) then
    throw "Require service-date QMB membership, adjudicated assigned Original Medicare and verified claim classification."
  if [f.membership.value,f.remittance.value,f.basis.value].any (· > asOf.value) || f.remittance.value < service.value then
    throw "Required case records are unavailable at the cutoff or have an impossible remittance date."
  let share := f.ded + f.coins
  if f.approved != f.primary + share then throw "Primary EOMB amounts do not reconcile."
  let fee : Except String Nat := f.fee.elim (.error "Require the documented comparable state payment for this unit.") .ok
  let fixed := fun (n : Nat) (label : String) => Result.mk (some n) none none label
  let limit := fun basis => Rules.Crossover.statePayment share basis f.primary
  match st,f.kind with
  | .ks,.office | .ks,.inpatient => return fixed (limit (← fee)) "SP comparable state allowance"
  | .ks,.medicareOnly =>
    if f.fee.isSome then throw "Confirm Medicare-only classification; a supplied state rate conflicts."
    return fixed share "approved Medicare-only rate fallback"
  | .ms,.office | .ms,.inpatient => return fixed share "full Medicare sharing for Part B or inpatient hospital Part A"
  | .ms,.homeHealthExhausted => return fixed 0 "documented service limit exhausted in this state fiscal year"
  | .ms,.snf | .ms,.hospice | .ms,.homeHealth =>
    return fixed (limit (← fee)) "Part A facility allowance and verified remaining service limits"
  | .nh,.inpatient => return fixed share "inpatient hospital Part A, no applicable state coinsurance"
  | .nh,.snf =>
    return reconciled share ((← fee) - f.primary) "May 2023 Part A notice versus General Billing Manual nursing-facility per diem"
  | .nh,.office | .nh,.partBFacility =>
    let stateFee ← fee
    let general := if f.primary ≥ stateFee then 0 else limit f.approved
    let notice := if f.kind == .partBFacility then share else limit stateFee
    return reconciled notice general "May 2023 form-specific notice versus General Billing Manual Part B text"
  | .sc,.office | .sc,.inpatient | .sc,.partBFacility | .sc2011,.office | .sc2011,.inpatient | .sc2011,.partBFacility =>
    return fixed (limit (← fee)) "processed-claim comparison under SC 11-012"
  | .sc,.medicareOnly | .sc2011,.medicareOnly =>
    if f.fee.isSome then throw "Confirmed Medicare-only base cannot also carry a comparable state allowance."
    let some base := southCarolinaBase f.approved | throw "Exact 75 percent produces a fractional cent; no rounding convention verified."
    return fixed (limit base) "75 percent of Medicare rate as the comparison base before crediting Medicare"
  | _,_ => throw "Unreviewed provider, program or payment class."

theorem south_carolina_three_quarters_before_credit :
    southCarolinaBase 10000 = some 7500 ∧ Rules.Crossover.statePayment 4000 7500 6000 = 1500 := by decide

theorem south_carolina_no_fractional_rounding : southCarolinaBase 10001 = none := by decide

theorem source_disagreement_withholds_unified_amount :
    (reconciled 2000 500 "NH").amount = none ∧ (reconciled 500 500 "NH").amount = some 500 := by decide
end Rules.CrossoverComparisons
