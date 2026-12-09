import Rules.ClinicCrossover
import Lean.Data.Json

open Rules.ClinicCrossover Lean

private def nat (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents.") .ok
private def iso (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected an ISO civil date.") .ok
private def rate (s : String) : Except String (Option Nat) := if s == "unknown" then pure none else some <$> nat s

private def methodDetails : String → Except String (Route × String)
  | "wy-fqhc-before-march-2020" | "wy-fqhc-processing-march-2020" => pure (.wyoming,"wy")
  | "hi-qmb-part-b-provider" => pure (.hawaii,"hi")
  | "dc-qmb-part-b-crossover" => pure (.districtB,"dc")
  | "dc-qmb-part-a-coinsurance" => pure (.districtA,"dc")
  | "mo-qmb-outpatient-hospital" => pure (.missouri,"mo")
  | "la-qmb-pharmacy-may-2009" => pure (.louisiana2009,"la")
  | _ => throw "Unknown state crossover method."

private def classOf : String → Except String Service
  | "independent-office" => pure .physician
  | "outpatient-hospital" => pure .outpatientHospital
  | "public-dmh-outpatient" => pure .dmhPublicHospital
  | "fqhc" => pure .healthCenter
  | "eligible-offsite-fqhc-rhc" => pure .offsiteHealthCenter
  | "medicare-only" => pure .medicareOnly
  | "fqhc-covered-physician-drug" => pure .drug
  | "fqhc-medicare-only-physician-drug" => pure .medicareOnlyDrug
  | "district-apdrg" => pure .districtDRG
  | "district-non-apdrg-single-day" => pure .districtPerDiem
  | "ltc-diabetic-supplies-in-per-diem" => pure .bundledSupplies
  | "covered-pharmacy-part-b-drug" => pure .pharmacyDrug
  | _ => throw "Select a reviewed provider and service class."

private def calculate (args : List String) : Except String Ledger := do
  let [method,sy,sm,sd,py,pm,pd,cutoff,start,finish,program,kind,scope,record,allowed,ded,coins,credit,cash,fee,drg] := args
    | throw "Expected service, processing and source review dates and all claim fields."
  let (route,state) ← methodDetails method
  if program != state ++ "-qmb-plus" then throw "Verify dated full-benefit QMB coverage in the selected jurisdiction."
  let [date,id] := record.splitOn "/" | throw "Expected record date/identifier."
  if id.isEmpty then throw "Supply an adjudication record identifier."
  let c : Claim := ⟨← iso start, ← iso finish, ← iso date, scope == "yes", ← classOf kind,
    ← nat allowed, ← nat ded, ← nat coins, ← nat credit, ← nat cash, ← rate fee, ← rate drg⟩
  let processing ← iso (py ++ "-" ++ pm ++ "-" ++ pd)
  if (method == "wy-fqhc-before-march-2020" && processing ≥ 20200301) ||
      (method == "wy-fqhc-processing-march-2020" && processing < 20200301) then
    throw "Use the Wyoming method matching the adjudication or adjustment date."
  settle route ⟨← iso (sy ++ "-" ++ sm ++ "-" ++ sd)⟩ ⟨processing⟩ ⟨← iso cutoff⟩ c

def runClinicCrossover (args : List String) : IO Unit := do
  let packet := match calculate args with
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
    | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),("medicaid_cents",toJson l.medicaid),
        ("beneficiary_cents",toJson l.beneficiary),("provider_cash_cents",toJson l.providerCash),
        ("protected_unpaid_cost_sharing_cents",toJson l.protectedSharing),("wyoming_plan_comparator_cents",toJson l.wyPlanAmount)]
  IO.println packet.compress
