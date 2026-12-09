namespace Rules.HospiceCaps

/-- Exact rational amounts. The denominator is positive for values constructed here. -/
structure Fraction where
  num : Nat
  den : Nat
  deriving Repr, DecidableEq

def Fraction.nearest (f : Fraction) : Nat := (2*f.num + f.den) / (2*f.den)

structure InpatientResult where
  excessFifths : Nat
  allowableCents : Fraction
  refundCents : Fraction
  deriving Repr, DecidableEq

/-- 42 CFR 418.302(f). Keep the 20 percent day limit and ratio exact throughout.
    Only GIP and respite days billed as inpatient enter the numerator. The replacement
    RHC rate must be supported for the hospice's location in its own settlement. -/
def inpatient (totalDays gip respite paidCents : Nat) (rhcCents : Option Nat) :
    Except String InpatientResult := do
  let used := gip + respite
  if used > totalDays || (used == 0 && paidCents != 0) then
    throw "Inpatient days or payments are inconsistent with the PS&R day totals."
  if 5 * used ≤ totalDays then return ⟨0, ⟨paidCents, 1⟩, ⟨0, 1⟩⟩
  let some rate := rhcCents | throw "Verify the MAC's wage-adjusted RHC rate for the hospice location."
  if rate == 0 then throw "A positive supported cap RHC rate is required."
  let excess := 5 * used - totalDays
  let den := 5 * used
  -- P × (T / 5I) + R × (5I - T) / 5. Common denominator avoids interim rounding.
  let allowed := paidCents * totalDays + rate * excess * used
  return ⟨excess, ⟨allowed, den⟩, ⟨paidCents * den - allowed, den⟩⟩

def fy25CapCents := 3446534

structure AggregateResult where
  allowedCents : Fraction
  paymentsCents : Nat
  excessCents : Fraction
  deriving Repr, DecidableEq

/-- CGS self-determined cap worksheet, K22/K26. Report a positive amount due and
    preserve subcent precision in the formula before displaying two-decimal dollars. -/
def aggregate (count10000 net demo : Nat) : AggregateResult :=
  let allowed := count10000 * fy25CapCents
  let payments := net + demo
  ⟨⟨allowed, 10000⟩, payments, ⟨payments*10000 - allowed, 10000⟩⟩

inductive CountMethod where
  | proportional | legacyStreamlined
  deriving Repr, DecidableEq

/-- 42 CFR 418.309(b)–(c). Multiple Medicare-certified hospices use the ratio under
    either method. For a single hospice on the legacy method the election and the prior
    count determine whether the beneficiary counts once. -/
def patientShare (method : CountMethod) (multiple electedThisYear alreadyCounted : Bool)
    (providerYearDays allDays : Nat) : Except String Fraction := do
  if allDays == 0 || providerYearDays > allDays || providerYearDays > 365 then
    throw "Verify covered days for this provider, year, and every Medicare-certified hospice."
  if method == .legacyStreamlined && !multiple then
    return ⟨if providerYearDays > 0 && electedThisYear && !alreadyCounted then 1 else 0, 1⟩
  return ⟨providerYearDays, allDays⟩

def wageCents (labor nonlabor wage10000 : Nat) : Nat :=
  (Fraction.mk (labor * wage10000 + nonlabor * 10000) 10000).nearest

def reddingRefund (rateCents : Nat) : Option Nat := do
  let result ← (inpatient 40000 10000 0 400000000 (some rateCents)).toOption
  pure result.refundCents.nearest

theorem exact_twenty_percent : (inpatient 50 6 4 300000 none).toOption =
    some ⟨0, ⟨300000,1⟩, ⟨0,1⟩⟩ := by decide

theorem redding_2012_control : wageCents 10377 4726 14631 = 19909 ∧
    reddingRefund 19909 = some 40182000 := by decide +kernel

theorem redding_2018_sensitivity :
    wageCents 19278 0 14968 = 28855 ∧ wageCents 13246 6032 14968 = 25859 ∧
    reddingRefund 28855 = some 22290000 ∧ reddingRefund 25859 = some 28282000 := by decide +kernel

theorem fractional_share_changes_with_later_data :
    (patientShare .proportional false false false 76 123).toOption = some ⟨76,123⟩ ∧
    (patientShare .proportional false false false 76 360).toOption = some ⟨76,360⟩ := by decide

theorem aggregate_equality_has_no_excess :
    (aggregate 10000 fy25CapCents 0).excessCents.nearest = 0 := by decide +kernel

end Rules.HospiceCaps
