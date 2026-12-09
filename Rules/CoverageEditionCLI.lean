import Rules.CoverageEdition
open Rules.CoverageEdition

private def choice {α : Type} (s : String) (items : List (String × α)) : IO α :=
  match items.lookup s with
  | some x => pure x
  | none => throw <| IO.userError s!"Unknown input: {s}."

private def count? (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  let some n := s.toNat? | throw <| IO.userError "Expected a nonnegative count or unknown."
  return some n

private def day (s : String) : IO Nat := do
  let some d := Rules.SourceTime.parseDate s | throw <| IO.userError "Expected a valid civil date."
  return d

def runCoverageEdition (args : List String) : IO Unit := do
  match args with
  | ["medicare-acupuncture-national", y,m,d,first,weeks,systemic,surgery,pregnancy,role,state,degree,license,supervision,
      annual,initial,additional,course,response] =>
    let civil (s : String) : IO Std.Time.PlainDate := do
      let _ ← day s
      match Std.Time.PlainDate.fromSQLDateString s with
      | .ok v => return v
      | .error message => throw <| IO.userError message
    let fact (s : String) : IO (Option Bool) := choice s [("yes",some true),("no",some false),("unknown",none)]
    let service ← civil (y ++ "-" ++ m ++ "-" ++ d)
    let start ← if first == "unknown" then pure none else some <$> civil first
    let provider ← choice role [("physician",Provider.physician),("pa-np-cns",.listedPractitioner),
      ("auxiliary",.auxiliary),("other",.other),("unknown",.unknown)]
    let phase ← choice course [("initial",Course.initialWithin90),("additional",.additional),("other",.other)]
    let r ← choice response [("improving",Response.improving),("stationary-or-worse",.stationaryOrWorse),
      ("first-assessment",.initialAssessment),("unknown",.unknown)]
    IO.println (repr (visit service start (← count? weeks) (← fact systemic) (← fact surgery) (← fact pregnancy)
      provider (← fact state) (← fact degree) (← fact license) (← fact supervision) (← count? annual)
      (← count? initial) (← count? additional) phase r))
  | [method,y,m,d,first,last,status,jurisdiction,level] =>
    let k ← choice method [("medicare-mcd-ncd-edition",Kind.ncd),("medicare-mcd-lcd-edition",.lcd),
      ("medicare-mcd-article-edition",.article)]
    let eDay ← day (y ++ "-" ++ m ++ "-" ++ d)
    let start ← if first == "unknown" then pure none else some <$> day first
    let bound ← if last == "open" then pure Boundary.openAtSnapshot
      else if last == "unknown" then pure .unknown else Boundary.recorded <$> day last
    let stat ← choice status [("final",Status.final),("proposal",.proposal),("unknown",.unknown)]
    let j ← choice jurisdiction [("national",Jurisdiction.national),("match",.localMatch),("mismatch",.mismatch),("unknown",.unknown)]
    let some l := level.toNat? | throw <| IO.userError "Expected a numeric CMS level or 0 for unknown."
    IO.println (repr (route k eDay start bound stat j l))
  | _ => throw <| IO.userError "Invalid coverage review arguments."
