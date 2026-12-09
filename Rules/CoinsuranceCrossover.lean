import Rules.SourceTime

namespace Rules.CoinsuranceCrossover

open Rules.SourceTime

inductive Method where
  | alaska | delaware | delawareUPL | idaho | nevada | nevadaPsych | sdOffice | sdSnf | sdInpatient
  deriving DecidableEq

inductive Service where
  | hospitalA | hospitalB | officeB | medicareOnlyB | noPublishedRateB
  | snfA | psychiatricA | drgA
  deriving DecidableEq

structure Claim where
  plus : Bool
  eligible : Bool
  coverageFrom : EventDay
  coverageThrough : EventDay
  membershipSeen : AccessDay
  eombSeen : AccessDay
  basisSeen : AccessDay
  verified : Bool
  service : Service
  approved : Nat
  medicare : Nat
  deductible : Nat
  coinsurance : Nat
  fee : Option Nat
  age : Option Nat
  benefitDay : Option Nat
  observed : Option Nat

structure Decision where
  medicaid : Option Nat
  planAmount : Option Nat := none
  stateRuleAmount : Option Nat := none
  outpatientUPLIncluded : Option Bool := none
  detail : String
  deriving Repr

def limited (sharing fee paid : Nat) := min sharing (fee - paid)

def idahoSnf (plus : Bool) (sharing fee medicare : Nat) :=
  if plus then fee - medicare else sharing

def sdDRG (sharing fee medicare : Nat) : Decision :=
  if fee == medicare then
    ⟨none, some sharing, none, none, "the DRG text specifies greater and less, leaving equality unstated"⟩
  else
    let rule := limited 173600 fee medicare
    ⟨if rule ≤ sharing then some rule else none, some sharing, some rule, none,
     if rule ≤ sharing then "chapter 26 sends inpatient claims to the DRG-specific instruction; result within the plan Medicare-rate ceiling"
     else "DRG instruction exceeds the Medicare-sharing benchmark; verify the applicable constraint"⟩

def noticeMatch (inpatientOrOutpatient : Bool) (fee sharing paid : Nat) :=
  inpatientOrOutpatient && fee > sharing && paid < sharing

private def done (amount : Nat) (basis : String) (upl : Option Bool := none) : Decision :=
  ⟨some amount, none, none, upl, basis⟩

def settle (method : Method) (day submission : EventDay) (cutoff : AccessDay) (c : Claim) : Except String Decision := do
  let historical := method == .idaho
  let lo := if historical then 20151202 else 20261201
  let hi := if historical then 20160101 else 20261210
  if day.value < lo || submission.value ≥ hi || submission.value < day.value || cutoff.value < submission.value then
    throw "Service, submission or cutoff outside the reviewed period."
  if !(c.eligible && c.verified && c.coverageFrom.value ≤ day.value && day.value ≤ c.coverageThrough.value) then
    throw "Verify QMB enrollment, assignment, payer, service class, remittance and exclusions."
  if [c.membershipSeen.value,c.eombSeen.value,c.basisSeen.value].any (· > cutoff.value) ||
      c.eombSeen.value < day.value then
    throw "Required case evidence unavailable by cutoff, or primary remittance predates service."
  let share := c.deductible + c.coinsurance
  if c.medicare + share != c.approved then throw "Primary remittance does not reconcile to deductible and coinsurance."
  if c.service != .psychiatricA && c.age.isSome then throw "Age supplied outside the psychiatric branch."
  if !(method == .sdSnf && c.service == .snfA) && c.benefitDay.isSome then throw "Benefit day outside the daily SNF branch."
  let amount : Except String Nat := c.fee.elim (.error "Missing established state payment allowance for the same unit.") .ok
  let full := done share "full Medicare deductible and coinsurance"
  match method, c.service with
  | .alaska, .hospitalA | .alaska, .hospitalB => return done (limited share (← amount) c.medicare) "hospital exception in TN 93-016"
  | .delaware, .officeB | .delaware, .hospitalA | .delawareUPL, .hospitalB =>
    if share == 0 then return done 0 "DMAP denies claims lacking positive patient responsibility" (if c.service == .hospitalB then some false else none)
    return done (limited share (← amount) c.medicare) "comparable Delaware rate" (if c.service == .hospitalB then some false else none)
  | .delaware, .medicareOnlyB | .nevada, .medicareOnlyB | .nevada, .noPublishedRateB =>
    if c.fee.isSome then throw "A confirmed Medicare-only or unpriced line cannot also carry a comparable rate here."
    if method == .delaware && share == 0 then return done 0 "DMAP denies claims lacking positive patient responsibility"
    return full
  | .idaho, .snfA =>
    if c.plus then return done (idahoSnf true share (← amount) c.medicare) "starred MR Part A SNF exception, without regard to Medicare sharing"
    return done share "QMB-only Part A SNF table cell has no asterisk"
  | .idaho, .hospitalA => return full
  | .idaho, .officeB =>
    if c.plus then return done (limited share (← amount) c.medicare) "QMB-plus noninstitutional Part B with Medicare as sole primary"
    return full
  | .nevada, .officeB => return done (limited share (← amount) c.medicare) "established state maximum, after Medicare"
  | .nevadaPsych, .psychiatricA =>
    if !c.age.any (fun a => 21 ≤ a && a ≤ 64) then throw "Reviewed freestanding psychiatric hospital class is age 21–64 with QMB."
    return done (limited c.deductible (← amount) c.medicare) "verified covered psychiatric stay, deductible versus prospective per-diem total less Medicare"
  | .sdInpatient, .drgA => return sdDRG share (← amount) c.medicare
  | .sdSnf, .snfA =>
    if c.deductible != 0 || c.coinsurance != 21700 || !c.benefitDay.any (fun d => 21 ≤ d && d ≤ 100) then
      throw "Requires one covered CY2026 SNF day 21–100 at the published Medicare coinsurance."
    return done c.coinsurance "Medicare SNF coinsurance, ARSD 67:16:04:60(5)"
  | .sdOffice, .officeB => return full
  | _, _ => throw "Unreviewed payer, facility or service class."

theorem idaho_starred_exception_can_exceed_sharing :
    idahoSnf true 2000 11500 8000 = 3500 ∧ idahoSnf false 2000 11500 8000 = 2000 := by decide

theorem limited_at_equality_and_high_fee :
    limited 2000 8000 8000 = 0 ∧ limited 2000 20000 8000 = 2000 := by decide

theorem sd_drg_deductible_caps_high_gap :
    (sdDRG 190000 500000 250000).medicaid = some 173600 ∧
    (sdDRG 190000 500000 250000).stateRuleAmount = some 173600 := by decide

theorem equal_sd_comparator_is_explicit :
    (sdDRG 10000 20000 20000).stateRuleAmount = none := by decide

theorem reported_nevada_cohort_excludes_equalities :
    noticeMatch true 2000 2000 0 = false ∧ noticeMatch true 5000 2000 2000 = false := by decide

end Rules.CoinsuranceCrossover
