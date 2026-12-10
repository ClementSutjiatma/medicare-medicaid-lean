import Rules.SourceTime
import Rules.LungScreeningFees

namespace Rules.LungScreening
open Rules.SourceTime

inductive Edition where | original | expanded deriving DecidableEq, Repr
inductive Visit where | first | repeatWithCounseling | repeatWithoutCounseling | unknown
  deriving DecidableEq, Repr
inductive History where | noPriorPaid | paid (day : EventDay) | unknown

def editionOn (service : EventDay) : Option Edition :=
  if service.value < 20150205 || service.value ≥ 20261130 then none
  else if service.value < 20220210 then some .original else some .expanded

/-- Both cutoffs are inclusive. A documented whole-number floor suffices for
the pack-year comparison because each edition sets an integer minimum. -/
def ageMet (edition : Edition) (age : Nat) : Bool :=
  (if edition == .original then 55 else 50) ≤ age && age ≤ 77

def packsMet (edition : Edition) (wholePackYears : Nat) : Bool :=
  (if edition == .original then 30 else 20) ≤ wholePackYears

structure Scan where
  age : Option Nat
  wholePackYears : Option Nat
  asymptomatic : Option Bool
  smokingHistory : Option Bool
  order : Option Bool
  visit : Visit
  documentedCounseling : Option Bool
  decisionAid : Option Bool
  adherenceAndTreatment : Option Bool
  tobaccoCounseling : Option Bool
  boardCertifiedOrEligible : Option Bool
  standardizedReporting : Option Bool
  originalOrderElements : Option Bool
  originalPractitioner : Option Bool
  originalCounselingElements : Option Bool
  radiologyTraining : Option Bool
  chestCTsInThreeYears : Option Nat
  continuingEducation : Option Bool
  facilityDoseProtocol : Option Bool
  cessationAvailable : Option Bool
  registryData : Option Bool
  priorPaid : History

structure Criteria where
  failed : List String
  missing : List String
  deriving DecidableEq, Repr

private def monthIndex (n : Nat) := n / 10000 * 12 + n / 100 % 100

/-- CMS claims processing counts the full calendar months between the prior paid
screen's month and this one. The frequency edit can be overridden by the MAC. -/
def frequency (service : EventDay) : History → Option Bool
  | .noPriorPaid => some true
  | .unknown => none
  | .paid previous =>
    if previous.value > service.value then none
    else some (decide (monthIndex previous.value + 12 ≤ monthIndex service.value))

def evaluate (edition : Edition) (f : Scan) : Criteria := Id.run do
  let mut required : List (String × Option Bool) := [
    ("age on the service date", f.age.map (ageMet edition)),
    ("documented tobacco pack-years", f.wholePackYears.map (packsMet edition)),
    ("absence of lung cancer signs or symptoms", f.asymptomatic),
    ("current smoker or quit within 15 years", f.smokingHistory),
    ("order for LDCT", f.order),
    ("board certified or eligible reading radiologist", f.boardCertifiedOrEligible),
    ("standardized nodule identification, classification and reporting", f.standardizedReporting)]
  if f.visit == .unknown then required := required ++ [("first or subsequent screen", none)]
  if f.visit == .first || (edition == .original && f.visit == .repeatWithCounseling) then
    required := required ++ [
      ("documented eligibility determination and counseling visit before the screen", f.documentedCounseling),
      ("shared decision-making using a decision aid", f.decisionAid),
      ("adherence, comorbidities and willingness or ability to undergo diagnosis and treatment", f.adherenceAndTreatment),
      ("smoking cessation or abstinence counseling and intervention information as appropriate", f.tobaccoCounseling)]
    if edition == .original then
      required := required ++ [("original counseling content and order furnished during the visit when appropriate", f.originalCounselingElements)]
  if edition == .original then
    required := required ++ [
      ("documented written order including all five specified items", f.originalOrderElements),
      ("qualified ordering practitioner and original counseling practitioner when required", f.originalPractitioner),
      ("documented training in diagnostic radiology and radiation safety", f.radiologyTraining),
      ("at least 300 supervised and interpreted chest CT acquisitions in the preceding three years",
        f.chestCTsInThreeYears.map (fun n => decide (300 ≤ n))),
      ("documented continuing medical education", f.continuingEducation),
      ("patient-size adjusted dose protocol", f.facilityDoseProtocol),
      ("cessation interventions available to current smokers", f.cessationAvailable),
      ("required facility data collected and submitted to a CMS-approved registry", f.registryData)]
  return ⟨(required.filter (fun p => p.2 == some false)).map Prod.fst,
          (required.filter (fun p => p.2.isNone)).map Prod.fst⟩

/-- The clause identifies services during the implementation interval. A referral
permits an adjustment under the contractor instruction. It cannot prove one. -/
def inTransition (service : EventDay) : Bool :=
  20220210 ≤ service.value && service.value ≤ 20221003

theorem expanded_threshold_witness :
    ageMet .original 50 = false ∧ packsMet .original 20 = false ∧
    ageMet .expanded 50 = true ∧ packsMet .expanded 20 = true := by decide

theorem annual_screen_month_boundary :
    frequency ⟨20250228⟩ (.paid ⟨20240301⟩) = some false ∧
    frequency ⟨20250301⟩ (.paid ⟨20240331⟩) = some true := by decide

theorem expansion_and_implementation_have_distinct_dates :
    editionOn ⟨20220209⟩ = some .original ∧ editionOn ⟨20220210⟩ = some .expanded ∧
    inTransition ⟨20221003⟩ = true ∧ inTransition ⟨20221004⟩ = false := by decide

end Rules.LungScreening
