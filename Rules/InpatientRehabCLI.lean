import Lean.Data.Json
import Rules.InpatientRehab
import Rules.SourceTime
open Rules.InpatientRehab Std.Time Lean

private def irfDate (s : String) : IO Int := do
  unless (Rules.SourceTime.parseDate s).isSome do throw <| IO.userError "Supply a valid civil date."
  match PlainDate.fromSQLDateString s with
  | .ok d => return d.toDaysSinceUNIXEpoch.toInt
  | .error msg => throw <| IO.userError msg

private def irfNat (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative integer."

private def reportUnknown (reason : String) : IO Unit :=
  IO.println s!"Unresolved IRF payment. {reason}"

private def reportOutlier (basis : String) (ratio : Nat) (result : Outlier)
    (settlement : List (String × Json) := []) : IO Unit :=
  IO.println (Json.mkObj ([
    ("status", toJson "conditional_on_verified_claim"), ("ccr_basis", toJson basis), ("ccr_1000", toJson ratio),
    ("cost_cents", toJson result.estimatedCostCents), ("threshold_micros", toJson result.thresholdMicros),
    ("display_threshold_cents", toJson (result.thresholdMicros / 10000)),
    ("outlier_cents", toJson result.outlierCents), ("prospective_with_outlier_cents", toJson result.prospectiveCents)
  ] ++ settlement)).compress

private def reviewOutlier (a : Amount) (f : Facility) (discharged cutoff : Int)
    (settlementDay : Option Int) (args : List String) : IO Unit := do
  let charges :: ratio :: basis :: indicator :: rest := args |
    throw <| IO.userError "Missing outlier claim inputs."
  if charges == "unknown" || indicator == "unknown" || basis == "unknown" then
    return ← reportUnknown "A dated record must establish covered charges, the CCR basis and the claim indicator."
  if !["0", "1", "2", "3"].contains indicator then
    return ← reportUnknown "The FY 2025 claim requires a verified special payment indicator 0–3."
  let suppressOutlier := indicator == "1" || indicator == "3"
  let applied ← match basis with
    | "national-default" => pure (if f.rural10000 == 11490 then 485 else 405)
    | "provider" | "approved-alternative" =>
      if ratio == "unknown" then return ← reportUnknown "The provider CCR is missing."
      let ccr ← irfNat ratio
      if basis == "provider" && ccr > 1500 then
        return ← reportUnknown "The provider ratio exceeds the FY 2025 ceiling. Verify the national default or an approved alternative."
      pure ccr
    | _ => return ← reportUnknown "Verify the original provider, national-default or approved-alternative CCR basis."
  let chargesValue ← irfNat charges
  let original := outlierPayment a f chargesValue applied suppressOutlier
  let .ok out := original | return ← reportUnknown "Covered charges or applied CCR fall outside the CMS fields."
  match settlementDay with
  | none =>
    unless rest.isEmpty do throw <| IO.userError "Unexpected outlier inputs."
    reportOutlier basis applied out
  | some action =>
    let [start, finish, periodCcr, actualCcr, periodPaid, paid, authorization, paidClaim, record] := rest |
      throw <| IO.userError "Missing reconciliation inputs."
    if [start, finish, periodCcr, actualCcr, periodPaid, paid, paidClaim, record].contains "unknown" then
      return ← reportUnknown "Verify the cost period, both CCRs, paid value code 17 and claim eligibility."
    let [available, key] := record.splitOn "/" | throw <| IO.userError "Use YYYY-MM-DD/record-id."
    let known ← irfDate available
    if key.trim.isEmpty || key == "unknown" || (← irfDate start) < (← irfDate "2003-10-01") ||
        discharged < (← irfDate start) || (← irfDate finish) < discharged ||
        action < (← irfDate finish) || known < action || cutoff < known then
      return ← reportUnknown "The period must contain discharge, end by reconciliation, and have a dated record by cutoff."
    if paidClaim != "paid-11x-uncancelled" then
      return ← reportUnknown "Only paid FISS 11X claims with blank cancellation dates enter this repricing."
    let prior ← irfNat periodCcr
    let actual ← irfNat actualCcr
    let periodPayment ← irfNat periodPaid
    let observed ← irfNat paid
    if prior == 0 || prior > 9999 || actual == 0 || actual > 9999 ||
        observed != out.outlierCents || observed > periodPayment then
      return ← reportUnknown "The original CCR, covered charges, paid outlier and cost-report totals must reconcile."
    let routine := routineReconciliation prior actual periodPayment
    let authorized := (routine && authorization == "routine-approved") || authorization == "discretion-approved"
    unless authorized do
      IO.println (Json.mkObj [("status", "reconciliation_authority_unresolved"),
        ("routine_criteria_met", toJson routine), ("principal_adjustment_cents", Json.null)]).compress
      return
    let .ok revised := outlierPayment a f chargesValue actual suppressOutlier |
      return ← reportUnknown "Review the settled CCR."
    reportOutlier basis applied out [("routine_criteria_met", toJson routine), ("authorization", toJson authorization),
      ("settled_ccr_1000", toJson actual), ("revised_outlier_cents", toJson revised.outlierCents),
      ("principal_adjustment_cents", toJson (reconciliationPrincipal observed revised.outlierCents))]

private def runIrfCase (y m d cutoff : String) (settlement : Option Int) (withOutlier : Bool)
    (args : List String) : IO Unit := do
  match args with
  | admission :: disposition :: interruption :: cmg :: weight :: alos :: quality :: wage :: rural ::
    lip :: teach :: record :: ordinary :: rest =>
    if ordinary != "yes" || [admission, disposition, cmg, weight, alos, quality, wage, rural, lip, teach, record].contains "unknown" then
      IO.println "Unresolved IRF payment. A complete ordinary claim, classification and facility record are required."
      return
    let discharged ← irfDate (String.intercalate "-" [y,m,d])
    let admitted ← irfDate admission
    let [access,key] := record.splitOn "/" | throw <| IO.userError "Use YYYY-MM-DD/record-id."
    let available ← irfDate access
    if key.trim.isEmpty || key == "unknown" || available < discharged || (← irfDate cutoff) < available then
      IO.println "Unresolved IRF payment. The completed claim facts must be known by the cutoff."
      return
    let disp ← match disposition with
      | "home" => pure Disposition.home | "transfer" => pure Disposition.transfer
      | "expired" => pure Disposition.expired | _ => throw <| IO.userError "Use home, transfer, expired or unknown."
    let gap ← match interruption.splitOn "/" with
      | ["none"] => pure Interruption.none
      | ["same", left, returned] => pure <| Interruption.sameFacility (← irfDate left) (← irfDate returned)
      | _ => pure Interruption.separateOrUnknown
    let full ← match quality with
      | "full" => pure true | "reduced" => pure false | _ => throw <| IO.userError "Use full, reduced or unknown."
    if cmg.length != 4 || !cmg.toList.all Char.isDigit || cmg.startsWith "5" then
      IO.println "Unresolved IRF payment. Supply the initial assessment's ordinary CMG."
      return
    match lengthOfStay admitted discharged gap with
    | .error msg => IO.println s!"Unresolved IRF payment. {msg}"
    | .ok days =>
      if withOutlier && days > 999 then return ← reportUnknown "The stay exceeds the Pricer LOS field."
      let f : Facility := ⟨full, ← irfNat wage, ← irfNat rural, ← irfNat lip, ← irfNat teach⟩
      let result := calculate days disp ⟨cmg, ← irfNat weight, ← irfNat alos⟩ f
      match result with
      | .error msg => IO.println s!"Unresolved IRF payment. {msg}"
      | .ok a =>
        if withOutlier then
          return ← reviewOutlier a f discharged (← irfDate cutoff) settlement rest
        unless rest.isEmpty do throw <| IO.userError "Unexpected base claim inputs."
        IO.println s!"Conditional IRF component on supplied classification and facility factors. Priced CMG {a.cmg.code}, stay days {days}, short transfer {a.transfer}, standard cents {a.standardCents}, wage/rural-adjusted cents {a.federalCents}, low-income cents {a.lowIncomeCents}, teaching cents {a.teachingCents}, gross prospective component cents {a.totalCents}."
  | _ => throw <| IO.userError "Expected FY 2025 IRF claim and facility inputs."

def runInpatientRehab (args : List String) : IO Unit := do
  match args with
  | "medicare-irf-pps-fy2025" :: y :: m :: d :: cutoff :: facts =>
    runIrfCase y m d cutoff none false facts
  | "medicare-irf-outlier-fy2025" :: y :: m :: d :: cutoff :: facts =>
    runIrfCase y m d cutoff none true facts
  | "medicare-irf-outlier-reconciliation-fy2025" :: y :: m :: d :: ry :: rm :: rd :: cutoff :: facts =>
    runIrfCase y m d cutoff (some (← irfDate (String.intercalate "-" [ry,rm,rd]))) true facts
  | _ => throw <| IO.userError "Expected an IRF payment method and legal dates."
