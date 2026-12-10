import Std

namespace Rules.IrfAssessment

inductive Regime where
  | beforeRepeal | afterRepeal
  deriving DecidableEq, Repr

inductive Waiver where
  | none | granted | unresolved
  deriving DecidableEq, Repr

structure Components where
  federal : Nat
  lowIncome : Nat
  teaching : Nat
  outlier : Nat
  deriving DecidableEq, Repr

def Components.total (c : Components) : Nat := c.federal + c.lowIncome + c.teaching + c.outlier

/-- Historical CMS Pricer rounds independently for the four payment components. -/
def historicalReduction (c : Components) : Nat :=
  (c.federal + 2) / 4 + (c.lowIncome + 2) / 4 + (c.teaching + 2) / 4 + (c.outlier + 2) / 4

def reduction (era : Regime) (elapsedDays : Nat) (waiver : Waiver) (c : Components) : Option Nat :=
  if era == .afterRepeal || elapsedDays < 28 then some 0
  else match waiver with
    | .granted => some 0
    | .none => some (historicalReduction c)
    | .unresolved => none

/-- CR 7760.8.2–.4: the very-short-stay claim and repository sentinel retain the submitted code. -/
def selectedHipps (submitted repository : String) : String :=
  if submitted == "A5001" || repository == "ZZZZZ" then submitted else repository

inductive Response where
  | absent | accepted (elapsedDays : Nat) (repositoryHipps : String)
  deriving DecidableEq, Repr

inductive Result where
  | assessmentMissing
  | reprice (hipps : String)
  | waiverUnresolved
  | calculated (hipps : String) (reductionCents afterCents : Nat)
  deriving DecidableEq, Repr

def decide (era : Regime) (submitted priced : String) (response : Response)
    (waiver : Waiver) (c : Components) : Result :=
  match response with
  | .absent => .assessmentMissing
  | .accepted days repository =>
    let code := selectedHipps submitted repository
    if code != priced then .reprice code
    else match reduction era days waiver c with
      | none => .waiverUnresolved
      | some penalty => .calculated code penalty (c.total - penalty)

theorem repeal_removes_reduction (days : Nat) (w : Waiver) (c : Components) :
    reduction .afterRepeal days w c = some 0 := by simp [reduction]

theorem missing_assessment_holds (era : Regime) (s p : String) (w : Waiver) (c : Components) :
    decide era s p .absent w c = .assessmentMissing := rfl

theorem historical_day_28 (c : Components) :
    reduction .beforeRepeal 27 .none c = some 0 ∧
    reduction .beforeRepeal 28 .none c = some (historicalReduction c) := by simp [reduction]

theorem case_mix_mismatch_reprices (era : Regime) (s p r : String) (n : Nat)
    (w : Waiver) (c : Components) (h : selectedHipps s r ≠ p) :
    decide era s p (.accepted n r) w c = .reprice (selectedHipps s r) := by simp [decide, h]

end Rules.IrfAssessment
