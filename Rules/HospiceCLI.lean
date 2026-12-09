import Rules.Hospice
import Rules.SourceTime

open Rules.Hospice Std.Time

private def hospiceDay (v : String) : IO PlainDate := do
  unless (Rules.SourceTime.parseDate v).isSome do throw <| IO.userError "Invalid civil date."
  match PlainDate.fromSQLDateString v with
  | .ok d => return d
  | .error e => throw <| IO.userError e

private def hospiceNat (v : String) : IO Nat :=
  match v.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Supply a nonnegative count."

def runHospice (args : List String) : IO Unit := do
  match args with
  | ["medicare-hospice-day-fy2025", y, m, d, cutoff, level, quality, stay, units, nursing,
     respite, death, rn, sw, wage, record, ordinary] =>
    unless ["yes", "other", "unknown"].contains ordinary do throw <| IO.userError "Use yes, other or unknown."
    if ordinary != "yes" || [level, quality, stay, units, nursing, respite, rn, sw, wage, record].contains "unknown" then
      IO.println "Unresolved hospice payment. Dated adjudicable care, rate and setting evidence required."
      return
    let care ← match level with
      | "routine" => pure Level.routine | "continuous" => pure Level.continuous
      | "respite" => pure Level.respite | "general-inpatient" => pure Level.generalInpatient
      | _ => throw <| IO.userError "Use routine, continuous, respite or general-inpatient."
    let full ← match quality with
      | "submitted" => pure true | "reduced" => pure false
      | _ => throw <| IO.userError "Use submitted or reduced for the confirmed payment tier."
    let mortality ← match death with
      | "no-death" => pure DeathStatus.inapplicable | "unknown" => pure DeathStatus.unknown
      | n => pure <| DeathStatus.dischargedDead (← hospiceNat n)
    let service ← hospiceDay (String.intercalate "-" [y,m,d])
    let [byDay, key] := record.splitOn "/" | throw <| IO.userError "Use YYYY-MM-DD/record-id for facts_record."
    if key.trim.isEmpty || key == "unknown" || !(factWindow service (← hospiceDay byDay) (← hospiceDay cutoff) mortality) then
      IO.println "Unresolved hospice payment. The dated fact packet must establish events by the review cutoff."
      return
    let f : DayFacts := ⟨care, full, ← hospiceNat stay, ← hospiceNat units, ← hospiceNat nursing,
      ← hospiceNat respite, mortality, ← hospiceNat rn, ← hospiceNat sw, ← hospiceNat wage, true⟩
    match calculate f with
    | .error msg => IO.println s!"Unresolved hospice payment. {msg}"
    | .ok a => IO.println s!"Conditional single-day hospice base cents {a.baseCents}, SIA quarter-hour units {a.siaUnits}, SIA cents {a.siaCents}, gross total cents {a.totalCents}."
  | _ => throw <| IO.userError "Expected dated single-day hospice claim facts and location-specific wage index."
