import Rules.HomeHealthTiming

namespace Rules.HomeOxygen

def stationary (code : String) := ["E0424","E0439","E1390","E1391"].contains code
def portable (code : String) := ["E0431","E0433","E0434","E1392","K0738"].contains code

def daysInMonth (y m : Nat) := if Rules.Enrollment.validDate y m 31 then 31 else
  if Rules.Enrollment.validDate y m 30 then 30 else if Rules.Enrollment.validDate y m 29 then 29 else 28

def monthIndex (d : Nat) := (d / 10000) * 12 + d / 100 % 100 - 1

def onAnniversary (a s : Nat) := s % 100 == min (a % 100) (daysInMonth (s/10000) (s/100%100))

/-- Test values are measured in tenths of mm Hg or percentage points. An ABG is
preferred when both studies were performed under the same conditions on the same day. -/
def oxygenRange (isAbg : Bool) (value : Nat) : Nat :=
  if (isAbg && value ≤ 550) || (!isAbg && value ≤ 880) then 1
  else if (isAbg && 560 ≤ value && value ≤ 590) || (!isAbg && value == 890) then 2 else 3

def preferredTest (abg oximetry : Option Nat) : Option (Bool × Nat) :=
  match abg with
  | some value => some (true,value)
  | none => oximetry.map (fun value => (false,value))

def restGroup (abg ox association : String) (hct : Option Nat) : String := Id.run do
  if abg != "absent" && abg.toNat?.isNone then return "unresolved"
  let some (isAbg,value) := preferredTest abg.toNat? ox.toNat? | return "unresolved"
  if value == 0 || (!isAbg && value > 1000) then return "unresolved"
  if oxygenRange isAbg value == 1 then return "I"
  if oxygenRange isAbg value == 2 then
    if ["edema-chf","pulmonary-hypertension","cor-pulmonale"].contains association ||
        ((hct.map (fun v => decide (560 < v ∧ v ≤ 1000))).getD false) then return "II"
    if association != "none" || hct.isNone then return "unresolved"
  return "other_indication_review"

structure Claim where
  service : Nat
  cutoff : Nat
  start : Nat
  initiation : Nat
  anchor : Nat
  known : Option Nat
  ledgerKnown : Option Nat
  ledger : String
  code : String
  modifiers : String
  context : String
  eligible : String
  outcome : String
  abg : String
  saturation : String
  association : String
  hematocrit : Option Nat
  testDay : Option Nat
  initialEvaluation : Option Nat
  testKnown : Option Nat
  location : String
  discharge : Option Nat
  continued : String
  repeatTest : Option Nat
  repeatEvaluation : Option Nat
  orderDay : Option Nat
  continuedKnown : Option Nat
  mobility : String
  dayFlow : Option Nat
  nightFlow : Option Nat
  fee : Option Nat
  rateKnown : Option Nat
  charge : Option Nat
  remainingDeductible : Option Nat
  deriving Repr

structure Result where
  status : String
  group : String := "unresolved"
  paidMonths : Option Nat := none
  allowed : Option Nat := none
  appliedDeductible : Option Nat := none
  coinsurance : Option Nat := none
  medicareBeforeSequestration : Option Nat := none
  deriving Repr

def seen (record : Option Nat) (event cutoff : Nat) :=
  (record.map (fun d => decide (event ≤ d ∧ d ≤ cutoff))).getD false

/-- P and S represent reconciled prior paid or suspended monthly anniversaries.
The count follows stationary or portable equipment across suppliers and code changes.
The caller independently verifies the complete ledger and absence of a qualifying restart. -/
def paidMonths (c : Claim) : Option Nat := do
  guard (c.start ≤ c.service && c.start ≤ c.anchor && c.anchor ≤ c.service &&
    onAnniversary c.anchor c.service && seen c.ledgerKnown c.service c.cutoff)
  -- A changed billing anniversary following an institutional stay requires its own history.
  guard (c.start == c.anchor && c.context == "one-uninterrupted-component")
  let elapsed := monthIndex c.service - monthIndex c.start
  let states := if c.ledger == "none" then [] else c.ledger.toList
  guard (elapsed < 60 && states.length == elapsed && states.all (fun s => s == 'P' || s == 'S'))
  return (states.filter (· == 'P')).length

def coverage (c : Claim) : String := Id.run do
  if c.eligible != "verified" then return "claim_evidence_unresolved"
  if c.outcome == "verified-prior-I" || c.outcome == "verified-prior-II" then
    if c.initiation ≥ 20230401 || c.start ≥ 20230401 || !seen c.testKnown c.initiation c.cutoff then
      return "historical_coverage_unresolved"
    return if c.outcome == "verified-prior-I" then "I" else "II"
  if c.outcome != "qualifying-awake-rest" || c.initiation < 20230401 then return "other_indication_review"
  let some t := c.testDay | return "qualifying_study_unresolved"
  let some evaluation := c.initialEvaluation | return "qualifying_study_unresolved"
  if !seen c.testKnown evaluation c.cutoff || t > evaluation || evaluation > c.initiation then return "qualifying_study_unresolved"
  if c.location == "inpatient" then
    let some dis := c.discharge | return "discharge_timing_unresolved"
    let some td := Rules.HomeHealthTiming.day t | return "qualifying_study_unresolved"
    let some dd := Rules.HomeHealthTiming.day dis | return "discharge_timing_unresolved"
    if dd < td || dd > td+2 || dis > c.initiation then return "discharge_timing_unresolved"
  else if c.location != "outpatient-time-of-need" then return "qualifying_study_unresolved"
  return restGroup c.abg c.saturation c.association c.hematocrit

def price (c : Claim) : Result := Id.run do
  if !seen c.known c.service c.cutoff || c.eligible != "verified" || c.initiation > c.start ||
      (Rules.HomeHealthTiming.day c.initiation).isNone || (Rules.HomeHealthTiming.day c.start).isNone ||
      c.service/10000 != 2025 ||
      (!stationary c.code && !portable c.code) then return { status := "claim_unresolved" }
  let some paid := paidMonths c | return { status := "rental_history_unresolved" }
  if !["RR+N1","RR+N2","RR+N3","RR+KX"].contains c.modifiers then
    return ⟨"billing_modifiers_unresolved","unresolved",paid,none,none,none,none⟩
  if paid > 36 then return ⟨"prior_payments_exceed_cap_review", "unresolved", paid,some 0,some 0,some 0,some 0⟩
  if paid == 36 then return ⟨"rental_cap_reached","unresolved",paid,some 0,some 0,some 0,some 0⟩
  let g := coverage c
  if g != "I" && g != "II" then return ⟨g,"unresolved",paid,none,none,none,none⟩
  let mods := c.modifiers.splitOn "+"
  let n := if g == "I" then "N1" else "N2"
  if !((mods == ["RR",n]) || (mods == ["RR","KX"] && c.start < 20230401 && c.outcome.startsWith "verified-prior")) then
    return ⟨"billing_modifiers_unresolved",g,paid,none,none,none,none⟩
  if portable c.code && c.mobility != "verified-home-benefit" then
    return ⟨"portable_eligibility_unresolved",g,paid,none,none,none,none⟩
  let some day := c.dayFlow | return ⟨"flow_unresolved",g,paid,none,none,none,none⟩
  let some night := c.nightFlow | return ⟨"flow_unresolved",g,paid,none,none,none,none⟩
  -- Standard no-flow-modifier rows only. Uniform day/night prescription at 1–4 L/min.
  if day != night || day < 10 || day > 40 then return ⟨"special_flow_review",g,paid,none,none,none,none⟩
  let some s := Rules.HomeHealthTiming.day c.service | return { status := "service_date_unresolved" }
  let some i := Rules.HomeHealthTiming.day c.initiation | return { status := "initiation_date_unresolved" }
  if g == "II" && s ≥ i+90 then
    let some t := c.repeatTest.bind Rules.HomeHealthTiming.day | return ⟨"continued_documentation_unresolved",g,paid,none,none,none,none⟩
    let some reviewed := c.repeatEvaluation | return ⟨"continued_documentation_unresolved",g,paid,none,none,none,none⟩
    let some o := c.orderDay | return ⟨"continued_documentation_unresolved",g,paid,none,none,none,none⟩
    let some evaluated := Rules.HomeHealthTiming.day reviewed | return ⟨"continued_documentation_unresolved",g,paid,none,none,none,none⟩
    let timely := c.continued == "repeat-II-and-new-order" && i+60 ≤ t && t ≤ i+89 && evaluated ≤ i+89
    let resumed := c.continued == "verified-late-resumption" && i+60 ≤ t && i+90 ≤ evaluated
    if !(timely || resumed) ||
      t > s || (c.repeatTest.getD 0) > reviewed || reviewed > o || o > c.service || !seen c.continuedKnown o c.cutoff then
      return ⟨"continued_documentation_unresolved",g,paid,none,none,none,none⟩
  let some f := c.fee | return ⟨"fee_unresolved",g,paid,none,none,none,none⟩
  if f == 0 || !(c.rateKnown.map (fun r => decide (r ≤ c.cutoff))).getD false then
    return ⟨"fee_unresolved",g,paid,none,none,none,none⟩
  let some charge := c.charge | return ⟨"submitted_charge_unresolved",g,paid,none,none,none,none⟩
  let a := min f charge
  let some d := c.remainingDeductible | return ⟨"deductible_unresolved",g,paid,a,none,none,none⟩
  let applied := min d a
  let coins := (a-applied+2)/5
  return ⟨"conditional_on_verified_coverage",g,paid,a,applied,coins,a-applied-coins⟩

theorem room_air_boundary : oxygenRange true 550 = 1 ∧ oxygenRange true 560 = 2 := by decide
theorem same_day_abg_controls (v : Nat) (sat : Option Nat) : preferredTest (some v) sat = some (true,v) := rfl
theorem ordinary_anniversary : onAnniversary 20240131 20250228 = true := by decide

end Rules.HomeOxygen
