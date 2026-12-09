import Rules.SourceTime
import Lean.Data.Json

namespace Rules.GroundAmbulance

def groundCodes := ["A0426","A0427","A0428","A0429","A0433","A0434"]

/-- Loaded statute miles, supplied as thousandths; bill in tenths below 100 miles and
whole miles above that boundary. At exactly 100 both conventions give the same value. -/
def billedTenths (m : Nat) := if m < 100000 then (m+99)/100 else ((m+999)/1000)*10

def firstRuralTenths (urban : Bool) (n : Nat) := if urban then 0 else min n 170

structure Trip where
  code : String
  modPair : String
  region : String
  evidence : String
  sameDestination : Bool
  count : Nat
  esrd : String
  qmb : String
  loadedThousandths : Nat
  baseFee : Nat
  shortMile : Nat
  normalMile : Nat
  baseCharge : Nat
  mileageCharge : Nat
  deductible : Nat

private def validPair (s : String) : Bool :=
  match s.toList with
  | [a,b] => "DEGHIJNPRS".toList.contains a && "DEGHIJNPRS".toList.contains b
  | _ => false

def calculate (t : Trip) : Lean.Json := Id.run do
  let stop := fun (s : String) => Lean.Json.mkObj [("status",.str s),("allowed",.null)]
  if t.evidence != "verified-covered-assigned-FFS" then return stop "coverage_or_payment_route_unresolved"
  if !groundCodes.contains t.code || !validPair t.modPair || t.count == 0 ||
      t.loadedThousandths == 0 || !["urban","rural","super-rural"].contains t.region ||
      t.baseFee == 0 || t.normalMile == 0 || t.shortMile == 0 then return stop "trip_or_fee_unresolved"
  if t.count > 1 && !t.sameDestination then return stop "multiple_patient_route_unresolved"
  let route := t.modPair.toList.any (fun c => c == 'G' || c == 'J')
  let dialysis := t.code == "A0428" && route
  if (dialysis && t.esrd != "verified-treatment") || (!dialysis && t.esrd != "not-applicable") then
    return stop "dialysis_transport_facts_unresolved"
  let miles := billedTenths t.loadedThousandths
  let short := firstRuralTenths (t.region == "urban") miles
  let rawMileage := short*t.shortMile + (miles-short)*t.normalMile
  let baseFactor := if t.count == 1 then 100 else if t.count == 2 then 75 else 60
  let esrdFactor := if dialysis then 77 else 100
  let den := 100000 * t.count
  -- Fractions of cents through the fee calculation. Preserve contractor rounding as a separate step.
  let base := t.baseFee * baseFactor * esrdFactor * 10 * t.count
  let mile := rawMileage * esrdFactor * 100
  if (t.count > 1 || dialysis) && (t.baseCharge < t.baseFee || t.mileageCharge*10 < rawMileage) then
    return stop "low_charge_special_adjustment_order_unresolved"
  let allowedBase := min base (t.baseCharge*den)
  let allowedMile := min mile (t.mileageCharge*den)
  let allowed := allowedBase+allowedMile
  let deductible := min allowed (t.deductible*den)
  let remainder := allowed-deductible
  let frac := fun (numer denominator : Nat) => Lean.Json.mkObj [("numerator",Lean.toJson numer),("denominator",Lean.toJson denominator)]
  return Lean.Json.mkObj [("status","conditional_fee_schedule"),("reported_mileage_tenths",Lean.toJson miles),
    ("first_rural_tenths",Lean.toJson short),("passengers",Lean.toJson t.count),("base_percent",Lean.toJson baseFactor),
    ("dialysis_percent_retained",Lean.toJson esrdFactor),("base_allowed_cents",frac allowedBase den),
    ("mileage_allowed_cents",frac allowedMile den),("allowed_cents",frac allowed den),("deductible_cents",frac deductible den),
    ("coinsurance_cents",frac remainder (5*den)),("medicare_before_sequestration_cents",frac (4*remainder) (5*den)),
    ("covered_cost_sharing_billable_to_QMB_cents",if t.qmb == "qmb" then 0 else .null)]

theorem rural_cap : firstRuralTenths false 171 = 170 ∧ firstRuralTenths true 171 = 0 := by decide
theorem electronic_reporting_threshold : billedTenths 99901 = 1000 ∧ billedTenths 100000 = 1000 ∧ billedTenths 100001 = 1010 := by decide
theorem fractional_mileage : billedTenths 41 = 1 ∧ billedTenths 17001 = 171 := by decide

end Rules.GroundAmbulance
