import Rules.Enrollment

namespace Rules.FederalMatch

/-- Federal Register Table 1, FY 2025, regular Title XIX FMAP in basis points.
Each abbreviation is paired with its jurisdiction for auditing the source table.
Disaster and expansion-incentive adjustments are applied separately. -/
def publishedRates : List (String × String × Nat) := [
  ("AL", "Alabama", 7284),
  ("AK", "Alaska", 5154),
  ("AS", "American Samoa", 8300),
  ("AZ", "Arizona", 6489),
  ("AR", "Arkansas", 7114),
  ("CA", "California", 5000),
  ("CO", "Colorado", 5000),
  ("CT", "Connecticut", 5000),
  ("DE", "Delaware", 6015),
  ("DC", "District of Columbia", 7000),
  ("FL", "Florida", 5717),
  ("GA", "Georgia", 6604),
  ("GU", "Guam", 8300),
  ("HI", "Hawaii", 5908),
  ("ID", "Idaho", 6759),
  ("IL", "Illinois", 5138),
  ("IN", "Indiana", 6490),
  ("IA", "Iowa", 6325),
  ("KS", "Kansas", 6187),
  ("KY", "Kentucky", 7148),
  ("LA", "Louisiana", 6806),
  ("ME", "Maine", 6206),
  ("MD", "Maryland", 5000),
  ("MA", "Massachusetts", 5000),
  ("MI", "Michigan", 6513),
  ("MN", "Minnesota", 5116),
  ("MS", "Mississippi", 7690),
  ("MO", "Missouri", 6531),
  ("MT", "Montana", 6237),
  ("NE", "Nebraska", 5752),
  ("NV", "Nevada", 6022),
  ("NH", "New Hampshire", 5000),
  ("NJ", "New Jersey", 5000),
  ("NM", "New Mexico", 7168),
  ("NY", "New York", 5000),
  ("NC", "North Carolina", 6506),
  ("ND", "North Dakota", 5097),
  ("MP", "Northern Mariana Islands", 8300),
  ("OH", "Ohio", 6460),
  ("OK", "Oklahoma", 6708),
  ("OR", "Oregon", 5900),
  ("PA", "Pennsylvania", 5509),
  ("PR", "Puerto Rico", 7600),
  ("RI", "Rhode Island", 5631),
  ("SC", "South Carolina", 6967),
  ("SD", "South Dakota", 5307),
  ("TN", "Tennessee", 6481),
  ("TX", "Texas", 6000),
  ("UT", "Utah", 6436),
  ("VT", "Vermont", 5819),
  ("VI", "Virgin Islands", 8300),
  ("VA", "Virginia", 5099),
  ("WA", "Washington", 5000),
  ("WV", "West Virginia", 7384),
  ("WI", "Wisconsin", 6043),
  ("WY", "Wyoming", 5000)]

def publishedRate (jurisdiction : String) : Option Nat :=
  (publishedRates.find? (fun row => row.1 == jurisdiction)).map (fun row => row.2.2)

def isTerritory (jurisdiction : String) : Bool :=
  ["AS", "GU", "MP", "PR", "VI"].contains jurisdiction

structure CivilDay where
  year : Nat
  month : Nat
  day : Nat
  deriving Repr, DecidableEq

def CivilDay.valid (date : CivilDay) := Rules.Enrollment.validDate date.year date.month date.day

def CivilDay.key (date : CivilDay) := date.year * 10000 + date.month * 100 + date.day

def CivilDay.inFiscal2025 (date : CivilDay) : Bool :=
  date.valid && 20241001 ≤ date.key && date.key < 20251001

inductive Category where
  | ordinary | special | ineligible | unverified
  deriving Repr, DecidableEq

inductive TerritoryBalance where
  | notApplicable | unknown | remainingCents (amount : Nat)
  deriving Repr, DecidableEq

/-- Monetary outputs use 1/10000 of a cent. The two shares sum to the supplied expenditure.
The statutory split precedes application of any territorial dollar limit. -/
structure Split where
  rateBasisPoints : Nat
  federalAtRate : Nat
  nonfederalAtRate : Nat
  deriving Repr, DecidableEq

def split (rate expenditureCents : Nat) : Split :=
  ⟨rate, expenditureCents * rate, expenditureCents * (10000 - rate)⟩

inductive Decision where
  | stateSplit (amounts : Split)
  | territorySplit (amounts : Split) (withinAvailableAllotment aboveAvailableAllotment : Nat)
  | needTerritoryBalance (amounts : Split) | balanceInapplicable
  | unknownJurisdiction | outsideFiscalYear | outsideOrdinaryCategory
  | ineligibleExpenditure | checkEligibility
  deriving Repr, DecidableEq

/-- Apply the separate November 2024 Arizona disaster determination and the temporary
five-percentage-point incentive for qualified ordinary medical assistance in NC/SD. -/
def adjustedRate (date : CivilDay) (jurisdiction : String) (published : Nat) : Nat :=
  if jurisdiction == "AZ" then 6565
  else if jurisdiction == "NC" || (jurisdiction == "SD" && date.key < 20250701)
    then published + 500
  else published

def regular (date : CivilDay) (jurisdiction : String) (category : Category)
    (expenditureCents : Nat) (balance : TerritoryBalance) : Decision := Id.run do
  unless date.inFiscal2025 do return .outsideFiscalYear
  let some published := publishedRate jurisdiction | return .unknownJurisdiction
  match category with
  | .ineligible => return .ineligibleExpenditure
  | .unverified => return .checkEligibility
  | .special => return .outsideOrdinaryCategory
  | .ordinary => pure ()
  let amounts := split (adjustedRate date jurisdiction published) expenditureCents
  if isTerritory jurisdiction then
    match balance with
    | .remainingCents available =>
      let withinLimit := min amounts.federalAtRate (available * 10000)
      return .territorySplit amounts withinLimit (amounts.federalAtRate - withinLimit)
    | .notApplicable | .unknown => return .needTerritoryBalance amounts
  match balance with
  | .notApplicable => return .stateSplit amounts
  | _ => return .balanceInapplicable

inductive FamilyPlanningService where
  | coveredFamilyPlanning | other | unverified
  deriving Repr, DecidableEq

inductive FamilyPlanningDecision where
  | covered (amounts : Split) (beneficiaryCostSharingCents : Nat)
  | outsideFiscalYear | paymentPrecedesService | outsideStateOrDC | otherService | reviewService
  deriving Repr, DecidableEq

/-- A covered, separately payable, privately delivered FFS family-planning service.
The expenditure is the state's actual eligible, net payment. Special financing routes
including IHS, demonstrations and territories are outside this method. -/
def familyPlanning (service expenditure : CivilDay) (jurisdiction : String)
    (classification : FamilyPlanningService) (expenditureCents : Nat) : FamilyPlanningDecision :=
  if !service.inFiscal2025 || !expenditure.inFiscal2025 then .outsideFiscalYear
  else if expenditure.key < service.key then .paymentPrecedesService
  else if (publishedRate jurisdiction).isNone || isTerritory jurisdiction then .outsideStateOrDC
  else match classification with
    | .coveredFamilyPlanning => .covered (split 9000 expenditureCents) 0
    | .other => .otherService
    | .unverified => .reviewService

theorem split_conserves (rate amount : Nat) (h : rate ≤ 10000) :
    (split rate amount).federalAtRate + (split rate amount).nonfederalAtRate = amount * 10000 := by
  simp only [split, ← Nat.mul_add, Nat.add_sub_of_le h]

theorem remainder_after_limit (federal cap : Nat) :
    min federal cap + (federal - min federal cap) = federal := by omega

theorem family_planning_cost_sharing_zero (service expenditure : CivilDay) (jurisdiction : String)
    (kind : FamilyPlanningService) (amount cost : Nat) (shares : Split)
    (h : familyPlanning service expenditure jurisdiction kind amount = .covered shares cost) :
    cost = 0 := by
  unfold familyPlanning at h
  split at h <;> try contradiction
  split at h <;> try contradiction
  split at h <;> try contradiction
  cases kind <;> simp_all

theorem table_has_56_unique_jurisdictions :
    publishedRates.length = 56 ∧ (publishedRates.map Prod.fst).Nodup := by decide

theorem table_rates_within_statutory_bounds :
    publishedRates.all (fun row => 5000 ≤ row.2.2 && row.2.2 ≤ 8300) = true := by decide

example : regular ⟨2025, 3, 1⟩ "AZ" .ordinary 10000 .notApplicable =
  .stateSplit ⟨6565, 65650000, 34350000⟩ := by decide
example : regular ⟨2025, 6, 30⟩ "SD" .ordinary 10000 .notApplicable =
  .stateSplit (split 5807 10000) := by decide
example : regular ⟨2025, 7, 1⟩ "SD" .ordinary 10000 .notApplicable =
  .stateSplit (split 5307 10000) := by decide
example : regular ⟨2025, 9, 30⟩ "NC" .ordinary 10000 .notApplicable =
  .stateSplit (split 7006 10000) := by decide
example : regular ⟨2025, 1, 1⟩ "PR" .ordinary 10000 (.remainingCents 5000) =
  .territorySplit (split 7600 10000) 50000000 26000000 := by decide
example : regular ⟨2025, 1, 1⟩ "GU" .ordinary 10000 .unknown =
  .needTerritoryBalance (split 8300 10000) := by decide
example : regular ⟨2025, 10, 1⟩ "IA" .ordinary 10000 .notApplicable = .outsideFiscalYear := by decide
example : regular ⟨2025, 1, 1⟩ "CA" .special 10000 .notApplicable = .outsideOrdinaryCategory := by decide
example : familyPlanning ⟨2025, 3, 1⟩ ⟨2025, 3, 1⟩ "IA" .coveredFamilyPlanning 6000 =
  .covered ⟨9000, 54000000, 6000000⟩ 0 := by decide

end Rules.FederalMatch
