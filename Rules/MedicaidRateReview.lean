import Std

namespace Rules.MedicaidRateReview

/-- Ownership/operation categories in 42 CFR 447.272(a), October 1, 2024 edition. -/
inductive Ownership where
  | state | nonStateGovernment | privateFacility
  deriving BEq, DecidableEq, Repr

inductive Evidence where
  | yes | no | unknown
  deriving BEq, DecidableEq, Repr

/-- One hospital's totals in one state's inpatient demonstration period. Classify
payments under the approved plan before entry. The non-DSH amount includes all
ordinary and supplemental payments subject to the general limit. -/
structure Hospital where
  id : String
  ownership : Option Ownership
  facilityException : Evidence  -- §447.272(c)(1) applies to the facility
  ordinaryAndSupplemental : Option Nat
  qualifyingDshAdjustment : Nat -- independently classified §447.272(c)(2) amount
  deriving Repr

structure GroupTotals where
  includedFacilities : Nat := 0
  exemptFacilities : Nat := 0
  subjectPayments : Nat := 0
  excludedDsh : Nat := 0
  deriving Repr, DecidableEq, Inhabited

inductive UplResult where
  | unresolved (reason : String)
  | noMatchingFacilities
  | allMatchingFacilitiesExempt (count : Nat)
  | withinLimit (group : GroupTotals) (limit remaining : Nat)
  | aboveLimit (group : GroupTotals) (limit excess : Nat)
  deriving Repr, DecidableEq

private def includeHospital (classOfInterest : Ownership) (group : GroupTotals)
    (hospital : Hospital) : Except String GroupTotals := do
  let some owner := hospital.ownership | throw "ownership classification needed"
  if owner != classOfInterest then return group
  match hospital.facilityException with
  | .unknown => throw "IHS or tribal facility exception status needed"
  | .yes => return {group with exemptFacilities := group.exemptFacilities + 1}
  | .no =>
    let some amount := hospital.ordinaryAndSupplemental | throw "in-scope payment amount needed"
    return {group with
      includedFacilities := group.includedFacilities + 1
      subjectPayments := group.subjectPayments + amount
      excludedDsh := group.excludedDsh + hospital.qualifyingDshAdjustment}

/-- Compare the complete ownership group's payments with the reasonable estimate
under Medicare principles for that same group's included hospitals and services.
The amount of the group estimate and its legal acceptability are supplied. -/
def inpatientUpl (ownership : Ownership) (complete : Evidence) (limit : Option Nat)
    (hospitals : List Hospital) : UplResult := Id.run do
  if complete != .yes then return .unresolved "complete reconciled cohort required"
  let identifiers := hospitals.map (·.id)
  if identifiers.eraseDups.length != identifiers.length then return .unresolved "duplicate hospital identifier"
  match hospitals.foldlM (includeHospital ownership) {} with
  | .error reason => return .unresolved reason
  | .ok group =>
    if group.includedFacilities == 0 then
      if group.exemptFacilities > 0 then return .allMatchingFacilitiesExempt group.exemptFacilities
      return .noMatchingFacilities
    let some ceiling := limit | return .unresolved "group Medicare-principles estimate needed"
    if group.subjectPayments ≤ ceiling then
      return .withinLimit group ceiling (ceiling - group.subjectPayments)
    return .aboveLimit group ceiling (group.subjectPayments - ceiling)

private def privateHospital (id : String) (ordinary dsh : Nat) : Hospital :=
  ⟨id, some .privateFacility, .no, some ordinary, dsh⟩

/-- Equal total dollars may be distributed unequally across hospitals while
remaining within the group ceiling. A one-cent increase exceeds the ceiling. -/
theorem hospital_group_witness :
    inpatientUpl .privateFacility .yes (some 20000)
      [privateHospital "A" 12000 0, privateHospital "B" 8000 1000] =
      .withinLimit ⟨2,0,20000,1000⟩ 20000 0 ∧
    inpatientUpl .privateFacility .yes (some 20000)
      [privateHospital "A" 12000 0, privateHospital "B" 8001 1000] =
      .aboveLimit ⟨2,0,20001,1000⟩ 20000 1 := by decide

example : inpatientUpl .state .yes none [⟨"I", some .state, .yes, none, 0⟩] =
    .allMatchingFacilitiesExempt 1 ∧
    inpatientUpl .state .yes none [⟨"I",some .state,.unknown,none,0⟩] =
    .unresolved "IHS or tribal facility exception status needed" := by decide

/-- Review of the *initial* rate range for a single capitation rate cell. A
reviewer supplies each judgment on §438.4(c)(1), (c)(2)(i) and (c)(2)(iv).
The last field concerns the required public disclosure before contract execution. -/
structure RateEvidence where
  boundMethodsJustified : Evidence
  bothBoundsCertified : Evidence
  criteriaDocumented : Evidence
  permittedCriteria : Evidence
  selectionDocumentedBeforeStart : Evidence
  disclosuresPostedBeforeContract : Evidence
  deriving Repr

structure RangeReview where
  failedChecks : List String
  unresolvedChecks : List String
  deriving Repr, DecidableEq

def capitationRange (lower upper selected : Nat) (evidence : RateEvidence) : RangeReview :=
  let width : Evidence := if 100 * upper ≤ 105 * lower then .yes else .no
  let bounds : Evidence := if lower ≤ selected ∧ selected ≤ upper then .yes else .no
  let checks := [("upper bound at most 105 percent of lower", width),
    ("selected rate inside ordered range", bounds),
    ("endpoint assumptions, data and methodologies justified", evidence.boundMethodsJustified),
    ("both endpoints certified actuarially sound", evidence.bothBoundsCertified),
    ("state selection criteria documented", evidence.criteriaDocumented),
    ("no prohibited IGT criterion", evidence.permittedCriteria),
    ("selected rate documented before period consistently with criteria", evidence.selectionDocumentedBeforeStart),
    ("required range information posted before execution", evidence.disclosuresPostedBeforeContract)]
  ⟨(checks.filter (fun c => c.2 == .no)).map Prod.fst,
   (checks.filter (fun c => c.2 == .unknown)).map Prod.fst⟩

private def attested : RateEvidence := ⟨.yes,.yes,.yes,.yes,.yes,.yes⟩

theorem rate_range_witness : capitationRange 10000 10500 10200 attested = ⟨[],[]⟩ ∧
    capitationRange 10000 10501 10200 attested = ⟨["upper bound at most 105 percent of lower"],[]⟩ ∧
    capitationRange 10000 10500 10200 {attested with bothBoundsCertified := .unknown} =
      ⟨[],["both endpoints certified actuarially sound"]⟩ := by decide

end Rules.MedicaidRateReview
