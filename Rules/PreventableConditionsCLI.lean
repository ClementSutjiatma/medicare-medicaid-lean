import Rules.PreventableConditions
import Lean.Data.Json

open Lean Rules.PreventableConditions Rules.SourceTime

private def flag : String → Except String (Option Bool)
  | "yes" => pure (some true) | "no" => pure (some false) | "unknown" => pure none
  | _ => throw "Use yes, no or unknown."
private def number (s : String) : Except String (Option Nat) := do
  if s == "unknown" then return none
  let some n := s.toNat? | throw "Supply nonnegative whole cents or unknown."
  return some n
private def date (s : String) : Except String Nat := do
  let some value := parseDate s | throw "Supply a valid YYYY-MM-DD."
  return value
private def recorded (raw : String) (service cutoff : Nat) : Except String Bool := do
  if raw == "unknown" then return false
  let [day,id] := raw.splitOn "/" | throw "Use YYYY-MM-DD/record-id or unknown."
  let access ← date day
  return !id.trim.isEmpty && id != "unknown" && service ≤ access && access ≤ cutoff
private def review (reason : String) := Json.mkObj [("status","unresolved"),("reason",toJson reason)]

private def medicareLine (args : List String) : Except String Json := do
  let [iy,im,id,sy,sm,sd,asOf,record,program,kind,invasive,mismatch,notNeeded,exception,line,notice] := args
    | throw "Supply the incident, service and all required claim facts."
  let incident ← date (String.intercalate "-" [iy,im,id])
  let service ← date (String.intercalate "-" [sy,sm,sd])
  if service < incident || !(← recorded record service (← date asOf)) || (← flag program) != some true then
    return review "Confirm Original Medicare and the sequence and availability of the incident and service records."
  let event ← match kind with
    | "wrong-procedure" => pure Event.procedure | "wrong-body-part" => pure Event.bodyPart
    | "wrong-patient" => pure Event.patient | "other" => pure Event.other | "unknown" => pure Event.unknown
    | _ => throw "Unrecognized type of event."
  let exc ← match exception with
    | "none" => pure ExceptionFact.none | "qualifying-emergency" => pure ExceptionFact.qualifyingEmergency
    | "qualifying-operative-change" => pure ExceptionFact.qualifyingChange | "unknown" => pure ExceptionFact.unknown
    | _ => throw "Unrecognized NCD exception."
  let rel ← match line with
    | "erroneous-procedure" => pure Line.procedure | "operating-room-at-error" => pure Line.operatingRoom
    | "related-same-stay" => pure Line.relatedSameStay | "correct-procedure" => pure Line.correctProcedure
    | "unrelated" => pure Line.unrelated | "after-discharge" => pure Line.afterDischarge
    | "unknown" => pure Line.unknown | _ => throw "Unrecognized relation of service to the error."
  if (rel == .operatingRoom || rel == .procedure) && service != incident then
    return review "The procedure and operating-room-at-error lines must match the incident day."
  let classification := classify event (← flag invasive) (← flag mismatch) (← flag notNeeded) exc
  let disposition := medicare classification rel
  let noNotice := (← flag notice) == some false
  return Json.mkObj [("status", toJson (reprStr disposition)), ("event_classification", toJson (reprStr classification)),
    ("medicare_cents",if disposition == .zeroUnderNcd then toJson (0 : Nat) else Json.null),
    ("patient_cents",if disposition == .zeroUnderNcd && noNotice then toJson (0 : Nat) else Json.null)]

private def medicaidLine (method : String) (args : List String) : Except String Json := do
  let y :: m :: d :: asOf :: record :: kind :: before :: listed :: rest := args | throw "Supply the Medicaid condition and facts."
  let service ← date (String.intercalate "-" [y,m,d])
  if !(← recorded record service (← date asOf)) then return review "Claim evidence is unavailable by the cutoff."
  let condition ← match kind with
    | "wrong-procedure" => pure Condition.wrongProcedure | "wrong-body-part" => pure Condition.wrongPart
    | "wrong-patient" => pure Condition.wrongPatient | "hospital-acquired" => pure Condition.hospitalAcquired
    | "other-listed" => pure Condition.otherListed | "other" => pure Condition.other | "unknown" => pure Condition.unknown
    | _ => throw "Unrecognized Medicaid condition."
  let wasPresent ← flag before
  let plan ← flag listed
  if method == "medicaid-ppc-federal" then
    let [inpatient,selected,dvt,criteria] := rest | throw "Supply inpatient scope, HAC selection, exception and other state criteria."
    let scope := medicaidScope condition wasPresent (← flag inpatient) plan (← flag selected) (← flag dvt) (← flag criteria)
    return Json.mkObj [("status",toJson (reprStr scope)),
      ("ffp_for_verified_expenditure_attributable_to_ppc", if scope == .qualifying then toJson "unavailable" else Json.null),
      ("reduction_at_this_provider_cents", if scope == .providerPreexisting then toJson (0 : Nat) else Json.null)]
  let [setting,poa,ordinary,without,attributable] := rest | throw "Supply Florida outpatient scope, POA and the three payment inputs."
  if (← flag setting) != some true || !["Y","N","U","W","1","blank","unknown"].contains poa then
    return review "Confirm the Florida outpatient fee-for-service claim and recorded indicator."
  if ![Condition.wrongProcedure, .wrongPart, .wrongPatient].contains condition then
    return review "This Florida method covers the three events identified in Appendix D."
  if plan != some true then return review "A verified event matching the approved Florida definition is required."
  let some amount ← number ordinary | return review "The otherwise payable claim amount is required."
  let decision := florida (medicaidScope condition wasPresent none plan none none none) amount (← number without) (← number attributable)
  let reviewFlag := if poa == "unknown" then Json.null else toJson (floridaListedForReview poa)
  let (status, remaining, excluded) := match decision with
    | .unchanged n => ("no_ppc_reduction",toJson n, toJson (0 : Nat))
    | .excludeRelated n x => ("exclude_verified_attributable_amount",toJson n,toJson x)
    | .review => ("unresolved",Json.null,Json.null)
  return Json.mkObj [("status", toJson status), ("appendix_a1_review_indicator", reviewFlag),
    ("after_ppc_adjustment_cents", remaining), ("ppc_excluded_cents", excluded)]

def runPreventableConditions (args : List String) : IO Unit := do
  let result := match args with
    | "medicare-surgical-error-lines" :: rest => medicareLine rest
    | method :: rest => medicaidLine method rest
    | [] => .error "Expected a method."
  match result with
  | .ok r => IO.println r.compress
  | .error e => throw <| IO.userError e
