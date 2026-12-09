import Lean.Data.Json
import Rules.SourceTime

namespace Rules.ReviewContext
open Lean Rules.SourceTime

private def jsonValue (x : Except String α) : IO α :=
  match x with
  | .ok v => pure v
  | .error message => throw <| IO.userError message

private def field (j : Json) (k : String) : IO String := jsonValue (j.getObjValAs? String k)
private def day (s : String) : IO Nat :=
  match parseDate s with
  | some d => pure d
  | none => throw <| IO.userError "Expected a valid YYYY-MM-DD civil date."

private def optionalDay (j : Json) (k : String) : IO (Option EventDay) := do
  let raw ← jsonValue (j.getObjVal? k)
  if raw == .null then return none
  return some ⟨← day (← jsonValue raw.getStr?)⟩

/-- Read the committed registry at execution time. Only the event dates and
audience/cutoff are caller inputs. The edition windows, evidence dates and
required sources come from the selected method's registry dependencies. -/
def admitAndPrepare (context method : String) (facts : List String) : IO (List String) := do
  let query ← jsonValue (Json.parse context)
  let cutoff : AccessDay := ⟨← day (← field query "as_of")⟩
  let audience ← field query "audience"
  if audience != "public" && audience != "reviewer" then
    throw <| IO.userError "Unrecognized source-access audience."
  let events ← jsonValue (query.getObjVal? "events")
  let mut sources : Std.HashMap String Json := {}
  let mut selected : Option Json := none
  for entry in ← System.FilePath.readDir "docs/payment-models" do
    if entry.path.extension == some "json" then
      let doc ← jsonValue (Json.parse (← IO.FS.readFile entry.path))
      for row in ← jsonValue (doc.getObjValAs? (Array Json) "sources") do
        let key ← field row "id"
        if sources.contains key then throw <| IO.userError "Duplicate source edition."
        sources := sources.insert key row
      for row in ← jsonValue (doc.getObjValAs? (Array Json) "methods") do
        if (← field row "id") == method then
          if selected.isSome then throw <| IO.userError "Duplicate payment method."
          selected := some row
  let some spec := selected | throw <| IO.userError "Unknown payment method."
  let mut required := []
  let mut links ← jsonValue (spec.getObjValAs? (Array Json) "requirements")
  if let .ok rawSeries := spec.getObjVal? "source_series" then
    for series in ← jsonValue rawSeries.getArr? do
      let event ← field series "event"
      let service ← day (← field events event)
      let mut candidates : List String := []
      for id in ← jsonValue (series.getObjValAs? (List String) "editions") do
        let some source := sources.get? id | throw <| IO.userError "Missing release record."
        let start ← day (← field source "reviewed_from")
        let stop ← day (← field source "reviewed_until")
        if start ≤ service && service < stop then candidates := id :: candidates
      let [id] := candidates | throw <| IO.userError "Unresolved release series for that event."
      links := links.push (Json.mkObj [("source", toJson id), ("event", toJson event)])
  for link in links do
    let some source := sources.get? (← field link "source")
      | throw <| IO.userError "Missing required source edition."
    let eDay : EventDay := ⟨← day (← field events (← field link "event"))⟩
    let access ← jsonValue (source.getObjVal? (audience ++ "_by"))
    let known : Option AccessDay ← if access == .null then pure none else do
      if (← field access "evidence").trim.isEmpty then throw <| IO.userError "Access needs evidence."
      pure (some ⟨← day (← field access "date")⟩)
    let edition : Edition := ⟨← optionalDay source "effective_from", ← optionalDay source "effective_until",
      ⟨← day (← field source "reviewed_from")⟩, ⟨← day (← field source "reviewed_until")⟩, known⟩
    required := (edition, eDay) :: required
  unless eligiblePacket required cutoff do
    throw <| IO.userError "Unresolved source applicability or access at cutoff."
  let dateKeys ← match spec.getObjVal? "lean_date_arguments" with
    | .ok v => jsonValue (fromJson? (α := List String) v)
    | .error _ => pure []
  let mut prefixArgs := []
  for key in dateKeys do
    let value ← field events key
    let _ ← day value
    prefixArgs := prefixArgs ++ value.splitOn "-"
  let needsCutoff ← match spec.getObjVal? "lean_access_cutoff_argument" with
    | .ok value => jsonValue (fromJson? (α := Bool) value)
    | .error _ => pure false
  if needsCutoff then prefixArgs := prefixArgs ++ [← field query "as_of"]
  return method :: (prefixArgs ++ facts)

end Rules.ReviewContext
