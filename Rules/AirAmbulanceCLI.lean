import Rules.AirAmbulance
open Rules.AirAmbulance

private def observed (s : String) (minDay maxDay : Nat) := Id.run do
  let [raw,key] := s.splitOn "/" | return false
  let some d := Rules.SourceTime.parseDate raw | return false
  return !key.trim.isEmpty && key != "unknown" && minDay ≤ d && d ≤ maxDay

def runAirAmbulance (args : List String) : IO Unit := do
  let (history,rest) := args.splitAt 14
  let [_,y,m,d,day,record,pickup,basis,edition,code,mileage,scenario,need,hospital] := history
    | throw <| IO.userError "Expected dated air transport and source history."
  let (details,prices) := rest.splitAt 7
  let [ql,region,qmb,evidence,n,actual,approved] := details
    | throw <| IO.userError "Expected air coverage, passenger and distance facts."
  let [ub,rb,um,rm,bc,mc,deductible] := prices
    | throw <| IO.userError "Expected base and mileage rows and beneficiary amounts."
  let printUnresolved := IO.println (Lean.Json.mkObj [("status","service_or_evidence_date_unresolved"),("allowed_cents",.null)]).compress
  let some nums := [y,m,d,edition,n,actual,approved].mapM String.toNat? | printUnresolved
  let [year,month,dom,fileQuarter,count,flown,covered] := nums | printUnresolved
  let some fees := [ub,rb,um,rm,bc,mc,deductible].mapM String.toNat? | printUnresolved
  let [urbanBase,ruralBase,urbanMile,ruralMile,baseCharge,mileCharge,remaining] := fees | printUnresolved
  let some cutoff := Rules.SourceTime.parseDate day | printUnresolved
  let service := year*10000+month*100+dom
  let q := (month-1)/3+1
  let geoOK := if q == 3 then basis == "dated-corrected-MAC" && observed pickup 20250729 cutoff
    else basis == "published-ZIP5" && observed pickup 0 cutoff
  if year != 2025 || fileQuarter != q || !observed record service cutoff || !geoOK then
    return ← printUnresolved
  let t : Flight := ⟨code,mileage,scenario,need,hospital,ql,region,qmb,evidence,count,flown,covered,
    urbanBase,ruralBase,urbanMile,ruralMile,baseCharge,mileCharge,remaining⟩
  IO.println (calculate t).compress
