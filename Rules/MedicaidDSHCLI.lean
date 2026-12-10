import Lean.Data.Json
import Rules.MedicaidDSH
import Rules.NationalDSH

open Lean Rules.MedicaidDSH Rules.SourceTime

private def iso (s : String) := (parseDate s).elim (Except.error "Expected a valid civil date.") Except.ok
private def date3 (y m d : String) := iso (y ++ "-" ++ m ++ "-" ++ d)
private def amount (s : String) := s.toNat?.elim (Except.error "Expected nonnegative whole cents.") Except.ok
private def record (s : String) : Except String Nat := do
  let [when,id] := s.splitOn "/" | throw "Supply an access date and source identifier."
  if id.isEmpty then throw "Missing source identifier."
  iso when
private def optionalDay (s : String) : Except String (Option Nat) :=
  if s == "unknown" then pure none else some <$> iso s
private def ccnValid (s : String) := s.length == 6 && s.toList.all Char.isDigit
private def texasRow (data : Json) (table ccn : String) : Except String Json := do
  if !ccnValid ccn then throw "Supply the six-digit hospital CCN."
  let records ← data.getObjVal? table
  match records.getObjVal? ccn with
  | .ok row => return row
  | .error _ => throw "This CCN has no verified row in the selected release."

private def publishedNationalRow (r : Rules.NationalDSH.Row) : Json :=
  Json.mkObj [("ccn",r.ccn),("provider_jurisdiction",r.state),("federal_roster_year",toJson r.year),
    ("published_yyyymmdd",toJson r.published),("total_inpatient_days",toJson r.inpatient),
    ("medicare_part_a_ssi_days",toJson r.ssi),("ssi_percent_basis_points",toJson r.basisPoints),
    ("national_days_threshold",toJson r.dayThreshold),("national_percent_threshold_basis_points",toJson r.percentThreshold),
    ("qualifies_by_days",toJson r.byDays),("qualifies_by_percent",toJson r.byPercentage),("qualifies",toJson (Rules.NationalDSH.qualifies r))]

private def nationalSelection (args : List String) : Except String Json := do
  let [y,m,d,cutoff,ccn,state] := args | throw "Supply the state rate-year start, CCN and provider jurisdiction."
  let row ← Rules.NationalDSH.lookup ⟨← date3 y m d⟩ ⟨← iso cutoff⟩ ccn state
  return Json.mkObj [("status","published_national_exception_decision"),("hospital_limit_decision","requires_separate_rate_year_authority"),
    ("published_exception_row",publishedNationalRow row)]

private def limits (method : String) (data : Json) (args : List String) : Except String Json := do
  let [sy,sm,sd,ey,em,ed,cutoff,ccn,ex,authority,ledger,agreed,pc,pr,sc,smr,sor,uc,ur,s1011,pay] := args
    | throw "Supply the hospital, dated records and reconciled cost and payment components."
  let first ← date3 sy sm sd
  let last ← date3 ey em ed
  let asOf ← iso cutoff
  if !ccnValid ccn then throw "Supply the hospital CCN."
  let (qual,roster) ← match method with
    | "medicaid-dsh-pre-caa-limit" => do
        if first ≥ 20211001 || ex != "not-applicable" || authority != "not-applicable" then throw "Verify the pre-transition rate year."
        pure (none,Json.null)
    | "medicaid-dsh-post-caa-limit" => do
        if first < 20211001 || !(["yes","no"].contains ex) then throw "Verify the annual hospital determination for the post-transition rate year."
        let known ← record authority
        if known > asOf then throw "The annual determination was unavailable by the cutoff."
        pure (some (ex == "yes"),Json.null)
    | "medicaid-dsh-national-roster-limit" => do
        let [payer,route,proof] := authority.splitOn "@" | throw "Supply payer jurisdiction, verified ordinary program route and dated authority."
        if !Rules.NationalDSH.ordinaryPayer payer || route != "ordinary-approved-dsh" || (← record proof) > asOf then
          throw "Verify an applicable ordinary state or DC hospital DSH route, eligible provider and dated state-plan evidence."
        let row ← Rules.NationalDSH.lookup ⟨first⟩ ⟨asOf⟩ ccn ex
        pure (some (Rules.NationalDSH.qualifies row),publishedNationalRow row)
    | _ => do
        let year := if method == "tx-medicaid-dsh-fy2022-limit" then 2022 else 2023
        if first != (year-1)*10000+1001 || last != year*10000+930 ||
            ex != "use-published" || authority != "use-published" then throw "Verify the Texas federal fiscal rate year and published exception release."
        let row ← texasRow data ("exceptions_" ++ toString year) ccn
        pure (some (← row.getObjValAs? Bool "qualifies"),row)
  let omitted := [sc,smr,sor].all (· == "unreported")
  if omitted && (qual != some false || first < 20211001) then
    throw "A verified complete secondary-payer ledger is required for the legacy or higher-of comparison."
  let secondary := fun s => if omitted then pure 0 else amount s
  let amounts : Ledger := ⟨← amount pc,← amount pr,← secondary sc,← secondary smr,← secondary sor,← amount uc,
    ← amount ur,← amount s1011,← amount pay⟩
  let l ← assess ⟨first⟩ ⟨last⟩ ⟨asOf⟩ (← record ledger) (agreed == "yes") qual amounts
  return Json.mkObj [("status","conditional_on_verified_hospital_ledger"),("ccn",ccn),("exception",toJson qual),
    ("published_exception_row",roster),("primary_payer_raw_cents",toJson l.primary),("legacy_raw_cents",if omitted then Json.null else toJson l.legacy),
    ("selected_raw_cents",toJson l.selected),("nonnegative_limit_cents",toJson l.cap),
    ("excess_over_limit_cents",toJson l.excess),("remaining_limit_cents",toJson l.room)]

private def publishedAudit (data : Json) (args : List String) : Except String Json := do
  let [y,m,d,cutoff,ccn] := args | throw "Supply audited rate year end and hospital CCN."
  if (← date3 y m d) != 20220930 || (← iso cutoff) < 20251205 then throw "The selected reissued report covers only the rate year ended September 30, 2022."
  let row ← texasRow data "audit_2022" ccn
  let paid ← row.getObjValAs? Nat "audit_dsh_paid_dollars"
  let raw ← row.getObjValAs? Int "audit_uncompensated_cost_dollars"
  let remaining ← row.getObjValAs? Int "audit_remaining_or_excess_dollars"
  let book ← row.getObjValAs? Int "workbook_total_uncompensated_cents"
  let compared := comparePublished paid raw remaining book
  let status := ((data.getObjVal? "exceptions_2022").bind (fun j => j.getObjVal? ccn)).toOption
  return Json.mkObj [("status","published_audit_observation"),("ccn",ccn),("source_values",row),
    ("published_exception_row",toJson status),("reported_excess_dollars",toJson compared.publishedExcess),
    ("excess_from_rounded_audit_fields_dollars",toJson compared.roundedFieldExcess),
    ("workbook_less_audit_ucc_cents",toJson compared.workbookLessAuditCents),
    ("original_report_issued","2025-11-14"),("superseding_report_issued","2025-12-05"),
    ("actual_discovery_date",Json.null),("actual_recovered_dollars",Json.null)]

private def clockReport (args : List String) : Except String Json := do
  let [ey,em,ed,oy,om,od,cutoff,source,ordinary,completed,submitted,notice,ack,action,allReviewed,redist] := args
    | throw "Supply the ordinary audit record and individually documented action dates."
  if ordinary != "ordinary-nonfraud" || !["yes","no"].contains allReviewed || !["yes","no","unknown"].contains redist then
    throw "Verify ordinary nonfraud rules, the reviewed history, and state plan redistribution authority."
  let e : AuditEvidence := ⟨← optionalDay completed, ← optionalDay submitted, ← optionalDay notice,
    ← optionalDay ack, ← optionalDay action, allReviewed == "yes", redist == "yes"⟩
  let clock ← clocks ⟨← date3 ey em ed⟩ ⟨← date3 oy om od⟩ ⟨← iso cutoff⟩ (← record source) e
  return Json.mkObj [("status","ordinary_audit_clock_review"),("completion_due_yyyymmdd",toJson clock.completionDue),
    ("cms_submission_due_yyyymmdd",toJson clock.submissionDue),("discovery_yyyymmdd",toJson clock.discovered),
    ("one_year_recovery_anniversary_yyyymmdd",toJson clock.recoveryPeriodAnniversary),
    ("two_year_redistribution_reporting_anniversary_yyyymmdd",toJson clock.redistributionAnniversary),
    ("actual_recovered_dollars",Json.null)]

private def coverage (args : List String) : Except String Json := do
  let [y,m,d,cutoff,kind,full,source] := args | throw "Supply the service-specific coverage record."
  let day ← date3 y m d
  let known ← record source
  if known < day || known > (← iso cutoff) || full != "yes" then throw "Verify all legally liable payers once for the entire inpatient or outpatient hospital service."
  let c : Coverage := match kind with
    | "no-other-liable-payer" => .noOtherLiablePayer | "benefit-limit-exhausted" => .excessOfBenefitLimit
    | "service-excluded" => .uncoveredService | "ihs-neither-direct-nor-authorized" => .ihsNeitherDirectNorAuthorized
    | "covered" => .covered | "administrative-denial" => .adminDenial | "patient-cost-sharing" => .patientCostSharing
    | "secure-custody" => .secureCustody | "ihs-direct-or-authorized" => .ihsDirectOrAuthorized | _ => .unknown
  let some result := uninsured c | throw "Unknown service-specific coverage."
  return Json.mkObj [("status","conditional_on_verified_service_coverage"),("uninsured_for_this_service",toJson result)]

def runMedicaidDSH (args : List String) : IO Unit := do
  let data ← if (args.head?.getD "").startsWith "tx-medicaid-dsh" then
    pure (Json.parse (← IO.FS.readFile "docs/payment-models/medicaid-dsh-texas-tables.json"))
    else pure (.ok Json.null)
  let out : Except String Json := do
    let data ← data
    match args with
    | "medicaid-dsh-national-exception" :: tail => nationalSelection tail
    | "medicaid-dsh-audit-clocks" :: tail => clockReport tail
    | "tx-medicaid-dsh-fy2022-published-audit" :: tail => publishedAudit data tail
    | "medicaid-dsh-uninsured-hospital-service" :: tail => coverage tail
    | method :: tail => limits method data tail
    | [] => throw "Missing method."
  IO.println (match out with | .ok row => row | .error msg => Json.mkObj [("status","unresolved"),("reason",msg)]).compress
