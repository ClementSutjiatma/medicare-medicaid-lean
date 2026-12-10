import Rules.StatePlanCrossover
import Lean.Data.Json

open Rules.StatePlanCrossover Lean

private def nat (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents.") .ok
private def iso (s : String) : Except String Nat :=
  (Rules.SourceTime.parseDate s).elim (.error "Expected an ISO civil date.") .ok

private def record (s : String) : Except String Rules.SourceTime.AccessDay := do
  let [day, id] := s.splitOn "/" | throw "Expected independent date/record-identifier."
  if id.isEmpty then throw "The record needs an identifier."
  return ⟨← iso day⟩

private def detail (s : String) : Except String Rules.StatePlanCrossover.Unit := do
  let [key, allowed, paid, ded, coins, fee, charge, adjustment, other] := s.splitOn ":" |
    throw "Expected ICN/detail:allowed:Medicare:deductible:coinsurance:state-fee:charge:contractual:other."
  let [id, ln] := key.splitOn "/" | throw "Expected an ICN/detail identifier."
  let rate ← if fee == "unknown" then pure none else some <$> nat fee
  return ⟨id, ln, ← nat allowed, ← nat paid, ← nat ded, ← nat coins, rate, ← nat charge, ← nat adjustment, ← nat other⟩

private def calculate (args : List String) : Except String Ledger := do
  let [key, y, m, d, access, group, start, finish, seen, adjudication, claimId, kind, verified, ctFee, waiver, observed, rows] := args
    | throw "Supply the service date, reviewer cutoff and all documented eligibility and claim fields."
  let (method, state) ← match key with
    | "ct-qmb-physician-crossover" => pure (Method.connecticut,"ct")
    | "in-qmb-icn-before-july-2024" => pure (.indianaBefore,"in")
    | "in-qmb-icn-from-july-2024" => pure (.indianaAfter,"in")
    | "in-qmb-only-4095-correction" => pure (.indiana4095,"in")
    | "mi-qmb-professional-crossover" => pure (.michigan,"mi")
    | "wi-qmb-part-b-crossover" => pure (.wisconsinB,"wi")
    | "wi-qmb-part-a-crossover" => pure (.wisconsinA,"wi")
    | _ => throw "Unknown method."
  let service ← match kind with
    | "physician-office" => pure Service.physician
    | "medicare-only-professional" => pure .medicareOnly
    | "outpatient-hospital-deductible" => pure .hospitalDeductible
    | "fqhc-4095" => pure .fqhc4095
    | "rhc-4095" => pure .rhc4095
    | "nonclinic-4095" => pure .nonClinic4095
    | "inpatient-hospital" => pure .hospitalInpatient
    | "nursing-home" => pure .nursingHome
    | _ => throw "Unknown or excluded service class."
  let paid ← if observed == "unknown" then pure none else some <$> nat observed
  let units ← (rows.splitOn ";").mapM detail
  let plus := group == state ++ "-qmb-plus"
  let c : Facts := ⟨claimId, service, plus, plus || group == state ++ "-qmb-only", verified == "yes",
    ctFee == "yes", ⟨← iso start⟩, ⟨← iso finish⟩, ← record seen, ← record adjudication, ← nat waiver, paid, units⟩
  settle method ⟨← iso (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← iso access⟩ c

def runStatePlanCrossover (args : List String) : IO _root_.Unit := do
  let output := match calculate args with
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
    | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),("medicaid_cents",toJson l.medicaid),
        ("medicare_cents",toJson l.medicare),("other_insurance_cents",toJson l.other),
        ("beneficiary_medicare_cost_sharing_cents",toJson l.beneficiaryMedicareSharing),
        ("protected_residual_cents",toJson l.protectedResidual),
        ("reported_excess_cents",toJson l.reportedExcess),("reported_shortfall_cents",toJson l.reportedShortfall),
        ("ordinary_icn_comparator_cents",toJson l.ordinaryICNComparator),
        ("waiver_applied_to_medicaid_payment_cents",toJson l.waiverAppliedToPayment)]
  IO.println output.compress
