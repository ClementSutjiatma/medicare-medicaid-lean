import Rules.SourceTime
import Rules.FederalMatch

namespace Rules.TerritoryAllotment

/-- Exact nonnegative rational in cents. Generated denominators are positive. -/
structure Amount where
  numerator : Nat
  denominator : Nat
  deriving DecidableEq, Repr

def scaled (a : Amount) (n d : Nat) : Amount :=
  let top := a.numerator*n
  let bottom := a.denominator*d
  let g := top.gcd bottom
  ⟨top/g,bottom/g⟩

/-- Published percentage change plus 100%, as basis points, in final annual CMS announcements.
These are rounded published rates. Further administrative rounding needs its own authority. -/
def growthFactors : List Nat :=
  [10464,10754,10466,10031,10334,10140,9597,10402,11176,11175,10122,10194,10521,10285,
   10731,10508,10801,10858,10427,11365]

def nationalReference (fy : Nat) : Option Amount :=
  if fy == 2006 then some ⟨2812500000,1⟩
  else if fy < 2007 || fy > 2027 then none
  else some ((growthFactors.take (fy-2007)).foldl (fun a b => scaled a b 10000) ⟨3750000000,1⟩)

def fiscalYear (d : Nat) := d / 10000 + (if d / 100 % 100 ≥ 10 then 1 else 0)
private def civil (d : Nat) := Rules.Enrollment.validDate (d/10000) (d/100 % 100) (d%100)

inductive Plan where
  | approved (residentUnion : Nat)
  | excluded
  | unverified
  deriving DecidableEq, Repr

structure Census where
  americanSamoa : Plan
  guam : Plan
  marianas : Plan
  puertoRico : Plan
  virginIslands : Plan

private def Census.row (c : Census) : String → Option Plan
  | "AS" => some c.americanSamoa
  | "GU" => some c.guam
  | "MP" => some c.marianas
  | "PR" => some c.puertoRico
  | "VI" => some c.virginIslands
  | _ => none

private def count : Plan → Except String Nat
  | .approved n => pure n
  | .excluded => pure 0
  | .unverified => throw "Resolve the territory's approved-plan status and the Secretary's deduplicated Part A-or-B count."

structure Allocation where
  national : Amount
  fraction : Amount
  administrationLimit : Option Amount
  accountedInsideExistingCap : Bool
  usingPublishedGrowth : Bool
  deriving DecidableEq, Repr

/-- The fiscal event, population estimate reference date, and review access come from different fields.
An additional dollar award requires a verified national release and the Secretary's population snapshot. -/
def allocate (fy : Nat) (funding : Rules.SourceTime.EventDay) (cutoff : Rules.SourceTime.AccessDay)
    (state : String) (populationAsOf recordAsOf : Nat) (factsVerified : Bool)
    (verifiedAggregateCents : Option Nat) (c : Census) : Except String Allocation := do
  let some reference := nationalReference fy | throw "Outside the reviewed fiscal years."
  if !civil funding.value || fiscalYear funding.value != fy || funding.value < 20060101 then
    throw "Select a date within the applicable federal funding period."
  if !civil cutoff.value || !civil recordAsOf || !civil populationAsOf || populationAsOf ≥ (fy-1)*10000+1001 ||
      recordAsOf < populationAsOf || recordAsOf > cutoff.value || !factsVerified then
    throw "Verify the approved-plan roster and Secretary's latest pre-year unduplicated resident counts as available at the reviewer cutoff."
  let some plan := c.row state | throw "Select one of AS, GU, MP, PR, or VI."
  let selected ← count plan
  let rows := [c.americanSamoa,c.guam,c.marianas,c.puertoRico,c.virginIslands]
  let counts ← rows.mapM count
  if counts.sum == 0 then throw "A positive denominator from the eligible territories is required."
  let national ← match verifiedAggregateCents with
    | some value => do
      if value == 0 || (fy ≤ 2007 && value != reference.numerator) then throw "Verify the national release for this fiscal period."
      pure (⟨value,1⟩ : Amount)
    | none => pure reference
  let share := scaled national selected counts.sum
  let integrated := fy == 2020 || fy == 2021
  return ⟨national,share,(if integrated then none else some (scaled share 1 10)),integrated,
    fy > 2007 && verifiedAggregateCents.isNone⟩

inductive Expense where | approvedDrugAssistance | ordinaryAdministration
  deriving DecidableEq, Repr

structure Draw where
  matchedBeforeLimits : Amount
  federalClaimable : Nat
  unclaimedExpense : Nat
  administrationUsedAfter : Nat
  balanceAfter : Nat
  deriving DecidableEq, Repr

/-- A separate funding ledger conditional on verified award, prior draw history and allowable net costs.
Only ordinary 50% administration and the regular medical FMAP are covered. -/
def draw (fy : Nat) (paid : Rules.SourceTime.EventDay) (cutoff : Rules.SourceTime.AccessDay)
    (recordAsOf : Nat) (jurisdiction : String) (kind : Expense) (verified : Bool)
    (award prior adminPrior expense : Nat) : Except String Draw := do
  if ![2026,2027].contains fy || !civil paid.value || fiscalYear paid.value != fy ||
      !civil cutoff.value || !civil recordAsOf || recordAsOf < paid.value || recordAsOf > cutoff.value then
    throw "Verify expenditure payment date, federal fiscal year and access to the award and payment ledger."
  if !Rules.FederalMatch.isTerritory jurisdiction || !verified || award == 0 || prior > award || adminPrior > prior ||
      10*adminPrior > award then throw "Verify approved plan, actual federal award, allowable costs, prior draws, and prior administration."
  let rate := if kind == .ordinaryAdministration then 50 else if jurisdiction == "PR" then 76 else 83
  let matched := scaled ⟨expense,1⟩ rate 100
  let available := award-prior
  let adminAvailable := award/10-adminPrior
  let room := if kind == .ordinaryAdministration then min available adminAvailable else available
  if matched.denominator != 1 && matched.numerator < room*matched.denominator then
    throw "The federal match falls between cents. Verify the agency's expenditure rounding convention."
  let amount := min room (matched.numerator / matched.denominator)
  return ⟨matched,amount,expense-amount,adminPrior + (if kind == .ordinaryAdministration then amount else 0),available-amount⟩

private def synthetic : Census := ⟨.approved 20,.approved 60,.excluded,.approved 900,.approved 20⟩

theorem first_three_quarters_start_in_january :
    (allocate 2006 ⟨20051231⟩ ⟨20261209⟩ "GU" 20050915 20261209 true none synthetic).toOption = none ∧
    (allocate 2006 ⟨20060101⟩ ⟨20261209⟩ "GU" 20050915 20261209 true none synthetic).toOption =
      some ⟨⟨2812500000,1⟩,⟨168750000,1⟩,some ⟨16875000,1⟩,false,false⟩ := by decide +kernel

theorem fy2008_uses_2007_base : nationalReference 2008 = some ⟨3924000000,1⟩ := by decide +kernel

theorem suspended_period_has_no_separate_admin_limit :
    (allocate 2020 ⟨20200501⟩ ⟨20261209⟩ "GU" 20190920 20261209 true (some 100000) synthetic).toOption =
      some ⟨⟨100000,1⟩,⟨6000,1⟩,none,true,false⟩ := by decide +kernel

theorem administration_limited_by_remaining_tenth :
    (draw 2027 ⟨20261203⟩ ⟨20261209⟩ 20261204 "GU" .ordinaryAdministration true 100000 40000 9900 6000).toOption =
      some ⟨⟨3000,1⟩,100,5900,10000,59900⟩ := by decide +kernel

theorem grant_balance_limits_regular_fmap :
    (draw 2027 ⟨20261203⟩ ⟨20261209⟩ 20261204 "PR" .approvedDrugAssistance true 10000 9500 0 10000).toOption =
      some ⟨⟨7600,1⟩,500,9500,0,0⟩ := by decide +kernel

end Rules.TerritoryAllotment
