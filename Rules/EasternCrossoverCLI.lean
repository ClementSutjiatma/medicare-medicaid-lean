import Rules.EasternCrossover
import Lean.Data.Json

open Rules.EasternCrossover Lean

private def number (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents.") .ok
private def iso (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected an ISO civil date.") .ok

private def details (method : String) : Except String (Route × String) := do
  match method with
  | "il-qmb-part-b-crossover" => pure (.il,"il-qmb-plus")
  | "pa-qmb-part-b-crossover" => pure (.pa,"pa-qmb-plus")
  | "nj-qmb-part-b-crossover" => pure (.nj,"nj-qmb-plus")
  | "ma-qmb-part-b-crossover" => pure (.ma,"ma-qmb-plus")
  | "ma-qmb-ground-ambulance-2024" => pure (.maJanuary2024,"ma-qmb-plus")
  | _ => throw "Unknown crossover method."

private def price (args : List String) : Except String Ledger := do
  let [method,y,m,d,cutoff,start,finish,program,service,facts,record,allowed,ded,coins,credited,cash,other,fee] := args
    | throw "Expected all state crossover fields."
  let (route, requiredProgram) ← details method
  if program != requiredProgram then throw "Verify full-benefit QMB enrollment in the named state."
  let kind ← match service with
    | "ordinary-professional" => pure Kind.professional
    | "verified-medicare-only" => pure Kind.uncovered
    | "ground-ambulance" => pure Kind.groundAmbulance
    | "verified-listed-pharmacy-or-dme" => pure Kind.listedPharmacyOrDME
    | _ => throw "Verify the supported provider and service class."
  let [date, id] := record.splitOn "/" | throw "Expected record date/identifier."
  if id.isEmpty then throw "Supply the dated claim record identifier."
  let rate ← if fee == "unknown" then pure none else some <$> number fee
  let c : Claim := ⟨← iso start, ← iso finish, ← iso date, facts == "yes", kind,
    ← number allowed, ← number ded, ← number coins, ← number credited, ← number cash, ← number other, rate⟩
  settle route ⟨← iso (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← iso cutoff⟩ c

def runEasternCrossover (args : List String) : IO Unit := do
  let packet := match price args with
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
    | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),("basis",reprStr l.basis),
        ("medicaid_cents",toJson l.stateCents),("beneficiary_cents",toJson l.beneficiaryCents),
        ("provider_cash_cents",toJson l.providerCash),("protected_unpaid_cost_sharing_cents",toJson l.protectedRemainder)]
  IO.println packet.compress
