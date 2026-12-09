import Rules.AccessReview
open Rules.AccessReview
private def readFact : String → IO Evidence
  | "yes" => pure .yes | "no" => pure .no | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use yes, no or unknown."
private def num (s : String) : IO Nat := do
  let some n := s.toNat? | throw <| IO.userError "Expected a nonnegative amount."
  return n
private def category (s : String) : IO Category := do
  let [name,base,supp,med,before,after] := s.splitOn "/"
    | throw <| IO.userError "Use label/base/supplemental/Medicare/before/after for each category."
  return ⟨name,← num base,← num supp,← num med,← num before,← num after⟩
def runAccessReview (args : List String) : IO Unit := do
  match args with
  | ["medicaid-spa-access-review",inScope,allRows,concerns,rows] =>
    let groups ← if rows == "unknown" then pure [] else (rows.splitOn ",").mapM category
    match assess (← readFact inScope) (← readFact allRows) (← readFact concerns) groups with
    | .additionalAnalysis failed concernsAddressed =>
      let status := match concernsAddressed with
        | .yes => "addressed"
        | .no => "unmitigated concerns documented"
        | .unknown => "unknown"
      IO.println s!"additionalAnalysis. Categories failing a threshold = {repr failed}. Public-process concerns = {status}."
    | result => IO.println (repr result)
  | _ => throw <| IO.userError "Invalid Medicaid proposed rate change evidence."
