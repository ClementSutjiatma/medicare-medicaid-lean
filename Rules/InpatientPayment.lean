import Std

namespace Rules.InpatientPayment

/-- Corrected FY 2025 Table 5, final weight with the 10% cap applied,
in ten-thousandths. The caller supplies the grouped discharge. -/
def pneumoniaWeight : Nat → Option Nat
  | 193 => some 13177
  | 194 => some 8200
  | 195 => some 6227
  | _ => none

structure OperatingShares where
  laborCents : Nat
  nonlaborCents : Nat
  deriving Repr, DecidableEq

/-- FY 2025 IFC Tables 1A and 1B, submitted quality data and meaningful
EHR user. Wage index 1.0000 belongs in Table 1B. -/
def fullUpdateShares (wageIndex10000 : Nat) : OperatingShares :=
  if wageIndex10000 > 10000 then ⟨447809, 214630⟩ else ⟨410712, 251727⟩

/-- Exact DRG-adjusted national operating base component in 10^-8 US cent.
The time gate selects the FY 2025 v42.0 discharge window. Caller has already
resolved ordinary full-discharge status and the final hospital wage index,
with national full-update rates and no nonlabor cost-of-living adjustment.
All provider add-ons, offsets and disbursement rounding are outside this step. -/
def fy2025Base (msDrg wageIndex10000 : Nat) : Option Nat := do
  let weight ← pneumoniaWeight msDrg
  if wageIndex10000 = 0 then none
  else
    let shares := fullUpdateShares wageIndex10000
    let areaRate := shares.laborCents * wageIndex10000 + shares.nonlaborCents * 10000
    return areaRate * weight

/-- At a wage index of one, the national amount is exactly $6,624.39 for
every selected weight, before add-ons and rounding. -/
theorem unit_wage_restores_standard_amount (drg weight : Nat)
    (h : pneumoniaWeight drg = some weight) :
    fy2025Base drg 10000 = some (662439 * 10000 * weight) := by
  simp [fy2025Base, h, fullUpdateShares]

theorem pneumonia_without_cc_case :
    fy2025Base 195 10000 = some 41250076530000 := by decide

theorem wage_threshold_control :
    fy2025Base 195 9999 = some 41247519026376 ∧
    fy2025Base 195 10001 = some 41252865036643 := by decide

theorem severity_control :
    fy2025Base 193 10000 = some 87289587030000 ∧
    fy2025Base 194 10000 = some 54319998000000 := by decide

example : fy2025Base 999 10000 = none ∧ fy2025Base 195 0 = none := by decide

end Rules.InpatientPayment
