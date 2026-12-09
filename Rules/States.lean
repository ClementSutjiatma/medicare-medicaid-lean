import Rules.StateTables

namespace Rules.States
/-- Calendar month as a validated year/month pair; a US federal FY starts in October. -/
def federalFiscalYear (year : Nat) (month : Fin 12) : Nat :=
  if month.val ≥ 9 then year + 1 else year

def matchingRates (s : Jurisdiction) (year : Nat) (month : Fin 12) : Option MatchingRates :=
  match federalFiscalYear year month with
  | 2026 => some (matchingTable s).1
  | 2027 => some (matchingTable s).2
  | _ => none

inductive Group where | child (ageMonths : Nat) | pregnancy
  deriving Repr, DecidableEq

/-- Source table footnote 10 raises the Minnesota standard up to age two.
These are state-selected limits in the CMS snapshot, not current eligibility. -/
def incomeLimit20231201 (s : Jurisdiction) (group : Group) : Option Nat := do
  let r ← incomeSnapshot20231201 s
  match group with
  | .pregnancy => return r.pregnancy
  | .child months =>
    if months < 12 || (s == .Minnesota && months < 24) then return r.infant
    else if months < 72 then return r.ageOneToFive
    else if months < 228 then return r.ageSixToEighteen
    else none

/-- Compare already adjusted countable income and the applicable FPL for the
same period, household size and geography, in matching units. -/
def withinIncomeThreshold20231201 (s : Jurisdiction) (g : Group)
    (income applicableFpl : Nat) : Option Bool := do
  if applicableFpl = 0 then none else
    let limit ← incomeLimit20231201 s g
    return 100 * income ≤ limit * applicableFpl

theorem no_child_threshold_after_19 (s : Jurisdiction) (m : Nat) (h : 228 ≤ m) :
    incomeLimit20231201 s (.child m) = none := by
  have a : ¬ m < 12 := by omega
  have b : ¬ m < 24 := by omega
  have c : ¬ m < 72 := by omega
  have d : ¬ m < 228 := by omega
  unfold incomeLimit20231201
  cases incomeSnapshot20231201 s <;> simp [a,b,c,d]

example : incomeLimit20231201 .Minnesota (.child 23) = some 283 ∧
    incomeLimit20231201 .Minnesota (.child 24) = some 275 := by decide
example : matchingRates .Alabama 2026 ⟨8, by decide⟩ = some ⟨7263,8084⟩ ∧
    matchingRates .Alabama 2026 ⟨9, by decide⟩ = some ⟨7255,8079⟩ := by decide
end Rules.States
