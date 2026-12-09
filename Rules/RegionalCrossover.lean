import Rules.EasternCrossover

namespace Rules.RegionalCrossover

inductive Route where
  | arkansas | arkansas2013 | arkansas2014 | maryland | montana | utah | virginia
  deriving Repr, DecidableEq

inductive Service where
  | physician | hospitalOutpatient | facilityDialysis | marylandListed | medicareOnly
  | utahUnpriced | utahNursingMissingCodes
  deriving Repr, DecidableEq

structure Claim where
  coveredFrom : Nat
  coveredThrough : Nat
  recordDay : Nat
  verified : Bool
  service : Service
  allowed : Nat
  deductible : Nat
  coinsurance : Nat
  credited : Nat
  cash : Nat
  otherPaid : Nat
  rate : Option Nat
  deriving Repr

structure Result where
  stateCents : Nat
  beneficiaryCents : Nat
  providerCash : Nat
  protectedRemainder : Nat
  deriving Repr, DecidableEq

def window : Route → Nat × Nat
  | .arkansas2013 => (20130701, 20130801)
  | .arkansas2014 => (20141001, 20141101)
  | _ => (20261201, 20261210)

private def civil (n : Nat) : Bool :=
  Rules.Enrollment.validDate (n / 10000) (n / 100 % 100) (n % 100)

private def capped (sharing prior : Nat) (rate : Option Nat) : Except String Nat := do
  let some fee := rate | throw "Verify the state allowance for this service."
  if fee == 0 then throw "A zero fee requires separate coverage and payment review."
  pure (Rules.Crossover.statePayment sharing fee prior)

/-- One ordinary covered assigned line or the expressly marked whole Utah facility claim.
Amounts exclude nominal state charges, spenddown and unmodeled payer adjustments. -/
def settle (route : Route) (event : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (c : Claim) : Except String Result := do
  let (first, stop) := window route
  if !civil event.value || event.value < first || event.value ≥ stop then throw "Outside the reviewed service interval."
  if !civil cutoff.value || !civil c.recordDay || c.recordDay < event.value || cutoff.value < c.recordDay then
    throw "Verify a dated claim record available by the reviewer cutoff."
  if !c.verified || !civil c.coveredFrom || !civil c.coveredThrough ||
      c.coveredFrom > event.value || c.coveredThrough < event.value then
    throw "Verify the state, QMB-plus enrollment and all claim scope conditions."
  let sharing := c.deductible + c.coinsurance
  if c.allowed == 0 || c.credited + sharing != c.allowed || c.cash > c.credited || c.otherPaid > sharing then
    throw "Reconcile the adjudicated Medicare amounts and other payer cash."
  if c.otherPaid > 0 && !(route == .utah || (route == .montana && c.service == .facilityDialysis)) then
    throw "The supplied other insurance requires a different method."
  let remaining := sharing - c.otherPaid
  let prior := c.credited + c.otherPaid
  let due ← match route, c.service with
    | .arkansas2013, .hospitalOutpatient => capped remaining prior c.rate
    | .arkansas2014, .hospitalOutpatient | .arkansas, .physician | .arkansas, .hospitalOutpatient
    | .maryland, .marylandListed | .montana, .hospitalOutpatient | .montana, .facilityDialysis => pure remaining
    | .maryland, .physician => do
      if c.deductible > 0 && c.coinsurance > 0 then
        throw "Verify how the payer allocated the fee room on a mixed deductible and coinsurance line."
      if c.coinsurance == 0 then pure c.deductible else capped remaining prior c.rate
    | .montana, .physician | .utah, .physician | .virginia, .physician => capped remaining prior c.rate
    | .virginia, .medicareOnly => do
      if c.rate.isSome then throw "Verify that the service has no applicable state-plan rate."
      pure remaining
    | .utah, .utahUnpriced | .utah, .utahNursingMissingCodes => do
      if c.rate.isSome then throw "Verify the applicable Utah fallback and comparison price."
      Rules.EasternCrossover.atEightyPercent c.allowed prior remaining
    | _, _ => throw "Unreviewed jurisdiction, service class or period."
  return ⟨due,0,c.cash + c.otherPaid + due,remaining - due⟩

/-- The Utah special method converts Medicare anesthesia units and rounds up to a
whole state unit. A fee still requires the applicable Medicaid anesthesia pricing facts. -/
def utahAnesthesiaUnits (numerator denominator : Nat) : Option Nat :=
  if numerator == 0 || denominator == 0 then none
  else some ((5 * numerator + 4 * denominator - 1) / (4 * denominator))

def convertUtah (service : Rules.SourceTime.EventDay) (cutoff : Rules.SourceTime.AccessDay)
    (recordDay numerator denominator : Nat) (verified : Bool) : Except String Nat := do
  if !verified || !civil service.value || service.value < 20261201 || service.value ≥ 20261210 ||
     !civil cutoff.value || !civil recordDay || recordDay < service.value || cutoff.value < recordDay then
    throw "Verify service, available record and the reviewed Utah anesthesia scope."
  let some units := utahAnesthesiaUnits numerator denominator | throw "Supply positive Medicare anesthesia units as an exact fraction."
  pure units

private def line (y : Nat) (service : Service) : Claim :=
  ⟨y*10000+101,y*10000+1231,20261209,true,service,10000,0,2000,8000,8000,0,some 9000⟩

theorem arkansas_part_b_hospital_reversion :
    (settle .arkansas2013 ⟨20130715⟩ ⟨20261209⟩ (line 2013 .hospitalOutpatient)).toOption =
      some ⟨1000,0,9000,1000⟩ ∧
    (settle .arkansas2014 ⟨20141015⟩ ⟨20261209⟩ (line 2014 .hospitalOutpatient)).toOption =
      some ⟨2000,0,10000,0⟩ := by decide +kernel

theorem maryland_deductible_survives_no_fee_room :
    (settle .maryland ⟨20261204⟩ ⟨20261209⟩ {(line 2026 .physician) with
      deductible := 2000, coinsurance := 0, rate := some 8000}).toOption = some ⟨2000,0,10000,0⟩ := by decide +kernel

theorem montana_published_dialysis_example :
    (settle .montana ⟨20261204⟩ ⟨20261209⟩ {(line 2026 .facilityDialysis) with
      allowed := 51000, deductible := 18500, coinsurance := 6500, credited := 26000,
      cash := 26000, otherPaid := 22500, rate := none}).toOption = some ⟨2500,0,51000,0⟩ := by decide +kernel

theorem utah_and_virginia_fallbacks :
    let c := {(line 2026 .utahUnpriced) with
      deductible := 2000, coinsurance := 1600,
      credited := 6400, cash := 6400, rate := none}
    (settle .utah ⟨20261204⟩ ⟨20261209⟩ c).toOption = some ⟨1600,0,8000,2000⟩ ∧
    (settle .virginia ⟨20261204⟩ ⟨20261209⟩ {c with service := .medicareOnly}).toOption =
      some ⟨3600,0,10000,0⟩ := by decide +kernel

theorem utah_four_and_five_medicare_units : utahAnesthesiaUnits 4 1 = some 5 ∧ utahAnesthesiaUnits 5 1 = some 7 ∧ utahAnesthesiaUnits 3 2 = some 2 := by decide +kernel

end Rules.RegionalCrossover
