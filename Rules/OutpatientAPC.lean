import Std

namespace Rules.OutpatientAPC

inductive LineStatus where
  | separatelyPaid | multipleProcedure | visit | comprehensive | packaged | conditional | other
  deriving Repr, DecidableEq

structure Amounts where
  gross : Nat
  beneficiary : Nat
  medicare : Nat
  deriving Repr, DecidableEq

/-- Amounts are all in 1/250000 of one cent. The national rate is in cents and
the CMS wage index in ten-thousandths. Includes the national minimum copayment
with the CY 2025 per-procedure Part A inpatient-deductible cap. -/
def standardAmounts (nationalCents wage10000 : Nat) : Amounts :=
  let fifth := nationalCents * (3 * wage10000 + 20000)
  let gross := fifth * 5
  let beneficiary := min fifth (167600 * 250000)
  ⟨gross, beneficiary, gross - beneficiary⟩

/-- Single otherwise covered on-campus national-rate outpatient hospital line.
T is eligible only as a documented undiscounted primary procedure on this claim. -/
def calculate (status : LineStatus) (nationalCents wage : Nat) (minimum standard : Bool) :
    Except String Amounts := do
  match status with
  | .packaged => throw "packaged; examine the associated claim payment"
  | .comprehensive => throw "comprehensive APC; complete encounter grouping required"
  | .conditional => throw "conditional packaging or composite APC; complete claim edits required"
  | .other => throw "separate schedule or unsupported status"
  | .separatelyPaid | .multipleProcedure | .visit =>
    if !minimum || !standard || nationalCents == 0 || wage == 0 then
      throw "ordinary minimum copay, covered claim context, national rate and hospital index required"
    return standardAmounts nationalCents wage

theorem covered_shares_sum (rate wage : Nat) :
    (standardAmounts rate wage).beneficiary + (standardAmounts rate wage).medicare =
      (standardAmounts rate wage).gross := by
  simp only [standardAmounts]
  omega

theorem capped_copayment (rate wage : Nat) :
    (standardAmounts rate wage).beneficiary ≤ 167600 * 250000 := Nat.min_le_right _ _

theorem hospital_010011_example :
    calculate .separatelyPaid 54830 8376 true true =
      .ok ⟨12371841200, 2474368240, 9897472960⟩ := rfl

theorem packaged_redirects (rate wage : Nat) :
    (calculate .packaged rate wage true true).toOption = none := rfl

end Rules.OutpatientAPC
