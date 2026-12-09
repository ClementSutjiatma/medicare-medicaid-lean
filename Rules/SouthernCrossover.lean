import Rules.Crossover
import Rules.SourceTime

namespace Rules.SouthernCrossover

inductive Route where | texasA | texasB | floridaB deriving DecidableEq, Repr

inductive Service where
  | inpatient | professional | ambulance | mentalHealth | renalFacility
  | licensedProfessionalCounselor | licensedMarriageFamilyTherapist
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

/-- TX 13-001: reimburse the adjudicated Part B deductible and limit coinsurance
by the room remaining under the matched state fee after crediting both payers. -/
def texasProfessionalAmount (deductible coinsurance fee medicare : Nat) : Nat :=
  deductible + Rules.Crossover.statePayment coinsurance fee (medicare + deductible)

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
      return (.deductibleFloor, texasProfessionalAmount l.deductible l.coinsurance fee l.comparison)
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

inductive ReviewDecision where
  | single (ledger : Ledger)
  | texasExceptionReview (ordinary : Except String Ledger) (manualException : Ledger)

/-- The April 2025 manual lists LPCs and LMFTs, while the reviewed approved
supplement lists three other mental-health professions. For a verified, directly
billed single-credential line, expose both payable treatments without assigning
an effective date to the broader exception. The full-sharing branch verifies
the shared claim, enrollment and date conditions before an alternative is shown.
An unknown state fee can leave only the ordinary amount unresolved. -/
def review (route : Route) (service : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (l : Line) : Except String ReviewDecision := do
  match route, l.kind with
  | .texasB, .licensedProfessionalCounselor | .texasB, .licensedMarriageFamilyTherapist =>
    let full ← settle route service cutoff {l with kind := .mentalHealth}
    let ordinary := settle route service cutoff {l with kind := .professional}
    return .texasExceptionReview ordinary full
  | _, _ => return .single (← settle route service cutoff l)

/-- For an established positive fee, the ordinary and full-sharing readings
differ exactly when the remaining room in the fee is smaller than coinsurance. -/
theorem counselor_readings_differ_iff (deductible coinsurance fee medicare : Nat) :
    texasProfessionalAmount deductible coinsurance fee medicare ≠ deductible + coinsurance ↔
      fee - (medicare + deductible) < coinsurance := by
  simp only [texasProfessionalAmount, Rules.Crossover.statePayment]
  omega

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

private def stateComparison (result : Except String ReviewDecision) : Option (Nat × Nat × Nat × Nat) := do
  let .texasExceptionReview ordinary manual ← result.toOption | none
  let professional ← ordinary.toOption
  return (professional.state, manual.state, professional.beneficiary, manual.beneficiary)

/-- The same assigned $100 service, credited $80 from Medicare, $20 coinsurance
and $80 state fee. Neither reading assigns the unpaid balance to the QMB. -/
theorem counselor_exception_witness :
    let line := {(sample .licensedProfessionalCounselor (.payable 8000)) with
      deductible := 0, coinsurance := 2000, comparison := 8000, cash := 8000}
    stateComparison (review .texasB ⟨20250415⟩ ⟨20250502⟩ line) = some (0, 2000, 0, 0) := by decide +kernel

end Rules.SouthernCrossover
