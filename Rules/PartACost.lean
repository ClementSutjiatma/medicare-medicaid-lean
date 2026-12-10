import Rules.Medicare
import Std.Time

namespace Rules.PartACost
open Rules.Medicare Std.Time

inductive Setting where
  | hospital | snf
  deriving Repr, DecidableEq

inductive ReserveElection where
  | use | decline | unknown
  deriving Repr, DecidableEq

structure Facts where
  setting : Setting
  prior : Benefits
  deductibleAssessed : Option Bool
  reserveElection : ReserveElection
  dailyChargeCents : Nat
  ordinary : Bool

structure Ledger where
  used : Benefits
  deductibleCents : Nat := 0
  hospitalCoinsuranceCents : Nat := 0
  reserveCoinsuranceCents : Nat := 0
  snfCoinsuranceCents : Nat := 0
  daysWithoutBenefit : Nat := 0
  daysReserveDeclined : Nat := 0
  deriving Repr, DecidableEq

def coveredCost (l : Ledger) : Nat :=
  l.deductibleCents + l.hospitalCoinsuranceCents + l.reserveCoinsuranceCents + l.snfCoinsuranceCents

/-- Annual rate in eighths of the inpatient deductible, expressed in US cents. -/
def rateEighth : Nat → Option Nat
  | 2024 => some 20400
  | 2025 => some 20950
  | 2026 => some 21700
  | _ => none

/-- Ordinary countable care days within a single spell. Uncovered-day charges
are deliberately left undetermined; the ledger measures covered cost sharing. -/
def chargeDay (f : Facts) (eighth : Nat) (l : Ledger) : Except String Ledger := do
  let b := l.used
  let charge := f.dailyChargeCents
  match f.setting with
  | .snf =>
    match snfTier b.snfUsed with
    | .exhausted => pure { l with daysWithoutBenefit := l.daysWithoutBenefit + 1 }
    | .full => pure { l with used := { b with snfUsed := b.snfUsed + 1 } }
    | .coinsurance =>
      return { l with
        used := { b with snfUsed := b.snfUsed + 1 }
        snfCoinsuranceCents := l.snfCoinsuranceCents + snfCoinsurance eighth charge }
  | .hospital =>
    match hospitalTier b false with
    | .full => pure { l with used := consumeHospital b false }
    | .coinsurance =>
      return { l with
        used := consumeHospital b false
        hospitalCoinsuranceCents := l.hospitalCoinsuranceCents + hospitalOrdinaryCoinsurance eighth charge }
    | .noDay => pure { l with daysWithoutBenefit := l.daysWithoutBenefit + 1 }
    | .reserve =>
      -- A uniform charge gives the same daily and average charge for this stay.
      if charge ≤ 4 * eighth || f.reserveElection == .decline then
        return { l with daysReserveDeclined := l.daysReserveDeclined + 1 }
      if f.reserveElection == .unknown then throw "reserve election remains unknown"
      return { l with used := consumeHospital b false, reserveCoinsuranceCents := l.reserveCoinsuranceCents + 4 * eighth }

def calculate (editionYear : Nat) (first last : PlainDate) (f : Facts) : Except String Ledger := do
  let startYear := first.year.toInt.toNat
  let endYear := last.year.toInt.toNat
  let span := last.toDaysSinceUNIXEpoch.toInt - first.toDaysSinceUNIXEpoch.toInt
  if span < 0 || endYear != editionYear || startYear < 2024 || startYear + 1 < endYear then
    throw "dates outside the supported annual notice or reversed"
  if !f.ordinary || f.prior.regularUsed > 90 || f.prior.reserveUsed > 60 || f.prior.snfUsed > 100 then
    throw "ordinary countable care and a valid opening benefits history required"
  let some firstRate := rateEighth startYear | throw "unsupported rates"
  let some lastRate := rateEighth endYear | throw "unsupported rates"
  let count := span.toNat + 1
  if f.setting == .hospital && f.deductibleAssessed.isNone then throw "deductible history required"
  if f.setting == .hospital && f.prior.regularUsed > 0 && f.deductibleAssessed == some false then
    throw "deductible history contradicts prior hospital use"
  if f.setting == .hospital && f.prior.regularUsed + count > 90 && startYear != endYear &&
      f.reserveElection != .decline && f.dailyChargeCents > 4 * firstRate && f.dailyChargeCents ≤ 4 * lastRate then
    throw "cross-year reserve election needs a stay-specific average charge determination"
  let firstHospital := f.setting == .hospital && f.deductibleAssessed == some false
  let totalCharges := count * f.dailyChargeCents
  let deductible := if firstHospital then min (8 * firstRate) totalCharges else 0
  let opening : Ledger := { used := f.prior, deductibleCents := deductible }
  let earlierDays := if startYear == endYear then 0 else count - last.dayOfYear.val.toNat
  let ledger ← (List.range count).foldlM (fun l n =>
    chargeDay f (if n < earlierDays then firstRate else lastRate) l) opening
  if coveredCost ledger > totalCharges then throw "itemized charge allocation is required"
  return ledger

theorem snf_day_twenty_one (f : Facts) (l : Ledger) (e : Nat)
    (hs : f.setting = .snf) (hu : l.used.snfUsed = 20) :
    (chargeDay f e l).toOption.map (·.snfCoinsuranceCents) =
      some (l.snfCoinsuranceCents + min e f.dailyChargeCents) := by
  simp [chargeDay, hs, snfTier, hu, snfCoinsurance, Except.toOption]
  exact ⟨_, rfl, rfl⟩

def boundaryFacts : Facts := ⟨.hospital, ⟨60, 0, 0⟩, some true, .use, 200000, true⟩

theorem new_year_coinsurance :
    (calculate 2026 date("2025-12-31") date("2026-01-01") boundaryFacts).toOption.map coveredCost =
      some 85300 := by rfl

theorem reserve_boundary :
    (chargeDay boundaryFacts 21700 {used := ⟨90, 59, 0⟩}).toOption.map (·.used.reserveUsed) = some 60 ∧
    (chargeDay boundaryFacts 21700 {used := ⟨90, 60, 0⟩}).toOption.map (·.daysWithoutBenefit) = some 1 ∧
    (chargeDay { boundaryFacts with dailyChargeCents := 86800 } 21700
      {used := ⟨90, 59, 0⟩}).toOption.map (·.daysReserveDeclined) = some 1 := by decide

theorem new_year_first_deductible_once :
    (calculate 2025 date("2024-12-31") date("2025-01-01")
      {boundaryFacts with prior := ⟨0, 0, 0⟩, deductibleAssessed := some false}).toOption.map coveredCost =
        some 163200 := by rfl

end Rules.PartACost
