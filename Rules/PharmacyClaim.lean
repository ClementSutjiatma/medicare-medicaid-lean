import Std

namespace Rules.PharmacyClaim

/-- Amounts per whole dispensing unit in 1/1000000 USD. Absent requires an affirmative check. -/
inductive Price where
  | known (amount : Nat) | absent | nonbinding | unknown
  deriving Repr, DecidableEq

inductive NADAC where
  | published (unitPrice : Nat) | verifiedMissing | unresolved | otherRow
  deriving Repr, DecidableEq

inductive SubmittedCharge where
  | amount (cents : Nat) | blank | unknown
  deriving Repr, DecidableEq

inductive Pharmacy where
  | ordinaryRetail | otherPayer | otherRoute | unknown
  deriving Repr, DecidableEq

inductive Tier where
  | priorYearAttested (netClaims : Nat) | confirmedLow | assignedStandard | unknown
  deriving Repr, DecidableEq

def feeCents : Tier → Option Nat
  | .priorYearAttested count => some (if count < 90000 then 1320 else 1005)
  | .confirmedLow => some 1320
  | .assignedStandard => some 1005
  | .unknown => none

structure Paid where
  acquisitionUnit : Nat
  selectedUnit : Nat
  ingredient : Nat
  professionalFeeCents : Nat
  ingredientPlusFee : Nat
  allowed : Nat
  /-- Exact whole-cent amount, when the lesser-of calculation has one. -/
  exactAllowedCents : Option Nat
  deriving Repr, DecidableEq

inductive Decision where
  | priced (amounts : Paid)
  | outsideDate | reviewPayer | otherPharmacyRoute | reviewPharmacy
  | invalidQuantity | missingUsualCharge | reviewUsualCharge | reviewGrossDue | reviewTier
  | reviewNadac | differentNadacRoute | needWholesaleCost | reviewFul | reviewMaic
  | reviewZeroIngredient
  deriving Repr, DecidableEq

/-- A zero ingredient basis needs review for the applicable fee rule. Keep internal
precision until the final comparison. The USD-cent submissions become 1/1000000 USD. -/
def calculate (acquisition selected quantity fee usual gross : Nat) : Paid :=
  let ingredient := selected * quantity
  let formula := ingredient + fee * 10000
  let allowed := min formula (min (usual * 10000) (gross * 10000))
  ⟨acquisition, selected, ingredient, fee, formula, allowed,
    if allowed % 10000 = 0 then some (allowed / 10000) else none⟩

private def cap (candidate : Nat) : Price → Option Nat
  | .known limit => some (min candidate limit)
  | .absent | .nonbinding => some candidate
  | .unknown => none

/-- California single-ingredient, whole-EA, non-340B retail claim with Medi-Cal
primary. The NADAC input carries the disposition of the authenticated weekly lookup. -/
def retail (year month day quantity : Nat) (pharmacy : Pharmacy) (tier : Tier)
    (nadac : NADAC) (wac ful maic : Price) (usual : SubmittedCharge) (gross : Option Nat) : Decision := Id.run do
  unless (year, month, day) = (2025, 7, 23) do return .outsideDate
  match pharmacy with
  | .otherPayer => return .reviewPayer
  | .otherRoute => return .otherPharmacyRoute
  | .unknown => return .reviewPharmacy
  | .ordinaryRetail => pure ()
  if quantity = 0 then return .invalidQuantity
  let u ← match usual with
    | .amount n => pure n
    | .blank => return .missingUsualCharge
    | .unknown => return .reviewUsualCharge
  if u = 0 then return .missingUsualCharge
  let some g := gross | return .reviewGrossDue
  if g = 0 then return .reviewGrossDue
  let some fee := feeCents tier | return .reviewTier
  let acquisition ← match nadac with
    | .published n => pure n
    | .verifiedMissing =>
      match wac with
      | .known n => pure n
      | _ => return .needWholesaleCost
    | .unresolved => return .reviewNadac
    | .otherRow => return .differentNadacRoute
  let some afterFul := cap acquisition ful | return .reviewFul
  let some selected := cap afterFul maic | return .reviewMaic
  if selected = 0 then return .reviewZeroIngredient
  return .priced (calculate acquisition selected quantity fee u g)

theorem allowed_le_formula (a s q f u g : Nat) :
    (calculate a s q f u g).allowed ≤ (calculate a s q f u g).ingredientPlusFee :=
  Nat.min_le_left _ _

theorem allowed_le_usual (a s q f u g : Nat) : (calculate a s q f u g).allowed ≤ u * 10000 :=
  Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_left _ _)

theorem allowed_le_gross (a s q f u g : Nat) : (calculate a s q f u g).allowed ≤ g * 10000 :=
  Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_right _ _)

theorem fee_boundary : feeCents (.priorYearAttested 89999) = some 1320 ∧
    feeCents (.priorYearAttested 90000) = some 1005 := by decide

example : retail 2025 7 23 60 .ordinaryRetail .confirmedLow (.published 9691290)
    (.known 1) .absent .absent (.amount 55000) (some 60000) =
    .priced ⟨9691290, 9691290, 581477400, 1320, 594677400, 550000000, some 55000⟩ := by decide
example : retail 2025 7 23 2 .ordinaryRetail .assignedStandard (.published 5)
    .unknown (.known 4) (.known 3) (.amount 5000) (some 5000) =
    .priced (calculate 5 3 2 1005 5000 5000) := by decide
example : retail 2025 7 23 1 .ordinaryRetail .assignedStandard .verifiedMissing
    (.known 200000) .absent .absent (.amount 5000) (some 5000) =
    .priced (calculate 200000 200000 1 1005 5000 5000) := by decide
example : retail 2025 7 23 1 .ordinaryRetail .assignedStandard .unresolved
    (.known 200000) .absent .absent (.amount 5000) (some 5000) = .reviewNadac := by decide
example : retail 2025 7 23 1 .otherPayer .confirmedLow (.published 9691290)
    .unknown .absent .absent (.amount 5000) (some 5000) = .reviewPayer := by decide
example : retail 2025 7 23 1 .ordinaryRetail .confirmedLow (.published 9691290)
    .unknown .unknown .absent (.amount 5000) (some 5000) = .reviewFul := by decide

end Rules.PharmacyClaim
