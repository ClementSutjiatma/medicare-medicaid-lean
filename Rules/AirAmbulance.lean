import Rules.GroundAmbulance

namespace Rules.AirAmbulance

def mileageCode : String → Option String
  | "A0430" => some "A0435"
  | "A0431" => some "A0436"
  | _ => none

def billMiles (loaded approved : Nat) := Rules.GroundAmbulance.billedTenths (min loaded approved)

structure Flight where
  code : String
  mileage : String
  scenario : String
  necessity : String
  hospital : String
  ql : String
  region : String
  qmb : String
  evidence : String
  passengers : Nat
  loaded : Nat
  approved : Nat
  urbanBase : Nat
  ruralBase : Nat
  urbanMile : Nat
  ruralMile : Nat
  baseCharge : Nat
  mileCharge : Nat
  deductible : Nat

def calculate (t : Flight) : Lean.Json := Id.run do
  let stop := fun (s : String) => Lean.Json.mkObj [("status",.str s),("allowed_cents",.null)]
  let zero := fun (s : String) => Lean.Json.mkObj [("status",.str s),("allowed_cents",Lean.Json.mkObj [("numerator",0),("denominator",1)])]
  if t.evidence != "verified-flight" then return stop "dated_flight_facts_unresolved"
  if (mileageCode t.code).isNone || !["urban","rural","super-rural"].contains t.region ||
      !["qmb","not-qmb","unknown"].contains t.qmb then return stop "aircraft_or_geography_unresolved"
  if ["preload-weather","preflight-death-with-notice"].contains t.scenario then return zero "no_covered_air_service"
  if t.necessity == "ground-sufficient" then return stop "ground_equivalent_base_and_mileage_required"
  if t.necessity != "air-required" then return stop "medical_necessity_unresolved"
  if t.hospital == "ineligible" then return zero "destination_not_covered_for_air"
  if t.hospital != "eligible-acute" then return stop "destination_unresolved"
  let onlyBase := t.scenario == "posttakeoff-preload-death"
  if onlyBase then
    if t.ql != "QL" || t.mileage != "none" || t.loaded != 0 || t.approved != 0 ||
        t.mileCharge != 0 || t.passengers != 1 then return stop "QL_or_preload_facts_unresolved"
  else
    if !["loaded","postload-weather","postload-death"].contains t.scenario || t.ql != "none" ||
        mileageCode t.code != some t.mileage || t.loaded == 0 || t.approved == 0 ||
        t.passengers == 0 then return stop "loaded_flight_or_code_pair_unresolved"
  let useRural := t.region != "urban" && !onlyBase
  let base := if useRural then t.ruralBase else t.urbanBase
  let mile := if useRural then t.ruralMile else t.urbanMile
  if base == 0 || (!onlyBase && mile == 0) then return stop "air_rate_unresolved"
  let miles := billMiles t.loaded t.approved
  let weight := if t.passengers == 1 then 100 else if t.passengers == 2 then 75 else 60
  let den := 100*t.passengers
  let rawBase := base*weight*t.passengers
  let rawMile := mile*miles*10
  if t.passengers > 1 && (t.baseCharge < base || t.mileCharge*10 < mile*miles) then
    return stop "multiple_patient_low_charge_allocation_unresolved"
  let allowedBase := min rawBase (t.baseCharge*den)
  let allowedMile := min rawMile (t.mileCharge*den)
  let total := allowedBase+allowedMile
  let deductible := min total (t.deductible*den)
  let remainder := total-deductible
  let f := fun (n d : Nat) => Lean.Json.mkObj [("numerator",Lean.toJson n),("denominator",Lean.toJson d)]
  return Lean.Json.mkObj [("status","conditional_air_allowance"),("scenario",Lean.toJson t.scenario),
    ("rural_adjustment_applied",Lean.toJson useRural),("eligible_mileage_tenths",Lean.toJson miles),
    ("base_allowed_cents",f allowedBase den),("mileage_allowed_cents",f allowedMile den),
    ("allowed_cents",f total den),("deductible_cents",f deductible den),
    ("coinsurance_cents",f remainder (5*den)),("medicare_before_sequestration_cents",f (4*remainder) (5*den)),
    ("QMB_covered_cost_sharing_billable_cents",if t.qmb == "qmb" then 0 else .null)]

theorem wing_codes_distinct : mileageCode "A0430" ≠ mileageCode "A0431" := by decide
theorem nearer_hospital_caps_distance : billMiles 120000 90010 = 901 := by decide
end Rules.AirAmbulance
