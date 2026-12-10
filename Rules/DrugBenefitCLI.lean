import Rules.DrugBenefit
open Rules.DrugBenefit

private def amount (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected nonnegative integer cents."
private def drugClass : String → IO Drug
  | "non-applicable" => pure .nonApplicable | "ordinary" => pure .ordinary
  | "specified" => pure .specified | "specified-small" => pure .specifiedSmall
  | "unknown" => pure .unknown | _ => throw <| IO.userError "Unrecognized drug classification."

def runDrugBenefit (args : List String) : IO Unit := do
  match args with
  | ["part-d-four-party-allocation", drug, prior, fill] =>
    IO.println s!"Shares in hundredths of a cent: {repr (allocate (← drugClass drug) (← amount prior) (← amount fill))}"
  | ["part-d-manufacturer-discount", drug, lis, initial, cat] =>
    let subsidy ← match lis with
      | "lis" => pure Subsidy.lis | "non-lis" => pure .nonLIS | "unknown" => pure .unknown
      | _ => throw <| IO.userError "Use lis, non-lis or unknown."
    IO.println s!"Manufacturer discount in hundredths of a cent: {repr (discounts (← drugClass drug) subsidy (← amount initial) (← amount cat))}"
  | ["part-d-risk-corridor", program, target, costs] =>
    let plan ← match program with
      | "ordinary" => pure Corridor.ordinary | "individual-pdp-demo" => pure .individualPdpDemo
      | "unknown" => pure .unknown | _ => throw <| IO.userError "Supply the verified 2025 risk-corridor group."
    IO.println s!"Federal settlement in 1/2000 cents: {repr (riskShare (← amount target) (← amount costs) plan)}"
  | _ => throw <| IO.userError "Invalid Part D benefit parameters."
