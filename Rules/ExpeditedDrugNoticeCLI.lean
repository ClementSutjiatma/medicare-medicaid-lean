import Lean.Data.Json
import Std.Time
import Rules.ExpeditedDrugNotice
import Rules.SourceTime

open Lean Std.Time Rules.ExpeditedDrug Rules.ExpeditedDrugNotice

namespace Rules.ExpeditedDrugNoticeCLI

private inductive Observed where | atMinute (n : Nat) | absent | unknown deriving DecidableEq

private def day (s : String) : Except String PlainDate := do
  if (Rules.SourceTime.parseDate s).isNone then throw "Supply a valid civil date."
  PlainDate.fromSQLDateString s

private def serial (d : PlainDate) := d.toDaysSinceUNIXEpoch.toInt

private def number (s : String) : Except String Nat :=
  s.toNat?.elim (.error "Supply a nonnegative minute.") pure

private def observed (s : String) (through : Nat) : Except String Observed := do
  if s == "none-through-review" then return .absent
  if s == "unknown" then return .unknown
  let n ← number s
  if n > through then throw "An event is later than the reviewed history."
  return .atMinute n

private def checkedOrder (earlier later : Observed) : Bool := match earlier, later with
  | .atMinute a, .atMinute b => a ≤ b
  | .absent, .atMinute _ => false
  | _, _ => true

private def epochOffset (request : PlainDate) (date : String) : Except String Nat := do
  let delta := serial (← day date) - serial request
  if delta < 0 then throw "A local history date precedes request receipt."
  return delta.toNat

private structure CivilHistory where
  throughDay : Nat
  firstDay : Option Nat
  mailDay : Option Nat
  day14End : Option Nat

private def eventDay (request : PlainDate) (receiptMinute : Nat) (data : Json) (key : String) (event : Observed)
    (throughDay : Nat) : Except String (Option Nat) := do
  match event, (data.getObjVal? key).toOption with
  | .atMinute n, some value => do
    let offset ← epochOffset request (← value.getStr?)
    let approx := localDay receiptMinute n
    if offset > throughDay || (n == 0 && offset != 0) || offset > approx + 1 || approx > offset + 1 then throw "Reconcile the observed event's local date."
    return some offset
  | _, none => return none
  | _, _ => throw "A dated event must have a documented elapsed time."

private def civilHistory (clock : String) (request : PlainDate) (offset through : Nat)
    (first mail : Observed) : Except String CivilHistory := do
  if clock == "fixed-local-offset" then
    let convert := fun (o : Observed) => match o with
      | .atMinute n => some (localDay offset n) | _ => none
    return ⟨localDay offset through, convert first, convert mail, some (15*1440-offset)⟩
  let doc ← Json.parse clock
  if (← doc.getObjValAs? String "basis") != "documented-local-dates" then throw "Establish the local calendar."
  let last ← epochOffset request (← doc.getObjValAs? String "through")
  let expected := localDay offset through
  if (through == 0 && last != 0) || last > expected + 1 || expected > last + 1 then
    throw "Reconcile elapsed minutes with the local observation date."
  let firstDay ← eventDay request offset doc "first" first last
  let mailedDay ← eventDay request offset doc "mailed" mail last
  if let some f := firstDay then
    if mailedDay.any (fun m => m < f) then throw "The confirmation local date precedes the initial notice."
  -- A verified calendar-day count does not determine the elapsed-minute boundary
  -- of a modern exception across an offset change.
  return ⟨last,firstDay,mailedDay,none⟩

private def assessMoment (deadline : Option Nat) (event : Observed) (through : Nat) : String :=
  match deadline, event with
  | none, _ => "deadline-unresolved"
  | _, .unknown => "event-unresolved"
  | some max, .atMinute n => if n ≤ max then "within-established-limit" else "late"
  | some max, .absent => if through > max then "missing-past-established-limit" else "open-at-review"

private def content (e : Edition) (outcome : Outcome) (s : String) (sent : Bool) : Except String Json := do
  if !sent then
    if s != "unknown" then throw "Content evidence requires an identified communication."
    return Json.mkObj [("status","communication-unverified")]
  let data ← if s == "unknown" then pure (Json.mkObj []) else Json.parse s
  let values ← data.getObj?
  let allowed := contentElements .original2009 .adverse ++ contentElements .modern .adverse ++ ["approval-conditions"]
  values.forM fun k v => do
    let label ← v.getStr?
    if !allowed.contains k || !["present","absent","unknown"].contains label then
      throw "Unrecognized notice criterion or evidence value."
  let mut absent : List String := []
  let mut unknown : List String := []
  let mut present : List String := []
  for k in contentElements e outcome do
    match (data.getObjValAs? String k).toOption with
    | some "present" => present := k :: present
    | some "absent" => absent := k :: absent
    | _ => unknown := k :: unknown
  let status := if !absent.isEmpty then "documented-element-missing"
    else if !unknown.isEmpty || outcome == .unknown then "criteria-unresolved" else "listed-elements-met"
  return Json.mkObj [("status",status),("present",toJson present.reverse),("missing",toJson absent.reverse),
    ("unverified",toJson unknown.reverse),("outcome_branch_known",toJson (outcome != .unknown))]

private def review (args : List String) : Except String Json := do
  let [method,y,m,d,cutoff,mode,record,scope,clock,receipt,reviewed,kind,statement,medical,
       decided,allNotified,outcomeLabel,firstChannel,firstAt,mailed,firstText,confirmationText] := args
    | throw "Supply the dated initial expedited benefit decision, enrollee notice and mailing record."
  let request ← day (y ++ "-" ++ m ++ "-" ++ d)
  let asOf ← day cutoff
  let [seen,id] := record.splitOn "/" | throw "Provide a dated case or stipulation identifier."
  let stamped ← day seen
  if id.trim.isEmpty || id == "unknown" || serial stamped > serial asOf then throw "Verify the record at the independent evidence cutoff."
  let original := method == "medicare-partd-expedited-notice-2009"
  if !original && method != "medicare-partd-expedited-notice-2026" then throw "Unknown notice edition."
  let ed := if original then Edition.original2009 else .modern
  let start ← day (if original then "2009-10-01" else "2026-07-06")
  let stop ← day (if original then "2010-01-01" else "2026-12-10")
  if serial request < serial start || serial request ≥ serial stop || scope != "approved-initial-expedited-benefit-direct-enrollee" then
    throw "Establish the approved initial expedited benefit request and represented notice route."
  let offset ← number receipt
  let through ← number reviewed
  if offset ≥ 1440 then throw "The receipt minute must be within the local calendar day."
  let atDate := fun (n : Nat) => request.addDays (Day.Offset.ofInt (Int.ofNat n))
  let decision ← observed decided through
  let recipient ← observed allNotified through
  let first ← observed firstAt through
  let mail ← observed mailed through
  let civil ← civilHistory clock request offset through first mail
  let last := atDate civil.throughDay
  if serial last ≥ serial stop || !["verified-record","illustrative-stipulation"].contains mode ||
      (mode == "verified-record" && serial last > serial stamped) then
    throw "Verify observations through the reviewed day or identify a separately dated stipulation."
  if !checkedOrder decision first || !checkedOrder first recipient || !checkedOrder decision recipient then
    throw "Reconcile decision, first enrollee notification and notice to all required parties."
  match firstChannel, first with
  | "oral", .atMinute _ | "written", .atMinute _ | "unknown", .atMinute _ |
    "unknown", .unknown | "none-through-review", .absent => pure ()
  | _, _ => throw "Reconcile the first enrollee notice channel and time."
  if !checkedOrder first mail then throw "A confirmation must follow the initial communication."
  let outcome ← match outcomeLabel with
    | "fully-favorable" => pure Outcome.favorable
    | "partially-adverse" | "wholly-adverse" => pure .adverse
    | "unknown" => pure .unknown
    | _ => throw "Verify the extent of the benefit decision."
  if decision == .absent && outcome != .unknown then throw "Reconcile the absent decision and its outcome."
  let maximum ← match kind with
    | "ordinary" =>
      if statement != "not-applicable" then throw "Supporting statements apply only to an exception."
      pure (outsideLimit ed false none 0)
    | "exception" => do
      match ← observed statement through with
      | .unknown => pure none
      | .atMinute n => pure (if original then outsideLimit ed true (some n) 0
                              else civil.day14End.bind fun limit => outsideLimit ed true (some n) limit)
      | .absent => pure (civil.day14End.bind fun limit => outsideLimit ed true none limit)
    | _ => throw "Establish the request type."
  let clinical ← if medical == "unknown" then pure none else pure (some (← number medical))
  let deadline := maximum.map fun hard => clinical.elim hard (min hard)
  let due := if firstChannel == "oral" && oralConfirmation ed outcome == some true then
      civil.firstDay.map confirmationDue else none
  let mailing := match firstChannel, first, oralConfirmation ed outcome with
    | "written", _, _ => "first-notice-written"
    | _, _, some false => "no-paragraph-b-confirmation-for-this-outcome"
    | _, .absent, _ => "no-initial-enrollee-notice-through-review"
    | "oral", .atMinute _, some true =>
      match due, mail, civil.mailDay with
      | none, _, _ => "oral-local-date-unresolved"
      | some limit, .atMinute _, some posted => if mailedBy posted limit then "mailed-within-three-calendar-days" else "mailed-late"
      | some _, .atMinute _, none => "mail-local-date-unresolved"
      | some _, .unknown, _ => "mailing-event-unresolved"
      | some limit, .absent, _ => if civil.throughDay > limit then "missing-after-third-calendar-day" else "open-at-review"
    | _, _, _ => "trigger-unresolved"
  let initialContent ← content ed outcome firstText (match first with | .atMinute _ => true | _ => false)
  let confirmedContent ← content ed outcome confirmationText (match mail with | .atMinute _ => true | _ => false)
  return Json.mkObj [("status","notice-reviewed"),("evidence_mode",mode),
    ("initial_decision",assessMoment deadline decision through),("initial_notice_all_required",assessMoment deadline recipient through),
    ("initial_deadline_minutes",toJson deadline),("medical_urgency",if clinical.isSome then "documented" else "earlier-deadline-unassessed"),
    ("mailing",mailing),("mail_due_local_date",toJson (due.map fun n => (atDate n).toSQLDateString)),
    ("initial_notice_content",initialContent),("written_confirmation_content",confirmedContent),("payment",Json.null)]

end Rules.ExpeditedDrugNoticeCLI

def runExpeditedDrugNotice (args : List String) : IO Unit :=
  IO.println (match Rules.ExpeditedDrugNoticeCLI.review args with
    | .ok v => v | .error e => Json.mkObj [("status","unresolved"),("reason",e)]).compress
