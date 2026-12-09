import Rules.Crossover
import Rules.FederalCare
import Rules.StatePrograms
import Rules.InpatientPayment
import Rules.PhysicianFee

/-! Evaluate payment arithmetic on supplied facts. The Python review command checks
dated source dependencies before calling this executable. -/
open Rules

private def printQmb (y m d : Nat) (line : Crossover.Line) : IO Unit := do
  for (label, clause) in [("baseline", Crossover.Clause.baseline),
                           ("illustrative draft", .collectResidual), ("revision", .protectedRevision)] do
    IO.println s!"{label} (USD cents): {repr (Crossover.iowaClaim y m d line clause)}"

private def natural (value : String) : IO Nat :=
  match value.toNat? with
  | some n => pure n
  | none => throw <| IO.userError s!"Expected a nonnegative integer, got {value}."

private def rate (value : String) : IO FederalCare.RateEvidence := do
  match value with
  | "absent" => return .absent
  | "unknown" => return .unknown
  | other => return .known (← natural other)

private def vaService : String → IO FederalCare.VeteransService
  | "alaska" => pure .authorizedCommunityAlaska
  | "ordinary" => pure .authorizedCommunityOrdinary
  | "facility" => pure .vaFacility
  | "champva" => pure .champva
  | _ => throw <| IO.userError "Choose alaska, ordinary, facility or champva."

private def resources : String → IO FederalCare.AlternateResources
  | "no-other-payer" => pure .checkedNoOtherPayer
  | "medicaid-paid" => pure .medicaidPaidForSameItem
  | "pending" => pure .otherPayerOrPending
  | _ => throw <| IO.userError "Choose no-other-payer, medicaid-paid or pending."

def main (args : List String) : IO Unit := do
  match args with
  | ["qmb-crossover", y, m, d, a, p, s, fee] =>
    let f ← if fee == "unknown" then pure none else some <$> natural fee
    let line := { Crossover.sample with
      approved := ← natural a
      medicarePaid := ← natural p
      sharing := ← natural s
      medicaidFee := f }
    printQmb (← natural y) (← natural m) (← natural d) line
  | ["medicare-ia-99213", site, charge] =>
    let amount := PhysicianFee.iowa99213 (← natural site) (← natural charge)
    IO.println s!"Iowa physician fee and allowed amount (cents), base shares (fifths of a cent): {repr amount}"
  | ["medicare-ipps-operating-fy2025", drg, wage] =>
    let amount := InpatientPayment.fy2025Base (← natural drg) (← natural wage)
    IO.println s!"IPPS base operating component (hundred-millionths of a cent): {repr amount}"
  | ["tricare-medicare-secondary", gross, medicare, other, sole] =>
    let amount := FederalCare.tricareSecondary .medicarePrimaryJointlyCovered (← natural gross)
      (← natural medicare) (← natural other) (← natural sole)
    IO.println s!"TRICARE secondary benefit (cents): {repr amount}"
  | ["va-community-rate", service, contract, medicare, alaska] =>
    let amount := FederalCare.vaCommunityRate (← vaService service) (← rate contract)
      (← rate medicare) (← rate alaska)
    IO.println s!"VA rate result (cents): {repr amount}"
  | ["ihs-purchased-outpatient", other, charges, negotiated, medicare, repriced, mfc] =>
    let amount := FederalCare.indianPurchasedPayment .authorizedPurchasedOutpatient (← resources other)
      (← natural charges) (← rate negotiated) (← rate medicare) (← rate repriced) (← rate mfc)
    IO.println s!"Purchased outpatient payment (hundredths of a cent): {repr amount}"
  | ["chip-family-cost-sharing", income, prior, allowed] =>
    let amount := StatePrograms.chipCharge (← natural income) (← natural prior) (← natural allowed)
    IO.println s!"Maximum additional family charge (cents): {repr amount}"
  | ["bhp-2015-rate-cell", ptc, csr] =>
    let amount := StatePrograms.bhp2015RateTwentiethCents (← natural ptc) (← natural csr)
    IO.println s!"Federal enrollee-month rate (twentieths of a cent): {amount}"
  | ["bhp-2026-federal-funding", income, fpl, ptc] =>
    let amount := StatePrograms.bhp2026RateTwentiethCents (← natural income) (← natural fpl) (← natural ptc)
    IO.println s!"Federal enrollee-month rate (twentieths of a cent): {repr amount}"
  | ["wa-cares-lifetime-balance", balance, approved] =>
    let ledger := StatePrograms.waCaresPayment (← natural balance) (← natural approved)
    IO.println s!"Provider payment and remaining beneficiary balance (cents): {repr ledger}"
  | _ => throw <| IO.userError "List supported payment methods and inputs with python3 scripts/payment_review.py list."
