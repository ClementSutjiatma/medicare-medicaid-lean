import Rules.Enrollment

namespace Rules.Crossover

/-- One adjudicated Original Medicare Part B professional line. The eligibility,
coverage and other-payer facts are inputs. Dollar amounts are integer cents.
The approved amount is entirely accounted for by Medicare and its cost sharing. -/
structure Line where
  qmbOnServiceDate : Bool
  originalPartBProfessional : Bool
  iowaPlanCovered : Bool
  otherPayerInvolved : Bool
  nominalMedicaidCopayApplies : Bool
  approved : Nat
  medicarePaid : Nat
  sharing : Nat
  medicaidFee : Option Nat
  deriving Repr, DecidableEq

inductive Clause where
  | baseline | collectResidual | protectedRevision
  deriving Repr, DecidableEq

structure Ledger where
  medicarePaid : Nat
  medicaidOwesProvider : Nat
  remainingMedicareSharing : Nat
  instructedPatientCollection : Nat
  legalPatientMedicareSharing : Nat
  deriving Repr, DecidableEq

inductive Decision where
  | paid (ledger : Ledger)
  | outsideReviewedDates | outsideScope | inconsistentAmounts
  | needsMedicaidFee (legalPatientMedicareSharing : Nat)
  deriving Repr, DecidableEq

/-- IA-17-004, Supplement 1 to Attachment 4.19-B, pp. 3–4. Natural
subtraction floors the difference at zero when Medicare already exceeds the fee. -/
def statePayment (sharing fee medicarePaid : Nat) : Nat :=
  min sharing (fee - medicarePaid)

/-- SSA 1902(n)(2)–(3) governs the unpaid Medicare cost-sharing amount for
this QMB line. The draft clause changes what the state text instructs the
provider to collect. Its instruction cannot change federal legal liability. -/
def settle (medicarePaid sharing fee : Nat) (clause : Clause) : Ledger :=
  let stateOwes := statePayment sharing fee medicarePaid
  let residual := sharing - stateOwes
  let instructed := match clause with
    | .collectResidual => residual
    | .baseline | .protectedRevision => 0
  ⟨medicarePaid, stateOwes, residual, instructed, 0⟩

/-- Reconstruct the historical Iowa approval, from the effective day through
its approval day. The upper bound limits this review. The source registry
independently establishes the editions available at the review cutoff. -/
def iowaClaim (year month day : Nat) (line : Line) (revision : Clause) : Decision :=
  let date := year * 10000 + month * 100 + day
  if !Rules.Enrollment.validDate year month day || date < 20170701 || date >= 20171014 then
    .outsideReviewedDates
  else if !(line.qmbOnServiceDate && line.originalPartBProfessional && line.iowaPlanCovered) ||
      line.otherPayerInvolved || line.nominalMedicaidCopayApplies then
    .outsideScope
  else if line.approved != line.medicarePaid + line.sharing then .inconsistentAmounts
  else match line.medicaidFee with
    | none => .needsMedicaidFee 0
    | some fee => .paid (settle line.medicarePaid line.sharing fee revision)

/-- Illustrative rates and eligibility facts for a covered professional line. -/
def sample : Line := ⟨true, true, true, false, false, 12000, 9600, 2400, some 10500⟩

def witness (revision : Clause) : Decision := iowaClaim 2017 7 1 sample revision

theorem crossover_witness :
    witness .baseline = .paid ⟨9600, 900, 1500, 0, 0⟩ ∧
    witness .collectResidual = .paid ⟨9600, 900, 1500, 1500, 0⟩ ∧
    witness .protectedRevision = .paid ⟨9600, 900, 1500, 0, 0⟩ := by decide

theorem payment_within_limits (sharing fee medicarePaid : Nat) :
    statePayment sharing fee medicarePaid ≤ sharing ∧
    statePayment sharing fee medicarePaid ≤ fee - medicarePaid := by
  exact ⟨Nat.min_le_left _ _, Nat.min_le_right _ _⟩

/-- Characterizes every positive conflict for an admitted line and any
admissible Medicaid fee. Both instructions use the same state liability. -/
theorem draft_conflict_iff (medicarePaid sharing fee : Nat) :
    (settle medicarePaid sharing fee .collectResidual).instructedPatientCollection >
      (settle medicarePaid sharing fee .collectResidual).legalPatientMedicareSharing ↔
    fee - medicarePaid < sharing := by
  simp only [settle, statePayment]
  omega

theorem revision_preserves_baseline (y m d : Nat) (line : Line) :
    iowaClaim y m d line .protectedRevision = iowaClaim y m d line .baseline := by
  rfl

example : statePayment 2400 9599 9600 = 0 ∧ statePayment 2400 9600 9600 = 0 ∧
    statePayment 2400 9601 9600 = 1 ∧ statePayment 2400 11999 9600 = 2399 ∧
    statePayment 2400 12000 9600 = 2400 ∧ statePayment 2400 12001 9600 = 2400 := by decide
example : iowaClaim 2017 10 13 sample .baseline = witness .baseline ∧
    iowaClaim 2017 6 30 sample .baseline = .outsideReviewedDates ∧
    iowaClaim 2017 10 14 sample .baseline = .outsideReviewedDates := by decide
example : iowaClaim 2017 7 1 {sample with qmbOnServiceDate := false} .baseline = .outsideScope ∧
    iowaClaim 2017 7 1 {sample with iowaPlanCovered := false} .baseline = .outsideScope ∧
    iowaClaim 2017 7 1 {sample with approved := 11999} .baseline = .inconsistentAmounts ∧
    iowaClaim 2017 7 1 {sample with medicaidFee := none} .baseline = .needsMedicaidFee 0 := by decide

end Rules.Crossover
