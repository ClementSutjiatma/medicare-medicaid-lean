import Rules.GroundAmbulance
open Rules.GroundAmbulance

private def visible (s : String) (start cutoff : Nat) := Id.run do
  let [date,id] := s.splitOn "/" | return false
  if id.trim.isEmpty || id == "unknown" then return false
  let some d := Rules.SourceTime.parseDate date | return false
  return start ≤ d && d ≤ cutoff

def runGroundAmbulance (args : List String) : IO Unit := do
  let [_,y,m,d,day,claim,geo,quarter,basis,code,mods,region,evidence,together,n,esrd,qmb,
       loaded,base,first,rest,baseCharge,mileCharge,deductible] := args
    | throw <| IO.userError "Expected a dated ambulance trip, pickup geography and fee basis."
  let result : Option Lean.Json := do
    let service := (← y.toNat?)*10000+(← m.toNat?)*100+(← d.toNat?)
    let cutoff ← Rules.SourceTime.parseDate day
    let q := ((← m.toNat?)-1)/3+1
    guard (service/10000 == 2025 && service ≤ cutoff && visible claim service cutoff &&
      (← quarter.toNat?) == q && ["yes","no"].contains together && ["qmb","not-qmb","unknown"].contains qmb)
    if q == 3 then
      if basis != "dated-corrected-MAC" || !visible geo 20250729 cutoff then
        return Lean.Json.mkObj [("status","July_corrected_pickup_record_required"),("allowed",.null)]
    else if basis != "published-ZIP5" || !visible geo 0 cutoff then
      return Lean.Json.mkObj [("status","pickup_geography_unresolved"),("allowed",.null)]
    return calculate ⟨code,mods,region,evidence,together=="yes",← n.toNat?,esrd,qmb,← loaded.toNat?,
      ← base.toNat?,← first.toNat?,← rest.toNat?,← baseCharge.toNat?,← mileCharge.toNat?,← deductible.toNat?⟩
  IO.println (result.getD (Lean.Json.mkObj [("status","service_claim_or_access_unresolved"),("allowed",.null)])).compress
