import Rules.Crossover
import Rules.SourceTime

namespace Rules.CrossoverLedgers
open Rules.SourceTime

inductive Jurisdiction where | ga | me | nm | nd | wv deriving DecidableEq
inductive Kind where | office | hospital | outpatient | nursing | qmbHospital | qualifiedOther | drg deriving DecidableEq
structure Claim where
  qmb : Bool
  plus : Bool
  verified : Bool
  fromDay : Nat
  through : Nat
  seen : List AccessDay
  remittanceSeen : AccessDay
  kind : Kind
  approved : Nat
  medicare : Nat
  deductible : Nat
  coinsurance : Nat
  fee : Option Nat
  comparison : Option Nat
  percentBps : Option Nat
  laterRate : Option Nat
  filing : String
  elapsedUntilSent : Option Nat
  elapsedUntilReceived : Option Nat
  observed : Option Nat
structure Ledger where
  amount : Option Nat
  benchmark : Option Nat := none
  alternate : Option Nat := none
  detail : String

def exactRatio (cents n d : Nat) : Option Nat :=
  if d == 0 || cents*n % d != 0 then none else some (cents*n/d)

def georgiaNursingCap (serviceRate : Nat) (_laterRate : Option Nat) := serviceRate

def agree (n m : Nat) (why : String) : Ledger :=
  ⟨if n == m then some n else none, some n, some m, why⟩

def ndFilingDays (sent received : Nat) := 60 ≤ sent && sent ≤ received && received ≤ 180

def settle (jur : Jurisdiction) (svc event : EventDay) (access : AccessDay) (c : Claim) : Except String Ledger := do
  let lo := if jur == .nd then 20260601 else 20261201
  if !(lo ≤ svc.value && svc.value ≤ event.value && event.value < 20261210 && event.value ≤ access.value) then
    throw "Service, payer event or cutoff outside the reviewed interval."
  if !c.verified || !c.qmb || !(c.fromDay ≤ svc.value && svc.value ≤ c.through) then
    throw "Verify assigned Medicare, QMB eligibility, setting, rate and billing facts."
  if (c.remittanceSeen :: c.seen).any (·.value > access.value) || c.remittanceSeen.value < svc.value then
    throw "Claim evidence unavailable by cutoff or remittance timing impossible."
  if jur != .nd && (c.elapsedUntilSent.isSome || c.elapsedUntilReceived.isSome || c.filing != "not-applicable") then
    throw "Filing fields only apply to North Dakota."
  if !(jur == .ga && c.kind == .nursing) && c.laterRate.isSome then throw "Later rate applies only to Georgia SNF."
  if !(jur == .ga && c.kind == .outpatient) && c.percentBps.isSome then throw "Percent-of-charges rate is not used for this service."
  if !(jur == .ga && (c.kind == .outpatient || c.kind == .hospital) || jur == .nm && c.kind == .drg) &&
      c.comparison.isSome then throw "Second rate is not used for this service."
  let share := c.deductible + c.coinsurance
  if share + c.medicare != c.approved then throw "Reconcile the primary EOMB amounts."
  let fee : Except String Nat := c.fee.elim (.error "Missing verified state-rate basis.") .ok
  let cmp : Except String Nat := c.comparison.elim (.error "Missing required per-case cap or billed charge.") .ok
  let limit := fun stateRate => Rules.Crossover.statePayment share stateRate c.medicare
  let done := fun n label => Ledger.mk (some n) none none label
  match jur,c.kind with
  | .ga,.hospital | .ga,.outpatient =>
    let some scaled := exactRatio (← fee) 856 1000 | throw "No rounding rule verified for the 85.6% base."
    let perCase ← cmp
    if c.kind == .hospital then
      return done (min perCase (limit scaled)) "in-state inpatient: 85.6% of hospital DRG base with capital and GME, less Medicare, limited to sharing and applicable per-case ceiling"
    let some pct := c.percentBps | throw "Outpatient percent-of-charges on the date of payment required."
    if pct > 10000 then throw "Unreviewed hospital percentage."
    let some product := exactRatio share pct 10000 | throw "Fractional-cent percentage product needs a rounding rule."
    return agree (min perCase product) (min scaled product) "outpatient instruction per-case limit compared with adjacent 85.6%-base language; no other payers or copays"
  | .ga,.nursing =>
    if c.deductible != 0 then throw "State nursing provision specifies coinsurance claims."
    let ceiling := georgiaNursingCap (← fee) c.laterRate
    return ⟨if share == 0 || ceiling == 0 then some 0 else none, some ceiling, none,
      "facility's Medicaid per diem for dates of service caps crossover coinsurance, without later per-diem adjustment; amount below ceiling requires additional adjudication evidence"⟩
  | .me,.office => return done share "listed physician, assigned Medicare EOB, Medicare allowed amount controls"
  | .me,.qualifiedOther => return done (limit (← fee)) "verified unlisted assignment-required provider, lower Medicare/department allowance"
  | .me,.qmbHospital =>
    if c.plus then throw "Hospital/SNF conditional exception specifically concerns QMB-only."
    return agree share (limit (← fee)) "verify CMS approval of MaineCare's QMB-only hospital/SNF limitation before choosing divergent candidates"
  | .nm,.office => return done (limit (← fee)) "comparable methodologies, assigned Part B service, primary responsibility caps state payment"
  | .nm,.drg =>
    let special := min (← fee) (← cmp) - c.medicare
    return agree special (min share special) "DRG amount versus billed charges; withhold any amount above Medicare sharing until coordinated limitation is established"
  | .nd,.office =>
    let some sent := c.elapsedUntilSent | throw "Require original EOMB and provider submission dates."
    let some received := c.elapsedUntilReceived | throw "Require payer receipt date."
    if c.filing != "failed-auto-absent-from-RA-no-exception" || !(ndFilingDays sent received) then
      throw "Manual resubmission needs elapsed 60-day wait, absent paid/pended/denied RA, timely state receipt and no unresolved eligibility exception."
    let stateFee ← fee
    if c.medicare > stateFee then return done 0 "primary exceeds the Medicaid allowed amount"
    return agree (min share stateFee) (limit stateFee) "state TPL manual caps member responsibility; positive partial gap or exact equality requires a more specific adjudication instruction"
  | .wv,.office | .wv,.hospital => return done (limit (← fee)) "third-party allowance difference limited to the documented member responsibility"
  | _,_ => throw "Unreviewed payer or service class."

theorem later_rate_preserves_georgia_ceiling (serviceRate : Nat) (later : Option Nat) :
    georgiaNursingCap serviceRate later = serviceRate := rfl

theorem north_dakota_calendar_boundaries :
    ndFilingDays 59 180 = false ∧ ndFilingDays 60 180 = true ∧ ndFilingDays 60 181 = false := by decide

theorem georgia_base_and_outpatient_product :
    exactRatio 100000 856 1000 = some 85600 ∧ exactRatio 20000 4250 10000 = some 8500 := by decide

theorem maine_different_candidates_not_payable : (agree 2000 500 "").amount = none := by decide

end Rules.CrossoverLedgers
