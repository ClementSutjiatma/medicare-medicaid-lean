import Rules.PlanPayments
open Rules.PlanPayments

private def centsOrNat (s : String) : IO Nat := do
  let some n := s.toNat? | throw <| IO.userError s!"Expected unsigned integer, received {s}"
  return n

def runPlanClaim (args : List String) : IO Unit := do
  match args with
  | ["ma-local-rebate", bid, benchmark, rating, qualifyingNew] =>
    let r ← if rating == "unknown" then pure none else some <$> centsOrNat rating
    unless qualifyingNew == "yes" || qualifyingNew == "no" do
      throw <| IO.userError "qualifying_new must be yes or no"
    let cents := localMARebate (← centsOrNat bid) (← centsOrNat benchmark) r (qualifyingNew == "yes")
    IO.println s!"Monthly beneficiary rebate credit (hundredths of a cent): {repr cents}"
  | ["part-d-standard-nonapplicable", prior, fill] =>
    IO.println (repr (standardDrugClaim2025 (← centsOrNat prior) (← centsOrNat fill)))
  | ["part-d-reinsurance", a, n, ac, nc, dir, advance] =>
    let r := reconcile2025 (← centsOrNat a) (← centsOrNat n) (← centsOrNat ac) (← centsOrNat nc)
      (← centsOrNat dir) (← centsOrNat advance)
    match r with
    | some v =>
      IO.println s!"Final subsidy (cents): {v.numerator}/{v.denominator}"
      IO.println s!"CMS net to sponsor (cents, negative for recovery): {v.netNumerator}/{v.denominator}"
    | none => IO.println "Unresolved denominator or out-of-domain costs."
  | _ => throw <| IO.userError "Invalid Medicare plan calculation or inputs."
