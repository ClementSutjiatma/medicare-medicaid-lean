import Rules.MedicalLoss
import Rules.Enrollment

open Rules.MedicalLoss

private def n (raw : String) : IO Nat := do
  let some num := raw.toNat? | throw <| IO.userError s!"Expected a nonnegative whole number, got {raw}"
  return num

private def dt (y m d : String) : IO Nat := do
  let yy ← n y
  let mm ← n m
  let dd ← n d
  if !Rules.Enrollment.validDate yy mm dd then throw <| IO.userError "Invalid reporting date"
  return yy*10000+mm*100+dd

private def evidence : String → IO (Option Bool)
  | "yes" => pure (some true)
  | "no" => pure (some false)
  | "unknown" => pure none
  | _ => throw <| IO.userError "Expected yes, no or unknown."

private def percentage (weighted premium : Nat) : String :=
  let hundredths := (2 * weighted + premium) / (2 * premium)
  let tail := hundredths % 100
  s!"{hundredths / 100}.{if tail < 10 then "0" else ""}{tail}%"

def runMedicalLoss (args : List String) : IO Unit := do
  match args with
  | ["medicaid-managed-care-mlr", sy, sm, sd, ey, em, ed, gross, received, rebates, fraudRecovered,
      expense, quality, premiums, taxes, classified, kind, memberMonths, applyAdj, minimum, remit] =>
    let accounts := Accounts.mk (← n gross) (← n received) (← n rebates) (← n fraudRecovered)
      (← n expense) (← n quality) (← n premiums) (← n taxes) (← evidence classified)
    let plan ← match kind with
      | "standard" => pure Plan.standard | "ltss-only" => pure Plan.ltssOnly | "unknown" => pure Plan.unknown
      | _ => throw <| IO.userError "Expected standard, ltss-only or unknown."
    let threshold ← match minimum with
      | "unknown" => pure Minimum.unknown | "none-higher" => pure Minimum.noHigherStandard
      | b => pure <| Minimum.basisPoints (← n b)
    let terms ← match remit with
      | "unknown" => pure Terms.unknown | "absent" => pure Terms.absent | "required" => pure Terms.required
      | "documented-shortfall" => pure Terms.documentedShortfall
      | _ => throw <| IO.userError "Expected unknown, absent, required or documented-shortfall."
    let months ← if memberMonths == "unknown" then pure none else some <$> n memberMonths
    let decision := report (← dt sy sm sd) (← dt ey em ed) accounts plan months (← evidence applyAdj) threshold terms
    match decision with
    | .ok r =>
      IO.println s!"Base MLR {percentage (r.numeratorCents * 10000) r.adjustedPremiumCents}; adjusted MLR {percentage r.adjustedBasisPointNumerator r.adjustedPremiumCents} (display rounded)."
      IO.println s!"MLR report (USD cents, adjustment in tenths of a percentage point): {repr r}"
    | .error e => IO.println s!"Review required: {e}"
  | _ => throw <| IO.userError "Unexpected reporting dates or Medicaid MLR fields."
