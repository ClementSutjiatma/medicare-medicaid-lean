import Std

namespace Rules.StatePrograms

/-- 42 CFR 457.560(a), for separate CHIP. All three amounts are in whole cents.
`previousCharges` counts the same family's charges under its state's method for the
same eligibility period. `otherwiseAllowed` already reflects any exemptions and
lower state or service limits. A prior excess requires review. -/
def chipCharge (periodIncome previousCharges otherwiseAllowed : Nat) : Option Nat :=
  let limit := periodIncome / 20
  if previousCharges > limit then none
  else some (min otherwiseAllowed (limit - previousCharges))

/-- Every accepted family ledger satisfies the exact 5% ceiling after this charge. -/
theorem chip_preserves_family_cap (income prior allowed charge : Nat)
    (result : chipCharge income prior allowed = some charge) :
    20 * (prior + charge) ≤ income := by
  unfold chipCharge at result
  dsimp only at result
  split at result
  · contradiction
  · simp only [Option.some.injEq] at result
    have h := Nat.min_le_right allowed (income / 20 - prior)
    omega

-- One cent of usable headroom in the family ledger, then an exhausted and an invalid ledger.
theorem chip_cap_boundary :
    chipCharge 2000019 99999 500 = some 1 ∧
    chipCharge 2000019 100000 500 = some 0 ∧ chipCharge 2000019 100001 0 = none := by decide

/-- 2015 BHP final federal funding methodology, § III.B. For one certified
state's ordinary rate cell and one covered enrollee-month, both arguments are
pre-95% adjusted estimates in cents. The result is in *twentieths* of a cent.
This stage introduces no rounding. -/
def bhp2015RateTwentiethCents (estimatedPtcCents estimatedCsrCents : Nat) : Nat :=
  19 * (estimatedPtcCents + estimatedCsrCents)

/-- One cent of additional counterfactual CSR contributes exactly 0.95 cents. -/
theorem bhp_csr_increment (ptc csr : Nat) :
    bhp2015RateTwentiethCents ptc (csr + 1) = bhp2015RateTwentiethCents ptc csr + 19 := by
  unfold bhp2015RateTwentiethCents
  omega

theorem bhp_rate_witness : bhp2015RateTwentiethCents 30000 2000 = 608000 ∧
    bhp2015RateTwentiethCents 1 0 = 19 := by decide

/-- 2026 BHP funding for an ordinary covered enrollee-month of a lawfully
present individual ineligible for Medicaid due to immigration status. Compare
estimated annual household income with the applicable annual FPL for that
household, in matching cents. Above or at FPL the caller supplies the adjusted
PTC estimate before the federal share. The 2026 notice sets the CSR component
to zero. The result is twentieths of a cent of federal funding to the state. -/
def bhp2026RateTwentiethCents (estimatedIncome annualFpl adjustedPtcCents : Nat) :
    Option Nat :=
  if annualFpl = 0 then none
  else if estimatedIncome < annualFpl then some 0 else some (19 * adjustedPtcCents)

theorem bhp_below_fpl_zero (income fpl ptc : Nat) (h : income < fpl) :
    bhp2026RateTwentiethCents income fpl ptc = some 0 := by
  have positive : fpl ≠ 0 := by omega
  simp [bhp2026RateTwentiethCents, positive, h]

-- Illustrative threshold and amounts. A one-cent change crosses the funding boundary.
theorem bhp_2026_income_boundary :
    bhp2026RateTwentiethCents 1999999 2000000 30000 = some 0 ∧
    bhp2026RateTwentiethCents 2000000 2000000 30000 = some 570000 ∧
    bhp2026RateTwentiethCents 2000000 0 30000 = none := by
  have below : 1999999 < 2000000 := by omega
  simp [bhp2026RateTwentiethCents, below]

/-- In-state WA Cares, ordinary full benefit in 2026, expressed in cents.
The caller has the department's eligibility and full-benefit determination. -/
def waFullBenefitCents2026 : Nat := 3650000

structure WAPayment where
  toProvider : Nat
  remainingLifetimeBalance : Nat
  deriving Repr, DecidableEq

/-- RCW 50B.04.060(3). The caller supplies the preapproved payable amount for
this service and the beneficiary's balance reconciled across *all* providers.
An impossible opening balance requires review. No rounding to a whole unit. -/
def waCaresPayment (remainingCents approvedCents : Nat) : Option WAPayment :=
  if remainingCents > waFullBenefitCents2026 then none
  else
    let payment := min remainingCents approvedCents
    some ⟨payment, remainingCents - payment⟩

theorem wa_payment_conserves_balance (remaining approved : Nat) (r : WAPayment)
    (result : waCaresPayment remaining approved = some r) :
    r.toProvider + r.remainingLifetimeBalance = remaining := by
  unfold waCaresPayment at result
  split at result
  · contradiction
  · simp only [Option.some.injEq] at result
    subst r
    simp only
    have h := Nat.min_le_left remaining approved
    omega

/-- A different approved provider draws on the same lifetime balance. -/
theorem wa_two_provider_witness :
    (do let first ← waCaresPayment 15000 12001
        waCaresPayment first.remainingLifetimeBalance 10000) = some ⟨2999, 0⟩ ∧
    waCaresPayment 0 10000 = some ⟨0, 0⟩ ∧
    waCaresPayment 3650001 0 = none := by decide

end Rules.StatePrograms
