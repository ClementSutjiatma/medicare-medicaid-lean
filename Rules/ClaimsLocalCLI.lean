import Rules.LocalCoverage

open Rules.LocalCoverage

private def nationalRoute : String → IO NationalRoute
  | "local" => pure .localDiscretion
  | "national" => pure .nationalControls
  | "unknown" => pure .unresolved
  | _ => throw <| IO.userError "National route must be local, national or unknown."

private def indication : String → IO Indication
  | "initial-at-risk-ckd3a" => pure .initialAtRiskCkd3a
  | "repeat" => pure .repeatTesting
  | "other" => pure .otherIndication
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use initial-at-risk-ckd3a, repeat, other or unknown."

private def evidence : String → IO Documentation
  | "yes" => pure .confirmed
  | "no" => pure .incomplete
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Supply yes, no or unknown for the documentation finding."

def runLocalCoverage (args : List String) : IO Unit := do
  match args with
  | ["medicare-palmetto-vitamin-d", contractor, route, condition, icd, order, prerequisites, charge] =>
    let some cents := charge.toNat? | throw <| IO.userError "Charge must be nonnegative whole cents."
    let result := alabamaInitialAssay contractor (← nationalRoute route) (← indication condition) icd
      (← evidence order) (← evidence prerequisites) cents
    IO.println s!"Alabama Part B independent lab, one unit (USD cents): {repr result}"
  | _ => throw <| IO.userError "Unknown local coverage method or incorrect number of inputs."
