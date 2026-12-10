import Rules.SourceTime

namespace Rules.PreventableConditions

inductive Event where | procedure | bodyPart | patient | other | unknown deriving DecidableEq, Repr
inductive ExceptionFact where | none | qualifyingEmergency | qualifyingChange | unknown deriving DecidableEq
inductive Classification where | established | other | unresolved deriving DecidableEq, Repr
inductive Line where
  | procedure | operatingRoom | relatedSameStay | correctProcedure | unrelated | afterDischarge | unknown
  deriving DecidableEq
inductive Medicare where | zeroUnderNcd | assessOrdinaryCoverage | review deriving DecidableEq, Repr

/-- A wrong-patient case additionally requires a procedure intended for a
different patient who was not the recipient, and not needed by the recipient.
The named exceptions occur in the wrong-procedure and wrong-body-part NCDs. -/
def classify (event : Event) (invasive consentMismatch notNeeded : Option Bool)
    (exceptionFact : ExceptionFact) : Classification := Id.run do
  if event == .other || invasive == some false || consentMismatch == some false then return .other
  if event == .unknown || invasive.isNone || consentMismatch.isNone then return .unresolved
  if event == .patient then
    return match notNeeded with | some true => .established | some false => .other | none => .unresolved
  return match exceptionFact with
    | .none => .established | .unknown => .unresolved | _ => .other

def medicare (event : Classification) (line : Line) : Medicare :=
  match event, line with
  | .unresolved, _ | _, .unknown => .review
  | .other, _ => .assessOrdinaryCoverage
  | .established, .procedure | .established, .operatingRoom | .established, .relatedSameStay => .zeroUnderNcd
  | .established, _ => .assessOrdinaryCoverage

inductive Condition where
  | wrongProcedure | wrongPart | wrongPatient | hospitalAcquired | otherListed | other | unknown
  deriving DecidableEq
inductive MedicaidScope where
  | providerPreexisting | outsideClass | requiredClassAbsentFromPlan | qualifying | incomplete deriving DecidableEq, Repr

/-- 42 CFR 447.26(b),(c). The DVT/PE exclusion is narrowly tied to pediatric
or obstetric knee or hip replacement. All other state-designated OPPCs need
the state's literature review, negative consequence and auditability. -/
def medicaidScope (condition : Condition) (beforeProvider inpatient listed selectedHac
    pediatricObstetricJointDvt stateCriteria : Option Bool) : MedicaidScope := Id.run do
  if beforeProvider == some true then return .providerPreexisting
  if condition == .other then return .outsideClass
  let mandatory := match condition with
    | .wrongProcedure | .wrongPart | .wrongPatient => some true
    | .hospitalAcquired => do
        let setting ← inpatient
        let selected ← selectedHac
        let excluded ← pediatricObstetricJointDvt
        return setting && selected && !excluded
    | _ => none
  if listed == some false && mandatory == some true then return .requiredClassAbsentFromPlan
  let conditions := match condition with
    | .hospitalAcquired => [inpatient, selectedHac, pediatricObstetricJointDvt.map (!·), listed]
    | .otherListed => [listed, stateCriteria]
    | .wrongProcedure | .wrongPart | .wrongPatient => [listed]
    | _ => [none]
  if condition == .hospitalAcquired && listed == some false && mandatory.isNone then return .incomplete
  if conditions.contains (some false) then return .outsideClass
  if beforeProvider.isNone || conditions.contains none then return .incomplete
  return .qualifying

inductive Florida where
  | unchanged (ordinary : Nat)
  | excludeRelated (remaining excluded : Nat)
  | review deriving DecidableEq, Repr

/-- FL 12-017 Appendix D. The reference is the verified comparable payment
without the condition. An isolated amount larger than the observed increase
requires reconciliation. The entire gross claim is not presumed recoverable. -/
def florida (scope : MedicaidScope) (ordinary : Nat) (withoutPpc direct : Option Nat) : Florida := Id.run do
  if scope == .providerPreexisting || scope == .outsideClass then return .unchanged ordinary
  if scope != .qualifying then return .review
  let some unaffected := withoutPpc | return .review
  if ordinary ≤ unaffected then return .unchanged ordinary
  let some isolated := direct | return .review
  if isolated > ordinary - unaffected then return .review
  return .excludeRelated (ordinary-isolated) isolated

/-- Only the explicit Florida claim-selection criteria. A negative result
establishes nothing about a claim's eligibility or final payment. -/
def floridaListedForReview (poa : String) : Bool := poa == "Y" || poa == "U"

theorem postdischarge_treatment_has_ordinary_review :
    medicare .established .relatedSameStay = .zeroUnderNcd ∧
    medicare .established .afterDischarge = .assessOrdinaryCoverage := by decide

theorem preexisting_never_reduces_this_provider (amount : Nat) (without direct : Option Nat) :
    florida .providerPreexisting amount without direct = .unchanged amount := by rfl

theorem review_flag_is_separate_from_payment :
    floridaListedForReview "Y" = true ∧ florida .providerPreexisting 15000 (some 10000) (some 3000) = .unchanged 15000 ∧
    floridaListedForReview "N" = false ∧ florida .qualifying 15000 (some 10000) (some 3000) = .excludeRelated 12000 3000 := by decide

end Rules.PreventableConditions
