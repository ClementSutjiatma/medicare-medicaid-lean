import Std

namespace Rules.PlanPayments

/-- 42 CFR 422.264(b) and 422.266(a). Monthly bid and benchmark are already
risk-adjusted non-drug amounts for a local plan, in cents. The result is the
rebate credited per enrollee in hundredths of a cent, before any rounding. -/
def localMARebate (bid benchmark : Nat) (ratingHalfStars : Option Nat)
    (qualifyingNewPlan : Bool) : Option Nat := do
  let rating ← if qualifyingNewPlan then some 7 else ratingHalfStars
  if rating < 2 || rating > 10 then none else
    let pct := if rating ≥ 9 then 70 else if rating ≥ 7 then 65 else 50
    some ((benchmark - bid) * pct)

theorem no_local_savings (bid benchmark : Nat) (h : benchmark ≤ bid)
    (r : Nat) (hr : 2 ≤ r ∧ r ≤ 10) : localMARebate bid benchmark (some r) false = some 0 := by
  simp [localMARebate, hr, Nat.sub_eq_zero_of_le h, show ¬ r < 2 by omega,
    show ¬ 10 < r by omega]

theorem local_rebate_boundaries :
    localMARebate 90000 100000 (some 6) false = some 500000 ∧
    localMARebate 90000 100000 (some 7) false = some 650000 ∧
    localMARebate 90000 100000 (some 9) false = some 700000 ∧
    localMARebate 90000 100000 none true = some 650000 ∧
    localMARebate 90000 100000 none false = none := by decide

/-- Unrounded CY 2025 defined-standard, non-LIS claim. All fills in this
calendar-year history are non-applicable drugs subject to the deductible;
no supplementary benefits, other credits, exceptions or other payers.
Gross prices are cents. A prior gross total alone suffices only in this
restricted history with exact cost sharing and no intermediate rounding. -/
structure DrugClaim where
  deductibleCents : Nat
  initialCents : Nat
  catastrophicCents : Nat
  beneficiaryTwentiethCents : Nat
  sponsorNetTwentiethCents : Nat
  grossReinsuranceTwentiethCents : Nat
  nextGrossCents : Nat
  deriving Repr, DecidableEq

def standardDrugClaim2025 (priorGross fill : Nat) : DrugClaim :=
  let deductible := min fill (59000 - priorGross)
  -- Above the deductible, 4 cents of gross cost adds 1 cent of TrOOP.
  let initial := min (fill - deductible) (4 * (200000 - 59000) - (priorGross - 59000))
  let cat := fill - deductible - initial
  ⟨deductible, initial, cat, 20 * deductible + 5 * initial, 15 * initial + 12 * cat,
    8 * cat, priorGross + fill⟩

theorem drug_allocation_balances (prior fill : Nat) :
    let r := standardDrugClaim2025 prior fill
    r.beneficiaryTwentiethCents + r.sponsorNetTwentiethCents + r.grossReinsuranceTwentiethCents = 20 * fill := by
  dsimp [standardDrugClaim2025]
  omega

theorem out_of_pocket_stops (prior fill : Nat) (h : 623000 ≤ prior) :
    (standardDrugClaim2025 prior fill).beneficiaryTwentiethCents = 0 := by
  simp [standardDrugClaim2025, show 59000 - prior = 0 by omega,
    show 4 * (200000 - 59000) - (prior - 59000) = 0 by omega]

theorem drug_crosses_both_boundaries :
    standardDrugClaim2025 58000 570000 =
      ⟨1000, 564000, 5000, 2840000, 8520000, 40000, 628000⟩ := by decide

/-- CMS's CY 2025 final instructions, §60 and worked example, pp. 14–15.
All inputs are reconciled cents for one plan and benefit year. The total
reinsurance numerator and settlement numerator share the returned positive
denominator. A negative settlement is a recovery from the sponsor.
The domain here covers nonnegative DIR no greater than the allowed costs. -/
structure Reinsurance where
  numerator : Nat
  denominator : Nat
  netNumerator : Int
  deriving Repr, DecidableEq

def reconcile2025 (allowedApplicable allowedOther catApplicable catOther dir advance : Nat) :
    Option Reinsurance :=
  let total := allowedApplicable + allowedOther
  if total = 0 || catApplicable > allowedApplicable || catOther > allowedOther || dir > total then none
  else
    let den := 5 * total
    let num := (total - dir) * (catApplicable + 2 * catOther)
    some ⟨num, den, (num : Int) - (advance * den : Nat)⟩

theorem cms_reinsurance_example :
    reconcile2025 50000 20000 40000 5000 21000 0 =
      some ⟨7000 * 350000, 350000, 7000 * 350000⟩ ∧
    reconcile2025 50000 20000 40000 5000 21000 7100 =
      some ⟨7000 * 350000, 350000, -100 * 350000⟩ := by decide

end Rules.PlanPayments
