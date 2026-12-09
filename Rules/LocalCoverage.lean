import Std

namespace Rules.LocalCoverage

/-- The national-coverage review is an input determination, made before resort to
local discretion. A controlling NCD requires its own dated implementation. -/
inductive NationalRoute where
  | localDiscretion | nationalControls | unresolved
  deriving Repr, DecidableEq

inductive Documentation where | confirmed | incomplete | unknown
  deriving Repr, DecidableEq, BEq

inductive Indication where
  | initialAtRiskCkd3a | repeatTesting | otherIndication | unknown
  deriving Repr, DecidableEq, BEq

inductive LabResult where
  | unresolved (reason : String)
  | applyNationalDetermination
  | incompleteClaim (reason : String)
  | allowedBeforeAdjustments (cents : Nat)
  deriving Repr, DecidableEq

/-- One assigned separately payable independent-lab line for assay 82306.
CMS 24CLABQ1, unmodified service, blank modifier, one unit. Amount in cents. -/
def clfs82306Q1 : Nat := 2960

/-- Palmetto L39391 version 6 and A59170 version 5, using the Alabama Part B
contract only. Clinical judgment is established by the treating professional.
The dependent source-date and knowledge-cutoff checks run in the review CLI.
`ready` confirms all remaining claim prerequisites in the model's declared scope. -/
def alabamaInitialAssay (contract : String) (national : NationalRoute)
    (indication : Indication) (diagnosis : String) (documented ready : Documentation)
    (charge : Nat) : LabResult := Id.run do
  match national with
  | .nationalControls => return .applyNationalDetermination
  | .unresolved => return .unresolved "national coverage route needed"
  | .localDiscretion => pure ()
  if contract != "10112" then return .unresolved "service outside the reviewed Alabama Part B contract or jurisdiction unknown"
  if diagnosis == "missing" then return .incompleteClaim "claim lacks a valid diagnosis code"
  if indication != .initialAtRiskCkd3a then return .unresolved "review clinical indication or repeat-test criteria"
  if diagnosis != "N18.31" then return .unresolved "evaluate diagnosis against the applicable article"
  if documented != .confirmed then return .unresolved "confirm order, clinical record and ordering practitioner identifiers"
  if ready != .confirmed then return .unresolved "verify benefit, laboratory, billing and line-level prerequisites"
  return .allowedBeforeAdjustments (min charge clfs82306Q1)

/-- An otherwise identical local indication yields to applicable national policy. -/
theorem national_precedes_local (contract diagnosis : String) (indication : Indication)
    (doc ready : Documentation) (charge : Nat) :
    alabamaInitialAssay contract .nationalControls indication diagnosis doc ready charge =
      .applyNationalDetermination := by rfl

theorem palmetto_lab_witness :
    alabamaInitialAssay "10112" .localDiscretion .initialAtRiskCkd3a "N18.31" .confirmed .confirmed 4500 =
      .allowedBeforeAdjustments 2960 ∧
    alabamaInitialAssay "10112" .localDiscretion .initialAtRiskCkd3a "N18.31" .confirmed .confirmed 2500 =
      .allowedBeforeAdjustments 2500 := by decide

example : alabamaInitialAssay "10212" .localDiscretion .initialAtRiskCkd3a "N18.31" .confirmed .confirmed 4500 =
      .unresolved "service outside the reviewed Alabama Part B contract or jurisdiction unknown" ∧
    alabamaInitialAssay "10112" .localDiscretion .initialAtRiskCkd3a "missing" .confirmed .confirmed 4500 =
      .incompleteClaim "claim lacks a valid diagnosis code" ∧
    alabamaInitialAssay "10112" .localDiscretion .repeatTesting "N18.31" .confirmed .confirmed 4500 =
      .unresolved "review clinical indication or repeat-test criteria" := by decide

end Rules.LocalCoverage
