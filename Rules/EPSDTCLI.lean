import Rules.EPSDT
import Rules.SourceTime

open Rules.EPSDT Std.Time

private def asDate (s : String) : IO PlainDate := do
  unless (Rules.SourceTime.parseDate s).isSome do throw <| IO.userError "Invalid civil date."
  match PlainDate.fromSQLDateString s with
  | .ok d => return d
  | .error msg => throw <| IO.userError msg

private def answer : String → IO (Option Bool)
  | "yes" => pure (some true) | "no" => pure (some false) | "unknown" => pure none
  | _ => throw <| IO.userError "Use yes, no or unknown."

private def benefit : String → IO Enrollment
  | "full" => pure .full | "limited" => pure .limited | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use full, limited or unknown for the EPSDT benefit package."

private def knownAt (day cutoff : PlainDate) (packet : String) : IO Bool := do
  let [date, ref] := packet.splitOn "/" | return false
  if ref.trim.isEmpty || ref == "unknown" || (Rules.SourceTime.parseDate date).isNone then return false
  let obtained := (← asDate date).toDaysSinceUNIXEpoch.toInt
  return day.toDaysSinceUNIXEpoch.toInt ≤ obtained && obtained ≤ cutoff.toDaysSinceUNIXEpoch.toInt

private def explanation : Duty → String
  | .outsideUnder21 => "Outside this federal under-21 pathway. Review other eligibility or coverage."
  | .verifyEnrollment => "Unresolved. Verify the EPSDT benefit package at the service date."
  | .otherBenefitReview => "Limited benefit or a different program. Review the applicable coverage."
  | .verifyAge => "Unresolved. Verify the birth date or applicable anniversary rule."
  | .informAndOffer => "Inform the family and offer screening. No individual request or clinical trigger established."
  | .clarifyRequest => "Unresolved. Establish whether screening was sought, including through a professional contact."
  | .assessScreenRecord => "Unresolved. Check the age-appropriate screening or newborn discharge history."
  | .assessInterperiodicNeed => "Clinical review needed for an additional screen despite the documented periodic visit."
  | .provideInitial => "Provide the requested initial screening, including between scheduled milestones."
  | .provideInitialAndInterperiodic => "Provide the initial screening and the additional medically indicated evaluation."
  | .providePeriodic => "Provide the outstanding age-appropriate periodic screening."
  | .provideInterperiodic => "Provide the medically necessary interperiodic screening."
  | .providePeriodicAndInterperiodic => "Provide the outstanding periodic screening and the additional indicated screening."
  | .duplicateMayBeOmitted => "Written verification supports omitting the duplicate periodic screen."
  | .verifyClinicalFinding => "Establish the suspected condition or clinical finding and assessment. Referral may be needed."
  | .verifyFederalCategory => "Unresolved. Establish a coverable section 1905(a) category for this service."
  | .verifyIndividualNecessity => "Unresolved. Individualized clinical necessity determination required."
  | .alternativeOrReview => "The section 1905(r)(5) duty is unestablished on these findings. Review alternatives or an adverse determination."
  | .arrangeDiagnosticEvaluation => "Cover and promptly arrange the necessary diagnostic evaluation and follow-up."
  | .arrangeCorrectiveTreatment => "Cover and arrange medically necessary treatment to correct or ameliorate the identified condition."

private def helpRequested : String → IO Assistance
  | "none" => pure .noneRequested | "scheduling" => pure .scheduling
  | "transport" => pure .transport | "both" => pure .both | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use none, scheduling, transport, both or unknown."

private def finish (d : Duty) (help : String) : IO Unit := do
  IO.println (explanation d)
  match support d (← helpRequested help) with
  | .verifyEligibility => pure ()
  | .offer => IO.println "Offer transportation and scheduling assistance."
  | .arrangeScheduling => IO.println "Arrange the requested necessary scheduling assistance."
  | .arrangeTransport => IO.println "Arrange the requested necessary transportation assistance."
  | .arrangeBoth => IO.println "Arrange the requested necessary transportation and scheduling assistance."
  | .offerAndClarify => IO.println "Offer assistance and establish which help is requested and needed."
  IO.println "Provider payment requires a rendered covered line, an applicable rate and coordination-of-benefits facts."

private def stageName : Stage → String
  | .newborn => "newborn visit"
  | .newbornTimingReview => "newborn follow-up; review discharge and visit timing"
  | .byOneMonth => "visit by one month"
  | .months n => s!"{n}-month visit"
  | .annual n => s!"annual visit at age {n}"

private def screenRequest : String → IO Request
  | "requested" => pure .requested | "initial" => pure .initial
  | "none" => pure .noneRecorded | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use requested, initial, none or unknown."

private def screenHistory : String → IO PriorScreen
  | "not-done" => pure .notDone | "written-current" => pure .writtenCurrent | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use not-done, written-current or unknown."

def runEPSDT (args : List String) : IO Unit := do
  match args with
  | method :: y :: m :: d :: cutoff :: birth :: enrollment :: inputs =>
    let service ← asDate (String.intercalate "-" [y,m,d])
    let know ← asDate cutoff
    let some packet := inputs.getLast? | throw <| IO.userError "Expected a dated EPSDT evidence packet."
    unless ← knownAt service know packet do
      IO.println "Unresolved EPSDT review. Dated facts for this service must be available by the review cutoff."
      return
    if birth == "unknown" then
      IO.println "Unresolved EPSDT review. Date of birth is required."
      return
    let born ← asDate birth
    let enrolled ← benefit enrollment
    match method, inputs with
    | "ma-medicaid-epsdt-screen", [req, prev, need, help, _] =>
      let (obligation, stage) := screen born service enrolled (← screenRequest req) (← screenHistory prev) (← answer need)
      if let some milestone := stage then
        IO.println s!"MassHealth general medical schedule, {stageName milestone}."
      finish obligation help
    | "medicaid-epsdt-followup", [purpose, found, category, necessary, listed, help, _] =>
      let p ← match purpose with
        | "diagnostic" => pure Purpose.diagnostic | "treatment" => pure Purpose.treatment
        | _ => throw <| IO.userError "Choose diagnostic or treatment."
      let result := followup born service enrolled p (← answer found) (← answer category) (← answer necessary) (← answer listed)
      finish result.duty help
    | _, _ => throw <| IO.userError "Invalid EPSDT method or inputs."
  | _ => throw <| IO.userError "Expected service date, cutoff, birth date, benefit and decision facts."
