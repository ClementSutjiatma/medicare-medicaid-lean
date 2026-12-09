import Rules.MedicaidClaim
import Rules.PublishedFee

namespace Rules.StateFee

open Rules.MedicaidClaim

/-- One otherwise standard Iowa MD professional line. Service date is supplied
from the review packet. Enrollment bounds are inclusive. For QMB the interval
establishes full-benefit Medicaid FFS and QMB simultaneously. -/
structure Claim where
  service : Nat
  coverageFrom : Option Nat
  coverageThrough : Option Nat
  program : Program
  age : Option Nat
  placeOfService : Nat
  enrolledMd : Evidence
  clinicalCoverage : Evidence
  ordinaryBilling : Evidence
  coordinationClear : Evidence
  charge : Nat
  deriving Repr

private def validDate (ymd : Nat) : Bool :=
  Rules.Enrollment.validDate (ymd / 10000) (ymd / 100 % 100) (ymd % 100)

private def allowance (claim : Claim) (expected : Program) (stateFee : Nat) : Except String Nat := do
  if !validDate claim.service || claim.service < 20250108 || claim.service ≥ 20250122 then
    throw "Service outside reviewed January dates"
  let some first := claim.coverageFrom | throw "Missing start of verified enrollment"
  let some last := claim.coverageThrough | throw "Missing end of verified enrollment"
  if !validDate first || !validDate last || first > last then throw "Invalid verified enrollment interval"
  if claim.service < first || claim.service > last then throw "Service outside verified enrollment"
  if claim.program != expected then throw s!"Review coverage program: {repr claim.program}"
  let some age := claim.age | throw "Missing age on service date"
  if age ≥ 21 then throw "Review Medicaid cost sharing"
  if claim.placeOfService != 11 && claim.placeOfService != 22 then throw "Review service setting"
  if claim.enrolledMd != .yes then throw s!"Review rendering MD: {repr claim.enrolledMd}"
  if claim.clinicalCoverage != .yes then throw s!"Review clinical coverage: {repr claim.clinicalCoverage}"
  if claim.ordinaryBilling != .yes then throw s!"Review billing or adjustments: {repr claim.ordinaryBilling}"
  if claim.coordinationClear != .yes then throw s!"Review other payers or spenddown: {repr claim.coordinationClear}"
  if stateFee == 0 then throw "Review Iowa schedule price"
  return min claim.charge stateFee

def primary (claim : Claim) (stateFee : Nat) : Except String Ledger := do
  let allowed ← allowance claim .medicaidOnly stateFee
  return ⟨claim.charge, allowed, 0, 0, allowed, 0, allowed, claim.charge - allowed, 0⟩

/-- The Medicare amount used by Iowa is the allowed amount less the standard
Medicare cost sharing. Sequestration and subsequent cash offsets do not enter
this statutory gross comparison. The published-price wrapper verifies both fees. -/
def crossover (claim : Claim) (stateFee medicareFee : Nat) (status : MedicareStatus) : Except String Ledger := do
  let stateAllowed ← allowance claim .fullQmb stateFee
  if status != .assignedDeductibleMet then throw "Review Part B assignment, deductible and standard cost sharing"
  let .conditionalAmounts pfs := Rules.PublishedFee.calculate medicareFee claim.charge .confirmed
    | throw "Review verified Medicare fee"
  if pfs.standardCoinsuranceFifthsOfCent % 5 != 0 then throw "Need adjudicated Medicare cent rounding"
  let medicare := pfs.baseMedicareFifthsOfCent / 5
  let sharing := pfs.standardCoinsuranceFifthsOfCent / 5
  let settled := Rules.Crossover.settle medicare sharing stateAllowed .baseline
  let total := medicare + settled.medicaidOwesProvider
  return ⟨claim.charge, stateAllowed, pfs.allowedCents, medicare, settled.medicaidOwesProvider,
    settled.legalPatientMedicareSharing, total, claim.charge - total, settled.remainingMedicareSharing⟩

/-- Every admitted Medicaid-only claim is fully funded by the state, and the
member's liability under this copay exemption is zero. -/
theorem primary_payer_conservation (claim : Claim) (stateFee : Nat) (ledger : Ledger)
    (paid : primary claim stateFee = .ok ledger) :
    ledger.beneficiaryCents = 0 ∧ ledger.medicaidCents = ledger.grossProviderCents := by
  cases h : allowance claim .medicaidOnly stateFee with
  | error issue => simp [primary, h, Bind.bind, Except.bind] at paid
  | ok amount =>
    simp [primary, h, Bind.bind, Except.bind, pure, Except.pure] at paid
    subst ledger
    exact ⟨rfl, rfl⟩

def example99214 : Claim :=
  ⟨20250115, some 20250101, some 20250131, .medicaidOnly, some 17, 11, .yes, .yes, .yes, .yes, 8000⟩

theorem official_99214_primary :
    primary example99214 6680 = .ok ⟨8000, 6680, 0, 0, 6680, 0, 6680, 1320, 0⟩ := by rfl
theorem official_99214_crossover :
    crossover {example99214 with program := .fullQmb} 6680 11748 .assignedDeductibleMet =
      .ok ⟨8000, 6680, 8000, 6400, 280, 0, 6680, 1320, 1320⟩ := by rfl
example : crossover {example99214 with program := .fullQmb, charge := 8001} 6680 11748 .assignedDeductibleMet =
    .error "Need adjudicated Medicare cent rounding" := by rfl
example : primary {example99214 with placeOfService := 22} 4907 =
    .ok ⟨8000, 4907, 0, 0, 4907, 0, 4907, 3093, 0⟩ := by rfl

end Rules.StateFee
