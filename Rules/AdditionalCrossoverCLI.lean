import Rules.AdditionalCrossover
import Lean.Data.Json

open Rules.AdditionalCrossover Lean

private def cents (s : String) : Except String Nat :=
  s.toNat?.elim (.error "Expected nonnegative integer cents or basis points.") .ok

private def isoDay (s : String) : Except String Nat :=
  (Rules.SourceTime.parseDate s).elim (.error "Expected a valid ISO civil date.") .ok

private def parseState : String → Except String State
  | "al-qmb-part-b-crossover" | "al-qmb-plus" => pure .alabama
  | "mn-qmb-part-b-crossover" | "mn-qmb-plus" => pure .minnesota
  | "oh-qmb-part-b-hospital-crossover" | "oh-qmb-plus" => pure .ohio
  | _ => throw "Expected a supported state method and full-benefit QMB program."

private def classOf : String → Except String Service
  | "ordinary-professional" => pure .ordinaryProfessional
  | "ambulance" => pure .ambulance
  | "hospital-outpatient" => pure .hospitalOutpatient
  | "psychologist-mental-health" => pure .psychologistMentalHealth
  | "psychiatrist" => pure .psychiatrist
  | "mental-health-aprn" => pure .psychiatricAPRN
  | "esrd-dialysis" => pure .esrdDialysis
  | _ => throw "Verify the supported service classification."

private def price (args : List String) : Except String Decision := do
  let [method,y,m,d,cutoff,start,finish,program,kind,facts,record,allowed,ded,coins,copay,
       credited,cash,other,fee,percentage] := args | throw "Expected all state crossover fields."
  let [known, identifier] := record.splitOn "/" | throw "Expected a dated adjudication record and identifier."
  if identifier.isEmpty then throw "Supply the adjudication record identifier."
  if !program.endsWith "-qmb-plus" then throw "Verify full-benefit QMB coverage in the state."
  let rate ← match fee with
    | "unknown" => pure Rate.unknown | "agency-unable" => pure Rate.agencyUnable
    | s => Rate.payable <$> cents s
  let pct ← if percentage == "unknown" then pure none else some <$> cents percentage
  let l : Line := ⟨← parseState program, ← isoDay start, ← isoDay finish, ← isoDay known,
    facts == "yes", ← classOf kind, ← cents allowed, ← cents ded, ← cents coins, ← cents copay,
    ← cents credited, ← cents cash, ← cents other, rate, pct⟩
  decide (← parseState method) ⟨← isoDay (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← isoDay cutoff⟩ l

def runAdditionalCrossover (args : List String) : IO Unit := do
  let result := match price args with
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
    | .ok (.agencyDecisionNeeded full) => Json.mkObj [("status","state_discretion_unresolved"),
        ("medicaid_cents",Json.null),("permitted_full_sharing_cents",toJson full),("beneficiary_cents",0)]
    | .ok (.priced l) => Json.mkObj [("status","conditional_on_verified_claim"),("basis",reprStr l.basis),
        ("medicaid_cents",toJson l.medicaid),("beneficiary_cents",toJson l.beneficiary),
        ("provider_cash_cents",toJson l.providerCash),("protected_unpaid_cost_sharing_cents",toJson l.protectedResidual)]
  IO.println result.compress
