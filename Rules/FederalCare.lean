import Std

/-! Selected outside-provider payment rules. Money inputs are US cents. The
registry gates these definitions by service date and evidence availability. -/
namespace Rules.FederalCare

/-- Only the ordinary jointly covered medical-service segment under 32 CFR
199.8(d)(1)(i)–(iii)(A) uses this formula. -/
inductive MilitaryService where
  | directMilitaryCare
  | medicarePrimaryJointlyCovered
  | otherPurchasedCare
  deriving Repr, DecidableEq

/-- Gross liability is the beneficiary's liability for the care before payer
credits, excluding disallowed charges. Supply adjudicated Medicare and other
third-party amounts only once. The last argument is the payment TRICARE would
make if it were the sole payer. The result is the coordinated benefit before
any separate claims-disbursement rules. -/
def tricareSecondary (service : MilitaryService) (grossLiability medicare otherPayers
    tricareAlone : Nat) : Option Nat :=
  match service with
  | .medicarePrimaryJointlyCovered => some (min tricareAlone (grossLiability - (medicare + otherPayers)))
  | .directMilitaryCare | .otherPurchasedCare => none

theorem tricare_secondary_bounded (gross medicare other sole amount : Nat)
    (h : tricareSecondary .medicarePrimaryJointlyCovered gross medicare other sole = some amount) :
    amount ≤ sole ∧ amount ≤ gross - (medicare + other) := by
  simp [tricareSecondary] at h
  omega

theorem tricare_secondary_witness :
    tricareSecondary .medicarePrimaryJointlyCovered 12000 9600 500 8000 = some 1900 ∧
    tricareSecondary .medicarePrimaryJointlyCovered 12000 9600 500 1500 = some 1500 ∧
    tricareSecondary .directMilitaryCare 12000 9600 500 8000 = none := by decide

/-- An amount confirmed to have no applicable value is distinct from an
amount awaiting source or contract evidence. A known zero is a valid value. -/
inductive RateEvidence where
  | known (cents : Nat)
  | absent
  | unknown
  deriving Repr, DecidableEq

inductive VeteransService where
  | vaFacility
  | champva
  | authorizedCommunityAlaska
  | authorizedCommunityOrdinary
  | other
  deriving Repr, DecidableEq

inductive VeteransRate where
  | contract (cents : Nat)
  | alaskaSchedule (cents : Nat)
  | exceedsOrdinaryCeiling
  | unresolved
  | outsideMethod
  deriving Repr, DecidableEq

/-- 38 CFR 17.4035(a),(b),(e). Ordinary treatment presupposes no (c) or (d)
deviation; the Medicare input includes an applicable all-payer agreement.
In Alaska only verified absence of a contractual rate triggers the schedule.
Each amount is for the same service unit and service period. -/
def vaCommunityRate (service : VeteransService) (contractRate medicareRate alaskaRate : RateEvidence) : VeteransRate :=
  match service with
  | .authorizedCommunityAlaska =>
    match contractRate with
    | .known cents => .contract cents
    | .absent => match alaskaRate with
      | .known cents => .alaskaSchedule cents
      | _ => .unresolved
    | .unknown => .unresolved
  | .authorizedCommunityOrdinary =>
    match contractRate, medicareRate with
    | .known cents, .known ceiling => if cents ≤ ceiling then .contract cents else .exceedsOrdinaryCeiling
    | .known cents, .absent => .contract cents
    | _, _ => .unresolved
  | _ => .outsideMethod

theorem alaska_contract_controls (cents : Nat) (medicare schedule : RateEvidence) :
    vaCommunityRate .authorizedCommunityAlaska (.known cents) medicare schedule = .contract cents := rfl

theorem va_rate_witness :
    vaCommunityRate .authorizedCommunityAlaska .absent .absent (.known 10500) = .alaskaSchedule 10500 ∧
    vaCommunityRate .authorizedCommunityAlaska .unknown .absent (.known 10500) = .unresolved ∧
    vaCommunityRate .authorizedCommunityOrdinary (.known 12000) (.known 11999) .absent = .exceedsOrdinaryCeiling ∧
    vaCommunityRate .champva .absent .absent (.known 10500) = .outsideMethod := by decide

inductive IndianHealthServiceType where
  | directCare
  | purchaseAuthorizationUnconfirmed
  | tribalParticipationUnconfirmed
  | authorizedPurchasedOutpatient
  | other
  deriving Repr, DecidableEq

inductive AlternateResources where
  | checkedNoOtherPayer
  | medicaidPaidForSameItem
  | otherPayerOrPending
  deriving Repr, DecidableEq

inductive IndianHealthPayment where
  | payable (hundredthsOfCent : Nat)
  | unresolvedPricing
  | needsAuthorization
  | needsTribalParticipationEvidence
  | needsCoordination
  | outsideMethod
  deriving Repr, DecidableEq

/-- For §136.203(a)(2), a missing/inapplicable candidate confirmed by the
ordering program contributes no amount to the minimum. Unknown evidence
prevents substituting the fallback percentage. -/
private def lowestRate : RateEvidence → RateEvidence → RateEvidence
  | .unknown, _ | _, .unknown => .unknown
  | .absent, b => b
  | a, .absent => a
  | .known a, .known b => .known (min a b)

/-- 42 CFR 136.203(a)–(c), authorized outpatient purchase outside subpart D.
The caller establishes I/T/U authority, tribal adoption where applicable,
funds, priority, and eligibility. The negotiated rate meets (a)(1), the
repricing rate meets the network and contract conditions, and the MFC-based
amount is established under (a)(2)(iii). Medicare 'absent' requires that no
Medicare/waiver rate exists. The last two 'absent' values mean the respective
methods were checked and are unavailable/inapplicable. A 65% value is exact
in hundredths of a cent; settlement rounding needs an independent authority. -/
def indianPurchasedPayment (service : IndianHealthServiceType) (resources : AlternateResources)
    (authorizedCharges : Nat) (negotiated medicare repriced mfcBased : RateEvidence) : IndianHealthPayment :=
  match service, resources with
  | .authorizedPurchasedOutpatient, .medicaidPaidForSameItem => .payable 0
  | .authorizedPurchasedOutpatient, .otherPayerOrPending => .needsCoordination
  | .authorizedPurchasedOutpatient, .checkedNoOtherPayer =>
    match negotiated with
    | .known cents => .payable (100 * cents)
    | .unknown => .unresolvedPricing
    | .absent => match lowestRate medicare (lowestRate repriced mfcBased) with
      | .known cents => .payable (100 * cents)
      | .absent => .payable (65 * authorizedCharges)
      | .unknown => .unresolvedPricing
  | .purchaseAuthorizationUnconfirmed, _ => .needsAuthorization
  | .tribalParticipationUnconfirmed, _ => .needsTribalParticipationEvidence
  | _, _ => .outsideMethod

theorem medicaid_payment_exhausts_prc (charges : Nat) (n m r f : RateEvidence) :
    indianPurchasedPayment .authorizedPurchasedOutpatient .medicaidPaidForSameItem charges n m r f = .payable 0 := rfl

theorem indian_purchase_witness :
    indianPurchasedPayment .authorizedPurchasedOutpatient .checkedNoOtherPayer 10001
      .absent .absent .absent .absent = .payable 650065 ∧
    indianPurchasedPayment .authorizedPurchasedOutpatient .checkedNoOtherPayer 10001
      .absent .unknown .absent .absent = .unresolvedPricing ∧
    indianPurchasedPayment .authorizedPurchasedOutpatient .checkedNoOtherPayer 10001
      .absent (.known 8500) (.known 7200) (.known 8100) = .payable 720000 ∧
    indianPurchasedPayment .directCare .checkedNoOtherPayer 10001
      .absent .absent .absent .absent = .outsideMethod ∧
    indianPurchasedPayment .purchaseAuthorizationUnconfirmed .checkedNoOtherPayer 10001
      .absent .absent .absent .absent = .needsAuthorization := by decide

end Rules.FederalCare
