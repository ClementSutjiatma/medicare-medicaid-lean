import Std

namespace Rules.ChildCoverage

inductive Outcome where
  | coverageProtected | reassess | outsideProvision | transitionToMedicaid
  deriving Repr, DecidableEq

/-- 435.926(b)–(d). The caller establishes initial eligible enrollment under
subpart B or C. Dates are measured in completed months from the actual
effective eligibility or most recent renewal/redetermination date. -/
structure FederalFacts where
  eligibleEnrolledAtStart : Bool
  under19AtStart : Bool
  monthsElapsed : Nat
  reached19 : Bool := false
  voluntaryTermination : Bool := false
  ceasedResidency : Bool := false
  erroneousGrantAsSpecified : Bool := false
  died : Bool := false
  deriving Repr

def federal (f : FederalFacts) : Outcome :=
  if !(f.eligibleEnrolledAtStart && f.under19AtStart) then .outsideProvision
  else if f.monthsElapsed ≥ 12 || f.reached19 || f.voluntaryTermination ||
      f.ceasedResidency || f.erroneousGrantAsSpecified || f.died then .reassess
  else .coverageProtected

/-- NY MRT, approved 2024-11-14, Attachment R, STCs 1.1–1.4. Snapshot of
the terms implemented in 2025. Date indices count calendar months from one
epoch, so all days in the sixth-birthday month receive the same treatment.
Evaluate only during this approval's applicability, independently of the
federal minimum. Exiting this provision calls for a separate determination. -/
structure NYFacts where
  birthMonth : Nat
  effectiveEnrollmentMonth : Nat
  evaluationMonth : Nat
  medicallyNeedyOnly : Bool := false
  presumptiveOnly : Bool := false
  transitionalOnlyAtRenewal : Bool := false
  otherGroupAgeLimitReached : Bool := false
  noLongerResident : Bool := false
  voluntaryTermination : Bool := false
  died : Bool := false
  erroneousGrantAsSpecified : Bool := false
  separateCHIPnowMedicaid : Bool := false
  deriving Repr

def newYork2025 (f : NYFacts) : Outcome :=
  if f.effectiveEnrollmentMonth < f.birthMonth ||
     f.effectiveEnrollmentMonth > f.birthMonth + 72 ||
     f.evaluationMonth < f.effectiveEnrollmentMonth ||
     f.medicallyNeedyOnly || f.presumptiveOnly || f.transitionalOnlyAtRenewal then .outsideProvision
  else if f.evaluationMonth > f.birthMonth + 72 || f.otherGroupAgeLimitReached ||
     f.noLongerResident || f.voluntaryTermination || f.died || f.erroneousGrantAsSpecified then .reassess
  else if f.separateCHIPnowMedicaid then .transitionToMedicaid else .coverageProtected

example : federal ⟨true,true,11,false,false,false,false,false⟩ = .coverageProtected := by decide
example : newYork2025 {birthMonth := 100, effectiveEnrollmentMonth := 148, evaluationMonth := 172} = .coverageProtected ∧
    newYork2025 {birthMonth := 100, effectiveEnrollmentMonth := 148, evaluationMonth := 173} = .reassess := by decide

end Rules.ChildCoverage
