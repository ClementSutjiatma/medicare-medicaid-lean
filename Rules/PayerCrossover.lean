import Rules.Crossover
import Rules.SourceTime

namespace Rules.PayerCrossover

inductive Method where
  | arizonaFFS | arizonaContract | nebraskaPre | nebraska2017 | colorado | coloradoRepair | rhodeIsland | vermont
  deriving DecidableEq, Repr

inductive Basis where
  | comparable | medicareOnly | noMatchingRate | transmissionMissingCodes
  | nfB | dialysis | independentRehab | freeRHC | freeFQHC | accommodation
  | snfDay | prepaid | inpatientRCC | inpatient | exhaustedAncillaryB
  deriving DecidableEq, Repr

structure Facts where
  plus : Bool
  eligibilityVerified : Bool
  eligibilityFrom : Rules.SourceTime.EventDay
  eligibilityThrough : Rules.SourceTime.EventDay
  membershipSeen : Rules.SourceTime.AccessDay
  claimSeen : Rules.SourceTime.AccessDay
  classSeen : Rules.SourceTime.AccessDay
  verified : Bool
  basis : Basis
  allowed : Nat
  medicare : Nat
  deductible : Nat
  coinsurance : Nat
  other : Nat
  fee : Option Nat
  ratio : Option (Nat × Nat)
  benefitDay : Option Nat
  extraReview : Bool
  partBWriteoff : Nat
  observed : Option Nat

structure Ledger where
  medicaid : Nat
  beneficiaryMedicareSharing : Nat
  observedExcess : Option Nat
  observedShortfall : Option Nat
  priorPaymentsField54a : Option Nat
  deriving DecidableEq, Repr

private def civil (n : Nat) := Rules.Enrollment.validDate (n/10000) (n/100%100) (n%100)

def riCostRatio (sharing numerator denominator : Nat) : Option Nat :=
  if denominator == 0 || numerator > denominator || sharing * numerator % denominator != 0 then none
  else some (sharing * numerator / denominator)

def vtNeedsReview (sharing : Nat) : Bool := sharing > 1000000

def vtPriorPayments (partBPaid partBContractual partBState : Nat) :=
  partBPaid + partBContractual + partBState

def azSnfDay (benefitDay : Nat) : Bool := 21 ≤ benefitDay && benefitDay ≤ 100

private def validate (m : Method) (s p : Rules.SourceTime.EventDay)
    (a : Rules.SourceTime.AccessDay) (c : Facts) : Except String Unit := do
  let day := s.value
  let processing := p.value
  let reviewed := match m with
    | .nebraskaPre => 20170601 ≤ day && processing < 20170701
    | .nebraska2017 => 20170701 ≤ day && processing < 20170801
    | .coloradoRepair => 19991201 ≤ day && day ≤ 19991231 && processing == 20000211
    | .vermont => day == 20261209 && processing == day
    | _ => 20261201 ≤ day && processing < 20261210
  if !civil day || !civil processing || processing < day || !reviewed then
    throw "Outside the reviewed service or processing interval."
  if !civil a.value || a.value < 20261209 || ![c.membershipSeen,c.claimSeen,c.classSeen].all
    (fun observed => civil observed.value && observed.value ≤ a.value) || c.claimSeen.value < processing then
    throw "A source, eligibility record, classification or remittance was unavailable by the cutoff."
  if !c.eligibilityVerified || !c.verified || !civil c.eligibilityFrom.value || !civil c.eligibilityThrough.value ||
      day < c.eligibilityFrom.value || c.eligibilityThrough.value < day then
    throw "Verify QMB status, assignment, payer, provider and payment-unit facts."
  if c.allowed == 0 || c.allowed != c.medicare+c.deductible+c.coinsurance || c.other > c.deductible+c.coinsurance then
    throw "Reconcile primary Medicare payment and cost sharing for the same unit."
  if m != .nebraska2017 && c.other != 0 then throw "Additional insurance requires separate coordination."
  if m != .rhodeIsland && c.ratio.isSome then throw "A cost ratio is applicable only to the Rhode Island hospital method."
  if c.basis != .snfDay && c.benefitDay.isSome then throw "Select a reviewed SNF benefit-day route."
  if c.basis != .exhaustedAncillaryB && c.partBWriteoff != 0 then throw "A Part B contractual credit requires the Vermont inpatient billing route."

def settle (m : Method) (service processing : Rules.SourceTime.EventDay)
    (cutoff : Rules.SourceTime.AccessDay) (c : Facts) : Except String Ledger := do
  validate m service processing cutoff c
  let sharing := c.deductible + c.coinsurance
  let rate := c.fee.elim (.error "Verify the applicable Medicaid or contractor payment amount.") Except.ok
  let (due, field54) ← match m with
    | .arizonaFFS =>
      if c.basis == .medicareOnly || c.basis == .comparable then pure (sharing, none)
      else throw "Verify an assigned service from an AHCCCS-registered practitioner in state fee-for-service."
    | .arizonaContract => do
      if !c.plus then throw "Verify QMB Dual and the applicable AHCCCS contractor and subcontract."
      match c.basis with
      | .comparable => pure (Rules.Crossover.statePayment sharing (← rate) c.medicare, none)
      | .medicareOnly => pure (sharing, none)
      | .prepaid => pure (0, none)
      | .snfDay =>
        if !c.benefitDay.any azSnfDay || c.deductible != 0 || c.coinsurance != 21700 then
          throw "Verify one covered 2026 Part A SNF day 21–100 with the documented daily coinsurance."
        else pure (sharing, none)
      | _ => throw "Unreviewed AHCCCS contract service class."
    | .nebraskaPre =>
      if c.basis == .comparable then pure (sharing, none)
      else throw "The reviewed pre-July Nebraska case is an ordinary covered professional claim."
    | .nebraska2017 => do
      match c.basis with
      | .comparable => pure (Rules.Crossover.statePayment (sharing - c.other) (← rate) (c.medicare + c.other), none)
      | .medicareOnly =>
        if c.fee.isSome then throw "Verify the absence of a Medicaid-covered benefit for the Medicare-only route."
        pure (sharing - c.other, none)
      | _ => throw "Select a Medicaid-covered comparable claim or a confirmed Medicare-only service."
    | .colorado => do
      match c.basis with
      | .comparable => pure (Rules.Crossover.statePayment sharing (← rate) c.medicare, none)
      | .medicareOnly | .noMatchingRate | .transmissionMissingCodes =>
        if c.fee.isSome then throw "Reconcile a reported comparable fee with the claimed coding or methodology exception."
        pure (sharing, none)
      | .nfB | .dialysis | .independentRehab | .freeRHC | .freeFQHC => pure (sharing, none)
      | _ => throw "Verify the comparable payment unit or a documented exception on the original crossover."
    | .coloradoRepair => do
      if c.basis != .accommodation then throw "The reported February 2000 correction covered nursing facility accommodation claims."
      pure (Rules.Crossover.statePayment sharing (← rate) c.medicare, none)
    | .rhodeIsland => do
      if c.basis != .inpatientRCC then throw "Verify an inpatient hospital crossover to which Attachment 4.19-A applies."
      let some (num, den) := c.ratio | throw "Verify the EOHHS-calculated hospital-specific cost-to-charge ratio."
      let some amount := riCostRatio sharing num den |
        throw "Unresolved ratio or fractional-cent result. Verify the original ratio and payer rounding."
      pure (amount, none)
    | .vermont => do
      if vtNeedsReview sharing && !c.extraReview then throw "DVHA approval and supporting documents are required above $10,000."
      match c.basis with
      | .inpatient => pure (sharing, none)
      | .exhaustedAncillaryB =>
        if !c.plus then throw "The underlying Medicaid inpatient claim requires full coverage."
        pure (sharing, some (vtPriorPayments c.medicare c.partBWriteoff sharing))
      | _ => throw "Verify a Vermont covered inpatient crossover or the Part B ancillary portion after Part A exhaustion."
  pure ⟨due, 0, c.observed.map (fun paid => paid - due), c.observed.map (fun paid => due - paid), field54⟩

theorem arizona_snf_boundary : azSnfDay 20 = false ∧ azSnfDay 21 = true ∧ azSnfDay 100 = true ∧ azSnfDay 101 = false := by decide
theorem vermont_review_boundary : vtNeedsReview 1000000 = false ∧ vtNeedsReview 1000001 = true := by decide
theorem vermont_prior_payment_includes_part_b_contractual :
    vtPriorPayments 8000 3000 2000 = 13000 := by decide
theorem rhode_island_exact_ratio_and_fraction :
    riCostRatio 2000 37 100 = some 740 ∧ riCostRatio 2001 37 100 = none := by decide
theorem comparable_limit_changes_payment : Rules.Crossover.statePayment 2000 8500 8000 = 500 ∧ (2000:Nat) - 500 = 1500 := by decide

/-- Dollar figures displayed in the OIG report's three actual sample rows,
converted to cents. No individual claim service day is disclosed. -/
inductive AuditRow where | a | b | c

structure PublishedSample where
  medicare : Nat
  sharing : Nat
  stateRate : Nat
  paid : Nat

def sampledClaim : AuditRow → PublishedSample
  | .a => ⟨20400, 5100, 0, 5100⟩
  | .b => ⟨47800, 12000, 53000, 12000⟩
  | .c => ⟨5100, 1300, 7700, 1300⟩

def auditReprice (key : AuditRow) : Nat × Nat :=
  let claim := sampledClaim key
  let due := Rules.Crossover.statePayment claim.sharing claim.stateRate claim.medicare
  (due, claim.paid - due)

theorem reproduces_oig_sample_table :
    auditReprice .a = (0, 5100) ∧ auditReprice .b = (5200, 6800) ∧ auditReprice .c = (1300, 0) := by decide

end Rules.PayerCrossover
