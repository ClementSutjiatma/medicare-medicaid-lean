import Rules.MedicaidRateReview

open Rules.MedicaidRateReview

private def parseCents (value : String) : IO Nat :=
  match value.toNat? with
  | some cents => pure cents
  | none => throw <| IO.userError s!"Expected whole nonnegative cents, got {value}."

private def optionalCents (value : String) : IO (Option Nat) := do
  if value == "unknown" then return none
  return some (← parseCents value)

private def parseEvidence : String → IO Evidence
  | "yes" => pure .yes
  | "no" => pure .no
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use yes, no or unknown for the review judgment."

private def parseOwnership : String → IO Ownership
  | "state" => pure .state
  | "local" => pure .nonStateGovernment
  | "private" => pure .privateFacility
  | _ => throw <| IO.userError "Ownership must be state, local or private."

private def parseHospital (value : String) : IO Hospital := do
  match value.splitOn ":" with
  | [id, group, exception, payment, dsh] =>
    if id.isEmpty then throw <| IO.userError "Hospital ID required."
    let owner ← if group == "unknown" then pure none else some <$> parseOwnership group
    let status ← match exception with
      | "included" => pure Evidence.no
      | "exempt" => pure Evidence.yes
      | "unknown" => pure Evidence.unknown
      | _ => throw <| IO.userError "Use included, exempt or unknown for the facility classification."
    return ⟨id, owner, status, ← optionalCents payment, ← parseCents dsh⟩
  | _ => throw <| IO.userError "Each hospital requires ID:ownership:classification:subject-cents:DSH-cents."

/-- Numeric input in cents, review judgments supplied by the caller. -/
def runRateReview (args : List String) : IO Unit := do
  match args with
  | ["medicaid-inpatient-hospital-upl", group, complete, limit, rows] =>
    let hospitals ← if rows == "empty" then pure [] else (rows.splitOn ",").mapM parseHospital
    let result := inpatientUpl (← parseOwnership group) (← parseEvidence complete)
      (← optionalCents limit) hospitals
    IO.println s!"Hospital ownership-group UPL, USD cents: {repr result}"
  | ["medicaid-capitation-rate-range", lower, upper, selected, methodology, certified, documented,
        permitted, timely, posted] =>
    let evidence : RateEvidence := ⟨← parseEvidence methodology, ← parseEvidence certified,
      ← parseEvidence documented, ← parseEvidence permitted, ← parseEvidence timely, ← parseEvidence posted⟩
    let result := capitationRange (← parseCents lower) (← parseCents upper) (← parseCents selected) evidence
    let disposition := if !result.failedChecks.isEmpty then "fails selected checks" else
      if !result.unresolvedChecks.isEmpty then "needs evidence" else "passes selected initial-range checks"
    IO.println s!"{disposition}: {repr result}"
  | _ => throw <| IO.userError "Unknown Medicaid rate-review method or incorrect number of inputs."
