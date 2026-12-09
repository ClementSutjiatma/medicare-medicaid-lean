import Rules.SouthernCrossover
import Lean.Data.Json
open Rules.SouthernCrossover Lean

private def date (s : String) : Except String Nat :=
  (Rules.SourceTime.parseDate s).elim (.error "A valid dated record is required.") .ok

private def cents (s : String) : Except String Nat :=
  s.toNat?.elim (.error "A verified amount in nonnegative cents is required.") .ok

private def serviceClass : String → Service
  | "inpatient" => .inpatient | "professional" => .professional | "ambulance" => .ambulance
  | "licensed-professional-counselor" => .licensedProfessionalCounselor
  | "licensed-marriage-family-therapist" => .licensedMarriageFamilyTherapist
  | "mental-health" => .mentalHealth | "renal-facility" => .renalFacility
  | "emergency-transport" => .emergencyTransport | "portable-xray" => .portableXray
  | "noncovered" => .noncovered | _ => .unverified

private def decideLine (args : List String) : Except String ReviewDecision := do
  let [method, y, m, d, cutoff, start, finish, program, kind, ordinary, record,
       allowed, ded, coins, comparison, cash, fee] := args | throw "Expected a complete state crossover claim."
  let (route, expectedProgram) ← match method with
    | "tx-qmb-inpatient-crossover" => pure (Route.texasA, "tx-mqmb")
    | "tx-qmb-part-b-crossover" => pure (Route.texasB, "tx-mqmb")
    | "fl-qmb-part-b-crossover" => pure (Route.floridaB, "fl-qmb")
    | _ => throw "Unknown state crossover method."
  let day ← date (y ++ "-" ++ m ++ "-" ++ d)
  let [known, identifier] := record.splitOn "/" | throw "Supply the date the claim record was available and its identifier."
  if identifier.trim.isEmpty || identifier == "unknown" then throw "A claim record identifier is required."
  let rate ← match fee with
    | "unknown" => pure StateFee.unknown
    | "no-established-rate" => pure StateFee.noEstablishedRate
    | value => StateFee.payable <$> cents value
  let line : Line := ⟨← date start, ← date finish, ← date known, program == expectedProgram && ordinary == "yes",
    serviceClass kind, ← cents allowed, ← cents ded, ← cents coins, ← cents comparison, ← cents cash, rate⟩
  review route ⟨day⟩ ⟨← date cutoff⟩ line

private def unresolved (reason : String) : Json :=
  Json.mkObj [("status", "unresolved"), ("reason", reason)]

private def ledgerJson (l : Ledger) : Json :=
  Json.mkObj [("status", "conditional_on_verified_claim"), ("basis", reprStr l.basis),
      ("gross_medicare_cents", toJson l.grossMedicare), ("state_comparison_cents", toJson l.medicareComparison),
      ("medicare_cash_cents", toJson l.medicareCash), ("medicaid_cents", toJson l.state),
      ("beneficiary_cents", toJson l.beneficiary), ("provider_cash_cents", toJson l.providerReceipts),
      ("protected_unpaid_cost_sharing_cents", toJson l.protectedResidual)]

def runSouthernCrossover (args : List String) : IO Unit := do
  let result := match decideLine args with
    | .error reason => unresolved reason
    | .ok (.single l) => ledgerJson l
    | .ok (.texasExceptionReview ordinary full) =>
      let ordinaryResult := match ordinary with
        | .ok ledger => ledgerJson ledger
        | .error reason => unresolved reason
      Json.mkObj [("status", "authority_unresolved"), ("exception_effective_from", Json.null),
        ("beneficiary_cents", toJson full.beneficiary), ("ordinary_rule", ordinaryResult),
        ("manual_full_sharing", ledgerJson full)]
  IO.println result.compress
