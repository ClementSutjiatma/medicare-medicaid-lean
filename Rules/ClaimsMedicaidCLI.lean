import Rules.MedicaidClaim

open Rules.MedicaidClaim

private def natField (text : String) : IO Nat := do
  let some value := text.toNat? | throw <| IO.userError s!"Expected a nonnegative integer, got {text}"
  return value

private def optionalNat (text : String) : IO (Option Nat) := do
  if text == "unknown" then return none
  return some (← natField text)

private def evidenceField : String → IO Evidence
  | "yes" => pure .yes
  | "no" => pure .no
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected yes, no or unknown."

private def programField : String → IO Program
  | "medicaid-only" => pure .medicaidOnly
  | "full-qmb" => pure .fullQmb
  | "managed" => pure .managed
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected medicaid-only, full-qmb, managed, other or unknown."

private def medicareField : String → IO MedicareStatus
  | "assigned-deductible-met" => pure .assignedDeductibleMet
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected assigned-deductible-met, other or unknown."

def runMedicaidClaim (args : List String) : IO Unit := do
  match args with
  | method :: y :: m :: d :: first :: last :: program :: age :: pos :: provider :: necessary ::
      billing :: coordination :: charge :: extra =>
    let year ← natField y
    let month ← natField m
    let day ← natField d
    if !Rules.Enrollment.validDate year month day then throw <| IO.userError "Invalid service date."
    let claim : OfficeClaim := ⟨year * 10000 + month * 100 + day, ← optionalNat first,
      ← optionalNat last, ← programField program, ← optionalNat age, ← natField pos,
      ← evidenceField provider, ← evidenceField necessary, ← evidenceField billing,
      ← evidenceField coordination, ← natField charge⟩
    let decision ← match method, extra with
      | "ia-medicaid-ffs-99213", [] => pure <| medicaidPrimary claim
      | "ia-medicaid-qmb-99213", [status] => pure <| qmbCrossover claim (← medicareField status)
      | _, _ => throw <| IO.userError "Unexpected Iowa claim method or additional fields."
    match decision with
    | .ok ledger => IO.println s!"Iowa claim, USD cents before remittance adjustments: {repr ledger}"
    | .error issue => IO.println s!"Review required: {repr issue}"
  | _ => throw <| IO.userError "Missing Iowa claim fields."
