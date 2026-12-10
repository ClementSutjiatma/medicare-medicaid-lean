import Rules.SourceTime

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

private def lupaLines (v r : Visits) (wage : Nat) : List Nat :=
  [geographic (v.aide * r.aide) wage, geographic (v.mss * r.mss) wage,
   geographic (v.ot * r.ot) wage, geographic (v.pt * r.pt) wage,
   geographic (v.sn * r.sn) wage, geographic (v.slp * r.slp) wage]

private def lupa (v r : Visits) (first : FirstVisit) (wage : Nat) : Option Payment := do
  let premiumBase ← match first with
    | .subsequent => some 0
    | .sn => if v.sn > 0 then some (halfUp (r.sn * 7200) 10000) else none
    | .pt => if v.pt > 0 then some (halfUp (r.pt * 6225) 10000) else none
    | .ot => if v.ot > 0 then some (halfUp (r.ot * 7238) 10000) else none
    | .slp => if v.slp > 0 then some (halfUp (r.slp * 6696) 10000) else none
    | .unknown => none
  let premium := geographic premiumBase wage
  return ⟨.lupa, (lupaLines v r wage).sum + premium, premium⟩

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

inductive Discipline where | aide | mss | ot | pt | sn | slp deriving Repr, DecidableEq

/-- One distinct covered visit with its already adjudicated number of 15-minute units. -/
structure OutlierVisit where
  serviceDate : Nat
  discipline : Discipline
  units : Nat
  deriving Repr, DecidableEq

private def Visits.add (a b : Visits) : Visits :=
  ⟨a.aide+b.aide, a.mss+b.mss, a.ot+b.ot, a.pt+b.pt, a.sn+b.sn, a.slp+b.slp⟩

private def sumVisits (lines : List OutlierVisit) (amount : OutlierVisit → Nat) : Visits :=
  lines.foldl (fun v l =>
    let n := amount l
    match l.discipline with
    | .aide => {v with aide := v.aide + n} | .mss => {v with mss := v.mss + n}
    | .ot => {v with ot := v.ot + n} | .pt => {v with pt := v.pt + n}
    | .sn => {v with sn := v.sn + n} | .slp => {v with slp := v.slp + n}) ⟨0,0,0,0,0,0⟩

/-- Claims manual §10.1.21. Both 2025 rate schedules rank MSS, SLP, PT, OT, SN, aide
in that order. Keep up to 32 units each date, starting with the most expensive. -/
def capDay (v : Visits) : Visits :=
  let m := min v.mss 32
  let s := min v.slp (32 - m)
  let p := min v.pt (32 - m - s)
  let o := min v.ot (32 - m - s - p)
  let n := min v.sn (32 - m - s - p - o)
  ⟨min v.aide (32 - m - s - p - o - n),m,o,p,n,s⟩

theorem capDay_total_le (v : Visits) : (capDay v).total ≤ 32 := by
  simp only [capDay, Visits.total]
  omega

private def periodUnits (lines : List OutlierVisit) : Visits :=
  (lines.map OutlierVisit.serviceDate).eraseDups.foldl (fun total day =>
    total.add (capDay (sumVisits (lines.filter (·.serviceDate == day)) OutlierVisit.units)))
    ⟨0,0,0,0,0,0⟩

private def unitRates : Quality → Option Visits
  | .met => some ⟨1862,7350,6054,6077,5783,6400⟩
  | .missed => some ⟨1826,7207,5936,5958,5671,6275⟩
  | .unknown => none

/-- Agency's two prior-payment fields on the claim at this processing event. -/
structure AgencyTotals where
  knownOn : Nat
  payments : Nat
  outliers : Nat
  deriving Repr

private def applyAgencyCap (amount cutoff : Nat) (prior : Option AgencyTotals) : Option Nat := do
  if amount == 0 then return 0
  let a ← prior
  guard (a.knownOn ≤ cutoff && a.outliers ≤ a.payments)
  -- CMS Pricer bypasses the cap check when either prior field is zero. The general manual
  -- describes an annual ceiling. Leave that case for reconciliation when the readings diverge.
  if a.outliers + amount ≤ halfUp a.payments 10 then return amount
  if a.outliers == 0 then none else return 0

structure OutlierPayment where
  base : Payment
  regularLupaLines : List Nat
  submittedUnits : Nat
  includedUnits : Nat
  imputedCost : Nat
  fixedLoss : Nat
  threshold : Nat
  calculatedOutlier : Nat
  payableOutlier : Option Nat
  deriving Repr

/-- Covered claim-level outlier, conditional on eligibility and dated records. A missing agency
snapshot can withhold the capped amount without losing the claim-level calculation. -/
def priceOutlier (sy sm sd ey em ed cutoff : Nat) (recordDate : Option Nat) (verified : Bool)
    (quality : Quality) (weight threshold wage : Option Nat) (lines : List OutlierVisit)
    (first : FirstVisit) (period : PeriodClass) (span : Option Nat)
    (prior : Option AgencyTotals) : Option OutlierPayment := do
  let beginDay := sy*10000 + sm*100 + sd
  let throughDay := ey*10000 + em*100 + ed
  let known ← recordDate
  guard (throughDay ≤ known && known ≤ cutoff)
  guard (lines.all (fun l => beginDay ≤ l.serviceDate && l.serviceDate ≤ throughDay &&
    Rules.Enrollment.validDate (l.serviceDate / 10000) (l.serviceDate / 100 % 100)
      (l.serviceDate % 100) && l.units > 0))
  let visits := sumVisits lines (fun _ => 1)
  let base ← price sy sm sd ey em ed verified quality weight threshold wage (some visits) first period span
  -- For a PEP the input span is the first through last billable service date, inclusive.
  if period == .transfer || period == .sameHhaReadmit then
    let days ← span
    let dates := lines.map (fun l => day2025 (l.serviceDate / 100 % 100) (l.serviceDate % 100))
    let firstDay ← dates.min?
    let lastDay ← dates.max?
    guard (days == lastDay - firstDay + 1)
  let (standardRate, visitRates) ← rates quality
  let r ← unitRates quality
  let w ← wage
  let v := periodUnits lines
  let cost := geographic (v.aide*r.aide) w + geographic (v.mss*r.mss) w +
    geographic (v.ot*r.ot) w + geographic (v.pt*r.pt) w +
    geographic (v.sn*r.sn) w + geographic (v.slp*r.slp) w
  let loss := geographic (halfUp (standardRate*35) 100) w
  let limit := base.grossCents + loss
  let amount := if base.branch == .lupa then 0 else halfUp ((cost - limit)*80) 100
  let regular := if base.branch == .lupa then lupaLines visits visitRates w else []
  return ⟨base, regular, (lines.map OutlierVisit.units).sum, v.total, cost, loss, limit, amount,
    applyAgencyCap amount cutoff prior⟩

theorem exact_outlier_pool_is_payable :
    applyAgencyCap 52160 20261209 (some ⟨20250601,1000000,47840⟩) = some 52160 ∧
    applyAgencyCap 52160 20261209 (some ⟨20250601,1000000,47841⟩) = some 0 := by decide

/-- Benefit Policy Manual step 4 reverses subtraction relative to §484.240(c). For costs
over the threshold its signed difference is negative, while the regulatory excess is positive. -/
theorem manual_step_four_reverses_sign (cost threshold : Int) (h : threshold < cost) :
    threshold - cost < 0 ∧ 0 < cost - threshold := by omega

end Rules.HomeHealth
