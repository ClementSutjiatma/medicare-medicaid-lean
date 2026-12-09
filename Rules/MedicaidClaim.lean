import Rules.Crossover
import Rules.PhysicianFee

namespace Rules.MedicaidClaim

/-- Service-day enrollment evidence comes from the state eligibility determination.
For full QMB cases the interval must cover both full-benefit FFS and QMB status. -/
inductive Program where
  | medicaidOnly | fullQmb | managed | other | unknown
  deriving DecidableEq, Repr

/-- Checks are supplied from the coverage, clinical and billing records.
Unknown and affirmatively failed checks remain distinguishable. -/
inductive Evidence where
  | yes | no | unknown
  deriving DecidableEq, Repr

structure OfficeClaim where
  serviceDate : Nat
  coverageFrom : Option Nat
  coverageThrough : Option Nat
  program : Program
  ageYears : Option Nat
  placeOfService : Nat
  enrolledMd : Evidence
  necessaryVisit : Evidence
  billingClear : Evidence
  coordinationClear : Evidence
  chargeCents : Nat
  deriving DecidableEq, Repr

inductive MedicareStatus where
  | assignedDeductibleMet | other | unknown
  deriving DecidableEq, Repr

/-- Gross allowed payment to the provider, before remittance-level adjustments.
Unpaid QMB sharing is included in the uncollectible balance of the original
charge. It is displayed separately for auditing, not added to that balance. -/
structure Ledger where
  billedCents : Nat
  medicaidAllowedCents : Nat
  medicareAllowedCents : Nat
  grossMedicareCents : Nat
  medicaidCents : Nat
  beneficiaryCents : Nat
  grossProviderCents : Nat
  uncollectibleChargeCents : Nat
  protectedUnpaidSharingCents : Nat
  deriving DecidableEq, Repr

inductive Issue where
  | outsideReviewedServiceDates | unknownEnrollmentInterval | invalidEnrollmentInterval
  | outsideEnrollmentInterval | reviewProgram (reported : Program) | ageUnverified
  | reviewCostSharing | unsupportedPlace | reviewProvider (status : Evidence)
  | reviewNecessity (status : Evidence) | reviewBilling (status : Evidence)
  | reviewCoordination (status : Evidence) | reviewMedicare (status : MedicareStatus)
  | needRoundedMedicareAmounts
  deriving DecidableEq, Repr

abbrev Decision := Except Issue Ledger

private def validYmd (date : Nat) : Bool :=
  Rules.Enrollment.validDate (date / 10000) (date / 100 % 100) (date % 100)

def officeFeeCents : Nat := 4323

private def officeAllowed (expected : Program) (c : OfficeClaim) : Except Issue Nat := do
  if !validYmd c.serviceDate || c.serviceDate < 20250108 || c.serviceDate ≥ 20250122 then
    throw .outsideReviewedServiceDates
  let some first := c.coverageFrom | throw .unknownEnrollmentInterval
  let some last := c.coverageThrough | throw .unknownEnrollmentInterval
  if !validYmd first || !validYmd last || first > last then throw .invalidEnrollmentInterval
  if c.serviceDate < first || c.serviceDate > last then throw .outsideEnrollmentInterval
  if c.program != expected then throw (.reviewProgram c.program)
  let some age := c.ageYears | throw .ageUnverified
  if age ≥ 21 then throw .reviewCostSharing
  if c.placeOfService != 11 then throw .unsupportedPlace
  if c.enrolledMd != .yes then throw (.reviewProvider c.enrolledMd)
  if c.necessaryVisit != .yes then throw (.reviewNecessity c.necessaryVisit)
  if c.billingClear != .yes then throw (.reviewBilling c.billingClear)
  if c.coordinationClear != .yes then throw (.reviewCoordination c.coordinationClear)
  return min c.chargeCents officeFeeCents

/-- Direct Iowa FFS payer, ordinary MD office, no other coverage. -/
def medicaidPrimary (c : OfficeClaim) : Decision := do
  let allowed ← officeAllowed .medicaidOnly c
  return ⟨c.chargeCents, allowed, 0, 0, allowed, 0, allowed, c.chargeCents - allowed, 0⟩

/-- Iowa 441 IAC 79.1(22) defines Medicare provider reimbursement using the
Medicare allowance less cost sharing. Compute both from the same covered line.
The narrow branch requires the standard split to be exact in whole cents. -/
def qmbCrossover (c : OfficeClaim) (status : MedicareStatus) : Decision := do
  let stateAllowed ← officeAllowed .fullQmb c
  if status != .assignedDeductibleMet then throw (.reviewMedicare status)
  let some pfs := Rules.PhysicianFee.iowa99213 c.placeOfService c.chargeCents
    | throw .unsupportedPlace
  if pfs.baseMedicareFifthsOfCent % 5 != 0 || pfs.standardCoinsuranceFifthsOfCent % 5 != 0 then
    throw .needRoundedMedicareAmounts
  let medicare := pfs.baseMedicareFifthsOfCent / 5
  let sharing := pfs.standardCoinsuranceFifthsOfCent / 5
  let state := Rules.Crossover.statePayment sharing stateAllowed medicare
  let total := medicare + state
  return ⟨c.chargeCents, stateAllowed, pfs.allowedCents, medicare, state, 0, total,
    c.chargeCents - total, sharing - state⟩

private def sample : OfficeClaim :=
  ⟨20250115, some 20250101, some 20250131, .medicaidOnly, some 17, 11, .yes, .yes, .yes, .yes, 10000⟩

example : medicaidPrimary sample = .ok ⟨10000, 4323, 0, 0, 4323, 0, 4323, 5677, 0⟩ := by rfl
example : medicaidPrimary { sample with chargeCents := 3000 } =
    .ok ⟨3000, 3000, 0, 0, 3000, 0, 3000, 0, 0⟩ := by rfl
example : qmbCrossover { sample with program := .fullQmb } .assignedDeductibleMet =
    .ok ⟨10000, 4323, 8340, 6672, 0, 0, 6672, 3328, 1668⟩ := by rfl
example : qmbCrossover { sample with program := .fullQmb, chargeCents := 5000 } .assignedDeductibleMet =
    .ok ⟨5000, 4323, 5000, 4000, 323, 0, 4323, 677, 677⟩ := by rfl
example : qmbCrossover { sample with program := .fullQmb, chargeCents := 4000 } .assignedDeductibleMet =
    .ok ⟨4000, 4000, 4000, 3200, 800, 0, 4000, 0, 0⟩ := by rfl
example : qmbCrossover { sample with program := .fullQmb, chargeCents := 5001 } .assignedDeductibleMet =
    .error .needRoundedMedicareAmounts := by rfl
example : medicaidPrimary { sample with necessaryVisit := .unknown } =
    .error (.reviewNecessity .unknown) := by rfl
example : medicaidPrimary { sample with program := .managed } = .error (.reviewProgram .managed) := by rfl
example : medicaidPrimary { sample with ageYears := some 21 } = .error .reviewCostSharing := by rfl
example : medicaidPrimary { sample with coverageFrom := some 20250116 } =
    .error .outsideEnrollmentInterval := by rfl
example : medicaidPrimary { sample with serviceDate := 20250122 } = .error .outsideReviewedServiceDates := by rfl
example : medicaidPrimary { sample with coverageThrough := some 20250230 } =
    .error .invalidEnrollmentInterval := by rfl

end Rules.MedicaidClaim
