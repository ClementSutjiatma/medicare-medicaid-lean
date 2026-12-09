import Rules.InpatientRehab
import Rules.SourceTime
open Rules.InpatientRehab Std.Time

private def irfDate (s : String) : IO Int := do
  unless (Rules.SourceTime.parseDate s).isSome do throw <| IO.userError "Supply a valid civil date."
  match PlainDate.fromSQLDateString s with
  | .ok d => return d.toDaysSinceUNIXEpoch.toInt
  | .error msg => throw <| IO.userError msg

private def irfNat (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative integer."

def runInpatientRehab (args : List String) : IO Unit := do
  match args with
  | ["medicare-irf-pps-fy2025", y, m, d, cutoff, admission, disposition, interruption, cmg, weight,
     alos, quality, wage, rural, lip, teach, record, ordinary] =>
    if ordinary != "yes" || [admission, disposition, cmg, weight, alos, quality, wage, rural, lip, teach, record].contains "unknown" then
      IO.println "Unresolved IRF payment. A complete ordinary claim, classification and facility record are required."
      return
    let discharged ← irfDate (String.intercalate "-" [y,m,d])
    let admitted ← irfDate admission
    let [access,key] := record.splitOn "/" | throw <| IO.userError "Use YYYY-MM-DD/record-id."
    let available ← irfDate access
    if key.trim.isEmpty || key == "unknown" || available < discharged || (← irfDate cutoff) < available then
      IO.println "Unresolved IRF payment. The completed claim facts must be known by the cutoff."
      return
    let disp ← match disposition with
      | "home" => pure Disposition.home | "transfer" => pure Disposition.transfer
      | "expired" => pure Disposition.expired | _ => throw <| IO.userError "Use home, transfer, expired or unknown."
    let gap ← match interruption.splitOn "/" with
      | ["none"] => pure Interruption.none
      | ["same", left, returned] => pure <| Interruption.sameFacility (← irfDate left) (← irfDate returned)
      | _ => pure Interruption.separateOrUnknown
    let full ← match quality with
      | "full" => pure true | "reduced" => pure false | _ => throw <| IO.userError "Use full, reduced or unknown."
    if cmg.length != 4 || !cmg.toList.all Char.isDigit || cmg.startsWith "5" then
      IO.println "Unresolved IRF payment. Supply the initial assessment's ordinary CMG."
      return
    match lengthOfStay admitted discharged gap with
    | .error msg => IO.println s!"Unresolved IRF payment. {msg}"
    | .ok days =>
      let result := calculate days disp ⟨cmg, ← irfNat weight, ← irfNat alos⟩
        ⟨full, ← irfNat wage, ← irfNat rural, ← irfNat lip, ← irfNat teach⟩
      match result with
      | .error msg => IO.println s!"Unresolved IRF payment. {msg}"
      | .ok a => IO.println s!"Conditional IRF component on supplied classification and facility factors. Priced CMG {a.cmg.code}, stay days {days}, short transfer {a.transfer}, standard cents {a.standardCents}, wage/rural-adjusted cents {a.federalCents}, low-income cents {a.lowIncomeCents}, teaching cents {a.teachingCents}, gross prospective component cents {a.totalCents}."
  | _ => throw <| IO.userError "Expected FY 2025 IRF claim and facility inputs."
