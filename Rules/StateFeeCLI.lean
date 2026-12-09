import Rules.StateFee
import Lean.Data.Json

open Rules.MedicaidClaim Rules.StateFee Lean

private def natField (s : String) : IO Nat := do
  let some n := s.toNat? | throw <| IO.userError s!"Expected a nonnegative integer, got {s}"
  return n

private def optNat (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  return some (← natField s)

private def ev : String → IO Evidence
  | "yes" => pure .yes
  | "no" => pure .no
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected yes, no or unknown."

private def prog : String → IO Program
  | "medicaid-only" => pure .medicaidOnly
  | "full-qmb" => pure .fullQmb
  | "managed" => pure .managed
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected medicaid-only, full-qmb, managed, other or unknown."

private def partB : String → IO MedicareStatus
  | "assigned-deductible-met" => pure .assignedDeductibleMet
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected assigned-deductible-met, other or unknown."

/-- Raw calculation conditional on supplied prices. The archive lookup verifies
the code and source prices and includes their row receipts in the result. -/
def runStateFee (args : List String) : IO Unit := do
  match args with
  | method :: y :: m :: d :: first :: last :: program :: age :: pos :: md :: clinical :: billing ::
      coordination :: charge :: stateFee :: extra =>
    let year ← natField y
    let month ← natField m
    let day ← natField d
    if !Rules.Enrollment.validDate year month day then throw <| IO.userError "Invalid service date."
    let claim : Claim := ⟨year * 10000 + month * 100 + day, ← optNat first, ← optNat last,
      ← prog program, ← optNat age, ← natField pos, ← ev md, ← ev clinical, ← ev billing,
      ← ev coordination, ← natField charge⟩
    let fee ← natField stateFee
    let result ← match method, extra with
      | "ia-md-schedule-ffs", [] => pure <| primary claim fee
      | "ia-md-schedule-qmb", [mc, status] => pure <| crossover claim fee (← natField mc) (← partB status)
      | _, _ => throw <| IO.userError "Unexpected physician claim method or extra fields."
    let record := match result with
      | .error reason => Json.mkObj [("status", "unresolved"), ("reason", reason)]
      | .ok l => Json.mkObj [("status", "conditional_on_prices_and_facts"),
          ("billed_cents", toJson l.billedCents), ("medicaid_allowed_cents", toJson l.medicaidAllowedCents),
          ("medicare_allowed_cents", toJson l.medicareAllowedCents), ("gross_medicare_cents", toJson l.grossMedicareCents),
          ("medicaid_cents", toJson l.medicaidCents), ("beneficiary_cents", toJson l.beneficiaryCents),
          ("gross_provider_cents", toJson l.grossProviderCents), ("uncollectible_charge_cents", toJson l.uncollectibleChargeCents),
          ("protected_unpaid_sharing_cents", toJson l.protectedUnpaidSharingCents)]
    IO.println record.compress
  | _ => throw <| IO.userError "Missing physician claim fields."
