import Lean
import Std.Time
import Rules.SourceTime
import Rules.HistoricalCost

open Lean Std.Time Rules.HistoricalCost

namespace HistoricalCostCLI

private def pending (why : String) : Json := Json.mkObj [("status","unresolved"),("reason",toJson why)]
private def parsed (s : String) : Except String Nat := do
  let some n := Rules.SourceTime.parseDate s | throw "Enter a valid civil date."
  return n
private def dateString (y m d : String) := String.intercalate "-" [y,m,d]
private def recordBy (value : String) (event cutoff : Nat) : Except String Bool := do
  if value == "unknown" then return false
  let [raw,id] := value.splitOn "/" | throw "Enter YYYY-MM-DD/record-id or unknown."
  let known ← parsed raw
  return !id.trim.isEmpty && id != "unknown" && event ≤ known && known ≤ cutoff
private def nat (s : String) : Except String (Option Nat) := do
  if s == "unknown" then return none
  let some n := s.toNat? | throw "Enter a nonnegative integer or unknown."
  return some n

private def table (args : List String) : Except String Json := do
  let [y,m,d,_] := args | throw "Supply the date of service and knowledge cutoff."
  let event ← parsed (dateString y m d)
  let year := event / 10000
  let some r := annual year | return pending "No reviewed rate row for this year."
  if event < 19660701 then return pending "Hospital and supplementary medical insurance had not begun."
  return Json.mkObj [("status","published_parameters"), ("rate_year",toJson year),
    ("inpatient_deductible_cents",toJson r.inpatientDeductible),
    ("days_61_90_coinsurance_cents",toJson r.ordinaryInpatientDaily),
    ("lifetime_reserve_coinsurance_cents",toJson r.reserveDaily), ("snf_daily_coinsurance_cents",toJson r.snfDaily),
    ("part_b_annual_deductible_cents",toJson r.partBAnnualDeductible),
    ("hospital_rule",toJson (if year == 1989 then "annual deductible; no ordinary daily coinsurance" else "benefit-period parameters")),
    ("snf_rate_applies_to",toJson (if year == 1966 then "service not yet in effect"
      else if year == 1989 then "first eight covered days in the calendar year" else "covered days 21 through 100"))]

private def snf (args : List String) : Except String Json := do
  let [fy,fm,fd,ty,tm,td,cutoff,record,scope,prior] := args | throw "Supply inclusive dates, claim record, qualifying admission and prior annual usage."
  let first := dateString fy fm fd
  let last := dateString ty tm td
  let a ← parsed first
  let b ← parsed last
  if a / 10000 != 1989 || b / 10000 != 1989 || b < a || scope != "verified-new-1989-admission" ||
      !(← recordBy record b (← parsed cutoff)) then return pending "Verify the 1989 admission, covered days, date range and dated claim record."
  let f ← PlainDate.fromSQLDateString first
  let l ← PlainDate.fromSQLDateString last
  let days := (l.toDaysSinceUNIXEpoch.toInt - f.toDaysSinceUNIXEpoch.toInt).toNat + 1
  let some used ← nat prior | return pending "Prior covered 1989 days across every stay are required."
  -- Covered prior days cannot exceed elapsed days of this year.
  let elapsed := (f.toDaysSinceUNIXEpoch.toInt - (date("1989-01-01")).toDaysSinceUNIXEpoch.toInt).toNat
  if used > elapsed then return pending "Prior covered days exceed elapsed calendar days."
  let some r := snf1989 used days | return pending "Invalid history of covered days."
  return Json.mkObj [("status","calculated"), ("covered_days",toJson r.coveredDays),("coinsurance_days",toJson r.chargeableDays),
    ("coinsurance_cents",toJson r.coinsuranceCents), ("days_beyond_annual_limit",toJson r.daysBeyondAnnualLimit)]

private def hospital (args : List String) : Except String Json := do
  let [y,m,d,cutoff,record,scope,position,charges,usual] := args | throw "Supply admission, ordinary episode facts, charges and annual history."
  let event ← parsed (dateString y m d)
  if event / 10000 != 1989 || scope != "verified-acute-no-transition-exception" ||
      !(← recordBy record event (← parsed cutoff)) then return pending "Establish the complete ordinary acute hospitalization, absence of transition exclusions and a dated record."
  if !["first-subject-period","already-imposed-this-year"].contains position then return pending "The annual deductible history is unresolved."
  let some billed ← nat charges | return pending "Episode charges are required."
  let some customary ← nat usual | return pending "Customary charges are required."
  return Json.mkObj [("status","calculated"),("deductible_cents",toJson (inpatient1989 (position == "first-subject-period") billed customary)),
    ("ordinary_inpatient_daily_coinsurance_cents",0)]

private def transition (args : List String) : Except String Json := do
  let [y,m,d,cutoff,record,oldReserve,continuous,breakDays] := args | throw "Supply the 1990 service, dated history, pre-1989 reserve use and continuity evidence."
  let event ← parsed (dateString y m d)
  if event / 10000 != 1990 || !(← recordBy record event (← parsed cutoff)) then return pending "Establish the date and retrospective Medicare record."
  let some used ← nat oldReserve | return pending "The pre-1989 lifetime reserve history is required."
  let some opening := opening1990 used | return pending "Lifetime reserve use exceeds sixty days."
  let some gap ← nat breakDays | return pending "Establish the longest consecutive break without hospital or extended care since January 1."
  if !["yes","no"].contains continuous then return pending "Confirm whether the covered SNF period began before and included January 1, 1990."
  let day ← PlainDate.fromSQLDateString (dateString y m d)
  let elapsed := (day.toDaysSinceUNIXEpoch.toInt - (date("1990-01-01")).toDaysSinceUNIXEpoch.toInt).toNat
  if continuous == "yes" && gap > elapsed then return pending "The stated break cannot fit after January 1."
  return Json.mkObj [("status","transition_evaluated"),("opening_1990_regular_days_used",toJson opening.regularHospitalDaysUsed),
    ("opening_1990_snf_days_used",toJson opening.skilledNursingDaysUsed),("opening_1990_reserve_days_used",toJson opening.lifetimeReserveDaysUsed),
    ("post_hospital_requirement_waived_by_transition",toJson (transitionalSNFWaiver (continuous == "yes") gap))]

private def deductible (args : List String) : Except String Json := do
  let [y,m,d,cutoff,record,spell,continuity,prior] := args | throw "Supply the 1990 service and inpatient deductible history."
  let service ← parsed (dateString y m d)
  if service / 10000 != 1990 || !(← recordBy record service (← parsed cutoff)) || spell == "unknown" then
    return pending "Establish the service, spell start and dated record."
  let start ← parsed spell
  if start > service then return pending "The spell cannot begin after this service."
  let continuous ← match continuity with
    | "yes" => pure (some true) | "no" => pure (some false) | "unknown" => pure none
    | _ => throw "Use yes, no or unknown for continuous hospitalization over New Year."
  let previous ← match prior with
    | "none-in-1989" => pure PriorDeductible.noneIn1989 | "period-began-december" => pure PriorDeductible.december
    | "other-period-in-1989" => pure PriorDeductible.other1989 | "unknown" => pure PriorDeductible.unknown
    | _ => throw "Unrecognized 1989 deductible history."
  let some waived := deductibleWaiver1990 start continuous previous | return pending "Verify prior deductible or continuous inpatient history."
  return Json.mkObj [("status",toJson (if waived then "transition_waives_deductible" else "ordinary_deductible_review")),
    ("deductible_cents",if waived then toJson (0 : Nat) else Json.null)]

def run (args : List String) : Except String Json := do
  match args with
  | "medicare-ab-historical-cost-parameters" :: xs => table xs
  | "medicare-snf-cost-sharing-1989" :: xs => snf xs
  | "medicare-acute-cost-sharing-1989" :: xs => hospital xs
  | "medicare-1990-opening-benefits" :: xs => transition xs
  | "medicare-1990-transition-deductible" :: xs => deductible xs
  | _ => throw "Unrecognized historical cost-sharing method."

end HistoricalCostCLI

def runHistoricalCost (args : List String) : IO Unit := do
  match HistoricalCostCLI.run args with
  | .ok r => IO.println r.compress
  | .error e => throw (IO.userError e)
