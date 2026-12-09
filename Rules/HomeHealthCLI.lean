import Rules.HomeHealth

open Rules.HomeHealth

private def whole (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative whole number."

private def optionalWhole (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  return some (← whole s)

private def counts (raw : String) : IO (Option Visits) := do
  if raw == "unknown" then return none
  match raw.splitOn "/" with
  | [a,m,o,p,n,s] => return some ⟨← whole a, ← whole m, ← whole o, ← whole p, ← whole n, ← whole s⟩
  | _ => throw <| IO.userError "Expected six counts in aide/mss/ot/pt/sn/slp order."

private def quality : String → IO Quality
  | "met" => pure .met | "missed" => pure .missed | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected met, missed or unknown for HHA quality reporting."

private def firstVisit : String → IO FirstVisit
  | "initial-sn" => pure .sn | "initial-ot" => pure .ot | "initial-pt" => pure .pt
  | "initial-slp" => pure .slp | "subsequent" => pure .subsequent | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unexpected initial visit classification."

private def periodClass : String → IO PeriodClass
  | "standard" => pure .standard | "transfer" => pure .transfer
  | "same-hha-readmit" => pure .sameHhaReadmit | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unexpected partial period classification."

def runHomeHealth (args : List String) : IO Unit := do
  match args with
  | ["medicare-home-health-pdgm-2025", sy,sm,sd,ey,em,ed,elig,q,wt,t,w,v,f,p,days] =>
    unless ["standard","exception","unknown"].contains elig do
      throw <| IO.userError "Expected standard, exception or unknown for coverage and payment scope."
    match price (← whole sy) (← whole sm) (← whole sd) (← whole ey) (← whole em) (← whole ed)
        (elig == "standard") (← quality q) (← optionalWhole wt) (← optionalWhole t)
        (← optionalWhole w) (← counts v) (← firstVisit f) (← periodClass p) (← optionalWhole days) with
    | none => IO.println "Unresolved home health payment. Verify the claim scope, period, quality reporting, case classification, locality and visits."
    | some payment =>
      let branch := match payment.branch with
        | .full => "30-day PDGM" | .shortened => "Partial-period PDGM" | .lupa => "LUPA per-visit"
      IO.println s!"{branch} gross HHA payment = {payment.grossCents} cents before sequestration. Included initial-visit premium = {payment.firstVisitPremiumCents} cents. Covered visit beneficiary cost sharing = 0 cents."
  | _ => throw <| IO.userError "Unexpected home health method or inputs."
