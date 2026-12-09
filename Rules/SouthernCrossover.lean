import Rules.Crossover
import Rules.SourceTime

namespace Rules.SouthernCrossover

inductive Route where | texasA | texasB | floridaB deriving DecidableEq, Repr

inductive Service where
  | inpatient | professional | ambulance | mentalHealth | renalFacility
  | emergencyTransport | portableXray | noncovered | unverified
  deriving DecidableEq, Repr

inductive Basis where
  | cappedRate | deductibleFloor | fullSharing | dialysis95 | halfMedicare
  deriving DecidableEq, Repr

inductive StateFee where
  | unknown | noEstablishedRate | payable (cents : Nat)
  deriving DecidableEq, Repr

structure Line where
  coveredFrom : Nat
  coveredThrough : Nat
  factsAvailable : Nat
  verified : Bool
  kind : Service
  allowed : Nat
  deductible : Nat
  coinsurance : Nat
  comparison : Nat
  cash : Nat
  fee : StateFee
  deriving Repr

structure Ledger where
  basis : Basis
  grossMedicare : Nat
  medicareComparison : Nat
  medicareCash : Nat
  state : Nat
  beneficiary : Nat
  providerReceipts : Nat
  protectedResidual : Nat
  deriving Repr, DecidableEq

/-- April 2025 state fee-for-service crossover. A state-recognized Medicare
amount and actual Medicare cash come from a dated adjudication record. -/
private def allowance (route : Route) (l : Line) : Except String (Basis × Nat) := do
  let sharing := l.deductible + l.coinsurance
  match route, l.kind with
  | .texasB, .ambulance | .texasB, .mentalHealth
  | .floridaB, .emergencyTransport | .floridaB, .renalFacility | .floridaB, .portableXray =>
    return (.fullSharing, sharing)
  | .texasB, .renalFacility =>
    if l.coinsurance % 20 != 0 then throw "The 95% renal allowance falls between cents. A rounding instruction is needed."
    return (.dialysis95, l.deductible + l.coinsurance * 19 / 20)
  | .floridaB, .noncovered =>
    if l.fee != .noEstablishedRate then throw "Verify absence of a separate established Medicaid rate. An unknown or existing rate needs floor review."
    if l.allowed % 2 != 0 then throw "The half-allowable ceiling falls between cents. Verify the remittance rounding rule."
    return (.halfMedicare, Rules.Crossover.statePayment sharing (l.allowed / 2) l.comparison)
  | .texasA, .inpatient | .texasB, .professional | .floridaB, .professional =>
    if route == .texasB && l.coinsurance == 0 then return (.deductibleFloor, l.deductible)
    let .payable fee := l.fee | throw "A verified Medicaid-only payable allowance is required for this class."
    if fee == 0 then throw "Verify the active Medicaid fee or applicable no-fee rule."
    if route == .texasB then
      return (.deductibleFloor, l.deductible + Rules.Crossover.statePayment l.coinsurance fee (l.comparison + l.deductible))
    return (.cappedRate, Rules.Crossover.statePayment sharing fee l.comparison)
  | _, _ => throw "This jurisdiction, benefit and service class combination needs a separate state rule."

private def civil (n : Nat) : Bool :=
  Rules.Enrollment.validDate (n / 10000) (n / 100 % 100) (n % 100)

def settle (route : Route) (service : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (l : Line) : Except String Ledger := do
  let day := service.value
  if !civil day || day < 20250401 || day ≥ 20250501 then throw "Outside the April 2025 review."
  if !civil l.coveredFrom || !civil l.coveredThrough || day < l.coveredFrom || day > l.coveredThrough || !l.verified then
    throw "Verify active state QMB coverage, provider, benefit, service class, assignment and coordination."
  if !civil cutoff.value || !civil l.factsAvailable || l.factsAvailable < day || cutoff.value < l.factsAvailable then
    throw "The dated claim record is unavailable at this cutoff."
  let sharing := l.deductible + l.coinsurance
  if l.allowed == 0 || sharing > l.allowed then throw "Verify Medicare's allowed amount and adjudicated cost sharing."
  let gross := l.allowed - sharing
  if l.cash > l.comparison || l.comparison > gross then throw "Reconcile gross Medicare, recognized Medicare and actual remittance."
  let (basis, state) ← allowance route l
  return ⟨basis, gross, l.comparison, l.cash, state, 0, l.cash + state, sharing - state⟩

private def sample (kind : Service) (fee : StateFee) : Line :=
  ⟨20250101,20251231,20250502,true,kind,10000,8000,400,1600,1600,fee⟩

/-- Same Medicare deductible, coinsurance, allowed amount and remittance.
Texas's Part B floor, Florida's ordinary ceiling and its noncovered rule diverge. -/
theorem same_remittance_different_state_amounts :
    (settle .texasB ⟨20250415⟩ ⟨20250502⟩ (sample .professional (.payable 5000))).toOption.map Ledger.state = some 8000 ∧
    (settle .floridaB ⟨20250415⟩ ⟨20250502⟩ (sample .professional (.payable 5000))).toOption.map Ledger.state = some 3400 ∧
    (settle .floridaB ⟨20250415⟩ ⟨20250502⟩ (sample .noncovered .noEstablishedRate)).toOption =
      some ⟨.halfMedicare,1600,1600,1600,3400,0,5000,5000⟩ := by decide +kernel

theorem part_a_and_part_b_deductibles_differ :
    (settle .texasA ⟨20250415⟩ ⟨20250502⟩ (sample .inpatient (.payable 1600))).toOption.map Ledger.state = some 0 ∧
    (settle .texasB ⟨20250415⟩ ⟨20250502⟩ (sample .professional (.payable 1600))).toOption.map Ledger.state = some 8000 := by decide +kernel

theorem early_record_withheld :
    (settle .texasB ⟨20250415⟩ ⟨20250501⟩ (sample .renalFacility .unknown)).toOption = none ∧
    (settle .texasB ⟨20250415⟩ ⟨20250502⟩ (sample .renalFacility .unknown)).toOption.map Ledger.state = some 8380 := by decide +kernel

end Rules.SouthernCrossover
