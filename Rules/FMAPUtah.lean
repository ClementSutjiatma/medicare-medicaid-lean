import Rules.FMAPAnnual

namespace Rules.FMAPUtah

inductive Edition where
  | original | corrected
  deriving Repr, DecidableEq, BEq

def selectedEnhanced (e : Edition) (printed : Nat) : Nat :=
  match e with
  | .original => printed
  | .corrected => 7918

def covers (fy : Nat) (state : String) : Bool :=
  fy == 2018 && state == "UT"

def rate (fy : Nat) (state : String) (edition : Edition) : Option (Nat × Nat × Nat) := do
  guard (covers fy state)
  let r ← Rules.FMAPAnnual.lookup fy state
  return (r.publishedMedicaid, selectedEnhanced edition r.publishedEnhanced, ← r.increasedChip)

theorem issued_and_corrected : selectedEnhanced .original 7818 = 7818 ∧
    selectedEnhanced .corrected 7818 = 7918 := by decide

theorem correction_matches_base_formula :
    7026 + (3 * (10000 - 7026) + 5) / 10 = selectedEnhanced .corrected 7818 := by decide

theorem confined_to_utah_fy2018 : covers 2017 "UT" = false ∧
    covers 2018 "CO" = false := ⟨rfl, rfl⟩

end Rules.FMAPUtah
