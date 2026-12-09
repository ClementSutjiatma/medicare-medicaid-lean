import Rules.Enrollment

namespace Rules.AdvantageRisk

/-- Eligibility and segment classification precede use of the two raw scores. -/
inductive Population where
  | communityContinuing | pace | esrd | newEnrollee | frailty | institutional | other | unknown
  deriving Repr, DecidableEq

structure RawScores where
  /-- Unadjusted score under the 2020 CMS-HCC model, in ten-thousandths. -/
  v24 : Nat
  /-- Unadjusted score under the 2024 CMS-HCC model, in ten-thousandths. -/
  v28 : Nat
  deriving Repr, DecidableEq

/-- Exact fraction; the public methods construct positive denominators. -/
structure Fraction where
  numerator : Nat
  denominator : Nat
  deriving Repr, DecidableEq

inductive Review where
  | unknownPopulation | otherPopulation (category : Population) | outsidePaymentYear
  | missingRawScore | unsupportedPlan | missingPlanAmounts | aboveBenchmark | inconsistentRebate
  deriving Repr, DecidableEq

/-- Each raw score uses its own normalization factor before the 33/67 blend. -/
def normalizedBlend (raw : RawScores) : Fraction :=
  ⟨33 * raw.v24 * 10450 + 67 * raw.v28 * 11530, 100 * 11530 * 10450⟩

def codingAdjusted (blend : Fraction) : Fraction :=
  ⟨941 * blend.numerator, 1000 * blend.denominator⟩

def score2025 (year month day : Nat) (population : Population)
    (v24 v28 : Option Nat) : Except Review Fraction := do
  if year != 2025 || !Rules.Enrollment.validDate year month day then throw .outsidePaymentYear
  match population with
  | .unknown => throw .unknownPopulation
  | .communityContinuing => pure ()
  | segment => throw (.otherPopulation segment)
  match v24, v28 with
  | some x, some y => return codingAdjusted (normalizedBlend ⟨x, y⟩)
  | _, _ => throw .missingRawScore

/-- Midyear/final-run CMS coefficient CNA_F70_74. The example assumes the aged
    community non-dual segment, with no other applicable model coefficients. -/
def demographicOnlyFemale70to74 : RawScores := ⟨3860, 3950⟩

inductive Plan where
  | singleCountyStandard | other | unknown
  deriving Repr, DecidableEq

structure LocalPayment where
  riskFactor : Fraction
  baseCents : Nat
  retainedRebateCents : Nat
  /-- Exact pre-rounding cents, before downstream adjustments to remittance. -/
  totalCents : Fraction
  deriving Repr, DecidableEq

def paymentAtBid (risk : Fraction) (bid retained : Nat) : LocalPayment :=
  ⟨risk, bid, retained,
   ⟨bid * risk.numerator + retained * risk.denominator, risk.denominator⟩⟩

/-- Ordinary, one-county, unit comparison-risk local MA plan; no additional area
    adjustment. Approved rebate is supplied for this month. Above-benchmark basic
    premium adjustments require additional inputs and have a distinct outcome. -/
def localPayment (year month day : Nat) (population : Population) (v24 v28 : Option Nat)
    (plan : Plan) (bid benchmark rebate partBCredit : Option Nat) :
    Except Review LocalPayment := do
  let risk ← score2025 year month day population v24 v28
  if plan != .singleCountyStandard then throw .unsupportedPlan
  match bid, benchmark, rebate, partBCredit with
  | some b, some h, some r, some c =>
    if b > h then throw .aboveBenchmark
    if c > r || r > h - b then throw .inconsistentRebate
    return paymentAtBid risk b (r - c)
  | _, _, _, _ => throw .missingPlanAmounts

theorem normalization_unit_pair :
    let s := codingAdjusted (normalizedBlend ⟨11530, 10450⟩)
    1000 * s.numerator = 941 * s.denominator := by decide

theorem demographic_example_exact :
    let s := codingAdjusted (normalizedBlend demographicOnlyFemale70to74)
    24097700000 * s.numerator = 8247931811 * s.denominator := by decide

theorem raw_score_monotone (a b : RawScores) (h₀ : a.v24 ≤ b.v24) (h₁ : a.v28 ≤ b.v28) :
    (codingAdjusted (normalizedBlend a)).numerator ≤
      (codingAdjusted (normalizedBlend b)).numerator := by
  apply Nat.mul_le_mul_left
  exact Nat.add_le_add (Nat.mul_le_mul_right _ (Nat.mul_le_mul_left _ h₀))
    (Nat.mul_le_mul_right _ (Nat.mul_le_mul_left _ h₁))

theorem retained_rebate_added_in_full (s : Fraction) (b r : Nat) :
    (paymentAtBid s b r).totalCents.numerator =
    (paymentAtBid s b 0).totalCents.numerator + r * s.denominator := by
  simp [paymentAtBid]

example : score2025 2025 7 1 .pace (some 3860) (some 3950) =
    .error (.otherPopulation .pace) := rfl
example : score2025 2025 7 1 .esrd (some 3860) (some 3950) =
    .error (.otherPopulation .esrd) := rfl
example : score2025 2025 7 1 .newEnrollee (some 3860) (some 3950) =
    .error (.otherPopulation .newEnrollee) := rfl
example : score2025 2025 7 1 .communityContinuing none (some 3950) = .error .missingRawScore := rfl
example : score2025 2025 2 29 .communityContinuing none none = .error .outsidePaymentYear := rfl
example : localPayment 2025 7 1 .communityContinuing (some 11530) (some 10450)
    .singleCountyStandard (some 100000) (some 90000) (some 0) (some 0) = .error .aboveBenchmark := rfl
example : localPayment 2025 7 1 .communityContinuing (some 11530) (some 10450)
    .singleCountyStandard (some 90000) (some 100000) (some 5000) (some 7000) = .error .inconsistentRebate := rfl
example : localPayment 2025 7 1 .communityContinuing (some 11530) (some 10450)
    .singleCountyStandard (some 90000) (some 100000) (some 5000) (some 2000) =
    .ok (paymentAtBid (codingAdjusted (normalizedBlend ⟨11530, 10450⟩)) 90000 3000) := rfl

end Rules.AdvantageRisk
