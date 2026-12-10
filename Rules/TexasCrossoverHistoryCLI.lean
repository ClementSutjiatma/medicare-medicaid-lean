import Lean.Data.Json
import Rules.TexasCrossoverHistory
open Lean Rules.SourceTime Rules.TexasCrossoverHistory

private def date (s : String) := (parseDate s).elim (Except.error "Invalid calendar date.") Except.ok
private def n (s : String) := s.toNat?.elim (Except.error "Use nonnegative integer cents or counts.") Except.ok
private def claimDay (obs : String) : Except String Nat := do
  let [dt,id] := obs.splitOn "/" | throw "Supply a dated, identified ledger."
  if id.trim.isEmpty || id == "unknown" then throw "Identify the dated ledger."
  date dt
private def classification : String → Option Kind
  | "ordinary" => some .ordinary | "psychiatrist-psychologist-lcsw" => some .mentalThree
  | "physician-R0070" | "physician-R0075" => some .xrayTransport
  | "emergency-ambulance" => some .emergencyAmbulance | "hospital-transfer" => some .hospitalTransfer
  | "other-qualified-ambulance" => some .otherAmbulance | "renal-facility" => some .renalFacility | _ => none
private def tag : Basis → String
  | .ordinaryCap => "ordinary_cap" | .deductibleFloor => "deductible_floor"
  | .fullSharing => "full_sharing" | .combined95 => "95_percent_of_combined_sharing"
  | .coinsurance95 => "deductible_plus_95_percent_coinsurance"

private def calculateLine (name : String) (args : List String) : Except String Json := do
  if name == "medicare-jh-portable-xray-annual-rate" then
    let [y,m,d,cutoff,state] := args | throw "Supply a date and jurisdiction H state."
    let period ← date (y++"-"++m++"-"++d)
    let _ ← date cutoff
    let some amount := localRate ⟨period⟩ state | throw "State or calendar year outside the published schedule."
    return Json.mkObj [("status","published_local_trip_rate"),("published_trip_fee_cents",toJson amount)]
  let y::m::dd::cutoff::verified::record::rest := args | throw "Supply separate service and reviewer dates, verified facts and evidence."
  let day ← date (y++"-"++m++"-"++dd)
  let seen ← claimDay record
  if seen < day || seen > (← date cutoff) then throw "Evidence must be available by the cutoff and include the service."
  if name == "medicare-portable-xray-transport-allocation" then
    let [p,b,state,code,modif,site,units] := rest | throw "Supply the complete single-trip patient census, local fee and line classification."
    let pts ← n p
    let ffs ← n b
    let some allowed := localRate ⟨day⟩ state | throw "Select a documented jurisdiction H state."
    if day < 20250601 || day ≥ 20250701 || verified != "verified-one-actual-trip" ||
       site != "equipment-transported-radiology-served" || units != "1" || ffs == 0 || ffs > pts || allowed == 0 then
      throw "Verify reviewed period, actual equipment transport, complete payer census, local MAC fee and ordinary one-unit radiology lines."
    let some t := trip pts | throw "The trip needs at least one patient."
    if code != t.code || modif != t.modifier then throw "The reported code and modifier do not match the complete trip census."
    return Json.mkObj [("status","conditional_local_trip_allocation"),("code",toJson t.code),("modifier",toJson t.modifier),
      ("published_trip_fee_cents",toJson allowed),("per_patient_cent_numerator",toJson allowed),("denominator",toJson t.denominator),
      ("part_b_line_sum_cent_numerator",toJson (allowed*ffs)),("part_b_line_sum_exceeds_one_trip_fee",toJson (decide (ffs>t.denominator))),
      ("verified_overpayment_cents",Json.null)]
  let [cls,fee,allowed,ded,coins,credit,cash] := rest | throw "Supply class, compared fee and dated Part B remittance amounts."
  if verified != "verified-tx-full-benefit-qmb-assigned-ffs" then throw "Verify Texas full-benefit QMB, assignment, Medicaid FFS, coverage, provider identity and single final claim."
  let d ← n ded; let c ← n coins; let med ← n credit; let a ← n allowed; let paid ← n cash
  let f ← if fee == "unknown" then pure none else some <$> n fee
  if a == 0 || d+c > a || med > a-(d+c) || paid > med then throw "Verify Medicare allowances, payer credit and cash."
  if name == "tx-portable-xray-crossover" then
    if day < 20250601 || day ≥ 20250701 then throw "Outside the reviewed Texas manual month."
    let [who,code] := cls.splitOn "/" | throw "Identify renderer and the actual transported-equipment code."
    if !["R0070","R0075"].contains code then throw "Requires the covered transport line itself."
    if who == "physician" then return Json.mkObj [("status","full_sharing"),("state_cents",toJson (d+c)),("beneficiary_cents",toJson 0)]
    if who != "independent-supplier" then throw "The rendering provider classification is unresolved."
    let ordinary := f.map (fun rate => Rules.SouthernCrossover.texasProfessionalAmount d c rate med)
    return Json.mkObj [("status","provider_scope_unresolved"),("plan_code_reading_state_cents",toJson (d+c)),
      ("manual_if_ordinary_state_cents",toJson ordinary),("state_cents",Json.null),("beneficiary_cents",toJson 0)]
  if name != "tx-historical-part-b-crossover" then throw "Unknown Texas crossover method."
  let some kind := classification cls | throw "Unsupported historical class."
  let some rule := basis ⟨day⟩ kind | throw "Outside the 2012–13 plan editions."
  if (rule == .ordinaryCap || rule == .deductibleFloor) && f.isNone then throw "Supply the verified matched Medicaid allowance."
  let some amount := stateAmount rule d c (f.getD 0) med | throw "The exact renal calculation falls between cents. Verify rounding on the remittance."
  return Json.mkObj [("status","historical_texas_plan_calculation"),("basis",toJson (tag rule)),("state_cents",toJson amount),
    ("beneficiary_cents",toJson 0),("provider_receipts_cents",toJson (paid+amount))]

def runTexasCrossoverHistory (args : List String) : IO Unit := do
  let r := match args with | name :: xs => calculateLine name xs | _ => .error "Unknown method."
  IO.println (match r with | .ok j => j | .error why => Json.mkObj [("status","unresolved"),("reason",toJson why)]).compress
