import Rules.FederalMatch

open Rules.FederalMatch

private def number (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError s!"Expected a nonnegative whole number, got {s}."

private def day (y m d : String) : IO CivilDay := do
  return ⟨← number y, ← number m, ← number d⟩

private def category : String → IO Category
  | "ordinary" => pure .ordinary
  | "special" => pure .special
  | "ineligible" => pure .ineligible
  | "unknown" => pure .unverified
  | _ => throw <| IO.userError "Use ordinary, special, ineligible or unknown for expenditure category."

private def available : String → IO TerritoryBalance
  | "na" => pure .notApplicable
  | "unknown" => pure .unknown
  | s => TerritoryBalance.remainingCents <$> number s

private def family : String → IO FamilyPlanningService
  | "covered-family-planning" => pure .coveredFamilyPlanning
  | "other" => pure .other
  | "unknown" => pure .unverified
  | _ => throw <| IO.userError "Use covered-family-planning, other or unknown."

def runFederalMatch (args : List String) : IO Unit := do
  match args with
  | ["medicaid-fmap-fy2025", y, m, d, jurisdiction, kind, cents, balance] =>
    let decision := regular (← day y m d) jurisdiction.toUpper (← category kind)
      (← number cents) (← available balance)
    IO.println s!"Title XIX regular match, rate in basis points and shares in ten-thousandths of one cent: {repr decision}"
  | ["medicaid-ffs-family-planning-fy2025", sy, sm, sd, ey, em, ed, jurisdiction, kind, cents] =>
    let decision := familyPlanning (← day sy sm sd) (← day ey em ed)
      jurisdiction.toUpper (← family kind) (← number cents)
    IO.println s!"Family-planning shares in ten-thousandths of one cent, beneficiary cost sharing in cents: {repr decision}"
  | _ => throw <| IO.userError "Unknown matching method or incorrect number of inputs."
