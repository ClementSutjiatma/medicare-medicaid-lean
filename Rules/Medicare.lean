import Std

namespace Rules.Medicare

/-- 42 CFR 409.60(b). Days must already have been classified under (b)–(c),
including the skilled-care classification for nursing facilities. -/
def periodEnded (consecutiveDaysOutsideQualifyingInpatientCare : Nat) : Bool :=
  consecutiveDaysOutsideQualifyingInpatientCare ≥ 60

/-- 42 CFR 409.61(a)–(c). Counts cover the same beneficiary. The caller supplies
eligible, countable service days after other coverage conditions are evaluated. -/
structure Benefits where
  regularUsed : Nat
  reserveUsed : Nat
  snfUsed : Nat
  deriving DecidableEq, Repr

def beginPeriod (b : Benefits) : Benefits := ⟨0, b.reserveUsed, 0⟩

inductive HospitalTier where
  | full | coinsurance | reserve | noDay
  deriving DecidableEq, Repr

/-- This classification is for the next otherwise covered general hospital day.
The reserve election input includes deemed elections under 409.83(c)(2). -/
def hospitalTier (b : Benefits) (electsAgainstReserve : Bool) : HospitalTier :=
  if b.regularUsed < 60 then .full
  else if b.regularUsed < 90 then .coinsurance
  else if b.reserveUsed < 60 && !electsAgainstReserve then .reserve else .noDay

def consumeHospital (b : Benefits) (electsAgainstReserve : Bool) : Benefits :=
  match hospitalTier b electsAgainstReserve with
  | .full | .coinsurance => { b with regularUsed := b.regularUsed + 1 }
  | .reserve => { b with reserveUsed := b.reserveUsed + 1 }
  | .noDay => b

theorem reserve_use_bounded (b : Benefits) (e : Bool) (h : b.reserveUsed ≤ 60) :
    (consumeHospital b e).reserveUsed ≤ 60 := by
  by_cases h1 : b.regularUsed < 60 <;> by_cases h2 : b.regularUsed < 90 <;>
    by_cases h3 : b.reserveUsed < 60 <;> cases e <;>
    simp [consumeHospital, hospitalTier, h1, h2, h3, h] <;> omega

theorem new_period_preserves_lifetime_count (b : Benefits) :
    (beginPeriod b).reserveUsed = b.reserveUsed := rfl

/-- 42 CFR 409.62. Applies specifically to countable inpatient psychiatric
hospital days. The general-hospital psychiatric setting is a different case. -/
def psychDaysAvailable (alreadyUsed : Nat) : Nat := 190 - alreadyUsed

/-- 42 CFR 409.61(b). Parameter is days previously used in the same period. -/
inductive SnfTier where
  | full | coinsurance | exhausted
  deriving DecidableEq, Repr

def snfTier (used : Nat) : SnfTier :=
  if used < 20 then .full else if used < 100 then .coinsurance else .exhausted

/-- 409.83(a),(c), 409.85(a),(c). Dollar amounts expressed in cents.
The deductible is supplied in eighths (e.g. d8=20000 represents $1,600).
This avoids rounding; a nondivisible deductible is outside this representation. -/
def hospitalOrdinaryCoinsurance (d8 actualCharge : Nat) := min (2*d8) actualCharge
def chargeBelowReserveCoinsurance (d8 actualCharge : Nat) : Bool := actualCharge < 4*d8
def snfCoinsurance (d8 actualCharge : Nat) := min d8 actualCharge

/-- 409.83(a)(4)–(5), 409.85(a)(3)–(4). -/
def deductibleYear (benefitStartYear serviceYear : Nat) :=
  if serviceYear < 1982 then benefitStartYear else serviceYear

/-- 409.66(a)–(c). none denotes the current hospitalization. some n is
elapsed days since discharge. authorizedSigner includes the beneficiary or
the authorized representative of an incapacitated beneficiary. -/
structure Revocation where
  postDischargeDays : Option Nat
  authorizedSigner : Bool
  submittedInWritingToHospital : Bool
  identifiesStays : Bool
  beneficiaryAlive : Bool
  partBClaimForThoseDaysFiled : Bool
  deriving Repr

def mayRevoke (r : Revocation) : Bool :=
  (r.postDischargeDays.all (· ≤ 90)) && r.authorizedSigner &&
  r.submittedInWritingToHospital && r.identifiesStays && r.beneficiaryAlive &&
  !r.partBClaimForThoseDaysFiled

theorem partB_claim_precludes_revocation (r : Revocation)
    (h : r.partBClaimForThoseDaysFiled = true) : mayRevoke r = false := by
  simp [mayRevoke, h]

example : hospitalTier ⟨59,0,0⟩ false = .full ∧
    hospitalTier ⟨60,0,0⟩ false = .coinsurance ∧
    hospitalTier ⟨90,59,0⟩ false = .reserve ∧
    hospitalTier ⟨90,60,0⟩ false = .noDay := by decide
/-- 409.65(b) adds an inclusive test on the average daily charge.
Exact cross multiplication avoids rounding, with an explicit empty case. -/
def averageDeemedOptOut (d8 totalCharge days : Nat) : Option Bool :=
  if days = 0 then none else some (decide (totalCharge ≤ days * (4*d8)))

theorem reserve_equality_boundary (d8 : Nat) :
    chargeBelowReserveCoinsurance d8 (4*d8) = false ∧
    averageDeemedOptOut d8 (4*d8) 1 = some true := by
  simp [chargeBelowReserveCoinsurance, averageDeemedOptOut]

example : chargeBelowReserveCoinsurance 20000 79999 = true := by decide
example : snfTier 19 = .full ∧ snfTier 20 = .coinsurance ∧ snfTier 100 = .exhausted := by decide
/-- Apply the period-end check at the next otherwise qualifying inpatient admission.
The prior count is accumulated for the beneficiary, through the last stay. -/
def atReadmission (prior : Benefits) (qualifyingGap : Nat) : Benefits :=
  if periodEnded qualifyingGap then beginPeriod prior else prior

/-- Illustrative literal interpretation of the calendar-year parenthetical
in the CMS Blue Button BENE_TOT_COINSRNC_DAYS_CNT description. -/
def atReadmissionByCalendar (prior : Benefits) (lastYear thisYear : Nat) : Benefits :=
  if lastYear < thisYear then beginPeriod prior else prior

/-- December 30 discharge, January 2 readmission. December 31 and January 1
are the only full intervening days. The next covered day is day 61. -/
theorem january_readmission_disagrees :
    hospitalTier (atReadmission ⟨60,0,0⟩ 2) false = .coinsurance ∧
    hospitalTier (atReadmissionByCalendar ⟨60,0,0⟩ 2025 2026) false = .full := by decide

/-- A long enough break can also start a new period within one year. -/
theorem same_year_readmission_disagrees :
    hospitalTier (atReadmission ⟨60,0,0⟩ 60) false = .full ∧
    hospitalTier (atReadmissionByCalendar ⟨60,0,0⟩ 2026 2026) false = .coinsurance := by decide

end Rules.Medicare
