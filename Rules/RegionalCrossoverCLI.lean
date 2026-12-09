import Rules.RegionalCrossover
import Lean.Data.Json

open Rules.RegionalCrossover Lean

private def number (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents.") .ok
private def iso (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected an ISO civil date.") .ok

private def details (method : String) : Except String (Route × String) := do
  match method with
  | "ar-qmb-part-b-crossover" => pure (.arkansas,"ar-qmb-plus")
  | "ar-qmb-hospital-outpatient-2013" => pure (.arkansas2013,"ar-qmb-plus")
  | "ar-qmb-hospital-outpatient-2014" => pure (.arkansas2014,"ar-qmb-plus")
  | "md-qmb-part-b-crossover" => pure (.maryland,"md-qmb-plus")
  | "mt-qmb-part-b-crossover" => pure (.montana,"mt-qmb-plus")
  | "ut-qmb-part-b-crossover" => pure (.utah,"ut-qmb-plus")
  | "va-qmb-part-b-crossover" => pure (.virginia,"va-qmb-plus")
  | _ => throw "Unknown crossover method."

private def price (args : List String) : Except String Result := do
  let [method,y,m,d,cutoff,start,finish,program,service,facts,record,allowed,ded,coins,credited,cash,other,fee] := args
    | throw "Expected all state crossover fields."
  let (route, requiredProgram) ← details method
  if program != requiredProgram then throw "Verify full-benefit QMB enrollment in the named state."
  let kind ← match service with
    | "ordinary-professional" => pure Service.physician
    | "ordinary-hospital-outpatient" => pure Service.hospitalOutpatient
    | "hospital-outpatient-dialysis" => pure Service.facilityDialysis
    | "verified-maryland-exception" => pure Service.marylandListed
    | "verified-medicare-only" => pure Service.medicareOnly
    | "verified-utah-unpriced-code" => pure Service.utahUnpriced
    | "utah-nf-incomplete-hcpcs" => pure Service.utahNursingMissingCodes
    | _ => throw "Verify the supported provider and service class."
  let [date, id] := record.splitOn "/" | throw "Expected record date/identifier."
  if id.isEmpty then throw "Supply the dated claim record identifier."
  let rate ← if fee == "unknown" then pure none else some <$> number fee
  let c : Claim := ⟨← iso start, ← iso finish, ← iso date, facts == "yes", kind,
    ← number allowed, ← number ded, ← number coins, ← number credited, ← number cash, ← number other, rate⟩
  settle route ⟨← iso (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← iso cutoff⟩ c

private def units (args : List String) : Except String Nat := do
  let [_,y,m,d,cutoff,record,facts,numerator,denominator] := args | throw "Supply the dated Utah unit facts."
  let [date,id] := record.splitOn "/" | throw "Supply a dated claim record identifier."
  if id.isEmpty then throw "Supply the claim record identifier."
  convertUtah ⟨← iso (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← iso cutoff⟩ (← iso date)
    (← number numerator) (← number denominator) (facts == "yes")

def runRegionalCrossover (args : List String) : IO Unit := do
  if args.head? == some "ut-qmb-anesthesia-units" then
    let packet := match units args with
      | .ok n => Json.mkObj [("status","units_selected"),("medicaid_units", toJson n)]
      | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
    IO.println packet.compress
    return
  let packet := match price args with
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
    | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),
        ("medicaid_cents",toJson l.stateCents),("beneficiary_cents",toJson l.beneficiaryCents),
        ("provider_cash_cents",toJson l.providerCash),("protected_unpaid_cost_sharing_cents",toJson l.protectedRemainder)]
  IO.println packet.compress
