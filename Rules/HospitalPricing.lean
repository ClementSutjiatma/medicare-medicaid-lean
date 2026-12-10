import Rules.InpatientPayment

namespace Rules.HospitalPricing

open Rules.InpatientPayment (OperatingShares fullUpdateShares)

inductive Update where
  | qualityEhr | qualityOnly | ehrOnly | neither | unknown
  deriving DecidableEq, Repr

inductive Disposition where
  | ordinary | acute | postacute | unknown
  deriving DecidableEq, Repr

structure Case where
  drg : Nat
  weight : Nat          -- ten-thousandths, after the cap
  wage : Nat            -- ten-thousandths, IFC with cap
  exceptionWage : Nat   -- zero means the separate transitional column is blank
  geometricLos : Nat    -- tenths of one day
  postacuteDrg : Bool
  specialPayDrg : Bool
  update : Update
  disposition : Disposition
  stayDays : Nat
  standardCase : Bool

/-- IFC Tables 1A and 1B. Quality reporting and meaningful EHR status are independent. -/
def shares (wage : Nat) : Update → Option OperatingShares
  | .qualityEhr => some (fullUpdateShares wage)
  | .qualityOnly => some (if wage > 10000 then ⟨436712, 209311⟩ else ⟨400534, 245489⟩)
  | .ehrOnly => some (if wage > 10000 then ⟨444110, 212857⟩ else ⟨407320, 249647⟩)
  | .neither => some (if wage > 10000 then ⟨433013, 207538⟩ else ⟨397142, 243409⟩)
  | .unknown => none

/-- Exact full-discharge operating base in hundred-millionths of one US cent. -/
def fullBase (weight wage : Nat) (update : Update) : Option Nat := do
  let s ← shares wage update
  return (s.laborCents * wage + s.nonlaborCents * 10000) * weight

structure Fraction where
  numerator : Nat
  denominator : Nat
  deriving DecidableEq, Repr

/-- Service-day fractions are exact. The postacute special rule pays half the full
amount plus half the graduated per diem amount. A newborn transfer in DRG 789
qualifies for full payment. Acute transfers do not use the postacute special rule. -/
def transferFraction (c : Case) : Option Fraction := do
  if c.stayDays == 0 || c.geometricLos == 0 then none else
  let full : Fraction := ⟨1, 1⟩
  let graduated := min ((c.stayDays + 1) * 10) c.geometricLos
  let regular : Fraction := ⟨graduated, c.geometricLos⟩
  match c.disposition with
  | .unknown => none
  | .ordinary => return full
  | .acute => return if c.drg == 789 then full else regular
  | .postacute =>
    if !c.postacuteDrg || c.drg == 789 then return full
    if c.specialPayDrg then return ⟨c.geometricLos + graduated, 2 * c.geometricLos⟩
    return regular

structure Components where
  fullDischargeBase : Nat
  dispositionFraction : Fraction
  ordinaryOperatingNumerator : Nat
  transitionAdditionNumerator : Nat
  combinedOperatingNumerator : Nat
  denominator : Nat  -- Each numerator / denominator is measured in 10^-8 cent.
  deriving DecidableEq, Repr

/-- The IFC transition is a separate payment component. Keep the statutory wage
index and its derived base even where the alternative index increases payment. -/
def calculate (c : Case) : Option Components := do
  if !c.standardCase || c.weight == 0 || c.wage == 0 || c.drg == 0 || c.drg >= 998 ||
      (c.specialPayDrg && !c.postacuteDrg) ||
      (c.exceptionWage != 0 && c.exceptionWage < c.wage) then none else
  let fraction ← transferFraction c
  let base ← fullBase c.weight c.wage c.update
  let withTransition ← fullBase c.weight (max c.wage c.exceptionWage) c.update
  let regular := base * fraction.numerator
  let additional := (withTransition - base) * fraction.numerator
  return ⟨base, fraction, regular, additional, regular + additional, fraction.denominator⟩

theorem transfer_fraction_bounded (c : Case) (f : Fraction) (h : transferFraction c = some f) :
    f.numerator ≤ f.denominator := by
  unfold transferFraction at h
  split at h
  · contradiction
  · cases hdisp : c.disposition <;> simp [hdisp] at h
    all_goals (try split at h) <;> (try split at h) <;> (try simp only [Option.some.injEq] at h) <;> subst f <;> simp <;> omega

theorem table_quality_unit (w : Nat) :
    fullBase w 10000 .qualityEhr = some (662439 * 10000 * w) := by
  simp [fullBase, shares, fullUpdateShares]

def transitionCase : Case :=
  ⟨291, 13048, 7742, 7764, 39, true, false, .qualityEhr, .postacute, 1, true⟩

theorem transition_example :
    (calculate transitionCase).map (·.dispositionFraction) = some ⟨20, 39⟩ ∧
    (calculate transitionCase).map (·.transitionAdditionNumerator) = some (22 * 410712 * 13048 * 20) := by
  decide

theorem special_only_postacute :
    transferFraction { transitionCase with drg := 987, geometricLos := 82, specialPayDrg := true } =
      some ⟨102, 164⟩ ∧
    transferFraction { transitionCase with drg := 987, geometricLos := 82, specialPayDrg := true,
                                           disposition := .acute } = some ⟨20, 82⟩ := by decide

theorem neonatal_transfer_full :
    transferFraction { transitionCase with drg := 789, disposition := .acute } = some ⟨1, 1⟩ := by decide

end Rules.HospitalPricing
