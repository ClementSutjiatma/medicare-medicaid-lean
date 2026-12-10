import Rules.Enrollment

namespace Rules.Dialysis

inductive Eligibility where | standard | exception | unknown deriving Repr, DecidableEq
inductive Onset where | maintenance | first120 | unknown deriving Repr, DecidableEq
inductive Condition where | none | giBleed | pericarditis | myelodysplasia | sickleCell | unknown
  deriving Repr, DecidableEq
inductive Volume where | ordinary | under3000 | from3000 | unknown deriving Repr, DecidableEq
inductive Area where | urban | rural | ruralPhaseOut | unknown deriving Repr, DecidableEq

/-- CMS age groups use age attained in the claim-through month. -/
def ageFactor (age : Nat) : Option Nat :=
  if age < 18 then none else if age < 45 then some 1257 else if age < 60 then some 1068
  else if age < 70 then some 1070 else if age < 80 then some 1000 else some 1109

def conditionFactor : Condition → Option Nat
  | .none => some 1000 | .giBleed => some 1082 | .pericarditis => some 1040
  | .myelodysplasia => some 1095 | .sickleCell => some 1192 | .unknown => none

def volumeFactor : Volume → Option Nat
  | .ordinary => some 1000 | .under3000 => some 1289 | .from3000 => some 1183 | .unknown => none

def areaFactor : Area → Option Nat
  | .urban => some 10000 | .rural => some 10080 | .ruralPhaseOut => some 10053 | .unknown => none

/-- Corrected CY 2025 post-TDAPA dollars per treatment in ten-thousandths. -/
def postTdapa (y m d : Nat) : Option Nat :=
  if y != 2025 || !Rules.Enrollment.validDate y m d then none
  else some (if m < 10 then 4684 else 4873)

private def halfUp (n den : Nat) : Nat := (2*n + den) / (2*den)
private def halfDown (n den : Nat) : Nat := (2*n + den - 1) / (2*den)

structure Payment where
  wageAdjustedBaseCents : Nat
  adjustedBaseDollar10000 : Nat
  allowanceDollar10000 : Nat
  /-- All three shares below are in 1/500 of a cent, before cash rounding. -/
  beneficiaryShare : Nat
  networkShare : Nat
  providerMedicareShare : Nat
  deriving Repr, DecidableEq

def paymentShares (base adjusted approved : Nat) : Payment :=
  ⟨base, adjusted, approved, approved, 25000, 4 * approved - 25000⟩

/-- One covered full in-center maintenance hemodialysis treatment, Part B
    deductible met, no secondary payer, patient-specific extras or downstream
    payment adjustments. The universal post-TDAPA is included even without use
    of the drug. Each input classification and measured size factor requires
    independent evidence. Fractions retain the arithmetic before final cash rounding. -/
def treatment (y m d : Nat) (eligibility : Eligibility) (wage age bsa bmi : Option Nat)
    (onset : Onset) (condition : Condition) (volume : Volume) (area : Area) : Option Payment := do
  guard (eligibility == .standard)
  let post ← postTdapa y m d
  let ix ← wage
  let a ← age
  let ageMult ← ageFactor a
  let size ← bsa
  let bmi10 ← bmi
  guard (ix ≥ 6000 && size > 0 && bmi10 > 0 && bmi10 ≤ 9999)
  let (onsetMult, conditionMult) ← match onset with
    | .first120 => some (1327, 1000)
    | .maintenance => (fun c => (1000, c)) <$> conditionFactor condition
    | .unknown => none
  let vol ← volumeFactor volume
  let geo ← areaFactor area
  let bmiMult := if bmi10 < 185 then 1017 else 1000
  let labor := halfDown (27382 * 552 * ix) (1000 * 10000)
  let nonlabor := halfDown (27382 * 448) 1000
  let base := labor + nonlabor
  let patient := ageMult * size * bmiMult * onsetMult * conditionMult
  let patientScale := 1000 * 10000 * 1000 * 1000 * 1000
  let adjusted := halfUp (base * 100 * patient * vol * geo) (patientScale * 1000 * 10000)
  let patient4 := patient * 10000 / patientScale
  let approved := adjusted + halfUp (post * patient4) 10000
  guard (4 * approved ≥ 25000)
  return paymentShares base adjusted approved

theorem adult_age_boundaries :
    [17,18,44,45,59,60,69,70,79,80].map ageFactor =
    [none,some 1257,some 1257,some 1068,some 1068,some 1070,some 1070,
      some 1000,some 1000,some 1109] := by decide

theorem quarterly_post_tdapa :
    postTdapa 2025 9 30 = some 4684 ∧ postTdapa 2025 10 1 = some 4873 ∧
      postTdapa 2025 2 29 = none ∧ postTdapa 2026 1 1 = none := by decide

theorem payment_balances (base adjusted approved : Nat) (h : 25000 ≤ 4 * approved) :
    let p := paymentShares base adjusted approved
    p.beneficiaryShare + p.networkShare + p.providerMedicareShare = 5 * p.allowanceDollar10000 := by
  dsimp [paymentShares]
  omega

theorem alabama_illustration :
    treatment 2025 7 1 .standard (some 8400) (some 74) (some 10000) (some 240)
      .maintenance .none .ordinary .urban = some ⟨24963,2496300,2500984,2500984,25000,9978936⟩ := by decide

example : treatment 2025 7 1 .standard none (some 74) (some 10000) (some 240)
    .maintenance .none .ordinary .urban = none := rfl

structure PublishedComparison where
  /-- Amounts after case mix in hundred-millionths of one dollar. -/
  originalDollar100m : Nat
  correctedDollar100m : Nat
  differenceDollar100m : Nat
  deriving Repr, DecidableEq

/-- Compare the same full treatment with unchanged 4-place case mix in the
    first three quarters. It does not adjudicate a historical amount due. -/
def comparePostTdapa (y m d : Nat) (patientMix4 : Option Nat) : Option PublishedComparison := do
  guard (y == 2025 && m < 10 && Rules.Enrollment.validDate y m d)
  let factor ← patientMix4
  guard (factor > 0)
  return ⟨4601 * factor, 4684 * factor, 83 * factor⟩

theorem correction_delta (factor : Nat) :
    4684 * factor - 4601 * factor = 83 * factor := by omega

example : comparePostTdapa 2025 7 1 (some 10000) = some ⟨46010000,46840000,830000⟩ ∧
    comparePostTdapa 2025 7 1 (some 12500) = some ⟨57512500,58550000,1037500⟩ ∧
    comparePostTdapa 2025 10 1 (some 10000) = none := by decide

end Rules.Dialysis
