import Rules.HomeHealthValue
import Rules.HomeHealthTiming

namespace Rules.HomeHealthNotice

open Rules.HomeHealth Rules.HomeHealthValue

structure Notice where
  kind : String
  days : Nat
  conflictsWithPricer : Bool
  shortSpan : Bool := false
  deriving Repr, DecidableEq

/-- Paid 0329 claims can use the official purged-file substitute after the age test.
The new Through-date test in CR13684 is strictly greater than the anniversary. -/
def purgedMatch (admission start finish : Nat) : Bool :=
  let anniversary := admission + 20000
  anniversary ≤ start || (start < anniversary && anniversary < finish)

/-- Inputs describe one verified continuous admission, orders, first visit, and matching CCN. -/
def notice (admission start finish filed cutoff : Nat) (billType mode : String)
    (receipt evidence : Option Nat) (decision : String) (decisionKnown : Option Nat) : Option Notice := do
  let a ← Rules.HomeHealthTiming.day admission
  let s ← Rules.HomeHealthTiming.day start
  let e ← Rules.HomeHealthTiming.day finish
  guard (admission ≤ start && start ≤ finish && finish ≤ filed && filed ≤ cutoff &&
    (billType == "0329" || billType == "0327"))
  let observed ← evidence
  guard (observed ≤ cutoff)
  if mode == "verified-purged" then
    guard (billType == "0329" && receipt.isNone && filed ≤ observed && purgedMatch admission start finish)
    return ⟨"purged_file_substitution",0,false,false⟩
  guard (mode == "accepted")
  let r ← receipt
  let day ← Rules.HomeHealthTiming.day r
  guard (admission ≤ r && r ≤ observed && r ≤ filed)
  if day ≤ a+5 then return ⟨"timely",0,false,false⟩
  if day ≤ s then return ⟨"late_before_this_period",0,false,false⟩
  let known ← decisionKnown
  guard (filed ≤ known && known ≤ cutoff)
  if decision == "approved" then return ⟨"waived",0,false,false⟩
  guard (decision == "not-requested" || decision == "denied")
  let elapsed := day - s
  -- The regulation measures the five-day deadline from admission. The stand-alone
  -- Pricer checks From for each period; retain the difference for dates 1–5 of a continuation.
  return ⟨"late", min elapsed (e-s+1), 0 < elapsed && elapsed ≤ 5, elapsed > e-s+1 && e-s+1 < 30⟩

structure Visit where
  day : Nat
  discipline : String
  amount : Option Nat
  deriving DecidableEq, Repr

def prorata (cents days : Nat) := (cents*(min days 30)+15)/30

/-- When a discipline straddles receipt, require actual per-line amounts reconciling to
the already-rounded Pricer discipline total, including the initial-visit supplement. -/
private def excludedDiscipline (amount receipt : Nat) (visits : List Visit) : Option Nat := do
  if visits.isEmpty then
    guard (amount == 0)
    return 0
  if visits.all (·.day < receipt) then return amount
  if visits.all (·.day ≥ receipt) then return 0
  let amounts ← visits.mapM Visit.amount
  guard (amounts.sum == amount)
  return ((visits.filter (·.day < receipt)).filterMap Visit.amount).sum

def excludedLupa (r : OutlierPayment) (f receipt : Nat) (first : String) (visits : List Visit) : Option Nat := do
  let names := ["aide","mss","ot","pt","sn","slp"]
  guard (r.regularLupaLines.length == names.length && visits.all (fun v => names.contains v.discipline))
  let reductions ← (names.zip r.regularLupaLines).mapM fun (name,base) => do
    let addon := if first == "initial-" ++ name then adjust r.base.firstVisitPremiumCents f else 0
    excludedDiscipline (adjust base f + addon) receipt (visits.filter (·.discipline == name))
  return reductions.sum

structure Result where
  status : String
  qf : Option Nat := none
  gross : Option Nat := none
  pricerQV : Option Int := none
  sourceAmount : Option Nat := none
  softwareAmount : Option Nat := none
  deriving Repr

def price (r : OutlierPayment) (f : Nat) (n : Notice) (first : String) (visits : List Visit)
    (receipt : Nat) : Result := Id.run do
  let some outlier := r.payableOutlier | return ⟨"agency_cap_unresolved",none,none,none,none,none⟩
  if r.base.branch == .lupa then
    let ordinary := (r.regularLupaLines.map (adjust · f)).sum + adjust r.base.firstVisitPremiumCents f
    let penalty := if n.days == 0 then some 0 else excludedLupa r f receipt first visits
    let some qf := penalty | return ⟨"lupa_line_allocation_unresolved",none,none,none,none,none⟩
    if n.conflictsWithPricer && qf > 0 then
      return ⟨"continuing_lupa_fiss_treatment_unresolved",none,none,none,ordinary-qf,none⟩
    return ⟨"conditional_on_verified_claim",qf,ordinary-qf,(ordinary : Int) - (r.base.grossCents : Int),none,none⟩
  let base := r.base.grossCents
  let reducedBase := base - prorata base n.days
  let reducedOutlier := outlier - prorata outlier n.days
  let gross := adjust reducedBase f + adjust reducedOutlier f
  if (r.base.branch == .shortened || n.shortSpan) && n.days > 0 then
    return ⟨"late_partial_period_unresolved",none,none,none,none,none⟩
  if n.conflictsWithPricer then
    return ⟨"admission_and_period_deadlines_disagree",none,none,none,gross,adjust base f + adjust outlier f⟩
  return ⟨"conditional_on_verified_claim",base+outlier-reducedBase-reducedOutlier,gross,
    (gross : Int) - ((reducedBase + reducedOutlier : Nat) : Int),none,none⟩

theorem maximum_penalty (amount : Nat) : prorata amount 30 = amount := by
  change (amount*30+15)/30 = amount
  omega

theorem purged_anniversary_boundary :
    purgedMatch 20230112 20250101 20250112 = false ∧
    purgedMatch 20230112 20250101 20250113 = true := by decide

theorem line_on_receipt_is_payable :
    excludedDiscipline 100 20 [⟨20,"sn",none⟩] = some 0 := by decide

end Rules.HomeHealthNotice
