import Rules.SourceTime

namespace Rules.MedicaidDSH

open Rules.SourceTime

def valid (d : Nat) := Rules.Enrollment.validDate (d/10000) (d/100%100) (d%100)
private def nextDay (d : Nat) :=
  if valid (d+1) then d+1 else if d/100%100 == 12 then (d/10000+1)*10000+101 else (d/100+1)*100+1

def plusDays (d : Nat) : Nat → Nat
  | 0 => d
  | n+1 => nextDay (plusDays d n)

def fullYear (first last : Nat) := valid first && valid last && nextDay last == first+10000

/-- Distinct, reconciled hospital service populations, in cents. Medicaid revenues exclude DSH. -/
structure Ledger where
  primaryCost : Nat
  primaryRevenue : Nat
  secondaryCost : Nat
  secondaryMedicaidRevenue : Nat
  secondaryOtherRevenue : Nat
  uninsuredCost : Nat
  uninsuredReceipts : Nat
  section1011 : Nat
  dshPaid : Nat
  deriving Repr

structure Limit where
  primary : Int
  legacy : Int
  selected : Int
  cap : Nat
  excess : Nat
  room : Nat
  deriving Repr, DecidableEq

/-- Positive and negative Medicaid margins and the net uninsured amount are pooled before applying a zero floor. -/
def limit (rateStart : EventDay) (qualifies : Option Bool) (l : Ledger) : Except String Limit := do
  if rateStart.value ≥ 20260203 then
    throw "For rate years starting from February 3, 2026, apply Public Law 119-75 §6106."
  let uncompensated := (l.uninsuredCost : Int) - l.uninsuredReceipts - l.section1011
  let primary := (l.primaryCost : Int) - l.primaryRevenue + uncompensated
  let legacy := primary + l.secondaryCost - l.secondaryMedicaidRevenue - l.secondaryOtherRevenue
  let selected ← if rateStart.value < 20211001 then pure legacy else
    match qualifies with
    | some true => pure (max primary legacy)
    | some false => pure primary
    | none => throw "Verify this hospital's annual national exception status."
  let cap := selected.toNat
  return ⟨primary,legacy,selected,cap,l.dshPaid-cap,cap-l.dshPaid⟩

structure PublishedComparison where
  roundedFieldExcess : Nat
  publishedExcess : Nat
  workbookLessAuditCents : Int
  deriving Repr, DecidableEq

/-- Preserve both independently published whole-dollar amounts and the companion workbook cents. -/
def comparePublished (paid : Nat) (raw variance workbookCents : Int) : PublishedComparison :=
  ⟨paid - raw.toNat, (-variance).toNat, workbookCents - 100*raw⟩

/-- A whole-hospital limit requires a reconciled ledger for this exact completed rate year. -/
def assess (first last : EventDay) (cutoff : AccessDay) (record : Nat) (reconciled : Bool)
    (qualifies : Option Bool) (l : Ledger) : Except String Limit := do
  if !fullYear first.value last.value || first.value < 20171001 || last.value ≥ 20271001 ||
      !valid cutoff.value || !valid record || record < last.value || record > cutoff.value || !reconciled then
    throw "Verify the complete supported twelve-month rate year and dated, reconciled cost and revenue records."
  limit first qualifies l

inductive Coverage where
  | noOtherLiablePayer | excessOfBenefitLimit | uncoveredService | ihsNeitherDirectNorAuthorized
  | covered | adminDenial | patientCostSharing | secureCustody | ihsDirectOrAuthorized | unknown
  deriving DecidableEq

/-- 42 CFR 447.295(b)–(c). Inputs describe the entire specific hospital service, once. -/
def uninsured (c : Coverage) : Option Bool :=
  match c with
  | .noOtherLiablePayer | .excessOfBenefitLimit | .uncoveredService | .ihsNeitherDirectNorAuthorized => some true
  | .covered | .adminDenial | .patientCostSharing | .secureCustody | .ihsDirectOrAuthorized => some false
  | .unknown => none

structure AuditEvidence where
  completed : Option Nat
  submitted : Option Nat
  writtenNoticeWithAmount : Option Nat
  initialProviderAcknowledgment : Option Nat
  formalRecoupmentWithoutNotice : Option Nat
  allTriggersReviewed : Bool
  approvedRedistribution : Bool

structure AuditClock where
  completionDue : Nat
  submissionDue : Option Nat
  discovered : Option Nat
  recoveryPeriodAnniversary : Option Nat
  redistributionAnniversary : Option Nat
  deriving Repr, DecidableEq

private def anniversary (years d : Nat) : Option Nat := do
  let candidate := d + years*10000
  if valid candidate then some candidate else none

/-- Ordinary nonfraud, nonexception federal-fiscal-year audit and federal reporting clocks.
The clock starts with the earliest documented qualifying event, including filing with CMS. -/
def clocks (yearEnd observation : EventDay) (cutoff : AccessDay) (known : Nat) (e : AuditEvidence) :
    Except String AuditClock := do
  let last := yearEnd.value
  let action := observation.value
  if !valid last || last%10000 != 930 || last < 20210930 || !valid action || action < 20240423 ||
      action < last || !valid known || known < action || !valid cutoff.value || known > cutoff.value then
    throw "Verify the September 30 rate year and ordinary audit record as of the observation date."
  let triggers := [e.submitted, e.writtenNoticeWithAmount, e.initialProviderAcknowledgment, e.formalRecoupmentWithoutNotice].reduceOption
  if (([e.completed].reduceOption ++ triggers).any fun d => !valid d || d < last || d > action) then
    throw "Supply only dated events verified through the observation."
  if (e.submitted.any fun d => e.completed.any (fun c => d < c)) then
    throw "The independent audit filing cannot precede its completion."
  if triggers.any (fun d => d < 20240423) then throw "A pre-effective discovery event requires the former edition."
  let discovery := if e.allTriggersReviewed then triggers.min? else none
  return ⟨last+30000, e.completed.map (fun d => plusDays d 90), discovery,
    discovery.bind (anniversary 1), if e.approvedRedistribution then discovery.bind (anniversary 2) else none⟩

/-- Classification belongs to the state plan rate year beginning on or after the statutory boundary. -/
theorem transition_uses_start : (limit ⟨20210701⟩ none ⟨100,0,20,0,0,0,0,0,0⟩).toOption.map Limit.cap = some 120 ∧
    (limit ⟨20211001⟩ (some false) ⟨100,0,20,0,0,0,0,0,0⟩).toOption.map Limit.cap = some 100 := by decide

theorem qualifying_hospital_uses_higher : (limit ⟨20211001⟩ (some true) ⟨100,0,10,0,30,0,0,0,0⟩).toOption.map Limit.cap = some 100 ∧
    (limit ⟨20211001⟩ (some true) ⟨100,0,30,0,10,0,0,0,0⟩).toOption.map Limit.cap = some 120 := by decide

theorem negative_ucc_caps_excess_at_paid (paid : Nat) (raw variance workbookCents : Int)
    (h : raw ≤ 0) : (comparePublished paid raw variance workbookCents).roundedFieldExcess = paid := by
  simp [comparePublished, Int.toNat_of_nonpos h]

theorem uncovered_service_differs_from_denial :
    uninsured .excessOfBenefitLimit = some true ∧ uninsured .adminDenial = some false := by decide

set_option maxRecDepth 8192 in
set_option maxHeartbeats 2000000 in
theorem september_completion_report_deadline : plusDays 20250930 90 = 20251229 := by decide

end Rules.MedicaidDSH
