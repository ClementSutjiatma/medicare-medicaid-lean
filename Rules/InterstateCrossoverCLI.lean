import Rules.InterstateCrossover
import Lean.Data.Json

open Rules.InterstateCrossover Lean

private def number (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents.") .ok
private def iso (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected an ISO civil date.") .ok

private def details (method : String) : Except String (Route × String) := do
  match method with
  | "ky-qmb-part-b-crossover" => pure (.kentucky,"ky-qmb-plus")
  | "nc-qmb-part-b-crossover" => pure (.northCarolina,"nc-qmb-plus")
  | "ok-qmb-part-b-crossover" => pure (.oklahoma,"ok-qmb-plus")
  | "ok-qmb-dialysis-2016" => pure (.oklahoma2016,"ok-qmb-plus")
  | "or-qmb-part-b-crossover" => pure (.oregon,"or-qmb-plus")
  | "tn-qmb-professional-2015" => pure (.tennessee2015,"tn-qmb-plus")
  | _ => throw "Unknown crossover method."

private def price (args : List String) : Except String Ledger := do
  let [method,y,m,d,cutoff,start,finish,program,service,facts,record,allowed,ded,coins,credited,cash,other,fee,charge] := args
    | throw "Expected all state crossover fields."
  let (route, requiredProgram) ← details method
  if program != requiredProgram then throw "Verify full-benefit QMB enrollment in the named state."
  let kind ← match service with
    | "ordinary-professional" => pure Service.professional
    | "verified-outside-ky-listed-categories" => pure Service.coveredOutsideKentuckyList
    | "fbde-part-b-pharmacy" => pure Service.partBPharmacy
    | "dialysis" => pure Service.dialysis
    | "transportation" => pure Service.transportation
    | "ihs-clinic" => pure Service.ihs
    | "verified-medicare-only" => pure Service.medicareOnly
    | _ => throw "Verify the supported provider and service class."
  let [date, id] := record.splitOn "/" | throw "Expected record date/identifier."
  if id.isEmpty then throw "Supply the dated claim record identifier."
  let rate ← if fee == "unknown" then pure none else some <$> number fee
  let c : Claim := ⟨← iso start, ← iso finish, ← iso date, facts == "yes", kind,
    ← number allowed, ← number ded, ← number coins, ← number credited, ← number cash, ← number other, rate, ← number charge⟩
  settle route ⟨← iso (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← iso cutoff⟩ c

def runInterstateCrossover (args : List String) : IO Unit := do
  let packet := match price args with
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
    | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),
        ("medicaid_cents",toJson l.medicaidCents),("beneficiary_cents",toJson l.beneficiaryCents),
        ("provider_cash_cents",toJson l.providerCash),("protected_unpaid_cost_sharing_cents",toJson l.uncollectedSharing)]
  IO.println packet.compress
