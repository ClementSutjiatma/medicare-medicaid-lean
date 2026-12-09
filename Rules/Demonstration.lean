import Std.Time

namespace Rules.Demonstration

open Std.Time

inductive Facility where
  | inyoAdultJail | notParticipating | other | unknown
  deriving Repr, DecidableEq

inductive Member where
  | enrolledPregnantAdultInmate | notMedicaidEnrolled | other | unknown
  deriving Repr, DecidableEq

inductive Service where
  | reentryCaseManagement | ordinaryCustody | other | unknown
  deriving Repr, DecidableEq

inductive Provider where
  | qualified | unqualified | unknown
  deriving Repr, DecidableEq

inductive Forecast where
  | documented (expected : PlainDate) | changed | unknown
  deriving Repr, DecidableEq

inductive Result where
  | withinExpenditureAuthorityWindow (daysBefore : Nat)
  | tooEarly (daysBefore : Nat)
  | outsideReviewedServiceDates | facilityNotParticipating | otherFacility | reviewFacility
  | outsideTitleXIXPopulation | otherMemberClass | reviewMember
  | outsideReentryService | otherService | reviewService | unqualifiedProvider | reviewProvider
  | releaseDayReview | afterExpectedRelease | reviewForecast
  deriving Repr, DecidableEq

/-- Calendar-day distance based on the forecast documented when the service was delivered.
Changed or missing release forecasts and services on release day need their own record review. -/
def checkWindow (distance : Int) : Result :=
  if distance < 0 then .afterExpectedRelease
  else if distance = 0 then .releaseDayReview
  else if distance ≤ 90 then .withinExpenditureAuthorityWindow distance.toNat
  else .tooEarly distance.toNat

/-- Title XIX expenditure authority 13, California CalAIM 11-W-00193/9.
Selected pregnant-adult, participating Inyo jail, case-management service from October 1–15, 2024.
The result checks the identified expenditure conditions; it does not price a claim. -/
def preRelease (delivered : PlainDate) (facility : Facility) (member : Member)
    (service : Service) (provider : Provider) (forecast : Forecast) : Result := Id.run do
  if delivered.year.toInt != 2024 || delivered.month.toInt != 10 || delivered.day.toInt > 15 then return .outsideReviewedServiceDates
  match facility with
  | .notParticipating => return .facilityNotParticipating
  | .other => return .otherFacility
  | .unknown => return .reviewFacility
  | .inyoAdultJail => pure ()
  match member with
  | .notMedicaidEnrolled => return .outsideTitleXIXPopulation
  | .other => return .otherMemberClass
  | .unknown => return .reviewMember
  | .enrolledPregnantAdultInmate => pure ()
  match service with
  | .ordinaryCustody => return .outsideReentryService
  | .other => return .otherService
  | .unknown => return .reviewService
  | .reentryCaseManagement => pure ()
  match provider with
  | .unqualified => return .unqualifiedProvider
  | .unknown => return .reviewProvider
  | .qualified => pure ()
  match forecast with
  | .documented expected =>
    return checkWindow (expected.toDaysSinceUNIXEpoch.toInt - delivered.toDaysSinceUNIXEpoch.toInt)
  | .changed | .unknown => return .reviewForecast

theorem past_ninety_is_too_early (n : Int) (h : 90 < n) : checkWindow n = .tooEarly n.toNat := by
  simp [checkWindow, show ¬ n < 0 by omega, show n ≠ 0 by omega, show ¬ n ≤ 90 by omega]

theorem positive_day_within_ninety (n : Int) (lo : 0 < n) (hi : n ≤ 90) :
    checkWindow n = .withinExpenditureAuthorityWindow n.toNat := by
  simp [checkWindow, show ¬ n < 0 by omega, show n ≠ 0 by omega, hi]

private def exampleClaim := preRelease date("2024-10-02") .inyoAdultJail
  .enrolledPregnantAdultInmate .reentryCaseManagement .qualified

example : exampleClaim (.documented date("2024-12-31")) = .withinExpenditureAuthorityWindow 90 := by decide
example : exampleClaim (.documented date("2025-01-01")) = .tooEarly 91 := by decide
example : exampleClaim .unknown = .reviewForecast := by decide
example : exampleClaim (.documented date("2024-10-02")) = .releaseDayReview := by decide
example : exampleClaim (.documented date("2024-10-01")) = .afterExpectedRelease := by decide
example : preRelease date("2024-10-02") .notParticipating .enrolledPregnantAdultInmate
    .reentryCaseManagement .qualified (.documented date("2024-12-31")) = .facilityNotParticipating := by decide

end Rules.Demonstration
