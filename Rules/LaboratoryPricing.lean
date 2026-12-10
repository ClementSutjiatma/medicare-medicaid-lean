import Rules.Enrollment
namespace Rules.LaboratoryPricing

structure Allowed where
  allowedCents : Nat
  beneficiaryCents : Nat
  grossMedicareCents : Nat
  deriving Repr, DecidableEq

/-- One otherwise covered, assigned, separately payable national CLFS test.
The independent lab's deductible and coinsurance are waived for the covered line.
Price is the positive applicable rate, supplied from the quarterly source row. -/
def price (rate charge : Nat) (standard : Option Bool) : Option Allowed :=
  if standard != some true || rate = 0 then none
  else some ⟨min charge rate, 0, min charge rate⟩

theorem lab_payment_capped_by_charge (rate charge : Nat) (facts : Option Bool) (p : Allowed)
    (h : price rate charge facts = some p) : p.grossMedicareCents ≤ charge ∧ p.beneficiaryCents = 0 := by
  unfold price at h
  split at h
  · contradiction
  · injection h with eq
    subst p
    exact ⟨Nat.min_le_left _ _, rfl⟩

/-- Codes named in both CMS annual CLFS instructions CR 13467 and CR 13889. -/
def papMinimumCodes : List String :=
  ["88142", "88143", "88147", "88148", "88150", "88152", "88153", "88164", "88165",
   "88166", "88167", "88174", "88175", "G0123", "G0143", "G0144", "G0145", "G0147",
   "G0148", "Q0111", "Q0115", "P3000"]

def papFloor (year month day : Nat) : Option Nat :=
  if !Rules.Enrollment.validDate year month day then none
  else match year with
    | 2024 => some 1776
    | 2025 => some 1819
    | _ => none

/-- Under SSA §1833(h)(7) and the annual instructions, the local fee and national
    limitation are distinct verified inputs. The annual minimum protects the fee
    schedule amount. The actual charge caps the final allowance, including when
    that charge lies below the minimum. -/
def papPrice (year month day : Nat) (code : String) (localFee nationalLimit charge : Option Nat)
    (standard : Option Bool) : Option Allowed :=
  match papFloor year month day, localFee, nationalLimit, charge with
  | some floor, some fee, some limit, some billed =>
    if standard == some true && papMinimumCodes.contains code && fee > 0 && limit > 0 then
      let gross := min billed (max floor (min fee limit))
      some ⟨gross, 0, gross⟩
    else none
  | _, _, _, _ => none

theorem pap_payment_capped_by_charge (y m d : Nat) (code : String) (fee limit : Option Nat)
    (billed : Nat) (standard : Option Bool) (p : Allowed)
    (h : papPrice y m d code fee limit (some billed) standard = some p) :
    p.grossMedicareCents ≤ billed ∧ p.allowedCents = p.grossMedicareCents ∧ p.beneficiaryCents = 0 := by
  cases hf : papFloor y m d <;> cases fee <;> cases limit <;> simp [papPrice, hf] at h
  rw [← h.2]
  exact ⟨Nat.min_le_left _ _, rfl, rfl⟩

theorem pap_year_boundary :
    papPrice 2024 12 31 "G0123" (some 1500) (some 2000) (some 4000) (some true) =
      some ⟨1776, 0, 1776⟩ ∧
    papPrice 2025 1 1 "G0123" (some 1500) (some 2000) (some 4000) (some true) =
      some ⟨1819, 0, 1819⟩ ∧
    papPrice 2025 1 1 "G0123" (some 1500) (some 2000) (some 500) (some true) =
      some ⟨500, 0, 500⟩ := by decide

theorem pap_missing_prices (y m d : Nat) (code : String) (n : Option Nat) (facts : Option Bool) :
    papPrice y m d code none n n facts = none ∧
    papPrice y m d code n none n facts = none ∧
    papPrice y m d code n n none facts = none := by
  cases h : papFloor y m d <;> cases n <;> simp [papPrice, h]

example : papPrice 2025 7 1 "P3000" (some 3000) (some 2200) (some 4000) (some true) =
    some ⟨2200, 0, 2200⟩ := by decide
example : papPrice 2025 7 1 "G0471" (some 1500) (some 2000) (some 4000) (some true) = none ∧
    papPrice 2025 2 29 "G0123" (some 1500) (some 2000) (some 4000) (some true) = none ∧
    papPrice 2026 1 1 "G0123" (some 1500) (some 2000) (some 4000) (some true) = none ∧
    papPrice 2025 1 1 "G0123" (some 0) (some 2000) (some 4000) (some true) = none ∧
    papPrice 2025 1 1 "G0123" (some 1500) (some 2000) (some 4000) none = none := by decide

end Rules.LaboratoryPricing

private def labAmount (raw : String) : IO Nat :=
  match raw.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative whole number."

private def optionalLabAmount (raw : String) : IO (Option Nat) := do
  if raw == "unknown" then return none
  return some (← labAmount raw)

private def labLineFacts : String → IO (Option Bool)
  | "yes" => pure (some true)
  | "other" => pure (some false)
  | "unknown" => pure none
  | _ => throw <| IO.userError "Use yes, other or unknown."

def runLaboratoryPricing (args : List String) : IO Unit := do
  match args with
  | ["medicare-national-clfs", fee, billed, route] =>
    let result := Rules.LaboratoryPricing.price (← labAmount fee) (← labAmount billed) (← labLineFacts route)
    IO.println s!"Conditional assigned lab allowance before payment adjustments: {repr result}"
  | ["medicare-clfs-pap-minimum", y, m, d, code, fee, limit, billed, route] =>
    let result := Rules.LaboratoryPricing.papPrice (← labAmount y) (← labAmount m) (← labAmount d)
      code (← optionalLabAmount fee) (← optionalLabAmount limit) (← optionalLabAmount billed)
      (← labLineFacts route)
    match result with
    | some payment => IO.println s!"Assigned Pap payment in cents before remittance adjustments = {repr payment}"
    | none => IO.println "Unresolved Pap payment. Check service date, code, covered line, local fee, national limitation and charge."
  | _ => throw <| IO.userError "Invalid CLFS pricing inputs."
