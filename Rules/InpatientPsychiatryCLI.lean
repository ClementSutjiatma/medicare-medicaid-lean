import Rules.InpatientPsychiatry
import Rules.SourceTime
import Lean.Data.Json
import Std.Time

open Rules.InpatientPsychiatry Lean Std.Time

private def calendar (value : String) : Option Int := do
  let _ ← Rules.SourceTime.parseDate value
  let d ← (PlainDate.fromSQLDateString value).toOption
  pure d.toDaysSinceUNIXEpoch.toInt

private def unknown (reason : String) := IO.println (Json.mkObj [("status","unresolved"),("reason",toJson reason)]).compress

def runInpatientPsychiatry (args : List String) : IO Unit := do
  let ["medicare-ipf-pps-fy2025",y,m,d,cutoff,admission,days,prior,age,drg,fallback,groups,ed,source,
       quality,ect,wage,cola,rural,teach,ccr,ccrBasis,charges,record,scope] := args |
    throw <| IO.userError "Expected an IPF discharge record, fiscal-year factors and covered charges."
  let out := String.intercalate "-" [y,m,d]
  let some [start,stop,review] := [admission,out,cutoff].mapM calendar | return ← unknown "Verify civil dates."
  let [onDate,id] := record.splitOn "/" | return ← unknown "Supply YYYY-MM-DD/record-id."
  let some known := calendar onDate | return ← unknown "Verify the claim evidence date."
  if scope != "yes" || id.trim.isEmpty || id == "unknown" || known < stop || known > review ||
      start > stop || out < "2024-10-01" || out ≥ "2025-10-01" then
    return ← unknown "Verify this final covered IPF bill, original admission and the evidence available at review."
  let some [n,p,a,g,b,e,w,c,r,t,h,ch] := [days,prior,age,drg,fallback,ect,wage,cola,rural,teach,ccr,charges].mapM String.toNat? |
    return ← unknown "Verify clinical, facility, covered charge and day facts."
  if n > max 1 (stop-start).toNat || drg.length != 3 || !["yes","no"].contains ed ||
      !["D","other"].contains source || !["full","reduced"].contains quality then
    return ← unknown "Verify billable dates, established MS-DRG, emergency department, admission source and QRP."
  let isRural := r == 1170
  if ccrBasis == "provider" then
    if 10*h > (if isRural then 23181 else 18287) then
      return ← unknown "Verify the national median or a separately authorized CCR."
  else if !["above-ceiling","new-no-first-report","mac-incomplete"].contains ccrBasis ||
      h != (if isRural then 572 else 420) then
    return ← unknown "A documented national median basis and the geographic median must agree."
  let some gs := (if groups == "none" then [] else groups.splitOn ",").mapM String.toNat? |
    return ← unknown "Verify secondary diagnosis/procedure categories in claim order."
  match price ⟨n,p,a,g,b,gs,ed == "yes",source == "D",quality == "full",e,w,c,r,t,h,ch⟩ with
  | .error reason => unknown reason
  | .ok l => IO.println (Json.mkObj [("status","conditional_on_verified_final_claim"),
      ("age_factor_100",toJson l.age),("drg_factor_100",toJson l.drg),("comorb_factor_10000",toJson l.comorb),
      ("wage_adjusted_base_cents",toJson l.wageBase),("adjusted_per_diem_cents",toJson l.perDiem),
      ("federal_cents",toJson l.federal),("teaching_cents",toJson l.teaching),("ect_cents",toJson l.ect),
      ("outlier_threshold_cents",toJson l.threshold),("estimated_cost_cents",toJson l.cost),("ccr_basis",toJson ccrBasis),
      ("outlier_cents",toJson l.outlier),("total_cents",toJson l.total)]).compress
