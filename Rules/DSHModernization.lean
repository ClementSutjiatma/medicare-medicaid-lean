import Rules.MedicaidDSH

namespace Rules.DSHModernization

open Rules.SourceTime

inductive Secondary where
  | medicare | liability | noFault | workersComp | groupHealthOnly | medicaidNotPayer
  deriving DecidableEq, Repr

def coveredSecondary : Secondary → Bool
  | .medicare | .liability | .noFault | .workersComp => true
  | .groupHealthOnly | .medicaidNotPayer => false

structure Pool where
  kind : Secondary
  cost : Nat
  medicaid : Nat
  medicareOrApplicablePlan : Nat
  deriving Repr

structure Ledger where
  primaryCost : Nat
  primaryMedicaid : Nat
  primaryMedicareOrApplicablePlan : Nat
  uninsuredCost : Nat
  uninsuredPayments : Nat
  section1011 : Nat
  dshPaid : Nat
  pools : List Pool

structure Limit where
  base : Int
  secondaryCosts : Nat
  secondaryReceipts : Nat
  included : Nat
  raw : Int
  cap : Nat
  room : Nat
  excess : Nat
  deriving Repr, DecidableEq

/-- The secondary shortfall test is across the hospital's eligible services for the entire year. -/
def modified (l : Ledger) : Limit :=
  let groups := l.pools.filter (fun p => coveredSecondary p.kind)
  let costs := (groups.map Pool.cost).sum
  let receipts := (groups.map (fun p => p.medicaid + p.medicareOrApplicablePlan)).sum
  let secondary := costs - receipts
  let base := (l.primaryCost : Int) - l.primaryMedicaid - l.primaryMedicareOrApplicablePlan +
    l.uninsuredCost - l.uninsuredPayments - l.section1011
  let raw := base + secondary
  let cap := raw.toNat
  ⟨base,costs,receipts,secondary,raw,cap,cap-l.dshPaid,l.dshPaid-cap⟩

def amendmentApplies (first : EventDay) : Bool := first.value ≥ 20260203

def priorYear (first : EventDay) : Bool := first.value ≥ 20221001 && first.value < 20260203

def assess (first last : EventDay) (cutoff : AccessDay) (record : Nat) (estimate prior verified : Bool)
    (ledger : Ledger) : Except String Limit := do
  if !Rules.MedicaidDSH.fullYear first.value last.value || !Rules.MedicaidDSH.valid cutoff.value ||
    !Rules.MedicaidDSH.valid record || record > cutoff.value || !verified then
    throw "Verify the exact state rate year, dated records and complete, unduplicated service populations."
  if prior then
    if !priorYear first || estimate then throw "The prior-year option requires a qualifying historic year and final actual data."
  else if !amendmentApplies first then throw "The amended mandatory method applies to rate years starting February 3, 2026 or later."
  if !estimate && record < last.value then throw "The actual whole-year calculation needs completed records through the rate-year end."
  return modified ledger

structure OptionFacts where
  assessment : Nat
  authorityRecord : Nat
  fullFederalAllotment : Nat
  alreadyChargedFederal : Nat
  requestedTotal : Nat
  verifiedFederalShare : Nat
  canUsePriorAuthority : Bool
  seeksModification : Bool
  approvalRequested : Option Nat
  deadline : Option Nat
  approved : Option Nat
  elected : Bool
  allFundingVerified : Bool

structure Increase where
  hospitalRoom : Nat
  unspentFederal : Nat
  fitsHospital : Bool
  fitsFederal : Bool
  authorizedIncrease : Nat
  federalUse : Nat
  deriving DecidableEq, Repr

/-- A caller supplies the verified federal charge for this exact requested increase without conflating
federal dollars and total hospital-payment dollars. Annual reporting follows an actual increase. -/
def priorIncrease (first last : EventDay) (cutoff : AccessDay) (l : Limit) (f : OptionFacts) :
    Except String Increase := do
  if !priorYear first || !Rules.MedicaidDSH.fullYear first.value last.value || f.assessment < 20260203 ||
      f.assessment < last.value || f.assessment > f.authorityRecord || f.authorityRecord > cutoff.value ||
      !f.elected || !f.allFundingVerified || f.alreadyChargedFederal ≥ f.fullFederalAllotment ||
      f.verifiedFederalShare > f.requestedTotal || f.verifiedFederalShare == 0 then
    throw "Verify the state election, completed prior rate year, unspent applicable federal allotment and matching charge."
  if f.seeksModification then
    let some request := f.approvalRequested | throw "Missing dated state request for approval of the retroactive change."
    let some deadline := f.deadline | throw "Verify the independent certified audit submission deadline for this state rate year."
    let some approved := f.approved | throw "The Secretary's approval of the retroactive modification is unresolved."
    if request < 20260203 || request > deadline || approved < request || approved > f.assessment || f.canUsePriorAuthority then
      throw "The requested modification needs a timely request, applicable CMS approval and an unambiguous route."
  else if !f.canUsePriorAuthority || f.approvalRequested.isSome || f.approved.isSome || f.deadline.isSome then
    throw "Verify existing state-plan authority permits this additional payment or resolve the change."
  let unspent := f.fullFederalAllotment-f.alreadyChargedFederal
  let fitsHospital := decide (f.requestedTotal ≤ l.room)
  let fitsFederal := decide (f.verifiedFederalShare ≤ unspent)
  let accepted := fitsHospital && fitsFederal
  return ⟨l.room,unspent,fitsHospital,fitsFederal,if accepted then f.requestedTotal else 0,
    if accepted then f.verifiedFederalShare else 0⟩

def priorProtection (first : EventDay) (alreadyPaid qualifiesPriorYear priorConsistent : Bool) : Option Bool :=
  if priorYear first && alreadyPaid && qualifiesPriorYear && priorConsistent then some true else none

theorem effective_start_boundary :
    priorYear ⟨20260202⟩ = true ∧ amendmentApplies ⟨20260202⟩ = false ∧ amendmentApplies ⟨20260203⟩ = true := by decide

theorem pool_then_apply_floor : (modified ⟨0,0,0,0,0,0,0,[⟨.medicare,100,0,10⟩,⟨.noFault,30,0,100⟩]⟩).included = 20 := by decide

theorem excluded_payer_types :
    coveredSecondary .groupHealthOnly = false ∧ coveredSecondary .medicaidNotPayer = false ∧ coveredSecondary .workersComp = true := by decide

theorem prior_state_protection : priorProtection ⟨20221001⟩ true true true = some true ∧
    priorProtection ⟨20260203⟩ true true true = none := by decide

end Rules.DSHModernization
