import Std

namespace Rules.Medicaid

/-- 42 CFR 431.211, .213(a)–(h), .214. Facts requiring a human determination
or interpretation of a cross-reference enter as premises. beforeSunset is
evaluated for the 2034-10-01 sunset of 431.213(d) in this edition. -/
structure NoticeFacts where
  deathConfirmed : Bool := false
  signedWithdrawsServices : Bool := false
  signedProvidesTerminationFactsAndUnderstands : Bool := false
  admittedInstitutionAndIneligible : Bool := false
  whereaboutsUnknown : Bool := false
  mailReturnedNoForward : Bool := false
  beforeSunset : Bool := true
  acceptedByOtherJurisdiction : Bool := false
  levelChangePhysicianPrescribed : Bool := false
  adversePreadmissionScreen : Bool := false
  qualifyingShortTransferNotice : Bool := false
  probableFraudFacts : Bool := false
  secondaryVerificationPossible : Bool := false
  secondaryVerificationDone : Bool := false
  deriving Repr

def minimumNoticeDays (f : NoticeFacts) : Nat :=
  if f.deathConfirmed || f.signedWithdrawsServices ||
      f.signedProvidesTerminationFactsAndUnderstands || f.admittedInstitutionAndIneligible ||
      (f.whereaboutsUnknown && f.mailReturnedNoForward && f.beforeSunset) ||
      f.acceptedByOtherJurisdiction || f.levelChangePhysicianPrescribed ||
      f.adversePreadmissionScreen || f.qualifyingShortTransferNotice then 0
  else if f.probableFraudFacts && (!f.secondaryVerificationPossible || f.secondaryVerificationDone)
    then 5 else 10

/-- Date indices share an epoch. A same-day exception still requires notice by
the action date. Addition avoids unsigned subtraction losing late notices. -/
def noticeInTime (noticeDay actionDay : Nat) (facts : NoticeFacts) : Bool :=
  noticeDay + minimumNoticeDays facts ≤ actionDay

theorem late_notice_never_timely (n a : Nat) (f : NoticeFacts) (h : a < n) :
    noticeInTime n a f = false := by simp [noticeInTime]; omega

/-- 435.912(c)(3), (e), (f). Documenting extraordinary circumstances is a
separate requirement. The number is a maximum, not a waiting period. -/
def ordinaryEligibilityMaxDays (disabilityBasis : Bool) := if disabilityBasis then 90 else 45

inductive TimeCheck where | withinLimit | outsideLimit | assessException
  deriving Repr, DecidableEq

def applicationTimeCheck (disabilityBasis unusualCircumstances : Bool) (days : Nat) : TimeCheck :=
  if days ≤ ordinaryEligibilityMaxDays disabilityBasis then .withinLimit
  else if unusualCircumstances then .assessException else .outsideLimit

/-- 438.408(a)–(c). Each output is an outer time limit. Clinical urgency can
require an earlier response. Smaller state limits enter as same-unit inputs. -/
inductive Process where | grievance | ordinaryAppeal | expeditedAppeal
  deriving Repr, DecidableEq

inductive Limit where | calendarDays (n : Nat) | hours (n : Nat)
  deriving Repr, DecidableEq

def ordinaryAppealLimit (p : Process) (stateLimit : Nat) : Limit :=
  match p with
  | .grievance => .calendarDays (min stateLimit 90)
  | .ordinaryAppeal => .calendarDays (min stateLimit 30)
  | .expeditedAppeal => .hours (min stateLimit 72)

/-- Check only whether an extension has a permitted basis and duration. Notice,
best interest determination, and resolution duties remain separate. -/
def allowableExtension (days : Nat) (requestedByEnrollee demonstratedNeedAndInterest : Bool) : Bool :=
  days ≤ 14 && (requestedByEnrollee || demonstratedNeedAndInterest)

example : minimumNoticeDays {} = 10 ∧
    minimumNoticeDays { probableFraudFacts := true, secondaryVerificationPossible := true } = 10 ∧
    minimumNoticeDays { probableFraudFacts := true, secondaryVerificationDone := true } = 5 ∧
    minimumNoticeDays { deathConfirmed := true } = 0 := by decide
example : ordinaryAppealLimit .expeditedAppeal 48 = .hours 48 ∧
    ordinaryAppealLimit .ordinaryAppeal 45 = .calendarDays 30 := by decide
/-- 42 CFR 447.45(d)(2)-(3), for a mature cohort of in-scope clean
practitioner claims under the ordinary standards, with exceptions resolved.
The same cohort is the denominator for both windows; no percentage rounding. -/
inductive Timeliness where
  | passes | fails | emptyCohort | inconsistent
  deriving Repr, DecidableEq

def timely (total by30 by90 : Nat) : Timeliness :=
  if by30 > by90 ∨ by90 > total then .inconsistent
  else if total = 0 then .emptyCohort
  else if 90 * total ≤ 100 * by30 ∧ 99 * total ≤ 100 * by90 then .passes else .fails

theorem timely_iff (t a b : Nat) : timely t a b = .passes ↔
    a ≤ b ∧ b ≤ t ∧ 0 < t ∧ 90*t ≤ 100*a ∧ 99*t ≤ 100*b := by
  unfold timely
  by_cases counts : a > b ∨ b > t
  · simp [counts]; omega
  by_cases empty : t = 0
  · have ha : a = 0 := by omega
    have hb : b = 0 := by omega
    simp [empty, ha, hb]
  by_cases thresholds : 90*t ≤ 100*a ∧ 99*t ≤ 100*b
  · simp [counts, empty, thresholds] <;> omega
  · simp [counts, empty, thresholds] <;> omega

theorem rounded_percent_witness :
    timely 201 180 200 = .fails ∧ timely 201 181 199 = .passes := by decide
end Rules.Medicaid
