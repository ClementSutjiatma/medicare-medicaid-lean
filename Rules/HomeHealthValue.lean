import Rules.HomeHealth

namespace Rules.HomeHealthValue

structure AgencyFactor where
  claimCcn : String
  publicationCcn : String
  psfCcn : String
  numericOrIneligible : String
  publicFactor : Option Nat
  psfFactor : Option Nat
  performanceYear : Nat
  paymentYear : Nat
  recordKnown : Option Nat
  deriving Repr

/-- Units are 1/100,000 of the otherwise payable rate (0.001 percentage points). -/
def resolveFactor (a : AgencyFactor) (cutoff : Nat) : Option Nat := do
  if a.publicFactor ≠ a.psfFactor then return ← none
  guard (a.claimCcn.length == 6 && a.claimCcn.toList.all Char.isDigit && a.publicationCcn == a.claimCcn && a.psfCcn == a.claimCcn)
  guard (a.performanceYear == 2023 && a.paymentYear == 2025 && (← a.recordKnown) ≤ cutoff)
  let f ← a.publicFactor
  guard (95000 ≤ f && f ≤ 105000)
  guard (a.numericOrIneligible == "numeric" || (a.numericOrIneligible == "ineligible" && f == 100000))
  return f

def adjust (cents factor : Nat) := (cents * factor + 50000) / 100000

structure ValuePayment where
  base : Nat
  outlier : Nat
  before : Nat
  deriving Repr, DecidableEq

def price (r : Rules.HomeHealth.OutlierPayment) (a : AgencyFactor) (cutoff : Nat) :
    Option ValuePayment := do
  let f ← resolveFactor a cutoff
  let o ← r.payableOutlier
  let b := match r.base.branch with
    | .lupa => (r.regularLupaLines.map (adjust · f)).sum + adjust r.base.firstVisitPremiumCents f
    | _ => adjust r.base.grossCents f
  return ⟨b, adjust o f, r.base.grossCents + o⟩

theorem neutral_preserves_cents (c : Nat) : adjust c 100000 = c := by
  unfold adjust
  omega

theorem disagreeing_factors_withhold (a : AgencyFactor) (cutoff : Nat)
    (h : a.publicFactor ≠ a.psfFactor) : resolveFactor a cutoff = none := by
  simp [resolveFactor, h]

theorem separate_rounding_changes_payment :
    adjust 100 99771 + adjust 120 99771 ≠ adjust 220 99771 := by decide

end Rules.HomeHealthValue
