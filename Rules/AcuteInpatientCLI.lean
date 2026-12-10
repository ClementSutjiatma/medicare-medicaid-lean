import Rules.AcuteInpatient
import Rules.SourceTime
import Std.Time
import Lean.Data.Json
open Rules.AcuteInpatient Lean Std.Time

private def civil (s : String) : Option Int := do
  let _ ← Rules.SourceTime.parseDate s
  return (← (PlainDate.fromSQLDateString s).toOption).toDaysSinceUNIXEpoch.toInt
private def unresolved (reason : String) := IO.println (Json.mkObj [("status","unresolved"),("reason",toJson reason)]).compress
private def raw (l : Ledger) := Json.mkObj [
  ("wage_10000",toJson l.wage),("discharge_fraction_10000",toJson l.fraction),
  ("operating_base_cents",toJson l.drgOperating),("capital_base_cents",toJson l.drgCapital),("fixed_loss_cents",toJson l.fixedLoss),
  ("operating_threshold_nanodollars",toJson l.opThresholdNano),("capital_threshold_nanodollars",toJson l.capThresholdNano),
  ("operating_cost_nanodollars",toJson l.opCostNano),("capital_cost_nanodollars",toJson l.capCostNano),
  ("marginal_percent",toJson l.marginalPercent),("operating_outlier_cents",toJson l.opOutlier),("capital_outlier_cents",toJson l.capOutlier),
  ("operating_dsh_cents",toJson l.opDsh),("capital_dsh_cents",toJson l.capDsh),("operating_ime_cents",toJson l.opIme),
  ("capital_ime_cents",toJson l.capIme),("uncompensated_care_cents",toJson l.uc),("low_volume_cents",toJson l.lowVolume),
  ("readmissions_cents",toJson l.hrr),("vbp_cents",toJson l.vbp),("hac_reduction_cents",toJson l.hac),("total_cents",toJson l.total)]

def runAcuteInpatient (args : List String) : IO Unit := do
  let ["medicare-ipps-claim-fy2025",y,m,d,cutoff,admission,grouper,drg,weight,los,days,disp,post,special,update] := args.take 15 |
    throw <| IO.userError "Expected a final acute IPPS discharge and assigned DRG."
  let [wage,geo,exc,excGeo,ocr,ccr,oi,ci,dsh,limit,cdsh,uc,charges,lv,hrr,vbp,hac,record,scope] := args.drop 15 |
    throw <| IO.userError "Expected dated facility, outlier and quality inputs."
  let discharge := String.intercalate "-" [y,m,d]
  let [known,rid] := record.splitOn "/" | return ← unresolved "Supply the dated evidence for the final claim."
  let some [a,b,k,r] := [admission,discharge,known,cutoff].mapM civil | return ← unresolved "Verify civil dates."
  let some [g,wt,l,n,w,ge,e,eg,o,c,it,ct,ds,cd,u,ch,v,h,vb] :=
     [drg,weight,los,days,wage,geo,exc,excGeo,ocr,ccr,oi,ci,dsh,cdsh,uc,charges,lv,hrr,vbp].mapM String.toNat? |
     return ← unresolved "Verify the numeric claim and hospital factors."
  if discharge < "2024-10-01" || discharge ≥ "2025-10-01" || b < a || n != max 1 (b-a).toNat ||
    grouper != (if discharge < "2025-04-01" then "42.0" else "42.1") || scope != "yes" || k < b || k > r ||
    rid.trim.isEmpty || rid == "unknown" || drg.length != 3 || ![post,special,limit,hac].all (["yes","no"].contains ·) ||
    ((e == 0) != (eg == 0)) || (e > 0 && e < w) then return ← unresolved "Verify case coverage, grouper, table wages and available evidence."
  let utype : Rules.HospitalPricing.Update := match update with
    | "quality-ehr" => .qualityEhr | "quality-only" => .qualityOnly | "ehr-only" => .ehrOnly | "neither" => .neither | _ => .unknown
  let dtyp : Rules.HospitalPricing.Disposition := match disp with
    | "ordinary" => .ordinary | "acute" => .acute | "postacute" => .postacute | _ => .unknown
  let q : Claim := ⟨g,wt,l,n,dtyp,post=="yes",special=="yes",utype,o,c,it,ct,ds,limit=="yes",cd,u,ch,v,h,vb,hac=="yes"⟩
  match price q w ge, price q (if e == 0 then w else e) (if e == 0 then ge else eg) with
  | .ok nominal,.ok priced => IO.println (Json.mkObj [("status","conditional_on_verified_final_claim"),
      ("ordinary_wage_scenario",raw nominal),("cms_pricer_scenario",raw priced),
      ("wage_scenario_difference_cents",toJson ((priced.total : Int)-nominal.total))]).compress
  | .error reason,_ | _,.error reason => unresolved reason
