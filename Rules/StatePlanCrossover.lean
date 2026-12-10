import Rules.Crossover
import Rules.SourceTime

namespace Rules.StatePlanCrossover

inductive Method where
  | connecticut | indianaBefore | indianaAfter | indiana4095 | michigan | wisconsinB | wisconsinA
  deriving DecidableEq, Repr

inductive Service where
  | physician | medicareOnly | hospitalDeductible | hospitalInpatient | nursingHome
  | fqhc4095 | rhc4095 | nonClinic4095
  deriving DecidableEq, Repr

structure Unit where
  claimId : String
  detail : String
  allowed : Nat
  medicare : Nat
  deductible : Nat
  coinsurance : Nat
  fee : Option Nat
  charge : Nat
  contractual : Nat
  otherPaid : Nat
  deriving Repr

def Unit.sharing (u : Unit) := u.deductible + u.coinsurance

structure Facts where
  claimId : String
  classOfService : Service
  plus : Bool
  stateProgramVerified : Bool
  ordinaryFactsVerified : Bool
  ctPhysicianFeeVerified : Bool
  memberFrom : Rules.SourceTime.EventDay
  memberThrough : Rules.SourceTime.EventDay
  membershipSeen : Rules.SourceTime.AccessDay
  adjudicationSeen : Rules.SourceTime.AccessDay
  remainingWaiverLiability : Nat
  observedPayment : Option Nat
  units : List Unit

structure Ledger where
  medicaid : Nat
  medicare : Nat
  other : Nat
  protectedResidual : Nat
  beneficiaryMedicareSharing : Nat
  waiverAppliedToPayment : Nat
  reportedExcess : Option Nat
  reportedShortfall : Option Nat
  ordinaryICNComparator : Option Nat
  deriving DecidableEq, Repr

def miPayment (remainingSharing fee billed medicare other contractual : Nat) : Nat :=
  min remainingSharing (min (fee - (medicare + other)) (billed - (medicare + other + contractual)))

/-- Spend only the remaining, separately verified pre-July waiver balance.
The result here is the Medicaid provider payment. -/
def inPayment (preJuly : Bool) (sharing fee medicare waiver : Nat) : Nat :=
  let base := Rules.Crossover.statePayment sharing fee medicare
  if preJuly then base - waiver else base

/-- Payment for this separately reviewed service subject to EOB 4095. -/
def corrected4095 (qualifyingClinic : Bool) (sharing : Nat) : Nat :=
  if qualifyingClinic then sharing else 0

private def requireFee (u : Unit) : Except String Nat :=
  u.fee.elim (.error "Verify the applicable same-unit state allowance.") .ok

private def single (units : List Unit) : Except String Unit :=
  match units with
  | [u] => pure u
  | _ => throw "This route requires one reviewed payment unit."

private def checkUnit (id : String) (u : Unit) : Bool :=
  !id.isEmpty && u.claimId == id && !u.detail.isEmpty && u.allowed > 0 &&
    u.allowed == u.medicare + u.sharing && u.charge ≥ u.allowed &&
    u.contractual ≤ u.charge && u.otherPaid ≤ u.sharing

private def civil (n : Nat) := Rules.Enrollment.validDate (n/10000) (n/100%100) (n%100)

def settle (method : Method) (service : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (c : Facts) : Except String Ledger := do
  let day := service.value
  let window := match method with
    | .indianaBefore => 20240601 ≤ day && day < 20240701
    | .indianaAfter => 20240701 ≤ day && day < 20240801
    | _ => 20261201 ≤ day && day < 20261210
  if !civil day || !civil cutoff.value || !window then throw "Outside the reviewed service-date interval."
  if cutoff.value < 20261209 || !civil c.membershipSeen.value || !civil c.adjudicationSeen.value ||
      c.membershipSeen.value > cutoff.value || c.adjudicationSeen.value > cutoff.value ||
      c.adjudicationSeen.value < day then throw "Source, membership or adjudication evidence unavailable at cutoff."
  if !c.ordinaryFactsVerified || !c.stateProgramVerified || !civil c.memberFrom.value ||
      !civil c.memberThrough.value || day < c.memberFrom.value || c.memberThrough.value < day then
    throw "Verify dated QMB eligibility, provider enrollment, primary assignment and the payer record."
  if c.units.isEmpty || !(c.units.all (checkUnit c.claimId)) ||
      (c.units.map Unit.detail).eraseDups.length != c.units.length then
    throw "Reconcile all unique details and payments to one claim identifier."
  let sharing := (c.units.map Unit.sharing).sum
  let medicare := (c.units.map Unit.medicare).sum
  let other := (c.units.map Unit.otherPaid).sum
  if c.remainingWaiverLiability > 0 && (!(method == .indianaBefore || method == .indianaAfter) || !c.plus) then
    throw "A separate waiver liability requires verified Indiana full-benefit waiver eligibility."
  let (due, waiver) ← match method with
    | .indianaBefore | .indianaAfter => do
      if c.classOfService != .physician || other != 0 || c.units.any (fun u => u.contractual != 0) then
        throw "Verify the complete ordinary professional ICN without additional payer adjustments."
      let fee := (← c.units.mapM requireFee).sum
      let ordinary := Rules.Crossover.statePayment sharing fee medicare
      if method == .indianaBefore && c.remainingWaiverLiability > 0 && ordinary < sharing then
        throw "Both the fee limit and pre-July waiver credit bind. Reconcile their order from the claim ledger."
      let p := inPayment (method == .indianaBefore) sharing fee medicare c.remainingWaiverLiability
      pure (p, ordinary - p)
    | .indiana4095 => do
      let u ← single c.units
      if c.plus || other != 0 || u.contractual != 0 then
        throw "The EOB 4095 repair covers QMB-only claims. Verify the payer and absence of other edits."
      match c.classOfService with
      | .fqhc4095 | .rhc4095 => pure (corrected4095 true sharing, 0)
      | .nonClinic4095 => pure (corrected4095 false sharing, 0)
      | _ => throw "Verify EOB 4095 on this non-surgical service and the furnishing provider class."
    | .connecticut => do
      let u ← single c.units
      if c.classOfService != .physician || !c.ctPhysicianFeeVerified || other != 0 || u.contractual != 0 then
        throw "Verify the applicable dual-eligible physician fee and an ordinary assigned line."
      pure (Rules.Crossover.statePayment sharing (← requireFee u) medicare, 0)
    | .michigan => do
      let u ← single c.units
      if c.classOfService != .physician then throw "Verify the ordinary Michigan professional fee-screen class."
      pure (miPayment (sharing - other) (← requireFee u) u.charge medicare other u.contractual, 0)
    | .wisconsinB => do
      let u ← single c.units
      if u.contractual != 0 then throw "A separate contractual adjustment requires review."
      match c.classOfService with
      | .physician | .medicareOnly =>
        if u.deductible != 0 then throw "This professional calculation covers coinsurance or copay only."
        let fee ← if c.classOfService == .medicareOnly then do
          if u.fee.isSome then throw "Confirm Medicare-only medical service and absence of a separate state rate."
          pure u.allowed
        else requireFee u
        pure ((min u.allowed fee) - (medicare + other), 0)
      | .hospitalDeductible =>
        if u.deductible == 0 || u.coinsurance != 0 || other != 0 then
          throw "Verify a Medicare-approved outpatient hospital detail with a deductible only."
        pure (u.deductible, 0)
      | _ => throw "Unreviewed Wisconsin Part B provider class."
    | .wisconsinA => do
      let u ← single c.units
      if u.contractual != 0 || other != 0 then throw "Additional hospital or nursing-home credits require review."
      match c.classOfService with
      | .hospitalInpatient => pure (Rules.Crossover.statePayment sharing (← requireFee u) medicare, 0)
      | .nursingHome => pure (sharing, 0)
      | _ => throw "Verify Part A inpatient hospital or Medicare-covered nursing-home claim."
  let comparator := if method == .indiana4095 then
      (c.units.head?.bind Unit.fee).map (fun fee => Rules.Crossover.statePayment sharing fee medicare)
    else none
  pure ⟨due, medicare, other, sharing - (due + other), 0, waiver,
    c.observedPayment.map (fun observed => observed - due),
    c.observedPayment.map (fun observed => due - observed), comparator⟩

theorem indiana_icn_differs_from_sum_of_detail_prices :
    inPayment false (2000+2000) (7000+10000) (8000+8000) 0 = 1000 ∧
    inPayment false 2000 7000 8000 0 + inPayment false 2000 10000 8000 0 = 2000 := by decide

theorem indiana_waiver_service_day_changes_payment :
    inPayment true 2000 10000 8000 500 = 1500 ∧
    inPayment false 2000 10000 8000 500 = 2000 := by decide

theorem indiana_4095_provider_changes_corrected_processing :
    corrected4095 true 2000 = 2000 ∧ corrected4095 false 2000 = 0 := by decide

theorem michigan_contractual_adjustment_limits_state_payment :
    miPayment 2000 11000 12000 8000 0 2800 = 1200 ∧
    miPayment 2000 11000 12000 8000 0 2000 = 2000 := by decide

theorem michigan_within_three_limits (sharing fee charge paid other adjustment : Nat) :
    miPayment sharing fee charge paid other adjustment ≤ sharing ∧
    miPayment sharing fee charge paid other adjustment ≤ fee - (paid + other) ∧
    miPayment sharing fee charge paid other adjustment ≤ charge - (paid + other + adjustment) := by
  exact ⟨Nat.min_le_left _ _, Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_left _ _),
    Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_right _ _)⟩

end Rules.StatePlanCrossover
