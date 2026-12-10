import Rules.HomeHealthTiming

namespace Rules.HomeHealthEncounter

inductive Finding where
  | supported | unmet | unassessed
  deriving BEq, DecidableEq, Repr

def allOf (xs : List Finding) : Finding :=
  if xs.contains .unmet then .unmet
  else if xs.contains .unassessed then .unassessed else .supported

inductive Performer where
  | physician | np | cns | pa | midwife | other | unknown
  deriving BEq, DecidableEq

inductive Relationship where
  | certifier | privilegedDirect | differentOutpatient | unknown
  deriving BEq, DecidableEq

inductive Edition where
  | before2026 | from2026
  deriving BEq, DecidableEq

/-- The 2025 text in (A) and (C) can point in different directions for a noncertifying
outpatient NP, CNS or PA. CMS described those competing readings at 90 FR 55412. -/
def performerRule (edition : Edition) (p : Performer) (r : Relationship)
    (stateAuthority appropriatePractice : Finding) : Finding :=
  match p, edition with
  | .unknown, _ => .unassessed
  | .other, _ => .unmet
  | .midwife, .before2026 => allOf [stateAuthority, appropriatePractice]
  | .midwife, .from2026 => stateAuthority
  | _, .from2026 => .supported
  | .physician, .before2026 =>
    match r with
    | .certifier | .privilegedDirect => .supported
    | .differentOutpatient => .unmet
    | .unknown => .unassessed
  | _, .before2026 =>
    let practice := if p == .pa then appropriatePractice else allOf [stateAuthority, appropriatePractice]
    match r with
    | .certifier => .supported
    | .privilegedDirect => practice
    | .differentOutpatient => allOf [practice,.unassessed]
    | .unknown => .unassessed

def timing (start encounter : Nat) : Finding :=
  if encounter ≤ start+30 && start ≤ encounter+90 then .supported else .unmet

def editionAt (transition start encounter signedDay : Nat) : Option Edition :=
  if [start,encounter,signedDay].all (· < transition) then some .before2026
  else if [start,encounter,signedDay].all (transition ≤ ·) then some .from2026 else none

inductive DocumentedDate where
  | present (day : Nat) | missing | unknown
  deriving BEq, DecidableEq

def documentation (encounter : Option Nat) (documented : DocumentedDate) : Finding :=
  match encounter, documented with
  | _, .missing => .unmet
  | some e, .present d => if e == d then .supported else .unmet
  | _, _ => .unassessed

structure Facts where
  encounter : Option Nat
  signedDay : Option Nat
  documented : DocumentedDate
  performer : Performer
  relationship : Relationship
  stateAuthority : Finding
  practice : Finding
  primaryReason : Finding
  signedByPlanAuthor : Finding
  promptAtPlan : Finding

structure Result where
  window : Finding
  professional : Finding
  dateDocumentation : Finding
  related : Finding
  signature : Finding
  certificationTiming : Finding
  combined : Finding

/-- Examine one identified initial in-person encounter and certification packet. The dated
record and service start must both be visible, and inputs cannot postdate that record. -/
def evaluate (transition start made known cutoff : Nat) (f : Facts) : Option Result := do
  guard (start ≤ made && made ≤ known && known ≤ cutoff)
  guard ((f.encounter.toList ++ f.signedDay.toList).all (· ≤ made))
  let w := (f.encounter.map (timing start)).getD .unassessed
  let professional := (do
    let e ← f.encounter
    let s ← f.signedDay
    let edition ← editionAt transition start e s
    return performerRule edition f.performer f.relationship f.stateAuthority f.practice).getD .unassessed
  let dateDoc := documentation f.encounter f.documented
  let signature := allOf [f.signedByPlanAuthor, if f.signedDay.isSome then .supported else .unassessed]
  let signedAfterEncounter := match f.encounter,f.signedDay with
    | some e,some s => if e ≤ s then Finding.supported else Finding.unassessed
    | _,_ => Finding.unassessed
  let prompt := allOf [f.promptAtPlan,signedAfterEncounter]
  return ⟨w, professional, dateDoc, f.primaryReason, signature, prompt,
    allOf [w,professional,dateDoc,f.primaryReason,signature,prompt]⟩

theorem inclusive_encounter_window : timing 150 60 = .supported ∧ timing 150 59 = .unmet ∧
    timing 150 180 = .supported ∧ timing 150 181 = .unmet := by decide

theorem different_physician_changes : performerRule .before2026 .physician .differentOutpatient .supported .supported
    = .unmet ∧ performerRule .from2026 .physician .differentOutpatient .supported .supported = .supported := by decide

theorem competing_outpatient_readings : performerRule .before2026 .np .differentOutpatient .supported .supported
    = .unassessed ∧ performerRule .from2026 .np .differentOutpatient .supported .supported = .supported := by decide

theorem transition_needs_review : editionAt 100 100 99 102 = none ∧
    documentation (some 99) (.present 98) = .unmet := by decide

end Rules.HomeHealthEncounter
