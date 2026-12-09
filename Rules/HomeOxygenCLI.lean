import Rules.HomeOxygen
import Lean.Data.Json

open Rules.HomeOxygen

private def identified (s : String) := do
  let [text,id] := s.splitOn "/" | none
  guard (!id.trim.isEmpty && id != "unknown")
  Rules.SourceTime.parseDate text

def runHomeOxygen (args : List String) : IO Unit := do
  let _ :: year :: month :: day :: cutoff :: start :: initiation :: anchor :: claimRecord :: ledgerRecord ::
      ledger :: code :: modifiers :: context :: eligible :: outcome :: rest := args
    | throw <| IO.userError "Expected a home oxygen rental claim and complete component rental history."
  let abg :: saturation :: assoc :: hct :: testDay :: initialEvaluation :: testRecord :: location :: discharge :: continued ::
      repeatTest :: repeatEvaluation :: newOrder :: continuedRecord :: mobility :: flow := rest
    | throw <| IO.userError "Expected oxygen qualification and continued-payment documentation."
  let [dayFlow,nightFlow,fee,rateKnown,charge,deductible] := flow
    | throw <| IO.userError "Expected the prescribed flow, fee, charge and deductible."
  let num := fun (s : String) => s.toNat?.getD 0
  let dt := Rules.SourceTime.parseDate
  let s := num year * 10000 + num month * 100 + num day
  let c : Claim := ⟨s,(dt cutoff).getD 0,(dt start).getD 0,(dt initiation).getD 0,(dt anchor).getD 0,
    identified claimRecord,identified ledgerRecord,ledger,code,modifiers,context,eligible,outcome,abg,
    saturation,assoc,hct.toNat?,dt testDay,dt initialEvaluation,identified testRecord,location,dt discharge,continued,dt repeatTest,
    dt repeatEvaluation,dt newOrder,identified continuedRecord,mobility,dayFlow.toNat?,nightFlow.toNat?,fee.toNat?,dt rateKnown,
    charge.toNat?,deductible.toNat?⟩
  let r := price c
  IO.println (Lean.Json.mkObj [("status",.str r.status),("group",.str r.group),("prior_paid_months",Lean.toJson r.paidMonths),
    ("allowed_cents",Lean.toJson r.allowed),("applied_deductible_cents",Lean.toJson r.appliedDeductible),
    ("calculated_coinsurance_cents",Lean.toJson r.coinsurance),
    ("medicare_before_sequestration_cents",Lean.toJson r.medicareBeforeSequestration)]).compress
