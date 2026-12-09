import Rules.Crossover
import Rules.SourceTime

namespace Rules.AdditionalCrossover

inductive State where | alabama | minnesota | ohio deriving Repr, DecidableEq
inductive Service where
  | ordinaryProfessional | ambulance | hospitalOutpatient
  | psychologistMentalHealth | psychiatrist | psychiatricAPRN | esrdDialysis
  deriving Repr, DecidableEq

/-- Only the Ohio hospital rule distinguishes a determination by the agency
that it cannot price the claim from a reviewer who simply lacks the rate. -/
inductive Rate where
  | unknown | payable (cents : Nat) | agencyUnable
  deriving Repr, DecidableEq
inductive Basis where
  | stateAllowance | alabamaOutpatientPercentage | minnesotaFullSharing | ohioHospitalMaximum
  deriving Repr, DecidableEq

structure Line where
  stateCoverage : State
  coveredFrom : Nat
  coveredThrough : Nat
  factsAvailable : Nat
  verified : Bool
  kind : Service
  allowed : Nat
  deductible : Nat
  coinsurance : Nat
  copayment : Nat
  medicareCredited : Nat
  medicareCash : Nat
  otherPaid : Nat
  stateRate : Rate
  outpatientRateBps : Option Nat
  deriving Repr

structure Ledger where
  basis : Basis
  medicaid : Nat
  beneficiary : Nat
  providerCash : Nat
  protectedResidual : Nat
  deriving Repr, DecidableEq

inductive Decision where
  | priced (ledger : Ledger)
  | agencyDecisionNeeded (fullSharing : Nat)
  deriving Repr, DecidableEq

def validDate (n : Nat) : Bool :=
  Rules.Enrollment.validDate (n / 10000) (n / 100 % 100) (n % 100)

private def knownRate (r : Rate) : Except String Nat := do
  let .payable cents := r | throw "Verify the Medicaid allowance for the identical service or whole hospital claim."
  if cents == 0 then throw "A zero rate requires verification of coverage and the applicable pricing method."
  return cents

/-- Applies only to assigned Original Medicare Part B claims of verified full-benefit QMBs.
State facts and rates, including a hospital-specific percentage when applicable, must come
from a dated adjudication record. December 10 is the exclusive endpoint of this review.
Medicare credited, actual Medicare cash and cash from another insurer are distinct. -/
def decide (state : State) (service : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (l : Line) : Except String Decision := do
  let day := service.value
  if !validDate day || day < 20261201 || day ≥ 20261210 then
    throw "Outside the reviewed December 1 through 9, 2026 service dates."
  if !validDate cutoff.value || !validDate l.factsAvailable || l.factsAvailable > cutoff.value ||
      day > l.factsAvailable then throw "Verify an adjudication record available by the review cutoff."
  if !validDate l.coveredFrom || !validDate l.coveredThrough || l.coveredFrom > day ||
      day > l.coveredThrough || l.stateCoverage != state || !l.verified then
    throw "Verify state full-benefit QMB enrollment, Original Medicare, state FFS, and ordinary billing conditions."
  let sharing := l.deductible + l.coinsurance + l.copayment
  if l.allowed == 0 || l.allowed != l.medicareCredited + sharing || l.medicareCash > l.medicareCredited ||
      l.otherPaid > sharing then throw "Reconcile the Medicare allowance, cost sharing, credited payment and actual remittances."
  if state != .ohio && (l.otherPaid != 0 || l.copayment != 0) then
    throw "The reviewed state route requires no separate Medicare copayment or other insurer."
  if l.outpatientRateBps.isSome && !(state == .alabama && l.kind == .hospitalOutpatient) then
    throw "The outpatient percentage belongs only to Alabama outpatient hospital claims."
  let prior := l.medicareCredited + l.otherPaid
  if state == .ohio && l.kind == .hospitalOutpatient && l.stateRate == .agencyUnable then
    if l.otherPaid != 0 then throw "Obtain the agency decision reconciling the other insurer before pricing this fallback."
    return .agencyDecisionNeeded sharing
  let (basis, payment) ← match state, l.kind with
    | .alabama, .ordinaryProfessional | .alabama, .ambulance
    | .minnesota, .ordinaryProfessional | .minnesota, .psychiatrist | .minnesota, .psychiatricAPRN => do
      pure (Basis.stateAllowance, Rules.Crossover.statePayment sharing (← knownRate l.stateRate) prior)
    | .alabama, .hospitalOutpatient => do
      let some pct := l.outpatientRateBps | throw "Verify the applicable Alabama hospital outpatient percentage."
      if pct == 0 || pct > 10000 then throw "Verify a positive outpatient percentage no greater than 100% for this route."
      let ceiling := l.allowed * pct
      if ceiling > prior * 10000 && ceiling < (prior + sharing) * 10000 && ceiling % 10000 != 0 then
        throw "The binding outpatient ceiling falls between cents. Verify the remittance rounding method."
      pure (Basis.alabamaOutpatientPercentage, Rules.Crossover.statePayment sharing (ceiling / 10000) prior)
    | .minnesota, .psychologistMentalHealth | .minnesota, .esrdDialysis =>
      pure (Basis.minnesotaFullSharing, sharing)
    | .ohio, .hospitalOutpatient => do
      pure (Basis.ohioHospitalMaximum, Rules.Crossover.statePayment sharing (← knownRate l.stateRate) prior)
    | _, _ => throw "Service or provider class outside this state method."
  if l.otherPaid + payment > sharing then throw "Reconcile the outstanding cost sharing with the other insurer and state."
  return .priced ⟨basis,payment,0,l.medicareCash + l.otherPaid + payment,sharing - l.otherPaid - payment⟩

private def line (s : State) (kind : Service) : Line :=
  ⟨s,20260101,20261231,20261209,true,kind,10000,0,2000,0,8000,8000,0,.payable 8000,none⟩

private def result (l : Line) := (decide l.stateCoverage ⟨20261204⟩ ⟨20261209⟩ l).toOption

/-- Minnesota's non-facility mental-health exception excludes psychiatrist physician services. -/
theorem minnesota_credential_changes_state_share :
    result (line .minnesota .psychologistMentalHealth) = some (.priced ⟨.minnesotaFullSharing,2000,0,10000,0⟩) ∧
    result (line .minnesota .psychiatrist) = some (.priced ⟨.stateAllowance,0,0,8000,2000⟩) := by decide +kernel

/-- Reproduces the Minnesota Health Care Programs manual's worked line in cents. -/
theorem minnesota_manual_example :
    result {line .minnesota .ordinaryProfessional with
      allowed := 3479, coinsurance := 1949, medicareCredited := 1530, medicareCash := 1530, stateRate := .payable 2177} =
      some (.priced ⟨.stateAllowance,647,0,2177,1302⟩) := by decide +kernel

theorem alabama_hospital_percentage :
    result {line .alabama .hospitalOutpatient with outpatientRateBps := some 9000, stateRate := .unknown} =
      some (.priced ⟨.alabamaOutpatientPercentage,1000,0,9000,1000⟩) := by decide +kernel

theorem ohio_third_party_and_discretion :
    result {line .ohio .hospitalOutpatient with otherPaid := 500, stateRate := .payable 9300} =
      some (.priced ⟨.ohioHospitalMaximum,800,0,9300,700⟩) ∧
    result {line .ohio .hospitalOutpatient with stateRate := .agencyUnable} = some (.agencyDecisionNeeded 2000) ∧
    (result {line .ohio .hospitalOutpatient with stateRate := .unknown}).isNone := by decide +kernel

end Rules.AdditionalCrossover
