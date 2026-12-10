import Lean.Data.Json
import Std.Time
import Rules.SourceTime
import Rules.IrfAssessment

open Rules.IrfAssessment Lean Std.Time

private def assessmentDay (s : String) : IO Int := do
  unless (Rules.SourceTime.parseDate s).isSome do throw <| IO.userError "Invalid civil date."
  match PlainDate.fromSQLDateString s with
  | .ok day => return day.toDaysSinceUNIXEpoch.toInt
  | .error msg => throw <| IO.userError msg

private def validHipps (value : String) : Bool :=
  match value.toList with
  | tier :: digits => ['A','B','C','D'].contains tier && digits.length == 4 && digits.all Char.isDigit
  | _ => false

private def assessmentOutput (status : String) (code : Option String := none)
    (penalty net : Option Nat := none) : IO Unit :=
  IO.println (Json.mkObj [("status", toJson status), ("pricing_hipps", toJson code),
    ("late_reduction_cents", toJson penalty), ("pps_after_assessment_adjustment_cents", toJson net)]).compress

def runIrfAssessment (args : List String) : IO Unit := do
  let [method, y, m, d, cutoff, processing, scope, response, submitted, received, priced,
      transmitted, waiverLabel, components, facts] := args |
    throw <| IO.userError "Expected IRF assessment, pricing and dated claim facts."
  let discharge ← assessmentDay (String.intercalate "-" [y,m,d])
  let era := if method == "medicare-irf-pai-before-repeal" then Regime.beforeRepeal else Regime.afterRepeal
  let start ← assessmentDay (if era == .beforeRepeal then "2016-10-01" else "2017-10-01")
  let stop ← assessmentDay (if era == .beforeRepeal then "2017-10-01" else "2025-10-01")
  unless discharge >= start && discharge < stop do return ← assessmentOutput "outside_reviewed_discharge_period"
  if scope != "part-a-primary-final" then return ← assessmentOutput "claim_scope_unresolved"
  let [access, key] := facts.splitOn "/" | return ← assessmentOutput "claim_record_unavailable"
  if key.trim.isEmpty || key == "unknown" || access == "unknown" || processing == "unknown" then
    return ← assessmentOutput "claim_record_unavailable"
  let decision ← assessmentDay processing
  let known ← assessmentDay access
  if decision < discharge || known < decision || (← assessmentDay cutoff) < known then
    return ← assessmentOutput "claim_record_unavailable"
  if response == "missing" then
    if received != "none" || transmitted != "none" then return ← assessmentOutput "inconsistent_assessment_record"
    return ← assessmentOutput "assessment_missing_hold_or_return"
  if response != "accepted" || !(validHipps submitted) || !(validHipps received || received == "ZZZZZ") ||
      transmitted == "unknown" || transmitted == "none" then
    return ← assessmentOutput "assessment_record_unresolved"
  let sent ← assessmentDay transmitted
  if sent < discharge || sent > decision then return ← assessmentOutput "inconsistent_assessment_record"
  let selected := selectedHipps submitted received
  if priced != selected then return ← assessmentOutput "reprice_selected_hipps" (some selected)
  if components == "assessment-only" && era == .afterRepeal then
    return ← assessmentOutput "assessment_supported" (some selected) (some 0)
  let [f, l, t, o] := (components.splitOn "/").map String.toNat? |
    return ← assessmentOutput "verified_components_required" (some selected)
  let (some f, some l, some t, some o) := (f, l, t, o) |
    return ← assessmentOutput "verified_components_required" (some selected)
  let waiver ← match waiverLabel with
    | "none" => pure Waiver.none | "granted" => pure Waiver.granted
    | "unknown" => pure Waiver.unresolved | _ => throw <| IO.userError "Unknown waiver status."
  match decide era submitted priced (.accepted (sent - discharge).toNat received) waiver ⟨f,l,t,o⟩ with
  | .calculated code penalty net => assessmentOutput "conditional_on_verified_claim" (some code) (some penalty) (some net)
  | .reprice code => assessmentOutput "reprice_selected_hipps" (some code)
  | .assessmentMissing => assessmentOutput "assessment_missing_hold_or_return"
  | .waiverUnresolved => assessmentOutput "historic_waiver_unresolved" (some selected)
