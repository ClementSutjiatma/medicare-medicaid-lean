import Rules.Crossover
import Rules.SourceTime

namespace Rules.EasternCrossover

inductive Route where
  | il | pa | nj | ma | maJanuary2024
  deriving Repr, DecidableEq
inductive Kind where
  | professional | uncovered | groundAmbulance | listedPharmacyOrDME
  deriving Repr, DecidableEq
inductive Basis where
  | stateCeiling | eightyPercentMedicare | fullCostSharing
  deriving Repr, DecidableEq

structure Claim where
  coveredFrom : Nat
  coveredThrough : Nat
  recordDay : Nat
  verified : Bool
  kind : Kind
  allowed : Nat
  deductible : Nat
  coinsurance : Nat
  credited : Nat
  cash : Nat
  otherPaid : Nat
  rate : Option Nat
  deriving Repr

structure Ledger where
  basis : Basis
  stateCents : Nat
  beneficiaryCents : Nat
  providerCash : Nat
  protectedRemainder : Nat
  deriving Repr, DecidableEq

private def validDay (n : Nat) : Bool :=
  Rules.Enrollment.validDate (n / 10000) (n / 100 % 100) (n % 100)

/-- Illinois and Pennsylvania establish a comparison rate for Medicare-only services.
A binding fractional cent needs a rounding rule. Exact zero and full payments survive
a fractional comparison ceiling outside the cost-sharing interval. -/
def atEightyPercent (allowed credited sharing : Nat) : Except String Nat := do
  let numerator := 4 * allowed
  if numerator > 5 * credited && numerator < 5 * (credited + sharing) && numerator % 5 != 0 then
    throw "Binding 80% ceiling falls between cents. Verify the state rounding rule."
  return Rules.Crossover.statePayment sharing (numerator / 5) credited

/-- One assigned covered service for a full-benefit QMB in the applicable state's
Medicaid FFS program, or an expressly verified Medicare-only service where admitted.
The QMB is protected from collection of unpaid Medicare cost sharing. -/
def settle (route : Route) (service : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (c : Claim) : Except String Ledger := do
  let (first, last) := if route == .maJanuary2024 then (20240101, 20240201) else (20261201, 20261210)
  if !validDay service.value || service.value < first || service.value ≥ last then throw "Outside the reviewed service interval."
  if !validDay cutoff.value || !validDay c.recordDay || c.recordDay < service.value || cutoff.value < c.recordDay then
    throw "A dated, available claim record is required."
  if !validDay c.coveredFrom || !validDay c.coveredThrough || c.coveredFrom > service.value ||
      service.value > c.coveredThrough || !c.verified then throw "Verify QMB-plus enrollment and all ordinary claim facts."
  let sharing := c.deductible + c.coinsurance
  if c.allowed == 0 || sharing + c.credited != c.allowed || c.cash > c.credited || c.otherPaid > sharing then
    throw "Reconcile Medicare allowed, credited and cash amounts with the remaining deductible, coinsurance and other insurance."
  if c.otherPaid > 0 && !(route == .nj && c.kind == .professional) then
    throw "Only the reviewed New Jersey ordinary professional route accepts another insurer."
  let prior := c.credited + c.otherPaid
  let remaining := sharing - c.otherPaid
  let (basis, due) ← match route, c.kind with
    | .il, .uncovered | .pa, .uncovered => do
      if c.rate.isSome then throw "Verify that the service is outside the state plan and has no separate payable fee or exception."
      pure (Basis.eightyPercentMedicare, ← atEightyPercent c.allowed c.credited sharing)
    | .ma, .groundAmbulance | .maJanuary2024, .groundAmbulance | .nj, .groundAmbulance
    | .il, .listedPharmacyOrDME => pure (Basis.fullCostSharing, sharing)
    | .il, .professional | .pa, .professional | .nj, .professional | .ma, .professional => do
      let some fee := c.rate | throw "Verify the applicable state rate for the identical service."
      if fee == 0 then throw "A zero rate requires separate eligibility and pricing review."
      pure (Basis.stateCeiling, Rules.Crossover.statePayment remaining fee prior)
    | _, _ => throw "This benefit, state, service class and period require a different method."
  return ⟨basis,due,0,c.cash + c.otherPaid + due,remaining - due⟩

private def sample (kind : Kind) : Claim :=
  ⟨20260101,20261231,20261209,true,kind,10000,2000,1600,6400,6400,0,none⟩

theorem uncovered_service_uses_eighty_percent :
    (settle .pa ⟨20261204⟩ ⟨20261209⟩ (sample .uncovered)).toOption =
      some ⟨.eightyPercentMedicare,1600,0,8000,2000⟩ ∧
    (settle .il ⟨20261204⟩ ⟨20261209⟩ (sample .uncovered)).toOption =
      some ⟨.eightyPercentMedicare,1600,0,8000,2000⟩ := by decide +kernel

theorem nj_insurer_limits_remaining_share :
    (settle .nj ⟨20261204⟩ ⟨20261209⟩ {(sample .professional) with
      rate := some 9500, otherPaid := 600, cash := 6300}).toOption =
      some ⟨.stateCeiling,2500,0,9400,500⟩ := by decide +kernel

theorem ma_january_transport_and_cutoff :
    let c := {(sample .groundAmbulance) with
      coveredFrom := 20240101, coveredThrough := 20240131,
      recordDay := 20240205}
    (settle .maJanuary2024 ⟨20240112⟩ ⟨20261209⟩ c).toOption = some ⟨.fullCostSharing,3600,0,10000,0⟩ ∧
    (settle .maJanuary2024 ⟨20240112⟩ ⟨20240115⟩ c).toOption = none := by decide +kernel

/-- Illinois describes an incorrect prior-payment field. A worked line reproduces the
difference if the Medicare allowance is substituted for Medicare paid in the cap. -/
theorem illinois_allowed_in_paid_field_witness :
    Rules.Crossover.statePayment 2000 9500 8000 = 1500 ∧
    Rules.Crossover.statePayment 2000 9500 10000 = 0 := by decide +kernel

end Rules.EasternCrossover
