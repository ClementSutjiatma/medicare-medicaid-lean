import Rules.Enrollment

namespace Rules.HomeHealth

inductive Quality where | met | missed | unknown deriving DecidableEq, Repr
inductive FirstVisit where | sn | pt | ot | slp | subsequent | unknown deriving DecidableEq, Repr
inductive PeriodClass where | standard | transfer | sameHhaReadmit | unknown deriving DecidableEq, Repr
inductive Branch where | full | shortened | lupa deriving DecidableEq, Repr

/-- Six distinct, aggregated revenue lines in the order used by the CLI. -/
structure Visits where
  aide : Nat
  mss : Nat
  ot : Nat
  pt : Nat
  sn : Nat
  slp : Nat
  deriving DecidableEq, Repr

structure Payment where
  branch : Branch
  grossCents : Nat
  firstVisitPremiumCents : Nat
  deriving DecidableEq, Repr

def Visits.total (v : Visits) : Nat := v.aide + v.mss + v.ot + v.pt + v.sn + v.slp

private def rates : Quality → Option (Nat × Visits)
  | .met => some (205735, ⟨7820, 27685, 19008, 18879, 17273, 20522⟩)
  | .missed => some (201728, ⟨7668, 27146, 18638, 18511, 16936, 20122⟩)
  | .unknown => none

/-- Positive decimal half-up, with numerator and denominator expressed in the same units. -/
private def halfUp (n d : Nat) : Nat := (2 * n + d) / (2 * d)

/-- CMS HHA Pricer rounds the geographically adjusted labor and the nonlabor portions separately. -/
private def geographic (cents wage : Nat) : Nat :=
  halfUp (cents * 749 * wage) 10000000 + halfUp (cents * 251) 1000

private def lupa (v r : Visits) (first : FirstVisit) (wage : Nat) : Option Payment := do
  let premiumBase ← match first with
    | .subsequent => some 0
    | .sn => if v.sn > 0 then some (halfUp (r.sn * 7200) 10000) else none
    | .pt => if v.pt > 0 then some (halfUp (r.pt * 6225) 10000) else none
    | .ot => if v.ot > 0 then some (halfUp (r.ot * 7238) 10000) else none
    | .slp => if v.slp > 0 then some (halfUp (r.slp * 6696) 10000) else none
    | .unknown => none
  let premium := geographic premiumBase wage
  let byLine := geographic (v.aide * r.aide) wage + geographic (v.mss * r.mss) wage
    + geographic (v.ot * r.ot) wage + geographic (v.pt * r.pt) wage
    + geographic (v.sn * r.sn) wage + geographic (v.slp * r.slp) wage
  return ⟨.lupa, byLine + premium, premium⟩

/-- Called only after both dates have been validated as dates in CY 2025, which has 365 days. -/
private def day2025 (month day : Nat) : Nat :=
  ([0,31,59,90,120,151,181,212,243,273,304,334][month - 1]?.getD 0) + day

/-- Conditional gross covered home health PPS payment. The source-backed wrapper supplies the
matched HIPPS row and county wage. Standard scope requires all exclusions enumerated in the
method documentation to have been checked. spanDays is the inclusive billable span for a PEP. -/
def price (sy sm sd ey em ed : Nat) (standard : Bool) (quality : Quality)
    (weight threshold wage : Option Nat) (visits : Option Visits) (first : FirstVisit)
    (period : PeriodClass) (spanDays : Option Nat) : Option Payment := do
  guard (standard && sy == 2025 && ey == 2025 &&
    Rules.Enrollment.validDate sy sm sd && Rules.Enrollment.validDate ey em ed)
  let start := day2025 sm sd
  let finish := day2025 em ed
  guard (start ≤ finish && finish < start + 30)
  let (base, visitRates) ← rates quality
  let w ← wage
  let t ← threshold
  let v ← visits
  guard (w > 0 && t ≥ 2 && t ≤ 5 && v.total > 0)
  let prorate ← match period with
    | .standard => some (none : Option Nat)
    | .unknown => none
    | .transfer | .sameHhaReadmit => do
      let days ← spanDays
      guard (days > 0 && days ≤ finish - start + 1)
      pure (some days)
  if v.total < t then
    return ← lupa v visitRates first w
  let factor ← weight
  guard (factor > 0)
  let basis := geographic (halfUp (base * factor) 10000) w
  match prorate with
  | none => return ⟨.full, basis, 0⟩
  | some days =>
    -- The Pricer rounds days/30 to two decimals before multiplying the HHRG payment.
    let percent := halfUp (100 * days) 30
    return ⟨.shortened, halfUp (basis * percent) 100, 0⟩

private def autauga (q : Quality) (sn : Nat) (f : FirstVisit) (p : PeriodClass) (days : Option Nat) :=
  price 2025 5 1 2025 5 30 true q (some 10912) (some 4) (some 8475)
    (some ⟨0,0,0,0,sn,0⟩) f p days

theorem threshold_boundary : autauga .met 4 .subsequent .standard none = some ⟨.full,198855,0⟩ := by decide

theorem initial_lupa_premium : autauga .met 3 .sn .standard none = some ⟨.lupa,56918,11017⟩ := by decide

theorem partial_period_prorated : autauga .met 4 .subsequent .transfer (some 11) =
    some ⟨.shortened,73576,0⟩ := by decide

theorem unknown_quality_withholds : autauga .unknown 4 .subsequent .standard none = none := by decide

theorem missed_reporting_uses_lower_base :
    autauga .missed 4 .subsequent .standard none = some ⟨.full,194983,0⟩ := by decide

theorem validated_shortened_lupa :
    autauga .met 3 .subsequent .sameHhaReadmit (some 11) = some ⟨.lupa,45901,0⟩ := by decide

theorem zero_partial_span_withholds_lupa :
    autauga .met 3 .subsequent .transfer (some 0) = none := by decide

theorem subsequent_lupa : autauga .met 3 .subsequent .standard none = some ⟨.lupa,45901,0⟩ := by decide

theorem missing_first_discipline : autauga .met 3 .ot .standard none = none := by decide

theorem invalid_period_withholds :
    price 2025 2 29 2025 3 1 true .met (some 10912) (some 4) (some 8475)
      (some ⟨0,0,0,0,4,0⟩) .subsequent .standard none = none := by decide

end Rules.HomeHealth
