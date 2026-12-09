import Lean.Data.Json
import Std.Time
import Rules.SourceTime
import Rules.ExpeditedDrug

open Lean Std.Time Rules.ExpeditedDrug

private def day (s : String) : Except String PlainDate := do
  if (Rules.SourceTime.parseDate s).isNone then throw "Supply a valid civil date."
  PlainDate.fromSQLDateString s

private def count (s : String) : Except String Nat :=
  s.toNat?.elim (.error "Supply nonnegative elapsed minutes.") pure

private def eventTime (s : String) (through : Nat) : Except String (Option Nat) := do
  if s == "none-through-review" then return none
  let minute ← count s
  if minute > through then throw "The asserted event is later than the reviewed record."
  return some minute

private def resultLabel : Timeliness → String
  | .within => "within-limit" | .missed => "missed" | .open => "open-at-review"

private def review (args : List String) : Except String Json := do
  let [method,y,m,d,cutoff,record,scope,clock,receipt,observation,kind,statement,clinical,
       decision,notice,outcome,forwarded] := args | throw "Supply the expedited Part D request and notice history."
  let requestDate ← day (y ++ "-" ++ m ++ "-" ++ d)
  let accessDate ← day cutoff
  let [recordDate,identifier] := record.splitOn "/" | throw "Provide the dated case-file identifier."
  let recordDay ← day recordDate
  if identifier.trim.isEmpty || identifier == "unknown" || recordDay.toDaysSinceUNIXEpoch.toInt > accessDate.toDaysSinceUNIXEpoch.toInt then
    throw "A dated case record must be available by the review cutoff."
  let original := method == "medicare-partd-expedited-determination-2009"
  let start ← day (if original then "2009-10-01" else "2026-07-06")
  let stop ← day (if original then "2010-01-01" else "2026-12-10")
  if requestDate.toDaysSinceUNIXEpoch.toInt < start.toDaysSinceUNIXEpoch.toInt || requestDate.toDaysSinceUNIXEpoch.toInt ≥ stop.toDaysSinceUNIXEpoch.toInt || scope != "approved-expedited-initial-benefit" then
    throw "Verify the approved initial expedited benefit request within the source interval."
  if clock != "fixed-local-offset" then throw "The calendar replay needs a documented constant local offset."
  let minute ← count receipt
  let through ← count observation
  if minute ≥ 1440 then throw "The local minute of receipt must be less than 1440."
  let daysToReview := recordDay.toDaysSinceUNIXEpoch.toInt - requestDate.toDaysSinceUNIXEpoch.toInt
  let daysToStop := stop.toDaysSinceUNIXEpoch.toInt - requestDate.toDaysSinceUNIXEpoch.toInt
  if daysToReview < 0 || (minute + through)/1440 > daysToReview.toNat ||
     (minute + through)/1440 ≥ daysToStop.toNat then
    throw "The reviewed history must fit within the evidenced dates and edition."
  let exception := kind == "exception"
  if !exception && kind != "ordinary" then throw "Verify ordinary or exception status."
  let stated ← if exception then eventTime statement through else do
    if statement != "not-applicable" then throw "A statement clock applies only to exceptions."
    pure none
  let decisionTime ← eventTime decision through
  let noticed ← eventTime notice through
  let sent ← eventTime forwarded through
  if noticed.isSome && (decisionTime.isNone || decide (decisionTime.getD 0 > noticed.getD 0)) then
    throw "All required recipients must have been notified of an existing decision."
  if (decisionTime.isSome && !["fully-favorable","other"].contains outcome) ||
     (decisionTime.isNone && outcome != "no-decision") then throw "Reconcile the decided outcome and its time."
  let maximum := outsideLimit (if original then .original2009 else .modern) exception stated (15*1440-minute)
  let some maxMinute := maximum | return Json.mkObj [("status","statement-clock-unresolved-in-this-edition")]
  let clinicalLimit ← if clinical == "unknown" then pure none else pure (some (← count clinical))
  let deadline := clinicalLimit.elim maxMinute (min maxMinute)
  let status := assess deadline through noticed
  let missed := status == .missed
  let guidance := !original && missed && outcome == "fully-favorable" &&
    decisionTime.any (favorableReview deadline)
  let forwardStatus := if missed then resultLabel (assess (deadline+1440) through sent)
                       else "not-triggered-on-established-clock"
  if sent.any (fun time => !missed || time < deadline) then
    throw "This forwarding event must concern expiration of the documented adjudication clock."
  return Json.mkObj [("status","reviewed"),("outer_limit_minutes",toJson maxMinute),
    ("effective_deadline_minutes",toJson deadline),("all_recipient_notice",resultLabel status),
    ("exigency",if clinicalLimit.isSome then "documented" else "earlier-medical-deadline-unassessed"),
    ("deemed_adverse_on_established_clock",toJson missed),
    ("ire_due_minutes",if missed then toJson (deadline + 1440) else Json.null),
    ("ire_forwarding",forwardStatus),("guidance_consider_favorable_effectuation",toJson guidance),
    ("payment",Json.null)]

def runExpeditedDrug (args : List String) : IO Unit :=
  IO.println (match review args with
    | .ok value => value
    | .error msg => Json.mkObj [("status","unresolved"),("reason",msg)]).compress
