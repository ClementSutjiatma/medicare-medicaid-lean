import Rules.Enrollment

namespace Rules.LabCollection

inductive Fact where | yes | no | unknown deriving Repr, DecidableEq
inductive Encounter where | first | duplicate | unknown deriving Repr, DecidableEq
inductive Setting where
  | homebound | homeboundHha | snfNoStaff | facilityNoStaff | facilityStaff | hospital | other | unknown
  deriving Repr, DecidableEq
inductive Specimen where
  | venousBlood | catheterSingle | catheterMultiple | pickup | other | unknown
  deriving Repr, DecidableEq

structure Rates where
  collectionCents : Nat
  mileCents : Nat
  deriving Repr, DecidableEq

def rates (y m d : Nat) : Option Rates :=
  if !Rules.Enrollment.validDate y m d then none
  else match y with
    | 2024 => some ⟨883, 113⟩
    | 2025 => some ⟨909, 120⟩
    | _ => none

inductive Outcome (α : Type) where
  | allowance (payment : α)
  | notPayable (reason : String)
  | review (reason : String)
  deriving Repr, DecidableEq

structure CollectionFee where
  hcpcs : String
  feeCents : Nat
  beneficiaryCents : Nat
  deriving Repr, DecidableEq

/-- One Medicare Part B specimen collection fee per patient encounter, including
    a series of draws for one test. The homebound and nonhospital inpatient
    classifications represent independently verified eligibility and setting. -/
def collection (y m d : Nat) (setting : Setting) (specimen : Specimen)
    (paidTest trainedPersonal necessary : Fact) (encounter : Encounter) : Outcome CollectionFee :=
  match rates y m d with
  | none => .review "Service date outside the reviewed 2024–2025 intervals."
  | some r =>
    if encounter == .duplicate then .notPayable "Only one collection fee is payable for this encounter."
    else if paidTest == .no then .notPayable "The collected specimen is outside the paid CLFS test rule."
    else if trainedPersonal == .no || necessary == .no then
      .notPayable "A medically necessary personal draw by the trained technician is required."
    else if specimen == .pickup || specimen == .other then
      .notPayable "A venipuncture or catheterized urine collection is required."
    else if setting == .facilityStaff || setting == .hospital || setting == .other then
      .notPayable "The beneficiary or facility does not qualify for this visiting laboratory fee."
    else if encounter == .unknown || paidTest == .unknown || trainedPersonal == .unknown ||
        necessary == .unknown || specimen == .unknown || setting == .unknown then
      .review "Missing collection eligibility, setting, specimen or encounter evidence."
    else if setting == .homeboundHha || setting == .snfNoStaff then
      .allowance ⟨"G0471", r.collectionCents + 200, 0⟩
    else match specimen with
      | .venousBlood => .allowance ⟨"36415", r.collectionCents, 0⟩
      | .catheterSingle => .allowance ⟨"P9612", r.collectionCents, 0⟩
      | .catheterMultiple => .allowance ⟨"P9615", r.collectionCents, 0⟩
      | _ => .review "Specimen classification must be verified."

inductive Trip where | first | duplicate | noTrip | unknown deriving Repr, DecidableEq

structure TravelFee where
  hcpcs : String
  /-- Exact per-beneficiary allowance in cents is tripCents / paidBeneficiaries. -/
  tripCents : Nat
  paidBeneficiaries : Nat
  beneficiaryCostSharingCents : Nat
  deriving Repr, DecidableEq

/-- Whole documented eligible round-trip miles for a common trip. Locations and
    beneficiaries count only Medicare collections with a paid fee. Results give
    one beneficiary's exact share before downstream remittance rounding. -/
def travel (y m d : Nat) (paid : Fact) (trip : Trip)
    (miles locations beneficiaries : Option Nat) : Outcome TravelFee :=
  match rates y m d with
  | none => .review "Service date outside the reviewed 2024–2025 intervals."
  | some r =>
    if paid == .no then .notPayable "No paid collection fee for this beneficiary on this trip."
    else if trip == .duplicate || trip == .noTrip then
      .notPayable "No additional travel allowance for this beneficiary."
    else if paid == .unknown || trip == .unknown then
      .review "Missing proof of a paid collection or of a separately payable trip."
    else match miles, locations, beneficiaries with
      | some distance, some stops, some count =>
        if distance == 0 || stops == 0 || count == 0 || stops > count then
          .review "Trip distance, eligible locations and paid Medicare beneficiaries must be consistent."
        else if stops == 1 && distance ≤ 20 then .allowance ⟨"P9604", r.mileCents * 10, count, 0⟩
        else .allowance ⟨"P9603", r.mileCents * distance, count, 0⟩
      | _, _, _ => .review "Missing eligible miles, locations or paid Medicare beneficiary count."

theorem collection_year_witness :
    collection 2024 12 31 .snfNoStaff .venousBlood .yes .yes .yes .first =
      .allowance ⟨"G0471", 1083, 0⟩ ∧
    collection 2025 1 1 .snfNoStaff .venousBlood .yes .yes .yes .first =
      .allowance ⟨"G0471", 1109, 0⟩ ∧
    collection 2025 1 1 .homebound .catheterSingle .yes .yes .yes .first =
      .allowance ⟨"P9612", 909, 0⟩ := by decide

theorem no_travel_without_paid_collection (y m d : Nat) (r : Rates) (valid : rates y m d = some r)
    (t : Trip) (miles locations beneficiaries : Option Nat) :
    travel y m d .no t miles locations beneficiaries =
      .notPayable "No paid collection fee for this beneficiary on this trip." := by
  simp [travel, valid]

theorem travel_threshold_witness :
    travel 2025 7 1 .yes .first (some 20) (some 1) (some 3) = .allowance ⟨"P9604", 1200, 3, 0⟩ ∧
    travel 2025 7 1 .yes .first (some 21) (some 1) (some 3) = .allowance ⟨"P9603", 2520, 3, 0⟩ ∧
    travel 2025 7 1 .yes .first (some 20) (some 2) (some 3) = .allowance ⟨"P9603", 2400, 3, 0⟩ ∧
    travel 2024 12 31 .yes .first (some 20) (some 1) (some 1) = .allowance ⟨"P9604", 1130, 1, 0⟩ := by decide

/-- This representation preserves the full trip amount in fractional cents even
    if the final share cannot be represented in whole cents. -/
theorem proration_conserves_trip_amount (f : TravelFee) (positive : 0 < f.paidBeneficiaries) :
    (f.tripCents * f.paidBeneficiaries) / f.paidBeneficiaries = f.tripCents :=
  Nat.mul_div_cancel _ positive

example : travel 2025 7 1 .yes .first (some 80) (some 2) (some 3) =
    .allowance ⟨"P9603", 9600, 3, 0⟩ := by decide
example : collection 2025 7 1 .facilityStaff .venousBlood .yes .yes .yes .first =
    .notPayable "The beneficiary or facility does not qualify for this visiting laboratory fee." := by decide
example : collection 2025 7 1 .homebound .venousBlood .yes .yes .yes .duplicate =
    .notPayable "Only one collection fee is payable for this encounter." := by decide
example : collection 2025 7 1 .unknown .venousBlood .yes .yes .yes .first =
    .review "Missing collection eligibility, setting, specimen or encounter evidence." := by decide

end Rules.LabCollection
