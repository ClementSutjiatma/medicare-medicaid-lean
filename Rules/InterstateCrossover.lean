import Rules.Crossover
import Rules.SourceTime

namespace Rules.InterstateCrossover

inductive Route where | kentucky | northCarolina | oklahoma | oklahoma2016 | oregon | tennessee2015
  deriving Repr, DecidableEq
inductive Service where
  | professional | coveredOutsideKentuckyList | dialysis | transportation | ihs | medicareOnly | partBPharmacy
  deriving Repr, DecidableEq
structure Claim where
  enrollmentFrom : Nat
  enrollmentThrough : Nat
  recordDay : Nat
  verified : Bool
  kind : Service
  allowed : Nat
  deductible : Nat
  coinsurance : Nat
  credited : Nat
  cash : Nat
  otherPaid : Nat
  fee : Option Nat
  charge : Nat

structure Ledger where
  medicaidCents : Nat
  beneficiaryCents : Nat
  providerCash : Nat
  uncollectedSharing : Nat
  deriving Repr, DecidableEq

private def window : Route → Nat × Nat
  | .oklahoma2016 => (20160101,20160201)
  | .tennessee2015 => (20150101,20150201)
  | _ => (20261201,20261210)

private def civil (day : Nat) := Rules.Enrollment.validDate (day / 10000) (day / 100 % 100) (day % 100)

private def verifiedFee (c : Claim) : Except String Nat := do
  let some n := c.fee | throw "Supply the verified fee for this identical service."
  if n == 0 then throw "A verified positive applicable fee is required."
  return n

/-- An unspecified rounding convention cannot decide a binding fractional payment. -/
private def exact (numerator denominator : Nat) : Except String Nat := do
  if numerator % denominator != 0 then throw "Verify the state rounding convention for this fractional cent."
  return numerator / denominator

private def ok2016 (c : Claim) : Except String Nat := do
  let floorDue := (← verifiedFee c) - c.credited
  if floorDue > c.deductible + c.coinsurance then
    throw "The historical total-payment floor reaches beyond sharing; review the separate payment authority."
  let weighted := 3 * c.deductible + c.coinsurance
  if (c.deductible % 4 != 0 || c.coinsurance % 4 != 0) then
    throw "Verify the historical component rounding."
  return max (weighted / 4) floorDue

private def tennessee (c : Claim) (remaining prior : Nat) : Except String Nat := do
  let maximum ← verifiedFee c
  let ceiling := min (20 * min c.charge maximum) (17 * c.allowed)
  if ceiling > 20 * prior && ceiling < 20 * (prior + remaining) && ceiling % 20 != 0 then
    throw "A binding 85% ceiling requires the state's cent-rounding evidence."
  return Rules.Crossover.statePayment remaining (ceiling / 20) prior

def settle (route : Route) (event : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (c : Claim) : Except String Ledger := do
  let (first, stop) := window route
  if !civil event.value || event.value < first || event.value ≥ stop then throw "Outside the reviewed service period."
  if !civil cutoff.value || !civil c.recordDay || c.recordDay < event.value || cutoff.value < c.recordDay then
    throw "Verify a dated claim record accessible by the reviewer cutoff."
  if !c.verified || !civil c.enrollmentFrom || !civil c.enrollmentThrough || c.enrollmentFrom > event.value ||
      event.value > c.enrollmentThrough then throw "Verify QMB-plus enrollment and the applicable claim class."
  let sharing := c.deductible + c.coinsurance
  if c.allowed == 0 || c.credited + sharing != c.allowed || c.cash > c.credited ||
      c.otherPaid > sharing || c.charge < c.allowed then throw "Reconcile allowed, billed, credited, cash and sharing amounts."
  if c.otherPaid > 0 && route != .tennessee2015 then throw "Other insurance requires a separately reviewed state method."
  let remaining := sharing - c.otherPaid
  let prior := c.credited + c.otherPaid
  let due ← match route,c.kind with
    | .oklahoma, .dialysis | .oklahoma, .professional => do
      let coins ← exact (37 * c.coinsurance) 80
      pure (c.deductible + coins)
    | .oklahoma, .transportation | .oklahoma, .ihs | .kentucky, .coveredOutsideKentuckyList => pure remaining
    | .oklahoma2016, .dialysis => ok2016 c
    | .kentucky, .professional | .kentucky, .transportation | .oregon, .professional | .northCarolina, .professional =>
      pure (Rules.Crossover.statePayment remaining (min c.charge (← verifiedFee c)) prior)
    | .oregon, .medicareOnly => do
      if c.fee.isSome || c.deductible != c.allowed then
        throw "Verify the Medicare-only noninstitutional service. Only an entirely deductible line is priced by this route."
      exact (51 * c.allowed) 100
    | .northCarolina, .medicareOnly =>
      throw "Attachment 4.19-B section 24 points to a blank item number. Verify the applicable Medicare-only comparator."
    | .tennessee2015, .professional => tennessee c remaining prior
    | .tennessee2015, .partBPharmacy => pure remaining
    | _, _ => throw "The jurisdiction, period and service require a different method."
  return ⟨due,0,c.cash + c.otherPaid + due,remaining - due⟩

private def line (year : Nat) (kind : Service) : Claim :=
  ⟨year*10000+101,year*10000+1231,20261209,true,kind,10000,0,2000,8000,8000,0,some 8000,10000⟩

theorem oklahoma_dialysis_superseded :
    (settle .oklahoma2016 ⟨20160112⟩ ⟨20261209⟩ (line 2016 .dialysis)).toOption = some ⟨500,0,8500,1500⟩ ∧
    (settle .oklahoma ⟨20261204⟩ ⟨20261209⟩ (line 2026 .dialysis)).toOption = some ⟨925,0,8925,1075⟩ := by decide +kernel

theorem oklahoma_eligible_transport_receives_full_sharing :
    (settle .oklahoma ⟨20261204⟩ ⟨20261209⟩ (line 2026 .transportation)).toOption = some ⟨2000,0,10000,0⟩ := by decide +kernel

theorem oregon_pure_deductible :
    (settle .oregon ⟨20261204⟩ ⟨20261209⟩ {(line 2026 .medicareOnly) with
      deductible := 10000, coinsurance := 0, credited := 0, cash := 0, fee := none}).toOption =
        some ⟨5100,0,5100,4900⟩ := by decide +kernel

theorem north_carolina_unknown_comparator : (settle .northCarolina ⟨20261204⟩ ⟨20261209⟩
    (line 2026 .medicareOnly)).toOption = none := by decide +kernel

theorem tennessee_professional_ceiling_after_other_payment :
    (settle .tennessee2015 ⟨20150115⟩ ⟨20261209⟩ {(line 2015 .professional) with
      fee := some 9500, otherPaid := 100}).toOption = some ⟨400,0,8500,1500⟩ := by decide +kernel

end Rules.InterstateCrossover
