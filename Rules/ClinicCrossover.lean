import Rules.SourceTime
import Rules.Crossover

namespace Rules.ClinicCrossover

inductive Route where | wyoming | hawaii | districtB | districtA | missouri | louisiana2009
  deriving DecidableEq, Repr

inductive Service where
  | physician | outpatientHospital | dmhPublicHospital | healthCenter | offsiteHealthCenter
  | medicareOnly | drug | medicareOnlyDrug | districtDRG | districtPerDiem | bundledSupplies | pharmacyDrug
  deriving DecidableEq, Repr

structure Claim where
  coverageFrom : Nat
  coverageThrough : Nat
  recordDay : Nat
  verified : Bool
  kind : Service
  allowed : Nat
  deductible : Nat
  coinsurance : Nat
  credited : Nat
  cash : Nat
  stateRate : Option Nat
  medicareDRG : Option Nat

structure Ledger where
  medicaid : Nat
  beneficiary : Nat
  providerCash : Nat
  protectedSharing : Nat
  /-- Exact approved-plan comparator for the Wyoming historical reconstruction. -/
  wyPlanAmount : Option Nat
  deriving DecidableEq, Repr

private def civil (day : Nat) := Rules.Enrollment.validDate (day / 10000) (day / 100 % 100) (day % 100)

private def positive (rate : Option Nat) : Except String Nat := do
  let some n := rate | throw "Supply the verified rate applicable to the service and payment unit."
  if n == 0 then throw "The scoped route requires a verified positive rate."
  return n

private def wyoming (processed : Nat) (c : Claim) : Except String (Nat × Option Nat) := do
  let sharing := c.deductible + c.coinsurance
  let capped (rate : Nat) := Rules.Crossover.statePayment sharing rate c.credited
  let plan ← match c.kind with
    | .healthCenter | .drug => pure (capped (← positive c.stateRate))
    | .medicareOnly | .medicareOnlyDrug => do
      if c.stateRate.isSome then throw "Confirm a Medicare-only FQHC line without a state plan fee."
      if c.allowed % 2 != 0 && 2*c.credited < c.allowed && c.allowed < 2*(c.credited+sharing) then
        throw "A binding half-cent requires state rounding authority."
      pure (capped (c.allowed / 2))
    | _ => throw "Select an eligible Original Part B FQHC line."
  let paid := if processed < 20200301 then sharing
    else if plan == 0 && sharing > 0 && (c.kind == .drug || c.kind == .medicareOnlyDrug) then 1 else plan
  if processed ≥ 20200301 && sharing == 0 && (c.kind == .drug || c.kind == .medicareOnlyDrug) then
    throw "Verify the one-cent handling of a line with no Medicare cost sharing."
  return (paid,some plan)

private def missouri (c : Claim) (sharing : Nat) : Except String Nat := do
  if c.kind == .dmhPublicHospital then return sharing
  if c.kind != .outpatientHospital then throw "Verify whether this is an approved hospital outpatient service."
  let fee ← positive c.stateRate
  if (3*c.deductible) % 4 != 0 || (3*c.coinsurance) % 4 != 0 then
    throw "A fractional component requires the agency's rounding rule."
  let operational := 3*sharing / 4
  if c.cash + operational < fee then
    throw "The manual's 75% calculation falls below the approved plan's combined-payment floor. Verify settlement or supplementary payment before pricing."
  return operational

/-- The Wyoming notice describes an interim processing result alongside a distinct approved formula.
Other branches require verified provider and service classification, a reconciled assigned remittance,
no other payer, no nominal Medicaid copay, and amounts already stated in the relevant payment unit. -/
def settle (route : Route) (service processing : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (c : Claim) : Except String Ledger := do
  let day := service.value
  let process := processing.value
  if !civil day || !civil process || process < day then throw "Verify separate service and processing dates."
  let inScope := match route with
    | .wyoming => 20200201 ≤ day && day ≤ 20200302 && 20200227 ≤ process && process ≤ 20200302
    | .louisiana2009 => 20090501 ≤ day && process < 20090601
    | _ => 20261201 ≤ day && process < 20261210
  if !inScope then throw "Outside the reviewed service or processing period."
  if !civil cutoff.value || !civil c.recordDay || c.recordDay < process || cutoff.value < c.recordDay then
    throw "Supply a dated adjudication record accessible by the review cutoff."
  if !c.verified || !civil c.coverageFrom || !civil c.coverageThrough || c.coverageFrom > day || day > c.coverageThrough then
    throw "Verify QMB-plus coverage, provider, claim class, payment unit, and scope facts."
  let sharing := c.deductible + c.coinsurance
  if c.allowed == 0 || sharing + c.credited != c.allowed || c.cash > c.credited then
    throw "Reconcile Medicare allowance, cost sharing, credited amount and actual cash."
  if c.cash != c.credited then throw "This reconstruction requires actual and credited Medicare payment to agree. Verify other adjustments separately."
  if route != .districtA && c.medicareDRG.isSome then throw "The Medicare DRG rate applies only to the District Part A coinsurance calculation."
  let capped := fun (rate : Nat) => Rules.Crossover.statePayment sharing rate c.credited
  let (amount,plan) ← match route with
    | .wyoming => wyoming process c
    | .hawaii => do
      let payment ← match c.kind with
        | .physician => pure sharing
        | .healthCenter | .offsiteHealthCenter | .outpatientHospital => pure (capped (← positive c.stateRate))
        | _ => throw "Verify a hospital, FQHC or independent nonhospital office claim."
      pure (payment,none)
    | .districtB => do
      let payment ← match c.kind with
        | .physician => pure (capped (← positive c.stateRate))
        | .medicareOnly => do
          if c.stateRate.isSome then throw "Verify Medicare-only service and the absence of a special District rate."
          pure sharing
        | _ => throw "Verify the applicable District Part B method."
      pure (payment,none)
    | .districtA => do
      if c.deductible != 0 || (c.kind != .districtDRG && c.kind != .districtPerDiem) then
        throw "This route prices a separately identified Part A coinsurance payment unit only."
      pure (min sharing (min (← positive c.stateRate) (← positive c.medicareDRG)),none)
    | .missouri => pure (← missouri c sharing,none)
    | .louisiana2009 => do
      match c.kind with
      | .bundledSupplies => pure (0,none)
      | .pharmacyDrug => do
        if (← positive c.stateRate) < c.allowed then throw "Verify the applicable Louisiana amount where the state ceiling binds."
        pure (sharing,none)
      | _ => throw "Verify a covered Part B pharmacy drug or diabetic supplies included in the nursing facility per diem."
  return ⟨amount,0,c.cash + amount,sharing - amount,plan⟩

private def sampleLine (year : Nat) (kind : Service) : Claim :=
  ⟨year*10000+101,year*10000+1231,20261209,true,kind,10000,0,2000,8000,8000,some 9000,none⟩

private def wyExample : Claim :=
  { (sampleLine 2020 .healthCenter) with
    allowed := 34000, deductible := 17500, coinsurance := 13500, credited := 3000, cash := 3000, stateRate := some 29555 }

theorem wyoming_same_service_different_processing :
    (settle .wyoming ⟨20200220⟩ ⟨20200228⟩ ⟨20261209⟩ wyExample).toOption = some ⟨31000,0,34000,0,some 26555⟩ ∧
    (settle .wyoming ⟨20200220⟩ ⟨20200301⟩ ⟨20261209⟩ wyExample).toOption = some ⟨26555,0,29555,4445,some 26555⟩ := by decide +kernel

theorem wyoming_penny_for_qualifying_zero_line : (settle .wyoming ⟨20200220⟩ ⟨20200301⟩ ⟨20261209⟩
    {(sampleLine 2020 .drug) with stateRate := some 8000}).toOption = some ⟨1,0,8001,1999,some 0⟩ := by decide +kernel

theorem missouri_hospital_class_changes_payment :
    (settle .missouri ⟨20261203⟩ ⟨20261204⟩ ⟨20261209⟩ (sampleLine 2026 .dmhPublicHospital)).toOption = some ⟨2000,0,10000,0,none⟩ ∧
    (settle .missouri ⟨20261203⟩ ⟨20261204⟩ ⟨20261209⟩ (sampleLine 2026 .outpatientHospital)).toOption = some ⟨1500,0,9500,500,none⟩ := by decide +kernel

theorem district_part_a_medicare_drg_binds : (settle .districtA ⟨20261203⟩ ⟨20261204⟩ ⟨20261209⟩
    {(sampleLine 2026 .districtDRG) with medicareDRG := some 1000}).toOption = some ⟨1000,0,9000,1000,none⟩ := by decide +kernel

theorem hawaii_site_changes_payment :
    (settle .hawaii ⟨20261203⟩ ⟨20261204⟩ ⟨20261209⟩ (sampleLine 2026 .physician)).toOption = some ⟨2000,0,10000,0,none⟩ ∧
    (settle .hawaii ⟨20261203⟩ ⟨20261204⟩ ⟨20261209⟩ (sampleLine 2026 .offsiteHealthCenter)).toOption = some ⟨1000,0,9000,1000,none⟩ := by decide +kernel

theorem louisiana_prevents_second_payment_for_bundled_supplies :
    (settle .louisiana2009 ⟨20090502⟩ ⟨20090505⟩ ⟨20261209⟩ (sampleLine 2009 .bundledSupplies)).toOption =
      some ⟨0,0,8000,2000,none⟩ := by decide +kernel

end Rules.ClinicCrossover
