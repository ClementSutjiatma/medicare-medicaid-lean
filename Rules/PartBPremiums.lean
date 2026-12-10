import Rules.PartBPremiumData

namespace Rules.PartBPremiums
open Rules.PartBPremiumData

/-- Calendar month encoded YYYYMM. Restrict to actual or announced final schedule periods. -/
def standard (month : Nat) : Option (Nat × Nat) := do
  if month % 100 == 0 || month % 100 > 12 || month > 202712 then none
  else standardStarts.find? (fun row => row.1 ≤ month)

/-- SSA's source flags six cells for an effective July following a GEP.
The 160 percent cell was added in July 1983 within an 18-month rate period. -/
def firstMonth (start percent : Nat) : Nat :=
  if start == 198207 && percent == 160 then 198307
  else if 198401 ≤ start && start ≤ 198801 && percent == (start/100-1967)*10 then start + 6
  else start

/-- Published table lookup for the specified classification and percentage.
The percentage is an index into an agency table, not a finding of penalty liability. -/
def cell (month : Nat) (group : String) (pct : Nat) : Option (Nat × Nat) := do
  let (start, _) ← standard month
  if pct % 10 != 0 || month < firstMonth start pct then none else
  let values ← publishedCells start group
  let amounts := values.splitOn ","
  let base ← (← amounts[0]?).toNat?
  let total ← (← amounts[pct / 10]?).toNat?
  return (base, total)

/-- Arithmetic comparison in cents. Round the combined amount to the nearest dime,
half up. The benchmark makes no exception-specific or individual collection decision. -/
def benchmark (base pct : Nat) := ((base*(100+pct)+500)/1000)*10

/-- Historical wording of SSA NL 00711.200 paragraph 10138. -/
def templateAmount (month : Nat) : Option Nat :=
  if month < 196607 || month > 197706 || month % 100 == 0 || month % 100 > 12 then none
  else if month < 196804 then some 300
  else if month < 197007 then some 400
  else if month < 197207 then some 530
  else if month < 197307 then some 580
  else if month < 197407 then some 630
  else if month < 197607 then some 670
  else some 720

theorem no_forecast_for_2028 : standard 202801 = none := by decide
theorem july_1983_boundary : firstMonth 198207 160 = 198307 := by decide
theorem july_1973_letter : templateAmount 197307 = some 630 := by decide
theorem dime_benchmark : benchmark 4110 280 = 15620 := by decide

end Rules.PartBPremiums
