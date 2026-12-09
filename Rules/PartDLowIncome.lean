import Rules.FederalMatch

namespace Rules.PartDLowIncome

/-- Residence is established for the event being reviewed. The ordinary subsidy
applies in the fifty states and D.C.; a territorial assistance plan is separate. -/
inductive Residence where | stateOrDC | territory | unknown deriving DecidableEq

def residence (postalCode : String) : Residence :=
  if Rules.FederalMatch.isTerritory postalCode then .territory
  else if Rules.FederalMatch.publishedRates.any (fun row => row.1 == postalCode) then .stateOrDC
  else .unknown

theorem territorialResidence :
    ["AS", "GU", "MP", "PR", "VI"].all (fun code => residence code == .territory) = true := by decide

structure Parameters where
  singleResourceLimit : Nat
  marriedResourceLimit : Nat
  lowerGeneric : Nat
  lowerOther : Nat
  standardGeneric : Nat
  standardOther : Nat
  deriving DecidableEq, Repr

/-- Annual resource limits after recognized exclusions and per-prescription ceilings, in cents. -/
def parameters : Nat → Option Parameters
  | 2024 => some ⟨1572000, 3136000, 155, 460, 450, 1120⟩
  | 2025 => some ⟨1610000, 3213000, 160, 480, 490, 1215⟩
  | 2026 => some ⟨1659000, 3310000, 160, 490, 510, 1265⟩
  | _ => none

/-- Applicant financial tests on legally determined countable amounts for the same household.
Deemed eligibility, enrollment and nonfinancial requirements are distinct determinations. -/
def financialTests (p : Parameters) (married : Bool) (income poverty resources : Nat) : Option (Bool × Bool) :=
  if poverty == 0 then none else
    some (2 * income < 3 * poverty, resources ≤ (if married then p.marriedResourceLimit else p.singleResourceLimit))

inductive Tier where | noCopayment | lower | standard deriving DecidableEq
inductive Drug where | generic | preferredMultisource | qualifyingBiosimilar | other deriving DecidableEq

def ceiling (p : Parameters) (tier : Tier) (drug : Drug) (aboveThreshold : Bool) : Nat :=
  if aboveThreshold then 0 else
    match tier with
    | .noCopayment => 0
    | .lower => if drug == .other then p.lowerOther else p.lowerGeneric
    | .standard => if drug == .other then p.standardOther else p.standardGeneric

structure Sharing where
  member : Nat
  subsidy : Nat
  deriving DecidableEq, Repr

/-- Single-phase covered dispensing event, with the plan’s otherwise-applicable liability
after its own benefits. A subsidy can only cover the amount of liability actually reduced. -/
def price (p : Parameters) (tier : Tier) (drug : Drug) (aboveThreshold : Bool)
    (planLiability : Nat) : Sharing :=
  let member := min planLiability (ceiling p tier drug aboveThreshold)
  ⟨member, planLiability - member⟩

theorem reconciles (p : Parameters) (t : Tier) (d : Drug) (above : Bool) (liability : Nat) :
    (price p t d above liability).member + (price p t d above liability).subsidy = liability := by
  unfold price
  dsimp
  have := Nat.min_le_left liability (ceiling p t d above)
  omega

theorem noInstitutionalCopayment (p : Parameters) (drug : Drug) (above : Bool) (liability : Nat) :
    (price p .noCopayment drug above liability).member = 0 := by
  cases above <;> simp [price, ceiling]

theorem corrected2024Resource :
    (parameters 2024).bind (fun p => financialTests p false 1400000 1000000 1560000) = some (true, true)
    ∧ ¬ (1560000 ≤ 1551000) := by decide

/-- Published CY2027 Table 2 limits including asserted burial expenses.
This compares the text of two editions, independent of an individual determination. -/
def compareTable2 (married : Bool) (resourcesBeforeBurialExclusion : Nat) : Bool × Bool :=
  (resourcesBeforeBurialExclusion ≤ (if married then 3734000 else 1871000),
   resourcesBeforeBurialExclusion ≤ (if married then 3610000 else 1809000))

theorem twoTable2Readings : compareTable2 false 1840000 = (true, false) := by decide

end Rules.PartDLowIncome
