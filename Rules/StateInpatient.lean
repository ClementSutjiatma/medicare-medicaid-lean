import Std.Time.Date.PlainDate

namespace Rules.StateInpatient

open Std.Time

/-- Nonemergency acute psychiatric admission of a child, South Carolina FFS. -/
inductive Coverage where
  | childFfs435118 | managed | other | unknown
  deriving DecidableEq, Repr

inductive Hospital where
  | contractedShortTerm | generalHospitalUnit | residential | other | unknown
  deriving DecidableEq, Repr

structure Stay where
  admission : Nat
  discharge : Nat
  coverage : Coverage
  ageYears : Option Nat
  hospital : Hospital
  certifiedNeed : Option Bool
  authorizedFrom : Option Nat
  authorizedThrough : Option Nat
  billedDays : Option Nat
  ordinaryClaim : Option Bool
  deriving DecidableEq, Repr

structure Ledger where
  coveredDays : Nat
  perDiemCents : Nat
  medicaidOwesCents : Nat
  beneficiaryOwesCents : Nat
  providerEntitlementCents : Nat
  deriving DecidableEq, Repr

inductive Issue where
  | invalidStayDates | outsideReviewedStay | inpatientIntervalRequired
  | checkCoverage (reported : Coverage) | checkChildExemption
  | checkHospital (reported : Hospital) | checkCertification (reported : Option Bool)
  | needAuthorizationDates | invalidAuthorizationDates | incompleteAuthorization
  | needBilledDays | reconcileBilledDays (calculated billed : Nat)
  | checkClaimAdjustments (reported : Option Bool)
  deriving DecidableEq, Repr

/-- Converts a civil date into a signed day index. Reject invalid dates without
rounding invalid dates to a valid day in the same month. -/
private def dayIndex (ymd : Nat) : Option Int := do
  let year := ymd / 10000
  let month := ymd / 100 % 100
  let day := ymd % 100
  if year == 0 then none else
    if hm : month ≥ 1 ∧ month ≤ 12 then
      if hd : day ≥ 1 ∧ day ≤ 31 then
        let date ← PlainDate.ofYearMonthDay? (.ofNat year) (.ofNat month hm) (.ofNat day hd)
        return date.toDaysSinceUNIXEpoch.toInt
    none

def perDiemCents : Nat := 80000

def shortTermPsychiatric (stay : Stay) : Except Issue Ledger := do
  let some first := dayIndex stay.admission | throw .invalidStayDates
  let some last := dayIndex stay.discharge | throw .invalidStayDates
  if stay.admission < 20241001 || stay.admission >= 20250101 ||
      stay.discharge < 20241001 || stay.discharge >= 20250101 then throw .outsideReviewedStay
  if first ≥ last then throw .inpatientIntervalRequired
  if stay.coverage != .childFfs435118 then throw (.checkCoverage stay.coverage)
  let some age := stay.ageYears | throw .checkChildExemption
  if age < 1 || age ≥ 18 then throw .checkChildExemption
  if stay.hospital != .contractedShortTerm then throw (.checkHospital stay.hospital)
  if stay.certifiedNeed != some true then throw (.checkCertification stay.certifiedNeed)
  let some startYmd := stay.authorizedFrom | throw .needAuthorizationDates
  let some endYmd := stay.authorizedThrough | throw .needAuthorizationDates
  let some startAuth := dayIndex startYmd | throw .invalidAuthorizationDates
  let some endAuth := dayIndex endYmd | throw .invalidAuthorizationDates
  if startAuth > endAuth then throw .invalidAuthorizationDates
  /- Covered days include admission and end the day before discharge.
  The QIO authorization end date is the last approved day, inclusive. -/
  if startAuth > first || endAuth < last - 1 then throw .incompleteAuthorization
  let days := (last - first).toNat
  let some billedDays := stay.billedDays | throw .needBilledDays
  if billedDays != days then throw (.reconcileBilledDays days billedDays)
  if stay.ordinaryClaim != some true then throw (.checkClaimAdjustments stay.ordinaryClaim)
  let payment := days * perDiemCents
  return ⟨days, perDiemCents, payment, 0, payment⟩

private def sample : Stay :=
  ⟨20241021, 20241024, .childFfs435118, some 15, .contractedShortTerm, some true,
    some 20241021, some 20241023, some 3, some true⟩

example : shortTermPsychiatric sample = .ok ⟨3, 80000, 240000, 0, 240000⟩ := by rfl
example : shortTermPsychiatric { sample with authorizedThrough := some 20241022 } =
    .error .incompleteAuthorization := by rfl
example : shortTermPsychiatric { sample with billedDays := some 4 } =
    .error (.reconcileBilledDays 3 4) := by rfl
private def monthEnd : Stay := { sample with
  admission := 20241031
  discharge := 20241103
  authorizedFrom := some 20241031
  authorizedThrough := some 20241102 }

example : shortTermPsychiatric monthEnd =
    .ok ⟨3, 80000, 240000, 0, 240000⟩ := by rfl
example : shortTermPsychiatric { sample with admission := 20241021, discharge := 20241021 } =
    .error .inpatientIntervalRequired := by rfl
example : shortTermPsychiatric { sample with admission := 20241131 } = .error .invalidStayDates := by rfl
example : shortTermPsychiatric { sample with discharge := 20250101 } = .error .outsideReviewedStay := by rfl
example : shortTermPsychiatric { sample with coverage := .managed } =
    .error (.checkCoverage .managed) := by rfl
example : shortTermPsychiatric { sample with hospital := .generalHospitalUnit } =
    .error (.checkHospital .generalHospitalUnit) := by rfl
example : shortTermPsychiatric { sample with ordinaryClaim := none } =
    .error (.checkClaimAdjustments none) := by rfl

end Rules.StateInpatient
