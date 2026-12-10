import Std

namespace Rules.PhysicianFee

/-- One professional 99213, no modifier, participating physician in Iowa locality
00, January 2025 release. The office and hospital outpatient professional rates
use different PE RVUs. Work and PE and malpractice RVUs are in hundredths,
GPCIs in thousandths, and the conversion factor in ten-thousandths of a dollar.
The two exact products fall strictly on either side of their respective nearest
cents. Only the sum times the conversion factor is rounded. -/
def iowa99213Schedule (placeOfService : Nat) : Option Nat := do
  let practiceExpenseRvu ←
    match placeOfService with
    | 11 => some 135
    | 22 => some 57
    | _ => none
  let adjusted := 130 * 1000 + practiceExpenseRvu * 913 + 10 * 457
  return (adjusted * 323465 + 5000000) / 10000000

structure PhysicianAmounts where
  feeScheduleCents : Nat
  allowedCents : Nat
  baseMedicareFifthsOfCent : Nat
  standardCoinsuranceFifthsOfCent : Nat
  deriving DecidableEq, Repr

/-- Covered assigned professional service after the Part B deductible is met.
Lesser-of-actual-charge rule followed by the standard unrounded 80/20 shares.
The coinsurance is the standard cost-sharing amount before other coverage or
billing protections. No sequestration, further payment adjustments or hospital
facility charge are included. -/
def iowa99213 (placeOfService actualChargeCents : Nat) : Option PhysicianAmounts := do
  let fee ← iowa99213Schedule placeOfService
  let allowed := min fee actualChargeCents
  return ⟨fee, allowed, 4 * allowed, allowed⟩

/-- Matches both columns in PFREV25A, PFALL25.txt, 05102/00/99213/blank. -/
theorem published_iowa_99213_rates :
    iowa99213Schedule 11 = some 8340 ∧ iowa99213Schedule 22 = some 6036 := by decide

theorem iowa_office_witness :
    iowa99213 11 10000 = some ⟨8340, 8340, 33360, 8340⟩ ∧
    iowa99213 11 7501 = some ⟨8340, 7501, 30004, 7501⟩ ∧
    iowa99213 99 10000 = none := by decide

/-- Each computed allowance is bounded by both its inputs and the shares sum
to that allowance exactly, even when the unrounded shares have fractional cents. -/
theorem iowa_payment_bounds (pos charge : Nat) (result : PhysicianAmounts)
    (h : iowa99213 pos charge = some result) :
    result.allowedCents ≤ charge ∧ result.allowedCents ≤ result.feeScheduleCents ∧
    result.baseMedicareFifthsOfCent + result.standardCoinsuranceFifthsOfCent =
      5 * result.allowedCents := by
  cases hfee : iowa99213Schedule pos with
  | none => simp [iowa99213, hfee] at h
  | some fee =>
    simp [iowa99213, hfee] at h
    subst result
    exact ⟨Nat.min_le_right _ _, Nat.min_le_left _ _, by simp only; omega⟩

end Rules.PhysicianFee
