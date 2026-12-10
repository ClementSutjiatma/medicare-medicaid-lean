import Rules.FMAPAnnualData
import Rules.Enrollment

namespace Rules.FMAPAnnual

def fiscalYear (year month day : Nat) : Option Nat := do
  guard (year > 0 && Rules.Enrollment.validDate year month day)
  return if month ≥ 10 then year + 1 else year

structure Rate where
  publishedMedicaid : Nat
  publishedEnhanced : Nat
  increasedChip : Option Nat
  marker : String
  printedPage : Nat
  physicalPage : Nat
  deriving DecidableEq, Repr

def lookup (fy : Nat) (state : String) : Option Rate := do
  let row ← ((Rules.FMAPAnnualData.rows fy).splitOn "\n").find? (·.startsWith (state ++ "|"))
  let [key,regular,enhanced,increase,marker,printed,physical] := row.splitOn "|" | none
  guard (key == state)
  let regular ← regular.toNat?
  let enhanced ← enhanced.toNat?
  let increase ← if increase == "-" then some none else increase.toNat?.map some
  let printed ← printed.toNat?
  let physical ← physical.toNat?
  return ⟨regular,enhanced,increase,marker,printed,physical⟩

/-- As published in the cited disaster table. A different statutory formula subsequently
changed Louisiana FY2013. The two source-dependent reconstructions have separate entry points. -/
structure Disaster where
  ordinary : Nat
  adjusted : Nat
  source : String
  deriving DecidableEq, Repr

def disaster (fy : Nat) (state : String) (revisedLA : Bool) : Option Disaster :=
  (Rules.FMAPAnnualData.disasterCells fy state revisedLA).map fun (regular,adjusted,source) =>
    ⟨regular,adjusted,source⟩

def territoryComparison (fy : Nat) (state : String) : Option (Nat × Nat) := do
  guard (fy == 2012 && ["AS","GU","MP","PR","VI"].contains state)
  return ((← lookup fy state).publishedMedicaid,5500)

theorem annual_october_boundary : fiscalYear 2025 9 30 = some 2025 ∧
    fiscalYear 2025 10 1 = some 2026 ∧ fiscalYear 2025 2 29 = none := by decide

theorem revised_louisiana : (disaster 2013 "LA" false).map Disaster.adjusted = some 7192 ∧
    (disaster 2013 "LA" true).map Disaster.adjusted = some 6551 ∧
    disaster 2014 "LA" true = none := by decide

theorem nebraska_adjustment : (disaster 2026 "NE" false).map Disaster.ordinary = some 5436 ∧
    (disaster 2026 "NE" false).map Disaster.adjusted = some 5594 := by decide

theorem no_national_disaster_default : disaster 2025 "AL" false = none := by decide

end Rules.FMAPAnnual
