import Rules.MedicareClaim

open Rules.MedicareClaim

private def claimNat (value : String) : IO Nat :=
  match value.toNat? with
  | some n => pure n
  | none => throw <| IO.userError s!"Expected a nonnegative integer, got {value}."

private def claimEvidence (value affirmative negative : String) : IO Evidence := do
  if value == affirmative then return .yes
  if value == negative then return .no
  if value == "unknown" then return .unknown
  throw <| IO.userError s!"Expected {affirmative}, {negative} or unknown."

private def claimHistory (value : String) : IO History := do
  if value == "none" then return .verifiedNone
  if value == "unknown" then return .unknown
  match value.splitOn "-" with
  | [year, month] =>
    if year.length != 4 || month.length != 2 then
      throw <| IO.userError "Use YYYY-MM, none or unknown for prior screening."
    return .previous (← claimNat year) (← claimNat month)
  | _ => throw <| IO.userError "Use YYYY-MM, none or unknown for prior screening."

def runMedicareClaim (args : List String) : IO Unit := do
  match args with
  | ["medicare-g0328-2024q4", y, m, d, age, order, prior, assay, route, charge] =>
    let c : Claim := {
      age := ← if age == "unknown" then pure none else some <$> claimNat age
      writtenAttendingOrder := ← claimEvidence order "written-attending" "missing"
      history := ← claimHistory prior
      qualifyingScreeningAssay := ← claimEvidence assay "qualifying" "other"
      assignedIndependentLab := ← claimEvidence route "assigned-independent" "other"
      chargeCents := ← claimNat charge }
    IO.println s!"G0328 screening claim: {repr (screeningClaim (← claimNat y) (← claimNat m) (← claimNat d) c)}"
  | _ => throw <| IO.userError "Expected method, service year/month/day, age, order, prior, assay, route and charge."
