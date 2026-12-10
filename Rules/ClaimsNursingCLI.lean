import Rules.SkilledNursing
import Rules.SourceTime

open Std.Time Rules.SkilledNursing

private def nursingDate (y m d : String) : IO PlainDate := do
  let pad (v : String) := if v.length == 1 then "0" ++ v else v
  let s := s!"{y}-{pad m}-{pad d}"
  unless (Rules.SourceTime.parseDate s).isSome do throw <| IO.userError "Invalid claim date."
  match PlainDate.fromSQLDateString s with
  | .ok result => return result
  | .error e => throw <| IO.userError e

def runSkilledNursing (args : List String) : IO Unit := do
  match args with
  | ["medicare-snf-ordinary-transfer", ay, am, ad, dy, dm, dd, sy, sm, sd, ordinary] =>
    let facts ← match ordinary with
      | "yes" => pure (some true)
      | "no" => pure (some false)
      | "unknown" => pure none
      | _ => throw <| IO.userError "Use yes, no or unknown for ordinary_facts."
    let decision := transfer (← nursingDate ay am ad) (← nursingDate dy dm dd) (← nursingDate sy sm sd) facts
    IO.println s!"Part A skilled nursing timing: {repr decision}"
  | _ => throw <| IO.userError "Expected inpatient admission, physical discharge, skilled nursing admission and ordinary_facts."
