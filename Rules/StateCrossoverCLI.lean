import Rules.StateCrossover
import Lean.Data.Json

open Rules.StateCrossover Lean

private def amount? (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  let some n := s.toNat? | throw <| IO.userError "Expected nonnegative cents or unknown."
  return some n

private def date? (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  let some n := Rules.SourceTime.parseDate s | throw <| IO.userError "Expected an ISO civil date or unknown."
  return some n

private def serviceClass : String → IO Service
  | "physician" => pure .physician | "article28" => pure .article28 | "ambulance" => pure .ambulance
  | "psychologist" => pure .psychologist | "mental-hygiene" => pure .mentalHygiene
  | "physician-drug" => pure .physicianDrug | "special" | "unknown" => pure .specialOrUnknown
  | _ => throw <| IO.userError "Unexpected service classification."

def runStateCrossover (args : List String) : IO Unit := do
  match args with
  | [method,y,m,d,start,finish,program,kind,facts,approved,coins,deductible,credited,cash,rate] =>
    let method ← match method with
      | "ny-qmb-part-b-coinsurance" => pure Method.general
      | "ny-qmb-physician-drug-correction" => pure Method.correctedDrug
      | _ => throw <| IO.userError "Unknown NY crossover method."
    let some service := Rules.SourceTime.parseDate (y++"-"++m++"-"++d) | throw <| IO.userError "Invalid service date."
    let member ← match program with
      | "ny-qmb" => pure Program.nyQmb | "other" => pure Program.other | "unknown" => pure Program.unknown
      | _ => throw <| IO.userError "Expected ny-qmb, other or unknown."
    let evidence ← match facts with
      | "yes" => pure Rules.MedicaidClaim.Evidence.yes | "no" => pure .no | "unknown" => pure .unknown
      | _ => throw <| IO.userError "Expected yes, no or unknown."
    let (some a,some c,some ded) := (← amount? approved,← amount? coins,← amount? deductible) | do
      IO.println (Json.mkObj [("status","unresolved"),("reason","Medicare approved amount, coinsurance and deductible are required.")]).compress
      return
    let line := Line.mk (← date? start) (← date? finish) member (← serviceClass kind) evidence a c ded
      (← amount? credited) (← amount? cash) (← amount? rate)
    let result := match settle method service line with
      | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
      | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),("basis",reprStr l.basis),
          ("gross_medicare_cents",toJson l.grossMedicare),("ny_comparison_cents",toJson l.medicareForNy),
          ("medicare_cash_cents",toJson l.medicareCash),("medicaid_cents",toJson l.medicaid),
          ("beneficiary_cents",toJson l.beneficiary),("provider_cash_cents",toJson l.providerCash),
          ("protected_unpaid_coinsurance_cents",toJson l.protectedUnpaidCoinsurance)]
    IO.println result.compress
  | _ => throw <| IO.userError "Invalid NY crossover arguments."
