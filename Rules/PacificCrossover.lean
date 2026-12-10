import Rules.MedicaidClaim
import Rules.SourceTime

namespace Rules.PacificCrossover

open Rules.MedicaidClaim (Evidence)

inductive State where | california | washington deriving Repr, DecidableEq
inductive Program where | caQmb | waQmb | otherOrUnknown deriving Repr, DecidableEq
inductive Service where | professional | nursingFacility | fqhc | otherOrUnknown deriving Repr, DecidableEq
inductive Basis where | stateCeiling | nursingCostSharing | fqhcCoinsurance deriving Repr, DecidableEq

structure Claim where
  coveredFrom : Option Nat
  coveredThrough : Option Nat
  program : Program
  kind : Service
  ordinaryFacts : Evidence
  medicareAllowed : Option Nat
  deductible : Option Nat
  coinsurance : Option Nat
  stateComparison : Option Nat
  medicareCash : Option Nat
  stateAllowed : Option Nat
  deriving Repr, DecidableEq

structure Ledger where
  basis : Basis
  medicareAllowanceLessCostSharing : Nat
  stateComparison : Nat
  medicareCash : Nat
  medicaid : Nat
  beneficiary : Nat
  providerCash : Nat
  protectedUnpaidCostSharing : Nat
  deriving Repr, DecidableEq

private def validDate (n : Nat) : Bool :=
  Rules.Enrollment.validDate (n / 10000) (n / 100 % 100) (n % 100)

/-- One complete claim with established Original Medicare Part B and state FFS
facts. The professional route requires an ordinary physician service. Cash and the state's documented prior-payment basis are independent.
The institutional cases are limited to the specific published billing types. -/
def settle (state : State) (service : Nat) (c : Claim) : Except String Ledger := do
  let (start, finish, program) := match state with
    | .california => (20250201, 20250301, Program.caQmb)
    | .washington => (20261101, 20261201, Program.waQmb)
  if !validDate service || service < start || service ≥ finish then throw "Outside the reviewed service interval."
  let (some first,some last) := (c.coveredFrom,c.coveredThrough) | throw "Verify coverage dates."
  if !validDate first || !validDate last || first > service || service > last || c.program != program then
    throw "Verify QMB, state FFS and Original Medicare Part B on the service date."
  if c.ordinaryFacts != .yes then throw "Verify the adjudicated claim, billing classification, covered services, provider, assignment, payer order, and absence of other cost liabilities."
  let (some allowed,some ded,some coins) := (c.medicareAllowed,c.deductible,c.coinsurance)
    | throw "Verify Medicare allowed amount, deductible and coinsurance on the remittance."
  let (some paid,some cash) := (c.stateComparison,c.medicareCash)
    | throw "Verify both the state's comparison amount and the actual primary cash remittance."
  let sharing := ded + coins
  if allowed == 0 || allowed ≤ sharing then throw "This route requires a positive Medicare primary share."
  let primary := allowed - sharing
  if paid == 0 || cash > paid || paid > primary then throw "Reconcile the primary payment and any contract adjustments."
  let (basis, due) ← match state,c.kind with
    | .california,.nursingFacility => pure (Basis.nursingCostSharing, sharing)
    | .washington,.fqhc =>
      if ded != 0 then throw "Verify a qualifying FQHC encounter without a deductible; the guide pays coinsurance."
      pure (Basis.fqhcCoinsurance, coins)
    | _,.professional =>
      let some rate := c.stateAllowed | throw "Verify the state allowance for the identical covered service and billing unit."
      if rate == 0 then throw "A zero or missing fee requires coverage and pricing review."
      pure (Basis.stateCeiling, Rules.Crossover.statePayment sharing (min rate allowed) paid)
    | _,_ => throw "Service class and state must match a reviewed billing method."
  return ⟨basis,primary,paid,cash,due,0,cash + due,sharing - due⟩

private def illustration (p : Program) (kind : Service) (rate : Option Nat) : Claim :=
  ⟨some 20250101,some 20261231,p,kind,.yes,some 10000,some 0,some 2000,some 8000,some 7840,rate⟩

/-- DHCS long-term care guide, figure 2a. Contract adjustment is included in
the prior-payment field. The guide gives an estimated amount due. -/
theorem ca_published_nursing_example :
    (settle .california 20250214 ⟨some 20250101,some 20251231,.caQmb,.nursingFacility,.yes,
      some 293917,some 10000,some 53422,some 230495,some 222739,none⟩).toOption =
      some ⟨.nursingCostSharing,230495,230495,222739,63422,0,286161,0⟩ := by decide +kernel

theorem professional_ceiling_and_zero :
    (settle .california 20250214 (illustration .caQmb .professional (some 9000))).toOption =
      some ⟨.stateCeiling,8000,8000,7840,1000,0,8840,1000⟩ ∧
    (settle .washington 20261116 (illustration .waQmb .professional (some 8000))).toOption =
      some ⟨.stateCeiling,8000,8000,7840,0,0,7840,2000⟩ := by decide +kernel

theorem wa_fqhc_coinsurance :
    (settle .washington 20261116 (illustration .waQmb .fqhc none)).toOption =
      some ⟨.fqhcCoinsurance,8000,8000,7840,2000,0,9840,0⟩ := by decide +kernel

example : (settle .washington 20261116 (illustration .waQmb .professional none)).toOption = none ∧
    (settle .california 20250214 (illustration .waQmb .nursingFacility none)).toOption = none ∧
    (settle .washington 20261131 (illustration .waQmb .fqhc none)).toOption = none ∧
    (settle .california 20250301 (illustration .caQmb .nursingFacility none)).toOption = none := by decide +kernel

end Rules.PacificCrossover
