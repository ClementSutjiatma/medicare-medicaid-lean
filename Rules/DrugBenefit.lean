import Rules.PlanPayments
namespace Rules.DrugBenefit

inductive Drug where | nonApplicable | ordinary | specified | specifiedSmall | unknown
  deriving Repr, DecidableEq
inductive Subsidy where | nonLIS | lis | unknown deriving Repr, DecidableEq
structure Discounts where
  initialPercent : Nat
  catastrophicPercent : Nat
  discountHundredthsCents : Nat
  deriving Repr, DecidableEq

/-- Classified prices in cents after the enrollee meets the statutory discount
threshold. A specified classification refers to the eligible drug and labeler,
including the August 16, 2022 marketing condition. CMS guidance §§50–50.1.2. -/
def discounts (drug : Drug) (subsidy : Subsidy) (initial catastrophic : Nat) : Option Discounts := do
  let (early, late) ← match drug, subsidy with
    | .nonApplicable, _ => some (0,0)
    | .ordinary, _ | .specified, .nonLIS => some (10,20)
    | .specifiedSmall, _ | .specified, .lis => some (1,1)
    | _, _ => none
  return ⟨early,late,early*initial + late*catastrophic⟩

structure Allocation where
  deductibleCents : Nat
  initialCents : Nat
  catastrophicCents : Nat
  beneficiary : Nat
  manufacturer : Nat
  sponsor : Nat
  grossFederalReinsurance : Nat
  deriving Repr, DecidableEq

/-- Exact shares in hundredths of a cent, before operational remittance rounding.
The prior history can mix applicable and non-applicable drugs, all under the
standard non-LIS deductible and 25% cost sharing with no external TrOOP credits. -/
def allocate (drug : Drug) (priorGross fill : Nat) : Option Allocation := do
  let c := Rules.PlanPayments.standardDrugClaim2025 priorGross fill
  let d ← discounts drug .nonLIS c.initialCents c.catastrophicCents
  let beneficiary := 100 * c.deductibleCents + 25 * c.initialCents
  let federal := (if drug == .nonApplicable then 40 else 20) * c.catastrophicCents
  let sponsor := (75 - d.initialPercent) * c.initialCents +
    (100 - (if drug == .nonApplicable then 40 else 20) - d.catastrophicPercent) * c.catastrophicCents
  return ⟨c.deductibleCents,c.initialCents,c.catastrophicCents,beneficiary,
    d.discountHundredthsCents,sponsor,federal⟩

theorem shares_conserved (k prior fill r) (h : allocate k prior fill = some r) :
    r.beneficiary + r.manufacturer + r.sponsor + r.grossFederalReinsurance = 100 * fill := by
  have hc := Rules.PlanPayments.drug_allocation_balances prior fill
  cases k <;> simp [allocate, discounts, Rules.PlanPayments.standardDrugClaim2025] at h hc
  all_goals subst r; dsimp; omega

inductive Corridor where | ordinary | individualPdpDemo | unknown deriving Repr, DecidableEq

/-- Federal amount in two-thousandths of a cent. A positive result is payable to
the plan. Inputs are the independently reconciled target and net allowable costs. -/
def riskShare (target costs : Nat) (plan : Corridor) : Option Int :=
  if target == 0 || plan == .unknown then none else
  let excess := target < costs
  let gap := if excess then costs - target else target - costs
  let demo := excess && plan == .individualPdpDemo
  let inner := target * (if demo then 5 else 10)
  let outer := target * (if demo then 10 else 20)
  let scaled := 200 * gap
  let middle := min (scaled - inner) (outer - inner)
  let share := 5 * middle + (if demo then 9 else 8) * (scaled - outer)
  some (if excess then (share : Int) else -(share : Int))

theorem corridor_witness :
    riskShare 100000 112000 .ordinary = some (4100 * 2000) ∧
    riskShare 100000 112000 .individualPdpDemo = some (7550 * 2000) ∧
    riskShare 100000 88000 .individualPdpDemo = some (-4100 * 2000) ∧
    riskShare 100000 105000 .ordinary = some 0 := by decide
example : discounts .specified .lis 10000 0 = some ⟨1,1,10000⟩ := rfl
example : allocate .specifiedSmall 623000 10000 = some ⟨0,0,10000,0,10000,790000,200000⟩ := rfl

end Rules.DrugBenefit
