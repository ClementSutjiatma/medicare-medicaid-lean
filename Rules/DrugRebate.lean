import Rules.SourceTime

namespace Rules.DrugRebate

inductive DrugClass where
  | innovator | clotting | pediatric | noninnovator | unknown
  deriving Repr, DecidableEq

structure OriginalStrength where
  additional7 : Nat  -- $10^-7 per unit for the original strength
  ampMicro : Nat

inductive InitialDrugEvidence where
  | notExtension | confirmedNoEligibleOriginal | unknown
  | eligible (strengths : List OriginalStrength)

structure Pricing where
  drugClass : DrugClass
  ampMicro : Nat
  bestMicro : Option Nat
  baselineAmpMicro : Nat
  baselineCpiMilli : Nat
  quarterCpiMilli : Nat
  originals : InitialDrugEvidence
  unitsMilli : Nat
  verified : Bool

structure Rebate where
  basic7 : Nat
  additional7 : Nat
  standardMicro : Nat
  alternativeMicro : Option Nat
  ampCeilingApplies : Bool
  unitMicro : Nat
  totalNanoDollars : Nat
  deriving Repr, DecidableEq

/-- Round a nonnegative fraction to a whole unit; half goes up. -/
def nearest (n d : Nat) := (2 * n + d) / (2 * d)

/-- Follow the published 7 -> 6 -> 4 decimal sequence; express the result
in microdollars so the historical AMP ceiling retains all six places. -/
def reportedMicro (amount7 : Nat) : Nat := nearest (nearest amount7 10) 100 * 100

def basic (c : DrugClass) (amp : Nat) (bp : Option Nat) : Option Nat :=
  match c with
  | .noninnovator => if bp.isSome then none else some (nearest (amp * 130) 100)
  | .unknown => none
  | .innovator | .clotting | .pediatric => do
    let b ← bp
    let perMille := if c == .innovator then 231 else 171
    return max ((amp - b) * 10) (nearest (amp * perMille) 100)

/-- Each eligible original has its own denominator. CMS rounds its additional
rebate to six places before dividing, then truncates the ratio to nine places. -/
def maxOriginalRatio9 (strengths : List OriginalStrength) : Option Nat := do
  if strengths.isEmpty then none else
  let ratios ← strengths.mapM fun x => do
    if x.ampMicro == 0 then none else
    return (nearest x.additional7 10 * 1000000000) / x.ampMicro
  return ratios.foldl max 0

def quarterCap (year month day : Nat) : Option Bool :=
  if day != 1 then none
  else if year == 2023 && month == 10 then some true
  else if year == 2024 && [1, 4, 7, 10].contains month then some false
  else none

/-- A completed quarterly input packet can first support this reconstruction after
the quarter closes. Its dated version must have reached the selected audience. -/
def inputAvailable (year month : Nat) (observed cutoff : Rules.SourceTime.AccessDay) : Bool :=
  let followingQuarter := if month == 10 then (year + 1) * 10000 + 101
                          else year * 10000 + (month + 3) * 100 + 1
  followingQuarter ≤ observed.value && observed.value ≤ cutoff.value

theorem later_pricing_packet_withheld (y m : Nat) (known cutoff : Rules.SourceTime.AccessDay)
    (h : cutoff.value < known.value) : inputAvailable y m known cutoff = false := by
  simp [inputAvailable, Nat.not_le_of_gt h]

def applyCap (capped : Bool) (amp amount : Nat) : Nat :=
  if capped then min amp amount else amount

def calculate (year month day : Nat) (p : Pricing) : Except String Rebate := do
  let some capped := quarterCap year month day | throw "outside the reviewed rebate-quarter starts"
  if !p.verified then throw "quarterly input record required"
  if p.ampMicro == 0 || p.baselineAmpMicro == 0 || p.baselineCpiMilli == 0 || p.quarterCpiMilli == 0 then
    throw "active priced product with the applicable positive inflation baselines required"
  let some b := basic p.drugClass p.ampMicro p.bestMicro | throw "drug classification or best-price input unresolved"
  let inflationBenchmark := nearest (p.baselineAmpMicro * 10 * p.quarterCpiMilli) p.baselineCpiMilli
  let a := p.ampMicro * 10 - inflationBenchmark
  let standard := reportedMicro (b + a)
  let alternative ← match p.originals with
    | .unknown => throw "initial-product status or complete strength set unresolved"
    | .notExtension => pure none
    | .confirmedNoEligibleOriginal =>
      if p.drugClass == .noninnovator then throw "line extension cannot be a noninnovator"
      else pure none
    | .eligible strengths => do
      if p.drugClass == .noninnovator then throw "line extension cannot be a noninnovator"
      let some ratio := maxOriginalRatio9 strengths | throw "incomplete or unpriced eligible strength set"
      pure (some (reportedMicro (b + nearest (p.ampMicro * 10 * ratio) 1000000000)))
  let selected := max standard (alternative.getD 0)
  if selected == 0 then throw "small positive-AMP rounding exception needs non-rounded manufacturer or CMS URA"
  let unit := applyCap capped p.ampMicro selected
  return ⟨b, a, standard, alternative, capped, unit, unit * p.unitsMilli⟩

theorem prior_quarter_never_exceeds_amp (amp amount : Nat) : applyCap true amp amount ≤ amp := by
  exact Nat.min_le_left _ _

def capWitness : Pricing :=
  ⟨.innovator, 100000000, some 100000000, 1000000, 100000, 100000,
   .notExtension, 2000, true⟩

theorem cap_change :
    (calculate 2023 10 1 capWitness).toOption.map (·.unitMicro) = some 100000000 ∧
    (calculate 2024 1 1 capWitness).toOption.map (·.unitMicro) = some 122100000 := by decide

theorem special_minimum_and_generic :
    basic .clotting 100000000 (some 100000000) = some 171000000 ∧
    basic .pediatric 100000000 (some 100000000) = some 171000000 ∧
    basic .noninnovator 100000000 none = some 130000000 ∧
    basic .clotting 100000000 (some 50000000) = some 500000000 := by decide

def lineWitness : Pricing :=
  ⟨.innovator, 300000000, some 250000000, 100000000, 170000, 200000,
   .eligible [⟨2000000000, 280000000⟩, ⟨1250000000, 275000000⟩, ⟨1100000000, 270000000⟩],
   1000, true⟩

theorem cms_line_extension_example :
    (calculate 2024 1 1 lineWitness).toOption.map (·.standardMicro) = some 251652900 ∧
    (calculate 2024 1 1 lineWitness).toOption.map (·.unitMicro) = some 283585700 := by decide

theorem generic_inflation_example :
    (calculate 2024 1 1 ⟨.noninnovator, 357911, none, 244795, 238031, 239083, .notExtension,
      1000, true⟩).toOption.map (·.unitMicro) = some 158600 := by decide

end Rules.DrugRebate
