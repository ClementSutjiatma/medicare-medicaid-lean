import Rules.HistoricalFMAPData
import Rules.SourceTime

namespace Rules.HistoricalFMAP
open Rules.SourceTime

/-- Budget Act §501. The 1976 transition quarter is outside the named ordinary fiscal years. -/
def fiscalYear (period : EventDay) : Option Nat :=
  let year := period.value / 10000
  let month := period.value / 100 % 100
  if 19760701 ≤ period.value && period.value < 19761001 then none
  else if period.value < 19760701 then some (if month ≥ 7 then year+1 else year)
  else some (if month ≥ 10 then year+1 else year)

def columnIndex (fy : Nat) : Option Nat :=
  if fy < 1966 || fy > 2011 then none
  else if fy ≤ 1986 then some ((fy-1966)/2)
  else some (11+fy-1987)

def tableRate (fy : Nat) (state : String) : Option Nat := do
  let i ← columnIndex fy
  let row ← historicalRows.find? (fun r => r.1 == state)
  row.2.1[i]?

def registerPair (state : String) : Option (Nat × Nat) := do
  let row ← registeredRates1987.find? (fun r => r.1 == state)
  return row.2

/-- December 12, 1984 correction to the biennial Michigan rate on printed p. 46957. -/
def correctedBiennial (state : String) (printed : Nat) : Nat :=
  if state == "MI" then 5679 else printed

/-- For the same positive eligible base under §1903, a lower recalculated
    percentage would reduce payment. Section 9421 retains the prior method. -/
def protectedRate (biennial annual : Nat) := max biennial annual

theorem protection_preserves_prior (old new : Nat) : old ≤ protectedRate old new := Nat.le_max_left ..

example : tableRate 1987 "FL" = some 5554 ∧ registerPair "FL" = some (5616,5554) := by decide
example : fiscalYear ⟨19760701⟩ = none ∧ fiscalYear ⟨19761001⟩ = some 1977 := by decide

end Rules.HistoricalFMAP
