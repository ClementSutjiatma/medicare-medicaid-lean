import Rules.SourceTime
import Std.Time

namespace Rules.CoverageEdition

inductive Status where | final | proposal | unknown deriving DecidableEq, Repr
inductive Jurisdiction where | national | localMatch | mismatch | unknown deriving DecidableEq, Repr
inductive Kind where | ncd | lcd | article deriving DecidableEq, Repr
inductive Boundary where | openAtSnapshot | recorded (day : Nat) | unknown deriving Repr
inductive Disposition where
  | missingEditionFacts | proposalOnly | outsideEdition | checkEndDay
  | differentContractor | checkContractor | localDecision | localArticle
  | nationalFullFlag | nationalRestrictedFlag | nationalNoncoverageFlag | checkNationalText
  deriving DecidableEq, Repr

/-- Select the version and return its published document class. A national flag
does not determine coverage of a patient. The acupuncture pair below illustrates
why the text and references still need review even for a noncoverage flag. -/
def route (kind : Kind) (service : Nat) (start : Option Nat) (boundary : Boundary)
    (status : Status) (jurisdiction : Jurisdiction) (level : Nat) : Disposition := Id.run do
  if status == .proposal then return .proposalOnly
  if status != .final then return .missingEditionFacts
  let some first := start | return .missingEditionFacts
  if service < first then return .outsideEdition
  match boundary with
  | .unknown => return .missingEditionFacts
  | .recorded last =>
    if last < first then return .missingEditionFacts
    if service == last then return if kind == .ncd then .outsideEdition else .checkEndDay
    if service > last then return .outsideEdition
  | .openAtSnapshot => pure ()
  if kind == .ncd then
    if jurisdiction != .national then return .checkContractor
    return match level with
      | 1 => .nationalFullFlag | 2 => .nationalRestrictedFlag
      | 3 => .nationalNoncoverageFlag | _ => .checkNationalText
  if jurisdiction == .mismatch then return .differentContractor
  if jurisdiction != .localMatch then return .checkContractor
  return if kind == .lcd then .localDecision else .localArticle

theorem proposal_never_operative (k s a b j l) : route k s a b .proposal j l = .proposalOnly := by
  rfl

inductive Clinical where | qualifying | other | unknown deriving DecidableEq, Repr
inductive Credential where | qualified | unqualified | unknown deriving DecidableEq, Repr
/-- Only the clinician supplies the underlying findings. This classification
implements all four predicates in 30.3.3.B explicitly. -/
def qualifyPain (weeks : Option Nat) (systemic surgery pregnancy : Option Bool) : Clinical :=
  if weeks.any (fun n => n < 12) || [systemic,surgery,pregnancy].contains (some true) then .other
  else if weeks.isSome && [systemic,surgery,pregnancy].all (· == some false) then .qualifying
  else .unknown

inductive Provider where | physician | listedPractitioner | auxiliary | other | unknown deriving DecidableEq, Repr
def credentials (provider : Provider) (state degree license supervision : Option Bool) : Credential :=
  let required := match provider with
    | .physician => [state]
    | .listedPractitioner => [state, degree, license]
    | .auxiliary => [state, degree, license, supervision]
    | _ => []
  if provider == .other || required.contains (some false) then .unqualified
  else if !required.isEmpty && required.all (· == some true) then .qualified
  else .unknown

inductive Course where | initialWithin90 | additional | other deriving DecidableEq, Repr
inductive Response where | improving | stationaryOrWorse | initialAssessment | unknown deriving DecidableEq, Repr
inductive Coverage where
  | coveredByNationalException | otherIndicationNoncovered | providerUnqualified
  | annualLimit | initialLimit | additionalLimit | discontinue | review
  deriving DecidableEq, Repr

/-- CMS NCDs 30.3 and 30.3.3. The inputs carry the claim-specific clinical
assessment, established credentials and counts before the proposed service. -/
def acupuncture (clinical : Clinical) (provider : Credential) (annual initial additional : Option Nat)
    (course : Course) (response : Response) : Coverage := Id.run do
  if clinical == .other then return .otherIndicationNoncovered
  if clinical != .qualifying then return .review
  if provider == .unqualified then return .providerUnqualified
  if provider != .qualified then return .review
  let some used := annual | return .review
  if used ≥ 20 then return .annualLimit
  if response == .stationaryOrWorse then return .discontinue
  match course, initial, additional with
  | .initialWithin90, some n, some 0 =>
    if n ≥ 12 then return .initialLimit
    if response == .improving || (n == 0 && response == .initialAssessment) then return .coveredByNationalException
    return .review
  | .additional, some 12, some n =>
    if n ≥ 8 then return .additionalLimit
    return if response == .improving then .coveredByNationalException else .review
  | _, _, _ => return .review

/-- Day one of the documented initial course is included in the 90-day window. -/
def visit (service : Std.Time.PlainDate) (courseStart : Option Std.Time.PlainDate)
    (weeks : Option Nat) (systemic surgery pregnancy : Option Bool) (provider : Provider)
    (state degree license supervision : Option Bool) (annual initial additional : Option Nat)
    (course : Course) (response : Response) : Coverage :=
  let phase := Id.run do
    let some first := courseStart | return Course.other
    let distance := service.toDaysSinceUNIXEpoch.toInt - first.toDaysSinceUNIXEpoch.toInt
    if distance < 0 then return Course.other
    -- In the same calendar year, within 365 days, these earlier visits must
    -- be in both a calendar-year and a rolling 12-month annual count.
    if first.year == service.year && distance < 365 then
      if let (some y, some i, some a) := (annual, initial, additional) then
        if y < i + a then return Course.other
    if course == .initialWithin90 && (distance ≥ 90 || (initial == some 0 && distance != 0)) then
      return Course.other
    return course
  acupuncture (qualifyPain weeks systemic surgery pregnancy)
    (credentials provider state degree license supervision) annual initial additional phase response

/-- Small dated witness using an established diagnosis and physician credentials. -/
private def physicianVisit (service first : Std.Time.PlainDate) (y i a : Nat)
    (course : Course) (response : Response) :=
  visit service (some first) (some 12) (some false) (some false) (some false) .physician
    (some true) none none none (some y) (some i) (some a) course response

open Std.Time in
theorem future_additional_requires_review :
    physicianVisit date("2026-11-01") date("2026-11-02") 12 12 0 .additional .improving = .review := by decide

open Std.Time in
theorem inconsistent_same_year_counts_require_review :
    physicianVisit date("2026-11-01") date("2026-10-01") 0 12 0 .additional .improving = .review := by decide

open Std.Time in
example : physicianVisit date("2026-11-01") date("2026-10-31") 0 0 0 .initialWithin90 .initialAssessment = .review := by decide

open Std.Time in
example : physicianVisit date("2026-01-15") date("2025-12-01") 0 12 0 .additional .improving =
    .coveredByNationalException := by decide

theorem ncd_termination_day_is_outside :
    route .ncd 20210101 (some 20000101) (.recorded 20210101) .final .national 1 = .outsideEdition := by decide

theorem eleven_weeks_excluded (s p q) : qualifyPain (some 11) s p q = .other := by rfl
theorem physician_does_not_require_auxiliary_credentials (d l s) :
    credentials .physician (some true) d l s = .qualified := by rfl

theorem twenty_treatments_stop (i a c r) :
    acupuncture .qualifying .qualified (some 20) i a c r = .annualLimit := by rfl
example : acupuncture .qualifying .qualified (some 12) (some 12) (some 0) .additional .improving
    = .coveredByNationalException := by decide
example : acupuncture .other .qualified (some 0) (some 0) (some 0) .initialWithin90 .initialAssessment
    = .otherIndicationNoncovered := by decide

end Rules.CoverageEdition
