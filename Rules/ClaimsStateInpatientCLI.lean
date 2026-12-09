import Rules.StateInpatient
import Rules.Enrollment

open Rules.StateInpatient

private def number (raw : String) : IO Nat := do
  let some n := raw.toNat? | throw <| IO.userError s!"Expected a nonnegative number, got {raw}."
  return n

private def optionalNumber (raw : String) : IO (Option Nat) := do
  if raw == "unknown" then return none
  return some (← number raw)

private def calendarDate (y m d : String) : IO Nat := do
  let year ← number y
  let month ← number m
  let day ← number d
  if !Rules.Enrollment.validDate year month day then throw <| IO.userError "Invalid civil date."
  return year * 10000 + month * 100 + day

private def coverageField : String → IO Coverage
  | "child-ffs-435118" => pure .childFfs435118
  | "managed" => pure .managed
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected child-ffs-435118, managed, other or unknown."

private def hospitalField : String → IO Hospital
  | "contracted-short-term" => pure .contractedShortTerm
  | "general-unit" => pure .generalHospitalUnit
  | "residential" => pure .residential
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected contracted-short-term, general-unit, residential, other or unknown."

private def evidenceField : String → IO (Option Bool)
  | "yes" => pure (some true)
  | "no" => pure (some false)
  | "unknown" => pure none
  | _ => throw <| IO.userError "Expected yes, no or unknown."

def runStateInpatient (args : List String) : IO Unit := do
  match args with
  | ["sc-medicaid-short-term-psychiatric", ay, am, ad, dy, dm, dd, coverage, age, hospital,
      certification, authorizedFrom, authorizedThrough, billed, ordinary] =>
    let stay : Stay := ⟨← calendarDate ay am ad, ← calendarDate dy dm dd, ← coverageField coverage,
      ← optionalNumber age, ← hospitalField hospital, ← evidenceField certification,
      ← optionalNumber authorizedFrom, ← optionalNumber authorizedThrough,
      ← optionalNumber billed, ← evidenceField ordinary⟩
    match shortTermPsychiatric stay with
    | .ok ledger => IO.println s!"SC inpatient facility claim, USD cents: {repr ledger}"
    | .error reason => IO.println s!"Review required: {repr reason}"
  | _ => throw <| IO.userError "Expected an SC psychiatric inpatient claim with two dates and eight facts."
