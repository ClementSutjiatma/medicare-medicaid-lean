import Rules.PacificCrossover
import Lean.Data.Json

open Rules.PacificCrossover Lean

private def amount (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  let some n := s.toNat? | throw <| IO.userError "Expected nonnegative cents or unknown."
  return some n

private def date (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  let some n := Rules.SourceTime.parseDate s | throw <| IO.userError "Expected an ISO civil date or unknown."
  return some n

def runPacificCrossover (args : List String) : IO Unit := do
  match args with
  | [method,y,m,d,start,finish,program,kind,facts,allowed,deductible,coinsurance,comparison,cash,rate] =>
    let state ← match method with
      | "ca-qmb-part-b-crossover" => pure State.california
      | "wa-qmb-part-b-crossover" => pure State.washington
      | _ => throw <| IO.userError "Unknown Pacific state crossover method."
    let some service := Rules.SourceTime.parseDate (y++"-"++m++"-"++d) | throw <| IO.userError "Invalid service date."
    let member ← match program with
      | "ca-qmb" => pure Program.caQmb | "wa-qmb" => pure Program.waQmb
      | "unknown" | "other" => pure Program.otherOrUnknown
      | _ => throw <| IO.userError "Unrecognized program."
    let serviceKind ← match kind with
      | "professional" => pure Service.professional | "nursing-facility" => pure Service.nursingFacility
      | "fqhc" => pure Service.fqhc | "unknown" | "other" => pure Service.otherOrUnknown
      | _ => throw <| IO.userError "Unrecognized claim class."
    let evidence ← match facts with
      | "yes" => pure Rules.MedicaidClaim.Evidence.yes | "no" => pure .no | "unknown" => pure .unknown
      | _ => throw <| IO.userError "Expected yes, no or unknown."
    let claim := Claim.mk (← date start) (← date finish) member serviceKind evidence (← amount allowed)
      (← amount deductible) (← amount coinsurance) (← amount comparison) (← amount cash) (← amount rate)
    let result := match settle state service claim with
      | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
      | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),("basis",reprStr l.basis),
          ("medicare_allowance_less_cost_sharing_cents",toJson l.medicareAllowanceLessCostSharing),
          ("state_comparison_cents",toJson l.stateComparison),("medicare_cash_cents",toJson l.medicareCash),
          ("medicaid_cents",toJson l.medicaid),("beneficiary_cents",toJson l.beneficiary),
          ("provider_cash_cents",toJson l.providerCash),("protected_unpaid_cost_sharing_cents",toJson l.protectedUnpaidCostSharing)]
    IO.println result.compress
  | _ => throw <| IO.userError "Missing Pacific crossover claim fields."
