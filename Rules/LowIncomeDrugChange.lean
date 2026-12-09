import Rules.PartDLowIncome

namespace Rules.LowIncomeDrugChange

inductive Class where | generic | preferredMultipleSource | other deriving DecidableEq

/-- Awarded, community-dwelling full-benefit dual at or below 100% FPL.
The prior cap, September CPI factor and clause (iii) cap are for this drug class
and plan year. An exact half-step requires separate rounding evidence. -/
def ceiling2028 (kind : Class) (priorCents growthNumer growthDenom standardCents : Option Nat) : Option Nat := do
  if kind == .generic then return 0
  let prior ← priorCents
  let numerator ← growthNumer
  let denominator ← growthDenom
  let standard ← standardCents
  if denominator == 0 || numerator < denominator then none else
    let step := if kind == .preferredMultipleSource then 5 else 10
    let scaled := prior * numerator
    let unit := denominator * step
    let low := (scaled / unit) * step
    let remainder := scaled % unit
    -- Once the ordinary cap is binding, either tie convention gives that cap.
    if 2 * remainder == unit && low < standard then none else
      return min standard (if 2 * remainder > unit then low + step else low)

theorem genericRequiresNoForecast (prior n d standard : Option Nat) :
    ceiling2028 .generic prior n d standard = some 0 := rfl

theorem separatesPreferredFromGeneric :
    ceiling2028 .preferredMultipleSource (some 165) (some 100) (some 100) (some 580) = some 165 := by decide

end Rules.LowIncomeDrugChange
