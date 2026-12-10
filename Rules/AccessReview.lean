import Std
namespace Rules.AccessReview

/-- Comparable aggregate prices and expenditures are separate quantities. For
each category the baseline and projected expenditure cover the same state fiscal
year and include cumulative changes, and rates use the same service mix. -/
structure Category where
  id : String
  baseRate : Nat
  supplementalRate : Nat
  medicareRate : Nat
  priorSpending : Nat
  proposedSpending : Nat
  deriving Repr, DecidableEq

inductive Evidence where | yes | no | unknown deriving Repr, DecidableEq
inductive Result where
  | initialAnalysisAndAssurances
  | additionalAnalysis (categories : List String) (concernsAddressed : Evidence)
  | reviewEvidence | outsideReview
  deriving Repr, DecidableEq

def thresholds (c : Category) : Bool :=
  100 * (c.baseRate + c.supplementalRate) ≥ 80 * c.medicareRate &&
  100 * c.proposedSpending ≥ 96 * c.priorSpending

/-- Literal strict expenditure boundary in the May 7, 2024 presentation. -/
def slideThresholds (c : Category) : Bool :=
  100 * (c.baseRate + c.supplementalRate) ≥ 80 * c.medicareRate &&
  100 * c.proposedSpending > 96 * c.priorSpending

def assess (coveredChange complete concernsHandled : Evidence) (groups : List Category) : Result :=
  if coveredChange == .no then .outsideReview
  else if coveredChange != .yes || complete != .yes || groups.isEmpty ||
      !(groups.map Category.id).Nodup || groups.any (fun c =>
        c.id.isEmpty || c.priorSpending == 0 || c.medicareRate == 0) then .reviewEvidence
  else
    let failed := (groups.filter (fun c => !thresholds c)).map Category.id
    if !failed.isEmpty || concernsHandled == .no then .additionalAnalysis failed concernsHandled
    else if concernsHandled == .unknown then .reviewEvidence
    else .initialAnalysisAndAssurances

theorem four_percent_witness :
    let c : Category := ⟨"professional", 7500,500,10000,10000,9600⟩
    thresholds c = true ∧ slideThresholds c = false ∧
    assess .yes .yes .yes [c] = .initialAnalysisAndAssurances ∧
    assess .yes .yes .yes [{c with proposedSpending := 9599}] =
      .additionalAnalysis ["professional"] .yes := by decide

/-- The expenditure finding settles the documentation path even when the
    public-process evidence leaves mitigation unresolved. -/
theorem failed_threshold_preserves_concern_evidence (concerns : Evidence) :
    assess .yes .yes concerns [⟨"professional", 7500, 500, 10000, 10000, 9599⟩] =
      .additionalAnalysis ["professional"] concerns := by
  cases concerns <;> decide

theorem exact_four_percent (c : Category) (rate : 80*c.medicareRate ≤ 100*(c.baseRate+c.supplementalRate))
    (atBoundary : 100*c.proposedSpending = 96*c.priorSpending) :
    thresholds c = true ∧ slideThresholds c = false := by
  simp [thresholds, slideThresholds, rate, atBoundary]

end Rules.AccessReview
