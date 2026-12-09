import Std.Time

namespace Rules.SkilledNursing
open Std.Time

inductive Timing where
  | ordinaryWindowMet (countedHospitalDays daysToTransfer : Nat)
  | insufficientInpatientDays (days : Nat)
  | outsideOrdinaryWindow (days : Nat)
  | inconsistentDates | reviewClaimFacts
  deriving Repr, DecidableEq

/-- Pub. 100-02 ch. 8 §§20.1 and 20.2.1. Single, medically necessary inpatient
stay followed by initiation of covered-type skilled care on admission to a
participating SNF. A separately evaluated waiver or exception can change routing. -/
def transfer (inpatientAdmission discharge snfAdmission : PlainDate) (ordinaryFacts : Option Bool) : Timing :=
  let days := discharge.toDaysSinceUNIXEpoch.toInt - inpatientAdmission.toDaysSinceUNIXEpoch.toInt
  let gap := snfAdmission.toDaysSinceUNIXEpoch.toInt - discharge.toDaysSinceUNIXEpoch.toInt
  if ordinaryFacts != some true then .reviewClaimFacts
  else if days < 0 || gap < 0 then .inconsistentDates
  else if days < 3 then .insufficientInpatientDays days.toNat
  else if gap > 30 then .outsideOrdinaryWindow gap.toNat
  else .ordinaryWindowMet days.toNat gap.toNat

theorem unknown_facts_require_review (a d s : PlainDate) : transfer a d s none = .reviewClaimFacts := by
  simp [transfer]

example : transfer date("2024-10-28") date("2024-10-31") date("2024-11-30") (some true)
    = .ordinaryWindowMet 3 30 := by decide
example : transfer date("2024-10-28") date("2024-10-31") date("2024-12-01") (some true)
    = .outsideOrdinaryWindow 31 := by decide
example : transfer date("2024-11-01") date("2024-11-03") date("2024-11-03") (some true)
    = .insufficientInpatientDays 2 := by decide

end Rules.SkilledNursing
