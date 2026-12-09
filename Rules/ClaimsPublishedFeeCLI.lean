import Rules.PublishedFee

open Rules.PublishedFee

/-- This interface takes a supplied schedule price. `scripts/published_fee.py`
looks it up in the verified CMS release and reports row provenance. -/
def runPublishedFee (args : List String) : IO Unit := do
  match args with
  | ["medicare-pfs-published-2025-jan", fee, charge, standard] =>
    let some f := fee.toNat? | throw <| IO.userError "Supply a fee in whole nonnegative cents."
    let some c := charge.toNat? | throw <| IO.userError "Supply a charge in whole nonnegative cents."
    let basis ← match standard with
      | "yes" => pure StandardLine.confirmed
      | "no" => pure StandardLine.outsideScope
      | "unknown" => pure StandardLine.unknown
      | _ => throw <| IO.userError "Standard line must be yes, no or unknown."
    IO.println s!"Conditional on supplied schedule price and claim facts: {repr (calculate f c basis)}"
  | _ => throw <| IO.userError "Unknown published fee method or incorrect number of inputs."
