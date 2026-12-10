import Rules.SourceTime
import Rules.MedicaidClaim

namespace Rules.StateCrossover

open Rules.MedicaidClaim (Evidence)

inductive Program where | nyQmb | other | unknown deriving Repr, DecidableEq
inductive Service where
  | physician | article28 | ambulance | psychologist | mentalHygiene | physicianDrug | specialOrUnknown
  deriving Repr, DecidableEq
inductive Method where | general | correctedDrug deriving Repr, DecidableEq
inductive Basis where | historicalPartial | fullCoinsurance | cappedDifference | correctedDrugCoinsurance
  deriving Repr, DecidableEq

structure Line where
  coverageFrom : Option Nat
  coverageThrough : Option Nat
  program : Program
  serviceClass : Service
  ordinaryFacts : Evidence
  medicareApproved : Nat
  coinsurance : Nat
  deductible : Nat
  medicareForNy : Option Nat
  medicareCash : Option Nat
  medicaidRate : Option Nat
  deriving Repr, DecidableEq

structure Ledger where
  basis : Basis
  grossMedicare : Nat
  medicareForNy : Nat
  medicareCash : Nat
  medicaid : Nat
  beneficiary : Nat
  providerCash : Nat
  protectedUnpaidCoinsurance : Nat
  deriving Repr, DecidableEq

/-- NY SPA 11-32 and 15-0038, Supplement 1 to Attachment 4.19-B p. 3.
The dated plan amendments use different comparisons for ordinary professional
services. Article 28 outpatient care already used the capped difference. -/
private def generalSharing (service : Nat) (kind : Service) (nyPaid coins : Nat)
    (stateFee : Option Nat) : Except String (Basis × Nat) := do
  match kind with
  | .ambulance | .psychologist | .mentalHygiene => return (.fullCoinsurance, coins)
  | .physicianDrug => throw "Use the separate physician-administered drug correction route."
  | .specialOrUnknown => throw "Verify the New York service class and any special clinic payment rule."
  | .physician | .article28 =>
    let some rate := stateFee | throw "New York's Medicaid-only rate is required for this service."
    if kind == .physician && service < 20150701 then
      if nyPaid ≤ rate then return (.fullCoinsurance, coins)
      if coins % 5 != 0 then throw "The historical 20% amount is fractional in cents. Verify remittance rounding."
      return (.historicalPartial, coins / 5)
    return (.cappedDifference, Rules.Crossover.statePayment coins rate nyPaid)

private def validDateKey (n : Nat) : Bool :=
  Rules.Enrollment.validDate (n / 10000) (n / 100 % 100) (n % 100)

/-- Original Medicare Part B and NY Medicaid FFS crossover, one active service,
deductible exhausted. The state's documented Medicare comparison amount and
actual Medicare cash are separate inputs. No universal sequestration basis is
assumed. Other payer adjustments and Medicaid copayments are outside scope. -/
def settle (method : Method) (service : Nat) (l : Line) : Except String Ledger := do
  if !validDateKey service || service < 20150601 || service ≥ 20160501 then throw "Outside the reviewed New York interval."
  let (some first, some last) := (l.coverageFrom, l.coverageThrough) | throw "QMB eligibility dates need verification."
  if !validDateKey first || !validDateKey last || first > service || last < service || l.program != .nyQmb then throw "Verify NY QMB and Original Medicare FFS eligibility on the service day."
  if l.ordinaryFacts != .yes then throw "Verify coverage, provider, active service, distinct billing line and coordination facts."
  if l.medicaidRate == some 0 then throw "Verify the active payable fee, inactive code or no-fee rule."
  if l.deductible != 0 then throw "This model requires an exhausted deductible."
  if l.medicareApproved == 0 || l.coinsurance > l.medicareApproved then throw "Verify the Medicare approved amount and coinsurance."
  let gross := l.medicareApproved - l.coinsurance
  let (some nyPaid, some cash) := (l.medicareForNy, l.medicareCash) | throw "Reconcile the Medicare comparison amount and cash remittance."
  if nyPaid == 0 then throw "Verify a Medicare-paid crossover, not a denial or a zero-payment line."
  if cash > nyPaid || nyPaid > gross then throw "Medicare cash and the amount credited by New York must reconcile to the gross Medicare share."
  let (basis, state) ← match method with
    | .general => generalSharing service l.serviceClass nyPaid l.coinsurance l.medicaidRate
    | .correctedDrug =>
      if service < 20150701 || l.serviceClass != .physicianDrug then
        throw "The New York drug correction applies to a post-June 2015 physician-administered drug."
      pure (.correctedDrugCoinsurance, l.coinsurance)
  return ⟨basis, gross, nyPaid, cash, state, 0, cash + state, l.coinsurance - state⟩

private def illustration (kind : Service) (rate : Nat) : Line :=
  ⟨some 20150101, some 20161231, .nyQmb, kind, .yes, 10000, 2000, 0, some 8000, some 7840, some rate⟩

theorem july_editions_change_payment :
    (settle .general 20150630 (illustration .physician 7000)).toOption.map Ledger.medicaid = some 400 ∧
    (settle .general 20150701 (illustration .physician 7000)).toOption.map Ledger.medicaid = some 0 ∧
    (settle .general 20150630 (illustration .physician 8000)).toOption.map Ledger.medicaid = some 2000 ∧
    (settle .general 20150701 (illustration .physician 8000)).toOption.map Ledger.medicaid = some 0 := by decide +kernel

theorem service_class_changes_payment :
    (settle .general 20150701 (illustration .article28 9000)).toOption =
      some ⟨.cappedDifference,8000,8000,7840,1000,0,8840,1000⟩ ∧
    (settle .general 20150701 (illustration .ambulance 7000)).toOption.map Ledger.medicaid = some 2000 := by decide +kernel

theorem drug_correction_preserves_full_coinsurance :
    (settle .correctedDrug 20150701 (illustration .physicianDrug 7000)).toOption =
      some ⟨.correctedDrugCoinsurance,8000,8000,7840,2000,0,9840,0⟩ := by decide +kernel

example : (settle .general 20150631 (illustration .physician 7000)).toOption = none ∧
    (settle .general 20150701 (illustration .physicianDrug 7000)).toOption = none ∧
    (settle .correctedDrug 20150630 (illustration .physicianDrug 7000)).toOption = none ∧
    (settle .general 20150701 {illustration .physician 7000 with ordinaryFacts := .unknown}).toOption = none ∧
    (settle .general 20150701 {illustration .physician 7000 with coverageThrough := some 20150630}).toOption = none ∧
    (settle .general 20150630 {illustration .physician 7000 with coinsurance := 1999}).toOption = none := by decide +kernel

end Rules.StateCrossover
