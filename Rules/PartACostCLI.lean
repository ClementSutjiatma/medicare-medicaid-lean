import Rules.PartACost
import Rules.SourceTime

open Std.Time Rules.PartACost

private def costNat (text : String) : IO Nat :=
  match text.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative day count or charge in US cents."

private def costDate (y m d : String) : IO PlainDate := do
  let value := y ++ "-" ++ m ++ "-" ++ d
  unless (Rules.SourceTime.parseDate value).isSome do throw <| IO.userError "Invalid service date."
  match PlainDate.fromSQLDateString value with
  | .ok v => return v
  | .error e => throw <| IO.userError e

def runPartACost (args : List String) : IO Unit := do
  match args with
  | [method, sy, sm, sd, ey, em, ed, setting, regular, reserve, skilled, assessed, election, charge, ordinary] =>
    let year ← match method with
      | "medicare-part-a-cost-2024" => pure 2024
      | "medicare-part-a-cost-2025" => pure 2025
      | "medicare-part-a-cost-2026" => pure 2026
      | _ => throw <| IO.userError "Unknown Part A cost-sharing edition."
    unless ["yes", "no", "unknown"].contains ordinary do throw <| IO.userError "Use yes, no or unknown for ordinary facts."
    if ordinary != "yes" || [setting, regular, reserve, skilled, charge].contains "unknown" then
      IO.println "Unresolved Part A cost sharing: ordinary charge, service classification and opening day counts required."
      return
    let site ← match setting with
      | "hospital" => pure Setting.hospital
      | "snf" => pure Setting.snf
      | _ => throw <| IO.userError "Use hospital or snf for the service setting."
    let paid ← match assessed with
      | "yes" => pure (some true)
      | "no" => pure (some false)
      | "unknown" => pure none
      | _ => throw <| IO.userError "Use yes, no or unknown for prior deductible assessment."
    let reserveChoice ← match election with
      | "use" => pure ReserveElection.use
      | "decline" => pure ReserveElection.decline
      | "unknown" => pure ReserveElection.unknown
      | _ => throw <| IO.userError "Use use, decline or unknown for reserve election."
    let f : Facts := ⟨site, ⟨← costNat regular, ← costNat reserve, ← costNat skilled⟩, paid,
      reserveChoice, ← costNat charge, true⟩
    match calculate year (← costDate sy sm sd) (← costDate ey em ed) f with
    | .error e => IO.println s!"Unresolved Part A cost sharing: {e}"
    | .ok ledger =>
      IO.println s!"Original Medicare covered-day cost sharing in cents: {coveredCost ledger}. Closing ledger: {repr ledger}."
      if ledger.daysWithoutBenefit + ledger.daysReserveDeclined > 0 then
        IO.println "Additional patient liability for days without Part A benefit requires separate billing evidence."
  | _ => throw <| IO.userError "Expected inclusive first/last countable service dates, one setting, opening day counts and charge facts."
