import Rules.LongTermHospital
import Rules.SourceTime
import Lean.Data.Json
import Std.Time

open Rules.LongTermHospital Lean Std.Time

private def dayNumber (s : String) : Option Int := do
  let _ ← Rules.SourceTime.parseDate s
  return (← (PlainDate.fromSQLDateString s).toOption).toDaysSinceUNIXEpoch.toInt

private def pending (s : String) := IO.println (Json.mkObj [("status","unresolved"),("reason",toJson s)]).compress

def runLongTermHospital (args : List String) : IO Unit := do
  let ["medicare-ltch-pps-fy2025",y,m,d,cutoff,admission,prior,direct,icu,vent,drg,grouper,days,q,ltw,ltlos] := args.take 16 |
      throw <| IO.userError "Expected dated LTCH and prior stay inputs."
  let [ipw,iplos,wi,iw,cola,geo,imt,cmt,cdsh,dsh,beds,rural,ccr,charges,dpp,record,scope] := args.drop 16 |
      throw <| IO.userError "Expected a final LTCH claim, facility and rate inputs."
  let out := String.intercalate "-" [y,m,d]
  let [known,id] := record.splitOn "/" | return ← pending "Supply the dated claim evidence record."
  let some [a,b,r,k] := [admission,out,cutoff,known].mapM dayNumber | return ← pending "Verify all civil dates."
  let some [i,g,ds,lw,ll,pw,pl,w,jw,cl,gf,ot,ct,cd,od,bd,cr,ch] :=
      [icu,drg,days,ltw,ltlos,ipw,iplos,wi,iw,cola,geo,imt,cmt,cdsh,dsh,beds,ccr,charges].mapM String.toNat? |
      return ← pending "Verify all clinical, facility and rate factors."
  if scope != "yes" || out < "2024-10-01" || out ≥ "2025-10-01" || k < b || k > r ||
      id.trim.isEmpty || id == "unknown" || b < a || ds != max 1 (b-a).toNat || drg.length != 3 ||
      grouper != (if out < "2025-04-01" then "42.0" else "42.1") ||
      ![direct,vent,rural,dpp].all (["yes","no"].contains ·) || !["full","reduced"].contains q then
    return ← pending "Verify covered stay, prior transfer, QRP, DPP and evidence available at review."
  if prior == "none" then
    if direct == "yes" || i != 0 then return ← pending "Direct transfer and ICU history require a prior discharge."
  else
    let some p := dayNumber prior | return ← pending "Verify the preceding discharge date."
    if p > a || (direct == "yes" && a-p > 1) then return ← pending "Verify transfer timing on both claims."
  match price ⟨g,direct == "yes",i,vent == "yes",ds,q == "full",lw,ll,pw,pl,w,jw,cl,gf,ot,ct,cd,od,bd,
    rural == "yes",cr,ch,dpp == "yes"⟩ with
  | .error s => pending s
  | .ok l => IO.println (Json.mkObj [("status","conditional_on_verified_final_claim"),("route",toJson l.route),
    ("cost_cents",toJson l.cost),("ipps_full_cents",toJson l.ipFull),("ipps_comparable_cents",toJson l.ipDaily),
    ("standard_full_before_short_stay_cents",toJson l.ltFull),("short_threshold_tenths",toJson l.shortThreshold10),
    ("base_cents",toJson l.base),("outlier_threshold_cents",toJson l.threshold),("outlier_cents",toJson l.outlier),
    ("before_dpp_cents",toJson l.beforeDpp),("dpp_override",toJson (dpp == "yes")),
    ("dpp_adjustment_cents",toJson ((l.total:Int)-l.beforeDpp)),("total_cents",toJson l.total)]).compress
