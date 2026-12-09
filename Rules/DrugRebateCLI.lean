import Rules.DrugRebate

open Rules.DrugRebate

private def rebateNumber (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Supply a nonnegative integer in the documented fixed-point unit."

private def classFrom : String → IO DrugClass
  | "innovator" => pure .innovator
  | "clotting" => pure .clotting
  | "pediatric" => pure .pediatric
  | "noninnovator" => pure .noninnovator
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unrecognized drug designation."

private def strength (s : String) : IO OriginalStrength := do
  match s.splitOn "/" with
  | [additional, amp] => return ⟨← rebateNumber additional, ← rebateNumber amp⟩
  | _ => throw <| IO.userError "Use additional_7/AMP_micro for each eligible original strength."

private def initials : String → IO InitialDrugEvidence
  | "none" => pure .notExtension
  | "line-absent" => pure .confirmedNoEligibleOriginal
  | "unknown" => pure .unknown
  | s => return .eligible (← (s.splitOn ",").mapM strength)

def runDrugRebate (args : List String) : IO Unit := do
  match args with
  | ["medicaid-drug-quarterly-rebate", y, m, d, cutoff, drug, amp, best, base, baseCpi, cpi, original,
     units, record, verified] =>
    if !(["yes", "no", "unknown"].contains verified) then throw <| IO.userError "Use yes, no or unknown for input verification."
    let year ← rebateNumber y
    let month ← rebateNumber m
    let some asOf := Rules.SourceTime.parseDate cutoff | throw <| IO.userError "Invalid knowledge cutoff."
    let recordAvailable := match record.splitOn "/" with
      | [date, key] => match Rules.SourceTime.parseDate date with
        | some byDay => !key.trim.isEmpty && key != "unknown" && inputAvailable year month ⟨byDay⟩ ⟨asOf⟩
        | none => false
      | _ => false
    if verified != "yes" || !recordAvailable then
      IO.println "Unresolved rebate: completed, dated product, price and unit records accessible at cutoff are required."
      return
    if [amp, base, baseCpi, cpi, units].contains "unknown" then
      IO.println "Unresolved rebate: a required quarterly amount or index is unknown."
      return
    let bestPrice ← if best == "na" || best == "unknown" then pure none else some <$> rebateNumber best
    if best == "unknown" then IO.println "Unresolved: best-price applicability or amount unestablished." else
    let p : Pricing := ⟨← classFrom drug, ← rebateNumber amp, bestPrice, ← rebateNumber base,
      ← rebateNumber baseCpi, ← rebateNumber cpi, ← initials original, ← rebateNumber units, verified == "yes" && recordAvailable⟩
    match calculate year month (← rebateNumber d) p with
    | .error e => IO.println s!"Unresolved rebate: {e}"
    | .ok v => IO.println s!"Conditional quarterly manufacturer rebate (basic/additional in 10^-7 USD per unit, URAs in microdollars, exact utilization product in nanodollars): {repr v}"
  | _ => throw <| IO.userError "Expected the reviewed rebate quarter, drug classification, prices, CPI, originals, units and input evidence."
