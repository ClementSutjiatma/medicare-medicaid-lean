import Rules.ThirdParty

namespace Rules.EPSDT
open Std.Time

inductive Enrollment where
  | full | limited | unknown
  deriving DecidableEq, Repr

inductive PriorScreen where
  | notDone | writtenCurrent | unknown
  deriving DecidableEq, Repr

inductive Assistance where
  | noneRequested | scheduling | transport | both | unknown
  deriving DecidableEq, Repr

inductive Duty where
  | outsideUnder21 | verifyEnrollment | otherBenefitReview | verifyAge
  | informAndOffer | clarifyRequest | assessScreenRecord | assessInterperiodicNeed
  | provideInitial | provideInitialAndInterperiodic | providePeriodic | provideInterperiodic | providePeriodicAndInterperiodic
  | duplicateMayBeOmitted
  | verifyClinicalFinding | verifyFederalCategory | verifyIndividualNecessity | alternativeOrReview
  | arrangeDiagnosticEvaluation | arrangeCorrectiveTreatment
  deriving DecidableEq, Repr

inductive Stage where
  | newborn | newbornTimingReview | byOneMonth | months (age : Nat) | annual (age : Nat)
  deriving DecidableEq, Repr

def completedMonths (birth service : PlainDate) : Nat :=
  let months := (service.year.toInt - birth.year.toInt) * 12 + service.month.toInt - birth.month.toInt
  (months - (if service.day.toInt < birth.day.toInt then 1 else 0)).toNat

def population (birth service : PlainDate) (enrolled : Enrollment) : Option Duty :=
  if service.toDaysSinceUNIXEpoch.toInt < birth.toDaysSinceUNIXEpoch.toInt then some .verifyAge
  -- A leap-day anniversary near the age limit needs the applicable legal birthday convention.
  else if birth.month.toInt == 2 && birth.day.toInt == 29 && service.year.toInt == birth.year.toInt + 21 &&
      service.month.toInt == 2 && service.day.toInt == 28 then some .verifyAge
  else if completedMonths birth service ≥ 252 then some .outsideUnder21
  else match enrolled with
    | .full => none | .limited => some .otherBenefitReview | .unknown => some .verifyEnrollment

inductive SupportDuty where
  | verifyEligibility | offer | arrangeScheduling | arrangeTransport | arrangeBoth | offerAndClarify
  deriving DecidableEq, Repr

def support (d : Duty) (a : Assistance) : SupportDuty :=
  match d with
  | .verifyAge | .outsideUnder21 | .otherBenefitReview | .verifyEnrollment => .verifyEligibility
  | _ => match a with
    | .noneRequested => .offer | .scheduling => .arrangeScheduling | .transport => .arrangeTransport
    | .both => .arrangeBoth | .unknown => .offerAndClarify

/-- The most recent scheduled medical visit milestone under MassHealth ALL-252.
A neonatal follow-up also depends on discharge timing. -/
def massStage (birth service : PlainDate) : Stage := Id.run do
  let months := completedMonths birth service
  if months ≥ 36 then return .annual (months / 12)
  for milestone in [30,24,18,15,12,9,6,4,2] do
    if months ≥ milestone then return .months milestone
  if months ≥ 1 then return .byOneMonth
  if birth == service then return .newborn
  return .newbornTimingReview

inductive Request where
  | requested | initial | noneRecorded | unknown
  deriving DecidableEq, Repr

/-- 'requested' includes participation through a qualified professional; a separate
written family request is unnecessary. A positive independent clinical need survives
a verified previous age-appropriate screen. -/
def screenDuty (request : Request) (prior : PriorScreen) (need : Option Bool) : Duty :=
  if need == some true then
    if request == .initial then .provideInitialAndInterperiodic
    else if prior == .notDone && request == .requested then .providePeriodicAndInterperiodic
    else .provideInterperiodic
  else match request with
    | .noneRecorded => .informAndOffer
    | .unknown => .clarifyRequest
    | .initial => if prior == .writtenCurrent then
                    (if need.isNone then .assessInterperiodicNeed else .duplicateMayBeOmitted)
                  else .provideInitial
    | .requested => match prior with
      | .notDone => .providePeriodic
      | .unknown => .assessScreenRecord
      | .writtenCurrent => if need.isNone then .assessInterperiodicNeed else .duplicateMayBeOmitted

def screen (birth service : PlainDate) (enrolled : Enrollment) (request : Request)
    (prior : PriorScreen) (need : Option Bool) : Duty × Option Stage :=
  match population birth service enrolled with
  | some d => (d, none)
  | none => Id.run do
    let stage := massStage birth service
    let d := screenDuty request prior need
    if stage == .newbornTimingReview && d == .providePeriodic then return (.assessScreenRecord, some stage)
    return (d, some stage)

inductive Purpose where | diagnostic | treatment deriving DecidableEq, Repr

structure Followup where
  duty : Duty
  ordinarilyListed : Option Bool
  deriving DecidableEq, Repr

/-- Clinical assessment and category decisions are evidence supplied for the individual.
Recording whether a state normally lists a benefit is independent of the §1905(r)(5) duty. -/
def followup (birth service : PlainDate) (enrolled : Enrollment) (p : Purpose)
    (found category necessary ordinarilyListed : Option Bool) : Followup := Id.run do
  let duty := match population birth service enrolled with
    | some d => d
    | none =>
      if found != some true then .verifyClinicalFinding
      else if category.isNone then .verifyFederalCategory
      else if category == some false then .alternativeOrReview
      else if necessary.isNone then .verifyIndividualNecessity
      else if necessary == some false then .alternativeOrReview
      else match p with
        | .diagnostic => .arrangeDiagnosticEvaluation
        | .treatment => .arrangeCorrectiveTreatment
  return ⟨duty, ordinarilyListed⟩

/-- A separate claim finding of covered, rendered, ordinary FFS service and the
preventive classification are mandatory before passing a service to TPL. -/
def tplCandidate (d : Duty) (coveredRenderedFFS preventive : Option Bool) : Option Rules.ThirdParty.Service :=
  if coveredRenderedFFS != some true then none else
    match d with
    | .providePeriodic | .provideInitial | .provideInitialAndInterperiodic | .providePeriodicAndInterperiodic | .provideInterperiodic =>
      preventive.map fun preventive => if preventive then .preventivePediatric else .ordinary
    | .arrangeDiagnosticEvaluation | .arrangeCorrectiveTreatment =>
      if preventive == some false then some .ordinary else none
    | _ => none

theorem state_listing_independent (b s : PlainDate) (e : Enrollment) (p : Purpose)
    (f c n a z : Option Bool) :
    (followup b s e p f c n a).duty = (followup b s e p f c n z).duty := rfl

theorem independent_need_survives_previous_screen :
    screenDuty .requested .writtenCurrent (some true) = .provideInterperiodic := rfl

theorem no_rendered_service_no_tpl (d : Duty) (preventive : Option Bool) :
    tplCandidate d none preventive = none := rfl

theorem treatment_requires_line_classification :
    tplCandidate .arrangeCorrectiveTreatment (some true) none = none ∧
    tplCandidate .arrangeCorrectiveTreatment (some true) (some true) = none ∧
    tplCandidate .arrangeCorrectiveTreatment (some true) (some false) = some .ordinary := by decide

theorem scheduling_independent_of_clinical_review :
    support .verifyIndividualNecessity .scheduling = .arrangeScheduling := rfl

theorem annual_and_age_boundary :
    screen date("2015-10-15") date("2025-10-15") .full .requested .notDone (some false) =
      (.providePeriodic, some (.annual 10)) ∧
    population date("2004-10-15") date("2025-10-15") .full = some .outsideUnder21 := by decide

theorem optional_service_required :
    (followup date("2015-10-15") date("2025-10-15") .full .treatment (some true)
      (some true) (some true) (some false)).duty = .arrangeCorrectiveTreatment := by decide

end Rules.EPSDT
