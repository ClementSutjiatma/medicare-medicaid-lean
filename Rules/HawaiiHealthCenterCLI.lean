import Rules.HawaiiHealthCenter
import Lean.Data.Json

open Rules.HawaiiHealthCenter Lean

private def nat (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative integer units or cents.") .ok
private def iso (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected a valid ISO date.") .ok
private def opt (parse : String → Except String Nat) (s : String) : Except String (Option Nat) :=
  if s == "unknown" then pure none else some <$> parse s

private def record (s : String) : Except String Nat := do
  let [dt,id] := s.splitOn "/" | throw "Expected record access date/identifier."
  if id.isEmpty then throw "Supply a record identifier."
  iso dt

private def batches (s : String) : Except String (List Batch) := do
  if s == "verified-zero-encounters" then return []
  let mut seen := []
  let mut result := []
  for row in s.splitOn "," do
    let [key,day,provider,visit,units,rateKind] := row.splitOn "@" | throw "Invalid encounter batch format."
    if key.isEmpty || seen.contains key then throw "Supply distinct encounter batch identifiers."
    seen := key :: seen
    let basis ← if rateKind == "QI-2603" then pure RateBasis.memo2603 else do
      let [cents,access,id] := rateKind.splitOn "/" | throw "Supply cents/access-date/rate-document-ID for an externally verified PPS rate."
      if id.isEmpty then throw "Specify the applicable individual rate document."
      pure (.verifiedExternal (← nat cents) (← iso access))
    result := ⟨← iso day,provider,visit,← nat units,basis⟩ :: result
  return result

private def quote (args : List String) : Except String Json := do
  let [sy,sm,sd,cutoff,provider,visit,units,verified,encounters] := args | throw "Supply encounter and provider facts."
  let (rate,total) ← priceVisit ⟨← iso (sy ++ "-" ++ sm ++ "-" ++ sd)⟩ ⟨← iso cutoff⟩ provider visit
    (← nat units) (← record encounters) (verified == "yes")
  return Json.mkObj [("status","conditional_on_verified_encounters"),("pps_cents_per_visit",toJson rate),("pps_benchmark_cents",toJson total)]

private def payment (mode : Mode) (args : List String) : Except String Json := do
  let [py,pm,pd,ay,am,ad,cutoff,standard,agreed,claimRows,mcoNet,nonpps,riskIn,riskOut,incentive,
       statePaid,stateReturned,facilityData,mcoData,notice,received,filed,clock,forms,estimate] := args
    | throw "Supply the period, action, access cutoff, dated records and payment ledger."
  if !["ordinary-documented","act8-instructions","unresolved","n/a"].contains clock then throw "Verify which filing clock applies."
  let ready ← opt iso forms
  if (clock == "act8-instructions") != ready.isSome || (mode == .quarter && clock != "n/a") ||
      (mode == .annual && clock == "n/a") then throw "Verify the annual filing rule and any dated forms/instruction trigger."
  let some signedNet := mcoNet.toInt? | throw "Expected signed net MCO ledger cents."
  let m : Remittance := ⟨signedNet,← nat nonpps,← nat riskIn,← nat riskOut,← nat incentive,← nat statePaid,← nat stateReturned⟩
  let f : Facts := ⟨← record facilityData,← record mcoData,← record notice,standard == "standard-no-written-apm",
       agreed == "yes",received == "yes",← opt iso filed,ready,clock == "ordinary-documented",← opt nat estimate⟩
  let period ← iso (py ++ "-" ++ pm ++ "-" ++ pd)
  let action ← iso (ay ++ "-" ++ am ++ "-" ++ ad)
  let firstFollowingMonth := (addDays period 1)/100
  let l ← settle mode ⟨period⟩ ⟨action⟩
    ⟨← iso cutoff⟩ (← batches claimRows) m f
  return Json.mkObj [("status","conditional_on_verified_settlement"),("pps_benchmark_cents",toJson l.pps),
    ("eligible_mco_cents",toJson l.eligibleMCO),("mco_above_pps_cents",toJson (l.eligibleMCO-l.pps)),
    ("state_paid_net_cents",toJson l.stateNet),("due_to_center_cents",toJson l.dueToFacility),
    ("due_from_center_cents",toJson l.dueFromFacility),("offset_from_next_estimate_cents",toJson l.nextEstimateOffset),
    ("next_estimate_after_offset_cents",toJson l.nextEstimateRemaining),("uncollected_after_next_estimate_cents",toJson l.uncollectedAfterNextEstimate),
    ("nominal_150th_day_yyyymmdd",toJson l.nominalReportDay),
    ("quarter_reconciliation_month_yyyymm", if mode == .quarter then toJson firstFollowingMonth else Json.null),
    ("action_in_first_following_calendar_month", if mode == .quarter then toJson (action/100 == firstFollowingMonth) else Json.null)]

def runHawaiiHealthCenter (args : List String) : IO Unit := do
  let outcome := match args with
    | "hi-health-center-qi2603-medical" :: rest => quote rest
    | "hi-health-center-quarterly-wrap" :: rest => payment .quarter rest
    | "hi-health-center-annual-wrap" :: rest => payment .annual rest
    | _ => .error "Unknown Hawaiʻi health-center method."
  let packet := match outcome with
    | .ok v => v
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
  IO.println packet.compress
